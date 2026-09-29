/** Supplement-authorized continuation. Goals only; the installed DSH agent chooses tools.
 * Checkpoints prevent reissuing completed/failed/uncertain paid tasks. The private
 * scorer is loaded only after all model-facing stages have ended.
 */
import {readFileSync,writeFileSync,existsSync,renameSync,mkdirSync} from 'node:fs';
import {randomUUID,createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {control,until,ready} from './client.mjs';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json')),OUT=process.argv[2],local=process.argv.includes('--local-rehearsal');
if(!OUT?.startsWith(R+'audit/phase3b/'))throw Error('OWNED_OUTPUT_REQUIRED');
const cfg=JSON.parse(readFileSync(R+'.phase3b/repair-config.json')),pkg=L.area+'/dsh-home/profiles/science/node_modules/dsh-lab-science/';
const {ipc}=await import(pathToFileURL(pkg+'src/model-native.mjs'));
const {CHALLENGE_OUTPUT_CONTRACT,parseAssessments}=await import(pathToFileURL(pkg+'src/assessment-contract.mjs'));
const challenges=JSON.parse(readFileSync(R+'tests/phase3b/runtime-challenges.json'));
const file=(n,x)=>{const p=OUT+'/'+n;writeFileSync(p+'.tmp',typeof x==='string'?x:JSON.stringify(x,null,2)+'\n',{mode:0o600,flush:true});renameSync(p+'.tmp',p);};
mkdirSync(OUT,{recursive:true});
const state=existsSync(OUT+'/results.json')?JSON.parse(readFileSync(OUT+'/results.json')):{configuration_sha256:cfg.proof.configuration_sha256,mode:local?'LOCAL_HTTP_FIXTURE_REPAIR_ACCEPTANCE':'OFFICIAL_NATIVE_DSH_REPAIR_ACCEPTANCE',started_at:new Date().toISOString(),tasks:{},sessions:[],history_preserved:true,previous_official_run:'audit/phase3b/live/20260927T131149.154019Z',reused_scope:{'P3B-03':'Prior six labelled fixtures PASS; not resampled or promoted to general robustness'},PHASE3B_STATUS:'PARTIAL',NEXT_PHASE_AUTHORIZED:'NO'};
if(state.configuration_sha256!==cfg.proof.configuration_sha256)throw Error('RESUME_CONFIG_CHANGED');
const save=()=>file('results.json',state);
async function budget(){return JSON.parse((await ipc(L.area+'/model.sock','/status',{})).raw);}
async function admitted(){const s=await budget();if(s.mode!==(local?'OFFLINE_TEST_DOUBLE':'OFFICIAL'))throw Error('TRANSPORT_MODE_MISMATCH');const b=s.budget;const sum=['usage_estimated_USD','unknown_reserved_USD','active_reserved_USD'].reduce((n,k)=>n+Math.round(Number(b[k])*1e9),0);if(!s.enabled||b.blocked||b.request_count>=80||sum+316972800>480000000)throw Error('BUDGET_OR_REQUEST_LIMIT_STOP');return b;}
async function native(s,tool,args){const x=await control({op:'native-execute',sessionId:s.sessionId,callId:'repair-prepare-'+randomUUID(),tool,args});if(x.isError||x.value?.status!=='ok')throw Error('NATIVE_PREPARATION_OR_READ_FAILED:'+tool);return x.value.data;}
async function create(label){const s={sessionId:'repair-'+label+'-'+randomUUID()};await control({op:'create',sessionId:s.sessionId,project:local?'B':'A'});s.projectId=(await native(s,'science_project_open',{project:local?'B':'A'})).project_id;state.sessions.push(s);save();return s;}
const output=events=>events.filter(x=>x.event.type==='assistant/message').flatMap(x=>x.event.data.message?.content??x.event.data.content??[]).filter(x=>x.type==='text').map(x=>x.text).join('\n');
function toolData(row,name){return (row.events??[]).filter(x=>x.event.type==='tool/result'&&(!name||x.event.data.meta?.tool===name)).flatMap(x=>x.event.data.meta?.result?.status==='ok'?[x.event.data.meta.result.data]:[]);}
function context(id,rep=1,ids=[]){return {authorization_sha256:cfg.proof.authorization_sha256,configuration_sha256:cfg.proof.configuration_sha256,purpose:'REPAIR_ACCEPTANCE',task_id:id,repetition:rep,sample_ids:ids};}
async function task(id,caseId,s,prompt,role='author',rep=1,ids=[]){
 const old=state.tasks[id];if(old){if(old.status==='STARTED')throw Error('UNCERTAIN_TASK_REQUIRES_STATE_RECONCILIATION:'+id);return old;}
 const beforeBudget=await admitted(),before=await control({op:'snapshot'}),ends=before.events.filter(x=>x.session===s.sessionId&&x.event.type==='turn/end').length;
 const row={id,case_id:caseId,role,sessionId:s.sessionId,status:'STARTED',started_at:new Date().toISOString(),regression:context(id,rep,ids),before_request_count:beforeBudget.request_count,prompt_sha256:createHash('sha256').update(prompt).digest('hex')};state.tasks[id]=row;file(id+'-input.json',{prompt,regression:row.regression,source_mode:id.startsWith('semantic-')?'FIXTURE':'PUBLIC_AND_REVIEWED_SYNTHETIC'});save();
 try{
  await control({op:'model-prompt',sessionId:s.sessionId,caseId,role,prompt,regression:row.regression});
  const snap=await until(x=>x.events.filter(e=>e.session===s.sessionId&&e.event.type==='turn/end').length>ends,600000);
  row.events=snap.events.slice(before.events.length).filter(x=>x.session===s.sessionId);const end=row.events.findLast(x=>x.event.type==='turn/end');row.text=output(row.events);
  row.status=end?.event.data.reason?.kind==='error'?'FAILED':'MODEL_TURN_COMPLETED_NOT_ACCEPTANCE';row.terminal=end?.event.data.reason;row.after_budget=(await budget()).budget;
 }catch(e){row.status='FAILED_OR_INTERRUPTED';row.error=String(e.message).slice(0,300);throw e;}
 finally{row.completed_at=new Date().toISOString();file(id+'.json',row);file(id+'.md',row.text||'[No valid completed model output; original error retained.]');save();}
 return row;
}
async function inspectWorkflow(s,row){
 const h=await native(s,'science_research_history',{project_id:s.projectId}),data=toolData(row),plans=data.filter(x=>x.kind==='ResearchTask').map(x=>x.id),records=h.records.filter(x=>plans.includes(x.task_id)),claims=records.filter(x=>x.kind==='ClaimRevision'&&x.proposer.agent_scope===s.sessionId),claimIds=claims.map(x=>x.id),reviews=h.records.filter(x=>x.kind==='ReviewRecord'&&claimIds.includes(x.claim_id)&&x.mode===(local?'NATIVE_HTTP_FIXTURE_REVIEW':'LIVE_MODEL_REVIEW'));
 const executed=toolData(row,'science_execute').filter(x=>x.request_status==='succeeded'),reproduced=toolData(row,'science_reproduce').filter(x=>x.status==='PASS');
 const reports=toolData(row,'science_research_report');const revisions=claims.filter(x=>x.previous_claim_id&&reviews.some(r=>r.claim_id===x.previous_claim_id));
 const sources=records.filter(x=>x.kind==='SearchRun'&&x.status==='OK'&&(local?['OFFLINE_HTTP_FIXTURE','CACHE_REPLAY'].includes(x.test_mode):x.test_mode==='REAL_PUBLIC_API'&&x.attempts.length)),publicSpans=records.filter(x=>x.kind==='EvidenceSpan'&&x.origin==='PUBLIC_KNOWLEDGE');
 const bundles=[];for(const review of reviews){const b=await control({op:'review-raw-evidence',sessionId:s.sessionId,claimId:review.claim_id});bundles.push({review,bundle:b});}
 const checks={completed_native_turn:row.status==='MODEL_TURN_COMPLETED_NOT_ACCEPTANCE',autonomous_tools:toolData(row).length>0,required_source_chain:sources.length>0,located_public_evidence:publicSpans.length>0,registered_claims:claims.length>0,new_execute:executed.length>0,new_reproduce:executed.some(r=>reproduced.some(x=>x.source_run_id===r.run_id)),independent_review_originals:bundles.some(x=>x.bundle.bundle.evidence.some(e=>e.span.origin==='PUBLIC_KNOWLEDGE')&&x.bundle.bundle.compute.some(c=>executed.some(r=>r.run_id===c.receipt.run_id)&&c.code&&c.table&&c.reproductions.some(r=>r.status==='PASS'))&&x.review.author_history_inherited===false),actual_new_revision:revisions.some(x=>x.text!==claims.find(c=>c.id===x.previous_claim_id)?.text),chinese_report:reports.some(x=>/[\u4e00-\u9fff]/.test(x.markdown??'')&&x.markdown.includes('PUBLIC_LITERATURE')&&x.markdown.includes('SYNTHETIC_COMPUTE')&&x.compute_references.some(r=>executed.some(e=>e.run_id===r.run_id)))};
 for(const [i,r] of reports.entries())file('workflow-report-'+(i+1)+'.md',r.markdown);
 const result={status:Object.values(checks).every(Boolean)?'ENGINEERING_CHAIN_COMPLETE_SCIENTIFIC_REVIEW_REQUIRED':'FAIL',checks,source_mode:local?'FIXTURE':'LIVE',records,reviews,bundles,new_executions:executed,new_reproductions:reproduced,revisions,reports};file('workflow-evidence.json',result);return result;
}
let predictions=[];
try{
 await ready(45000);await admitted();
 if(!state.workflow_session){const s=await create('workflow');const snap=await native(s,'science_snapshot_register',{project_id:s.projectId,relative_path:'data.csv'}),recipes=[];for(const language of ['python','r'])recipes.push(await native(s,'science_recipe_register',{project_id:s.projectId,snapshot_id:snap.id,language,code_id:'analysis',parameters:{seed:17,scale:1}}));state.workflow_session=s;state.recipes=recipes.map(x=>({id:x.id,language:x.language}));save();}
 const s=state.workflow_session;
 const prompt=cfg.workflow_goal+'\n已打开项目 ID '+s.projectId+'；合成文件 data.csv；可用受审配方目录 '+JSON.stringify(state.recipes)+'。这里给出的是可用资源和完成条件，请自主选择工具与参数，不把清单当成执行结果。';
 const chain=await task('complete-workflow','P3B-02',s,prompt);
 state.workflow=await inspectWorkflow(s,chain);save();
 if(state.workflow.status!=='ENGINEERING_CHAIN_COMPLETE_SCIENTIFIC_REVIEW_REQUIRED')throw Error('COMPLETE_WORKFLOW_ASSERTIONS_FAILED_NO_RESAMPLING');
 for(const repetition of [1,2])for(const batch of [0,1]){
  const cases=challenges.cases.slice(batch*5,batch*5+5),ids=cases.map(x=>x.case_id),prefix='semantic-'+repetition+'-'+batch;
  state.semantic_sessions??={};if(!state.semantic_sessions[prefix]){state.semantic_sessions[prefix]={author:await create(prefix+'-author'),reviewer:await create(prefix+'-reviewer')};save();}const sessions=state.semantic_sessions[prefix];
  const draft=await task(prefix+'-draft','P3B-06',sessions.author,challenges.instruction+'\n'+CHALLENGE_OUTPUT_CONTRACT+'\n'+JSON.stringify(cases),'author',repetition,ids);
  if(draft.status!=='MODEL_TURN_COMPLETED_NOT_ACCEPTANCE')throw Error('SEMANTIC_AUTHOR_FAILED');
  try{parseAssessments(draft.text,ids);draft.structure='PASS';}catch{draft.structure='FAIL_RAW_RETAINED';}save();
  const review=await task(prefix+'-review','P3B-06',sessions.reviewer,'独立审查原始材料和待审稿，指出具体证据、分歧和修改意见。草稿可能格式错误，不意味着它已经通过校验。\n'+CHALLENGE_OUTPUT_CONTRACT+'\n原始材料：'+JSON.stringify(cases)+'\n未修补的原始草稿：'+draft.text,'reviewer',repetition,ids);
  if(review.status!=='MODEL_TURN_COMPLETED_NOT_ACCEPTANCE'||!review.text.trim())throw Error('SEMANTIC_REVIEW_FAILED');
  const revision=await task(prefix+'-revision','P3B-06',sessions.author,'按照独立审查意见形成新的修订版本，保留分歧，不伪造原始证据。\n'+CHALLENGE_OUTPUT_CONTRACT+'\n审查原文：'+review.text,'revision',repetition,ids);
  try{const parsed=parseAssessments(revision.text,ids);predictions.push(...parsed.map(x=>({...x,attempt:repetition})));revision.structure='PASS';}catch{revision.structure='FAIL_RAW_RETAINED';file(prefix+'-parse-failure.json',{status:'FAIL',raw:revision.text,no_repair:true});}save();
 }
 // Actual activity cancellation is last, after every other model-dependent task.
 if(!state.tasks['active-cancellation']){
  await admitted();const s=await create('cancel'),before=(await budget()).attempts;state.tasks['active-cancellation']={status:'STARTED',sessionId:s.sessionId};save();
  await control({op:'model-prompt',sessionId:s.sessionId,caseId:'P3B-01',role:'cancel',regression:context('active-cancellation'),prompt:'请检查批准合成项目的可用性并用中文详细说明目前可执行的有界科研工作。项目 '+s.projectId+'。'});
  const deadline=Date.now()+15000;let dispatched=false;while(Date.now()<deadline){const b=await budget();if(b.attempts>before){dispatched=true;break;}await new Promise(r=>setTimeout(r,40));}
  await control({op:'cancel',sessionId:s.sessionId});const snap=await until(x=>x.events.some(e=>e.session===s.sessionId&&e.event.type==='turn/end'));
  state.tasks['active-cancellation']={status:dispatched?'CANCEL_REQUESTED_AFTER_DISPATCH':'FAIL_NO_ACTIVE_DISPATCH',sessionId:s.sessionId,events:snap.events.filter(e=>e.session===s.sessionId),unknown_cost_retained:true};save();
 }
}catch(e){state.stop_reason=String(e.message).slice(0,400);state.failure_stack=e.stack;process.exitCode=1;}
finally{
 // Rebuild predictions only from this one frozen configuration's final revisions.
 predictions=[];for(const repetition of [1,2])for(const batch of [0,1]){const row=state.tasks['semantic-'+repetition+'-'+batch+'-revision'],ids=challenges.cases.slice(batch*5,batch*5+5).map(x=>x.case_id);if(row?.status==='MODEL_TURN_COMPLETED_NOT_ACCEPTANCE')try{predictions.push(...parseAssessments(row.text,ids).map(x=>({...x,attempt:repetition})));}catch{}}
 const {score}=await import('./score.mjs');state.challenge_metrics=score(predictions);state.scoring_scope='Previously seen developer fixtures, repaired regression; not blind or independent generalization testing';
 state.final_budget=await budget().catch(()=>({status:'READ_FAILED_UNKNOWN_RETAINED'}));state.completed_at=new Date().toISOString();state.PHASE3B_STATUS='PARTIAL';save();
}
