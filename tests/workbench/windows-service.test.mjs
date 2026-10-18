import test from 'node:test';
import assert from 'node:assert/strict';
import { fixture,grant,code,plan } from './compute-fixture.mjs';

test('Windows ComputeService: signed plan, native adapter, validated observations and artifact collection',
 {skip:process.platform!=='win32',timeout:120000},async()=>{
  const f=fixture();
  try {
    grant(f);
    await f.compute.probe(f.scope,'compute-backend-local');
    const c=code(f);
    const p=await plan(f,c,{runtime_mode:'bounded',wall_time_seconds:30});
    assert.equal(p.status,'READY',JSON.stringify(p));
    const job=await f.compute.submit(f.scope,p.id);
    assert.equal(job.status,'SUBMITTED',JSON.stringify(job));
    await f.compute.wait(f.scope,job.id);
    const result=await f.compute.collect(f.scope,job.id);
    assert.equal(result.status,'COMPLETED');
    const artifact=f.store.get(result.outputs[0],f.scope.project,'artifact');
    assert.equal(JSON.parse(f.store.readBlob(artifact.sha256)).value,42);
  } finally {await f.close();}
});
