// Independent offline verification of exported evidence, without importing product code.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, basename, join } from 'node:path';
import { createHash } from 'node:crypto';
const dir=resolve(process.argv[2]);
const sha=b=>createHash('sha256').update(b).digest('hex');
const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
const digest=v=>sha(JSON.stringify(canonical(v)));
const summaries=[];
const files=process.argv[3]?process.argv[3].split(','):['python-style-reproduction.json','python-reproduction.json','r-style-reproduction.json','r-reproduction.json'];
for(const file of files){
 const path=join(dir,file),b=JSON.parse(readFileSync(path)),language=b.spec.language,style=file.includes('-style-');
 const artifacts=new Map(b.artifacts.map(a=>[a.id,a]));
 const blobs=new Map(b.blobs.map(x=>[x.sha256,Buffer.from(x.base64,'base64')]));
 const readArtifact=id=>{const a=artifacts.get(id);if(!a||!blobs.has(a.sha256))throw Error('Missing artifact '+id);return blobs.get(a.sha256);};
 const results={path,bundle_sha256:sha(readFileSync(path)),language,style:Boolean(style),artifact_checks:[],records:[]};
 for(const a of b.artifacts)results.artifact_checks.push({id:a.id,hash_verified:sha(readArtifact(a.id))===a.sha256,size_verified:readArtifact(a.id).length===a.bytes});
 for(const r of b.computeEvidence.records){
  const {job:j,plan:p,code:c,codeReview:review}=r;
  const wire={...p.spec,inputs:p.spec.input_hashes.map((a,i)=>({...a,label:p.spec.data_labels[i],base64:readArtifact(a.id).toString('base64')})),...(c.fixed_files?{fixed_files:c.fixed_files,argv:c.argv}:{})};
  const log=j.log_snapshot;
  const checks={job_id:j.id,job_kind:p.spec.job_kind,runner_version:p.spec.runner_version,execution_version:p.spec.execution_version,
   plan_hash_verified:digest(p.spec)===p.spec_hash&&p.spec_hash===j.plan_hash,
   wire_hash_verified:digest(wire)===j.spec_hash,
   code_hash_verified:sha(c.code)===c.code_hash&&c.code_hash===p.spec.code_hash,
   review_binding_verified:review.code_hash===c.code_hash&&review.code_id===c.id&&review.id===p.spec.code_review_id,
   input_hashes_verified:p.spec.input_hashes.every(a=>sha(readArtifact(a.id))===a.sha256),
   outputs_present:j.outputs.every(id=>artifacts.has(id)),
   zero_exit_and_confirmed:j.status==='COMPLETED'&&j.observation?.exit_code===0&&j.termination_confirmed===true&&j.collection_status==='VERIFIED',
   logs_captured:log?.status==='CAPTURED',logs_hash_verified:log?.status==='CAPTURED'&&digest({stdout:log.stdout,stderr:log.stderr})===log.sha256,
   scientific_review:j.scientific_review,remote_artifacts:r.remoteArtifacts};
  if(p.spec.job_kind==='plot'){
   const fixed=c.fixed_files['fixed-results.json'];
   checks.fixed_result_sha256=sha(fixed);
   checks.fixed_results_have_original_analysis_artifact=b.analysisLineage.some(a=>sha(readArtifact(a.artifactId))===sha(fixed));
   checks.rendered_result_semantically_equal=JSON.stringify(canonical(JSON.parse(fixed)))===JSON.stringify(canonical(JSON.parse(readArtifact(j.outputs.find(id=>artifacts.get(id).source.remote_path==='results.json')).toString())));
  }
  results.records.push(checks);
 }
 results.aggregate_hash_verified=digest(b.computeEvidence.records)===b.computeEvidence.sha256;
 results.run_jobs_covered=b.runs.every(run=>run.computeJobIds.every(id=>results.records.some(r=>r.job_id===id)));
 results.analysis_lineage_runs_covered=b.analysisLineage.every(a=>b.runs.some(r=>r.id===a.runId));
 results.managed_source_links_verified=b.artifacts.filter(a=>a.source?.kind==='managed-compute').every(a=>results.records.some(r=>r.job_id===a.source.job_id&&b.computeEvidence.records.find(x=>x.job.id===r.job_id).job.spec_hash===a.source.spec_hash));
 results.credential_keys_absent=!b.computeEvidence.records.some(r=>['permit','key','signing_key','signature','permit_key'].some(k=>Object.hasOwn(r,k)||Object.hasOwn(r.job,k)||Object.hasOwn(r.plan,k)));
 summaries.push(results);
}
const output=resolve('audit/remote-compute-independent-20261008','chain-verification-'+(process.argv[4]??(process.argv[3]?files[0].replace(/\.json$/,''):basename(dir)))+'.json');
writeFileSync(output,JSON.stringify({scope:'INDEPENDENT_OFFLINE_CHAIN_AND_HASH_VERIFICATION',source_directory:dir,bundles:summaries},null,2));
console.log(JSON.stringify({output,bundles:summaries.map(r=>({path:r.path,jobs:r.records.length,artifactCount:r.artifact_checks.length,
 hashes:r.aggregate_hash_verified&&r.artifact_checks.every(a=>a.hash_verified&&a.size_verified)&&r.records.every(x=>x.plan_hash_verified&&x.wire_hash_verified&&x.code_hash_verified&&x.logs_hash_verified),
 chain:r.run_jobs_covered&&r.analysis_lineage_runs_covered&&r.managed_source_links_verified,
 runtime_versions:[...new Set(r.records.map(x=>x.runner_version))],fixedResults:r.records.filter(x=>x.job_kind==='plot').every(x=>x.fixed_results_have_original_analysis_artifact&&x.rendered_result_semantically_equal)}))},null,2));
