import test from 'node:test';import assert from 'node:assert/strict';import { readFileSync } from 'node:fs';import { hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { parseSources } from '../../packages/dsh-science-workbench/src/evidence.mjs';
import { scientificContract,taskGuidance,kdenseAdaptation } from '../../packages/dsh-science-workbench/src/prompts/scientific-contract.mjs';
import { scientificReview } from '../../packages/dsh-science-workbench/src/prompts/scientific-review.mjs';
import { prepareBenchmark,scoreHuman } from './literature-benchmark.mjs';
const read=p=>readFileSync(new URL(p,import.meta.url),'utf8');
test('authentic fixtures retain identity, raw digest, access levels and auditable minimal excerpts',()=>{
 const sources=JSON.parse(read('./fixtures/literature/sources.json'));assert.equal(sources.length,7);
 for(const s of sources){const raw=read('./fixtures/literature/'+s.pmid+'.json');assert.equal(hash(raw),s.metadataSha256);const parsed=parseSources(raw,'application/json');assert.equal(parsed[0].identity.pmid,s.pmid);const data=JSON.parse(read('./fixtures/literature/'+s.pmid+'.excerpts.json'));assert.ok(data.excerpts.length);for(const q of data.excerpts){assert.equal(hash(q.quote),q.sha256);assert.ok(q.locator);assert.ok(['ABSTRACT','FULLTEXT'].includes(q.retrievedLevel));}}
 const gold=JSON.parse(read('./fixtures/literature/gold.json'));assert.ok(gold.cases.some(c=>c.split==='HELD_OUT'));assert.equal(gold.humanAdjudication,'NOT_RUN');assert.ok(gold.cases.every(c=>c.allowedNarrowExtension&&c.missingPassageAssessment==='INSUFFICIENT'));
});
test('production prompt path is synchronized, reviewer is imported, vendor adaptation stays external',()=>{
 const yaml=read('../../packages/dsh-science-workbench/cordis.patch.yml');const folded=scientificContract.split('\n').map(l=>l?'                '+l:'').join('\n');assert.ok(yaml.includes(folded));assert.ok(yaml.includes(JSON.stringify(scientificContract+'\n\n'+JSON.parse(read('../../packages/dsh-science-workbench/src/prompts/scientific-contract.mjs').match(/export const specialistGuidance=(.*);\n/)[1]).evidence)));
 assert.ok(scientificReview.includes('every claim'));assert.ok(taskGuidance.includes('routine mechanics'));assert.ok(kdenseAdaptation.includes('optional unless requested'));
});
test('benchmark is blind and deterministic, preserves human scoring and never claims scientific proof',()=>{
 const gold=JSON.parse(read('./fixtures/literature/gold.json'));const answers=[{variant:'baseline',question:'Q',answer:'A',repeat:1},{variant:'modified',question:'Q',answer:'B',repeat:1}];const result=prepareBenchmark({gold,answers});assert.equal(result.liveModelBenchmark,'NOT_RUN');assert.equal(result.scientificOutputImprovement,'NOT_ESTABLISHED');assert.ok(result.blindAnswers.every(a=>!('variant' in a)));assert.deepEqual(result.blindAnswers,prepareBenchmark({gold,answers}).blindAnswers);assert.throws(()=>scoreHuman({status:'LLM_JUDGE'}),/HUMAN/);
 const r=scoreHuman({status:'HUMAN_ADJUDICATED',facts:1,referenceSetRecall:1,noveltyScope:1,researchLogic:1,uncertaintyConsistency:1,traceability:1,centralErrors:1,completion:1,usableRecommendations:1});assert.equal(r.weightedScore,100);assert.equal(r.scientificPass,false);
});

test('authorized benchmark reuses supplied native service, defaults disabled and enforces actual calls',async()=>{
 const {runAuthorizedBenchmark}=await import('./literature-benchmark.mjs');let calls=0;
 const ctx={llm:{async *stream(options){calls++;assert.deepEqual(options.tools,[]);assert.equal(options.maxTokens,100);yield {type:'text-delta',text:'Recorded bounded answer'};yield {type:'finish',reason:{kind:'stop'}};}}};
 assert.equal((await runAuthorizedBenchmark(ctx)).status,'NOT_RUN');assert.equal(calls,0);
 await assert.rejects(runAuthorizedBenchmark(ctx,{enabled:true,authorized:false}),/AUTHORIZATION/);
 const events=[];const r=await runAuthorizedBenchmark(ctx,{enabled:true,authorized:true,provider:'fake',model:'fixture',modelVersion:'fixed',maxCalls:2,maxTokens:100,questions:[{question:'Same question',context:'Same evidence',retrievalCutoff:'2026-10-06',baselineSystem:'baseline',modifiedSystem:'modified'}]},e=>events.push(e));assert.equal(r.status,'PARTIAL');assert.equal(r.actualCalls,2);assert.equal(calls,2);assert.equal(events.length,4);
});
