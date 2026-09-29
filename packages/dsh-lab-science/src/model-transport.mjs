/** Dedicated authentication/egress component, separate from DSH and kernels.
 * Native DSH serializes; this component binds the exact bytes and admits each
 * HTTP attempt. The local test receiver replaces only the remote service.
 */
import http from 'node:http';
import {createHash,randomUUID} from 'node:crypto';
import {appendFileSync,chmodSync,existsSync,mkdirSync,readFileSync,realpathSync,writeFileSync,unlinkSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {PersistentModelBudget,CAPACITY_BOUND,MODEL_ROUTE} from './model-budget.mjs';
export const digest=x=>createHash('sha256').update(x).digest('hex');
const fail=x=>{throw Error('SCIENCE_TRANSPORT_'+x);};
const allowedTools=new Set(['science_doctor', 'science_project_open', 'science_file_fingerprint', 'science_snapshot_register', 'science_recipe_register', 'science_kernel', 'science_execute', 'science_check', 'science_reproduce', 'science_project_resume', 'science_record', 'science_report', 'science_environment', 'science_research_plan', 'science_search', 'science_entity_resolve', 'science_evidence_register', 'science_claim_register', 'science_claim_check', 'science_reviewer', 'science_research_report', 'science_research_history']);
export function validateWire(endpoint,body){
 if(endpoint!==MODEL_ROUTE.endpoint||typeof body!=='string'||Buffer.byteLength(body)>128000)fail('ENDPOINT_OR_SIZE');
 const b=JSON.parse(body);
 if(Object.keys(b).some(k=>!['model','max_tokens','messages','system','tools','thinking','stream','tool_choice'].includes(k)))fail('EXTRA_FIELD');
 if(b.model!==MODEL_ROUTE.model||b.max_tokens!==2000||b.thinking?.type!=='disabled'||Object.keys(b.thinking).length!==1||b.stream!==true)fail('MODEL_MODE_OUTPUT');
 if(b.tool_choice&&JSON.stringify(b.tool_choice)!=='{"type":"auto"}')fail('FORCED_TOOL_CHOICE');
 if(!Array.isArray(b.messages)||!b.messages.length)fail('MESSAGES');
 for(const t of b.tools??[])if(!allowedTools.has(t.name)||Object.keys(t).some(k=>!['name','description','input_schema'].includes(k)))fail('TOOL_DENIED');
 const walk=x=>{if(Array.isArray(x)){for(const v of x)walk(v);}else if(x&&typeof x==='object'){if(x.type&&!['text','tool_use','tool_result'].includes(x.type))fail('NON_TEXT_OR_SERVER_TOOL');for(const [k,v] of Object.entries(x)){if(['image','url','file_id','source','cache_control'].includes(k)&&k!=='source')fail('EXTRA_CONTENT');walk(v);}}};
 walk(b.messages);walk(b.system);
 if(/\/Users\/|\/Volumes\/|\/home\/|synthetic_oracle|scoring-private|expected_labels|SYNTHETIC_SECRET_CANARY/i.test(body))fail('OUTBOUND_CONTENT');
 return b;
}
export function bindingOf(p){const b=validateWire(p.endpoint,p.body);if(!/^P3B-0[1-6]$/.test(p.caseId)||!['author','reviewer','revision','probe','cancel'].includes(p.role)||!/^[-a-zA-Z0-9_]{1,100}$/.test(p.owner??'')||!/^[-a-zA-Z0-9_]{1,100}$/.test(p.logicalId??''))fail('OWNER');return {endpoint:p.endpoint,provider:'deepseek',model:b.model,protocol:'native Messages',body_sha256:digest(p.body),max_tokens:b.max_tokens,thinking:b.thinking.type,case_id:p.caseId,owner:p.owner,role:p.role,logical_id:p.logicalId,...(p.regression?{regression:p.regression}:{})};}
function usageOf(text){
 const ev=text.split('\n').filter(x=>x.startsWith('data: ')).map(x=>JSON.parse(x.slice(6)));
 const start=ev.find(x=>x.type==='message_start')?.message;
 const delta=ev.findLast(x=>x.type==='message_delta');
 if(!ev.some(x=>x.type==='message_stop')||!delta?.delta?.stop_reason||!start?.model)return null;
 const u={...start.usage,...delta.usage};
 if(!Number.isSafeInteger(u.input_tokens)||!Number.isSafeInteger(u.output_tokens)||u.input_tokens<0||u.output_tokens<0)return null;
 // Native Messages usage separates cache-read/write from uncached input. Sum
 // them conservatively and charge every input token at the miss/peak price.
 const cache=(u.cache_read_input_tokens??0)+(u.cache_creation_input_tokens??0);
 if(!Number.isSafeInteger(cache)||cache<0)return null;
 return {usage:{inputTokens:u.input_tokens+cache,outputTokens:u.output_tokens},raw_usage:u,model:start.model,message_id:start.id??null};
}
export async function serveTransport(config,key){
 if(config.mode!=='OFFICIAL'&&config.mode!=='OFFLINE_TEST_DOUBLE')fail('MODE');
 const local=config.mode==='OFFLINE_TEST_DOUBLE';
 if(local&&key!=='OWNED_SYNTHETIC_AUTH_ONLY')fail('LOCAL_REQUIRES_SYNTHETIC_AUTH');
 if(!local&&(!key||config.receiver))fail('OFFICIAL_AUTH_OR_ENDPOINT');
 if(local&&!/^http:\/\/127\.0\.0\.1:19002\/anthropic\/v1\/messages$/.test(config.receiver))fail('LOOPBACK_ONLY');
 const ledger=new PersistentModelBudget(config.ledger);
 if(local!==(ledger.grant.mode==='OFFLINE_TEST_DOUBLE'))fail('LEDGER_MODE');
 ledger.activateCapacity(config.proof);if(config.repair)ledger.activateRepair(config.repair);ledger.recoverAbandoned();
 if(existsSync(config.socket))fail('SOCKET_EXISTS');
 mkdirSync(config.evidence,{recursive:true,mode:0o700});
 if(local&&config.fault==='ledger-write')ledger.db.exec('PRAGMA query_only=ON');
 const permits=new Map(),active=new Map();let closed=false,attempts=0;
 const save=()=>writeFileSync(config.evidence+'/ledger.json',JSON.stringify(ledger.snapshot(),null,2)+'\n',{mode:0o600});
 const server=http.createServer(async(req,res)=>{
  let permit;
  try{
   if(req.method!=='POST')fail('METHOD');const chunks=[];let size=0;for await(const buf of req){size+=buf.length;if(size>260000)fail('IPC_SIZE');chunks.push(buf);}
   // Network chunks may split a UTF-8 code point. Decode the bounded complete
   // bytes exactly once; otherwise prepare/send can bind different strings.
   const text=new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks));
   const p=JSON.parse(text);
   if(req.url==='/status'){res.setHeader('content-type','application/json');res.end(JSON.stringify({enabled:!closed,mode:config.mode,attempts,budget:ledger.snapshot()}));return;}
   if(closed)fail('ACCESS_CLOSED');
   const binding=bindingOf(p);
   if(req.url==='/prepare'){
    const reserved=ledger.reserve({caseId:p.caseId,logicalId:p.logicalId,attempt:p.attempt??0,inputTokens:CAPACITY_BOUND.inputTokens,outputTokens:2000,requestSha256:digest(JSON.stringify(binding)),regression:p.regression,...MODEL_ROUTE});
    ledger.bind(reserved.id,binding);permit=randomUUID();permits.set(permit,{id:reserved.id,binding});save();
    res.setHeader('content-type','application/json');res.end(JSON.stringify({permit,id:reserved.id,mode:config.mode,reserved_nanoUSD:reserved.reserved_nanoUSD}));return;
   }
   if(req.url!=='/send'||!permits.has(p.permit))fail('PERMIT_MISSING');
   permit=p.permit;const entry=permits.get(permit);
   ledger.consume(entry.id,binding);permits.delete(permit);save();
   const controller=new AbortController();active.set(entry.id,controller);
   res.on('close',()=>{if(!res.writableEnded)controller.abort();});
   const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(60000)]);
   let result,outcome='DISCONNECTED',usage=null,info=null,raw='';
   try{
    attempts++;
    const url=local?config.receiver:MODEL_ROUTE.endpoint;
    result=await fetch(url,{method:'POST',body:p.body,redirect:'error',signal,headers:{'content-type':'application/json','accept':'text/event-stream','anthropic-version':'2023-06-01','x-api-key':key}});
    if([401,403].includes(result.status)){closed=true;ledger.block('HTTP_'+result.status);}
    const decoder=new TextDecoder();for await(const chunk of result.body){raw+=decoder.decode(chunk,{stream:true});if(Buffer.byteLength(raw)>262144)fail('RESPONSE_LIMIT');}
    raw+=decoder.decode();if(raw.includes(key)){closed=true;ledger.block('CREDENTIAL_REFLECTED');raw='';fail('CREDENTIAL_REFLECTED');}
    if(result.ok){info=usageOf(raw);usage=info?.usage??null;outcome=info?'COMPLETE':'DISCONNECTED';}
    else outcome=[401,403,429,503].includes(result.status)?'HTTP_'+result.status:result.status===402?'BILLING_REFUSED':'UNSUPPORTED';
    if(['BILLING_REFUSED','UNSUPPORTED'].includes(outcome)){closed=true;ledger.block(outcome);}
   }catch(e){outcome=controller.signal.aborted?'CANCELLED':signal.aborted?'TIMEOUT':'DISCONNECTED';}
   finally{active.delete(entry.id);ledger.settle(entry.id,{outcome,usage});save();}
   const evidence={mode:config.mode,reservation_id:entry.id,binding,http_status:result?.status??null,outcome,provider:info,body:p.body,response:outcome==='COMPLETE'?raw:null};
   writeFileSync(config.evidence+'/'+entry.id+'.json',JSON.stringify(evidence,null,2)+'\n',{mode:0o600});
   if(!res.destroyed){res.writeHead(result?.ok&&outcome==='COMPLETE'?200:502,{'content-type':result?.ok?'text/event-stream':'application/json','x-science-reservation-id':entry.id});res.end(result?.ok&&outcome==='COMPLETE'?raw:JSON.stringify({error:{type:'science_transport_error',message:outcome}}));}
  }catch(e){const error=String(e.message).replace(/[^a-zA-Z0-9_: .-]/g,'').slice(0,200);appendFileSync(config.evidence+'/rejected.jsonl',JSON.stringify({at:new Date().toISOString(),error})+'\n',{mode:0o600});if(!res.destroyed)res.writeHead(409,{'content-type':'application/json'}).end(JSON.stringify({error}));}
 });
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(config.socket,resolve);});chmodSync(config.socket,0o600);
 let stopped=false;
 return {ledger,server,close:async()=>{if(stopped)return;stopped=true;closed=true;for(const c of active.values())c.abort();await new Promise(r=>server.close(r));for(const {id} of permits.values()){try{ledger.settle(id,{outcome:'UNKNOWN_AFTER_CRASH'});}catch{}}save();ledger.close();if(existsSync(config.socket))unlinkSync(config.socket);key='';}};
}
if(process.argv[1]&&existsSync(process.argv[1])&&fileURLToPath(import.meta.url)===realpathSync(process.argv[1])){
 const config=JSON.parse(readFileSync(process.argv[2],'utf8'));
 // Anonymous inherited pipe only; never a command argument, environment, file,
 // log or host-visible object. No global secrets are inspected here.
 const key=readFileSync(Number(process.argv[3]??3),'utf8');
 const transport=await serveTransport(config,key);
 let stopping=false;for(const sig of ['SIGTERM','SIGINT'])process.on(sig,async()=>{if(stopping)return;stopping=true;await transport.close();process.exit(0);});
 console.log('SCIENCE_AUTH_TRANSPORT_READY '+config.mode);
}
