// Independent local synthetic cache-hit exercise of current managed PlotManager.
import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { harness, gatedSubmit } from '../../tests/workbench/figure-local-harness.mjs';
const h=harness();
try{
 const data={features:['a','b'],matrix:[[1,3],[3,8],[4,11],[7,20]],groups:['A','A','B','B'],samples:['s1','s2','s3','s4']};
 const input=h.store.artifact(h.scope,{name:'independent-cache-synthetic.json',bytes:Buffer.from(JSON.stringify(data)),mediaType:'application/json',source:{kind:'SYNTHETIC',generator:'independent scientific reviewer; four explicitly listed rows'}});
 const firstPlot=h.service.plots.register(h.scope,{language:'python',type:'pca',inputId:input.id});
 const first=await gatedSubmit(h,firstPlot.id,'RECOMPUTE',{analysisRuntimeMode:'unbounded',analysisWallTimeSeconds:null});assert.equal(first.status,'COMPLETED',JSON.stringify(first));
 const original=h.service.plots.export(h.scope,{plotId:firstPlot.id});
 const cachedPlot=h.service.plots.register(h.scope,{language:'python',type:'pca',inputId:input.id});
 const cached=await gatedSubmit(h,cachedPlot.id,'RECOMPUTE');assert.equal(cached.status,'COMPLETED',JSON.stringify(cached));
 const bundle=h.service.plots.export(h.scope,{plotId:cachedPlot.id});
 assert.equal(cached.computeJobIds.length,1);assert.equal(bundle.revision.cacheHit,true);assert.equal(bundle.analysisLineage.length,2);assert.equal(bundle.analysisLineage[1].id,original.analysisResult.id);assert.equal(bundle.computeEvidence.records.length,3);
 assert.equal(h.store.get(bundle.revision.resultArtifactId,h.scope.project,'artifact').sha256,h.store.get(original.revision.resultArtifactId,h.scope.project,'artifact').sha256);
 const output=resolve('audit/remote-compute-independent-20261008/cache-hit-reproduction.json');writeFileSync(output,JSON.stringify(bundle,null,2));
 const summary={status:'VERIFIED_LOCAL_CACHE_LINEAGE',scope:'SYNTHETIC FOUR BY TWO PCA ONLY',cached_run_job_count:cached.computeJobIds.length,cache_hit:bundle.revision.cacheHit,analysis_lineage_count:bundle.analysisLineage.length,evidence_job_count:bundle.computeEvidence.records.length,runner_versions:[...new Set(bundle.computeEvidence.records.map(r=>r.plan.spec.runner_version))],execution_versions:[...new Set(bundle.computeEvidence.records.map(r=>r.plan.spec.execution_version))],all_job_outputs_verified:bundle.computeEvidence.records.every(r=>r.job.collection_status==='VERIFIED'&&r.job.termination_confirmed&&r.job.observation.exit_code===0),scientific_validation:bundle.scientificValidation,paid_calls:0,live_remote:'NOT_RUN',bundle:output};
 writeFileSync(resolve('audit/remote-compute-independent-20261008/cache-hit-verification.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary,null,2));
}finally{await h.close();}
