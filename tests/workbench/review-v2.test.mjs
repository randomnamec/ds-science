import test from 'node:test';import assert from 'node:assert/strict';
import { buildReviewPacket,validatePacketCoverage,reviewV2 } from '../../packages/dsh-science-workbench/src/review-v2.mjs';
import { review } from '../../packages/dsh-science-workbench/src/reviewer.mjs';
import { evidenceDefaults } from '../../packages/dsh-science-workbench/src/contracts.mjs';
import { synthesisFinalize,synthesisRegister } from '../../packages/dsh-science-workbench/src/synthesis.mjs';
import { fixture,verdict,provider } from './science-fixture.mjs';
const config={reviewerEnabled:true,reviewerProvider:'fake',reviewerModel:'fake',scienceEvidence:evidenceDefaults};
test('both scientific review formats deny unclassified complete context before any provider call',async()=>{
 for(const format of ['v1','v2']){const f=fixture();try{let calls=0,payload;const ctx={llm:{async *stream(){calls++;yield {type:'finish',reason:{kind:'stop'}};}}};
 const guarded={...config,authorizeReviewPayload:p=>{payload=p;throw Error('SCIENCE_CLOUD_PAYLOAD_CLASSIFICATION_REQUIRED');}};
 await assert.rejects(review(ctx,f.store,f.scope,guarded,format==='v1'?{artifactIds:[f.raw.id]}:{synthesisId:f.synthesis.id}),/CLASSIFICATION_REQUIRED/);
 assert.equal(calls,0);assert.ok(payload.system);assert.ok(payload.user);assert.equal(f.store.all(f.scope.project,'review').length,0);
 }finally{f.store.close();}}
});
test('late evidence enters packet; empty findings cannot replace assessments or support',()=>{
 const f=fixture('x'.repeat(30000)+'GeneA knockout decreased bulk tRNA modification.');try{const p=buildReviewPacket(f.store,f.scope,f.synthesis.id,undefined,'ALL_REGISTERED_CLAIMS');assert.ok(p.spans[0].context.includes('GeneA'));assert.ok(p.spans[0].start>24000);assert.ok(validatePacketCoverage(verdict(p),p));
 for(const mutate of [v=>v.claimAssessments=[],v=>v.claimAssessments.push(v.claimAssessments[0]),v=>v.claimAssessments[0].claimId='claim-fake',v=>v.claimAssessments[0].evidenceSpanIds=[],v=>v.claimAssessments[0].assessment='LABELLED_HYPOTHESIS',v=>v.unregisteredClaims=[{quote:'fake',start:0,end:4,importance:'CENTRAL',issue:'not bound'}]]){const v=verdict(p);mutate(v);assert.throws(()=>validatePacketCoverage(v,p),/SCIENCE_/);}
 }finally{f.store.close();}
});
test('fake independent review fixes only its report version and records tools, usage and exact coverage',async()=>{
 const f=fixture();try{let requests=0;const ctx=provider((p,r)=>{requests++;assert.deepEqual(r.tools,[]);assert.ok(r.system.startsWith('SCIENCE_INDEPENDENT_REVIEW_V2'));return verdict(p);});
 const r=await reviewV2(ctx,f.store,f.scope,config,{synthesisId:f.synthesis.id,reviewScope:'ALL_REGISTERED_CLAIMS'});assert.equal(r.actualRequestOrdinal,1);assert.ok(r.usage);assert.equal(synthesisFinalize(f.store,f.scope,{synthesisId:f.synthesis.id}).evidenceStatus,'EVIDENCE_REVIEWED');
 const b=synthesisRegister(f.store,f.scope,{taskType:'QUICK_FACT',title:'Changed',sections:[{title:'Change',blocks:[{markdown:'New wording',claimIds:[f.claims[0].id]}]}],supersedes:f.synthesis.id});assert.equal(synthesisFinalize(f.store,f.scope,{synthesisId:b.id}).evidenceStatus,'UNREVIEWED');assert.throws(()=>synthesisFinalize(f.store,f.scope,{synthesisId:b.id,reviewIds:[r.id]}),/VERSION/);assert.equal(requests,1);
 }finally{f.store.close();}
});
test('two batches are counted as actual requests and aggregated by manifest; disabled review calls zero',async()=>{
 const f=fixture(undefined,25);try{let calls=0;const ctx=provider(p=>{calls++;return verdict(p);});
 await assert.rejects(reviewV2(ctx,f.store,f.scope,{...config,reviewerEnabled:false},{synthesisId:f.synthesis.id}),/DISABLED/);assert.equal(calls,0);
 await reviewV2(ctx,f.store,f.scope,config,{synthesisId:f.synthesis.id,reviewScope:'CENTRAL_CLAIMS'});assert.equal(synthesisFinalize(f.store,f.scope,{synthesisId:f.synthesis.id}).evidenceStatus,'PARTIALLY_REVIEWED');
 await reviewV2(ctx,f.store,f.scope,config,{synthesisId:f.synthesis.id,reviewScope:'ALL_REGISTERED_CLAIMS'});await assert.rejects(reviewV2(ctx,f.store,f.scope,config,{synthesisId:f.synthesis.id}),/CALL_LIMIT/);assert.equal(calls,2);assert.equal(synthesisFinalize(f.store,f.scope,{synthesisId:f.synthesis.id}).scopeCoverage.assessed,13);
 }finally{f.store.close();}
});
test('invalid JSON, incomplete finish and tool calls persist failure with no automatic retry',async()=>{
 for(const chunks of [[{type:'text-delta',text:'{}'},{type:'finish',reason:{kind:'stop'}}],[{type:'text-delta',text:'{}'},{type:'finish',reason:{kind:'length'}}],[{type:'tool-call-delta',text:'evil'}]]){const f=fixture();try{let calls=0;const ctx={llm:{async *stream(){calls++;yield* chunks;}}};await assert.rejects(reviewV2(ctx,f.store,f.scope,config,{synthesisId:f.synthesis.id}));assert.equal(calls,1);assert.equal(f.store.all(f.scope.project,'review')[0].status,'FAILED');assert.equal(synthesisFinalize(f.store,f.scope,{synthesisId:f.synthesis.id}).evidenceStatus,'UNREVIEWED');}finally{f.store.close();}}
});
test('unknown review scopes and author resolution are denied',async()=>{
 const f=fixture();try{await assert.rejects(review({},f.store,f.scope,config,{artifactIds:[f.raw.id],synthesisId:f.synthesis.id}),/XOR/);const finding=f.store.create('finding',f.scope,{status:'OPEN'});assert.throws(()=>f.store.update(finding.id,f.scope.project,{status:'RESOLVED'}),/REVIEWER/);}finally{f.store.close();}
});

test('body reverse scan rejects unregistered material statements and quote corruption',()=>{
 const f=fixture();try{const p=buildReviewPacket(f.store,f.scope,f.synthesis.id,undefined,'ALL_REGISTERED_CLAIMS');const passage=p.report.text.slice(0,12);const v=verdict(p,{verdict:'WARN',unregisteredClaims:[{quote:passage,start:0,end:12,importance:'CENTRAL',issue:'Missing material statement'}]});assert.ok(validatePacketCoverage(v,p));assert.throws(()=>validatePacketCoverage({...v,verdict:'PASS'},p),/INCONSISTENT/);
 }finally{f.store.close();}
});
test('span omitted by actual input budget cannot receive a positive assessment',()=>{
 const f=fixture();try{const p=buildReviewPacket(f.store,f.scope,f.synthesis.id,undefined,'ALL_REGISTERED_CLAIMS');p.spans=[];p.missing.push({type:'SPAN',claimId:f.claims[0].id,spanId:f.span.id,reason:'INPUT_BUDGET'});assert.throws(()=>validatePacketCoverage(verdict(p),p),/DELIVERED/);const v=verdict(p,{verdict:'INCONCLUSIVE'});v.claimAssessments[0].assessment='INSUFFICIENT';v.claimAssessments[0].evidenceSpanIds=[];assert.ok(validatePacketCoverage(v,p));
 }finally{f.store.close();}
});
test('inference premises carry original source windows instead of unsupported assertion-only context',async()=>{
 const {claimRegister}=await import('../../packages/dsh-science-workbench/src/synthesis.mjs');const f=fixture();try{
 const c=claimRegister(f.store,f.scope,{text:'The observed decrease may depend on this tested context.',claimType:'INFERENCE',importance:'CENTRAL',scope:f.claims[0].scope,evidenceLinks:[],premiseClaimIds:[f.claims[0].id]});const s=synthesisRegister(f.store,f.scope,{taskType:'NARRATIVE_REVIEW',title:'Inference',sections:[{title:'Reasoning',blocks:[{markdown:c.text,claimIds:[c.id]}]}]});const p=buildReviewPacket(f.store,f.scope,s.id,undefined,'ALL_REGISTERED_CLAIMS');assert.equal(p.premises[0].id,f.claims[0].id);assert.equal(p.claims.length,2);assert.equal(p.spans[0].id,f.span.id);const v=verdict(p);v.claimAssessments[0].evidenceSpanIds=[f.span.id];assert.ok(validatePacketCoverage(v,p));
 }finally{f.store.close();}
});

test('author-supplied review selection cannot suppress adverse same-version results',async()=>{
 const f=fixture();try{const ctx=provider(p=>{const v=verdict(p,{verdict:'FAIL'});v.claimAssessments[0].assessment='REFUTED';return v;});await reviewV2(ctx,f.store,f.scope,config,{synthesisId:f.synthesis.id});const result=synthesisFinalize(f.store,f.scope,{synthesisId:f.synthesis.id,reviewIds:[]});assert.equal(result.evidenceStatus,'REVIEWED_WITH_ISSUES');assert.equal(result.semanticReview,'FAIL');}finally{f.store.close();}
});

test('author repair needs a correctly linked new report and independent reassessment before resolution',async()=>{
 const {claimRegister}=await import('../../packages/dsh-science-workbench/src/synthesis.mjs');const f=fixture();try{
 const bad=provider(p=>{const v=verdict(p,{verdict:'WARN',findings:[{severity:'WARN',issue:'Scope must stay bounded to tested cells',repair:'Narrow the statement',claimIds:[f.claims[0].id],evidenceIds:[p.reportArtifactId],evidenceSpanIds:[f.span.id]}]});return v;});const original=await reviewV2(bad,f.store,f.scope,config,{synthesisId:f.synthesis.id});const findingId=original.findings[0];
 const c=claimRegister(f.store,f.scope,{text:'In these tested cells only, GeneA knockout decreased bulk tRNA modification.',claimType:'FACT',importance:'CENTRAL',scope:f.claims[0].scope,evidenceLinks:f.claims[0].evidenceLinks,supersedes:f.claims[0].id});const s=synthesisRegister(f.store,f.scope,{taskType:'QUICK_FACT',title:'Repaired fixed report',sections:[{title:'Scoped result',blocks:[{markdown:c.text,claimIds:[c.id]}]}],supersedes:f.synthesis.id,repairFindingIds:[findingId]});
 f.store.claimRepair(f.scope,findingId,s.reportArtifactId,'Limited to tested scope');assert.equal(f.store.get(findingId,f.scope.project).status,'CLAIMED_FIXED');
 const good=provider(p=>verdict(p,{resolvedFindingIds:[findingId]}));await reviewV2(good,f.store,f.scope,config,{synthesisId:s.id,reviewScope:'ALL_REGISTERED_CLAIMS'});assert.equal(f.store.get(findingId,f.scope.project).status,'RESOLVED');assert.equal(synthesisFinalize(f.store,f.scope,{synthesisId:s.id}).evidenceStatus,'EVIDENCE_REVIEWED');
 }finally{f.store.close();}
});
