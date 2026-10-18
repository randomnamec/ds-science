import test from 'node:test';
import assert from 'node:assert/strict';
import {Readable} from 'node:stream';
import {mkdtempSync,realpathSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Store} from '../../packages/dsh-science-workbench/src/store.mjs';
import {ClassroomService} from '../../packages/dsh-science-workbench/src/classroom/service.mjs';
import {PluginUpdater,PACKAGE} from '../../packages/dsh-science-workbench/src/updates/service.mjs';
import {workspaceHandler,validateCSRF} from '../../packages/dsh-science-workbench/src/workspace/http.mjs';
import {apply} from '../../packages/dsh-science-workbench/src/ui.mjs';

const revision='b'.repeat(40),scope={project:'desktop-course',session:'student',root:'/owned/workspace'};
function fixture(t,{rejection,legacy=false}={}) {
  const dir=mkdtempSync(join(realpathSync(tmpdir()),'science-desktop-origin-')),store=new Store(dir),admitted=[],installs=[];
  const connection={authorizeIndex(req,res){if(req.headers.cookie==='owned')return true;res.writeHead(401).end();return false;}};
  if(!legacy)connection.requestRejection=req=>{admitted.push(req);return rejection;};
  const ctx={connection,sessions:{get:()=>true},profileContext:{dir:'/owned/profile'},pluginManager:{async installBundle(spec){installs.push(spec);return {application:'restart-required',bundle:PACKAGE,packageResult:{exitCode:0}};}}};
  const service={store,scope:()=>scope},classroom=new ClassroomService(ctx,service),tokens=new Map();
  const updater=new PluginUpdater(ctx,{version:'0.10.0-dev.11',revision:'a'.repeat(40),discover:async()=>({version:'0.10.0-dev.12',revision})});
  const handler=workspaceHandler(ctx,service,null,tokens,classroom,updater);
  t.after(async()=>{updater.close();await classroom.close();store.close();rmSync(dir,{recursive:true,force:true});});
  const request=async(path,{method='GET',body,headers={}}={})=>{
    const req=Readable.from(body?[Buffer.from(JSON.stringify(body))]:[]);
    Object.assign(req,{url:'/science/workspace/'+path,method,headers:{host:'127.0.0.1:8000',cookie:'owned',...headers}});
    const res={status:200,on(){return this;},setHeader(){},writeHead(status){this.status=status;return this;},end(value){this.body=value;}};
    await handler(req,res);return {...res,json:()=>JSON.parse(res.body)};
  };
  const update=async headers=>{
    const boot=(await request('updates?check=1')).json();
    return request('updates',{method:'POST',body:{action:'update',revision,csrf:boot.csrf},headers});
  };
  const start=async headers=>{
    await request('classroom?session=student&lesson=rnaseq&language=zh');
    return request('classroom-api?session=student',{method:'POST',body:{action:'start',lessonId:'rnaseq',csrf:tokens.get('student').value},headers});
  };
  return {request,update,start,updater,classroom,tokens,installs,admitted,ctx,service};
}

test('desktop-forwarded update without Origin installs the checked commit once',async t=>{
  const f=fixture(t),result=await f.update();
  assert.equal(result.status,202,JSON.stringify(result.body));await f.updater.installing;
  assert.equal(f.installs.length,1);assert.ok(f.installs[0].endsWith('#'+revision));
  assert.equal(f.updater.snapshot().status,'RESTART_REQUIRED');assert.equal(f.admitted.length,1);
  assert.equal(f.admitted[0].headers.origin,undefined);
});
test('desktop-forwarded Start lesson without Origin saves and reuses the course',async t=>{
  const f=fixture(t),first=await f.start();
  assert.equal(first.status,200,JSON.stringify(first.body));
  const course=first.json().course;assert.ok(course.id);assert.equal(course.step,0);
  assert.equal((await f.start()).json().course.id,course.id);
  assert.equal(f.classroom.state(scope,'rnaseq').course.id,course.id);
  assert.equal(f.installs.length,0);assert.equal(f.admitted.length,2);
});
test('native trust rejection cannot fall back to a matching Origin for either action',async t=>{
  const f=fixture(t,{rejection:403}),headers={origin:'http://127.0.0.1:8000'};
  for(const result of [await f.update(headers),await f.start(headers)]){
    assert.equal(result.status,403);assert.equal(result.json().error,'SCIENCE_ORIGIN_DENIED');
  }
  assert.equal(f.installs.length,0);assert.equal(f.classroom.state(scope,'rnaseq').course,null);
  assert.equal(f.admitted.length,2);
});
test('an unauthenticated desktop request never reaches trust checks or either action',async t=>{
  const f=fixture(t);await f.request('updates?check=1');await f.request('classroom?session=student&lesson=rnaseq');
  for(const path of ['updates','classroom-api?session=student'])assert.equal((await f.request(path,{method:'POST',headers:{cookie:'invalid'},body:{action:'start'}})).status,401);
  assert.equal(f.admitted.length,0);assert.equal(f.installs.length,0);assert.equal(f.classroom.state(scope,'rnaseq').course,null);
});
test('native desktop admission still requires a valid unexpired CSRF token for both actions',async t=>{
  for(const csrf of [undefined,'wrong','expired']){
    const f=fixture(t);await f.request('updates?check=1');await f.request('classroom?session=student&lesson=rnaseq');
    if(csrf==='expired'){f.updater.csrf.created=0;f.tokens.get('student').created=0;}
    for(const [path,body] of [
      ['updates',{action:'update',revision,csrf:csrf==='expired'?f.updater.csrf.value:csrf}],
      ['classroom-api?session=student',{action:'start',lessonId:'rnaseq',csrf:csrf==='expired'?f.tokens.get('student').value:csrf}],
    ]){const result=await f.request(path,{method:'POST',body});assert.equal(result.status,403);assert.equal(result.json().error,'SCIENCE_CSRF_DENIED');}
    assert.equal(f.installs.length,0);assert.equal(f.classroom.state(scope,'rnaseq').course,null);
  }
});
test('legacy hosts retain strict browser-origin validation and never accept an absent Origin',async t=>{
  const f=fixture(t,{legacy:true});
  assert.equal((await f.update()).status,403);assert.equal((await f.start()).status,403);
  assert.equal((await f.start({origin:'http://127.0.0.1:8000'})).status,200);
  assert.equal((await f.update({origin:'http://127.0.0.1:8000'})).status,202);await f.updater.installing;assert.equal(f.installs.length,1);
});
test('legacy opaque, malformed and non-HTTP origins fail with the stable denial code',()=>{
  const token={value:'owned',created:Date.now()};
  for(const origin of ['null','not a URL','file://127.0.0.1:8000','ftp://127.0.0.1:8000'])assert.throws(()=>validateCSRF({headers:{host:'127.0.0.1:8000',origin}},'owned',token),/SCIENCE_ORIGIN_DENIED/);
});
test('Science HTML forms use the same native desktop admission and CSRF policy',async t=>{
  const f=fixture(t),routes=new Map(),disposers=[];let decisions=0;
  Object.assign(f.ctx,{scienceWorkbench:f.service,webServer:{register(route){routes.set(route.path,route);return()=>routes.delete(route.path);}},effect(setup){disposers.push(setup());}});
  f.service.versions={scoped:()=>({software:[],environment:{backend_id:'compute-backend-local'}}),decide:()=>decisions++};
  f.service.compute={backend:id=>({id,type:'local'}),requireOperation(){},versionPolicy:()=>f.service.versions};apply(f.ctx);
  t.after(()=>{for(const dispose of disposers.reverse())dispose?.();});
  const request=async(path,body)=>{
    const req=Readable.from(body?[Buffer.from(body)]:[]);
    Object.assign(req,{url:path,method:body?'POST':'GET',headers:{host:'127.0.0.1:8000',cookie:'owned'}});
    const res={status:200,on(){return this;},setHeader(){},writeHead(status){this.status=status;return this;},end(value){this.body=value;}};
    await routes.get(path.startsWith('/science/workspace/')?'/science/workspace':'/science').handler(req,res);return res;
  };
  const page=await request('/science/workspace/classroom?session=student&lesson=rnaseq');
  const csrf=JSON.parse(page.body.match(/<script[^>]*id="classroom-data"[^>]*>(.*?)<\/script>/s)[1]).csrf;
  const body=new URLSearchParams({action:'version-decide',id:'owned-check',csrf}).toString();
  assert.equal((await request('/science?session=student',body)).status,303);assert.equal(decisions,1);
  f.ctx.connection.requestRejection=()=>403;
  const denied=await request('/science?session=student',body);assert.match(denied.body,/SCIENCE_ORIGIN_DENIED/);assert.equal(decisions,1);
});
