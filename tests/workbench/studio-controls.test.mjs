import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createContext, runInContext} from 'node:vm';

const source=readFileSync(new URL('../../packages/dsh-science-workbench/src/workspace/studio-controls.js',import.meta.url),'utf8');
function fixture(engine=async()=>{}) {
  const elements=new Map(),jobs=new Map(),calls=[];let nextJob=0,scrolled=0,value=10;
  const element=()=>({children:[],attributes:{},dataset:{},hidden:false,disabled:false,textContent:'',checked:true,
    setAttribute(key,value){this.attributes[key]=value;},getAttribute(key){return this.attributes[key]??null;},
    set src(value){this.attributes.src=value;},get src(){return this.attributes.src;},
    addEventListener(event,fn){this[event]=fn;},replaceChildren(...children){this.children=children;},
    before(child){this.beforeElement=child;},after(child){this.afterElement=child;},
    closest(){return {scrollIntoView(){scrolled++;}};},async decode(){},
  });
  const get=id=>{if(!elements.has(id))elements.set(id,element());return elements.get(id);};
  get('studio-run').disabled=true;
  const document={createElement:element,getElementById:get,querySelector(selector){
    if(selector==='#msgs .err')return get('msgs').children.find(node=>node.className?.includes('err'));
    return get('navigation');
  }};
  const context=createContext({document,timer:null,clearTimeout:id=>jobs.delete(id),setTimeout:fn=>{const id=++nextJob;jobs.set(id,fn);return id;},
    init:async()=>{},schedule(){},async render(){
      calls.push(value);await engine(calls.length,value);
      get('msgs').replaceChildren();get('live').src='data:image/png;base64,owned-preview';
    },
  });
  runInContext(source,context);
  return {get,context,calls,jobs,setValue(next){value=next;},get scrolled(){return scrolled;},
    async click(){get('studio-run').click();await new Promise(resolve=>setImmediate(resolve));}};
}

test('run button reports progress, displays the preview, and can run again',async()=>{
  let complete;const f=fixture(count=>count===1?new Promise(resolve=>complete=resolve):Promise.resolve());
  const first=f.context.render();
  assert.equal(f.get('studio-run').disabled,true);
  assert.equal(f.get('studio-run').textContent,'正在生成…');
  assert.equal(f.get('live').hidden,true);
  complete();await first;
  assert.equal(f.get('live').hidden,false);
  assert.equal(f.get('live').beforeElement.hidden,true);
  assert.equal(f.get('studio-run').disabled,false);
  assert.equal(f.get('studio-run').textContent,'运行并预览');
  await f.click();assert.equal(f.calls.length,2);assert.equal(f.scrolled,1);
});

test('manual mode waits for a click and a failed render remains retryable',async()=>{
  const f=fixture(count=>{if(count===2)throw Error('服务暂时不可用');});
  await f.context.render();f.get('studio-auto').checked=false;
  f.setValue(20);f.context.schedule();
  assert.equal(f.jobs.size,0);assert.equal(f.calls.length,1);
  assert.match(f.get('studio-render-status').textContent,/参数已修改/);
  await f.click();
  assert.match(f.get('studio-render-status').textContent,/生成失败/);
  assert.equal(f.get('studio-run').disabled,false);
  assert.equal(f.get('msgs').children[0].textContent,'服务暂时不可用');
  await f.click();assert.equal(f.calls.length,3);
  assert.match(f.get('studio-render-status').textContent,/预览已更新/);
});

test('changes during a render coalesce into one update using the latest parameters',async()=>{
  let complete;const f=fixture(count=>count===1?new Promise(resolve=>complete=resolve):Promise.resolve());
  const first=f.context.render();
  f.setValue(20);await f.context.render();
  f.setValue(30);await f.context.render();
  assert.deepEqual(f.calls,[10]);
  complete();await first;
  assert.deepEqual(f.calls,[10,30]);
  assert.equal(f.get('studio-run').disabled,false);
});

test('a template load failure offers a working initialization retry',async()=>{
  const f=fixture();let initialized=0;
  f.context.init=async()=>{initialized++;await f.context.render();};
  runInContext('studioControls.fail(new Error("模板连接失败"))',f.context);
  assert.equal(f.get('studio-run').textContent,'重试载入');
  assert.equal(f.get('studio-run').disabled,false);
  await f.click();assert.equal(initialized,1);
  assert.equal(f.get('studio-run').textContent,'运行并预览');
  assert.equal(f.get('live').hidden,false);
});
