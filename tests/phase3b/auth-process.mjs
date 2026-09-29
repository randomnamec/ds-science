/** Synthetic key over anonymous pipe to a real separate authentication process.
 * Crash it after actual native DSH HTTP dispatch; reopen same fixture ledger.
 */
import {spawn} from 'node:child_process';import http from 'node:http';import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync,existsSync,unlinkSync} from 'node:fs';import {pathToFileURL} from 'node:url';
import {control,ready} from './client.mjs';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json')),C=JSON.parse(readFileSync(R+'.phase3b/continuation.json'));
const D=R+C.evidence+'/auth-process-'+Date.now();mkdirSync(D,{recursive:true});const pkg=L.area+'/dsh-home/profiles/science/node_modules/dsh-lab-science/';
const {PersistentModelBudget:B,createGrant}=await import(pathToFileURL(pkg+'src/model-budget.mjs'));
const {ipc}=await import(pathToFileURL(pkg+'src/model-native.mjs'));const proof=JSON.parse(readFileSync(R+'.phase3b/capacity-proof.json'));
const path=D+'/budget.sqlite';B.create(path,createGrant({...proof,mode:'OFFLINE_TEST_DOUBLE'})).close();
const config={mode:'OFFLINE_TEST_DOUBLE',ledger:path,proof,socket:L.area+'/model.sock',receiver:'http://127.0.0.1:19002/anthropic/v1/messages',evidence:D+'/transport'};writeFileSync(D+'/config.json',JSON.stringify(config));
const env={PATH:'/usr/bin:/bin',HOME:L.area+'/home',LANG:'en_US.UTF-8',PYTHONDONTWRITEBYTECODE:'1'};let auth,host,log='',received=0,synthetic=false;
const receiver=http.createServer(async(req,res)=>{for await(const x of req){}received++;synthetic=req.headers['x-api-key']==='OWNED_SYNTHETIC_AUTH_ONLY';});await new Promise(r=>receiver.listen(19002,'127.0.0.1',r));
async function spawnAuth(){auth=spawn(L.node,[pkg+'src/model-transport.mjs',D+'/config.json','3'],{env,stdio:['ignore','pipe','pipe','pipe']});auth.stdout.on('data',x=>log+=x);auth.stderr.on('data',x=>log+=x);auth.stdio[3].end('OWNED_SYNTHETIC_AUTH_ONLY');for(let i=0;i<200;i++){if(existsSync(config.socket))return;await new Promise(r=>setTimeout(r,25));}throw Error('AUTH_START_TIMEOUT');}
const result={mode:'SYNTHETIC_SEPARATE_AUTH_PROCESS_REAL_NATIVE_DSH',MODEL_LIVE_TEST:'NOT_RUN'};
try{
 await spawnAuth();host=spawn('/usr/bin/python3',[R+'scripts/phase3b/host.py','start','unblock-auth-process',L.area+'/unrelated'],{env,stdio:['ignore','pipe','pipe']});host.stdout.on('data',x=>log+=x);host.stderr.on('data',x=>log+=x);await ready(45000);
 const pending=control({op:'native-model'});for(let i=0;i<200&&!received;i++)await new Promise(r=>setTimeout(r,25));assert.equal(received,1);assert.equal(synthetic,true);
 auth.kill('SIGKILL');await new Promise(r=>auth.once('exit',r));const response=await pending;assert.equal(response.status,'denied_or_failed');
 if(existsSync(config.socket))unlinkSync(config.socket);await spawnAuth();const state=JSON.parse((await ipc(config.socket,'/status',{})).raw);assert.equal(state.budget.unknown_reserved_USD,'0.316972800');
 const n=received;assert.equal((await control({op:'native-model'})).status,'denied_or_failed');assert.equal(received,n);assert.ok(!log.includes('OWNED_SYNTHETIC_AUTH_ONLY'));
 Object.assign(result,{status:'PASS',key_channel:'anonymous pipe fd3; no argv/env',host_and_kernel_key_environment:'ABSENT_BY_WHITELIST',receiver_count:received,after_reopen_extra_requests:0,budget:state.budget});
}catch(e){result.status='FAIL';result.error=e.stack;process.exitCode=1;}
finally{for(const p of [host,auth])if(p&&p.exitCode===null){p.kill('SIGTERM');await new Promise(r=>p.once('exit',r));}receiver.closeAllConnections();await new Promise(r=>receiver.close(r));writeFileSync(D+'/runtime.log',log);writeFileSync(D+'/results.json',JSON.stringify(result,null,2));console.log(result.status,D+'/results.json');}
