import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,readFileSync,writeFileSync,existsSync,statSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Readable} from 'node:stream';
import {importSSHConfig,createSSHConfiguration,deploySSHRunner} from '../../packages/dsh-science-workbench/src/compute/ssh-setup.mjs';
import {sshConnectionArgv,rpcJSON} from '../../packages/dsh-science-workbench/src/compute/transport.mjs';
import {render,apply} from '../../packages/dsh-science-workbench/src/ui.mjs';
import {fixture,user,MockBackend} from './compute-fixture.mjs';

function config(text){
  const home=realpathSync(mkdtempSync(join(tmpdir(),'science-ssh-')));mkdirSync(join(home,'.ssh'),{mode:0o700});
  const configPath=join(home,'.ssh','config');writeFileSync(configPath,text);return {home,configPath};
}
test('imports exact SSH alias, includes, first-value semantics and key references without opening keys',()=>{
  const opts=config('Include "hosts *.conf"\nHost PI\n HostName ignored.example\nHost *\n User fallback\n StrictHostKeyChecking no\nHost elsewhere\n ProxyCommand sh -c bad\n');
  writeFileSync(join(opts.home,'.ssh','hosts 1.conf'),'Host PI\n HostName server.example\n User scientist\n IdentityFile "~/.ssh/nonexistent key"\n IdentitiesOnly yes\n Port 2222\n');
  const value=importSSHConfig('PI',opts);assert.deepEqual(value.aliases,['PI']);
  assert.match(value.text,/"server.example"/);assert.doesNotMatch(value.text,/ignored|fallback|ProxyCommand|elsewhere/);
  assert.ok(value.text.includes(join(opts.home,'.ssh','nonexistent key')));assert.match(value.text,/StrictHostKeyChecking yes/);
  assert.equal(existsSync(join(opts.home,'.ssh','nonexistent key')),false);
});
test('never evaluates Match exec, ProxyCommand, unsupported directives or Include cycles',()=>{
  for(const line of ['Match exec "touch marker"','ProxyCommand touch marker','LocalCommand touch marker','Hostname x\n KnownHostsCommand touch marker']){
    const opts=config('Host PI\n '+line+'\n');assert.throws(()=>importSSHConfig('PI',opts),/MATCH|DENIED/);assert.equal(existsSync(join(opts.home,'marker')),false);
  }
  const opts=config('Include config\n');assert.throws(()=>importSSHConfig('PI',opts),/INCLUDE_LIMIT/);
  assert.throws(()=>importSSHConfig('PI;touch'),/ALIAS_INVALID/);
});
test('captures ProxyJump aliases and denies cyclic jump chains',()=>{
  const opts=config('Host PI\n HostName server\n ProxyJump jump\nHost jump\n HostName gateway\n IdentityFile ~/.ssh/jump\n');
  assert.deepEqual(importSSHConfig('PI',opts).aliases,['jump','PI']);
  writeFileSync(opts.configPath,'Host PI\n ProxyJump jump\nHost jump\n ProxyJump PI\n');assert.throws(()=>importSSHConfig('PI',opts),/CYCLE/);
});
test('setup requires trusted user; transport pins snapshot and refuses changed config',()=>{
  const opts=config('Host PI\n HostName server.example\n');const args={...opts,alias:'PI',backendId:'compute-backend-test',directory:join(opts.home,'control')};
  assert.throws(()=>createSSHConfiguration(args,{actor:'agent'}),/REAL_USER/);assert.equal(existsSync(args.directory),false);
  const conf=createSSHConfiguration(args,user);assert.equal(statSync(conf.config_path).mode&0o777,0o600);assert.equal(statSync(conf.permit_key_path).size,32);
  const argv=sshConnectionArgv(conf);for(const opt of ['StrictHostKeyChecking=yes','BatchMode=yes','ClearAllForwardings=yes','ControlPath=none','ForwardAgent=no'])assert.ok(argv.includes(opt));
  writeFileSync(conf.config_path,'Host PI\n HostName changed\n');assert.throws(()=>sshConnectionArgv(conf),/CONFIG_CHANGED/);
});
test('deployment sends packaged files and a distinct permit key via stdin, validates response',async()=>{
  const opts=config('Host PI\n HostName server\n'),conf={id:'compute-backend-test',...createSSHConfiguration({...opts,alias:'PI',backendId:'compute-backend-test',directory:join(opts.home,'control')},user)};
  let calls=0;const call=async(exe,argv,payload,options)=>{calls++;assert.equal(exe.endsWith('ssh')||exe.endsWith('ssh.exe'),true);assert.equal(argv.at(-2),'PI');assert.ok(argv.at(-1).includes('python3'));assert.ok(!argv.join(' ').includes(payload.key));assert.equal(payload.key.length,64);assert.ok(payload.files['workers/compute/runner.py']);assert.equal(options.env.HOME,opts.home);return {protocol:'science-ssh-setup/1',backend_id:conf.id,bundle_hash:payload.bundle_hash,runner_path:'/private/runner.py',policy_path:'/private/policy.json'};};
  await assert.rejects(deploySSHRunner(conf,{actor:'agent'},{call}),/REAL_USER/);assert.equal(calls,0);
  assert.equal((await deploySSHRunner(conf,user,{call})).runner_path,'/private/runner.py');
  await assert.rejects(deploySSHRunner(conf,user,{call:async()=>({})}),/RESPONSE_INVALID/);
});
test('setup failures are recorded; retry reuses backend and key; grants remain probe only',async()=>{
  const f=fixture(),opts=config('Host PI\n HostName server\n');try{
    const request=f.compute.requestBackend(f.scope,{type:'ssh',name:'PI',alias:'pi-ssh'});assert.match(request.workbench,/#compute-backend-request-/);
    await assert.rejects(f.compute.setupSSH(f.scope,request.id,{alias:'PI'},{actor:'agent'}),/REAL_USER/);
    assert.equal(f.store.all('COMPUTE_CONFIGURATION','compute-backend').length,1);
    const deployment={call:async()=>{throw Error('Permission denied (publickey)');}};
    await assert.rejects(f.compute.setupSSH(f.scope,request.id,{alias:'PI'},user,{configuration:opts,deployment}),/publickey/);
    const backend=f.store.all('COMPUTE_CONFIGURATION','compute-backend').at(-1),key=readFileSync(backend.permit_key_path,'hex');
    assert.equal(f.store.all(f.scope.project,'compute-backend-setup').at(-1).status,'FAILED');
    const probe=f.compute.probe.bind(f.compute);f.compute.probe=async(scope,id)=>{f.compute.adapters.set(id,new MockBackend());return probe(scope,id);};
    deployment.call=async(exe,argv,p)=>({protocol:'science-ssh-setup/1',backend_id:p.backend_id,bundle_hash:p.bundle_hash,runner_path:'/safe/runner.py',policy_path:'/safe/policy.json'});
    const ready=await f.compute.setupSSH(f.scope,request.id,{alias:'PI'},user,{configuration:opts,deployment});assert.equal(ready.status,'READY');assert.equal(ready.backendId,backend.id);
    assert.equal(readFileSync(backend.permit_key_path,'hex'),key);assert.equal(f.store.all('COMPUTE_CONFIGURATION','compute-backend').length,2);
    assert.deepEqual(f.compute.grants(f.scope,backend.id)[0].terms.operations,['connect','probe']);assert.throws(()=>f.compute.requireOperation(f.scope,backend.id,'execute'),/NOT_AUTHORIZED/);
    await assert.rejects(f.compute.setupSSH({...f.scope,project:'other'},request.id,{alias:'PI'},user),/NOT_FOUND/);
    const html=render(f.scope,f.store.list(f.scope.project), 'csrf','nonce',{backends:f.compute.list()});assert.match(html,/SSH 已接入/);assert.match(html,/接入 SSH 服务器/);assert.match(html,/CONFIGURED/);assert.doesNotMatch(html,/AWAITING_USER_CONFIGURATION/);
    for(const [,pattern] of html.matchAll(/pattern="([^"]+)"/g))assert.ok(new RegExp('^(?:'+pattern+')$','v').test('PI'));
  }finally{await f.close();}
});
test('SSH errors preserve auth/host-key diagnostics instead of a JSON parse error',async()=>{
  await assert.rejects(rpcJSON(process.execPath,['-e','process.stderr.write("Host key verification failed");process.exit(255)'],{}),/RPC_EXIT:255:Host key verification failed/);
  await assert.rejects(rpcJSON(process.execPath,['-e','console.log(JSON.stringify({error:"RUNNER_FAILURE"}));process.exit(1)'],{}),/RUNNER_FAILURE/);
});
test('Science SSH setup forms require host authentication, same origin and valid CSRF',async()=>{
  const f=fixture(),routes=new Map(),disposers=[],calls=[];
  f.service.scope=()=>f.scope;f.service.kernelStatus=(scope,language)=>({language,status:'IDLE',owner:'agent'});
  f.compute.setupSSH=async(...args)=>{calls.push(args);return {status:'READY'};};
  const ctx={scienceWorkbench:f.service,sessions:{get:()=>true},effect:fn=>disposers.push(fn()),
    webServer:{register(route){routes.set(route.path,route.handler);return ()=>routes.delete(route.path);}},
    connection:{authorizeIndex(req,res){if(req.headers['x-auth']==='owned')return true;res.writeHead(401).end();return false;}}};
  apply(ctx);
  const request=async(method,body='',headers={})=>{
    const req=Readable.from([Buffer.from(body)]);Object.assign(req,{method,url:'/science?session=s',headers:{host:'localhost',origin:'http://localhost','x-auth':'owned',...headers}});
    const response={status:200,headers:{},setHeader(k,v){this.headers[k]=v;},writeHead(status,headers){this.status=status;Object.assign(this.headers,headers);return this;},end(body){this.body=String(body??'');}};
    await routes.get('/science')(req,response);return response;
  };
  try{
    const page=await request('GET'),csrf=page.body.match(/name="csrf" value="([^"]+)"/)[1];
    const body=new URLSearchParams({action:'compute-ssh-add',alias:'PI',csrf}).toString();
    for(const [headers,token] of [[{'x-auth':'wrong'},csrf],[{origin:'https://evil.example'},csrf],[{},'bad']]){
      const response=await request('POST',body.replace(csrf,token),headers);assert.equal(response.status,headers['x-auth']==='wrong'?401:token==='bad'?403:400);assert.equal(calls.length,0);assert.equal(f.store.all(f.scope.project,'compute-backend-request').length,0);
    }
    assert.equal((await request('POST',body)).status,303);assert.equal(calls.length,1);assert.equal(calls[0][0].project,f.scope.project);assert.deepEqual(calls[0][2],{alias:'PI'});assert.equal(calls[0][3].source,'AUTHENTICATED_BROWSER');
  }finally{for(const dispose of disposers.reverse())await dispose?.();await f.close();}
});
