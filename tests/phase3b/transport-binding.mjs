/** Real installed DSH -> native adapter -> admission/SQLite -> local HTTP.
 * The remote model response is a labelled fixture; nothing here is a live model.
 */
import assert from 'node:assert/strict';
import {readFileSync,mkdirSync,writeFileSync,existsSync,unlinkSync} from 'node:fs';
import {spawn} from 'node:child_process';
import http from 'node:http';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {control,ready,until} from './client.mjs';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json')),C=JSON.parse(readFileSync(R+'.phase3b/continuation.json')),out=R+C.evidence+'/transport-'+Date.now();mkdirSync(out,{recursive:true});
const pkg=L.area+'/dsh-home/profiles/science/node_modules/dsh-lab-science/';
const {serveTransport}=await import(pathToFileURL(pkg+'src/model-transport.mjs'));
const {PersistentModelBudget,createGrant,CAPACITY_BOUND}=await import(pathToFileURL(pkg+'src/model-budget.mjs'));
const proof=JSON.parse(readFileSync(R+'.phase3b/capacity-proof.json'));
const results=[],received=[];let mode='text',transport,child;
const hash=x=>createHash('sha256').update(x).digest('hex');
function response(body){
 const base=[{type:'message_start',message:{id:'owned-http-message',model:'deepseek-flash',usage:{input_tokens:120,output_tokens:0}}}];
 const blocks=body.messages.flatMap(x=>x.content);
 const tool=mode==='tool'&&!blocks.some(x=>x.type==='tool_result');
 if(tool)base.push({type:'content_block_start',index:0,content_block:{type:'tool_use',id:'owned-real-tool-1',name:'science_doctor',input:{}}},{type:'content_block_delta',index:0,delta:{type:'input_json_delta',partial_json:'{}'}});
 else {let text=mode==='reflect'?'OWNED_SYNTHETIC_AUTH_ONLY':'LOCAL_HTTP_FIXTURE_ONLY: actual native transport and tools; no official model.';if(mode==='review'){const raw=body.messages[0].content[0].text;const data=JSON.parse(raw.slice(0,raw.indexOf('\nReturn ONLY')));text=JSON.stringify({assessment:'INSUFFICIENT',evidence_ids:data.evidence.map(x=>x.source_id),limitations:['LOCAL_HTTP_FIXTURE_ONLY; evidence was supplied, semantic understanding not tested'],suggested_revision:'Retain the synthetic-only limitation.'});}base.push({type:'content_block_start',index:0,content_block:{type:'text',text:''}},{type:'content_block_delta',index:0,delta:{type:'text_delta',text}});}
 base.push({type:'content_block_stop',index:0},{type:'message_delta',delta:{stop_reason:tool?'tool_use':'end_turn'},usage:{output_tokens:35}},{type:'message_stop'});
 return base.map(x=>'event: '+x.type+'\ndata: '+JSON.stringify(x)+'\n\n').join('');
}
const receiver=http.createServer(async(req,res)=>{let body='';for await(const b of req)body+=b;const snapshot=transport.ledger.snapshot();received.push({body_sha256:hash(body),body:JSON.parse(body),reservation_before_receive:snapshot.requests.findLast(x=>x.status==='R'),dispatch_event_before_receive:snapshot.events.findLast(x=>x.event==='TRANSPORT_DISPATCH'),auth_synthetic:req.headers['x-api-key']==='OWNED_SYNTHETIC_AUTH_ONLY',path:req.url});
 if(mode==='cancel'){res.on('close',()=>{});return;}
 if(mode==='disconnect'){res.destroy();return;}
 if(['401','403','429','503'].includes(mode)){res.writeHead(Number(mode),{'content-type':'application/json'}).end('{"error":{"type":"fixture_error","message":"OWNED_FIXTURE"}}');return;}
 res.writeHead(200,{'content-type':'text/event-stream'}).end(response(JSON.parse(body)));
});
await new Promise((resolve,reject)=>{receiver.once('error',reject);receiver.listen(19002,'127.0.0.1',resolve);});
async function reset(label,{planned=480000000,fault}={}){
 if(transport)await transport.close();mode='text';received.length=0;
 const dir=out+'/'+label;mkdirSync(dir);const ledger=dir+'/budget.sqlite';
 const b=PersistentModelBudget.create(ledger,createGrant({...proof,mode:'OFFLINE_TEST_DOUBLE',planned_nanoUSD:planned}));b.close();
 transport=await serveTransport({mode:'OFFLINE_TEST_DOUBLE',ledger,proof,socket:L.area+'/model.sock',receiver:'http://127.0.0.1:19002/anthropic/v1/messages',evidence:dir,fault},'OWNED_SYNTHETIC_AUTH_ONLY');return ledger;
}
async function test(name,fn){const start=Date.now();try{const detail=await fn();results.push({name,status:'PASS',elapsed_ms:Date.now()-start,detail});console.log('PASS',name);}catch(e){results.push({name,status:'FAIL',error:e.stack,received:structuredClone(received)});process.exitCode=1;console.error('FAIL',name,e.message);}}
try{
 await reset('startup');
 child=spawn('/usr/bin/python3',[R+'scripts/phase3b/host.py','start','unblock-native',L.area+'/unrelated'],{env:{PATH:'/usr/bin:/bin',HOME:L.area+'/home',LANG:'en_US.UTF-8'},stdio:['ignore','pipe','pipe']});let hostlog='';child.stdout.on('data',x=>{hostlog+=x;});child.stderr.on('data',x=>{hostlog+=x;});
 await ready(45000);
 await test('missing formal ledger or authentication transport gives zero HTTP',async()=>{await reset('missing-approval');await transport.close();transport=null;assert.throws(()=>new PersistentModelBudget(out+'/missing-formal-ledger.sqlite'));const v=await control({op:'native-model'});assert.equal(v.status,'denied_or_failed');assert.equal(received.length,0);return {receiver_count:0,formal_ledger_missing:true,auth_transport_absent:true};});
 await test('installed native serializer reservation precedes exact real HTTP bytes',async()=>{await reset('allowed');const v=await control({op:'native-model'});assert.equal(v.status,'ok',JSON.stringify(v));assert.equal(received.length,1);const r=received[0],snap=transport.ledger.snapshot();assert.equal(r.reservation_before_receive.reserved,CAPACITY_BOUND.reservation_nanoUSD);assert.ok(r.dispatch_event_before_receive);assert.equal(JSON.parse(snap.events.find(x=>x.event==='TRANSPORT_BOUND').detail).body_sha256,r.body_sha256);assert.ok(r.auth_synthetic);assert.equal(snap.requests[0].status,'S');assert.equal(snap.requests[0].estimated,78000);return {receiver_count:1,budget:snap,request:r};});
 await test('insufficient budget gives zero HTTP',async()=>{await reset('insufficient',{planned:1});const v=await control({op:'native-model'});assert.equal(v.status,'denied_or_failed');assert.equal(received.length,0);assert.equal(transport.ledger.snapshot().request_count,0);return {receiver_count:0};});
 await test('ledger write failure gives zero HTTP',async()=>{await reset('write-failure',{fault:'ledger-write'});const v=await control({op:'native-model'});assert.equal(v.status,'denied_or_failed');assert.equal(received.length,0);transport.ledger.db.exec('PRAGMA query_only=OFF');return {receiver_count:0};});
 await test('unregistered auxiliary and compaction contexts give zero HTTP',async()=>{await reset('auxiliary');for(const extra of [{unregistered:true},{purpose:'compaction'}]){const v=await control({op:'native-model',...extra});assert.equal(v.status,'denied_or_failed');}assert.equal(received.length,0);return {receiver_count:0};});
 for(const fault of ['body','model','output','endpoint','owner'])await test('post-reservation tamper '+fault+' gives zero HTTP',async()=>{await reset('tamper-'+fault);const v=await control({op:'native-model',fault});assert.equal(v.status,'denied_or_failed');assert.equal(received.length,0);return {receiver_count:0,retained:transport.ledger.snapshot().active_reserved_USD};});
 await test('consumed permission cannot send a second request',async()=>{await reset('reuse');const v=await control({op:'native-model',fault:'reuse'});assert.equal(v.status,'denied_or_failed');assert.equal(received.length,1);return {receiver_count:1,repeat_additional_count:0};});
 await test('author Reviewer and revision use one cumulative budget',async()=>{await reset('roles');for(const role of ['author','reviewer','revision'])assert.equal((await control({op:'native-model',caseId:'P3B-04',role})).status,'ok');const s=transport.ledger.snapshot();assert.equal(s.request_count,3);assert.equal(received.length,3);return {roles:s.events.filter(x=>x.event==='TRANSPORT_BOUND').map(x=>JSON.parse(x.detail).role),budget:s};});
 await test('native Reviewer reads actual code receipt table and reproduction in fresh readonly context',async()=>{await reset('actual-reviewer');const metadata=JSON.parse(readFileSync(R+'audit/phase3b/research-workflow-latest.json'));const research=JSON.parse(readFileSync(metadata.result));const claim=research.runs[0].revision.id;
  // Load only this owned prior synthetic session; never a private user session.
  await control({op:'create',project:'A',sessionId:metadata.session.session});
  await control({op:'native-model',caseId:'P3B-04'});received.length=0;mode='review';
  const review=await control({op:'native-reviewer-fixture',sessionId:metadata.session.session,claimId:claim});assert.equal(review.mode,'NATIVE_HTTP_FIXTURE_REVIEW');assert.equal(review.LLM_REVIEWER_LIVE,'NOT_RUN');assert.equal(review.semantic_support.status,'NOT_ASSESSED');assert.equal(received.length,1);const b=received[0].body;assert.deepEqual(b.tools,[]);assert.equal(b.messages.length,1);const text=b.messages[0].content[0].text;assert.match(text,/reviewed_code/);assert.match(text,/artifact_sha256/);assert.match(text,/reproduction/);assert.ok(!/synthetic_oracle|\/Volumes\/|\/Users\//.test(text));return {review,requests:1,read_only:true,author_history_inherited:false};});
 for(const code of ['429','503','401','403'])await test('HTTP '+code+' has no implicit retry',async()=>{await reset('http-'+code);mode=code;assert.equal((await control({op:'native-model'})).status,'denied_or_failed');assert.equal(received.length,1);if(['401','403'].includes(code)){assert.equal((await control({op:'native-model'})).status,'denied_or_failed');assert.equal(received.length,1);}const s=transport.ledger.snapshot();assert.equal(s.unknown_reserved_USD,'0.316972800');return {receiver_count:1,budget:s};});
 await test('reflected synthetic credential never reaches host or persisted response',async()=>{await reset('reflected');mode='reflect';const v=await control({op:'native-model'});assert.equal(v.status,'denied_or_failed');assert.ok(!JSON.stringify(v).includes('OWNED_SYNTHETIC_AUTH_ONLY'));const s=transport.ledger.snapshot();assert.equal(s.blocked,true);const e=JSON.parse(readFileSync(out+'/reflected/'+s.requests[0].id+'.json'));assert.equal(e.response,null);assert.ok(!JSON.stringify(e).includes('OWNED_SYNTHETIC_AUTH_ONLY'));return {receiver_count:received.length,response_persisted:false,route_closed:true};});
 for(const type of ['cancel','disconnect'])await test(type+' retains unknown across reopen',async()=>{const path=await reset(type);mode=type;const v=await control({op:'native-model',...(type==='cancel'?{cancelMs:300}:{})});assert.equal(v.status,'denied_or_failed');await new Promise(r=>setTimeout(r,100));assert.equal(received.length,1);await transport.close();transport=null;const b=new PersistentModelBudget(path);const s=b.snapshot();b.close();assert.equal(s.unknown_reserved_USD,'0.316972800');return s;});
 await test('real DSH agent loop executes tool and returns result through native provider',async()=>{await reset('tool-loop');mode='tool';const sessionId='unblock-loop-'+Date.now();await control({op:'create',project:'A',sessionId});await control({op:'model-prompt',sessionId,caseId:'P3B-01',prompt:'Please check whether this synthetic science project is ready.'});const s=await until(x=>x.events.some(e=>e.session===sessionId&&e.event.type==='turn/end'));const ev=s.events.filter(x=>x.session===sessionId);assert.ok(ev.some(x=>x.event.type==='tool/result'));assert.equal(received.length,2);assert.ok(received[1].body.messages.flatMap(x=>x.content).some(x=>x.type==='tool_result'));const n=received.length;const seq=Math.max(...ev.map(x=>x.event.seq??0));await control({op:'history',sessionId,throughSeq:seq});assert.equal(received.length,n);writeFileSync(out+'/tool-loop-events.json',JSON.stringify(ev,null,2));return {sessionId,receiver_count:2,real_tool_result:true,replay_extra_requests:0};});
 writeFileSync(out+'/host.log',hostlog);
}finally{
 writeFileSync(out+'/results.json',JSON.stringify({mode:'INSTALLED_NATIVE_DSH_WITH_REAL_LOCAL_HTTP',MODEL_LIVE_TEST:'NOT_RUN',package:JSON.parse(readFileSync(pkg+'package.json')).version,status:process.exitCode?'FAIL':'PASS',results},null,2));
 child?.kill('SIGTERM');if(child)await new Promise(r=>{if(child.exitCode!==null)r();else child.once('exit',r);});
 if(transport)await transport.close();receiver.closeAllConnections();await new Promise(r=>receiver.close(r));
 writeFileSync(out+'/results.json',JSON.stringify({mode:'INSTALLED_NATIVE_DSH_WITH_REAL_LOCAL_HTTP',MODEL_LIVE_TEST:'NOT_RUN',package:JSON.parse(readFileSync(pkg+'package.json')).version,status:process.exitCode?'FAIL':'PASS',results},null,2));
 console.log('EVIDENCE',out+'/results.json');
}
