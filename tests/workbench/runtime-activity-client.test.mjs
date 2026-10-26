import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const source=readFileSync(new URL('../../packages/dsh-science-workbench/src/workspace/dsh-client.js',import.meta.url),'utf8');
const settle=async()=>{for(let i=0;i<4;i++)await new Promise(resolve=>setImmediate(resolve));};
const walk=(node,predicate)=>!node||typeof node!=='object'?[]:[...(predicate(node)?[node]:[]),...(node.children??[]).flatMap(n=>walk(n,predicate))];
const sample=(revision='a')=>({schemaVersion:'science-activity/1',session:'s',revision,runs:[{id:'run-owned',nativeTurn:3,status:'RUNNING',
  stages:[{id:'model',label:'模型请求',status:'COMPLETED',count:1},{id:'tools',label:'工具调用',status:'FAILED',count:1}],
  models:[{id:'model-owned',provider:'deepseek',model:'deepseek-flash',status:'COMPLETED'}],
  tools:[{id:'tool-owned',name:'plot',callId:'native-call',modelRequestId:'model-owned',status:'FAILED',argumentsHash:'hash',modelBinding:'EXACT_CALL_ID_NAME_ARGUMENTS',errorCode:'NETWORK_BLOCKED'}],
  failures:[{id:'tool-owned',kind:'tool',label:'plot',status:'FAILED',errorCode:'NETWORK_BLOCKED'}],jobs:[],
  artifacts:Array.from({length:8},(_,i)=>({id:'artifact-'+i,name:'figure-'+i+'.png',sha256:'hash-'+i,previewable:true,download:'/science?session=s&artifact='+i,context:'/science?session=s&focus='+i})),
  chain:'/science/runtime/chain?session=s&run=run-owned'}]});

function fixture(t,{transport=async()=>new Response(JSON.stringify(sample()))}={}){
  let plugin,active='',index=0,timerId=0;const components=new Map(),states=new Map(),subscriptions=new Map(),streams=[],requests=[],timers=new Map(),disposers=[];
  const react={createElement:(type,props,...children)=>({type,props:props??{},children:children.flat(Infinity)}),Fragment:'fragment',useEffect(){},useRef:()=>({current:null}),
    useState(initial){const key=active+':'+index++;if(!states.has(key))states.set(key,typeof initial==='function'?initial():initial);return[states.get(key),v=>states.set(key,typeof v==='function'?v(states.get(key)):v)];},
    useSyncExternalStore(subscribe,getSnapshot){if(!subscriptions.has(subscribe))subscriptions.set(subscribe,subscribe(()=>{}));return getSnapshot();}};
  class EventSource{constructor(path){this.path=path;this.listeners=new Map();streams.push(this);}addEventListener(name,fn){this.listeners.set(name,fn);}close(){this.closed=true;}}
  runInNewContext(source,{window:{__ModuleLoader__:{load(bundle){plugin=bundle.factory(()=>react);}},localStorage:{getItem:()=> 'zh'}},
    document:{},AbortController,AbortSignal,EventSource,
    setTimeout(fn,ms){timers.set(++timerId,{fn,ms});return timerId;},clearTimeout:id=>timers.delete(id),
    fetch:async(path,options)=>{requests.push({path,options});return transport(path,options);}});
  plugin.apply({effect(setup,label){if(label?.startsWith('science-activity.'))disposers.push(setup());},
    slots:{inject:(_name,setup)=>setup(),register(meta,Component){components.set(meta.id??meta.key,{meta,Component});return()=>{};}},
    sidebarRightTabs:{register:()=>()=>{}},sidebarRight:{openTabIn(){}}});
  const render=(node,path='root')=>{
    if(!node||typeof node!=='object')return node;
    if(typeof node.type==='function'){active=path+':'+node.type.name;index=0;return render(node.type(node.props),path+':body');}
    return {...node,children:node.children.map((child,i)=>render(child,path+':'+(child?.props?.key??i)))};
  };
  const view=(mode='panel')=>{
    const key=mode==='panel'?'dsh-science-workbench-activity':mode==='dock'?'science-activity-live':'science-activity-turn';
    return render(react.createElement(components.get(key).Component,{scienceSessionId:'s',...(mode==='tail'?{turn:{turn:3,data:new Map()}}:{})}));
  };
  t.after(()=>{for(const dispose of subscriptions.values())dispose();for(const dispose of disposers.reverse())dispose?.();});
  return {view,streams,requests,timers,components,async emit(value,index=0){streams[index].listeners.get('snapshot')({data:JSON.stringify(value)});await settle();}};
}

test('native slots show collapsible tools, retained failures and expandable image gallery with provenance',async t=>{
  const f=fixture(t);f.view();await settle();let tree=f.view();
  assert.ok(f.components.has('science-activity-live'));assert.ok(f.components.has('science-activity-turn'));
  assert.equal(walk(tree,n=>n.props.className==='science-activity-run').length,1);
  const tool=walk(tree,n=>n.props.className==='science-activity-tool')[0];assert.equal(tool.type,'details');
  assert.ok(JSON.stringify(tree).includes('NETWORK_BLOCKED'));assert.ok(JSON.stringify(tree).includes('deepseek-flash'));
  assert.equal(walk(tree,n=>n.props.className==='science-activity-thumbnail').length,5);
  walk(tree,n=>n.props.className==='science-activity-more')[0].props.onClick();tree=f.view();
  assert.equal(walk(tree,n=>n.props.className==='science-activity-thumbnail').length,8);
  walk(tree,n=>n.props.className==='science-activity-thumbnail')[7].props.onClick();tree=f.view();
  const dialog=walk(tree,n=>n.type==='dialog')[0];
  assert.ok(walk(dialog,n=>n.type==='a').some(a=>a.props.href==='/science?session=s&focus=7'));
  assert.ok(f.requests.every(r=>!r.options.method),'display must never submit tools or a model request');
});

test('snapshot replacement handles reconnect and late collection; one session subscription is shared',async t=>{
  const f=fixture(t);f.view();f.view('dock');await settle();assert.equal(f.streams.length,1);
  f.streams[0].onerror();assert.ok(JSON.stringify(f.view()).includes('正在重连'));
  const value=sample('b');value.runs[0].status='COMPLETED';value.runs[0].jobs=[{id:'job',status:'RUNNING',backendType:'ssh'}];
  await f.emit(value);assert.equal(walk(f.view('dock'),n=>n.props.className==='science-activity-run').length,1,'late SSH still visible');
  value.revision='c';value.runs[0].jobs[0].status='COMPLETED';await f.emit(value);
  assert.equal(f.view('dock'),null,'completed dock moves to native turn history');
  assert.equal(walk(f.view(),n=>n.props.className==='science-activity-run').length,1);
  f.view('tail');await settle();assert.ok(f.requests.some(r=>r.path.endsWith('&turn=3')),'history is queried by its exact native turn');
  assert.equal(f.streams.length,1,'old completed turn cards must not allocate more SSE connections');
});

test('malformed stream data preserves the last view and uses read-only polling fallback',async t=>{
  const f=fixture(t);f.view();await settle();await f.emit({unexpected:'private text'});
  const tree=f.view();assert.ok(!JSON.stringify(tree).includes('private text'));assert.ok(JSON.stringify(tree).includes('正在重连'));
  f.streams[0].onerror();const timer=[...f.timers.values()].find(timer=>timer.ms===1000);assert.ok(timer);await timer.fn();
  assert.equal(walk(f.view(),n=>n.props.className==='science-activity-run').length,1);
  assert.equal(f.requests.length,2);
});
