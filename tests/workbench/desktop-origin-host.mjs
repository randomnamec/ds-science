// Isolated integration: official Desktop forwarder and native DSH trust fence.
// Authentication ownership and native installation are credential-free fixtures.
import assert from 'node:assert/strict';
import {createServer,request as httpRequest} from 'node:http';
import {createRequire} from 'node:module';
import {mkdtempSync,realpathSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import {Store} from '../../packages/dsh-science-workbench/src/store.mjs';
import {ClassroomService} from '../../packages/dsh-science-workbench/src/classroom/service.mjs';
import {PluginUpdater,PACKAGE} from '../../packages/dsh-science-workbench/src/updates/service.mjs';
import {workspaceHandler} from '../../packages/dsh-science-workbench/src/workspace/http.mjs';

if(!process.env.SCIENCE_DESKTOP_SOURCE||!process.env.SCIENCE_CONNECTION_MODULE_ROOT)throw Error('Set SCIENCE_DESKTOP_SOURCE to an official DSH checkout and SCIENCE_CONNECTION_MODULE_ROOT to an isolated installation of @deepseek-ai/dsh-client-connection@0.2.0-rc.2 (Node >=24).');
const desktop=resolve(process.env.SCIENCE_DESKTOP_SOURCE),require=createRequire(join(resolve(process.env.SCIENCE_CONNECTION_MODULE_ROOT),'package.json'));
const nativeVersion=require('@deepseek-ai/dsh-client-connection/package.json').version;
assert.equal(nativeVersion,'0.2.0-rc.2');
const {HostConnectionService}=await import(pathToFileURL(require.resolve('@deepseek-ai/dsh-client-connection')));
const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')));
const {forwardWebRequest}=await import(pathToFileURL(join(desktop,'apps/desktop/src/web-document.ts')));
const dir=mkdtempSync(join(realpathSync(tmpdir()),'science-desktop-native-')),store=new Store(dir),context=new Context(),cookie='science-test=owned';
const scope={project:'desktop-native',session:'student',root:dir},seen=[],installs=[];
context.provide('webServer',{host:'127.0.0.1',protocol:'http:'});
const authenticated=req=>req.headers.cookie===cookie;
const native=new HostConnectionService(context,[],{isAuthenticated:authenticated,authorizeIndex(req,res){if(authenticated(req))return true;res.writeHead(401).end();return false;}});
const ctx={connection:native,sessions:{get:()=>true},profileContext:{dir},pluginManager:{async installBundle(spec){installs.push(spec);return {application:'restart-required',bundle:PACKAGE,packageResult:{exitCode:0}};}}};
const service={store,scope:()=>scope},classroom=new ClassroomService(ctx,service),updater=new PluginUpdater(ctx,{version:'0.10.0-dev.11',revision:'a'.repeat(40),discover:async()=>({version:'0.10.0-dev.12',revision:'b'.repeat(40)})});
updater.receiptFile=null;
const handler=workspaceHandler(ctx,service,null,new Map(),classroom,updater),checks=[];
const server=createServer((req,res)=>{seen.push({method:req.method,origin:req.headers.origin,host:req.headers.host,authenticated:authenticated(req)});void handler(req,res);});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const base='http://127.0.0.1:'+server.address().port;
const rawPost=(path,body,headers)=>new Promise((resolve,reject)=>{
  const req=httpRequest(base+'/science/workspace/'+path,{method:'POST',headers},res=>{
    const chunks=[];res.on('data',chunk=>chunks.push(chunk));res.on('error',reject);
    res.on('end',()=>resolve(new Response(Buffer.concat(chunks),{status:res.statusCode})));
  });req.on('error',reject);req.end(JSON.stringify(body));
});
const forwarded=(path,body)=>forwardWebRequest(new Request('dsh-app://app/science/workspace/'+path,{method:body?'POST':'GET',headers:{origin:'dsh-app://app','content-type':'application/json'},body:body&&JSON.stringify(body)}),base,cookie);
try {
  const boot=await (await forwarded('updates?check=1')).json(),updateBody={action:'update',revision:boot.latest.revision,csrf:boot.csrf};
  const update=await forwarded('updates',updateBody);assert.equal(update.status,202,await update.text());await updater.installing;
  assert.equal(installs.length,1);assert.ok(installs[0].endsWith('#'+boot.latest.revision));assert.equal(updater.snapshot().status,'RESTART_REQUIRED');
  assert.equal(seen.at(-1).origin,undefined);assert.equal(seen.at(-1).authenticated,true);
  checks.push('official Desktop forwarding removes Origin; native DSH fence admits one pinned update');

  const page=await forwarded('classroom?session=student&lesson=rnaseq&language=zh');assert.equal(page.status,200);
  const html=await page.text(),csrf=JSON.parse(html.match(/<script[^>]*id="classroom-data"[^>]*>(.*?)<\/script>/s)[1]).csrf;
  const startBody={action:'start',lessonId:'rnaseq',csrf},start=await forwarded('classroom-api?session=student',startBody);
  assert.equal(start.status,200);const course=(await start.json()).course;assert.ok(course.id);assert.equal(course.step,0);
  const again=await forwarded('classroom-api?session=student',startBody);assert.equal((await again.json()).course.id,course.id);
  const navigate=await forwarded('classroom-api?session=student',{...startBody,action:'navigate',step:1});assert.equal(navigate.status,200);
  assert.equal(classroom.state(scope,'rnaseq').course.step,1);
  checks.push('official Desktop Start lesson succeeds, deduplicates and persists progress');

  const count=seen.length,foreign=await forwardWebRequest(new Request('dsh-app://app/science/workspace/updates',{headers:{origin:'https://evil.example'}}),base,cookie);
  assert.equal(foreign.status,403);assert.equal(seen.length,count);
  checks.push('Desktop shell refuses a foreign renderer origin before forwarding');

  for(const [path,body] of [['updates',updateBody],['classroom-api?session=student',startBody]]) {
    for(const headers of [
      {origin:'https://evil.example'}, {origin:'null'}, {origin:'not a URL'}, {origin:'file://'+new URL(base).host},
      {'sec-fetch-site':'cross-site'}, {host:'evil.example'}, {origin:'https://evil.example','x-forwarded-host':'evil.example'},
    ]) {
      const response=await rawPost(path,body,{cookie,'content-type':'application/json',...headers});
      if(headers.host)assert.equal(seen.at(-1).host,headers.host);
      assert.equal(response.status,403,JSON.stringify(headers));assert.equal((await response.json()).error,'SCIENCE_ORIGIN_DENIED');
    }
    const badCSRF=await forwarded(path,{...body,csrf:'invalid'});assert.equal(badCSRF.status,403);assert.equal((await badCSRF.json()).error,'SCIENCE_CSRF_DENIED');
    const anonymous=await fetch(base+'/science/workspace/'+path,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});assert.equal(anonymous.status,401);
  }
  assert.equal(installs.length,1);assert.equal(classroom.state(scope,'rnaseq').course.step,1);
  checks.push('both actions reject hostile/opaque/malformed origins, cross-site metadata, rebinding Host, forged forwarding headers, bad CSRF and missing authentication');

  const browser=await fetch(base+'/science/workspace/classroom-api?session=student',{method:'POST',headers:{cookie,origin:base,'content-type':'application/json'},body:JSON.stringify({...startBody,action:'navigate',step:2})});
  assert.equal(browser.status,200);assert.equal(classroom.state(scope,'rnaseq').course.step,2);
  checks.push('ordinary same-origin browser requests remain supported');
  console.log(JSON.stringify({status:'PASS',nativeVersion,desktopSourceCommit:execFileSync('git',['rev-parse','HEAD'],{cwd:desktop,encoding:'utf8'}).trim(),checks,nativeInstallFixtureCalls:installs.length,modelCalls:0},null,2));
} finally {
  updater.close();await classroom.close();await new Promise(resolve=>server.close(resolve));native.operator.dispose();store.close();rmSync(dir,{recursive:true,force:true});
}
