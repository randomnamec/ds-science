import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {Readable} from 'node:stream';
import {PluginUpdater,compareVersions,installedRevision,REPOSITORY,PACKAGE} from '../../packages/dsh-science-workbench/src/updates/service.mjs';
import {workspaceHandler} from '../../packages/dsh-science-workbench/src/workspace/http.mjs';

const old='a'.repeat(40),next='b'.repeat(40);
function fixture({latest={version:'0.10.0-dev.10',revision:next},install,revision=old,version='0.10.0-dev.9'}={}) {
  const calls=[],ctx={profileContext:{dir:'/owned/profile'},pluginManager:{installBundle:async(...args)=>{calls.push(args);return install?install(...args):{application:'restart-required',bundle:PACKAGE,packageResult:{exitCode:0}};}}};
  let now=1700000000000,checks=0;
  const updater=new PluginUpdater(ctx,{version,revision,clock:()=>now,discover:async()=>{checks++;return typeof latest==='function'?latest():latest;}});
  return {updater,calls,checks:()=>checks,advance:ms=>{now+=ms;}};
}

test('version ordering handles numeric previews, stable releases and different cores',()=>{
  for(const [a,b,expected] of [['0.10.0-dev.10','0.10.0-dev.9',1],['1.0.0','1.0.0-rc.2',1],['1.0.0-dev.9','1.0.0-rc.1',-1],['1.0.0-alpha','1.0.0-alpha.1',-1],['0.11.0','0.10.99',1],['1.0.0+one','1.0.0+two',0]])assert.equal(compareVersions(a,b),expected);
  assert.throws(()=>compareVersions('unknown','1.0.0'),/INVALID_VERSION/);
});

test('revision identity is accepted only from this profile dependency and fixed repository',()=>{
  const dir=mkdtempSync(join(tmpdir(),'science-update-profile-'));
  try{
    writeFileSync(join(dir,'package.json'),JSON.stringify({dependencies:{[PACKAGE]:'git+'+REPOSITORY+'#'+old}}));assert.equal(installedRevision({dir}),old);
    writeFileSync(join(dir,'package.json'),JSON.stringify({dependencies:{[PACKAGE]:'git+https://other.example/project.git#'+old}}));assert.equal(installedRevision({dir}),null);
    writeFileSync(join(dir,'package.json'),'broken');assert.equal(installedRevision({dir}),null);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test('checking is read-only, coalesces callers and respects cache freshness',async()=>{
  const f=fixture();const [a,b]=await Promise.all([f.updater.check(),f.updater.check()]);
  assert.equal(a.status,'AVAILABLE');assert.deepEqual(a,b);assert.equal(f.checks(),1);assert.equal(f.calls.length,0);
  await f.updater.check();assert.equal(f.checks(),1);f.advance(3600001);await f.updater.check();assert.equal(f.checks(),2);
});

test('current revision, equal unknown revision and newer installed versions do not install',async()=>{
  for(const options of [{latest:{version:'0.10.0-dev.9',revision:old}},{revision:null,latest:{version:'0.10.0-dev.9',revision:next}},{latest:{version:'0.10.0-dev.8',revision:next}}]){
    const f=fixture(options);const state=await f.updater.check();assert.ok(['CURRENT','AHEAD'].includes(state.status));assert.throws(()=>f.updater.start(next),/UPDATE_TARGET_CHANGED/);assert.equal(f.calls.length,0);
  }
  const f=fixture({latest:{version:'0.10.0-dev.9',revision:next}});assert.equal((await f.updater.check()).status,'AVAILABLE','pinned source installs can detect a commit change within a version');
});

test('explicit update pins the checked commit, runs once and does not claim runtime activation',async()=>{
  let finish;const f=fixture({install:()=>new Promise(resolve=>{finish=resolve;})});await f.updater.check();
  assert.throws(()=>f.updater.start(old),/UPDATE_TARGET_CHANGED/);assert.equal(f.calls.length,0);
  assert.equal(f.updater.start(next).status,'UPDATING');assert.throws(()=>f.updater.start(next),/UPDATE_IN_PROGRESS/);
  const run=f.updater.installing;await new Promise(resolve=>setImmediate(resolve));assert.equal(f.calls.length,1);
  assert.equal(f.calls[0][0],PACKAGE+'@git+'+REPOSITORY+'#'+next);assert.equal(f.calls[0][1].enabled,true);assert.equal(typeof f.calls[0][1].requestId,'string');
  finish({application:'restart-required',bundle:PACKAGE,packageResult:{exitCode:0}});await run;
  assert.equal(f.updater.snapshot().status,'RESTART_REQUIRED');assert.equal(f.updater.snapshot().current.revision,old);
  await f.updater.check({manual:true});assert.equal(f.checks(),1);assert.throws(()=>f.updater.start(next),/UPDATE_TARGET_CHANGED/);
});

test('expired, invalid and unavailable targets are rejected without installation',async()=>{
  const f=fixture();await f.updater.check();f.advance(3600001);assert.throws(()=>f.updater.start(next),/UPDATE_CHECK_EXPIRED/);assert.equal(f.calls.length,0);
  const invalid=fixture({latest:{version:'0.11.0',revision:'https://untrusted.example'}});assert.equal((await invalid.updater.check()).status,'CHECK_FAILED');assert.throws(()=>invalid.updater.start(next),/UPDATE_TARGET_CHANGED/);
  const unavailable=new PluginUpdater({}, {version:'0.10.0-dev.9',revision:null});assert.equal((await unavailable.check()).status,'UNAVAILABLE');assert.throws(()=>unavailable.start(next),/PROFILE_MANAGEMENT_REQUIRED/);
});

test('pending activation survives a UI service reload and ignores receipts after a different install',async()=>{
  const dir=mkdtempSync(join(tmpdir(),'science-update-receipt-')),file=join(dir,'package.json');
  try {
    writeFileSync(file,JSON.stringify({dependencies:{[PACKAGE]:'git+'+REPOSITORY+'#'+old}}));
    const ctx={profileContext:{dir},pluginManager:{async installBundle(spec){writeFileSync(file,JSON.stringify({dependencies:{[PACKAGE]:spec}}));return{application:'restart-required',bundle:PACKAGE,packageResult:{exitCode:0}};}}};
    const discover=async()=>({version:'0.10.0-dev.9',revision:next});
    const first=new PluginUpdater(ctx,{version:'0.10.0-dev.9',discover});await first.check();first.start(next);await first.installing;
    const reloaded=new PluginUpdater(ctx,{version:'0.10.0-dev.9',discover});assert.equal(reloaded.snapshot().status,'RESTART_REQUIRED');assert.equal(reloaded.current.revision,old);
    const receiptPath=join(dir,'.science-plugin-update.json'),receipt=JSON.parse(readFileSync(receiptPath,'utf8'));receipt.pid=0;writeFileSync(receiptPath,JSON.stringify(receipt));
    assert.equal(new PluginUpdater(ctx,{version:'0.10.0-dev.9',discover}).snapshot().status,'IDLE','a new process can inspect the installed source again');
    writeFileSync(file,JSON.stringify({dependencies:{[PACKAGE]:'file:/different-package.tgz'}}));assert.equal(new PluginUpdater(ctx,{version:'0.10.0-dev.9',discover}).snapshot().status,'IDLE');
  }finally {rmSync(dir,{recursive:true,force:true});}
});

test('check errors retry explicitly and native install failures remain failures',async()=>{
  let failed=true;const f=fixture({latest:()=>{if(failed)throw Object.assign(Error('secret diagnostic'),{code:'ENOENT'});return{version:'0.11.0',revision:next};},install:()=>{throw Error('transport diagnostic');}});
  assert.equal((await f.updater.check()).error,'GIT_REQUIRED');assert.equal(f.calls.length,0);failed=false;
  assert.equal((await f.updater.check({manual:true})).status,'AVAILABLE');f.updater.start(next);await f.updater.installing;
  assert.equal(f.updater.snapshot().status,'UPDATE_FAILED');assert.equal(f.updater.installing,null);assert.ok(!JSON.stringify(f.updater.snapshot()).includes('diagnostic'));
  for(const result of [{application:'failed',error:{code:'incompatible-version'},packageResult:{exitCode:1}},{application:'restart-required',bundle:'other-package',packageResult:{exitCode:0}},{application:'applied',bundle:PACKAGE,packageResult:{exitCode:1}}]){
    const g=fixture({install:async()=>result});await g.updater.check();g.updater.start(next);await g.updater.installing;assert.equal(g.updater.snapshot().status,'UPDATE_FAILED');
  }
});

test('native installation failures expose stable actionable codes without diagnostics',async()=>{
  for(const [result,code] of [
    [{application:'failed',packageResult:{exitCode:1,kind:'network'}},'NETWORK_OR_ACCESS'],
    [{application:'failed',packageResult:{exitCode:1,timedOut:true}},'INSTALL_TIMEOUT'],
    [{application:'failed',packageResult:{exitCode:1,kind:'timeout'}},'INSTALL_TIMEOUT'],
    [{application:'failed',error:{code:'incompatible-version'}},'INSTALL_INCOMPATIBLE'],
    [{application:'failed',pendingBuilds:['owned-build']},'BUILD_APPROVAL_REQUIRED'],
    [{application:'failed',error:{code:'private diagnostic with credentials'}},'INSTALL_UNCONFIRMED'],
  ]){
    const f=fixture({install:async()=>result});await f.updater.check();f.updater.start(next);await f.updater.installing;
    assert.equal(f.updater.snapshot().status,'UPDATE_FAILED');assert.equal(f.updater.snapshot().error,code);
  }
});

test('HTTP updating requires authentication, same origin, CSRF and the checked target',async()=>{
  const f=fixture(),ctx={connection:{authorizeIndex(req,res){if(req.headers.authorization==='owned')return true;res.writeHead(401).end();return false;}}};
  const handler=workspaceHandler(ctx,{},null,new Map(),null,f.updater);
  const request=async({method='GET',path='/science/workspace/updates?check=1',body,headers={}}={})=>{
    const req=Readable.from(body?[Buffer.from(JSON.stringify(body))]:[]);Object.assign(req,{url:path,method,headers:{host:'127.0.0.1:8000',authorization:'owned',...headers}});
    const res={status:200,headers:{},setHeader(k,v){this.headers[k]=v;},writeHead(status){this.status=status;return this;},end(value){this.body=value;}};await handler(req,res);return res;
  };
  assert.equal((await request({headers:{authorization:'none'}})).status,401);
  const state=JSON.parse((await request()).body);assert.equal(state.status,'AVAILABLE');assert.equal(f.calls.length,0);
  const body={action:'update',revision:next,csrf:state.csrf};
  assert.equal((await request({method:'POST',body,headers:{origin:'https://other.example'}})).status,403);
  assert.equal((await request({method:'POST',body:{...body,csrf:'wrong'},headers:{origin:'http://127.0.0.1:8000'}})).status,403);
  assert.equal((await request({method:'POST',body:{...body,revision:old},headers:{origin:'http://127.0.0.1:8000'}})).status,409);assert.equal(f.calls.length,0);
  assert.equal((await request({method:'POST',body,headers:{origin:'http://127.0.0.1:8000'}})).status,202);await f.updater.installing;assert.equal(f.calls.length,1);
  assert.equal((await request({method:'PUT'})).status,405);
});
