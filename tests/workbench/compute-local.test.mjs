import test from 'node:test';
import assert from 'node:assert/strict';
import { writeFileSync,readFileSync } from 'node:fs';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { resourcePath } from '../../packages/dsh-science-workbench/src/executor.mjs';
import { fixture,grant,code,plan,user } from './compute-fixture.mjs';
const available=spawnSync('systemctl',['--user','show','--property=Version'],{encoding:'utf8'}).status===0&&spawnSync('bwrap',['--version'],{encoding:'utf8'}).status===0;

test('LIVE_LOCAL Python/R planned jobs enforce isolated files/network/env and preserve real result hashes',{skip:!available},async()=>{
  const f=fixture();process.env.SCIENCE_CONTROLLED_SENTINEL='OWNED_TEST_ONLY';
  try{
    grant(f);const probed=await f.compute.probe(f.scope,'compute-backend-local');assert.equal(probed.capabilities.enforcement.filesystem,true);
    const privatePath=join(f.state,'owned-other-project-secret.txt');writeFileSync(privatePath,'CONTROLLED_OTHER_PROJECT');
    const text=`import json, pathlib, os, socket
blocked=[]
for p in ${JSON.stringify([privatePath,f.compute.keyPath,join(f.compute.directory,'local-policy.json')])}:
 try: pathlib.Path(p).read_bytes(); blocked.append(False)
 except OSError: blocked.append(True)
s=socket.socket(); s.settimeout(.1)
try: s.connect(('127.0.0.1',9)); network=False
except OSError: network=True
cpu_width=len(os.sched_getaffinity(0))
try: os.sched_setaffinity(0,os.sched_getaffinity(0)); cpu_locked=False
except PermissionError: cpu_locked=True
open('result.json','w').write(json.dumps({'value':42,'blocked':blocked,'env_absent':'SCIENCE_CONTROLLED_SENTINEL' not in os.environ,'network_isolated':network,'cpu_width':cpu_width,'cpu_locked':cpu_locked}))`;
    const p=await plan(f,code(f,text)),j=await f.compute.submit(f.scope,p.id);assert.equal(j.status,'SUBMITTED');
    await f.compute.wait(f.scope,j.id);const result=await f.compute.collect(f.scope,j.id);assert.equal(result.collection_status,'VERIFIED');
    const artifact=f.store.get(result.outputs[0],f.scope.project,'artifact'),data=JSON.parse(f.store.readBlob(artifact.sha256));assert.equal(data.value,42);assert.deepEqual(data.blocked,[true,true,true]);assert.equal(data.env_absent,true);assert.equal(data.network_isolated,true);assert.equal(data.cpu_width,1);assert.equal(data.cpu_locked,true);
    assert.equal(result.scientific_review,'NOT_RUN');assert.equal(result.observation.exit_code,0);assert.equal(result.termination_confirmed,true);
    const rMeasured=JSON.parse(spawnSync('/usr/bin/Rscript',['--vanilla',resourcePath('workers/software_probe.R'),'{"packages":[]}'],{encoding:'utf8'}).stdout),rEnv={...rMeasured,identity:{...rMeasured.identity,sha256:hash(readFileSync('/usr/bin/Rscript'))},executorPath:'/usr/bin/Rscript',fingerprint:'owned-R-test-environment',language:'r'};
    f.service.versions.gate=async()=>({id:'owned-R-version-gate',status:'READY',lockedEnvironment:rEnv});
    const r=f.compute.registerCode(f.scope,{language:'r',code:'writeLines(\'{"value":42,"language":"R"}\', "result.json")'});f.compute.reviewCode(f.scope,r.id,user);
    const rp=await plan(f,r,{idempotency_key:'owned-R'}),rj=await f.compute.submit(f.scope,rp.id);await f.compute.wait(f.scope,rj.id);const rr=await f.compute.collect(f.scope,rj.id);assert.equal(JSON.parse(f.store.readBlob(f.store.get(rr.outputs[0],f.scope.project,'artifact').sha256)).language,'R');
  }finally{delete process.env.SCIENCE_CONTROLLED_SENTINEL;await f.close();}
});

test('LIVE_LOCAL unbounded analysis survives until explicit cancel; cgroup timeout stops owned detached children',{skip:!available},async()=>{
  const f=fixture();try{
    grant(f);await f.compute.probe(f.scope,'compute-backend-local');
    const c=code(f,"import os,time\nif os.fork()==0:\n os.setsid()\n while True: time.sleep(.1)\nelse:\n while True: time.sleep(.1)");
    const p=await plan(f,c,{runtime_mode:'bounded',wall_time_seconds:1}),j=await f.compute.submit(f.scope,p.id);
    await assert.rejects(f.compute.wait(f.scope,j.id),/TIMEOUT/);const timed=f.compute.getJob(f.scope,j.id);assert.equal(timed.termination_confirmed,true);assert.equal(timed.reservation,'RELEASED');assert.ok(['0','[not set]','18446744073709551615'].includes(timed.observation.signals.TasksCurrent));
    const unlimited=await plan(f,c,{idempotency_key:'owned-unbounded'}),long=await f.compute.submit(f.scope,unlimited.id);
    await new Promise(r=>setTimeout(r,1500));const running=await f.compute.status(f.scope,long.id);assert.equal(running.status,'RUNNING');
    const cancelled=await f.compute.cancel(f.scope,long.id);assert.equal(cancelled.status,'CANCELLED');assert.equal(cancelled.termination_confirmed,true);assert.equal(cancelled.reservation,'RELEASED');
    await f.compute.revokeGrant(f.scope,f.store.all(f.scope.project,'compute-grant')[0].id,user);await assert.rejects(f.compute.collect(f.scope,long.id),/NOT_AUTHORIZED/);
  }finally{await f.close();}
});

test('LIVE_LOCAL MemoryMax enforces OOM and never certifies a scientific or artifact pass',{skip:!available},async()=>{
  const f=fixture();try{
    grant(f);await f.compute.probe(f.scope,'compute-backend-local');
    const p=await plan(f,code(f,'x=bytearray(512*1024*1024)\nopen("result.json","w").write("unreachable")'),{resources:{cpus:1,memory_mb:64,gpus:0,disk_mb:16}}),j=await f.compute.submit(f.scope,p.id);
    await assert.rejects(f.compute.wait(f.scope,j.id),/OUT_OF_MEMORY/);const stopped=f.compute.getJob(f.scope,j.id);assert.equal(stopped.status,'OUT_OF_MEMORY');assert.equal(stopped.termination_confirmed,true);assert.equal(stopped.reservation,'RELEASED');await assert.rejects(f.compute.collect(f.scope,j.id),/NOT_VERIFIED/);
  }finally{await f.close();}
});
