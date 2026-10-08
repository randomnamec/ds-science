import assert from 'node:assert/strict';
import { mkdirSync,writeFileSync } from 'node:fs';
import { resolve,join } from 'node:path';
import { harness,gatedSubmit } from './figure-local-harness.mjs';
import { plotData } from './plot-fixtures.mjs';
const output=resolve(process.env.SCIENCE_COMPUTE_AUDIT??'audit/remote-compute-0.10.0-dev.6/managed-plots');mkdirSync(output,{recursive:true});
const h=harness(),records=[];
try{
  const input=h.store.artifact(h.scope,{name:'synthetic-cohort.json',bytes:Buffer.from(JSON.stringify(plotData())),mediaType:'application/json',source:{kind:'SYNTHETIC',generator:'tests/workbench/plot-fixtures.mjs'}});
  for(const language of ['python','r']){
    let plot=h.service.plots.register(h.scope,{language,type:'pca',inputId:input.id});
    const first=await gatedSubmit(h,plot.id,'RECOMPUTE',{analysisRuntimeMode:'unbounded',analysisWallTimeSeconds:null});assert.equal(first.status,'COMPLETED',JSON.stringify(first));
    assert.equal(first.computeJobIds.length,2);const jobs=first.computeJobIds.map(id=>h.service.compute.getJob(h.scope,id));
    const specs=jobs.map(j=>h.store.get(j.plan_id,h.scope.project,'compute-plan').spec);
    assert.equal(specs[0].job_kind,'analysis');assert.equal(specs[0].wall_time_seconds,null);assert.equal(specs[1].job_kind,'plot');assert.equal(specs[1].wall_time_seconds,300);
    assert.ok(jobs.every(j=>j.collection_status==='VERIFIED'&&j.termination_confirmed&&j.observation.exit_code===0));
    plot=h.service.plots.get(h.scope,plot.id);const revision=h.service.plots.get(h.scope,plot.currentRevisionId,'plot-revision');
    h.service.plots.update(h.scope,{plotId:plot.id,expectedSequence:plot.sequence,parameters:{title:'Styled controlled PCA'}});
    const styled=await gatedSubmit(h,plot.id,'RENDER');assert.equal(styled.status,'COMPLETED');assert.equal(styled.computeJobIds.length,1);
    plot=h.service.plots.get(h.scope,plot.id);const styledRevision=h.service.plots.get(h.scope,plot.currentRevisionId,'plot-revision');assert.equal(styledRevision.analysisResultId,revision.analysisResultId);
    const styleBundle=h.service.plots.export(h.scope,{plotId:plot.id});assert.equal(styleBundle.computeEvidence.records.length,3);assert.ok(styleBundle.computeEvidence.records.some(r=>r.plan.spec.job_kind==='analysis'));
    h.service.plots.update(h.scope,{plotId:plot.id,expectedSequence:plot.sequence,parameters:{scale:false}});
    const recomputed=await gatedSubmit(h,plot.id,'RECOMPUTE');assert.equal(recomputed.status,'COMPLETED');
    plot=h.service.plots.get(h.scope,plot.id);const next=h.service.plots.get(h.scope,plot.currentRevisionId,'plot-revision');assert.notEqual(next.analysisResultId,revision.analysisResultId);
    const bundle=h.service.plots.export(h.scope,{plotId:plot.id});assert.equal(bundle.computeEvidence.records.length,2);assert.ok(bundle.computeEvidence.records.every(r=>r.job.termination_confirmed&&r.job.log_snapshot.status==='CAPTURED'&&r.job.scientific_review==='NOT_RUN'));assert.ok(bundle.artifacts.some(a=>a.source?.kind==='managed-compute'));writeFileSync(join(output,language+'-style-reproduction.json'),JSON.stringify(styleBundle,null,2));writeFileSync(join(output,language+'-reproduction.json'),JSON.stringify(bundle,null,2));
    writeFileSync(join(output,language+'-figure.png'),h.store.readBlob(h.store.get(next.figureArtifactId,h.scope.project,'artifact').sha256));
    records.push({language,status:'PASS',evidenceLevel:'LIVE_LOCAL_BUBBLEWRAP_SYSTEMD',firstRun:first.id,styledRun:styled.id,recomputedRun:recomputed.id,jobs:[...first.computeJobIds,...styled.computeJobIds,...recomputed.computeJobIds].map(id=>h.service.compute.getJob(h.scope,id)),specs,artifactHashes:bundle.artifacts.map(({id,sha256})=>({id,sha256})),versionDecision:'OWNED_SIMULATED_AUTHENTICATED_USER_KEEP; official releases offline NOT_RUN',scientific_review:'NOT_RUN'});
    console.log('PASS managed '+language+' analysis/render/style/recompute');
  }
  writeFileSync(join(output,'report.json'),JSON.stringify({status:'PASS',records,paidCalls:0,liveRemote:'NOT_RUN',root:h.root},null,2));
}catch(e){writeFileSync(join(output,'failure.json'),JSON.stringify({records,error:e.stack},null,2));throw e;}finally{await h.close();}
