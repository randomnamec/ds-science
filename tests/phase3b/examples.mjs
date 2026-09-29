import {session,invoke,data,control,sleep} from './client.mjs';import {writeFile,mkdir} from 'node:fs/promises';import assert from 'node:assert/strict';
const root=new URL('../../',import.meta.url);const stamp=new Date().toISOString().replace(/[:.]/g,'-');const out=new URL(`audit/phase3b/runs/${stamp}-examples/`,root);await mkdir(out,{recursive:true});const results=[];let s;
try{
 for(let i=0;i<80;i++){try{if((await control({op:'snapshot'})).scienceServicePresent)break;}catch{}await sleep(250);}
 s=await session();results.push({session:s});
 for(const language of ['python','r']){
  const steps={language};results.push(steps);
  steps.snapshot=await invoke(s.session,'science_snapshot_register',{project_id:s.project,relative_path:'data.csv'});const snapshot=data(steps.snapshot);
  steps.recipe=await invoke(s.session,'science_recipe_register',{project_id:s.project,snapshot_id:snapshot.id,language,code_id:'analysis',parameters:{seed:7,scale:1}});const recipe=data(steps.recipe);
  steps.run=await invoke(s.session,'science_execute',{project_id:s.project,recipe_id:recipe.id,request_key:'example-'+language+'-'+stamp});const run=data(steps.run);assert.equal(run.request_status,'succeeded',JSON.stringify(run));assert.equal(run.kernel_process_exit_code,null);assert.equal(run.reproduction,'NOT_RUN');
  steps.check=await invoke(s.session,'science_check',{project_id:s.project,run_id:run.run_id});assert.equal(data(steps.check).status,'PASS',JSON.stringify(steps.check));
  steps.reproduction=await invoke(s.session,'science_reproduce',{project_id:s.project,run_id:run.run_id,request_key:'replay-'+language+'-'+stamp});assert.equal(data(steps.reproduction).status,'PASS',JSON.stringify(steps.reproduction));
  console.log(language,'REAL_EXECUTION_AND_CLEAN_KERNEL_PASS',run.run_id);
 }
 await writeFile(new URL('audit/phase3b/'+(process.argv.includes('--second')?'second-examples.json':'latest-examples.json'),root),JSON.stringify({session:s,results},null,2));
}catch(e){results.push({status:'FAIL',error:e.stack});process.exitCode=1;console.error(e.message.slice(0,2000));}
finally{await writeFile(new URL('results.json',out),JSON.stringify({mode:'REAL_HOST_SCRIPTED_PROVIDER_REAL_PYTHON_R',status:process.exitCode?'FAIL':'PASS',results},null,2));console.log(out.pathname);}
