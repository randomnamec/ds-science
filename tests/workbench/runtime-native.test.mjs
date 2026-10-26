import test from 'node:test';
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
import { mkdtempSync, realpathSync, rmSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { Store } from '../../packages/dsh-science-workbench/src/store.mjs';
import { RuntimeTrace } from '../../packages/dsh-science-workbench/src/runtime/service.mjs';

const sdk=process.env.SCIENCE_TEST_DSH_RUNTIME;
const imported=name=>import(pathToFileURL(join(sdk,'node_modules', '@deepseek-ai',name,'lib/index.js')).href);
const collect=async iterator=>{const chunks=[];for await(const chunk of iterator)chunks.push(chunk);return chunks;};

async function host(t,config={}) {
  const {Context}=await imported('cordis'),llm=await imported('dsh-llm');
  const version=JSON.parse(readFileSync(join(sdk,'node_modules/@deepseek-ai/dsh-llm/package.json'))).version;
  assert.equal(version,'0.2.1-rc.3','use the supported native SDK, not the older global CLI');
  const ctx=new Context();ctx.logger={warn:()=>{},error:console.error,info:()=>{},debug:()=>{}};
  const fork=ctx.plugin(llm.LlmRuntime);await new Promise(r=>setTimeout(r,30));
  const root=realpathSync(mkdtempSync(join(tmpdir(),'science-native-runtime-'))),store=new Store(root);
  const scope={project:'p',session:'s',root};
  const service={ctx:{sessions:{get:id=>id==='s'?{header:{agentPreset:'science',cwd:root}}:undefined}},store,scope:()=>scope};
  const runtime=new RuntimeTrace(service,config);runtime.install(ctx);
  t.after(async()=>{runtime.close();await fork.dispose();store.close();rmSync(root,{recursive:true,force:true});});
  return {ctx,llm,runtime,scope};
}

test('native DSH 0.2.1 waterfall captures actual call without replacing its prepared model',
  {skip:!sdk,timeout:15000},async t=>{
    const f=await host(t);let actual;
    class Fixture extends f.llm.LlmAdapter {
      providerInfo(id){return{id,name:'Native fixture'};}
      async *stream(options){actual=options;yield{type:'finish',reason:{kind:'stop'}};}
    }
    const release=f.ctx.llm.registerAdapter(['deepseek'],new Fixture());t.after(release);
    const prepared=await f.ctx.llm.prepareCall({provider:'deepseek',model:'deepseek-flash',maxTokens:64});
    const options={...prepared.config,sessionId:'s',messages:[f.llm.createUserMessage({source:{kind:'user'},content:[{type:'text',text:'Owned native fixture'}]})],tools:[]};
    const chunks=await collect(prepared.stream(Object.freeze(options)));
    assert.equal(chunks.at(-1).reason.kind,'stop');assert.equal(actual.model,'deepseek-flash');
    const run=f.runtime.journal.list(f.scope)[0];assert.equal(run.status,'COMPLETED');
    assert.ok(f.runtime.journal.events(f.scope,run.id).some(e=>e.type==='model.prepared'));
  });

test('native DSH tool registry preserves policies, nested dispatch and final-result authority in one chain',
  {skip:!sdk,timeout:15000},async t=>{
    const f=await host(t),prompt=await imported('dsh-system-prompt'),tools=await imported('dsh-tools');
    const promptFork=f.ctx.plugin(prompt.SystemPrompt,{});await new Promise(r=>setTimeout(r,30));
    const toolFork=f.ctx.plugin(tools.ToolRuntime,{});await new Promise(r=>setTimeout(r,30));
    t.after(async()=>{await toolFork.dispose();await promptFork.dispose();});
    const store=f.runtime.service.store;let deniedBodies=0,created;
    const definition=(name,execute)=>({name,description:'Owned native test',parameters:{type:'object',properties:{},additionalProperties:false},
      output:{schema:{type:'object'},render:(_args,value)=>[{type:'text',text:JSON.stringify(value)}]},execute});
    f.ctx.tools.register(definition('owned_child',async()=>{created=store.artifact(f.scope,{name:'native-output.json',bytes:Buffer.from('{"owned":true}')});return{artifactId:created.id};}));
    f.ctx.tools.register(definition('owned_parent',async(_args,exec)=>{
      const child=await f.ctx.tools.execute({agent:exec.agent,callId:'native-child',rootCallId:exec.callId,parent:exec.token,name:'owned_child',arguments:{},signal:exec.signal});
      return{childFailed:child.isError};
    }));
    f.ctx.tools.register(definition('owned_denied',async()=>{deniedBodies++;return{};}));
    f.ctx.tools.register(definition('owned_post_block',async()=>({bodyCompleted:true})));
    f.ctx.on('tools/pre-execute',(exec,next)=>exec.name==='owned_denied'?Promise.resolve({kind:'deny',reason:'Owned policy denial'}):next());
    f.ctx.on('tools/post-execute',(exec,_result,next)=>exec.name==='owned_post_block'?Promise.resolve({kind:'block',feedback:[{type:'text',text:'Owned policy block'}]}):next());
    f.runtime.observe(f.scope,{seq:0,type:'turn/start',data:{turn:1}});
    class Fixture extends f.llm.LlmAdapter {
      providerInfo(id){return{id,name:'Owned native fixture'};}
      async *stream(){yield{type:'block-end',block:{type:'tool-call',id:'native-parent',name:'owned_parent',arguments:'{}'}};
        yield{type:'finish',reason:{kind:'tool-calls'}};}
    }
    const release=f.ctx.llm.registerAdapter(['deepseek'],new Fixture());t.after(release);
    await collect(f.ctx.llm.stream({provider:'deepseek',model:'deepseek-flash',sessionId:'s',messages:[],tools:[]}));
    f.runtime.observe(f.scope,{seq:1,type:'tool/call',data:{turn:1,step:1,callId:'native-parent',name:'owned_parent',arguments:'{}'}});
    const invoke=(name,callId=name)=>f.ctx.tools.execute({agent:{id:'s'},name,callId,arguments:{},signal:new AbortController().signal});
    assert.equal((await invoke('owned_parent','native-parent')).isError,false);
    assert.equal((await invoke('owned_denied')).isError,true);assert.equal(deniedBodies,0);
    assert.equal((await invoke('owned_post_block')).isError,true);
    const run=f.runtime.journal.current(f.scope),chain=f.runtime.lineage.chain(f.scope,run.id),calls=chain.nodes.filter(n=>n.kind==='tool').map(n=>n.data);
    const parent=calls.find(c=>c.name==='owned_parent'),child=calls.find(c=>c.name==='owned_child');
    assert.equal(parent.status,'COMPLETED');assert.ok(parent.modelRequestId);assert.equal(child.parentToolId,parent.id);
    assert.equal(calls.find(c=>c.name==='owned_denied').status,'NOT_DISPATCHED');
    assert.equal(calls.find(c=>c.name==='owned_post_block').status,'FAILED');
    assert.ok(chain.edges.some(e=>e.from.id===child.id&&e.to.id===created.id));
    assert.equal(run.status,'RUNNING');
  });
