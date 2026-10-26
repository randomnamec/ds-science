import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, realpathSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Store,hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { validateReview, review } from '../../packages/dsh-science-workbench/src/reviewer.mjs';
import { catalog, query, buildRequest } from '../../packages/dsh-science-workbench/mcp/catalog.mjs';
import { skillDefinitions, discover } from '../../packages/dsh-science-workbench/src/skills.mjs';
import { render } from '../../packages/dsh-science-workbench/src/ui.mjs';
import { routeTask, payloadHash } from '../../packages/dsh-science-workbench/src/workflow.mjs';
import { pollRecord, readRecord } from './native_poll.mjs';

test('native record polling caps transient fetch retries across the whole wait', async()=>{
 let calls=0;
 const read=async()=>{
  calls++;
  if(calls%2===1)throw new TypeError('fetch failed');
  return {status:'RUNNING'};
 };
 await assert.rejects(
  pollRecord({read,maxPolls:50,retryLimit:5,pause:async()=>{}}),
  error=>error instanceof TypeError&&error.message==='fetch failed'
 );
 assert.equal(calls,11);
});

test('native record polling tolerates bounded intermittent failures and returns completion', async()=>{
 const sequence=[new TypeError('fetch failed'),{status:'RUNNING'},new TypeError('fetch failed'),{status:'COMPLETED',id:'run-1'}];
 const record=await pollRecord({read:async()=>{const value=sequence.shift();if(value instanceof Error)throw value;return value;},maxPolls:10,retryLimit:5,pause:async()=>{}});
 assert.equal(record.id,'run-1');
 assert.equal(sequence.length,0);
});

test('single idempotent record reads retry five transient fetch failures, then stop', async()=>{
 let calls=0;
 await assert.rejects(
  readRecord({read:async()=>{calls++;throw new TypeError('fetch failed');},retryLimit:5,pause:async()=>{}}),
  error=>error instanceof TypeError&&error.message==='fetch failed'
 );
 assert.equal(calls,6);
});

function fixture(){const root=realpathSync(mkdtempSync(join(tmpdir(),'science-store-')));return{root,store:new Store(root),scope:{project:'a',session:'s'}};}
test('artifact versions preserve bytes, dependencies, project fences and pinned annotations',()=>{
 const {store,scope}=fixture();try{
 const a=store.artifact(scope,{name:'data.csv',bytes:Buffer.from('one')});const b=store.artifact(scope,{name:'data.csv',bytes:Buffer.from('two'),inputs:[a.id]});
 assert.equal(b.version,2);assert.equal(b.previous,a.id);assert.equal(store.readBlob(a.sha256).toString(),'one');assert.throws(()=>store.get(a.id,'b'),/NOT_FOUND/);
 assert.throws(()=>store.annotate(scope,{artifactId:b.id,sha256:a.sha256,anchor:'line1',text:'x'}),/VERSION_MISMATCH/);
 assert.equal(store.annotate(scope,{artifactId:a.id,sha256:a.sha256,anchor:'line1',text:'x'}).artifactId,a.id);
 }finally{store.close();}
});
test('blob corruption is detected, not silently accepted as evidence',()=>{
 const {store,scope,root}=fixture();try{const a=store.artifact(scope,{name:'x',bytes:Buffer.from('data')});writeFileSync(join(root,'blobs',a.sha256),'changed');assert.throws(()=>store.readBlob(a.sha256),/CORRUPT/);}finally{store.close();}
});
test('concurrent hosts cannot recover or modify another live host\'s store',()=>{
 const {store,root}=fixture();try{assert.throws(()=>new Store(root),/ALREADY_IN_USE/);}finally{store.close();}
});
test('crash recovery marks incomplete work interrupted and keeps exact submitted code',()=>{
 const {store,scope,root}=fixture();const r=store.create('run',scope,{status:'RUNNING',code:'x=1'});store.close();const reopened=new Store(root);try{assert.equal(reopened.get(r.id,'a').status,'INTERRUPTED');assert.equal(reopened.get(r.id,'a').code,'x=1');}finally{reopened.close();}
});
test('approval and repair state cannot be confused with completion',()=>{
 const {store,scope}=fixture();try{const p=store.create('plan',scope,{requiresApproval:true,status:'AWAITING_APPROVAL'});assert.throws(()=>store.checkPlan(scope,p.id),/NOT_APPROVED/);store.decidePlan(scope,p.id,true);store.checkPlan(scope,p.id);assert.throws(()=>store.checkPlan(scope,null,true),/REQUIRED/);
 const a=store.artifact(scope,{name:'fixed',bytes:Buffer.from('x')});const f=store.create('finding',scope,{status:'OPEN'});assert.equal(store.claimRepair(scope,f.id,a.id,'fixed').status,'CLAIMED_FIXED');}finally{store.close();}
});
test('review rejects fabricated evidence, invalid verdict and contradictory pass',()=>{
 assert.throws(()=>validateReview({verdict:'PASS',summary:'x',findings:[{severity:'FAIL',issue:'x',repair:'x',evidenceIds:['a']}]},['a']),/INCONSISTENT/);
 assert.throws(()=>validateReview({verdict:'WARN',summary:'x',findings:[{severity:'WARN',issue:'x',repair:'x',evidenceIds:['invented']}]},['a']),/EVIDENCE_INVALID/);
 assert.equal(validateReview({verdict:'INCONCLUSIVE',summary:'missing data',findings:[]},['a']).verdict,'INCONCLUSIVE');
});
test('all 34 skills are loadable, uniquely discoverable and contain method-specific contracts',()=>{
 const skills=skillDefinitions();assert.equal(skills.length,34);assert.equal(new Set(skills.map(s=>s.name)).size,34);
 for(const skill of skills){assert.ok(skill.content.length>1000);assert.equal(discover(skill.name,1)[0].name,skill.name);}
 assert.ok(discover('scvi raw counts batch',4).some(s=>s.name==='science-scvi-tools'));
});
test('all 24 connector groups expose concrete operations and fixed HTTPS origins',()=>{
 const groups=catalog();assert.equal(groups.length,24);let operations=0;
 for(const group of groups)for(const op of group.operations){const params={};for(const f of op.fields.filter(f=>!f.endsWith('?')))params[f]=({id:group.group==='zinc'?'ZINC000000000001':'TP53',query:'TP53',species:'homo_sapiens',from:'2026-01-01',to:'2026-01-02'})[f];assert.ok(buildRequest({group:group.group,operation:op.name,params}).target.startsWith('https://'));operations++;}
 assert.ok(operations>=50);assert.throws(()=>buildRequest({group:'pubmed',operation:'search',params:{query:'x',url:'http://localhost'}}),/UNKNOWN/);
});
test('public API provenance preserves raw response and refuses failures/oversize responses',async()=>{
 const args={group:'pubmed',operation:'search',params:{query:'TP53'}};
 const value=await query(args,{fetchImpl:async(target,options)=>{assert.equal(options.redirect,'error');return new Response('{"evidence":"raw"}',{headers:{'content-type':'application/json'}});}});assert.equal(value.body,'{"evidence":"raw"}');assert.equal(value.provenance.scientificSupport,'NOT_ASSESSED');
 await assert.rejects(query(args,{fetchImpl:async()=>new Response('no',{status:429})}),/HTTP_429/);
 await assert.rejects(query(args,{fetchImpl:async()=>new Response(new Uint8Array(4*1024*1024+1))}),/LIMIT/);
});
test('workbench escapes hostile artifact and comment text, protects prior version context',()=>{
 const html=render({session:'s',root:'/test'},[{kind:'annotation',id:'a',text:'<script>alert(1)</script>',anchor:'line1',artifactId:'x'}],'csrf','nonce');assert.ok(!html.includes('<script>alert'));assert.ok(html.includes('&lt;script&gt;'));assert.ok(html.includes('nonce="nonce"'));
});
test('independent reviewer must explicitly verify a repair before resolving it',async()=>{
 const {store,scope}=fixture();try{
 const a=store.artifact(scope,{name:'result',bytes:Buffer.from('corrected'),mediaType:'text/plain'});
 const f=store.create('finding',scope,{status:'OPEN',issue:'check mean',repair:'recalculate',evidenceIds:[a.id]});store.claimRepair(scope,f.id,a.id,'updated table');
 let resolveFinding=false;
 const ctx={llm:{async *stream(options){assert.equal(options.tools.length,0);const data=JSON.parse(options.messages[0].content[0].text);assert.equal(data.proposedRepairs[0].id,f.id);yield{type:'text-delta',text:JSON.stringify({verdict:'PASS',summary:'fixture only',findings:[],resolvedFindingIds:resolveFinding?[f.id]:[]})};yield{type:'finish',reason:{kind:'stop'}};}}};
 const config={reviewerEnabled:true,reviewerProvider:'fixture',reviewerModel:'fixture'};
 await review(ctx,store,scope,config,{artifactIds:[a.id]},new AbortController().signal);assert.equal(store.get(f.id,scope.project).status,'CLAIMED_FIXED');
 resolveFinding=true;await review(ctx,store,scope,config,{artifactIds:[a.id]},new AbortController().signal);assert.equal(store.get(f.id,scope.project).status,'RESOLVED');
 await assert.rejects(review(ctx,store,scope,config,{artifactIds:[a.id]},new AbortController().signal),/ROUND_LIMIT/);
 }finally{store.close();}
});
test('simple tasks remain direct while complexity adds only relevant decisions',()=>{
 assert.equal(routeTask({question:'plot local values'}).mode,'DIRECT');
 const complex=routeTask({question:'compare cohorts',stages:3});assert.equal(complex.mode,'PLAN');assert.equal(complex.requiresApproval,false);
 assert.equal(routeTask({question:'remote model',remote:true,paid:true}).requiresApproval,true);
 assert.throws(()=>routeTask({question:'x',stages:0}),/INVALID/);
});
test('scoped grants bind session, resource, exact endpoint payload, objects, expiry and attempts',()=>{
 const {store,scope}=fixture();try{
 const input=store.artifact(scope,{name:'data',bytes:Buffer.from('input')});
 const grant={action:'endpoint',resource:'model',inputs:[input.id],outputs:[],maxCalls:1,maxRuntimeMs:180000,expiresAt:new Date(Date.now()+60000).toISOString(),payloadHash:payloadHash({tool:'mcp__test__model',arguments:{a:1,b:2}})};
 const p=store.create('plan',scope,{title:'model',steps:['one'],checks:['inspect'],stopConditions:'stop on error',requiresApproval:true,status:'AWAITING_APPROVAL',authorization:grant});
 const op={...grant,timeoutMs:180000};
 assert.throws(()=>store.authorize(scope,p.id,op,true),/NOT_APPROVED/);store.decidePlan(scope,p.id,true);
 assert.throws(()=>store.authorize({...scope,session:'different'},p.id,op,true),/SESSION_MISMATCH/);
 assert.throws(()=>store.authorize(scope,p.id,{...op,resource:'other'},true),/RESOURCE_MISMATCH/);
 assert.throws(()=>store.authorize(scope,p.id,{...op,inputs:['different']},true),/OBJECT_MISMATCH/);
 assert.throws(()=>store.authorize(scope,p.id,{...op,payloadHash:payloadHash({})},true),/PAYLOAD_MISMATCH/);
 assert.throws(()=>store.authorize(scope,p.id,{...op,timeoutMs:180001},true),/RUNTIME_EXCEEDED/);
 assert.equal(store.get(p.id,scope.project).authorizationUsed,undefined);
 store.authorize(scope,p.id,op,true);assert.equal(store.get(p.id,scope.project).authorizationUsed,1);
 assert.throws(()=>store.authorize(scope,p.id,op,true),/EXHAUSTED/);
 const q=store.create('plan',scope,{requiresApproval:false,status:'READY'});assert.throws(()=>store.authorize(scope,q.id,op,true),/NOT_APPROVED/);
 const changed=store.create('plan',scope,{requiresApproval:true,status:'AWAITING_APPROVAL',authorization:grant});store.decidePlan(scope,changed.id,true);store.update(changed.id,scope.project,{authorization:{...grant,resource:'new'}});assert.throws(()=>store.authorize(scope,changed.id,op,true),/TERMS_CHANGED/);
 const expired=store.create('plan',scope,{requiresApproval:true,status:'APPROVED',authorization:{...grant,expiresAt:'2000-01-01'}});assert.throws(()=>store.authorize(scope,expired.id,op,true),/EXPIRY/);
 assert.equal(payloadHash({b:2,a:1}),payloadHash({a:1,b:2}));
 }finally{store.close();}
});
test('artifact context links real code, exact versions and unresolved repairs; old findings do not silently migrate',()=>{
 const {store,scope}=fixture();try{
 const input=store.artifact(scope,{name:'in.csv',bytes:Buffer.from('1')});const run=store.create('run',scope,{code:'x=1',language:'python',status:'COMPLETED',environment:{version:'test'}});
 const a=store.artifact(scope,{name:'result',bytes:Buffer.from('old'),inputs:[input.id],runId:run.id});const b=store.artifact(scope,{name:'result',bytes:Buffer.from('new'),inputs:[input.id],runId:run.id});
 const f=store.create('finding',scope,{status:'OPEN',issue:'wrong calculation',evidenceIds:[a.id]});
 assert.equal(store.artifactContext(scope,b.id).linkedRecords.length,0);
 store.claimRepair(scope,f.id,b.id,'recomputed');const context=store.artifactContext(scope,b.id);
 assert.equal(context.generatingRun.codePreview,'x=1');assert.equal(context.inputs[0].id,input.id);assert.equal(context.linkedRecords[0].status,'CLAIMED_FIXED');assert.equal(context.linkedRecords[0].repairArtifactId,b.id);
 assert.equal(store.artifactContext(scope,a.id).artifact.sha256,a.sha256);assert.throws(()=>store.artifactContext({...scope,project:'other'},a.id),/NOT_FOUND/);
 }finally{store.close();}
});
test('managed SSH artifact context resolves its verified job, frozen code and locked environment',()=>{
 const {store,scope}=fixture();try{
 const codeText='print(1)\n'+'# reviewed\n'.repeat(500);
 const code=store.create('compute-code',scope,{code:codeText,code_hash:hash(codeText),language:'python'});
 const plan=store.create('compute-plan',scope,{spec_hash:'plan-hash',spec:{backend_id:'ssh-pi',code_id:code.id,code_hash:code.code_hash,environment:{locked:{version:'3.10.12',fingerprint:'measured'}}}});
 const job=store.create('compute-job',scope,{backend_id:'ssh-pi',plan_id:plan.id,plan_hash:plan.spec_hash,spec_hash:'wire-hash',status:'COMPLETED',collection_status:'VERIFIED',termination_confirmed:true,outputs:[]});
 const source={kind:'managed-compute',job_id:job.id,backend_id:'ssh-pi',spec_hash:job.spec_hash};
 const artifact=store.artifact(scope,{name:'PI-result.png',bytes:Buffer.from('png'),mediaType:'image/png',source});
 store.update(job.id,scope.project,{outputs:[artifact.id]},'trusted-compute');
 const context=store.artifactContext(scope,artifact.id),compute=context.generatingCompute;
 assert.equal(context.generatingRun,null);assert.equal(compute.jobId,job.id);assert.equal(compute.planId,plan.id);
 assert.equal(compute.codeId,code.id);assert.equal(compute.codeHash,hash(codeText));assert.equal(compute.codePreview.length,4000);assert.equal(compute.codeTruncated,true);
 assert.equal(compute.environment.version,'3.10.12');assert.equal(compute.collectionStatus,'VERIFIED');assert.equal(compute.scientificReview,'NOT_RUN');
 const html=render(scope,[artifact],'csrf','nonce',{focus:context});assert.ok(html.includes(code.id)&&html.includes(job.id)&&html.includes('3.10.12'));assert.ok(!html.includes('外部资料，无生成计算'));
 const unowned=store.artifact(scope,{name:'not-a-job-output',bytes:Buffer.from('other'),source});
 assert.deepEqual(store.artifactContext(scope,unowned.id).generatingCompute,{kind:'managed-compute',status:'UNRESOLVED',reason:'GENERATOR_RECORDS_NOT_VERIFIED'});
 assert.throws(()=>store.artifactContext({...scope,project:'foreign'},artifact.id),/NOT_FOUND/);
 }finally{store.close();}
});
test('recovery preserves human ownership and reports interrupted work without automatic replay',()=>{
 const {store,scope,root}=fixture();store.setKernelOwner(scope,'python','user');const run=store.create('run',scope,{status:'RUNNING',code:'print(1)'});const review=store.create('review',scope,{status:'RUNNING'});const c=store.create('continuation',scope,{status:'PREPARING'});store.create('remote-job',scope,{status:'RUNNING',remoteId:'remote-1'});store.close();
 const reopened=new Store(root);try{assert.equal(reopened.kernelOwner(scope,'python'),'user');assert.equal(reopened.kernelOwner({...scope,session:'another'},'python'),'agent');const result=reopened.recovery(scope);assert.equal(result.automaticReplay,false);assert.ok(result.cursor>0);for(const id of [run.id,review.id,c.id])assert.equal(result.items.find(x=>x.id===id).status,'INTERRUPTED');assert.equal(result.items.find(x=>x.kind==='remote-job').next,'RECHECK_REMOTE_STATUS');}finally{reopened.close();}
});
