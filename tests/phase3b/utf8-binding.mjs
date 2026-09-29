/** Regression for chunk boundaries inside non-ASCII JSON. Synthetic auth only. */
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import http from 'node:http';
import assert from 'node:assert/strict';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json'));
const D=R+JSON.parse(readFileSync(R+'.phase3b/live-remediation.json')).evidence+'/utf8-'+Date.now();mkdirSync(D,{recursive:true});
const socket=L.area+'/tmp/utf8-'+process.pid+'.sock';
const pkg=L.area+'/dsh-home/profiles/science/node_modules/dsh-lab-science/';
const {serveTransport,digest}=await import(pathToFileURL(pkg+'src/model-transport.mjs'));
const {PersistentModelBudget,createGrant,MODEL_ROUTE}=await import(pathToFileURL(pkg+'src/model-budget.mjs'));
const proof=JSON.parse(readFileSync(R+'.phase3b/capacity-proof.json'));
let b=PersistentModelBudget.create(D+'/fixture.sqlite',createGrant({...proof,mode:'OFFLINE_TEST_DOUBLE'}));b.close();
let original=new PersistentModelBudget(L.model_ledger);const before=original.snapshot();original.close();
const received=[];let transport;
const receiver=http.createServer(async(req,res)=>{const chunks=[];for await(const c of req)chunks.push(c);received.push(Buffer.concat(chunks).toString('utf8'));res.writeHead(200,{'content-type':'text/event-stream'}).end([
 {type:'message_start',message:{id:'utf8-fixture',model:'deepseek-flash',usage:{input_tokens:20,output_tokens:0}}},
 {type:'message_delta',delta:{stop_reason:'end_turn'},usage:{output_tokens:2}},
 {type:'message_stop'},
].map(x=>'data: '+JSON.stringify(x)+'\n\n').join(''));});
function ipc(op,p,split=false){return new Promise((resolve,reject)=>{const req=http.request({socketPath:socket,method:'POST',path:op,headers:{'content-type':'application/json'}},res=>{let text='';res.setEncoding('utf8');res.on('data',x=>text+=x);res.on('end',()=>resolve({status:res.statusCode,text}));});req.on('error',reject);const wire=Buffer.from(JSON.stringify(p));if(split){const index=wire.indexOf(Buffer.from('中'));assert.ok(index>=0);req.write(wire.subarray(0,index+1));setTimeout(()=>req.end(wire.subarray(index+1)),40);}else req.end(wire);});}
const result={mode:'LOCAL_HTTP_FIXTURE_UTF8_CHUNK_BOUNDARY',MODEL_LIVE_TEST:'NOT_RUN'};
try{
 await new Promise(resolve=>receiver.listen(19002,'127.0.0.1',resolve));
 transport=await serveTransport({mode:'OFFLINE_TEST_DOUBLE',ledger:D+'/fixture.sqlite',proof,socket,receiver:'http://127.0.0.1:19002/anthropic/v1/messages',evidence:D+'/transport'},'OWNED_SYNTHETIC_AUTH_ONLY');
 const body=JSON.stringify({model:'deepseek-flash',max_tokens:2000,messages:[{role:'user',content:[{type:'text',text:'中文审查：仅合成证据。'}]}],system:'Owned fixture',tools:[],thinking:{type:'disabled'},stream:true});
 const payload={endpoint:MODEL_ROUTE.endpoint,body,owner:'utf8-fixture',caseId:'P3B-06',role:'reviewer',logicalId:'utf8-boundary'};
 const prepared=await ipc('/prepare',payload,true);assert.equal(prepared.status,200);
 const sent=await ipc('/send',{...payload,permit:JSON.parse(prepared.text).permit});
 Object.assign(result,{prepare_status:prepared.status,send_status:sent.status,receiver_count:received.length,body_sha256:digest(body),bound_body_sha256:JSON.parse(transport.ledger.snapshot().events.find(x=>x.event==='TRANSPORT_BOUND').detail).body_sha256});
 if(process.argv.includes('--expect-fixed')){assert.equal(sent.status,200);assert.equal(received.length,1);assert.equal(received[0],body);assert.equal(result.body_sha256,result.bound_body_sha256);result.status='PASS';}
 else{assert.equal(sent.status,409);assert.equal(received.length,0);assert.notEqual(result.body_sha256,result.bound_body_sha256);result.status='ORIGINAL_BUG_REPRODUCED';}
}catch(e){result.status='FAIL';result.error=e.stack;process.exitCode=1;}
finally{if(transport)await transport.close();await new Promise(resolve=>receiver.close(resolve));original=new PersistentModelBudget(L.model_ledger);assert.deepEqual(original.snapshot(),before);original.close();result.official_ledger_unchanged=true;writeFileSync(D+'/results.json',JSON.stringify(result,null,2));console.log(D,result.status);}
