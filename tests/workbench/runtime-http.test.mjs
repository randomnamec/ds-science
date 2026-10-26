import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { Store } from '../../packages/dsh-science-workbench/src/store.mjs';
import { RuntimeTrace } from '../../packages/dsh-science-workbench/src/runtime/service.mjs';
import { runtimeHandler } from '../../packages/dsh-science-workbench/src/runtime/http.mjs';

async function fixture(t,{heartbeatMs=50}={}) {
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-runtime-http-'))),store=new Store(root);
  const sessions=new Map([['s',{header:{agentPreset:'science',cwd:root}}],['other',{header:{agentPreset:'science',cwd:root}}]]);
  const ctx={sessions:{get:id=>sessions.get(id)},sessionController:{resolveAgent:async()=>{}},
    connection:{authorizeIndex(req,res){if(req.headers['x-owned-test']!=='fixture'){res.writeHead(401).end();return false;}return true;},
      requestRejection:req=>req.headers.origin==='https://untrusted.example'?'bad origin':undefined}};
  const service={ctx,store,scope:session=>({project:'p',session,root})};
  service.runtime=new RuntimeTrace(service);
  const server=createServer(runtimeHandler(ctx,service,{pollMs:10,heartbeatMs}));
  server.listen(0,'127.0.0.1');await once(server,'listening');
  t.after(async()=>{service.runtime.close();server.closeAllConnections();await new Promise(r=>server.close(r));store.close();rmSync(root,{recursive:true,force:true});});
  const base=`http://127.0.0.1:${server.address().port}/science/runtime`,scope=service.scope('s');
  const run=service.runtime.journal.accept(scope,{requestKey:'http-request',input:'fixture'});
  const get=(path='',init={})=>fetch(base+path,{...init,headers:{'x-owned-test':'fixture',...init.headers},signal:init.signal??AbortSignal.timeout(3000)});
  return {base,get,run,scope,journal:service.runtime.journal,runtime:service.runtime,sessions};
}

test('activity HTTP snapshots and SSE reconnect replace current state with auth, scope and lifetime fences',async t=>{
  const f=await fixture(t),path='/activity?session=s';
  assert.equal((await fetch(f.base+path)).status,401);
  assert.equal((await f.get(path,{headers:{Origin:'https://untrusted.example'}})).status,403);
  assert.equal((await f.get(path,{method:'POST'})).status,405);
  assert.equal((await f.get(path+'&turn=no')).status,400);
  assert.equal((await f.get('/activity?session=other&run='+f.run.id)).status,404);
  const before=await(await f.get(path)).json();assert.equal(before.runs[0].id,f.run.id);
  const controller=new AbortController();
  const response=await f.get(path+'&stream=1',{signal:controller.signal}),reader=response.body.getReader();
  const first=new TextDecoder().decode((await reader.read()).value);assert.match(first,/event: snapshot/);assert.ok(first.includes(before.revision));
  controller.abort();
  f.journal.transition(f.scope,f.run.id,'RUNNING');
  const after=await(await f.get(path)).json();assert.notEqual(after.revision,before.revision);
  const next=await f.get(path+'&stream=1',{headers:{'Last-Event-ID':before.revision}}),nextReader=next.body.getReader();
  const replay=new TextDecoder().decode((await nextReader.read()).value);assert.ok(replay.includes(after.revision),'reconnect returns current snapshot');
  f.sessions.delete('s');
  for(let i=0;i<20;i++){const chunk=await nextReader.read();if(chunk.done)return;}
  assert.fail('stream must close when the native session disappears');
});

test('runtime HTTP requires host auth, rejects foreign origin and is read-only',async t=>{
  const f=await fixture(t);
  assert.equal((await fetch(f.base+'?session=s')).status,401);
  assert.equal((await f.get('?session=s',{headers:{Origin:'https://untrusted.example'}})).status,403);
  assert.equal((await f.get('?session=s',{method:'POST'})).status,405);
  assert.equal((await f.get()).status,400);
  const response=await f.get('?session=s');assert.equal(response.status,200);
  assert.equal(response.headers.get('cache-control'),'no-store');assert.equal((await response.json()).default.provider,'deepseek');
});

test('event replay is ordered, cursor scoped and cannot read a different session',async t=>{
  const f=await fixture(t);f.journal.transition(f.scope,f.run.id,'RUNNING');
  const path='/events?session=s&run='+f.run.id;
  const data=await (await f.get(path+'&afterSeq=1')).json();
  assert.deepEqual(data.events.map(e=>e.seq),[2]);assert.equal(data.nextCursor,2);
  assert.equal((await f.get('/events?session=other&run='+f.run.id)).status,404);
  assert.equal((await f.get(path+'&afterSeq=not-a-number')).status,400);
  assert.equal((await f.get(path+'&afterSeq=-1')).status,400);
});

test('SSE disconnect/reconnect resumes from Last-Event-ID without replaying earlier effects',async t=>{
  const f=await fixture(t),path='/events?session=s&run='+f.run.id+'&stream=1';
  const response=await f.get(path);assert.match(response.headers.get('content-type'),/event-stream/);
  const reader=response.body.getReader(),first=new TextDecoder().decode((await reader.read()).value);
  assert.match(first,/id: 1\n/);await reader.cancel();
  f.journal.transition(f.scope,f.run.id,'RUNNING');
  const second=await f.get(path,{headers:{'Last-Event-ID':'1'}}),r=second.body.getReader();
  const text=new TextDecoder().decode((await r.read()).value);assert.match(text,/id: 2\n/);assert.ok(!text.includes('id: 1\n'));
  await r.cancel();assert.equal(f.journal.get(f.scope,f.run.id).status,'RUNNING');
});

test('Prompt manifest retrieval is scoped and opt-in, request IDs are not authorization',async t=>{
  const f=await fixture(t),route=f.runtime.routes.resolve(),manifest={capture:'fixture'};
  const id=f.journal.prepareModel(f.scope,f.run,manifest,route);
  const normal=await (await f.get('/request?session=s&id='+id)).json();assert.equal(normal.manifest,undefined);
  const full=await (await f.get('/request?session=s&id='+id+'&manifest=1')).json();assert.deepEqual(full.manifest,manifest);
  assert.equal((await f.get('/request?session=other&id='+id+'&manifest=1')).status,404);
});

test('idle SSE opens immediately after a current cursor and closes when tracing stops',async t=>{
  const f=await fixture(t,{heartbeatMs:10000});
  const response=await f.get('/events?session=s&run='+f.run.id+'&stream=1&afterSeq=1');
  assert.equal(response.status,200);
  const reader=response.body.getReader();f.runtime.close();
  assert.equal((await reader.read()).done,true);
});

test('chain HTTP is authenticated, scoped, bounded and excludes record content',async t=>{
  const f=await fixture(t);let artifact;
  const exec={token:Symbol('owned'),agent:{id:'s'},callId:'owned-http',name:'owned-http',arguments:{},signal:new AbortController().signal};
  await f.runtime.lineage.execute(exec,()=>{artifact=f.runtime.service.store.artifact(f.scope,{name:'http.json',bytes:Buffer.from('private artifact body')});});
  f.runtime.lineage.result(exec,{content:[],isError:false});
  const run=f.runtime.journal.list(f.scope).find(r=>r.origin==='native_tool'),path='/chain?session=s&run='+run.id;
  assert.equal((await fetch(f.base+path)).status,401);
  const page=await (await f.get(path+'&limit=1')).json();assert.equal(page.schemaVersion,'science-run-chain/1');assert.equal(page.edges.length,1);assert.equal(page.hasMore,true);
  const next=await (await f.get(path+'&afterSeq='+page.nextCursor)).json();assert.ok(next.nodes.some(n=>n.id===artifact.id));
  assert.ok(!JSON.stringify(next).includes('private artifact body'));
  assert.equal((await f.get('/chain?session=other&run='+run.id)).status,404);
  assert.equal((await f.get(path+'&limit=501')).status,400);
  assert.equal((await f.get(path+'&afterSeq=bad')).status,400);
  const record=await (await f.get('/record?session=s&id='+artifact.id)).json();
  assert.equal(record.runs[0].runId,run.id);assert.equal(record.runs[0].role,'CREATED');
  assert.equal((await f.get('/record?session=s&id='+artifact.id+'&limit=101')).status,400);
  assert.equal((await f.get('/record?session=s&id=unknown')).status,404);
  const other=await (await f.get('/record?session=other&id='+artifact.id)).json();
  assert.deepEqual(other.runs,[]);assert.equal(other.coverage,'NOT_OBSERVED_IN_SESSION');
});
