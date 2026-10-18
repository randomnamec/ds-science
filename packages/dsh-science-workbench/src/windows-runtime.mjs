import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { windows, nativeEnvironment } from './platform.mjs';
import { fail, now } from './store.mjs';
import { wslArgv, wslExecutable } from './compute/wsl.mjs';
import { trustedUser } from './compute/policy.mjs';

export function parseDistributions(value){
  // wsl.exe emits UTF-16LE even when the parent console uses UTF-8.
  const text=Buffer.isBuffer(value)?value.toString(value.includes(0)?'utf16le':'utf8'):value;
  return text.replace(/^\uFEFF/,'').split(/\r?\n/).map(s=>s.trim()).filter(Boolean).filter(s=>/^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$/.test(s));
}
export class WindowsRuntime {
  constructor(service,{spawnProcess=spawn}={}){
    this.service=service;this.spawnProcess=spawnProcess;this.settingUp=new Map();this.startupErrors=new Map();
    if(windows&&process.env.SCIENCE_WINDOWS_RUNTIME==='WSL2')this.startupBackend=this.register(process.env.SCIENCE_WSL_DISTRIBUTION??'Ubuntu-24.04',process.env.SCIENCE_WSL_USER||undefined);
  }
  defaultBackend(scope){return this.service.store.all(scope.project,'windows-runtime').findLast(s=>s.status==='READY')?.backendId??this.startupBackend??'compute-backend-local';}
  async initialize(scope){
    if(!this.startupBackend||this.service.store.all(scope.project,'windows-runtime').some(s=>s.status==='READY'))return;
    const backend=this.service.compute.backend(this.startupBackend);
    if(this.startupErrors.has(scope.project))return;
    try{await this.select(scope,{mode:'wsl2',distribution:backend.distribution,user:backend.wsl_user},{actor:'user',identity:'windows-launcher',source:'TRUSTED_CONFIGURATION'});}
    catch(error){this.startupErrors.set(scope.project,String(error.message));}
  }
  info(scope){
    const id=this.defaultBackend(scope),backend=this.service.compute.backend(id);
    return {available:windows,mode:backend.type==='wsl'?'wsl2':'native',backendId:id,distribution:backend.distribution??null,user:backend.wsl_user??'',
      label:backend.type==='wsl'?`WSL2 · ${backend.distribution}`:windows?'Windows 原生':'本机',supported:'Ubuntu 24.04 LTS',error:this.startupErrors.get(scope.project)??null};
  }
  async discover(){
    if(!windows)return {available:false,distributions:[]};
    return new Promise(accept=>{
      const child=this.spawnProcess(wslExecutable(),['--list','--quiet'],{env:nativeEnvironment(),windowsHide:true,stdio:['ignore','pipe','pipe']});
      let size=0;const chunks=[];let ended=false;
      const finish=value=>{if(ended)return;ended=true;clearTimeout(timer);accept(value);};
      const timer=setTimeout(()=>{child.kill();finish({available:false,distributions:[],error:'SCIENCE_WSL_DISCOVERY_TIMEOUT'});},15000);
      child.stderr.resume();
      child.stdout.on('data',b=>{size+=b.length;if(size<=65536)chunks.push(b);else{child.kill();finish({available:false,distributions:[],error:'SCIENCE_WSL_DISCOVERY_LIMIT'});}});
      child.on('error',()=>finish({available:false,distributions:[],error:'SCIENCE_WSL_NOT_INSTALLED'}));
      child.on('close',code=>finish({available:code===0,distributions:code===0?parseDistributions(Buffer.concat(chunks)):[],...code?{error:'SCIENCE_WSL_NOT_READY'}:{}}));
    });
  }
  register(distribution,user){
    wslArgv(distribution,user||undefined);
    const id='compute-backend-wsl-'+createHash('sha256').update(JSON.stringify([distribution,user||'DEFAULT'])).digest('hex').slice(0,20);
    const prior=this.service.store.all('COMPUTE_CONFIGURATION','compute-backend').find(b=>b.id===id);
    if(!prior)this.service.store.create('compute-backend',{project:'COMPUTE_CONFIGURATION',session:'TRUSTED_CONFIGURATION'},
      {type:'wsl',name:`WSL2 Ubuntu · ${distribution}`,distribution,...user?{wsl_user:user}:{},paid:false,
       executables:['/usr/bin/python3','/usr/bin/Rscript'],runtime_roots:[],status:'REGISTERED',capabilities:{enforcement:{}},configuredBy:'AUTHENTICATED_BROWSER'},id);
    return id;
  }
  async select(scope,{mode,distribution,user},actor){
    trustedUser(actor);if(!windows)fail('SCIENCE_WSL_WINDOWS_REQUIRED');
    if(!['native','wsl2'].includes(mode))fail('SCIENCE_WINDOWS_RUNTIME_INVALID');
    const pending=this.settingUp.get(scope.project);if(pending)fail('SCIENCE_WINDOWS_RUNTIME_SETUP_IN_PROGRESS');
    const task=this.apply(scope,{mode,distribution,user},actor);this.settingUp.set(scope.project,task);
    try{return await task;}finally{this.settingUp.delete(scope.project);}
  }
  async apply(scope,{mode,distribution,user},actor){
    let id='compute-backend-local';
    if(mode==='wsl2'){
      const installed=await this.discover();if(!installed.available||!installed.distributions.includes(distribution))fail('SCIENCE_WSL_DISTRIBUTION_NOT_INSTALLED');
      id=this.register(distribution,user);
      const adapter=this.service.compute.adapter(id),probe=await adapter.probe();
      const required=['filesystem','network','process_tree','wall_time','cpu','memory','monitoring'];
      const missing=required.filter(k=>probe.capabilities?.enforcement?.[k]!==true);
      if(missing.length)fail('SCIENCE_WSL_SETUP_REQUIRED:'+missing.join(','));
      const root=await adapter.workspace(scope.project);
      this.service.store.update(id,'COMPUTE_CONFIGURATION',{status:'PROBED',capabilities:probe.capabilities,probeAt:now(),probeEvidence:probe},'user');
      this.service.store.create('windows-runtime',scope,{status:'READY',backendId:id,mode,distribution,user:user??'',workspace:root,decidedBy:actor.identity});
    }else this.service.store.create('windows-runtime',scope,{status:'READY',backendId:id,mode,decidedBy:actor.identity});
    // Existing plot specifications and running jobs retain their backend IDs.
    this.startupErrors.delete(scope.project);await this.service.plots?.shiny?.closeSession?.(scope.session);
    return this.info(scope);
  }
  workspace(scope,id=this.defaultBackend(scope)){
    return this.service.store.all(scope.project,'windows-runtime').findLast(s=>s.backendId===id&&s.status==='READY')?.workspace;
  }
}
