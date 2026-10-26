import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync,realpathSync,rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { Store } from '../../packages/dsh-science-workbench/src/store.mjs';
import { activitySnapshot,activityStatus } from '../../packages/dsh-science-workbench/src/runtime/activity.mjs';
import { traced,execution,dispatch } from './runtime-fixture.mjs';

function fixture(t){
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-activity-'))),store=new Store(root),f=traced(store);
  t.after(()=>{f.runtime.close();store.close();rmSync(root,{recursive:true,force:true});});
  f.view=options=>activitySnapshot(f.runtime,f.scope,options);return f;
}

test('presentation keeps missing stages unobserved and cancellations distinct from failures',()=>{
  assert.equal(activityStatus([]),'NOT_OBSERVED');assert.equal(activityStatus([{status:'CANCELLED'}]),'CANCELLED');
  assert.equal(activityStatus([{status:'COMPLETED'},{status:'RUNNING'}]),'RUNNING');
  assert.equal(activityStatus([{status:'FAILED'},{status:'COMPLETED'}]),'FAILED');
  assert.equal(activityStatus([{status:'RECOVERY_REQUIRED'}]),'WAITING');
  assert.equal(activityStatus([{status:'SUBMITTING'}]),'RUNNING');
});

test('long runs retain the latest requests and aggregate stages beyond detail limits',async t=>{
  const f=fixture(t);
  f.runtime.observe(f.scope,{seq:0,type:'turn/start',data:{turn:1}});
  const request={sessionId:'s',provider:'deepseek',model:'deepseek-flash',messages:[],tools:[]};
  for(let i=0;i<50;i++)for await(const _ of f.runtime.stream(request,async function*(){yield{type:'finish',reason:{kind:'completed'}};})){}
  const pending=f.runtime.stream(request,async function*(){yield{type:'text-delta',text:'live'};});
  await pending.next();t.after(()=>pending.return());
  const run=f.view().runs[0];
  for(let i=0;i<205;i++){
    const tool=f.runtime.lineage.createTool(f.scope,run.id,{callId:'limit-'+i,name:'native',arguments:{},status:'RUNNING'});
    if(i<204)f.runtime.lineage.updateTool(f.scope,tool.id,'COMPLETED');
  }
  const view=f.view().runs[0];
  assert.equal(view.models.length,50);assert.equal(view.models.at(-1).status,'STREAMING');
  assert.deepEqual(view.stages[0],{id:'model',label:'模型请求',status:'RUNNING',count:51});
  assert.equal(view.tools.length,200);assert.equal(view.stages[1].status,'RUNNING');assert.equal(view.stages[1].count,205);
  assert.equal(view.truncated,true);
});

test('native phases, failed attempt, exact model binding and created gallery outputs share the P1 run',async t=>{
  const f=fixture(t),input=f.store.artifact(f.scope,{name:'private-input.png',bytes:Buffer.from('secret input'),mediaType:'image/png'});
  f.runtime.observe(f.scope,{seq:0,type:'turn/start',data:{turn:7}});
  const before=f.view();assert.equal(before.runs[0].stages[0].status,'NOT_OBSERVED');
  for await(const _ of f.runtime.stream({sessionId:'s',provider:'deepseek',model:'deepseek-flash',messages:[],tools:[]},async function*(){
    yield{type:'block-end',block:{type:'tool-call',id:'native-call',name:'plot',arguments:'{}'}};
    yield{type:'finish',reason:{kind:'tool-calls'}};
  })){}
  let artifact;
  await dispatch(f,execution('plot',{}, {callId:'native-call'}),()=>{
    f.store.artifact(f.scope,{name:'internal-payload.json',bytes:Buffer.from('{}'),source:{kind:'managed-compute-payload'}});
    artifact=f.store.artifact(f.scope,{name:'result.png',bytes:Buffer.from('secret output'),mediaType:'image/png',inputs:[input.id]});
  });
  await dispatch(f,execution('failed'),()=>{}, {finalResult:{isError:true,error:{info:{code:'NETWORK_BLOCKED'}},content:[{text:'secret error body'}]}});
  f.runtime.observe(f.scope,{seq:1,type:'turn/end',data:{turn:7,reason:{kind:'completed'}}});
  const view=f.view(),run=view.runs[0];
  assert.equal(run.status,'COMPLETED');assert.equal(run.stages[1].status,'FAILED','a recovered turn must retain failed attempts');
  assert.equal(run.models[0].provider,'deepseek');assert.equal(run.tools[0].modelBinding,'EXACT_CALL_ID_NAME_ARGUMENTS');
  assert.equal(run.tools[0].modelRequestId,run.models[0].id);assert.equal(run.failures[0].errorCode,'NETWORK_BLOCKED');
  assert.deepEqual(run.artifacts.map(a=>a.id),[artifact.id]);assert.equal(run.artifacts[0].previewable,true);
  assert.ok(run.artifacts[0].context.includes(artifact.id));assert.ok(run.chain.includes(run.id));
  assert.equal(run.scientificValidation,'NOT_ASSESSED');
  assert.ok(!/secret input|secret output|secret error body|manifest_blob/.test(JSON.stringify(view)));
  assert.deepEqual(f.view(),view,'revision is stable without a mutation');
  assert.equal(f.view({turn:7}).runs[0].id,run.id);assert.equal(f.view({turn:8}).runs.length,0);
  assert.throws(()=>f.view({turn:-1}),/CURSOR_INVALID/);
  assert.throws(()=>activitySnapshot(f.runtime,{...f.scope,session:'other'},{runId:run.id}),/NOT_FOUND/);
});

test('late SSH output changes the projection after native completion and keeps original provenance',async t=>{
  const f=fixture(t);let job;
  f.store.create('compute-backend',{project:'COMPUTE_CONFIGURATION',session:'config'},{type:'ssh'},'owned-ssh');
  await dispatch(f,execution('submit'),()=>{job=f.store.create('compute-job',f.scope,{status:'SUBMITTED',backend_id:'owned-ssh',outputs:[]});});
  const before=f.view(),id=before.runs[0].id;assert.equal(before.runs[0].status,'COMPLETED');
  assert.equal(before.runs[0].stages[2].status,'RUNNING');
  await f.runtime.withRecord(f.scope,job.id,async()=>{
    const output=f.store.artifact(f.scope,{name:'late.png',bytes:Buffer.from('png'),mediaType:'image/png'});
    f.store.update(job.id,'p',{status:'COMPLETED',outputs:[output.id],collection_status:'VERIFIED',termination_confirmed:true},'trusted-compute');
  });
  const after=f.view();assert.notEqual(after.revision,before.revision);assert.equal(after.runs[0].id,id);
  assert.equal(after.runs[0].stages[2].label,'SSH 作业');assert.equal(after.runs[0].stages[2].status,'COMPLETED');
  assert.equal(after.runs[0].artifacts.length,1);assert.equal(after.runs[0].jobs[0].collection_status,'VERIFIED');
});

test('bounded snapshots expose truncation, reject arbitrary error text and never mutate research records',async t=>{
  const f=fixture(t);
  await dispatch(f,execution('many'),()=>{for(let i=0;i<205;i++)f.store.artifact(f.scope,{name:'image-'+i+'.png',bytes:Buffer.from('p'),mediaType:'image/png'});},
    {finalResult:{isError:true,error:{info:{code:'token=private-value'}},content:[]}});
  const count=f.store.db.prepare('SELECT COUNT(*) AS n FROM events').get().n;
  const run=f.view().runs[0];assert.equal(run.artifacts.length,200);assert.equal(run.truncated,true);assert.equal(run.failures[0].errorCode,null);
  assert.ok(!JSON.stringify(run).includes('private-value'));
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM events').get().n,count);
});

test('a background job remains visible beyond ten newer completed turns, and run-level failure is shown',async t=>{
  const f=fixture(t);
  await dispatch(f,execution('background'),()=>f.store.create('compute-job',f.scope,{status:'RUNNING'}));
  const background=f.view().runs[0].id;
  for(let i=0;i<12;i++){
    const run=f.runtime.journal.accept(f.scope,{requestKey:'newer-'+i,input:'fixture'});
    f.runtime.journal.transition(f.scope,run.id,i===11?'FAILED':'CANCELLED');
  }
  const view=f.view();assert.equal(view.runs[0].id,background);assert.equal(view.hasMore,true);
  assert.equal(view.runs[1].failures[0].kind,'run');assert.equal(view.runs[1].failures[0].status,'FAILED');
});
