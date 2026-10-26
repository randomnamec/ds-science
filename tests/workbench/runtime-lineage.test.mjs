import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { Store } from '../../packages/dsh-science-workbench/src/store.mjs';
import { traced,execution,dispatch } from './runtime-fixture.mjs';
import { reproductionBundle } from '../../packages/dsh-science-workbench/src/reproduction.mjs';
import { payloadHash } from '../../packages/dsh-science-workbench/src/workflow.mjs';
import { render } from '../../packages/dsh-science-workbench/src/ui.mjs';
import { RunJournal } from '../../packages/dsh-science-workbench/src/runtime/journal.mjs';
function fixture(t) {
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-lineage-'))),store=new Store(root),f=traced(store);
  t.after(()=>{f.runtime.close();store.close();rmSync(root,{recursive:true,force:true});});return f;
}
const collect=async source=>{for await(const _ of source){}};
const options={provider:'deepseek',model:'deepseek-flash',sessionId:'s',messages:[],tools:[]};
const nodesOf=(chain,kind)=>chain.nodes.filter(n=>n.kind===kind);

test('native model, exact call, declared inputs and immutable output share one run chain',async t=>{
  const f=fixture(t);f.runtime.observe(f.scope,{seq:0,type:'turn/start',data:{turn:1}});
  const call={type:'tool-call',id:'native-call',name:'owned_write',arguments:'{"value":42}'};
  await collect(f.runtime.stream(options,async function*(){yield{type:'block-end',block:call};yield{type:'finish',reason:{kind:'tool-calls'}};}));
  const event={seq:1,type:'tool/call',data:{turn:1,step:1,callId:call.id,name:call.name,arguments:call.arguments}};
  f.runtime.observe(f.scope,event);f.runtime.observe(f.scope,event);
  const exec=execution(call.name,{value:42},{callId:call.id});let raw,output;
  await dispatch(f,exec,()=>{
    raw=f.store.artifact(f.scope,{name:'raw.csv',bytes:Buffer.from('owned raw material')});
    output=f.store.artifact(f.scope,{name:'result.csv',bytes:Buffer.from('owned private result'),inputs:[raw.id]});
    return {artifactId:output.id};
  });
  const run=f.runtime.journal.current(f.scope),chain=f.runtime.lineage.chain(f.scope,run.id),tool=nodesOf(chain,'tool')[0].data;
  assert.equal(nodesOf(chain,'tool').length,1);assert.equal(tool.status,'COMPLETED');
  assert.equal(tool.modelBinding,'EXACT_CALL_ID_NAME_ARGUMENTS');assert.ok(tool.modelRequestId);
  assert.ok(chain.edges.some(e=>e.from.kind==='model'&&e.to.id===tool.id));
  assert.ok(chain.edges.some(e=>e.from.id===tool.id&&e.to.id===output.id&&e.relation==='CREATED_RECORD'));
  assert.ok(chain.edges.some(e=>e.from.id===output.id&&e.to.id===raw.id&&e.relation==='INPUT'));
  assert.ok(!JSON.stringify(chain).includes('owned private result'));
  assert.equal(run.status,'RUNNING');
  f.runtime.observe(f.scope,{seq:2,type:'tool/result',sourceEventSeqs:[1],data:{turn:1,step:1,message:{callId:call.id,isError:false,content:[]}}});
  f.runtime.observe(f.scope,{seq:3,type:'turn/end',data:{turn:1,reason:{kind:'completed'}}});
  assert.equal(f.runtime.journal.get(f.scope,run.id).status,'COMPLETED');
});

test('overlapping native executions keep their own record context across awaits and sessions',async t=>{
  const f=fixture(t),artifacts=new Map();
  await Promise.all(['one','two','other-session'].map(async(name,index)=>{
    const session=index===2?'other':'s',scope={...f.scope,session},exec=execution(name,{}, {agent:{id:session}});
    await dispatch(f,exec,async()=>{await new Promise(r=>setTimeout(r,6-index));
      artifacts.set(name,f.store.artifact(scope,{name,bytes:Buffer.from(name)}));});
  }));
  for(const [name,artifact] of artifacts){
    const session=name==='other-session'?'other':'s',scope={...f.scope,session};
    const rows=f.store.db.prepare('SELECT t.name FROM runtime_edges e JOIN runtime_tool_calls t ON t.id=e.from_id WHERE e.to_id=? AND e.relation=?')
      .all(artifact.id,'CREATED_RECORD');
    assert.deepEqual(rows.map(r=>r.name),[name]);
    const run=f.runtime.journal.list(scope)[0];assert.ok(run);
  }
});

test('nested native calls retain token parentage and restore parent context',async t=>{
  const f=fixture(t),outer=execution('outer'),inner=execution('inner',{}, {parent:outer.token,rootCallId:outer.callId});
  await dispatch(f,outer,async()=>{
    await dispatch(f,inner,()=>f.store.artifact(f.scope,{name:'inner',bytes:Buffer.from('i')}));
    f.store.artifact(f.scope,{name:'outer',bytes:Buffer.from('o')});
  });
  const chain=f.runtime.lineage.chain(f.scope,f.runtime.journal.list(f.scope)[0].id),tools=nodesOf(chain,'tool').map(n=>n.data);
  const parent=tools.find(n=>n.name==='outer'),child=tools.find(n=>n.name==='inner');
  assert.equal(child.parentToolId,parent.id);assert.ok(chain.edges.some(e=>e.relation==='NESTED_TOOL'&&e.from.id===parent.id&&e.to.id===child.id));
  for(const name of ['inner','outer'])assert.ok(chain.edges.some(e=>e.from.id===tools.find(x=>x.name===name).id&&e.to.id===nodesOf(chain,'record').find(n=>n.data.name===name).id));
});

test('pre-dispatch denial and post-policy rejection use the authoritative native result',async t=>{
  const f=fixture(t),denied=execution('denied');
  f.listeners.get('tools/result')(denied,{isError:true,content:[],error:{info:{code:'POLICY_DENIED'}}});
  let run=f.runtime.journal.list(f.scope)[0],tool=nodesOf(f.runtime.lineage.chain(f.scope,run.id),'tool')[0].data;
  assert.equal(tool.status,'NOT_DISPATCHED');assert.equal(tool.dispatchEntered,false);assert.equal(run.status,'FAILED');
  await dispatch(f,execution('post-policy'),()=>({success:true}),{finalResult:{isError:true,content:[],error:{info:{code:'POST_POLICY_DENIED'}}}});
  run=f.runtime.journal.list(f.scope)[0];tool=nodesOf(f.runtime.lineage.chain(f.scope,run.id),'tool')[0].data;
  assert.equal(tool.status,'FAILED');assert.equal(tool.errorCode,'POST_POLICY_DENIED');assert.equal(f.store.list('p','artifact').length,0);
});

test('reused model call IDs with identical arguments remain explicitly ambiguous',async t=>{
  const f=fixture(t);f.runtime.observe(f.scope,{seq:0,type:'turn/start',data:{turn:1}});
  const call={type:'tool-call',id:'reused',name:'owned',arguments:'{}'};
  for(let i=0;i<2;i++)await collect(f.runtime.stream(options,async function*(){yield{type:'block-end',block:call};yield{type:'finish',reason:{kind:'tool-calls'}};}));
  f.runtime.observe(f.scope,{seq:1,type:'tool/call',data:{turn:1,step:2,callId:call.id,name:call.name,arguments:'{}'}});
  const tool=nodesOf(f.runtime.lineage.chain(f.scope,f.runtime.journal.current(f.scope).id),'tool')[0].data;
  assert.equal(tool.modelBinding,'AMBIGUOUS');assert.equal(tool.modelRequestId,null);
});

test('lineage insertion failure rolls back the record and its ordinary event',async t=>{
  const f=fixture(t),exec=execution('rollback');
  f.listeners.get('tools/pre-execute')(exec,()=>({kind:'allow'}));
  f.store.db.exec("CREATE TRIGGER fail_lineage BEFORE INSERT ON runtime_edges WHEN NEW.to_kind='record' BEGIN SELECT RAISE(ABORT,'owned-lineage-failure'); END");
  const result=await dispatch(f,exec,()=>f.store.artifact(f.scope,{name:'must-not-exist',bytes:Buffer.from('x')}));
  assert.equal(result.isError,true);assert.equal(f.store.list('p','artifact').length,0);
  assert.equal(f.store.db.prepare("SELECT COUNT(*) AS n FROM events WHERE type='artifact.created'").get().n,0);
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM runtime_record_links').get().n,0);
});

test('forged trace metadata and source fields cannot select another run or inherit job ownership',async t=>{
  const f=fixture(t),foreign={project:'foreign',session:'s'},job=f.store.create('compute-job',foreign,{status:'RUNNING'});
  let forged;
  await dispatch(f,execution('forgery'),()=>{
    forged=f.store.artifact(f.scope,{name:'claimed',bytes:Buffer.from('x'),source:{kind:'managed-compute',job_id:job.id,runtimeRunId:'made-up'}});
    assert.throws(()=>f.runtime.withRecord(f.scope,job.id,()=>assert.fail('must not run')),/NOT_FOUND/);
    assert.throws(()=>f.store.artifact(f.scope,{name:'bad-input',bytes:Buffer.from('x'),inputs:[job.id]}),/NOT_FOUND/);
  });
  const run=f.runtime.journal.list(f.scope)[0],chain=f.runtime.lineage.chain(f.scope,run.id);
  assert.ok(nodesOf(chain,'record').some(n=>n.id===forged.id));assert.ok(!chain.nodes.some(n=>n.id===job.id));
  assert.ok(!chain.edges.some(e=>e.relation==='PRODUCED_RECORD'));
  assert.throws(()=>f.runtime.lineage.chain({...f.scope,session:'other'},run.id),/NOT_FOUND/);
});

test('late record changes and trusted output collection append to a completed origin without reopening it',async t=>{
  const f=fixture(t);let job,output;
  await dispatch(f,execution('submit'),()=>{job=f.store.create('compute-job',f.scope,{status:'SUBMITTED',outputs:[]});});
  const origin=f.runtime.journal.list(f.scope)[0];assert.equal(origin.status,'COMPLETED');
  const before=origin.lastSeq;f.store.update(job.id,'p',{status:'RUNNING'},'trusted-monitor');
  await f.runtime.withRecord(f.scope,job.id,async()=>{await Promise.resolve();output=f.store.artifact(f.scope,{name:'late',bytes:Buffer.from('done')});
    f.store.update(job.id,'p',{status:'COMPLETED',outputs:[output.id]},'trusted-compute');});
  const chain=f.runtime.lineage.chain(f.scope,origin.id);
  assert.ok(chain.edges.some(e=>e.from.id===job.id&&e.to.id===output.id&&e.relation==='PRODUCED_RECORD'));
  assert.equal(f.runtime.journal.get(f.scope,origin.id).status,'COMPLETED');assert.ok(f.runtime.journal.get(f.scope,origin.id).lastSeq>before);
});

test('chain pagination is stable, scoped and its immutable edges cannot be rewritten',async t=>{
  const f=fixture(t);
  await dispatch(f,execution('paging'),()=>{for(let i=0;i<6;i++)f.store.artifact(f.scope,{name:'artifact-'+i,bytes:Buffer.from('x')});});
  const run=f.runtime.journal.list(f.scope)[0];let cursor=0,sequences=[];
  for(;;){const page=f.runtime.lineage.chain(f.scope,run.id,{afterSeq:cursor,limit:2});
    sequences.push(...page.edges.map(e=>e.seq));cursor=page.nextCursor;if(!page.hasMore)break;}
  assert.equal(sequences.length,new Set(sequences).size);assert.equal(sequences.length,7);
  assert.throws(()=>f.runtime.lineage.chain(f.scope,run.id,{afterSeq:-1}),/CURSOR_INVALID/);
  assert.throws(()=>f.store.db.exec('DELETE FROM runtime_edges'),/LINEAGE_IMMUTABLE/);
  assert.throws(()=>f.store.db.exec('UPDATE runtime_record_links SET owner=0'),/LINEAGE_IMMUTABLE/);
});

test('restart keeps record ancestry, interrupts unfinished native tools and never invokes their bodies',async t=>{
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-lineage-restart-')));let f=traced(new Store(root)),job;
  const exec=execution('unfinished');f.runtime.lineage.prepare(exec);
  await f.runtime.lineage.execute(exec,()=>{job=f.store.create('compute-job',f.scope,{status:'SUBMITTED'});});
  const run=f.runtime.journal.list(f.scope)[0];f.runtime.close();f.store.close();
  f=traced(new Store(root));try{
    const chain=f.runtime.lineage.chain(f.scope,run.id);assert.equal(nodesOf(chain,'tool')[0].data.status,'INTERRUPTED');
    assert.equal(f.runtime.lineage.bindings(job.id,'p')[0].runId,run.id);
    let output;f.runtime.withRecord(f.scope,job.id,()=>{output=f.store.artifact(f.scope,{name:'after-restart',bytes:Buffer.from('x')});});
    assert.ok(f.runtime.lineage.chain(f.scope,run.id).nodes.some(n=>n.id===output.id));
    assert.equal(f.runtime.journal.get(f.scope,run.id).automaticReplay,false);
  }finally{f.runtime.close();f.store.close();rmSync(root,{recursive:true,force:true});}
});

test('artifact reverse lookup and exported snapshots preserve session scope and bounded coverage',async t=>{
  const f=fixture(t);let artifact;
  await dispatch(f,execution('write'),()=>{artifact=f.store.artifact(f.scope,{name:'safe.txt',bytes:Buffer.from('owned body')});});
  const context=f.runtime.lineage.record(f.scope,artifact.id),runId=context.runs[0].runId;
  assert.equal(context.record.sha256,artifact.sha256);assert.equal(context.runs[0].role,'CREATED');
  assert.deepEqual(f.runtime.lineage.record({...f.scope,session:'other'},artifact.id).runs,[]);
  assert.throws(()=>f.runtime.lineage.record({...f.scope,project:'foreign'},artifact.id),/NOT_FOUND/);
  const snapshot=f.runtime.lineage.snapshot(f.scope,[artifact.id,artifact.id]),{sha256,...body}=snapshot;
  assert.equal(snapshot.records.length,1);assert.equal(snapshot.truncated,false);assert.equal(sha256,payloadHash(body));
  assert.equal(snapshot.chains[0].run.id,runId);assert.ok(!JSON.stringify(snapshot).includes('owned body'));
  const html=render(f.scope,[artifact],'csrf','nonce',{focus:{...f.store.artifactContext(f.scope,artifact.id),runtimeProvenance:context}});
  assert.match(html,/运行链路/);assert.ok(html.includes(context.runs[0].chain.replaceAll('&','&amp;')));
  const run=f.store.create('run',f.scope,{code:'print(42)',inputs:[],outputs:[artifact.id]});
  assert.equal(reproductionBundle(f.service,f.scope,run.id).runtimeProvenance.chains[0].run.id,runId);
  const legacy=f.store.create('run',f.scope,{code:'pass',inputs:[],outputs:[]});
  const bundle=reproductionBundle(f.service,f.scope,legacy.id);
  assert.deepEqual(bundle.runtimeProvenance.chains,[]);
  assert.equal(bundle.runtimeProvenance.records[0].coverage,'NOT_OBSERVED_IN_SESSION');
  assert.equal(bundle.reproducibility,'NOT_RUN');
});

test('native cancellation keeps captured records while distinguishing dispatch and final outcome',async t=>{
  const f=fixture(t),controller=new AbortController(),exec=execution('cancel',{}, {signal:controller.signal});
  await dispatch(f,exec,()=>{f.store.artifact(f.scope,{name:'before-cancel',bytes:Buffer.from('x')});controller.abort();},
    {finalResult:{content:[],isError:true,error:{info:{code:'ABORTED'}}}});
  const run=f.runtime.journal.list(f.scope)[0],chain=f.runtime.lineage.chain(f.scope,run.id),tool=nodesOf(chain,'tool')[0].data;
  assert.equal(run.status,'CANCELLED');assert.equal(tool.status,'CANCELLED');assert.equal(tool.dispatchEntered,true);
  assert.ok(nodesOf(chain,'record').some(r=>r.data.name==='before-cancel'));
});

test('concurrent standalone native model requests cannot borrow another standalone tool run',async t=>{
  const f=fixture(t),exec=execution('waiting');f.runtime.lineage.prepare(exec);
  const toolRun=f.runtime.journal.current(f.scope);
  await collect(f.runtime.stream(options,async function*(){yield{type:'finish',reason:{kind:'stop'}};}));
  const modelRun=f.runtime.journal.list(f.scope).find(r=>r.origin==='model_call');
  assert.ok(modelRun);assert.notEqual(modelRun.id,toolRun.id);
  assert.equal(f.runtime.journal.get(f.scope,toolRun.id).status,'RUNNING');
});

test('P0 schema upgrade retains historical events and records without fabricating lineage',()=>{
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-p0-migration-')));let store=new Store(root);
  const scope={project:'p',session:'s'},journal=new RunJournal(store),run=journal.accept(scope,{requestKey:'p0',input:'historical'});
  journal.transition(scope,run.id,'RUNNING');journal.transition(scope,run.id,'COMPLETED');
  const events=journal.events(scope,run.id),artifact=store.artifact(scope,{name:'historical.txt',bytes:Buffer.from('p0')});
  assert.equal(store.db.prepare('SELECT MAX(version) AS version FROM runtime_schema').get().version,1);store.close();
  store=new Store(root);const f=traced(store,scope);try{
    assert.equal(store.db.prepare('SELECT MAX(version) AS version FROM runtime_schema').get().version,2);
    assert.deepEqual(f.runtime.journal.events(scope,run.id),events);assert.deepEqual(store.get(artifact.id,'p'),artifact);
    assert.deepEqual(f.runtime.lineage.chain(scope,run.id).edges,[]);
    assert.equal(f.runtime.lineage.record(scope,artifact.id).coverage,'NOT_OBSERVED_IN_SESSION');
  }finally{f.runtime.close();store.close();rmSync(root,{recursive:true,force:true});}
});

test('a concurrent standalone call does not mask the active native turn or absorb its tools',async t=>{
  const f=fixture(t);f.runtime.observe(f.scope,{seq:0,type:'turn/start',data:{turn:1}});
  const native=f.runtime.journal.nativeCurrent(f.scope),other=f.runtime.journal.accept(f.scope,{requestKey:'unrelated',input:'isolated',origin:'model_call'});
  f.runtime.journal.transition(f.scope,other.id,'RUNNING');
  const call={type:'tool-call',id:'exact-active',name:'owned-active',arguments:'{}'};
  await collect(f.runtime.stream(options,async function*(){yield{type:'block-end',block:call};yield{type:'finish',reason:{kind:'tool-calls'}};}));
  f.runtime.observe(f.scope,{seq:1,type:'tool/call',data:{turn:1,step:1,callId:call.id,name:call.name,arguments:'{}'}});
  await dispatch(f,execution(call.name,{}, {callId:call.id}),()=>f.store.artifact(f.scope,{name:'active',bytes:Buffer.from('x')}));
  const chain=f.runtime.lineage.chain(f.scope,native.id),tool=nodesOf(chain,'tool')[0].data;
  assert.equal(tool.modelBinding,'EXACT_CALL_ID_NAME_ARGUMENTS');assert.equal(tool.status,'COMPLETED');
  assert.equal(nodesOf(f.runtime.lineage.chain(f.scope,other.id),'model').length,0);
  assert.equal(f.runtime.journal.get(f.scope,other.id).status,'RUNNING');
});
