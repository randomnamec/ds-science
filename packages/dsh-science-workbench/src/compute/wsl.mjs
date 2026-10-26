import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { windows, nativeEnvironment } from '../platform.mjs';
import { resourcePath } from '../executor.mjs';
import { fail } from '../store.mjs';
import { rpcJSON } from './transport.mjs';
import { SSHBackend } from './ssh.mjs';

export const wslExecutable=()=>join(process.env.SystemRoot??'C:\\Windows','System32','wsl.exe');
export function wslArgv(distribution,user){
  if(typeof distribution!=='string'||!distribution||distribution.length>120||! /^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(distribution))fail('SCIENCE_WSL_DISTRIBUTION_INVALID');
  if(user!==undefined&&(!/^[a-z_][a-z0-9_-]{0,31}$/.test(user)||user==='root'))fail('SCIENCE_WSL_ORDINARY_USER_REQUIRED');
  return ['--distribution',distribution,...user?['--user',user]:[]];
}
const files=['workers/wsl_bridge.py','workers/workspace_bridge.py','workers/compute/runner.py','workers/python_defaults.py','workers/software_probe.py','workers/software_probe.R','shiny/app.R','src/workspace/theme.css','src/workspace/studio-theme.css','src/workspace/theme.js'];
// Only packaged bootstrap code is executed. Payloads travel over stdin, never
// command-line interpolation, shared /mnt/c state, or a listening TCP service.
const bootstrap=`import base64,json,sys; p=json.loads(sys.stdin.buffer.readline(48*1048576)); ns={'__name__':'science_wsl_bootstrap'}; exec(compile(base64.b64decode(p['bootstrap']),'science_wsl_bootstrap.py','exec'),ns); ns['bootstrap'](p)`;
export class WSLBackend extends SSHBackend {
  constructor(config,{key,call=rpcJSON,spawnProcess=spawn}={}){
    super(config,{request:request=>this.request(request)});
    this.key=key;this.call=call;this.spawnProcess=spawnProcess;this.ready=null;this.anchor=null;
    this.args=wslArgv(config.distribution,config.wsl_user);
  }
  async prepare(){
    if(!this.ready)this.ready=this.install().catch(error=>{this.ready=null;throw error;});
    return this.ready;
  }
  async install(){
    if(!windows)fail('SCIENCE_WSL_WINDOWS_REQUIRED');
    const bundle=Object.fromEntries(files.map(path=>[path,readFileSync(resourcePath(path)).toString('base64')]));
    const digest=createHash('sha256').update(JSON.stringify(bundle)).digest('hex');
    const info=await this.call(wslExecutable(),[...this.args,'--exec','/usr/bin/python3','-I','-c',bootstrap],
      {bootstrap:bundle['workers/wsl_bridge.py'],files:bundle,bundle_hash:digest,backend_id:this.config.id,key:this.key.toString('hex'),
       executables:this.config.executables??['/usr/bin/python3','/usr/bin/Rscript'],runtime_roots:this.config.runtime_roots??[]},
      {timeoutMs:60000,maxBytes:1024*1024});
    if(info.protocol!=='science-wsl/1'||info.release!=='24.04'||info.uid===0||!info.worker?.startsWith('/')||!info.workspace?.startsWith('/'))fail('SCIENCE_WSL_BOOTSTRAP_INVALID');
    this.info=info;return info;
  }
  argv(mode,...args){return [...this.args,'--exec','/usr/bin/python3','-I',this.info.worker,mode,this.info.policy,...args];}
  keepAlive(){
    if(this.anchor)return;
    const child=this.spawnProcess(wslExecutable(),this.argv('anchor'),{env:nativeEnvironment(),windowsHide:true,detached:true,stdio:'ignore'});
    this.anchor=child;child.on('error',()=>{if(this.anchor===child)this.anchor=null;});child.on('exit',()=>{if(this.anchor===child)this.anchor=null;});child.unref();
  }
  async request(request){
    await this.prepare();this.keepAlive();
    return this.call(wslExecutable(),this.argv('rpc'),request,{timeoutMs:30000,maxBytes:48*1024*1024});
  }
  async software(request){return this.request({action:'software',request});}
  async file(request){return this.request({action:'file',request});}
  async workspace(project){const value=await this.request({action:'workspace',project});return value.root;}
  async terminal(project,path=''){
    const root=await this.workspace(project),value=await this.file({action:'list',root,path,offset:0});
    if(!value.entries)fail('WORKSPACE_NOT_A_DIRECTORY');
    return [wslExecutable(),...this.args,'--cd',root+(path?'/'+path:''),'--exec','/bin/bash','-l'];
  }
  async environment(language,packages,options={}){return this.request({action:'environment',language,packages,...options.executable?{executable:options.executable}:{},overrides:options.env??{}});}
  async openUI({secret,executable,environment,onControl}){
    await this.prepare();this.keepAlive();
    const child=this.spawnProcess(wslExecutable(),this.argv('ui'),{env:nativeEnvironment(),windowsHide:true,stdio:['pipe','pipe','pipe']});
    let buffer='',stderr='',settled=false,resolveStarted,rejectStarted;
    const started=new Promise((accept,reject)=>{resolveStarted=accept;rejectStarted=reject;});
    const timer=setTimeout(()=>{rejectStarted(Error('SCIENCE_WSL_SHINY_START_TIMEOUT'));child.stdin.end();},30000);
    child.stderr.on('data',data=>{stderr=(stderr+data.toString('utf8')).slice(-4000);});
    child.stdout.setEncoding('utf8');
    child.stdout.on('data',data=>{
      buffer+=data;if(Buffer.byteLength(buffer)>2*1024*1024){child.stdin.end();rejectStarted(Error('SCIENCE_WSL_UI_PROTOCOL_LIMIT'));return;}
      let end;while((end=buffer.indexOf('\n'))>=0){const line=buffer.slice(0,end);buffer=buffer.slice(end+1);let message;
        try{message=JSON.parse(line);}catch{child.stdin.end();rejectStarted(Error('SCIENCE_WSL_UI_PROTOCOL_INVALID'));return;}
        if(message.type==='started'&&Number.isInteger(message.port)&&message.port>0&&message.port<65536){settled=true;clearTimeout(timer);resolveStarted(message.port);}
        else if(message.type==='control'&&Number.isSafeInteger(message.id)){
          Promise.resolve().then(()=>onControl(message.path,message.body)).then(value=>{
            if(child.stdin.writable)child.stdin.write(JSON.stringify({id:message.id,value})+'\n');
          },error=>{if(child.stdin.writable)child.stdin.write(JSON.stringify({id:message.id,error:String(error.message).slice(0,200)})+'\n');});
        }else if(message.error){rejectStarted(Error(message.error));child.stdin.end();}
      }
    });
    child.stdin.on('error',()=>{});
    const done=new Promise(accept=>{child.once('error',error=>{clearTimeout(timer);rejectStarted(error);accept({exitCode:null});});child.once('close',code=>{clearTimeout(timer);if(!settled)rejectStarted(Error('SCIENCE_WSL_SHINY_UNAVAILABLE:'+stderr));accept({exitCode:code});});});
    const handle={done,terminate:()=>child.stdin.end(),collected:{stderr:{readFrom:()=>({text:stderr})}}};
    child.stdin.write(JSON.stringify({secret,executable,environment})+'\n');
    try{return {handle,port:await started};}catch(error){child.stdin.end();await done;throw error;}
  }
  // The detached anchor owns its Linux lifetime and exits after jobs finish.
  // Closing the Windows UI must not kill an admitted scientific job.
  close(){this.anchor?.unref();}
}
