// Revalidate final safety/state implementation against the actually executed immutable corpus.
// Restore known fixture parameters through the existing managed executor/cache, never synthesize results.
import { readFileSync,writeFileSync } from 'node:fs';import { resolve } from 'node:path';import assert from 'node:assert/strict';
import { harness,gatedSubmit } from './figure-local-harness.mjs';
const previous=JSON.parse(readFileSync('audit/figure-0.10.0-dev.5/native-final-candidate/report.json')),h=harness(previous.root),records=[];
try{
 for(const record of previous.records.filter(r=>r.name.endsWith(' reconstruction'))){const f=h.service.figures.context(h.scope,h.service.plots.get(h.scope,record.detail.plotId).figureId),ir=f.recipe,panel=f.builds[0].panels[0],parameters=panel.mapping.parameters,plot=h.service.plots.get(h.scope,record.detail.plotId);
  h.service.plots.update(h.scope,{plotId:plot.id,expectedSequence:plot.sequence,parameters});const run=await gatedSubmit(h,plot.id,'RECOMPUTE');assert.equal(run.status,'COMPLETED',run.error);
  const original=JSON.parse(readFileSync(record.detail.validation)),state=h.service.figures.context(h.scope,f.id),validation=h.service.figures.validate(h.scope,{figureId:f.id,expectedSequence:state.sequence,evidenceLevel:'LIVE',baselines:original.baselines});assert.equal(validation.scientific.status,'PASS',JSON.stringify(validation));assert.equal(validation.visual.status,'NOT_RUN');
  const bundle=h.service.plots.export(h.scope,{plotId:plot.id});assert.equal(bundle.run.id,run.id);assert.ok(bundle.analysisRecipe.codeHash);assert.ok(bundle.figureProvenance.records.some(r=>r.kind==='figure-reference'));assert.ok(bundle.figureAudit.records.some(r=>r.id===validation.id));records.push({name:record.name,status:'PASS',runId:run.id,cacheHit:h.service.plots.get(h.scope,h.service.plots.get(h.scope,plot.id).currentRevisionId,'plot-revision').cacheHit,validationId:validation.id,scientificScope:validation.panels[0].scientific.scope,visualInspection:'NOT_RUN'});console.log('PASS '+record.name);
 }
 writeFileSync(resolve('audit/figure-0.10.0-dev.5/final-state-native.json'),JSON.stringify({records,counts:{PASS:records.length,FAIL:0},scope:'FINAL_VALIDATION_AND_EXPORT_USING_REAL_MANAGED_RENDER_AND_EXISTING_CACHE_OF_LIVE_COMPUTATIONS',cache:'Explicitly recorded; numerical science already computed by original native corpus',paidModelCalls:0},null,2));
}finally{await h.close();}
