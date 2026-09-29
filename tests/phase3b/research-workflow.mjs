/** Current installed research tools over real synthetic receipts. Explicit scripted review, no public refresh. */
import {invoke,data} from './client.mjs';import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';import assert from 'node:assert/strict';
const root=new URL('../../',import.meta.url),examples=JSON.parse(readFileSync(new URL('audit/phase3b/latest-examples.json',root))),s=examples.session;
const out=new URL('audit/phase3b/research-workflow/'+new Date().toISOString().replace(/[:.]/g,'-')+'/',root);mkdirSync(out,{recursive:true});const steps=[];
async function call(tool,args){const raw=await invoke(s.session,tool,{project_id:s.project,...args});steps.push({tool,args,raw});writeFileSync(new URL(String(steps.length).padStart(2,'0')+'-'+tool+'.json',out),JSON.stringify(steps.at(-1),null,2));return data(raw);}
const record={mode:'REAL_INSTALLED_DSH_REAL_SYNTHETIC_EXECUTION_RECORDS_SCRIPTED_REVIEWER',MODEL_LIVE_TEST:'NOT_RUN',LLM_REVIEWER_LIVE:'NOT_RUN',source:'SYNTHETIC_ONLY; no current LIVE public query',session:s};
try{
 record.task=await call('science_research_plan',{template:'synthetic-report',question:'Phase3B 离线工程回归：汇总已登记合成计算，保留错误负例与修订；不评价真实生物机制。',gene:'TP53',taxon:9606});
 record.runs=[];
 for(const x of examples.results.filter(x=>x.language)){
  const run=data(x.run);const evidence=await call('science_evidence_register',{task_id:record.task.id,run_id:run.run_id});
  const bad=await call('science_claim_register',{task_id:record.task.id,category:'LITERATURE',claim_type:'mechanism',scope:{taxon:9606,gene:'TP53'},text:'人工错误fixture：这些合成值证明TP53机制，差值+30 mg/dL，20位患者。',expected_numeric:{value:30,unit:'mg/dL',denominator:20},relations:[{evidence_id:evidence.id,relation:'supports'}]});
  const checked=await call('science_claim_check',{claim_id:bad.id});assert.equal(checked.verified,false);assert.ok(checked.structural_numeric_consistency.some(t=>t.status==='FAIL'));
  const before=await call('science_research_report',{task_id:record.task.id,run_ids:[run.run_id]});writeFileSync(new URL(x.language+'-before-owned-fixture.md',out),before.markdown);
  const revision=await call('science_claim_register',{task_id:record.task.id,category:'COMPUTED',claim_type:'numeric',previous_claim_id:bad.id,text:'人工修订fixture：合成数据每组n=6，均值100和70，差值−30 synthetic_units；不涉及患者或机制验证。',expected_numeric:{value:-30,unit:'synthetic_units',denominator:6},relations:[{evidence_id:evidence.id,relation:'supports'}]});assert.equal(revision.revision,2);
  const correct=await call('science_claim_check',{claim_id:revision.id});assert.ok(correct.structural_numeric_consistency.some(t=>t.rule==='registered_table_difference_and_unit'&&t.status==='PASS'));
  const review=await call('science_reviewer',{claim_id:revision.id});assert.equal(review.LLM_REVIEWER_LIVE,'NOT_RUN');assert.equal(review.semantic_support.status,'NOT_ASSESSED');assert.equal(review.mode,'SCRIPTED_REVIEWER_PROTOCOL_ONLY');
  const retained=await call('science_research_history',{record_id:bad.id});assert.ok(JSON.stringify(retained).includes(bad.text));record.runs.push({language:x.language,run_id:run.run_id,bad,checked,revision,correct,review});
 }
 record.report=await call('science_research_report',{task_id:record.task.id,run_ids:record.runs.map(x=>x.run_id)});assert.match(record.report.markdown,/PUBLIC_LITERATURE/);assert.match(record.report.markdown,/SYNTHETIC_COMPUTE/);writeFileSync(new URL('after-owned-fixture.md',out),record.report.markdown);record.status='PASS';
}catch(e){record.status='FAIL';record.error=e.stack;process.exitCode=1;console.error(e.stack);}
writeFileSync(new URL('result.json',out),JSON.stringify(record,null,2));if(record.status==='PASS')writeFileSync(new URL('audit/phase3b/research-workflow-latest.json',root),JSON.stringify({result:out.pathname+'result.json',session:s,report_id:record.report.id,runs:record.runs.map(x=>({language:x.language,run_id:x.run_id}))},null,2));console.log(out.pathname,record.status);
