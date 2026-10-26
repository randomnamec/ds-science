import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Store } from '../../packages/dsh-science-workbench/src/store.mjs';
import { RunJournal } from '../../packages/dsh-science-workbench/src/runtime/journal.mjs';
import { ModelRoutes } from '../../packages/dsh-science-workbench/src/runtime/models.mjs';
import { assemblePrompt, compilePrompt } from '../../packages/dsh-science-workbench/src/runtime/prompt.mjs';
import { RuntimeTrace } from '../../packages/dsh-science-workbench/src/runtime/service.mjs';

function fixture(t) {
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-runtime-'))),store=new Store(root);
  const scope={project:'p',session:'s',root};
  const f={root,store,scope};
  t.after(()=>{f.beforeClose?.();try{store.close();}catch{}rmSync(root,{recursive:true,force:true});});
  return f;
}
const request=()=>({provider:'deepseek',model:'deepseek-flash',sessionId:'s',maxTokens:100,
  system:'Trusted instructions',messages:[{role:'user',content:[{type:'text',text:'A measured question'}]}],tools:[]});
const route=()=>new ModelRoutes().resolve();
async function collect(iterator){const result=[];for await(const event of iterator)result.push(event);return result;}
function tracing(t,config={}) {
  const f=fixture(t),listeners=new Map(),sessions=new Map([['s',{id:'s',header:{agentPreset:'science',cwd:f.root}}]]);
  const ctx={sessions:{get:id=>sessions.get(id)},on:(type,fn)=>listeners.set(type,fn)};
  const service={ctx,store:f.store,scope:session=>({...f.scope,session})};
  const runtime=new RuntimeTrace(service,config);runtime.install(ctx);f.beforeClose=()=>runtime.close();
  return {...f,runtime,listeners,sessions};
}

test('records and generic events commit atomically, including nested rollback',t=>{
  const {store,scope}=fixture(t);
  store.db.exec("CREATE TRIGGER reject_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'test event failure'); END;");
  assert.throws(()=>store.create('test',scope,{x:1}),/test event failure/);
  assert.equal(store.list(scope.project).length,0);
  store.db.exec('DROP TRIGGER reject_event');
  const record=store.create('test',scope,{x:1});
  store.db.exec("CREATE TRIGGER reject_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'test event failure'); END;");
  assert.throws(()=>store.update(record.id,scope.project,{x:2}),/test event failure/);
  assert.equal(store.get(record.id,scope.project).x,1);
  store.db.exec('DROP TRIGGER reject_event');
  assert.throws(()=>store.transaction(()=>{store.update(record.id,scope.project,{x:3});throw Error('rollback');}),/rollback/);
  assert.equal(store.get(record.id,scope.project).x,1);
  assert.throws(()=>store.transaction(async()=>{}),/ASYNC_TRANSACTION_DENIED/);
});

test('idempotent request acceptance binds exact body and scope',t=>{
  const {store,scope}=fixture(t),journal=new RunJournal(store),args={requestKey:'intent-1',input:{b:2,a:1}};
  const run=journal.accept(scope,args);
  assert.equal(journal.accept(scope,{...args,input:{a:1,b:2}}).id,run.id);
  assert.throws(()=>journal.accept(scope,{...args,input:{a:2}}),/IDEMPOTENCY_CONFLICT/);
  assert.notEqual(journal.accept({...scope,session:'other'},args).id,run.id);
  assert.throws(()=>journal.get({...scope,project:'other'},run.id),/NOT_FOUND/);
  assert.throws(()=>journal.get({...scope,session:'other'},run.id),/NOT_FOUND/);
});

test('runtime schema version refuses a newer database without rewriting its data',t=>{
  const {store}=fixture(t);new RunJournal(store);
  store.db.prepare('INSERT INTO runtime_schema VALUES(?,?)').run(3,'future');
  assert.throws(()=>new RunJournal(store),/SCHEMA_NEWER_THAN_CODE/);
  assert.equal(store.db.prepare('SELECT MAX(version) AS version FROM runtime_schema').get().version,3);
});

test('runtime status plus sequenced event rollback together on event failure',t=>{
  const {store,scope}=fixture(t),j=new RunJournal(store),run=j.accept(scope,{requestKey:'x',input:'x'});
  store.db.exec("CREATE TRIGGER reject_runtime_event BEFORE INSERT ON runtime_events BEGIN SELECT RAISE(ABORT,'runtime event failure'); END;");
  assert.throws(()=>j.transition(scope,run.id,'RUNNING'),/runtime event failure/);
  assert.equal(j.get(scope,run.id).status,'ACCEPTED');assert.equal(j.get(scope,run.id).lastSeq,1);
  store.db.exec('DROP TRIGGER reject_runtime_event');
  j.transition(scope,run.id,'RUNNING',{},0);
  assert.throws(()=>j.transition(scope,run.id,'COMPLETED',{},0),/REVISION_CONFLICT/);
  j.transition(scope,run.id,'COMPLETED',{},1);
  assert.throws(()=>j.transition(scope,run.id,'RUNNING'),/TRANSITION_INVALID/);
  assert.deepEqual(j.events(scope,run.id).map(e=>e.seq),[1,2,3]);
  assert.deepEqual(j.events(scope,run.id,{afterSeq:2}).map(e=>e.seq),[3]);
  for(const afterSeq of [-1,NaN,1.2])assert.throws(()=>j.events(scope,run.id,{afterSeq}),/CURSOR_INVALID/);
});

test('native duplicate events do not duplicate a request or event; turns finish separately from model replies',t=>{
  const {store,scope}=fixture(t),j=new RunJournal(store),event={seq:0,type:'user/message',data:{source:{kind:'user'},content:['question']}};
  j.observe(scope,event);j.observe(scope,event);assert.equal(j.list(scope).length,1);
  j.observe(scope,{seq:1,type:'turn/start',data:{turn:1}});
  const run=j.current(scope);assert.equal(run.status,'RUNNING');
  j.observe(scope,{seq:2,type:'tool/call',data:{name:'science_run',callId:'tool-1',arguments:{secret:'not-in-event'}}});
  j.observe(scope,{seq:3,type:'turn/end',data:{turn:1,reason:{kind:'completed'}}});
  const done=j.get(scope,run.id);assert.equal(done.status,'COMPLETED');assert.match(done.completionScope,/scientific validation is separate/);
  assert.ok(!JSON.stringify(j.events(scope,run.id)).includes('not-in-event'));
});

test('runtime event history cannot be rewritten or deleted, and active lookup survives long history',t=>{
  const {store,scope}=fixture(t),j=new RunJournal(store);
  j.observe(scope,{seq:0,type:'turn/start',data:{turn:1}});
  const active=j.current(scope);
  for(let i=0;i<205;i++)j.accept(scope,{requestKey:'queued-'+i,input:i});
  assert.equal(j.current(scope).id,active.id);
  assert.throws(()=>store.db.prepare('UPDATE runtime_events SET type=? WHERE run_id=?').run('rewritten',active.id),/EVENT_IMMUTABLE/);
  assert.throws(()=>store.db.prepare('DELETE FROM runtime_events WHERE run_id=?').run(active.id),/EVENT_IMMUTABLE/);
  j.observe(scope,{seq:1,type:'turn/end',data:{turn:1,reason:{kind:'completed'}}});
  assert.equal(j.get(scope,active.id).status,'COMPLETED');
  j.observe(scope,{seq:2,type:'turn/start',data:{turn:2}});
  assert.equal(j.current(scope).requestKey,'queued-0');
});

test('restart preserves cursors and marks unknown native work interrupted without replay',t=>{
  const {store,scope,root}=fixture(t),j=new RunJournal(store),run=j.accept(scope,{requestKey:'restart',input:'x'});
  j.transition(scope,run.id,'RUNNING');
  const requestId=j.prepareModel(scope,run,compilePrompt(request(),route()),route()),cursor=j.get(scope,run.id).lastSeq;
  store.close();
  const reopened=new Store(root);try{const recovered=new RunJournal(reopened),state=recovered.get(scope,run.id);
    assert.equal(state.status,'INTERRUPTED');assert.equal(state.automaticReplay,false);
    assert.equal(recovered.events(scope,run.id,{afterSeq:cursor})[0].type,'run.interrupted');
    assert.equal(recovered.request(scope,requestId).status,'INTERRUPTED');
    assert.equal(recovered.events(scope,run.id).at(-1).type,'model.interrupted');
    assert.equal(recovered.accept(scope,{requestKey:'restart',input:'x'}).id,run.id);
  }finally{reopened.close();}
});

test('steering messages join their active native turn; unknown turn ends cannot settle another run',t=>{
  const {store,scope}=fixture(t),j=new RunJournal(store);
  j.observe(scope,{seq:0,type:'turn/start',data:{turn:1}});
  j.observe(scope,{seq:1,type:'user/message',data:{source:{kind:'user'},content:['steer this turn']}});
  assert.equal(j.list(scope).length,1);
  j.observe(scope,{seq:2,type:'turn/end',data:{turn:999,reason:{kind:'completed'}}});
  assert.equal(j.current(scope).status,'RUNNING');
  j.observe(scope,{seq:3,type:'turn/end',data:{turn:1,reason:{kind:'completed'}}});
  assert.equal(j.list(scope)[0].status,'COMPLETED');
});

test('DeepSeek default does not overwrite explicit native selections or invent upstream identity',()=>{
  const routes=new ModelRoutes();assert.deepEqual(routes.selection(),{provider:'deepseek',model:'deepseek-flash'});
  assert.equal(routes.resolve({provider:'other',model:'chosen'}).nativeModelId,'chosen');
  assert.equal(routes.resolve().transport,'DSH_NATIVE');assert.equal(routes.resolve().responseReportedModel,null);
  assert.equal(routes.snapshot().automaticFallback,false);
  assert.throws(()=>new ModelRoutes({default:{provider:'deepseek',model:'x',apiKey:'do-not-log'}}),/UNKNOWN_FIELD/);
});

test('native model routes bind budgets and config revision without accepting proxy or secret settings',()=>{
  const config={routes:[{id:'research',provider:'deepseek',model:'deepseek-flash',displayName:'DeepSeek',contextWindow:32768,maxOutputTokens:1024}]};
  const route=new ModelRoutes(config).resolve({provider:'deepseek',model:'deepseek-flash'});
  assert.equal(route.selectionSource,'native_selection');assert.equal(route.upstreamIdentity,'NOT_OBSERVED');
  const changed=structuredClone(config);changed.routes[0].maxOutputTokens=512;
  assert.notEqual(new ModelRoutes(changed).resolve(changed.routes[0]).revision,route.revision);
  for(const field of ['endpoint','apiKey','transport']){
    const bad=structuredClone(config);bad.routes[0][field]='unsupported';assert.throws(()=>new ModelRoutes(bad),/UNKNOWN_FIELD/);
  }
  const duplicate=structuredClone(config);duplicate.routes.push({...duplicate.routes[0]});
  assert.throws(()=>new ModelRoutes(duplicate),/DUPLICATE/);
});

test('Prompt assembly preserves ordered instructions and exact message/tool inputs',()=>{
  const options=request(),assembled=assemblePrompt({...options,systemBlocks:['Policy','Role']});
  assert.equal(assembled.system,'Policy\nRole');assert.equal(assembled.messages,options.messages);assert.equal(assembled.tools,options.tools);
  assert.throws(()=>assemblePrompt({systemBlocks:[''],messages:[]}),/SYSTEM_BLOCK_INVALID/);
  const frozen=Object.freeze({...options,messages:Object.freeze(options.messages)}),before=JSON.stringify(frozen);
  const a=compilePrompt(frozen,route()),b=compilePrompt(frozen,route());
  assert.deepEqual(a,b);assert.equal(JSON.stringify(frozen),before);
  assert.equal(a.capture.providerWireBodyCaptured,false);assert.equal(a.input.countSource,'BYTE_HEURISTIC_UNVERIFIED');
  assert.notEqual(a.canonicalInputHash,compilePrompt({...options,maxTokens:200},route()).canonicalInputHash);
  assert.notEqual(a.canonicalInputHash,compilePrompt({...options,tools:[{name:'new_tool'}]},route()).canonicalInputHash);
});

test('Prompt capture excludes private replay/reasoning, credentials and auth headers',()=>{
  const options={...request(),apiKey:'top-secret',headers:{Authorization:'Bearer secret'},toolHistory:{private:'opaque'},
    messages:[{role:'assistant',content:[{type:'thinking',thinking:'private chain'},{type:'text',text:'visible'}],replayState:{secret:'opaque'}}]};
  const manifest=compilePrompt(options,route()),json=JSON.stringify(manifest);
  assert.ok(!json.includes('private chain'));assert.ok(!json.includes('top-secret'));assert.ok(!json.includes('Bearer secret'));
  assert.ok(json.includes('visible'));assert.ok(json.includes('OMITTED_PRIVATE_PROVIDER_BLOCK'));
  assert.ok(manifest.capture.omittedOptionKeys.includes('toolHistory'));
});

test('Prompt overflow rejects before provider I/O instead of truncating current inputs',()=>{
  assert.throws(()=>compilePrompt(request(),route(),{maxInputBytes:1}),/CONTEXT_BUDGET_EXCEEDED/);
  assert.throws(()=>compilePrompt(request(),route(),{maxSnapshotBytes:1}),/SNAPSHOT_LIMIT/);
  assert.throws(()=>compilePrompt(request(),{...route(),contextWindow:10}),/CONTEXT_BUDGET_EXCEEDED/);
  assert.throws(()=>compilePrompt(request(),{...route(),maxOutputTokens:10}),/OUTPUT_BUDGET/);
});

test('native stream hook captures the actual boundary and forwards tool deltas unchanged',async t=>{
  const {runtime,listeners,scope}=tracing(t),delta={type:'tool-call-delta',index:0,id:'c',name:'test',argumentsDelta:'{"x":'};
  const source=[delta,{type:'usage',usage:{inputTokens:12,outputTokens:4}},{type:'finish',reason:{kind:'tool-calls'}}];
  const received=await collect(listeners.get('llm/stream')(Object.freeze(request()),async function*(){yield* source;}));
  assert.deepEqual(received,source);
  const run=runtime.journal.list(scope)[0],prepared=runtime.journal.events(scope,run.id).find(e=>e.type==='model.prepared');
  const captured=runtime.journal.request(scope,prepared.data.requestId,{includeManifest:true});
  assert.equal(captured.status,'COMPLETED');assert.equal(captured.manifest.blocks[1].content.content[0].text,'A measured question');
  assert.equal(captured.result.usage.inputTokens,12);assert.equal(captured.result.usageSource,'provider_reported');
  assert.equal(run.completionScope,'MODEL_CALL_ONLY; no scientific validation implied');
});

test('native turn stays running after a model tool finish until host turn/end',async t=>{
  const {runtime,scope}=tracing(t);
  runtime.journal.observe(scope,{seq:0,type:'turn/start',data:{turn:1}});
  await collect(runtime.stream(request(),async function*(){yield{type:'finish',reason:{kind:'tool-calls'}};}));
  assert.equal(runtime.journal.list(scope)[0].status,'RUNNING');
  runtime.journal.observe(scope,{seq:1,type:'turn/end',data:{turn:1,reason:{kind:'error',error:{code:'TEST'}}}});
  assert.equal(runtime.journal.list(scope)[0].status,'FAILED');
});

test('provider terminal errors and missing finish are failures, not accepted successes',async t=>{
  const {runtime,scope}=tracing(t);
  await collect(runtime.stream(request(),async function*(){yield{type:'finish',reason:{kind:'error',error:{code:'MODEL_NOT_FOUND'}}};}));
  const run=runtime.journal.list(scope)[0],prepared=runtime.journal.events(scope,run.id).find(e=>e.type==='model.prepared');
  assert.equal(run.status,'FAILED');assert.equal(runtime.journal.request(scope,prepared.data.requestId).result.errorCode,'MODEL_NOT_FOUND');
  await collect(runtime.stream(request(),async function*(){yield{type:'text-delta',text:'partial'};}));
  assert.equal(runtime.journal.list(scope)[0].status,'FAILED');
});

test('partial JSON plus network failure never dispatches tools or silently retries',async t=>{
  const {runtime,scope}=tracing(t);let calls=0;
  await assert.rejects(collect(runtime.stream(request(),async function*(){calls++;yield{type:'tool-call-delta',argumentsDelta:'{"x":'};throw Error('connection reset');})),/connection reset/);
  assert.equal(calls,1);assert.equal(runtime.journal.list(scope)[0].status,'FAILED');
});

test('consumer closing a stream and service unload settle traces without owning the native transport',async t=>{
  const {runtime,scope}=tracing(t);
  const iterator=runtime.stream(request(),async function*(){yield{type:'text-delta',text:'partial'};yield{type:'finish',reason:{kind:'stop'}};});
  await iterator.next();await iterator.return();assert.equal(runtime.journal.list(scope)[0].status,'INTERRUPTED');
  runtime.journal.observe(scope,{seq:0,type:'turn/start',data:{turn:1}});
  const second=runtime.stream(request(),async function*(){yield{type:'text-delta',text:'partial'};yield{type:'finish',reason:{kind:'stop'}};});
  await second.next();runtime.close();await collect(second);
  assert.equal(runtime.journal.list(scope)[0].status,'INTERRUPTED');
});

test('consumer may stop immediately on terminal finish without losing successful completion',async t=>{
  const {runtime,scope}=tracing(t);
  for await(const chunk of runtime.stream(request(),async function*(){yield{type:'finish',reason:{kind:'stop'}};})){
    if(chunk.type==='finish')break;
  }
  assert.equal(runtime.journal.list(scope)[0].status,'COMPLETED');
});

test('non-Science sessions bypass tracing without modifying native streams',async t=>{
  const {runtime,scope,sessions}=tracing(t);sessions.set('s',{header:{agentPreset:'general'}});
  const expected=[{type:'finish',reason:{kind:'stop'}}];
  assert.deepEqual(await collect(runtime.stream(request(),async function*(){yield* expected;})),expected);
  assert.equal(runtime.journal.list(scope).length,0);
});

test('current native preset projection controls tracing after a standard session switches to Science',async t=>{
  const {runtime,scope,sessions,listeners}=tracing(t);
  sessions.set('s',{id:'s',header:{agentPreset:'standard'}});
  let selected='science';
  runtime.service.ctx.sessionProjections={stateOf:(host,key)=>{
    assert.equal(host,sessions.get('s'));assert.equal(key,'agentPreset');return selected;
  }};
  assert.deepEqual(runtime.scope('s'),scope);
  listeners.get('session/event')(sessions.get('s'),{seq:1,type:'turn/start',data:{turn:1}});
  await collect(runtime.stream(request(),async function*(){yield{type:'finish',reason:{kind:'stop'}};}));
  assert.equal(runtime.journal.list(scope).length,1);
  selected='standard';assert.equal(runtime.scope('s'),null);
  selected=null;assert.equal(runtime.scope('s'),null);
  selected=undefined;assert.equal(runtime.scope('s'),null);
  sessions.set('s',{id:'s',header:{agentPreset:'science'}});
  assert.deepEqual(runtime.scope('s'),scope);
});

test('oversize prompt is rejected before calling the provider and leaves durable failure',async t=>{
  const {runtime,scope}=tracing(t,{prompt:{maxInputBytes:1}});let called=false;
  await assert.rejects(collect(runtime.stream(request(),async function*(){called=true;})),/CONTEXT_BUDGET_EXCEEDED/);
  assert.equal(called,false);assert.equal(runtime.journal.list(scope)[0].status,'FAILED');
});
