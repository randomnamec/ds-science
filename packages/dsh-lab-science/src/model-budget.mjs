/** Phase 3B admission primitive. Money is integer nanoUSD. This does not open a model transport. */
import {DatabaseSync} from 'node:sqlite';
import {openSync,closeSync,lstatSync} from 'node:fs';
import {createHash,randomUUID} from 'node:crypto';
export const MODEL_ROUTE=Object.freeze({provider:'deepseek',model:'deepseek-flash',endpoint:'https://api.deepseek.com/anthropic/v1/messages',thinking:'disabled',reasoningEffort:'off'});
export const CASE_CAPS=Object.freeze({'P3B-01':4,'P3B-02':5,'P3B-03':4,'P3B-04':4,'P3B-05':3,'P3B-06':20});
export const CAPACITY_BOUND=Object.freeze({method:'OFFICIAL_MODEL_CAPACITY',inputTokens:1048576,outputTokens:2000,reservation_nanoUSD:316972800});
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const fail=code=>{throw Error('SCIENCE_MODEL_'+code);};
const integer=(v,max=Number.MAX_SAFE_INTEGER)=>Number.isSafeInteger(v)&&v>=0&&v<=max;
const now=()=>new Date().toISOString();
export const usd=n=>{if(!integer(n))fail('MONEY_INVALID');return Math.floor(n/1e9)+'.'+String(n%1e9).padStart(9,'0');};
function validateGrant(g){
 if(!g||g.schema_version!==1||!['OFFLINE_TEST_DOUBLE','AUTHORIZED_BUT_BLOCKED'].includes(g.mode))fail('GRANT_INVALID');
 for(const k of ['authorization_sha256','proposal_sha256','plan_sha256'])if(!/^[a-f0-9]{64}$/.test(g[k]??''))fail('GRANT_HASH_INVALID');
 if(JSON.stringify(g.route)!==JSON.stringify(MODEL_ROUTE))fail('ROUTE_DENIED');
 if(!integer(g.approved_nanoUSD,600000000)||!integer(g.planned_nanoUSD,480000000)||g.planned_nanoUSD>g.approved_nanoUSD||!integer(g.max_requests,80))fail('GRANT_LIMIT');
 if(g.input_nanoUSD_per_token!==300||g.output_nanoUSD_per_token!==1200||g.max_input_tokens!==12000||g.max_output_tokens!==2000||g.max_concurrency!==1||g.max_retries!==1)fail('GRANT_RATE_OR_LIMIT');
 if(JSON.stringify(g.case_caps)!==JSON.stringify(CASE_CAPS))fail('CASE_CAPS_CHANGED');
 return g;
}
export function createGrant({mode='AUTHORIZED_BUT_BLOCKED',authorization_sha256,proposal_sha256,plan_sha256,approved_nanoUSD=600000000,planned_nanoUSD=480000000,max_requests=80}={}){
 return validateGrant({schema_version:1,mode,authorization_sha256,proposal_sha256,plan_sha256,route:MODEL_ROUTE,approved_nanoUSD,planned_nanoUSD,max_requests,input_nanoUSD_per_token:300,output_nanoUSD_per_token:1200,max_input_tokens:12000,max_output_tokens:2000,max_concurrency:1,max_retries:1,case_caps:CASE_CAPS});
}
export class PersistentModelBudget{
 static create(path,grant){
  validateGrant(grant);const fd=openSync(path,'wx',0o600);closeSync(fd);const db=new DatabaseSync(path);
  try{db.exec('PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL; BEGIN EXCLUSIVE; CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE requests(id TEXT PRIMARY KEY,case_id TEXT NOT NULL,logical_id TEXT NOT NULL,attempt INTEGER NOT NULL CHECK(attempt BETWEEN 0 AND 1),owner_pid INTEGER NOT NULL,owner_nonce TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN (\'R\',\'U\',\'S\')),reserved INTEGER NOT NULL CHECK(reserved>=0),estimated INTEGER NOT NULL DEFAULT 0 CHECK(estimated>=0),input_cap INTEGER NOT NULL,output_cap INTEGER NOT NULL,request_sha256 TEXT NOT NULL,outcome TEXT,usage TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(logical_id,attempt)); CREATE TABLE events(seq INTEGER PRIMARY KEY AUTOINCREMENT,at TEXT NOT NULL,event TEXT NOT NULL,request_id TEXT,detail TEXT NOT NULL);');
   const put=db.prepare('INSERT INTO meta VALUES(?,?)');put.run('grant',JSON.stringify(grant));put.run('grant_sha256',hash(grant));put.run('blocked','0');db.prepare('INSERT INTO events(at,event,detail) VALUES(?,?,?)').run(now(),'GRANT_CREATED',JSON.stringify({grant_sha256:hash(grant),mode:grant.mode}));db.exec('COMMIT');
  }catch(e){try{db.exec('ROLLBACK');}catch{}throw e;}finally{db.close();}
  return new PersistentModelBudget(path,grant);
 }
 constructor(path,expectedGrant){
  const st=lstatSync(path);if(!st.isFile()||st.isSymbolicLink()||st.nlink!==1||(st.mode&0o077))fail('LEDGER_PERMISSIONS');
  this.db=new DatabaseSync(path,{timeout:5000});this.owner=randomUUID();this.pid=process.pid;
  try{this.db.exec('PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000;');if(this.db.prepare('PRAGMA quick_check').get().quick_check!=='ok')fail('LEDGER_CORRUPT');
   const meta=this.db.prepare('SELECT key,value FROM meta').all();const m=Object.fromEntries(meta.map(x=>[x.key,x.value]));this.grant=validateGrant(JSON.parse(m.grant));if(hash(this.grant)!==m.grant_sha256)fail('GRANT_TAMPERED');if(expectedGrant&&hash(expectedGrant)!==m.grant_sha256)fail('GRANT_MISMATCH');
  }catch(e){this.db.close();throw e;}
 }
 transaction(fn){this.db.exec('BEGIN IMMEDIATE');try{const value=fn();this.db.exec('COMMIT');return value;}catch(e){this.db.exec('ROLLBACK');throw e;}}
 event(type,id,detail={}){this.db.prepare('INSERT INTO events(at,event,request_id,detail) VALUES(?,?,?,?)').run(now(),type,id,JSON.stringify(detail));}
 activateCapacity(proof){
  if(proof.authorization_sha256!==this.grant.authorization_sha256||proof.proposal_sha256!==this.grant.proposal_sha256||proof.plan_sha256!==this.grant.plan_sha256||!['addendum_sha256','pricing_sha256','protocol_sha256'].every(k=>/^[a-f0-9]{64}$/.test(proof[k]??''))||JSON.stringify(proof.bound)!==JSON.stringify(CAPACITY_BOUND)||proof.credential_ref!=='env:DSH_SCIENCE_DEEPSEEK_API_KEY')fail('CAPACITY_PROOF_INVALID');
  return this.transaction(()=>{const old=this.db.prepare("SELECT value FROM meta WHERE key='capacity_activation'").get();if(old){if(old.value!==JSON.stringify(proof))fail('CAPACITY_PROOF_CHANGED');return;}
   this.db.prepare('INSERT INTO meta VALUES(?,?)').run('capacity_activation',JSON.stringify(proof));this.event('CAPACITY_METHOD_ACTIVATED',null,{proof,original_grant_unchanged:true,budget_reset:false});
  });
 }
 capacity(){const row=this.db.prepare("SELECT value FROM meta WHERE key='capacity_activation'").get();return row?JSON.parse(row.value):null;}
 bind(id,binding){return this.transaction(()=>{const x=this.db.prepare('SELECT * FROM requests WHERE id=?').get(id);if(!x||x.status!=='R'||x.owner_nonce!==this.owner||hash(binding)!==x.request_sha256)fail('BINDING_INVALID');if(this.db.prepare("SELECT 1 FROM events WHERE request_id=? AND event='TRANSPORT_BOUND'").get(id))fail('ALREADY_BOUND');this.event('TRANSPORT_BOUND',id,binding);});}
 consume(id,binding){return this.transaction(()=>{const x=this.db.prepare('SELECT * FROM requests WHERE id=?').get(id);const b=this.db.prepare("SELECT detail FROM events WHERE request_id=? AND event='TRANSPORT_BOUND'").get(id);if(!x||x.status!=='R'||x.owner_nonce!==this.owner||!b||b.detail!==JSON.stringify(binding)||hash(binding)!==x.request_sha256)fail('DISPATCH_BINDING_MISMATCH');if(this.db.prepare("SELECT 1 FROM events WHERE request_id=? AND event='TRANSPORT_DISPATCH'").get(id))fail('PERMIT_CONSUMED');this.event('TRANSPORT_DISPATCH',id,{binding_sha256:hash(binding)});});}
 block(reason){this.transaction(()=>{this.db.prepare("UPDATE meta SET value='1' WHERE key='blocked'").run();this.event('ACCESS_CLOSED',null,{reason});});}
 /** Explicit human reconciliation is a separate, append-only accounting layer.
  * It never changes UNKNOWN, fabricates usage, or returns a request slot. */
 reconcileNonSend(approval){
  const a=approval;
  if(!a||a.reservation_id!=='600a000d-0837-4662-af3c-922a1bf25567'||a.amount_nanoUSD!==316972800||a.finding!=='PRE_DISPATCH_NON_SEND_ESTABLISHED'||!['authorization_sha256','evidence_sha256','request_sha256'].every(k=>/^[a-f0-9]{64}$/.test(a[k]??''))||a.vendor_bill_confirmed!==false||a.refund_request_slot!==false)fail('RECONCILIATION_APPROVAL_INVALID');
  return this.transaction(()=>{
   const x=this.db.prepare('SELECT * FROM requests WHERE id=?').get(a.reservation_id);
   if(!x||x.status!=='U'||x.outcome!=='UNKNOWN_AFTER_CRASH'||x.usage!==null||x.estimated!==0||x.reserved!==a.amount_nanoUSD||x.request_sha256!==a.request_sha256||x.logical_id!==a.logical_id||x.owner_pid!==a.owner_pid||x.owner_nonce!==a.owner_nonce||this.db.prepare("SELECT 1 FROM events WHERE request_id=? AND event='TRANSPORT_DISPATCH'").get(x.id))fail('RECONCILIATION_CONFLICT');
   const old=this.db.prepare("SELECT detail FROM events WHERE request_id=? AND event='MANUAL_NON_SEND_RELEASE'").get(x.id);
   if(old){if(old.detail!==JSON.stringify(a))fail('RECONCILIATION_CHANGED');return {released:false,idempotent:true};}
   try{process.kill(x.owner_pid,0);fail('RECONCILIATION_OWNER_ALIVE');}catch(e){if(e.code!=='ESRCH')throw e;}
   this.event('MANUAL_RECONCILIATION_APPROVED',x.id,{authorization_sha256:a.authorization_sha256,evidence_sha256:a.evidence_sha256});
   this.event('PRE_DISPATCH_NON_SEND_RECONCILED',x.id,{finding:a.finding,vendor_bill_confirmed:false,original_unknown_retained:true});
   this.event('MANUAL_NON_SEND_RELEASE',x.id,a);return {released:true,idempotent:false};
  });
 }
 activateRepair(proof){
  if(!proof||!['authorization_sha256','configuration_sha256'].every(k=>/^[a-f0-9]{64}$/.test(proof[k]??''))||proof.approved_nanoUSD!==600000000||proof.planned_nanoUSD!==480000000||proof.max_requests!==80||proof.refund_request_slots!==false)fail('REPAIR_PROOF_INVALID');
  return this.transaction(()=>{const old=this.db.prepare("SELECT value FROM meta WHERE key='repair_activation'").get();if(old){if(old.value!==JSON.stringify(proof))fail('REPAIR_CONFIGURATION_CHANGED');return;}
   this.db.prepare('INSERT INTO meta VALUES(?,?)').run('repair_activation',JSON.stringify(proof));this.event('REPAIR_REGRESSION_ACTIVATED',null,{proof,original_grant_unchanged:true});
  });
 }
 repair(){const x=this.db.prepare("SELECT value FROM meta WHERE key='repair_activation'").get();return x?JSON.parse(x.value):null;}
 totals(){const t={S:0,U:0,R:0,count:0,released:0,historicalU:0};for(const x of this.db.prepare('SELECT status,reserved,estimated FROM requests').all()){t[x.status]+=x.status==='S'?x.estimated:x.reserved;t.count++;}t.historicalU=t.U;
  const seen=new Set();for(const e of this.db.prepare("SELECT request_id,detail FROM events WHERE event='MANUAL_NON_SEND_RELEASE'").all()){
   const a=JSON.parse(e.detail),x=this.db.prepare('SELECT * FROM requests WHERE id=?').get(e.request_id);
   if(seen.has(e.request_id)||!x||x.status!=='U'||x.reserved!==a.amount_nanoUSD||x.request_sha256!==a.request_sha256||this.db.prepare("SELECT 1 FROM events WHERE request_id=? AND event='TRANSPORT_DISPATCH'").get(x.id))fail('RELEASE_ACCOUNTING_CONFLICT');
   seen.add(e.request_id);t.released+=a.amount_nanoUSD;
  }t.U-=t.released;if(t.U<0)fail('RELEASE_ACCOUNTING_CONFLICT');return t;
 }
 reserve({caseId,logicalId,attempt=0,inputTokens,outputTokens,requestSha256,provider,model,endpoint,regression}){
  return this.transaction(()=>{
   const g=this.grant,capacity=this.capacity();if(g.mode!=='OFFLINE_TEST_DOUBLE'&&!capacity)fail('LIVE_PREFLIGHT_BLOCKED');
   if(this.db.prepare("SELECT value FROM meta WHERE key='blocked'").get().value!=='0')fail('LEDGER_BLOCKED');
   if(provider!==g.route.provider||model!==g.route.model||endpoint!==g.route.endpoint)fail('ROUTE_DENIED');
   if(!integer(inputTokens,capacity?CAPACITY_BOUND.inputTokens:g.max_input_tokens)||!integer(outputTokens,g.max_output_tokens)||!outputTokens)fail('TOKEN_LIMIT');
   if(capacity&&inputTokens!==CAPACITY_BOUND.inputTokens)fail('CAPACITY_RESERVATION_REQUIRED');
   if(!Object.hasOwn(g.case_caps,caseId)||!/^[A-Za-z0-9_-]{1,100}$/.test(logicalId??'')||!integer(attempt,1)||!/^[a-f0-9]{64}$/.test(requestSha256??''))fail('REQUEST_INVALID');
   const previous=this.db.prepare('SELECT * FROM requests WHERE logical_id=? ORDER BY attempt').all(logicalId);
   if(attempt===0&&previous.length)fail('DUPLICATE_LOGICAL_REQUEST');
   if(attempt===1&&(previous.length!==1||previous[0].case_id!==caseId||previous[0].status==='R'||!['HTTP_429','HTTP_503'].includes(previous[0].outcome)))fail('RETRY_DENIED');
   const normal=this.db.prepare('SELECT count(*) n FROM requests WHERE case_id=? AND attempt=0').get(caseId).n;
   const repair=this.repair();
   if(regression){
    if(!repair||regression.configuration_sha256!==repair.configuration_sha256||regression.authorization_sha256!==repair.authorization_sha256||!['REPAIR_ACCEPTANCE','REPAIR_DEVELOPMENT'].includes(regression.purpose)||!/^[-a-zA-Z0-9_]{1,100}$/.test(regression.task_id??'')||!Number.isInteger(regression.repetition)||regression.repetition<1||regression.repetition>2||!Array.isArray(regression.sample_ids)||regression.sample_ids.length>10||regression.sample_ids.some(x=>!/^case-(?:0[1-9]|10)$/.test(x)))fail('REPAIR_CONTEXT_INVALID');
   }else if(attempt===0&&normal>=g.case_caps[caseId])fail('CASE_LIMIT');
   const t=this.totals();if(t.R>0)fail('CONCURRENCY_LIMIT');if(t.count>=g.max_requests)fail('REQUEST_LIMIT');
   const cost=inputTokens*g.input_nanoUSD_per_token+outputTokens*g.output_nanoUSD_per_token;
   if(t.S+t.U+t.R+cost>g.planned_nanoUSD||t.S+t.U+t.R+cost>g.approved_nanoUSD)fail('BUDGET_EXHAUSTED');
   const id=randomUUID(),at=now();this.db.prepare('INSERT INTO requests(id,case_id,logical_id,attempt,owner_pid,owner_nonce,status,reserved,input_cap,output_cap,request_sha256,created_at,updated_at) VALUES(?,?,?,?,?,?,\'R\',?,?,?,?,?,?)').run(id,caseId,logicalId,attempt,this.pid,this.owner,cost,inputTokens,outputTokens,requestSha256,at,at);this.event('RESERVED',id,{cost_nanoUSD:cost,...(regression?{regression}:{})});return {id,reserved_nanoUSD:cost,status:'R'};
  });
 }
 settle(id,{outcome,usage=null}={}){
  let violated=false;
  const result=this.transaction(()=>{
   const x=this.db.prepare('SELECT * FROM requests WHERE id=?').get(id);if(!x||x.status!=='R'||x.owner_nonce!==this.owner)fail('SETTLEMENT_INVALID');
   if(!['COMPLETE','CANCELLED','TIMEOUT','DISCONNECTED','HTTP_401','HTTP_403','HTTP_429','HTTP_503','BILLING_REFUSED','UNSUPPORTED','UNKNOWN_AFTER_CRASH'].includes(outcome))fail('OUTCOME_INVALID');
   let status='U',estimated=0;
   if(usage){
    if(!integer(usage.inputTokens)||!integer(usage.outputTokens)||Object.keys(usage).some(k=>!['inputTokens','outputTokens'].includes(k)))fail('USAGE_INVALID');
    estimated=usage.inputTokens*this.grant.input_nanoUSD_per_token+usage.outputTokens*this.grant.output_nanoUSD_per_token;if(!integer(estimated))fail('USAGE_INVALID');
    status='S';violated=usage.inputTokens>x.input_cap||usage.outputTokens>x.output_cap;
   }
   this.db.prepare('UPDATE requests SET status=?,estimated=?,outcome=?,usage=?,updated_at=? WHERE id=?').run(status,estimated,outcome,usage?JSON.stringify(usage):null,now(),id);this.event('SETTLED',id,{status,outcome,estimated_nanoUSD:estimated,bound_violation:violated});
   if(violated){this.db.prepare("UPDATE meta SET value='1' WHERE key='blocked'").run();this.event('BOUND_VIOLATION',id,{requires_manual_investigation:true});}
   return {id,status,estimated_nanoUSD:estimated,retained_nanoUSD:status==='U'?x.reserved:0};
  });
  if(violated)fail('USAGE_EXCEEDS_RESERVED_BOUND');return result;
 }
 recoverAbandoned(){return this.transaction(()=>{let count=0;for(const x of this.db.prepare("SELECT * FROM requests WHERE status='R'").all()){
  let alive=true;try{process.kill(x.owner_pid,0);}catch(e){if(e.code==='ESRCH')alive=false;}
  if(!alive){this.db.prepare("UPDATE requests SET status='U',outcome='UNKNOWN_AFTER_CRASH',updated_at=? WHERE id=?").run(now(),x.id);this.event('RECOVERED_UNKNOWN',x.id,{reserved_nanoUSD:x.reserved});count++;}
 }return count;});}
 snapshot(){return this.transaction(()=>{const totals=this.totals();return {schema_version:1,mode:this.grant.mode,capacity_activation:this.capacity(),repair_activation:this.repair(),historical_unknown_reserved_USD:usd(totals.historicalU),manually_released_USD:usd(totals.released),grant_sha256:hash(this.grant),approved_USD:usd(this.grant.approved_nanoUSD),planned_limit_USD:usd(this.grant.planned_nanoUSD),usage_estimated_USD:usd(totals.S),unknown_reserved_USD:usd(totals.U),active_reserved_USD:usd(totals.R),admission_total_USD:usd(totals.S+totals.U+totals.R),request_count:totals.count,bill_reconciliation:'NOT_PERFORMED',blocked:this.db.prepare("SELECT value FROM meta WHERE key='blocked'").get().value==='1',requests:this.db.prepare('SELECT id,case_id,logical_id,attempt,status,reserved,estimated,input_cap,output_cap,request_sha256,outcome,usage,created_at,updated_at FROM requests ORDER BY rowid').all(),events:this.db.prepare('SELECT * FROM events ORDER BY seq').all()};});}
 close(){this.db.close();}
}
