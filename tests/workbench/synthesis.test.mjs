import test from 'node:test';import assert from 'node:assert/strict';
import { claimRegister,gapRegister,synthesisRegister,synthesisFinalize } from '../../packages/dsh-science-workbench/src/synthesis.mjs';
import { fixture,scopeData } from './science-fixture.mjs';
import { experts,routeTask } from '../../packages/dsh-science-workbench/src/workflow.mjs';
import { render } from '../../packages/dsh-science-workbench/src/ui.mjs';
test('claims preserve record kind, joint perturbation, analogies and author-only state',()=>{
 const f=fixture();try{assert.equal(f.claims[0].kind,'claim');assert.equal(f.claims[0].claimType,'FACT');
 const a={text:'hypothesis: family activity might extend to this context',claimType:'HYPOTHESIS',importance:'SUPPORTING',scope:{...scopeData,entitiesActuallyPerturbed:['A','B'],perturbationType:'COMBINED_KO'},evidenceLinks:[]};const c=claimRegister(f.store,f.scope,a);assert.deepEqual(c.scope.entitiesActuallyPerturbed,['A','B']);
 assert.throws(()=>claimRegister(f.store,f.scope,{...a,scope:{...a.scope,perturbationType:'SINGLE_KO'}}),/SINGLE_KO/);assert.throws(()=>claimRegister(f.store,f.scope,{...a,evidenceStatus:'EVIDENCE_REVIEWED'}),/SCHEMA/);assert.throws(()=>claimRegister(f.store,f.scope,{...a,claimType:'FACT'}),/SUPPORT/);assert.throws(()=>claimRegister(f.store,f.scope,{...a,claimType:'INFERENCE'}),/PREMISE/);
 }finally{f.store.close();}
});
test('over 200 exact claim versions finalize without semantic calls and changes create new revisions',()=>{
 const f=fixture(undefined,205);try{const a=synthesisFinalize(f.store,f.scope,{synthesisId:f.synthesis.id});assert.equal(a.scopeCoverage.total,205);assert.equal(a.evidenceStatus,'UNREVIEWED');assert.equal(a.modelRequests,0);assert.equal(a.workflowStatus,'FINALIZED');
 const b=synthesisRegister(f.store,f.scope,{taskType:'TARGET_DOSSIER',title:'Test report',sections:[{title:'Changed',blocks:[{markdown:'Changed bounded conclusion',claimIds:[f.claims[0].id]}]}],supersedes:f.synthesis.id});assert.equal(b.revision,2);assert.notEqual(b.reportSha256,f.synthesis.reportSha256);assert.throws(()=>synthesisFinalize(f.store,f.scope,{synthesisId:b.id,reviewIds:[f.claims[0].id]}),/TYPE/);
 assert.equal(f.store.readBlob(f.synthesis.reportSha256).length>0,true);
 }finally{f.store.close();}
});
test('SEARCH_GAP cannot finalize without immutable search boundaries; payload rejects author certification',()=>{
 const f=fixture();try{const gap=claimRegister(f.store,f.scope,{text:'Within the stated query boundary no direct study was retrieved.',claimType:'SEARCH_GAP',importance:'CENTRAL',scope:scopeData,evidenceLinks:[]});assert.throws(()=>synthesisRegister(f.store,f.scope,{taskType:'TARGET_DOSSIER',title:'Gap',sections:[{title:'Gap',blocks:[{markdown:gap.text,claimIds:[gap.id]}]}]}),/BOUNDARY/);assert.throws(()=>gapRegister(f.store,f.scope,{claimId:gap.id,searchLogIds:[],boundary:{},priorArtClaimIds:[],remainingUnknowns:[],proposedNovelty:'all unknown',authorStatus:'REVIEWED_BOUNDED'}),/SCHEMA/);
 }finally{f.store.close();}
});
test('specialists can deliver bounded reports without privilege escalation and UI escapes scientific data',()=>{
 assert.ok(experts.evidence.tools.includes('science_synthesis_finalize'));for(const n of ['science_run','science_review','science_endpoint','science_claim_repair'])assert.ok(!experts.evidence.tools.includes(n));assert.ok(!experts.review.tools.includes('science_review'));
 assert.equal(routeTask({question:'fact',taskType:'QUICK_FACT'}).mode,'DIRECT');
 const f=fixture();try{const html=render(f.scope,[{...f.source,publicationIdentity:{title:'<script>evil</script>'}},f.span,f.claims[0],f.synthesis],'csrf','nonce');assert.ok(html.includes('语义复核未运行'));assert.ok(html.includes('&lt;script&gt;'));assert.ok(!html.includes('<script>evil'));
 }finally{f.store.close();}
});

test('report active links and author-owned status injection are rejected with a correctable field',()=>{
 const f=fixture();try{assert.throws(()=>synthesisRegister(f.store,f.scope,{taskType:'QUICK_FACT',title:'Unsafe',sections:[{title:'X',blocks:[{markdown:'[click](javascript:alert(1))',claimIds:[f.claims[0].id]}]}]}),/ACTIVE_CONTENT/);assert.throws(()=>claimRegister(f.store,f.scope,{text:'text'}),/claimType/);}finally{f.store.close();}
});
