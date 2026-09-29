import {invoke,data} from './client.mjs';import {readFile,writeFile,mkdir} from 'node:fs/promises';import assert from 'node:assert/strict';
const root=new URL('../../',import.meta.url),examples=JSON.parse(await readFile(new URL('audit/phase3b/latest-examples.json',root)));const out=new URL('audit/phase3b/example-artifacts/',root);await mkdir(out,{recursive:true});const results=[];
for(const step of examples.results.filter(x=>x.language)){
 const run=data(step.run),report=await invoke(examples.session.session,'science_report',{project_id:examples.session.project,run_id:run.run_id});const r=data(report);
 assert.match(r.markdown,/SYNTHETIC/);assert.match(r.markdown,/100/);assert.match(r.markdown,/70/);assert.match(r.markdown,/MODEL_LIVE_TEST: NOT_RUN/);
 for(const key of ['snapshot_id','code_id','environment_id','recipe_id','run_id'])assert.ok(r.markdown.includes(run[key]));assert.ok(r.reproduction_ids.length>0&&r.check_ids.length>0);
 await writeFile(new URL(step.language+'-report.md',out),r.markdown);results.push({language:step.language,report});
}
await writeFile(new URL('audit/phase3b/reports-current.json',root),JSON.stringify({status:'PASS',mode:'REAL_NATIVE_TOOL_DETERMINISTIC_TEMPLATE',results},null,2));console.log('PASS Python/R native Chinese reports');
