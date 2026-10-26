import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Store} from '../../packages/dsh-science-workbench/src/store.mjs';
import {ImageCanvas,imageRegion,imageStyle} from '../../packages/dsh-science-workbench/src/image-canvas.mjs';
import {imageCanvasHandler} from '../../packages/dsh-science-workbench/src/image-canvas-http.mjs';
import {ShinyService} from '../../packages/dsh-science-workbench/src/shiny-service.mjs';
import {schemas,validate} from '../../packages/dsh-science-workbench/src/contracts.mjs';

function fixture(t){
  const store=new Store(realpathSync(mkdtempSync(join(tmpdir(),'image-canvas-')))),scope={project:'p',session:'s',root:store.root},prompts=[];
  t.after(()=>store.close());
  const data=store.artifact(scope,{name:'fixed.csv',bytes:Buffer.from('n,mean,sd\n1,100,10\n2,200,0\n'),mediaType:'text/csv'});
  const image=store.artifact(scope,{name:'result.png',bytes:Buffer.from('fixture-image-not-scientific-data'),mediaType:'image/png',inputs:[data.id]});
  const service={store,ctx:{sessions:{get:id=>id==='s'?{}:undefined},sessionController:{async prompt(value){prompts.push(value);}}},scope:()=>scope,compute:{backend:id=>({id}),requireOperation(){return {};}},artifactContext:(_scope,id)=>store.artifactContext(scope,id)};
  const images=new ImageCanvas(service);service.images=images;let shiny=0;service.plots={shiny:{openImage:async()=>{shiny++;return {status:'RUNNING',url:'/science/plots/owned-image/'};}}};
  const recipe=()=>images.register(scope,{artifactId:image.id,sha256:image.sha256,kind:'line-band',data:{artifactId:data.id,x:'n',y:'mean',sd:'sd'},backendId:'pi'});
  return {store,scope,data,image,service,images,prompts,recipe,get shiny(){return shiny;}};
}
test('normalized annotations remain pinned to exact image/hash; no compute on context reads',async t=>{
  const f=fixture(t);f.recipe();const a=f.images.annotate(f.scope,{artifactId:f.image.id,sha256:f.image.sha256,region:{type:'rectangle',x:.1,y:.2,width:.2,height:.3},text:'Move caption outside axes'});
  assert.equal(JSON.parse(a.anchor).x,.1);assert.equal(f.images.context(f.scope,f.image.id).annotations[0].id,a.id);
  assert.equal(f.prompts.length,0);assert.equal(f.shiny,0);assert.equal(f.images.context(f.scope,f.image.id).defaultEditor,'CANVAS');
  assert.throws(()=>f.images.annotate(f.scope,{artifactId:f.image.id,sha256:'wrong',region:{type:'point',x:0,y:0},text:'x'}),/VERSION_MISMATCH/);
  assert.throws(()=>f.images.context({...f.scope,project:'foreign'},f.image.id),/NOT_FOUND/);
  assert.throws(()=>imageRegion({type:'rectangle',x:.9,y:0,width:.3,height:.1}),/REGION_INVALID/);
  assert.throws(()=>imageStyle({threshold:6}),/UNSUPPORTED/);assert.throws(()=>imageStyle({color:'javascript:x'}),/STYLE_INVALID/);
  assert.throws(()=>imageStyle({constructor:3}),/UNSUPPORTED/);
});
test('Shiny button authorizes only local UI operations and revokes its own grant on shutdown',async t=>{
  const f=fixture(t),requested=[],approved=[],revoked=[];
  Object.assign(f.service.compute,{
    requireOperation(){throw Error('SCIENCE_COMPUTE_OPERATION_NOT_AUTHORIZED:port_forward');},
    requestGrant(scope,terms){validate(schemas['compute-grant'],terms);requested.push({scope,terms});return {id:'request'};},
    approveGrant(scope,id,actor){approved.push({scope,id,actor});return {id:'ui-grant'};},
    async revokeGrant(scope,id,actor){revoked.push({scope,id,actor});}
  });
  await assert.rejects(()=>f.images.openShiny(f.scope,f.image.id,{actor:'agent',source:'AUTHENTICATED_BROWSER'}),/USER_ACTION_REQUIRED/);
  assert.equal(requested.length,0);
  await f.images.openShiny(f.scope,f.image.id,{actor:'user',identity:'button',source:'AUTHENTICATED_BROWSER'});
  assert.deepEqual(requested[0].terms.operations,['connect','probe','port_forward']);
  assert.deepEqual(requested[0].terms.input_ids,[]);assert.deepEqual(requested[0].terms.network_destinations,[]);
  assert.equal(requested[0].terms.backend_id,'compute-backend-local');assert.equal(approved[0].actor.identity,'button');
  await f.images.close();assert.equal(revoked[0].id,'ui-grant');assert.equal(f.images.uiGrants.size,0);
});
test('fixed-table recipe requires declared lineage and finite numeric data, and is immutable',t=>{
  const f=fixture(t),r=f.recipe();assert.equal(r.plotFamily,'line-band');assert.deepEqual(f.images.context(f.scope,f.image.id).rows,[{x:1,y:100,sd:10},{x:2,y:200,sd:0}]);
  assert.throws(()=>f.store.update(r.id,'p',{parameters:{}}),/IMMUTABLE/);
  const other=f.store.artifact(f.scope,{name:'unrelated.csv',bytes:Buffer.from('n,mean,sd\n1,2,0'),mediaType:'text/csv'});
  assert.throws(()=>f.images.register(f.scope,{artifactId:f.image.id,kind:'line-band',data:{artifactId:other.id,x:'n',y:'mean',sd:'sd'}}),/NOT_IN_LINEAGE/);
  assert.throws(()=>f.images.rows(f.scope,{artifactId:other.id,x:'missing',y:'mean'}),/COLUMNS_INVALID/);
});
test('redraw is idempotent, sends native prompt once and rejects annotations from other versions',async t=>{
  const f=fixture(t);f.recipe();const a=f.images.annotate(f.scope,{artifactId:f.image.id,sha256:f.image.sha256,region:{type:'point',x:.5,y:.4},text:'Avoid overlap'});
  const args={artifactId:f.image.id,sha256:f.image.sha256,annotationIds:[a.id],instruction:'Keep fixed counts',idempotencyKey:'canvas-test-key'};
  const first=f.images.redraw(f.scope,args);assert.equal(first.status,'QUEUED');assert.equal(f.images.redraw(f.scope,args).id,first.id);
  await Promise.all([...f.images.pending]);assert.equal(f.prompts.length,1);assert.equal(f.prompts[0].sessionId,'s');assert.match(f.prompts[0].content[0].text,/science_image_redraw_complete/);
  assert.equal(f.store.get(first.id,'p').status,'DISPATCHED');assert.throws(()=>f.images.redraw(f.scope,{...args,instruction:'changed'}),/KEY_CONFLICT/);
  const second=f.store.artifact(f.scope,{name:'different.png',mediaType:'image/png',bytes:Buffer.from('another')});
  assert.throws(()=>f.images.redraw(f.scope,{...args,artifactId:second.id,sha256:second.sha256,idempotencyKey:'other-key'}),/ANNOTATION_VERSION_MISMATCH/);
});
test('native dispatch failure is retained without replay or a fabricated completed image',async t=>{
  const f=fixture(t);f.service.ctx.sessionController.prompt=async()=>{throw Error('NATIVE_UNAVAILABLE');};
  const r=f.images.redraw(f.scope,{artifactId:f.image.id,sha256:f.image.sha256,annotationIds:[],instruction:'Move legend',idempotencyKey:'failure-key'});
  await Promise.all([...f.images.pending]);assert.equal(f.store.get(r.id,'p').status,'DISPATCH_FAILED');assert.deepEqual(f.store.get(r.id,'p').outputs,[]);
});
test('completion requires a new verified managed image with original image/data inputs and backend',async t=>{
  const f=fixture(t);f.recipe();const r=f.images.redraw(f.scope,{artifactId:f.image.id,sha256:f.image.sha256,annotationIds:[],instruction:'Style',idempotencyKey:'finish-key'});await Promise.all([...f.images.pending]);
  const next=f.store.artifact(f.scope,{name:'new.png',mediaType:'image/png',bytes:Buffer.from('next'),inputs:[f.image.id,f.data.id]});
  assert.throws(()=>f.images.complete(f.scope,{requestId:r.id,artifactId:next.id}),/VERIFIED_COMPUTE_REQUIRED/);
  const context=f.store.artifactContext.bind(f.store);f.store.artifactContext=(...args)=>({...context(...args),generatingCompute:{status:'COMPLETED',collectionStatus:'VERIFIED',backendId:'pi',jobId:'job',codeId:'code',codeHash:'hash'}});
  const result=f.images.complete(f.scope,{requestId:r.id,artifactId:next.id});assert.equal(result.status,'COMPLETED');assert.deepEqual(result.outputs,[next.id]);
  assert.equal(f.images.context(f.scope,next.id).requests[0].id,r.id);
  assert.throws(()=>f.images.complete({...f.scope,session:'foreign'},{requestId:r.id,artifactId:next.id}),/SESSION_MISMATCH/);
});
async function request(handler,{method='GET',path='',body,origin}={}){
  const req={method,url:'/science/canvas'+path,headers:{host:'local',...(origin?{origin}:{} )},async *[Symbol.asyncIterator](){if(body)yield Buffer.from(JSON.stringify(body));}};
  const res={headers:{},status:200,setHeader(k,v){this.headers[k]=v;},writeHead(s,h){this.status=s;Object.assign(this.headers,h);return this;},end(v){this.body=v;return this;}};
  await handler(req,res);return res;
}
test('canvas HTTP keeps reads inert, enforces CSRF/hash/project and starts Shiny only on button action',async t=>{
  const f=fixture(t),handler=imageCanvasHandler({...f.service.ctx,connection:{authorizeIndex:()=>true,requestRejection:req=>req.headers.origin==='evil'?'DENIED':undefined}},f.service);
  const q='?session=s&artifact='+f.image.id,page=await request(handler,{path:q});assert.equal(page.status,200);assert.match(page.body,/Shiny 实时修图/);assert.equal(f.shiny,0);assert.equal(f.prompts.length,0);
  const c=JSON.parse((await request(handler,{path:'/context'+q})).body),base={artifactId:f.image.id,sha256:f.image.sha256,csrf:c.csrf};
  assert.equal((await request(handler,{method:'POST',path:'/action'+q,body:{...base,action:'shiny',csrf:'bad'}})).status,403);
  assert.equal((await request(handler,{method:'POST',path:'/action'+q,body:{...base,action:'shiny',sha256:'bad'}})).status,409);
  assert.equal((await request(handler,{method:'POST',path:'/action'+q,body:{...base,action:'shiny'},origin:'evil'})).status,403);
  assert.equal(f.shiny,0);
  const result=await request(handler,{method:'POST',path:'/action'+q,body:{...base,action:'shiny'}});assert.equal(result.status,200);assert.equal(f.shiny,1);
  assert.equal((await request(handler,{path:'/context?session=s&artifact=foreign'})).status,404);
});
test('Shiny instances are deduplicated per image and do not start on construction',async t=>{
  const f=fixture(t),shiny=new ShinyService(f.service);let calls=0;
  shiny.start=async(scope,id)=>{calls++;await new Promise(resolve=>setImmediate(resolve));return {url:'/image/'+id,status:'RUNNING'};};
  assert.equal(calls,0);const [a,b]=await Promise.all([shiny.openImage(f.scope,f.image.id),shiny.openImage(f.scope,f.image.id)]);assert.equal(calls,1);assert.equal(a.url,b.url);
});
