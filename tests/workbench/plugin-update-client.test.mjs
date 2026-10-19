import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import {Readable} from 'node:stream';
import {PluginUpdater,PACKAGE} from '../../packages/dsh-science-workbench/src/updates/service.mjs';
import {workspaceHandler} from '../../packages/dsh-science-workbench/src/workspace/http.mjs';

const source=readFileSync(new URL('../../packages/dsh-science-workbench/src/workspace/dsh-client.js',import.meta.url),'utf8');
const old='a'.repeat(40),next='b'.repeat(40),changed='c'.repeat(40);
const settle=async()=>{for(let i=0;i<5;i++)await new Promise(resolve=>setImmediate(resolve));};
const find=(tree,predicate)=>tree&&typeof tree==='object'?(predicate(tree)?tree:tree.children?.map(child=>find(child,predicate)).find(Boolean)):null;

// Run the shipped host bundle, invoke its real buttons, and use the real HTTP
// handler and updater. Only React rendering, transport and native install are stubs.
async function fixture(t,{language='zh',transport,install}={}) {
  const calls=[],requests=[],timers=new Map(),disposers=[];
  const ctx={profileContext:{dir:'/owned/profile'},pluginManager:{async installBundle(...args){calls.push(args);return install?install(...args):{application:'restart-required',bundle:PACKAGE,packageResult:{exitCode:0}};}}};
  const updater=new PluginUpdater(ctx,{version:'0.10.0-dev.9',revision:old,discover:async()=>({version:'0.10.0-dev.10',revision:next})});
  const handler=workspaceHandler({connection:{authorizeIndex:()=>true}},{},null,new Map(),null,updater);
  const send=async(path,options={})=>{
    const req=Readable.from(options.body?[Buffer.from(options.body)]:[]);
    Object.assign(req,{url:path,method:options.method??'GET',headers:{host:'localhost:8000',origin:'http://localhost:8000'}});
    const res={status:200,setHeader(){},writeHead(status){this.status=status;return this;},end(body){this.body=body;}};
    await handler(req,res);return new Response(res.body,{status:res.status});
  };
  let plugin,renderPanel,timerId=0;
  const react={
    createElement(type,props,...children){return typeof type==='function'?type(props??{}):{type,props:props??{},children:children.flat()};},
    Fragment:'fragment',useEffect(){},useRef:()=>({current:null}),useState:value=>[typeof value==='function'?value():value,()=>{}],
    useSyncExternalStore:(_subscribe,snapshot)=>snapshot(),
  };
  runInNewContext(source,{
    window:{__ModuleLoader__:{load(bundle){plugin=bundle.factory(()=>react);}},localStorage:{getItem:()=>language},addEventListener(){},removeEventListener(){}},
    MutationObserver:class{observe(){}disconnect(){}},
    document:{visibilityState:'visible',addEventListener(){},removeEventListener(){}},AbortController,AbortSignal,
    setTimeout(fn,ms){const id=++timerId;timers.set(id,{fn,ms});return id;},clearTimeout:id=>timers.delete(id),
    async fetch(path,options){requests.push({path,method:options.method??'GET',body:options.body&&JSON.parse(options.body)});return transport?transport(path,options,send):send(path,options);},
  });
  plugin.apply({
    effect(setup){disposers.push(setup());},
    slots:{inject:(_slot,setup)=>setup(),register(meta,Component){if(meta.key==='dsh-science-workbench-help'&&meta.name==='sidebar.right.pane.tab')renderPanel=()=>Component({scienceSessionId:'owned'});return()=>{};}},
    sidebarRightTabs:{register:()=>()=>{}},sidebarRight:{mounted:{subscribe:()=>()=>{},getSnapshot:()=>null}},
  });
  t.after(()=>{for(const dispose of disposers.reverse())dispose?.();updater.close();});
  await settle();
  const panel=()=>find(renderPanel(),node=>node.props.className==='science-update-panel');
  return {updater,calls,requests,panel,
    async click(){const button=find(panel(),node=>node.type==='button');assert.ok(button);await button.props.onClick();await settle();},
    async poll(){const timer=[...timers.values()].find(item=>item.ms===2000);assert.ok(timer,'uncertain results poll status');await timer.fn();await settle();},
  };
}

test('Update now renews an expired CSRF token before installing the checked commit once',async t=>{
  const f=await fixture(t);assert.equal(f.panel().props['data-status'],'AVAILABLE');
  const expired=f.updater.csrf.value;f.updater.csrf.created=Date.now()-3600001;
  await f.click();
  assert.equal(f.calls.length,1,'expired page must recover without another user click');
  assert.equal(f.panel().props['data-status'],'UPDATING');
  assert.equal(f.requests.at(-2).method,'GET');assert.equal(f.requests.at(-1).method,'POST');
  assert.notEqual(f.requests.at(-1).body.csrf,expired);assert.equal(f.requests.at(-1).body.revision,next);
  // Receipt persistence is real async I/O; event-loop turns do not settle it.
  await f.updater.installing;
  await f.poll();assert.equal(f.panel().props['data-status'],'RESTART_REQUIRED');
});

test('a rejected update shows the server reason and permits an explicit retry',async t=>{
  let reject=true;
  const f=await fixture(t,{transport:(path,options,send)=>options.method==='POST'&&reject?new Response(JSON.stringify({error:'SCIENCE_ORIGIN_DENIED'}),{status:403}):send(path,options)});
  await f.click();assert.equal(f.calls.length,0);assert.equal(f.panel().props['data-status'],'UPDATE_FAILED');
  assert.match(JSON.stringify(f.panel()),/访问地址/);
  reject=false;await f.click();assert.equal(f.panel().props['data-status'],'AVAILABLE');await f.click();assert.equal(f.calls.length,1);
});

test('non-JSON authorization failures retain their HTTP reason',async t=>{
  const f=await fixture(t,{language:'en',transport:(path,options,send)=>options.method==='POST'?new Response('<html>Sign in</html>',{status:401}):send(path,options)});
  await f.click();assert.equal(f.panel().props['data-status'],'UPDATE_FAILED');assert.match(JSON.stringify(f.panel()),/expired|reconnect/i);assert.equal(f.calls.length,0);
});

test('failed preflight is a check failure and never submits an installation',async t=>{
  let checks=0;
  const f=await fixture(t,{transport:(path,options,send)=>options.method!=='POST'&&++checks>1?Promise.reject(TypeError('private transport diagnostic')):send(path,options)});
  await f.click();assert.equal(f.panel().props['data-status'],'CHECK_FAILED');assert.equal(f.requests.filter(req=>req.method==='POST').length,0);
  assert.ok(!JSON.stringify(f.panel()).includes('private transport diagnostic'));
});

test('a refreshed target requires a new click and never installs the superseded target',async t=>{
  const f=await fixture(t);f.updater.discover=async()=>({version:'0.10.0-dev.11',revision:changed});f.updater.checkedAt=Date.now()-3600001;
  await f.click();assert.equal(f.panel().props['data-status'],'AVAILABLE');assert.equal(f.calls.length,0);assert.match(JSON.stringify(f.panel()),/版本.*变化/);
  await f.click();assert.equal(f.calls.length,1);assert.ok(f.calls[0][0].endsWith('#'+changed));
});

test('a lost POST response polls the successful install without resubmitting',async t=>{
  const f=await fixture(t,{transport:async(path,options,send)=>{const response=await send(path,options);if(options.method==='POST')throw TypeError('lost response');return response;}});
  await f.click();assert.equal(f.panel().props['data-status'],'UNKNOWN');assert.equal(f.calls.length,1);
  await f.updater.installing;
  await f.poll();assert.equal(f.panel().props['data-status'],'RESTART_REQUIRED');assert.equal(f.requests.filter(req=>req.method==='POST').length,1);
});

test('an HTTP 500 or malformed successful POST remains uncertain and only queries status',async t=>{
  for(const response of [()=>new Response('unavailable',{status:500}),()=>new Response('invalid JSON',{status:202}),()=>new Response('{}',{status:202})]){
    const f=await fixture(t,{transport:async(path,options,send)=>{const result=await send(path,options);return options.method==='POST'?response():result;}});
    await f.click();assert.equal(f.panel().props['data-status'],'UNKNOWN');await f.updater.installing;await f.click();
    assert.equal(f.panel().props['data-status'],'RESTART_REQUIRED');assert.equal(f.calls.length,1);assert.equal(f.requests.filter(req=>req.method==='POST').length,1);
  }
});

test('rapid repeated clicks during preflight submit one install',async t=>{
  let release,checks=0;
  const f=await fixture(t,{transport:async(path,options,send)=>{if(options.method!=='POST'&&++checks===2)await new Promise(resolve=>{release=resolve;});return send(path,options);}});
  const button=find(f.panel(),node=>node.type==='button'),first=button.props.onClick(),second=button.props.onClick();
  await settle();assert.ok(release);release();await Promise.all([first,second]);await settle();assert.equal(f.calls.length,1);
});

test('preflight observes installation by another tab and never reinstalls',async t=>{
  const f=await fixture(t);f.updater.start(next);await f.updater.installing;
  await f.click();assert.equal(f.panel().props['data-status'],'RESTART_REQUIRED');assert.equal(f.calls.length,1);assert.equal(f.requests.filter(req=>req.method==='POST').length,0);
});

test('preflight rejects a missing CSRF token without posting',async t=>{
  let checks=0;
  const f=await fixture(t,{transport:async(path,options,send)=>{const response=await send(path,options);if(options.method!=='POST'&&++checks>1){const state=await response.json();delete state.csrf;return Response.json(state);}return response;}});
  await f.click();assert.equal(f.panel().props['data-status'],'CHECK_FAILED');assert.equal(f.calls.length,0);assert.equal(f.requests.filter(req=>req.method==='POST').length,0);assert.match(JSON.stringify(f.panel()),/异常响应/);
});

test('an install started by another tab during preflight is reconciled as in progress',async t=>{
  let finish,f;
  f=await fixture(t,{install:()=>new Promise(resolve=>{finish=resolve;}),transport:async(path,options,send)=>{
    if(options.method==='POST')f.updater.start(next);
    return send(path,options);
  }});
  await f.click();assert.equal(f.panel().props['data-status'],'UPDATING');assert.equal(f.calls.length,1);
  finish({application:'restart-required',bundle:PACKAGE,packageResult:{exitCode:0}});await f.updater.installing;await f.poll();
  assert.equal(f.panel().props['data-status'],'RESTART_REQUIRED');assert.equal(f.requests.filter(req=>req.method==='POST').length,1);assert.equal(f.calls.length,1);
});
