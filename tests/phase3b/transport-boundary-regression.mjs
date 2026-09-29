/** Additional byte/in-transaction fault cases for the installed auth component.
 * Local IPC and real loopback HTTP only; no official credential or network.
 */
import assert from 'node:assert/strict';
import http from 'node:http';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json'));
const ref=JSON.parse(readFileSync(R+'.phase3b/live-remediation.json'));
const D=R+ref.relay_continuation+'/transport-boundaries-'+Date.now();mkdirSync(D);
const pkg=L.area+'/dsh-home/profiles/science/node_modules/dsh-lab-science/';
const {serveTransport,digest}=await import(pathToFileURL(pkg+'src/model-transport.mjs'));
const {PersistentModelBudget,createGrant,MODEL_ROUTE}=await import(pathToFileURL(pkg+'src/model-budget.mjs'));
const proof=JSON.parse(readFileSync(R+'.phase3b/capacity-proof.json')),before=readFileSync(L.model_ledger);
const b=PersistentModelBudget.create(D+'/fixture.sqlite',createGrant({...proof,mode:'OFFLINE_TEST_DOUBLE'}));b.close();
const socket=L.area+'/tmp/boundary-'+process.pid+'.sock',received=[],rows=[];let transport;
const receiver=http.createServer(async(req,res)=>{const chunks=[];for await(const c of req)chunks.push(c);const bytes=Buffer.concat(chunks);received.push({sha256:digest(bytes),body:bytes.toString('utf8')});res.writeHead(200,{'content-type':'text/event-stream'}).end([{type:'message_start',message:{id:'owned-boundary',model:'deepseek-flash',usage:{input_tokens:20,output_tokens:0}}},{type:'message_delta',delta:{stop_reason:'end_turn'},usage:{output_tokens:2}},{type:'message_stop'}].map(e=>'data: '+JSON.stringify(e)+'\n\n').join(''));});
async function ipc(op,payload,pattern='whole',malformed=false){const bytes=Buffer.from(JSON.stringify(payload));if(malformed){const at=bytes.indexOf(Buffer.from('中'));assert.ok(at>=0);bytes[at]=0xff;}
 return await new Promise((resolve,reject)=>{const req=http.request({socketPath:socket,path:op,method:'POST',headers:{'content-type':'application/json'}},res=>{let text='';res.setEncoding('utf8');res.on('data',x=>text+=x);res.on('end',()=>resolve({status:res.statusCode,text}));});req.on('error',reject);let i=0,seed=407;
  function send(){if(i===bytes.length)return req.end();seed=(seed*1664525+1013904223)>>>0;const length=pattern==='byte'?1:pattern==='random'?1+seed%23:bytes.length;const next=Math.min(i+length,bytes.length);req.write(bytes.subarray(i,next));i=next;setImmediate(send);}send();});}
function payload(id){return {endpoint:MODEL_ROUTE.endpoint,body:JSON.stringify({model:'deepseek-flash',max_tokens:2000,messages:[{role:'user',content:[{type:'text',text:'中文 🧬 四字节字符 / newline\n quotation" slash\\'}]}],system:'Owned fixture',tools:[],thinking:{type:'disabled'},stream:true}),owner:'owned-boundary',caseId:'P3B-06',role:'reviewer',logicalId:id};}
const result={status:'FAIL',mode:'INSTALLED_AUTH_COMPONENT_LOCAL_HTTP_FAULT_TEST','MODEL_LIVE_TEST':'NOT_RUN',rows};
try{
 await new Promise(r=>receiver.listen(19002,'127.0.0.1',r));
 transport=await serveTransport({mode:'OFFLINE_TEST_DOUBLE',ledger:D+'/fixture.sqlite',proof,socket,receiver:'http://127.0.0.1:19002/anthropic/v1/messages',evidence:D+'/transport'},'OWNED_SYNTHETIC_AUTH_ONLY');
 for(const pattern of ['whole','byte','random']){const p=payload(pattern),prior=received.length;const prep=await ipc('/prepare',p,pattern);assert.equal(prep.status,200);const sent=await ipc('/send',{...p,permit:JSON.parse(prep.text).permit},pattern);assert.equal(sent.status,200);assert.equal(received.length,prior+1);assert.equal(received.at(-1).body,p.body);const bound=transport.ledger.snapshot().events.findLast(e=>e.event==='TRANSPORT_BOUND');assert.equal(JSON.parse(bound.detail).body_sha256,received.at(-1).sha256);rows.push({pattern,result:'PASS',exact_body:true,fixed_seed:pattern==='random'?407:null});}
 let n=received.length,count=transport.ledger.snapshot().request_count;
 const bad=await ipc('/prepare',payload('invalid'),'byte',true);assert.equal(bad.status,409);assert.equal(received.length,n);assert.equal(transport.ledger.snapshot().request_count,count);rows.push({pattern:'invalid UTF8',result:'PASS',new_reservations:0,new_http:0});
 const p=payload('consume-write-failure'),prep=await ipc('/prepare',p);assert.equal(prep.status,200);
 transport.ledger.db.exec("CREATE TEMP TRIGGER fixture_fail_dispatch BEFORE INSERT ON events WHEN NEW.event='TRANSPORT_DISPATCH' BEGIN SELECT RAISE(ABORT,'OWNED_DISPATCH_WRITE_FAILURE'); END;");
 const sent=await ipc('/send',{...p,permit:JSON.parse(prep.text).permit});assert.equal(sent.status,409);assert.equal(received.length,n);assert.ok(!transport.ledger.snapshot().events.some(e=>e.event==='TRANSPORT_DISPATCH'&&e.request_id===JSON.parse(prep.text).id));
 rows.push({pattern:'BOUND then DISPATCH transaction write failure',result:'PASS',new_http:0,dispatch_intent_rolled_back:true,reservation_retained:true});
 result.status='PASS';
}catch(e){result.error=e.stack;process.exitCode=1;}
finally{if(transport)await transport.close();receiver.closeAllConnections();await new Promise(r=>receiver.close(r));assert.deepEqual(readFileSync(L.model_ledger),before);result.official_ledger_bytes_unchanged=true;result.official_requests_added=0;writeFileSync(D+'/receiver.json',JSON.stringify(received,null,2));writeFileSync(D+'/result.json',JSON.stringify(result,null,2));console.log(D,result.status);}
