import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const source=readFileSync(new URL('../../packages/dsh-science-workbench/src/workspace/dsh-client.js',import.meta.url),'utf8');
const all=(tree,predicate)=>tree&&typeof tree==='object'?[...(predicate(tree)?[tree]:[]),...(tree.children??[]).flatMap(child=>all(child,predicate))]:[];
const skills=['plot-volcano','plot-pca','plot-heatmap','plot-gsea','plot-enrichment-dot','plot-enrichment-bar','plot-wgcna'];

// Exercise the shipped component and its effects; only host/React transport is mocked.
function fixture({language='zh',fail=false,recommendation=null}={}) {
  const hooks=[],effects=[],requests=[];let cursor=0,Component,plugin,reject=fail;
  const react={
    createElement(type,props,...children){return typeof type==='function'?type(props??{}):{type,props:props??{},children:children.flat()};},
    Fragment:'fragment',
    useState(initial){const i=cursor++;hooks[i]??={value:typeof initial==='function'?initial():initial};return [hooks[i].value,value=>{hooks[i].value=typeof value==='function'?value(hooks[i].value):value;}];},
    useRef(initial){const i=cursor++;return hooks[i]??={current:initial};},
    useEffect(effect,deps){const i=cursor++,previous=hooks[i];if(!previous||deps.some((dep,index)=>dep!==previous.deps[index])){hooks[i]={deps};effects.push(()=>{previous?.cleanup?.();hooks[i].cleanup=effect();});}},
    useSyncExternalStore:(_subscribe,snapshot)=>snapshot(),
  };
  runInNewContext(source,{
    window:{__ModuleLoader__:{load(bundle){plugin=bundle.factory(()=>react);}},localStorage:{getItem:()=>language,setItem(){}},addEventListener(){},removeEventListener(){},dispatchEvent(){}},
    Event,AbortController,AbortSignal,setTimeout,clearTimeout,
    async fetch(path,options={}){requests.push({path,...options});if(reject&&options.method==='POST')throw Error('offline');return {ok:true,json:async()=>path.includes('plot-recommendations')?recommendation??{files:[],report:null}:({status:options.method==='POST'?'READY':'IDLE',csrf:'owned',hubUrl:'http://127.0.0.1:18781/',dataset_id:JSON.parse(options.body||'{}').dataPath?'table-token':null,render:{skill_id:'plot-volcano',template_id:'volcano_104632'}})};},
  });
  plugin.apply({effect(fn,key){if(key==='science-shiny.body')fn();},slots:{inject:(_slot,setup)=>setup(),register(_meta,body){Component=body;}}});
  const render=()=>{cursor=0;const tree=Component({scienceSessionId:'owned-session'});for(const effect of effects.splice(0))effect();return tree;};
  return {requests,render,async settle(){await new Promise(resolve=>setImmediate(resolve));return render();},recover(){reject=false;},disconnect(){reject=true;}};
}

test('seven plot-cover cards defer the editor until selected, and each opens its own studio',async()=>{
  const f=fixture();let tree=f.render();
  const cards=all(tree,node=>node.props['data-plot-skill']);
  assert.deepEqual(cards.map(card=>card.props['data-plot-skill']),skills);
  assert.equal(all(tree,node=>node.type==='iframe').length,0);
  assert.ok(f.requests.every(r=>r.path.includes('plot-recommendations')),'browsing cards only checks data; it does not start a studio or render a plot');
  for(const [index,card] of cards.entries()){
    const image=all(card,node=>node.type==='img')[0];
    assert.equal(image.props.src,'/science/workspace/plot-covers/'+skills[index]+'.png');
    const asset=readFileSync(new URL('../../packages/dsh-science-workbench/src/workspace/plot-covers/'+skills[index]+'.png',import.meta.url));
    assert.equal(asset.subarray(1,4).toString(),'PNG');
  }
  for(const id of skills){
    all(tree,node=>node.props['data-plot-skill']===id)[0].props.onClick();
    f.render();tree=await f.settle();
    const frame=all(tree,node=>node.type==='iframe')[0];assert.ok(frame);
    const url=new URL(frame.props.src);assert.equal(url.pathname,'/studio/'+id+'/');
    assert.equal(url.searchParams.get('autoload'),'1');
    assert.equal(url.searchParams.get('tpl'),id==='plot-volcano'?'volcano_104632':null);
    all(tree,node=>node.type==='button'&&node.props.className==='science-help-back')[0].props.onClick();
    tree=f.render();assert.equal(all(tree,node=>node.type==='iframe').length,0);
    assert.equal(all(tree,node=>node.props['data-plot-skill']).length,7);
  }
  assert.equal(f.requests.filter(request=>request.method==='POST').length,7);
  assert.ok(f.requests.filter(request=>request.method==='POST').every(request=>JSON.parse(request.body).action==='ensure'));
});

test('matching cards carry the scoped table into the editor while other cards use examples',async()=>{
  const f=fixture({recommendation:{files:[{source:'local',path:'results/deseq.tsv'}],file:{source:'local',path:'results/deseq.tsv'},report:{recommendations:[{skill_id:'plot-volcano',label:'火山图',reason:'已识别 log2FC、padj'}],unavailable:[]}}});
  f.render();let tree=await f.settle();
  const card=all(tree,n=>n.props['data-plot-skill']==='plot-volcano')[0];assert.match(card.props.className,/science-recommended/);
  card.props.onClick();f.render();tree=await f.settle();
  const frame=all(tree,n=>n.type==='iframe')[0];assert.equal(new URL(frame.props.src).searchParams.get('dataset'),'table-token');
  const body=JSON.parse(f.requests.find(r=>r.method==='POST').body);assert.equal(body.dataPath,'results/deseq.tsv');assert.equal(body.dataSource,'local');
  all(tree,n=>n.props.className==='science-help-back')[0].props.onClick();f.render();tree=await f.settle();
  all(tree,n=>n.props['data-plot-skill']==='plot-pca')[0].props.onClick();f.render();tree=await f.settle();
  const url=new URL(all(tree,n=>n.type==='iframe')[0].props.src);assert.equal(url.searchParams.get('dataset'),null);assert.equal(url.searchParams.get('example'),'1');
});

test('English gallery and a failed studio start provide a working retry',async()=>{
  const f=fixture({language:'en',fail:true});let tree=f.render();
  assert.equal(tree.props.lang,'en');
  all(tree,node=>node.props['data-plot-skill']==='plot-pca')[0].props.onClick();
  f.render();tree=await f.settle();
  assert.equal(all(tree,node=>node.type==='iframe').length,0);
  const retry=all(tree,node=>node.type==='button'&&node.children.includes('Try again'))[0];assert.ok(retry);
  f.recover();retry.props.onClick();f.render();tree=await f.settle();
  assert.equal(all(tree,node=>node.type==='iframe').length,1);
  all(tree,node=>node.type==='button'&&node.props.className==='science-help-back')[0].props.onClick();tree=f.render();
  f.disconnect();all(tree,node=>node.props['data-plot-skill']==='plot-heatmap')[0].props.onClick();f.render();tree=await f.settle();
  assert.equal(all(tree,node=>node.type==='iframe').length,0,'a previous successful connection must not mask a new start failure');
  assert.equal(all(tree,node=>node.type==='button'&&node.children.includes('Try again')).length,1);
});
