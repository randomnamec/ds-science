/** Directed offline reproduction of the actual .14 failure; no official model or public API. */
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
import {DatabaseSync} from 'node:sqlite';
import {control,ready,session,invoke} from '../phase4/client.mjs';
const root=new URL('../../',import.meta.url).pathname;
const layout=JSON.parse(readFileSync(root+'.phase4/layout.json'));
const baseline=process.argv.includes('--baseline');
const D=root+'audit/phase3b/continuations/20260927T151458Z-repair/post-live/'+(baseline?'':'clean-package16/');
const result={mode:'INSTALLED_DSH_SCRIPTED_PROVIDER_REAL_TOOLS',MODEL_LIVE_TEST:'NOT_RUN',status:'FAIL',baseline,checks:[],failures:[]};
function counts(project){
 const facts=new DatabaseSync(layout.area+'/dsh-home/science-execution/authority/facts.sqlite',{readOnly:true});
 const model=new DatabaseSync(layout.model_ledger,{readOnly:true}),pub=new DatabaseSync(layout.public_ledger,{readOnly:true});
 try{return {facts:facts.prepare('SELECT count(*) n FROM facts WHERE project=?').get(project).n,runs:facts.prepare('SELECT count(*) n FROM runs WHERE project=?').get(project).n,model:model.prepare('SELECT count(*) n FROM requests').get().n,dispatch:model.prepare("SELECT count(*) n FROM events WHERE event='TRANSPORT_DISPATCH'").get().n,public:pub.prepare('SELECT count(*) n FROM attempts').get().n};}finally{facts.close();model.close();pub.close();}
}
async function native(s,tool,args){const value=await control({op:'native-execute',sessionId:s.session,callId:'offline-contract-'+randomUUID(),tool,args});assert.equal(value.isError,false,JSON.stringify(value));assert.equal(value.value.status,'ok');return value.value.data;}
try{
 await ready(45000);const s=await session('B');result.session=s;
 const doctor=await native(s,'science_doctor',{});result.version=doctor.plugin_version;assert.equal(result.version,baseline?'0.3.1-phase3b.14':'0.3.1-phase3b.16');
 const snapshot=await native(s,'science_snapshot_register',{project_id:s.project,relative_path:'data.csv'});
 const recipes={};for(const language of ['python','r'])recipes[language]=await native(s,'science_recipe_register',{project_id:s.project,snapshot_id:snapshot.id,language,code_id:'analysis',parameters:{seed:17,scale:1}});
 result.prepared_recipes=recipes;result.checks.push('legal reviewed code registration for Python and R');result.before=counts(s.project);
 const negative=[
  ['recipe-as-code','science_recipe_register',{snapshot_id:snapshot.id,language:'python',code_id:recipes.python.id},'SCIENCE_CODE_NOT_REVIEWED'],
  ['placeholder-snapshot','science_recipe_register',{snapshot_id:'SNAPSHOT_PLACEHOLDER',language:'python',code_id:'analysis'},'SCIENCE_RECORD_NOT_FOUND'],
  ['wrong-record-type','science_execute',{recipe_id:snapshot.id,request_key:'type-'+randomUUID()},'SCIENCE_RECORD_NOT_FOUND'],
 ];
 for(const [id,tool,args,code] of negative){
  const before=counts(s.project),call=await invoke(s.session,tool,{project_id:s.project,...args}),after=counts(s.project);
  assert.equal(call.result.message.isError,true);assert.deepEqual(after,before);
  const text=call.result.message.content.filter(x=>x.type==='text').map(x=>x.text).join('\n');
  assert.ok(text.includes(baseline?'SCIENCE_EXECUTOR_ERROR':code),text);
  if(!baseline){assert.ok(text.includes('field=')||text.includes('expected='));assert.ok(!text.includes('/Volumes/')&&!text.includes('at file:'));}
  result.checks.push(id+' rejected without new facts, runs or paid/public requests');result.failures.push({id,tool,args,text,call});
 }
 if(!baseline){
  const other=await session('A');const before=counts(s.project);const denied=await invoke(other.session,'science_execute',{project_id:other.project,recipe_id:recipes.python.id,request_key:'cross-'+randomUUID()});
  assert.equal(denied.result.message.isError,true);assert.ok(JSON.stringify(denied.result.message).includes('SCIENCE_RECORD_NOT_FOUND'));assert.deepEqual(counts(s.project),before);result.checks.push('cross-project recipe denied without altering source project');
  const log=readFileSync(layout.area+'/evidence/requests.jsonl','utf8').trim().split('\n').map(x=>JSON.parse(x));
  const received=result.failures.map(x=>{const callId=x.call.result.message.toolCallId;const row=log.findLast(v=>v.received_last_tool_message?.toolCallId===callId);assert.ok(row,'next provider request must receive tool error');assert.equal(row.received_last_tool_message.isError,true);assert.ok(JSON.stringify(row.received_last_tool_message).includes(x.text));return {id:x.id,provider:row.provider,model:row.model,message:row.received_last_tool_message};});
  result.provider_received=received;result.checks.push('safe errors reached actual next scripted provider input, not only UI');
  result.executions=[];
  for(const language of ['python','r']){
   const run=await native(s,'science_execute',{project_id:s.project,recipe_id:recipes[language].id,request_key:'direct-'+language+'-'+randomUUID()});assert.equal(run.request_status,'succeeded');assert.equal(run.kernel_process_exit_code,null);
   const reproduce=await native(s,'science_reproduce',{project_id:s.project,run_id:run.run_id,request_key:'clean-'+language+'-'+randomUUID()});assert.equal(reproduce.status,'PASS');assert.equal(reproduce.source_run_id,run.run_id);assert.equal(reproduce.clean_kernel,true);
   result.executions.push({language,run,reproduce});
  }
  const history=await native(s,'science_project_resume',{project_id:s.project});result.persisted_history=history;
  result.checks.push('both registered recipes directly execute and reproduce in fresh real kernels; no re-registration');
 }
 result.after=counts(s.project);assert.equal(result.after.model,result.before.model);assert.equal(result.after.dispatch,result.before.dispatch);assert.equal(result.after.public,result.before.public);result.status=baseline?'REPRODUCED_OLD_FAILURE':'PASS_LOCAL_ONLY';
}catch(e){result.error=e.stack;process.exitCode=1;}
finally{writeFileSync(D+(baseline?'baseline-host-reproduction.json':'candidate-host-results.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify({status:result.status,version:result.version,checks:result.checks,error:result.error}));}
