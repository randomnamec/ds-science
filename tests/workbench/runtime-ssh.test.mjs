import test from 'node:test';
import assert from 'node:assert/strict';
import { hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { payloadHash } from '../../packages/dsh-science-workbench/src/workflow.mjs';
import { SSHBackend } from '../../packages/dsh-science-workbench/src/compute/ssh.mjs';
import { reproductionBundle } from '../../packages/dsh-science-workbench/src/reproduction.mjs';
import { fixture,grant,code,plan,user,MockBackend } from './compute-fixture.mjs';
import { traced,execution,dispatch } from './runtime-fixture.mjs';

// Exercise the real SSHBackend RPC boundary without connecting to an external host.
function sshFixture({ambiguous=false,storage,projectRoot,remote=new MockBackend()}={}) {
  const wire=[];
  const adapter=new SSHBackend({type:'ssh'},{async request(message){
    wire.push(structuredClone(message));
    switch(message.action){
      case 'probe':return remote.probe();
      case 'submit':{
        const reply=await remote.submit(message.spec,message.permit);
        if(ambiguous)throw Error('OWNED_TRANSPORT_LOST_AFTER_ACCEPTANCE');return reply;
      }
      case 'reconcile':return remote.reconcile({id:message.id});
      case 'status':return remote.getStatus(message.jobs);
      case 'collect':return remote.collectArtifacts();
      case 'logs':return remote.readLogs();
      case 'cancel':return remote.cancel({id:message.id});
      default:assert.fail('Unexpected SSH action '+message.action);
    }
  }});
  const f=fixture({adapter,storage,projectRoot}),trace=traced(f.store,f.scope,f.service);
  f.store.update('compute-backend-local','COMPUTE_CONFIGURATION',{type:'ssh',permit_key_path:f.compute.keyPath},'trusted-compute');
  f.compute.versionGate=async()=>({id:'owned-version-check',status:'READY',lockedEnvironment:f.environment});
  return {...f,...trace,wire,remote,async close(){trace.runtime.close();await f.close();}};
}
async function readyPlan(f,extra={}) {
  grant(f,{operations:['connect','probe','execute','upload','read','download','cancel','cleanup']});
  await f.compute.probe(f.scope,'compute-backend-local');
  const c=code(f),args={check_id:'owned-version-check',...extra};
  let p=await plan(f,c,args);
  for(let i=0;i<2&&p.status==='BLOCKED';i++){
    assert.match(p.missing.join(','),/PAYLOAD_CLASSIFICATION_REQUIRED/);
    const a=f.store.all(f.scope.project,'artifact').findLast(a=>a.source?.kind==='managed-compute-payload');
    f.compute.labelData(f.scope,a.id,'SYNTHETIC',user,'controlled SSH RPC fixture');
    grant(f,{operations:['upload'],input_ids:[a.id]});p=await plan(f,c,args);
  }
  assert.equal(p.status,'READY');return {p,c};
}
async function nativeCall(f,{turn=1,seq=0,name='science_compute_submit',body}) {
  f.runtime.observe(f.scope,{seq,type:'turn/start',data:{turn}});
  const callId='owned-'+turn,call={type:'tool-call',id:callId,name,arguments:'{}'};
  for await(const _ of f.runtime.stream({provider:'deepseek',model:'deepseek-flash',sessionId:'s',messages:[],tools:[]},async function*(){
    yield{type:'block-end',block:call};yield{type:'finish',reason:{kind:'tool-calls'}};
  })){}
  f.runtime.observe(f.scope,{seq:seq+1,type:'tool/call',data:{turn,step:1,callId,name,arguments:'{}'}});
  const run=f.runtime.journal.current(f.scope),result=await dispatch(f,execution(name,{}, {callId}),body);
  assert.equal(result.isError,false,JSON.stringify(result.error));
  f.runtime.observe(f.scope,{seq:seq+2,type:'tool/result',sourceEventSeqs:[seq+1],data:{turn,step:1,message:{callId,isError:false,content:[]}}});
  f.runtime.observe(f.scope,{seq:seq+3,type:'turn/end',data:{turn,reason:{kind:'completed'}}});return run.id;
}

test('SSH ambiguous admission, restart reconciliation and later collection preserve one origin without resubmission',async()=>{
  let f=sshFixture({ambiguous:true}),saved;
  try{
    let p,job;
    const runId=await nativeCall(f,{body:async()=>{({p}=await readyPlan(f));job=await f.compute.submit(f.scope,p.id);}});
    assert.equal(job.status,'SUBMISSION_UNKNOWN');assert.equal(job.reservation,'HELD');
    const sent=f.wire.find(m=>m.action==='submit');
    assert.equal(sent.permit.spec_hash,job.spec_hash);
    assert.equal(p.spec_hash,payloadHash(f.store.get(p.id,f.scope.project,'compute-plan').spec));
    assert.equal(sent.spec.runtimeRunId,undefined);assert.equal(sent.permit.toolCallId,undefined);
    saved={storage:f.state,projectRoot:f.root,remote:f.remote,runId,jobId:job.id,planId:p.id,sent};
  }finally{await f.close();}
  f=sshFixture(saved);
  try{
    assert.equal((await f.compute.submit(f.scope,saved.planId)).id,saved.jobId);
    assert.equal(f.wire.filter(m=>m.action==='submit').length,0);
    assert.equal(f.remote.calls.filter(m=>m.action==='submit').length,1);
    let job=await f.compute.reconcile(f.scope,saved.jobId);assert.equal(job.remote_id,'owned-'+job.id);
    f.remote.states.set(job.id,{status:'COMPLETED',supervised:true,exit_code:null,termination_confirmed:false});
    job=await f.compute.status(f.scope,job.id);assert.equal(job.status,'RECOVERY_REQUIRED');
    await assert.rejects(f.compute.collect(f.scope,job.id),/NOT_VERIFIED/);
    f.remote.states.set(job.id,{status:'COMPLETED',supervised:true,exit_code:0,termination_confirmed:true});
    job=await f.compute.status(f.scope,job.id);assert.equal(job.reservation,'RELEASED');
    f.remote.artifacts={exit_code:0,termination_confirmed:true,artifacts:[{path:'result.json',bytes:1,sha256:'0'.repeat(64),base64:'YQ=='}]};
    await assert.rejects(f.compute.collect(f.scope,job.id),/HASH_OR_SIZE/);
    assert.deepEqual(f.compute.getJob(f.scope,job.id).outputs,[]);
    const bytes=Buffer.from('{"value":42}');
    f.remote.artifacts={exit_code:0,termination_confirmed:true,artifacts:[{path:'result.json',bytes:bytes.length,sha256:hash(bytes),base64:bytes.toString('base64')}]};
    const collectingRun=await nativeCall(f,{turn:2,seq:4,name:'science_compute_collect',body:async()=>{job=await f.compute.collect(f.scope,job.id);}});
    assert.equal(job.collection_status,'VERIFIED');assert.equal(job.scientific_review,'NOT_RUN');
    const output=f.store.get(job.outputs[0],f.scope.project,'artifact');assert.equal(output.sha256,hash(bytes));
    const origin=f.runtime.lineage.chain(f.scope,saved.runId),collector=f.runtime.lineage.chain(f.scope,collectingRun);
    assert.equal(origin.run.status,'COMPLETED');assert.equal(collector.run.status,'COMPLETED');
    assert.ok(origin.edges.some(e=>e.from.id===job.id&&e.to.id===output.id&&e.relation==='PRODUCED_RECORD'));
    assert.ok(collector.edges.some(e=>e.from.kind==='tool'&&e.to.id===output.id&&e.relation==='CREATED_RECORD'));
    const jobNode=origin.nodes.find(n=>n.id===job.id).data;
    assert.equal(jobNode.backendType,'ssh');assert.equal(jobNode.spec_hash,saved.sent.permit.spec_hash);
    assert.equal(jobNode.remote_id,job.remote_id);assert.ok(origin.nodes.some(n=>n.id===saved.planId));
    const reverse=f.runtime.lineage.record(f.scope,output.id);assert.equal(reverse.runs.length,2);
    const run=f.store.create('run',f.scope,{code:'print(42)',inputs:[],outputs:[output.id],computeJobIds:[job.id]});
    const bundle=reproductionBundle(f.service,f.scope,run.id),snapshot=bundle.runtimeProvenance;
    const {sha256,...snapshotBody}=snapshot;assert.equal(sha256,payloadHash(snapshotBody));
    assert.ok(snapshot.chains.some(c=>c.run.id===saved.runId));assert.equal(snapshot.scientificValidation,'NOT_ASSESSED');
    const serialized=JSON.stringify(snapshot);
    assert.ok(!serialized.includes(saved.sent.permit.signature));assert.ok(!serialized.includes('private artifact body'));
    assert.ok(f.wire.every(m=>!Object.keys(m).some(k=>/trace|runtime/i.test(k))));
    assert.equal(f.runtime.routes.resolve().provider,'deepseek');
  }finally{await f.close();}
});

test('SSH remote artifact references retain job/hash ancestry without inventing a local download',async()=>{
  const f=sshFixture();try{
    let job;
    const runId=await nativeCall(f,{body:async()=>{const {p}=await readyPlan(f);job=await f.compute.submit(f.scope,p.id);}});
    f.remote.states.set(job.id,{status:'COMPLETED',supervised:true,exit_code:0,termination_confirmed:true});await f.compute.status(f.scope,job.id);
    f.remote.artifacts={exit_code:0,termination_confirmed:true,artifacts:[{path:'result.json',bytes:42,sha256:'a'.repeat(64),remote_ref:true,available:true}]};
    job=await f.compute.collect(f.scope,job.id);assert.deepEqual(job.outputs,[]);assert.equal(job.remote_artifact_ids.length,1);
    const ref=f.store.get(job.remote_artifact_ids[0],f.scope.project,'compute-remote-artifact'),chain=f.runtime.lineage.chain(f.scope,runId);
    assert.equal(ref.sha256,'a'.repeat(64));assert.equal(ref.job_id,job.id);
    assert.ok(chain.edges.some(e=>e.from.id===job.id&&e.to.id===ref.id&&e.relation==='PRODUCED_RECORD'));
    assert.equal(f.runtime.lineage.record(f.scope,ref.id).runs[0].runId,runId);
    assert.throws(()=>f.store.readBlob(ref.sha256),/ENOENT/);
  }finally{await f.close();}
});
