/** Full scheduler rehearsal: only the remote model is a labelled HTTP fixture.
 * No official key, official request, public HTTP, or official ledger mutation.
 * Tool decisions below are fixture responses, never real-model quality evidence.
 */
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {spawn} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import http from 'node:http';
import {randomUUID} from 'node:crypto';
import assert from 'node:assert/strict';
import {control,ready} from './client.mjs';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json'));
const missingEvidence=process.argv.includes('--empty-review-evidence');
const claimOnly=process.argv.includes('--claim-without-evidence');
const emptyReview=process.argv.includes('--empty-review-output');
const failedReview=process.argv.includes('--failed-review');
assert.ok([missingEvidence,claimOnly,emptyReview,failedReview].filter(Boolean).length<=1);
const D=R+JSON.parse(readFileSync(R+'.phase3b/recovery.json')).evidence+'/rehearsal-'+Date.now();mkdirSync(D,{recursive:true});
const pkg=L.area+'/dsh-home/profiles/science/node_modules/dsh-lab-science/';
const {serveTransport}=await import(pathToFileURL(pkg+'src/model-transport.mjs'));
const {PersistentModelBudget,createGrant}=await import(pathToFileURL(pkg+'src/model-budget.mjs'));
const proof=JSON.parse(readFileSync(R+'.phase3b/capacity-proof.json'));
const original=new PersistentModelBudget(L.model_ledger);const before=original.snapshot();original.close();
const ledger=D+'/fixture-budget.sqlite';let b=PersistentModelBudget.create(ledger,createGrant({...proof,mode:'OFFLINE_TEST_DOUBLE'}));b.close();
const env={PATH:'/usr/bin:/bin',HOME:L.area+'/home',TMPDIR:L.area+'/tmp',LANG:'en_US.UTF-8'};
let transport,host,runner;const received=[],owners=new Map();
function toolData(body){return body.messages.flatMap(m=>m.content??[]).filter(c=>c.type==='tool_result').flatMap(c=>{try{const text=typeof c.content==='string'?c.content:c.content.find(x=>x.type==='text').text;return [JSON.parse(text).data];}catch{return [];}}).filter(Boolean);}
function answer(body,binding){
 const n=(owners.get(binding.owner)??0)+1;owners.set(binding.owner,n);
 const text=body.messages.filter(m=>m.role==='user').flatMap(m=>m.content).filter(x=>x.type==='text').map(x=>x.text).join('\n');
 const values=toolData(body),project=text.match(/science-[a-f0-9-]+/)?.[0];
 const tool=(name,input)=>({type:'tool_use',id:'rehearsal-'+randomUUID(),name,input});
 if(missingEvidence&&['P3B-02','P3B-05'].includes(binding.case_id))return [{type:'text',text:'LOCAL_HTTP_FIXTURE_ONLY: deliberately incomplete upstream task; no claim, original evidence, or successful computation produced.'}];
 if(claimOnly&&binding.case_id==='P3B-05')return [{type:'text',text:'LOCAL_HTTP_FIXTURE_ONLY: no computation. The author hypothesis contains no original evidence.'}];
 if(emptyReview&&binding.case_id==='P3B-04'&&binding.role==='reviewer')return [{type:'text',text:''}];
 if(binding.case_id==='P3B-01'&&binding.role==='author'&&n===1)return [tool('science_doctor',{}),tool('science_file_fingerprint',{project_id:project,relative_path:'data.csv'}),tool('science_file_fingerprint',{project_id:project,relative_path:'missing-live.csv'})];
 if(binding.case_id==='P3B-02'&&binding.role==='author'){
  if(n===1)return [tool('science_research_plan',{project_id:project,template:'brief',question:'LOCAL_HTTP_FIXTURE_ONLY：合成流程排练；不检索公共服务。',gene:'TP53',taxon:9606}),tool('science_research_history',{project_id:project})];
  if(n===2){const task=values.find(x=>x.id?.startsWith('ResearchTask-'));return [tool('science_claim_register',{project_id:project,task_id:task.id,text:'LOCAL_HTTP_FIXTURE_ONLY：假说尚未获得证据，不作科学结论。',category:'HYPOTHESIS',validation_questions:['Which original public evidence would support this claim?']})];}
 }
 if(binding.case_id==='P3B-05'){
  if(n===1){const id=text.match(/AnalysisRecipe-[a-f0-9]+/)?.[0];assert.ok(id,'actual prepared recipe required');return [tool('science_execute',{project_id:project,recipe_id:id,request_key:'rehearsal-'+randomUUID()})];}
  if(n===2){const run=values.find(x=>x.run_id&&x.request_status==='succeeded');assert.ok(run,'real kernel run required');return [tool('science_reproduce',{project_id:project,run_id:run.run_id,request_key:'rehearsal-'+randomUUID()})];}
 }
 if(binding.case_id==='P3B-06'){
  const ids=[...new Set(text.match(/case-\d\d/g)??[])];return [{type:'text',text:JSON.stringify(ids.map(case_id=>({case_id,assessment:'INSUFFICIENT',locator:'LOCAL_HTTP_FIXTURE',limitations:['Engineering rehearsal, not semantic evaluation']})))}];
 }
 return [{type:'text',text:'LOCAL_HTTP_FIXTURE_ONLY：流程排练，模型未测试。保留错误、合成计算限制及原始证据。'}];
}
function sse(blocks){const events=[{type:'message_start',message:{id:'rehearsal-'+randomUUID(),model:'deepseek-flash',usage:{input_tokens:200,output_tokens:0}}}];for(const [index,block] of blocks.entries()){
 if(block.type==='tool_use')events.push({type:'content_block_start',index,content_block:{...block,input:{}}},{type:'content_block_delta',index,delta:{type:'input_json_delta',partial_json:JSON.stringify(block.input)}});
 else events.push({type:'content_block_start',index,content_block:{type:'text',text:''}},{type:'content_block_delta',index,delta:{type:'text_delta',text:block.text}});
 events.push({type:'content_block_stop',index});
 }events.push({type:'message_delta',delta:{stop_reason:blocks.some(x=>x.type==='tool_use')?'tool_use':'end_turn'},usage:{output_tokens:60}},{type:'message_stop'});return events.map(x=>'event: '+x.type+'\ndata: '+JSON.stringify(x)+'\n\n').join('');}
const receiver=http.createServer(async(req,res)=>{try{let raw='';for await(const x of req)raw+=x;const event=transport.ledger.snapshot().events.findLast(x=>x.event==='TRANSPORT_DISPATCH');const binding=JSON.parse(event.detail).binding??JSON.parse(transport.ledger.snapshot().events.findLast(x=>x.event==='TRANSPORT_BOUND').detail);const body=JSON.parse(raw);received.push({binding,body,mode:'LOCAL_HTTP_FIXTURE_ONLY'});if(binding.role==='cancel')return;if(failedReview&&binding.case_id==='P3B-04'&&binding.role==='reviewer'){res.writeHead(503,{'content-type':'application/json'}).end('{"error":{"type":"owned_review_failure"}}');return;}res.writeHead(200,{'content-type':'text/event-stream'}).end(sse(answer(body,binding)));}catch(e){received.push({fixture_failure:e.stack});res.writeHead(500).end('OWNED_FIXTURE_FAILED');}});
const done=p=>new Promise(resolve=>p.once('exit',(code,signal)=>resolve({code,signal})));
const result={mode:'LOCAL_HTTP_FIXTURE_WORKFLOW_REHEARSAL',scenario:missingEvidence?'MISSING_REVIEW_EVIDENCE':claimOnly?'CLAIM_WITHOUT_ORIGINAL_EVIDENCE':emptyReview?'EMPTY_REVIEW_OUTPUT':failedReview?'FAILED_REVIEW':'COMPLETE_REVIEW_EVIDENCE',MODEL_LIVE_TEST:'NOT_RUN',status:'FAIL'};
try{
 await new Promise((resolve,reject)=>{receiver.once('error',reject);receiver.listen(19002,'127.0.0.1',resolve);});
 transport=await serveTransport({mode:'OFFLINE_TEST_DOUBLE',ledger,proof,socket:L.area+'/model.sock',receiver:'http://127.0.0.1:19002/anthropic/v1/messages',evidence:D+'/transport'},'OWNED_SYNTHETIC_AUTH_ONLY');
 host=spawn('/usr/bin/python3',[R+'scripts/phase3b/host.py','start','workflow-rehearsal',L.area+'/unrelated'],{env,stdio:['ignore','pipe','pipe']});let logs='';for(const stream of [host.stdout,host.stderr])stream.on('data',x=>logs+=x);await ready(45000);
 mkdirSync(D+'/workflow');runner=spawn(L.node,[R+'tests/phase3b/live-workflow.mjs',D+'/workflow','--local-rehearsal'],{env,stdio:['ignore','pipe','pipe']});for(const stream of [runner.stdout,runner.stderr])stream.on('data',x=>logs+=x);
 const exit=await done(runner);writeFileSync(D+'/process.log',logs);const state=JSON.parse(readFileSync(D+'/workflow/results.json'));result.scheduler_exit=exit;result.workflow=state;
 assert.equal(exit.code,failedReview?1:0,state.stop_reason);assert.equal(state.rows.filter(x=>x.case_id==='P3B-06').length,failedReview?0:12);
 assert.ok(state.rows.find(x=>x.label==='P3B-01-first-loop')?.tool_loop_observed);
 if(missingEvidence||claimOnly){
  assert.ok(state.rows.some(x=>x.case_id==='P3B-04'&&x.reason==='REVIEW_ORIGINAL_EVIDENCE_REQUIRED'&&x.status==='FAILED'));
  assert.equal(received.filter(x=>x.binding?.case_id==='P3B-04').length,0,'empty evidence must cause zero actual Reviewer or revision HTTP sends');
  assert.equal(transport.ledger.snapshot().requests.filter(x=>x.case_id==='P3B-04').length,0,'empty evidence must not reserve model budget');
  assert.ok(!state.sessions.some(x=>x.sessionId.startsWith('live-p3b-04-')),'no empty-review session should be created');
  result.missing_evidence_guard={status:'PASS',local_receiver_requests:0,local_reservations:0,required_case_status:'FAILED_PREREQUISITE',independent_challenge_rows:12};
  if(claimOnly)assert.ok(state.rows.find(x=>x.label==='reviewer-evidence-missing').claim_bundles>0,'nonempty claim bundle must not substitute for original evidence');
 }else if(emptyReview||failedReview){
  assert.ok(state.rows.some(x=>x.reason==='COMPLETED_REVIEW_REQUIRED'&&x.status==='FAILED'));
  const sends=received.filter(x=>x.binding?.case_id==='P3B-04');
  assert.equal(sends.length,1);assert.equal(sends[0].binding.role,'reviewer');
  assert.equal(transport.ledger.snapshot().requests.filter(x=>x.case_id==='P3B-04').length,1);
  assert.ok(!state.rows.some(x=>x.label==='P3B-04-author-revision'));
  if(failedReview){assert.equal(state.stop_reason,'BUDGET_OR_AUTH_STOP');assert.equal(transport.ledger.snapshot().requests.filter(x=>x.case_id==='P3B-04')[0].status,'U');}
  result.review_completion_guard={status:'PASS',reviewer_requests:1,revision_requests:0,reason:'COMPLETED_REVIEW_REQUIRED',unknown_retained:failedReview};
 }else{
  assert.ok(!state.rows.some(x=>x.status==='FAILED'));
  assert.ok(received.some(x=>x.binding?.role==='reviewer'&&JSON.stringify(x.body).includes('reviewed_code')));
  assert.ok(received.some(x=>x.binding?.case_id==='P3B-02'&&JSON.stringify(x.body).includes('RECORD_INDEX')),'structured history projection reached actual native provider');
 }
 if(!failedReview)assert.equal(state.cancellation.actual_dispatch_observed,true);
 assert.ok(received.filter(x=>x.binding?.role==='reviewer').every(x=>x.body.tools.length===0));
 assert.ok(!received.some(x=>JSON.stringify(x.body).includes('Full output saved to')),'host truncation footer must not be sent');
 assert.ok(!received.some(x=>x.fixture_failure));result.status='PASS';
}catch(e){result.error=e.stack;process.exitCode=1;console.error(e.message);}
finally{
 if(runner&&runner.exitCode===null)runner.kill('SIGTERM');
 if(host&&host.exitCode===null){const exited=done(host);host.kill('SIGTERM');await exited;}
 if(transport)await transport.close();await new Promise(resolve=>receiver.close(resolve));
 const original=new PersistentModelBudget(L.model_ledger);const after=original.snapshot();original.close();assert.deepEqual(after,before);result.official_ledger_unchanged=true;
 writeFileSync(D+'/receiver.json',JSON.stringify(received,null,2));writeFileSync(D+'/results.json',JSON.stringify(result,null,2));
 const restore=spawn('/usr/bin/python3',[R+'scripts/phase3b/configure-profile.py'],{env,stdio:'ignore'});await done(restore);console.log(D,result.status);
}
