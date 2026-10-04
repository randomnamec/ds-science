// Real DSH skill/Python/artifact integration; no real nf-core pipeline or model call.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, mkdirSync, cpSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { setTimeout as pause } from 'node:timers/promises';
import { pollRecord, readRecord } from './native_poll.mjs';

const layout=JSON.parse(readFileSync(process.env.SCIENCE_WORKBENCH_TEST_LAYOUT??'.science-workbench-test.json'));
const base=`http://127.0.0.1:${layout.port}`;
const project=join(layout.area,'project',`nfcore-${Date.now()}`);
const audit=join(layout.auditRoot,'nfcore-native');
const checks=[];
const check=(name,condition,detail={})=>{assert.ok(condition,name+': '+JSON.stringify(detail));checks.push({name,status:'PASS',...detail});};
const request=async data=>{
 const response=await fetch(base+'/science-test',{method:'POST',headers:{'x-science-test':'owned-isolated-fixture'},body:JSON.stringify(data)});
 const value=await response.json();if(!response.ok)throw Error(JSON.stringify(value));return value;
};
const call=async(session,name,args={})=>{
 const response=await request({op:'call',session,name,args});if(response.isError)throw Error(JSON.stringify(response));
 return JSON.parse(response.content.filter(c=>c.type==='text').map(c=>c.text).join('\n')).data;
};
const run=async(session,code,inputs,outputs)=>{
 const start=await call(session,'science_run',{language:'python',label:'nf-core preparation integration; synthetic data; no pipeline execution',code,inputs,outputs,timeoutMs:30000});
 const record=await pollRecord({read:()=>call(session,'science_record',{id:start.id}),maxPolls:150,pause,timeoutError:'NATIVE_PREPARATION_TIMEOUT'});
 assert.equal(record.status,'COMPLETED',JSON.stringify({status:record.status,error:record.error,captureErrors:record.captureErrors}));
 return record;
};
let session;
try{
 mkdirSync(project,{recursive:true});mkdirSync(audit,{recursive:true});
 cpSync(layout.nfcoreInspection,join(project,'inspection'),{recursive:true});
 writeFileSync(join(project,'synthetic-input.txt'),'SYNTHETIC CONTRACT INPUT ONLY. NOT A FASTQ FILE.\n');
 writeFileSync(join(project,'samples.csv'),'sample,fastq_1,fastq_2,strandedness\nsynthetic,synthetic-input.txt,,auto\n');
 writeFileSync(join(project,'params-source.json'),'{}\n');
 writeFileSync(join(project,'study-note.md'),'Engineering preparation fixture only. No biological replicates, genome, real reads, or scientific analysis. Pipeline execution NOT_RUN.\n');
 const providers=(await request({op:'ready'})).providers;
 check('isolated host has only the offline fixture provider',providers.length===1&&providers[0].id==='science-fixture');
 session=(await request({op:'create',path:project})).sessionId;
 const skills=await request({op:'skills',session});
 const names=['science-nfcore','science-nfcore-prepare','science-nfcore-run','science-nfcore-results'];
 check('33 native science skills include all four nf-core skills',skills.filter(s=>s.name.startsWith('science-')).length===33&&names.every(n=>skills.some(s=>s.name===n)));
 const discovered=await call(session,'science_discover',{query:'nf-core',source:'workbench',limit:4});
 check('nf-core discovery returns the four stage skills',names.every(n=>discovered.skills.some(s=>s.name===n)));
 for(const name of names){
  const loaded=await request({op:'call',session,name:'skill',args:{name}});
  const body=loaded.content?.filter(c=>c.type==='text').map(c=>c.text).join('\n')??'';
  check(name+' loads its instructions and native resource directory',!loaded.isError&&body.includes('<skill_instructions>')&&body.includes('Base directory for this skill:')&&body.length>1000);
 }
 const root=skills.find(s=>s.name==='science-nfcore').resourceBase.path;
 const helper=join(root,'scripts/nfcore.py');
 const inputs=[];
 for(const path of ['inspection/inspection.json','inspection/nextflow_schema.json','samples.csv','params-source.json','study-note.md']){
  inputs.push((await call(session,'science_artifact',{path,notes:'Native preparation fixture; no actual analysis'})).id);
 }
 const code=`import json,subprocess,sys\nfrom pathlib import Path\nhelper=${JSON.stringify(helper)}\ndef invoke_helper(args):\n    completed=subprocess.run([sys.executable,helper,*args],capture_output=True,text=True,check=True,timeout=20)\n    return json.loads(completed.stdout)\ncatalog=invoke_helper(["catalog"])\nPath("catalog.json").write_text(json.dumps(catalog,indent=2))\nready=invoke_helper(["doctor"])\nPath("readiness.json").write_text(json.dumps(ready,indent=2))\nprepared=invoke_helper(["prepare","--inspection","inspection/inspection.json","--params","params-source.json","--samplesheet","samples.csv","--required-columns","sample,fastq_1,strandedness","--path-columns","fastq_1,fastq_2","--profile","docker","--run-dir","prepared-run","--expect","NOT_RUN_EXPECTED_OUTPUT.tsv"])\nPath("preparation.json").write_text(json.dumps(prepared,indent=2))\nprint(prepared["status"])`;
 const computed=await run(session,code,inputs,['catalog.json','readiness.json','preparation.json','prepared-run/plan.json','prepared-run/params.json','prepared-run/samplesheet.csv']);
 check('native Python invokes installed helper and captures six artifacts',computed.stdout.includes('PREPARED_NOT_RUN')&&computed.outputs.length===6,{runId:computed.id});
 const prepared=JSON.parse(readFileSync(join(project,'preparation.json')));
 const planBytes=readFileSync(join(project,'prepared-run/plan.json'));
 const plan=JSON.parse(planBytes);
 const inspection=JSON.parse(readFileSync(join(project,'inspection/inspection.json')));
 check('native preparation pins the observed official commit and plan bytes',plan.revision===inspection.commit&&createHash('sha256').update(planBytes).digest('hex')===prepared.planSha256,{pipeline:plan.pipeline,revision:plan.revision});
 const allFrozen=Object.entries(plan.frozenFiles).every(([path,hash])=>createHash('sha256').update(readFileSync(join(project,'prepared-run',path))).digest('hex')===hash);
 check('parameters, sample sheet, schema and executable helper are frozen',allFrozen&&Boolean(plan.frozenFiles['nfcore-helper.py'])&&plan.inputIdentities[0].verification==='SIZE_MTIME_ONLY_NOT_CONTENT_HASHED');
 const artifact=await readRecord({read:()=>call(session,'science_record',{id:computed.outputs[3]}),pause});
 const context=await call(session,'science_artifact_context',{id:artifact.id});
 check('prepared plan is a versioned artifact linked to inputs and actual code',artifact.runId===computed.id&&inputs.every(id=>artifact.inputs.includes(id))&&JSON.stringify(context).includes('invoke_helper'));
 const ready=JSON.parse(readFileSync(join(project,'readiness.json')));
 check('isolated environment reports missing CLIs without claiming pipeline execution',ready.status==='RUNTIME_NOT_READY'&&ready.pipelineExecution==='NOT_RUN');
 const blocked=await run(session,`stopped=subprocess.run([sys.executable,"prepared-run/nfcore-helper.py","launch","--run-dir","prepared-run","--expected-plan-sha256",${JSON.stringify(prepared.planSha256)},"--execute"],capture_output=True,text=True,timeout=20)\nassert stopped.returncode != 0\nblocked=json.loads(stopped.stdout)\nassert blocked["error"] == "SCIENCE_NFCORE_RUNTIME_NOT_READY"\nPath("launch-blocked.json").write_text(json.dumps(blocked,indent=2))\nprint(blocked["error"])`,[artifact.id],['launch-blocked.json']);
 check('missing runtime refuses launch before creating an attempt',blocked.stdout.includes('RUNTIME_NOT_READY')&&!existsSync(join(project,'prepared-run/attempts'))&&!existsSync(join(project,'prepared-run/run.lock')));
 const version=JSON.parse(readFileSync(resolve(root,'../../package.json'))).version;
 const report={status:'PASS',date:new Date().toISOString(),version,checks,session,project,skillHelper:helper,preparedPlanSha256:prepared.planSha256,officialMetadata:{pipeline:inspection.pipeline,release:inspection.requestedRevision,commit:inspection.commit},inputData:'SYNTHETIC_NOT_REAL_SEQUENCING_DATA',pipelineExecution:'NOT_RUN',realNfcoreSchemaValidation:'NOT_RUN',externalModel:'NOT_RUN'};
 writeFileSync(join(audit,'native-host.json'),JSON.stringify(report,null,2)+'\n');
 console.log(JSON.stringify({status:'PASS',checks:checks.length,version,evidence:join(audit,'native-host.json'),pipelineExecution:'NOT_RUN'}));
}catch(error){
 writeFileSync(join(audit,'native-host-failure-'+Date.now()+'.json'),JSON.stringify({session,project,checks,error:error.stack},null,2)+'\n');
 console.error(error.stack);process.exitCode=1;
}
