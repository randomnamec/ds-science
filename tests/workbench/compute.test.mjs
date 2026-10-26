import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync,realpathSync,writeFileSync,readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { EventEmitter } from 'node:events';
import { schemas,validate } from '../../packages/dsh-science-workbench/src/contracts.mjs';
import { payloadHash } from '../../packages/dsh-science-workbench/src/workflow.mjs';
import { runtime,checkGrant,observeHealth } from '../../packages/dsh-science-workbench/src/compute/policy.mjs';
import { slurmArguments,slurmState } from '../../packages/dsh-science-workbench/src/compute/slurm.mjs';
import { sshArgv,shellQuote } from '../../packages/dsh-science-workbench/src/compute/transport.mjs';
import { ColabBackend,COLAB_UPSTREAM } from '../../packages/dsh-science-workbench/src/compute/colab.mjs';
import { fixture,grant,code,plan,user,MockBackend } from './compute-fixture.mjs';

test('default deny and spoofed approval cause zero compute/transfer side effects',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});try{
    const c=code(f);const p=await plan(f,c);assert.equal(p.status,'BLOCKED');assert.equal(a.calls.length,0);
    await assert.rejects(f.compute.probe(f.scope,'compute-backend-local'),/NOT_AUTHORIZED/);
    assert.throws(()=>f.compute.approveGrant(f.scope,'made-up',{actor:'agent',approved:true}),/REAL_USER/);
    assert.throws(()=>validate(schemas['compute-job-plan'],{approved:true,review_pass:true}),/SCHEMA/);
    assert.equal(a.calls.length,0);
  }finally{await f.close();}
});
test('full model context requires trusted exact-payload classification and scoped destination upload',async()=>{
  const f=fixture({adapter:new MockBackend()});try{
    const payload={user:'controlled simulated review text',embeddedCode:'print(1)'},destination='reviewer:owned/mock';
    assert.throws(()=>f.compute.authorizeModelPayload(f.scope,payload,destination),/CLASSIFICATION_REQUIRED/);
    const a=f.store.all(f.scope.project,'artifact').find(a=>a.source?.kind==='managed-model-payload');
    f.compute.labelData(f.scope,a.id,'SYNTHETIC',user,'controlled simulated full review payload');
    grant(f,{operations:['upload','network'],input_ids:[a.id],network_destinations:[destination]});
    assert.equal(f.compute.authorizeModelPayload(f.scope,payload,destination).artifact_id,a.id);
    assert.throws(()=>f.compute.authorizeModelPayload(f.scope,{...payload,embeddedCode:'changed'},destination),/CLASSIFICATION_REQUIRED/);
    assert.throws(()=>f.compute.authorizeModelPayload(f.scope,payload,'reviewer:other/mock'),/CLASSIFICATION_REQUIRED/);
    const g=f.store.all(f.scope.project,'compute-grant')[0];await f.compute.revokeGrant(f.scope,g.id,user);
    assert.throws(()=>f.compute.authorizeModelPayload(f.scope,payload,destination),/NOT_AUTHORIZED/);
  }finally{await f.close();}
});
test('revocation synchronizes the protected policy of a configured local backend',async()=>{
  const f=fixture();try{
    const request=f.compute.requestBackend(f.scope,{type:'local',name:'owned-local'}),b=f.compute.configureBackend(f.scope,request.id,{type:'local',paid:false,executables:['/usr/bin/python3'],runtime_roots:[]},user);
    const g=grant(f,{backend_id:b.id});f.compute.adapter(b.id);await f.compute.revokeGrant(f.scope,g.id,user);
    const p=JSON.parse(readFileSync(join(f.compute.directory,b.id+'.policy.json')));assert.ok(p.revoked_grants.includes(g.id));
  }finally{await f.close();}
});
test('MOCK_SSH full code and fixed-data payload needs exact trusted classification even with zero input IDs',async()=>{
  const adapter=new MockBackend(),f=fixture({adapter});try{
    f.store.update('compute-backend-local','COMPUTE_CONFIGURATION',{type:'ssh',permit_key_path:f.compute.keyPath},'trusted-compute');
    grant(f,{operations:['connect','probe','execute','upload','read','download','cancel','cleanup']});await f.compute.probe(f.scope,'compute-backend-local');
    let metadataCalls=0;f.compute.versionGate=async()=>{metadataCalls++;return {id:'owned-version-check',status:'READY',lockedEnvironment:f.environment};};
    const c=code(f),args={check_id:'owned-version-check'};const first=await plan(f,c,args);assert.equal(first.status,'BLOCKED');assert.ok(first.missing[0].includes('PAYLOAD_CLASSIFICATION_REQUIRED'));assert.equal(metadataCalls,0);
    const approveLatest=()=>{const a=f.store.all(f.scope.project,'artifact').findLast(a=>a.source?.kind==='managed-compute-payload');f.compute.labelData(f.scope,a.id,'SYNTHETIC',user,'owned complete outgoing mock wire, including embedded code and metadata');grant(f,{operations:['upload'],input_ids:[a.id]});return a;};
    approveLatest();const second=await plan(f,c,args);assert.equal(second.status,'BLOCKED');assert.equal(metadataCalls,1);
    const payload=approveLatest();const ready=await plan(f,c,args);assert.equal(ready.status,'READY');const j=await f.compute.submit(f.scope,ready.id),sent=adapter.calls.find(c=>c.action==='submit');assert.equal(sent.permit.outbound_payload_hash,payload.sha256);assert.equal(sent.permit.outbound_payload_label,'SYNTHETIC');assert.ok(j.upload_grant_id);
    assert.throws(()=>f.compute.authorizeComputePayload(f.scope,{...sent.spec,fixed_files:{'request.json':'changed synthetic data'}},'compute-backend-local'),/CLASSIFICATION_REQUIRED/);
    const g=f.store.all(f.scope.project,'compute-grant').find(g=>g.id===j.upload_grant_id);await f.compute.revokeGrant(f.scope,g.id,user);assert.ok(adapter.calls.some(c=>c.action==='cancel'&&c.id===j.id));
  }finally{await f.close();}
});
test('MOCK_SSH aggregate wire above 32MB keeps exact bounded evidence and still requires trusted upload',async()=>{
  const adapter=new MockBackend(),f=fixture({adapter});try{
    const payload={code:'print("owned large-wire test")',inputs:[{base64:'A'.repeat(32*1024*1024)}]};
    assert.throws(()=>f.store.blob(Buffer.alloc(32*1024*1024+1)),/ARTIFACT_LIMIT_32MB/);
    assert.throws(()=>f.compute.authorizeComputePayload(f.scope,payload,'compute-backend-local'),/PAYLOAD_CLASSIFICATION_REQUIRED/);
    const a=f.store.all(f.scope.project,'artifact').findLast(a=>a.source?.kind==='managed-compute-payload');
    assert.equal(a.storage.kind,'external');assert.ok(a.bytes>32*1024*1024);
    const path=join(a.storage.root,a.storage.path),wire=readFileSync(path);
    assert.equal(hash(wire),a.sha256);assert.deepEqual(JSON.parse(wire),payload);
    f.compute.labelData(f.scope,a.id,'SYNTHETIC',user,'owned synthetic aggregate wire including all bytes');
    assert.throws(()=>f.compute.authorizeComputePayload(f.scope,payload,'compute-backend-local'),/UPLOAD_NOT_AUTHORIZED/);
    grant(f,{operations:['upload'],input_ids:[a.id]});
    const evidence=f.compute.authorizeComputePayload(f.scope,payload,'compute-backend-local');
    assert.equal(evidence.sha256,a.sha256);assert.equal(evidence.artifact_id,a.id);
    assert.equal(adapter.calls.length,0);
    assert.throws(()=>f.compute.authorizeComputePayload(f.scope,{...payload,code:'changed'},'compute-backend-local'),/CLASSIFICATION_REQUIRED/);
    writeFileSync(path,'tampered');
    assert.throws(()=>f.compute.authorizeComputePayload(f.scope,payload,'compute-backend-local'),/EXTERNAL_INPUT_CHANGED/);
  }finally{await f.close();}
});
test('MOCK_SSH signed revocation persists retry state, blocks admissions and requires confirmed cleanup',async()=>{
  let time=Date.now();const adapter=new MockBackend(),f=fixture({adapter,clock:()=>time});try{
    f.store.update('compute-backend-local','COMPUTE_CONFIGURATION',{type:'ssh',permit_key_path:f.compute.keyPath},'trusted-compute');const g=grant(f),messages=[];
    adapter.revoke=async r=>{messages.push(r);throw Error('MOCK_CONNECTION_UNAVAILABLE');};let r=await f.compute.revokeGrant(f.scope,g.id,user);assert.equal(r.status,'PENDING');assert.equal(r.remote_acknowledged,false);assert.match(messages[0].signature,/^[a-f0-9]{64}$/);assert.equal(messages[0].project,f.scope.project);
    assert.equal((await plan(f,code(f))).missing[0],'SCIENCE_REMOTE_REVOCATION_OR_CLEANUP_PENDING');
    for(let i=0;i<4;i++){time+=1000000;await f.compute.tick();}r=f.store.get(r.id,f.scope.project,'compute-revocation-control');assert.equal(r.status,'MANUAL_RECOVERY_REQUIRED');assert.equal(messages.length,5);
    time+=1000000;await f.compute.tick();assert.equal(messages.length,5);assert.throws(()=>f.store.update(r.id,f.scope.project,{status:'CONFIRMED'}),/TRUSTED_REVOCATION/);
    adapter.revoke=async r=>({status:'REVOKED',backend_id:r.backend_id,grant_id:r.grant_id});r=await f.compute.revokeGrant(f.scope,g.id,user);assert.equal(r.status,'CONFIRMED');assert.equal(r.remote_acknowledged,true);assert.equal(f.compute.revocationPending('compute-backend-local'),false);
  }finally{await f.close();}
});
test('MOCK_SSH all metadata queries authorize the exact inferred dependency payload before RPC',async()=>{
  const adapter=new MockBackend(),f=fixture({adapter});try{
    f.store.update('compute-backend-local','COMPUTE_CONFIGURATION',{type:'ssh',permit_key_path:f.compute.keyPath},'trusted-compute');
    grant(f,{operations:['connect','probe','execute','upload']});let metadataCalls=0;
    adapter.environment=async(language,packages)=>{metadataCalls++;const {fingerprint,...env}=f.environment;return {...env,language,packages:[]};};
    const packages=['owned_synthetic_dependency'];
    await assert.rejects(f.compute.probeEnvironment(f.scope,'compute-backend-local','python',packages),/PAYLOAD_CLASSIFICATION_REQUIRED/);assert.equal(metadataCalls,0);
    const a=f.store.all(f.scope.project,'artifact').findLast(a=>a.source?.kind==='managed-compute-payload');
    assert.deepEqual(JSON.parse(f.store.readBlob(a.sha256)),{action:'environment',language:'python',packages});
    f.compute.labelData(f.scope,a.id,'SYNTHETIC',user,'synthetic metadata request');const g=grant(f,{operations:['upload'],input_ids:[a.id]});
    await f.compute.probeEnvironment(f.scope,'compute-backend-local','python',packages);assert.equal(metadataCalls,1);
    await assert.rejects(f.compute.versionGate(f.scope,f.compute.backend('compute-backend-local'),{id:'synthetic-code',language:'r',code:'library(another_owned_dependency)',packages},{}),/PAYLOAD_CLASSIFICATION_REQUIRED/);assert.equal(metadataCalls,1);
    const inferred=f.store.all(f.scope.project,'artifact').findLast(a=>a.source?.kind==='managed-compute-payload');assert.deepEqual(JSON.parse(f.store.readBlob(inferred.sha256)).packages,[...packages,'another_owned_dependency']);
    await f.compute.revokeGrant(f.scope,g.id,user);
    await assert.rejects(f.compute.probeEnvironment(f.scope,'compute-backend-local','python',packages),/UPLOAD_NOT_AUTHORIZED/);assert.equal(metadataCalls,1);
  }finally{await f.close();}
});
test('trusted grants, data labels, plans and code reviews are immutable and project scoped',async()=>{
  const f=fixture({adapter:new MockBackend()});try{
    const g=grant(f),c=code(f);await f.compute.probe(f.scope,g.terms.backend_id);const p=await plan(f,c);assert.equal(p.status,'READY');
    for(const r of [g,c,f.store.get(p.id,f.scope.project,'compute-plan')])assert.throws(()=>f.store.update(r.id,f.scope.project,{approved:true}),/IMMUTABLE/);
    await assert.rejects(f.compute.submit({...f.scope,project:'other'},p.id),/NOT_FOUND/);
    const changed=f.compute.registerCode(f.scope,{language:'python',code:c.code+'\nprint(1)'});assert.equal((await plan(f,changed)).status,'BLOCKED');
  }finally{await f.close();}
});
test('runtime contracts distinguish 300/3600 drawing and explicit authorized unbounded analysis',()=>{
  assert.equal(runtime('plot','bounded',300).wall_time_seconds,300);runtime('plot','bounded',3600);
  for(const value of [null,0,-1,NaN,'3600',3601])assert.throws(()=>runtime('plot','bounded',value));
  runtime('analysis','unbounded',null);runtime('analysis','bounded',1000000);
  for(const value of [undefined,0,'unlimited'])assert.throws(()=>runtime('analysis','unbounded',value));
});
test('generic code classified as drawing by the trusted reviewer cannot bypass the plot cap',async()=>{
  const f=fixture({adapter:new MockBackend()});try{
    grant(f);await f.compute.probe(f.scope,'compute-backend-local');const c=code(f);f.compute.reviewCode(f.scope,c.id,user,'plot');
    await assert.rejects(plan(f,c),/PLOT_RUNTIME/);await assert.rejects(plan(f,c,{runtime_mode:'bounded',wall_time_seconds:3601}),/PLOT_RUNTIME/);
    const p=await plan(f,c,{runtime_mode:'bounded',wall_time_seconds:300});assert.equal(f.store.get(p.id,f.scope.project,'compute-plan').spec.job_kind,'plot');
    f.compute.reviewCode(f.scope,c.id,user,'analysis');await assert.rejects(f.compute.submit(f.scope,p.id),/CLASSIFICATION_CHANGED/);
  }finally{await f.close();}
});
test('unknown data, unsupported isolation, missing upload and grant timeout are blocked before dispatch',async()=>{
  const f=fixture({adapter:new MockBackend()});try{
    const g=grant(f),c=code(f);await f.compute.probe(f.scope,g.terms.backend_id);const p=await plan(f,c);const spec=f.store.get(p.id,f.scope.project,'compute-plan').spec,b=f.compute.backend(g.terms.backend_id);
    assert.throws(()=>checkGrant(g,{...spec,job_kind:'plot',runtime_mode:'bounded',wall_time_seconds:3601},b),/RUNTIME/);
    assert.throws(()=>checkGrant({...g,terms:{...g.terms,unbounded_analysis:false},termsHash:payloadHash({...g.terms,unbounded_analysis:false})},spec,b),/NOT_AUTHORIZED/);
    assert.throws(()=>checkGrant(g,spec,{...b,capabilities:{enforcement:{}}}),/POLICY_ENFORCEMENT_UNAVAILABLE/);
    assert.throws(()=>checkGrant(g,{...spec,data_labels:['UNKNOWN']},{...b,type:'colab'}),/PUBLIC_OR_SYNTHETIC/);
    assert.throws(()=>checkGrant(g,{...spec,input_ids:['ungranted-input']},b),/OBJECT_SCOPE/);
  }finally{await f.close();}
});
test('atomic admission reserves all resources and concurrent identical submissions are idempotent',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});try{
    grant(f);await f.compute.probe(f.scope,'compute-backend-local');const c=code(f),p=await plan(f,c);
    const jobs=await Promise.all([f.compute.submit(f.scope,p.id),f.compute.submit(f.scope,p.id)]);assert.equal(jobs[0].id,jobs[1].id);assert.equal(a.calls.filter(c=>c.action==='submit').length,1);
    const p2=await plan(f,c,{idempotency_key:'second'});await f.compute.submit(f.scope,p2.id);const p3=await plan(f,c,{idempotency_key:'third'});await assert.rejects(f.compute.submit(f.scope,p3.id),/CONCURRENCY/);
    assert.equal(f.store.all(f.scope.project,'compute-job').length,2);
    a.states.set(jobs[0].id,{status:'COMPLETED',supervised:true,exit_code:0,termination_confirmed:true});await f.compute.status(f.scope,jobs[0].id);assert.equal(f.compute.getJob(f.scope,jobs[0].id).reservation,'RELEASED');
    await f.compute.submit(f.scope,p3.id);assert.equal(f.store.all(f.scope.project,'compute-job').length,3);
  }finally{await f.close();}
});
test('GPU reservations and the default backend concurrency limit apply across projects',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});a.capabilities.enforcement.gpu=true;a.capabilities.available_resources={cpus:4,memory_mb:4096,gpus:1};
  try{
    grant(f,{resources:{cpus:2,memory_mb:1024,gpus:1,disk_mb:64}});await f.compute.probe(f.scope,'compute-backend-local');
    const p=await plan(f,code(f),{resources:{cpus:1,memory_mb:256,gpus:1,disk_mb:16}});await f.compute.submit(f.scope,p.id);
    const other={...f,scope:{...f.scope,project:'other-owned-project'}};grant(other,{resources:{cpus:2,memory_mb:1024,gpus:1,disk_mb:64}});
    const p2=await plan(other,code(other),{idempotency_key:'other-gpu',resources:{cpus:1,memory_mb:256,gpus:1,disk_mb:16}});await assert.rejects(f.compute.submit(other.scope,p2.id),/BACKEND_RESOURCE_RESERVATION_EXCEEDED:gpus/);
    const cpu=await plan(other,code(other),{idempotency_key:'other-cpu'});await f.compute.submit(other.scope,cpu.id);
    const third=await plan(f,code(f),{idempotency_key:'third-across-projects'});await assert.rejects(f.compute.submit(f.scope,third.id),/CONCURRENCY/);
    assert.equal(a.calls.filter(c=>c.action==='submit').length,2);
  }finally{await f.close();}
});
test('backend hard enforcement and trusted policy fields reject unknown or disabled monitoring settings',()=>{
  assert.throws(()=>validate(schemas['compute-grant'],{approved:true}),/SCHEMA/);
  assert.throws(()=>validate(schemas['compute-backend-config'],{type:'ssh',paid:false,ProxyCommand:'unreviewed'}),/SCHEMA/);
});
test('cancellation and code reclassification during preflight are rechecked before any submit',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});try{
    grant(f);await f.compute.probe(f.scope,'compute-backend-local');const c=code(f),p=await plan(f,c),controller=new AbortController();controller.abort();
    await assert.rejects(f.compute.submit(f.scope,p.id,controller.signal),/aborted/i);assert.equal(a.calls.filter(c=>c.action==='submit').length,0);
    const original=f.service.versions.gate;f.service.versions.gate=async()=>{const ready=await original();f.compute.reviewCode(f.scope,c.id,user,'plot');return ready;};
    await assert.rejects(f.compute.submit(f.scope,p.id),/CLASSIFICATION_CHANGED/);assert.equal(f.store.all(f.scope.project,'compute-job').length,0);
  }finally{await f.close();}
});
test('read-only reviewer presets and unrecognized upstream credential fields cannot cross the execution boundary',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});try{
    grant(f);await f.compute.probe(f.scope,'compute-backend-local');const c=code(f);
    f.service.ctx={sessions:{get:()=>({header:{agentPreset:'science-review'}})}};await assert.rejects(plan(f,c),/READ_ONLY/);f.service.ctx={};
    const p=await plan(f,c),j=await f.compute.submit(f.scope,p.id);a.states.set(j.id,{status:'RUNNING',supervised:true,access_token:'CONTROLLED_TEST_TOKEN'});
    await assert.rejects(f.compute.status(f.scope,j.id),/unknown or server-owned field/);assert.equal(f.compute.getJob(f.scope,j.id).observation,undefined);
  }finally{await f.close();}
});
test('ambiguous submit survives Store restart and never automatically repeats submission',async()=>{
  const a=new MockBackend();a.submit=async()=>{a.calls.push('ambiguous-submit');throw Error('transport disconnected after acceptance');};let f=fixture({adapter:a});let saved;
  try{grant(f);await f.compute.probe(f.scope,'compute-backend-local');const p=await plan(f,code(f));const j=await f.compute.submit(f.scope,p.id);assert.equal(j.status,'SUBMISSION_UNKNOWN');saved={root:f.root,state:f.state,p:p.id,j:j.id};}finally{await f.close();}
  f=fixture({adapter:a,storage:saved.state,projectRoot:saved.root});try{await f.compute.submit(f.scope,saved.p);assert.equal(a.calls.filter(c=>c==='ambiguous-submit').length,1);await f.compute.reconcile(f.scope,saved.j);assert.ok(f.compute.getJob(f.scope,saved.j).remote_id);}finally{await f.close();}
});
test('in-flight submit retains its reservation and plain absence cannot release ambiguous resources',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});let release;try{
    grant(f,{max_concurrent:1});await f.compute.probe(f.scope,'compute-backend-local');const c=code(f),p=await plan(f,c);
    const ready=new Promise(r=>{a.submit=async(spec,permit)=>{r(permit.job_id);await new Promise(resolve=>{release=resolve;});return {remote_id:'owned-'+permit.job_id};};});
    const submitting=f.compute.submit(f.scope,p.id),id=await ready;
    a.reconcile=async()=>{throw Error('reconcile must not run during in-flight submission');};await f.compute.tick();assert.equal((await f.compute.reconcile(f.scope,id)).reservation,'HELD');
    const second=await plan(f,c,{idempotency_key:'second-during-owned-submit'});await assert.rejects(f.compute.submit(f.scope,second.id),/CONCURRENCY/);
    await f.compute.cancel(f.scope,id);assert.equal(f.compute.getJob(f.scope,id).user_cancel_pending,true);a.states.set(id,{status:'RUNNING',supervised:true});
    release();await submitting;assert.equal(f.compute.getJob(f.scope,id).reservation,'HELD');assert.ok(a.calls.some(c=>c.action==='cancel'&&c.id===id));
    const j=f.store.update(id,f.scope.project,{status:'SUBMISSION_UNKNOWN',remote_id:null},'trusted-compute');a.reconcile=async()=>({status:'NOT_FOUND',verified_absence:true});
    assert.equal((await f.compute.reconcile(f.scope,j.id)).reservation,'HELD');
    a.reconcile=async(job,closure)=>({status:'NOT_FOUND',verified_absence:true,admission_closed:true,job_id:closure.job_id,spec_hash:closure.spec_hash,project:closure.project});
    assert.equal((await f.compute.reconcile(f.scope,j.id)).reservation,'RELEASED');
  }finally{release?.();await f.close();}
});
test('cancel request is not termination; cleanup remains possible after revoke, downloads do not',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});try{
    const g=grant(f);await f.compute.probe(f.scope,g.terms.backend_id);const p=await plan(f,code(f)),j=await f.compute.submit(f.scope,p.id);
    const pending=await f.compute.cancel(f.scope,j.id);assert.equal(pending.status,'RUNNING');assert.equal(pending.reservation,'HELD');
    await f.compute.revokeGrant(f.scope,g.id,user);await assert.rejects(f.compute.logs(f.scope,j.id),/NOT_AUTHORIZED/);
    a.states.set(j.id,{status:'CANCELLED',supervised:true,termination_confirmed:true});const done=await f.compute.cancel(f.scope,j.id);assert.equal(done.status,'CANCELLED');assert.equal(done.reservation,'RELEASED');
    assert.equal((await plan(f,code(f),{idempotency_key:'after-revoke'})).status,'BLOCKED');
  }finally{await f.close();}
});
test('monitoring distinguishes queue, silent activity, suspected stall, disconnection and terminal faults',()=>{
  const queued=observeHealth(null,{status:'PENDING',supervised:true,reason:'Resources'},{time:1000});assert.equal(queued.status,'QUEUED');
  const quiet=observeHealth(null,{status:'RUNNING',supervised:true},{time:1000});assert.equal(quiet.status,'QUIET');
  assert.equal(observeHealth(quiet,{status:'RUNNING',supervised:true,cpu_active:true},{time:4000000}).status,'HEALTHY');
  assert.equal(observeHealth(quiet,{status:'RUNNING',supervised:true},{time:4000000}).status,'SUSPECTED_STALL');
  assert.equal(observeHealth(quiet,{status:'UNKNOWN',supervised:false},{time:4000000}).status,'MONITORING_UNAVAILABLE');
  for(const status of ['OUT_OF_MEMORY','DISK_FULL','TIMEOUT','PREEMPTED'])assert.equal(observeHealth(quiet,{status,supervised:true}).status,'TERMINAL');
});
test('unconfirmed completion, missing artifact and altered bytes never become verified results',async()=>{
  const a=new MockBackend(),f=fixture({adapter:a});try{
    grant(f);await f.compute.probe(f.scope,'compute-backend-local');const j=await f.compute.submit(f.scope,(await plan(f,code(f))).id);
    a.states.set(j.id,{status:'COMPLETED',supervised:true,exit_code:null,termination_confirmed:false});await f.compute.status(f.scope,j.id);await assert.rejects(f.compute.collect(f.scope,j.id),/NOT_VERIFIED/);
    a.states.set(j.id,{status:'COMPLETED',supervised:true,exit_code:0,termination_confirmed:true});await f.compute.status(f.scope,j.id);
    a.artifacts={exit_code:0,termination_confirmed:true,artifacts:[]};await assert.rejects(f.compute.collect(f.scope,j.id),/ARTIFACTS_MISSING/);
    a.artifacts={exit_code:0,termination_confirmed:true,artifacts:[{path:'result.json',bytes:1,sha256:'0'.repeat(64),base64:'YQ=='}]};await assert.rejects(f.compute.collect(f.scope,j.id),/HASH_OR_SIZE/);
    assert.equal(f.compute.getJob(f.scope,j.id).scientific_review,'NOT_RUN');
  }finally{await f.close();}
});
test('Slurm states and structured scheduling preserve external MaxTime and never request time=0',()=>{
  for(const s of ['PENDING','RUNNING','COMPLETING','COMPLETED','FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY','PREEMPTED'])assert.equal(slurmState(s),s);
  assert.equal(slurmState('CANCELLED by 1000'),'CANCELLED');assert.equal(slurmState('mystery'),'UNKNOWN');
  const spec={resources:{cpus:2,memory_mb:1024,gpus:1},scheduler:{account:'owned',partition:'short'},wall_time_seconds:null};
  const policy={account:['owned'],partition:['short'],max_time_seconds:300};const argv=slurmArguments(spec,policy);assert.ok(!argv.some(s=>s.startsWith('--time')));
  assert.throws(()=>slurmArguments({...spec,scheduler:{partition:'short;bad'}},policy));assert.throws(()=>slurmArguments({...spec,wall_time_seconds:301},policy),/MAXTIME/);
});
test('SSH strictly verifies hosts, disables agent forwarding and quotes remote shell arguments',()=>{
  assert.equal(shellQuote("a'b"),"'a'\\''b'");assert.throws(()=>sshArgv({alias:'host;bad'}));
  assert.throws(()=>sshArgv({alias:'host',config_path:'/tmp/unreviewed'}),/REVIEWED_CONFIG/);
  const configPath=join(realpathSync(mkdtempSync(join(tmpdir(),'ssh-reviewed-fixture-'))),'config');writeFileSync(configPath,'Host owned\n  HostName 127.0.0.1\n');
  const a=sshArgv({alias:'owned',reviewed_config:true,config_path:configPath,config_sha256:hash(readFileSync(configPath)),runner_path:'/opt/science/runner.py',policy_path:'/opt/science/policy.json'});assert.ok(a.includes('StrictHostKeyChecking=yes'));assert.ok(a.includes('ForwardAgent=no'));
});
test('official Colab MCP dynamic tools stay private and schema/session changes block calls',async()=>{
  const client=new EventEmitter();client.generation=1;client.connect=async()=>{};const schema={type:'object',properties:{}};let calls=0;
  client.request=async(method,args)=>{if(method==='tools/list')return {tools:[{name:'owned_identity',inputSchema:schema},{name:'unknown_exec',inputSchema:{}}]};calls++;return {structuredContent:{project:'owned',notebook_id:'n',runtime_id:'r',sensitive_mounts:false}};};
  const b=new ColabBackend({local_bridge:true,binding:{project:'owned',notebook_id:'n',runtime_id:'r'},reviewed_tools:{identity:{name:'owned_identity',schema_hash:payloadHash(schema)}}},client);
  const inventory=await b.discover();assert.deepEqual(inventory.unknownTools,['unknown_exec']);await b.identity();assert.equal(calls,1);
  client.emit('toolsChanged');assert.equal(b.binding,null);client.request=async()=>({tools:[{name:'owned_identity',inputSchema:{type:'array'}}]});await assert.rejects(b.identity(),/SCHEMA_CHANGED/);assert.equal(calls,1);
  assert.throws(()=>b.validatePlan({language:'r'}),/R_NOT_LIVE_VERIFIED/);assert.equal(COLAB_UPSTREAM.commit,'b9ab3899e0f1fa493390b1fd6d54aa2e464ecdf1');
  b.config.verified_enforcement=Object.fromEntries(['filesystem','network','cpu','memory','wall_time','monitoring'].map(k=>[k,true]));
  b.config.reviewed_tools=Object.fromEntries(['identity','submit','status','logs','cancel','collect','reconcile'].map(p=>[p,{name:'owned_identity',schema_hash:payloadHash(schema)}]));
  assert.throws(()=>b.validatePlan({language:'python'}),/configuration flags cannot enable execution/);assert.equal((await b.probe()).capabilities.enforcement.monitoring,false);
});
