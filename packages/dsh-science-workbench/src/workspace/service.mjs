import { randomUUID } from 'node:crypto';
import { readFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, posix } from 'node:path';
import { fileURLToPath } from 'node:url';
import { StringDecoder } from 'node:string_decoder';
import { fail } from '../store.mjs';
import { rpcJSON, shellQuote, sshArgv } from '../compute/transport.mjs';
import { ComputeMonitor } from '../compute/monitor.mjs';
import { windows, nullDevice, sshExecutable, terminalArgv, portableRelative, absoluteHostPath, hostRoot } from '../platform.mjs';

const worker = fileURLToPath(new URL('../../workers/workspace_bridge.py', import.meta.url));
const workerCode = readFileSync(worker, 'utf8');
const MAX_PREVIEW = 8 * 1024 * 1024;
const MAX_DOWNLOAD = 32 * 1024 * 1024;
const MEDIA = {'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.gif':'image/gif',
  '.webp':'image/webp','.svg':'image/svg+xml','.pdf':'application/pdf','.csv':'text/csv',
  '.tsv':'text/tab-separated-values','.json':'application/json','.ipynb':'application/x-ipynb+json'};
const integer = (n, min, max) => { if (!Number.isSafeInteger(n) || n < min || n > max) fail('WORKSPACE_INVALID_INTEGER'); return n; };
const text = (value, max=4096) => { if(typeof value!=='string'||value.length>max||/[\0\r\n]/.test(value))fail('WORKSPACE_INVALID_ARGUMENT');return value; };
export function relativePath(value='') {
  text(value);
  if(!portableRelative(value,{empty:true}))fail('WORKSPACE_PATH_OUTSIDE_ROOT');
  return value.split('/').filter(p=>p&&p!=='.').join('/');
}
const publicSource = s => ({id:s.id,name:s.name,type:s.type,root:s.root,terminal:s.terminal!==false});
const sshEnvironment = config => ({HOME:config.home??process.env.HOME,
  ...process.env.SSH_AUTH_SOCK?{SSH_AUTH_SOCK:process.env.SSH_AUTH_SOCK}:{}});

export class WorkspaceService {
  constructor(ctx, service, {rpc=rpcJSON, fetcher=fetch}={}) {
    this.ctx=ctx;this.service=service;this.rpc=rpc;this.fetcher=fetcher;
    this.connections=new Map();this.terminals=new Map();this.closed=false;
    this.monitor=new ComputeMonitor(service,this,{rpc});
    this.timer=setInterval(()=>this.sweep(),30000);this.timer.unref();
  }
  policy(scope) {return this.ctx.sandboxPolicy.resolve({session:this.ctx.sessions.get(scope.session)});}
  remoteAllowed(scope) {if(this.policy(scope).mode!=='danger-full-access')fail('WORKSPACE_REMOTE_REQUIRES_FULL_ACCESS_SESSION');}
  sources(scope) {
    const rows=[{id:'local',type:'local',name:'工作区',root:scope.root}];
    if(this.policy(scope).mode==='danger-full-access')rows.push({id:'host',type:'local',name:'宿主文件系统',root:hostRoot(scope.root)});
    for(const b of this.service.compute?.list?.()??[])if(['ssh','slurm','wsl'].includes(b.type)) {
      const config=this.service.compute.backend(b.id);
      if(config.ownerProject&&config.ownerProject!==scope.project)continue;
      const root=b.type==='wsl'?this.service.windowsRuntime?.workspace(scope,b.id):config.workspace_root??'/';
      if(root)rows.push({id:'backend:'+b.id,type:b.type==='wsl'?'wsl':'ssh',name:b.name??config.alias,root,config});
    }
    return rows.concat([...this.connections.values()].filter(s=>s.session===scope.session&&s.project===scope.project));
  }
  info(scope) {
    return {sources:this.sources(scope).map(publicSource),policy:this.policy(scope).mode,runtime:this.service.windowsRuntime?.info(scope),
      terminals:[...this.terminals.values()].filter(t=>t.session===scope.session&&t.project===scope.project)
        .map(t=>({id:t.id,source:t.sourceId,name:t.name,closed:t.closed}))};
  }
  source(scope,id) {const s=this.sources(scope).find(s=>s.id===id);if(!s)fail('WORKSPACE_SOURCE_NOT_FOUND');if(s.type!=='local')this.remoteAllowed(scope);return s;}
  async connect(scope,args) {
    this.remoteAllowed(scope);
    if([...this.connections.values()].filter(s=>s.session===scope.session).length>=8)fail('WORKSPACE_CONNECTION_LIMIT');
    const s={id:'connection-'+randomUUID(),session:scope.session,project:scope.project,type:args.type,name:text(args.name||args.host||'Colab',120)};
    if(args.type==='ssh') {
      const host=text(args.host,253),user=text(args.user,120),port=integer(Number(args.port??22),1,65535);
      if(!/^[a-zA-Z0-9][a-zA-Z0-9.:-]*$/.test(host)||! /^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$/.test(user))fail('WORKSPACE_SSH_ADDRESS_INVALID');
      const identity=text(args.identity||'');if(identity&&!absoluteHostPath(identity))fail('WORKSPACE_SSH_IDENTITY_ABSOLUTE_PATH_REQUIRED');
      s.root=text(args.root||'/');if(!s.root.startsWith('/'))fail('WORKSPACE_REMOTE_ROOT_ABSOLUTE_PATH_REQUIRED');
      s.controlDirectory=mkdtempSync(join(tmpdir(),'science-ssh-'));
      s.config={host,user,port,identity,controlPath:join(s.controlDirectory,'socket')};
    } else if(args.type==='bridge') {
      const url=new URL(text(args.url));
      if(url.username||url.password||url.search||url.hash||(url.protocol!=='https:'&&!(url.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(url.hostname))))fail('WORKSPACE_BRIDGE_HTTPS_REQUIRED');
      const token=text(args.token,512);if(token.length<32)fail('WORKSPACE_BRIDGE_TOKEN_TOO_SHORT');
      s.url=url.href.replace(/\/$/,'');s.token=token;
      const info=await this.bridge(s,{action:'info'});
      if(info.protocol!=='science-workspace/1'||typeof info.root!=='string'||!info.root.startsWith('/'))fail('WORKSPACE_BRIDGE_PROTOCOL_INVALID');
      s.root=info.root;s.terminal=info.terminal===true;
    } else fail('WORKSPACE_CONNECTION_TYPE_INVALID');
    if(this.closed){if(s.controlDirectory)rmSync(s.controlDirectory,{recursive:true,force:true});fail('WORKSPACE_CLOSED');}
    this.connections.set(s.id,s);return publicSource(s);
  }
  ssh(s, interactive=false) {
    let args,destination;
    if(s.config.alias) {
      const fixed=sshArgv(s.config);args=fixed.slice(0,-3).map(v=>v==='BatchMode=yes'&&interactive?'BatchMode=no':v);destination=s.config.alias;
    } else {
      const c=s.config;args=['-F',nullDevice,'-p',String(c.port),'-l',c.user,
        '-o','StrictHostKeyChecking=yes','-o','ForwardAgent=no','-o','PermitLocalCommand=no',
        '-o','ConnectTimeout=15','-o','ServerAliveInterval=30','-o','ServerAliveCountMax=3',
        '-o','BatchMode='+(interactive?'no':'yes'),...windows?[]:['-o','ControlMaster=auto','-o','ControlPersist=60','-S',c.controlPath]];
      if(c.identity)args.push('-i',c.identity);destination=c.host;
    }
    return [...args,interactive?'-tt':'-T',destination];
  }
  async bridge(s,args) {
    const response=await this.fetcher(s.url+'/rpc',{method:'POST',redirect:'error',
      signal:AbortSignal.timeout(30000),headers:{Authorization:'Bearer '+s.token,'Content-Type':'application/json'},body:JSON.stringify(args)});
    if(!response.ok){await response.body?.cancel();fail('WORKSPACE_BRIDGE_REQUEST_FAILED:'+response.status);}
    let size=0;const chunks=[];
    for await(const chunk of response.body){size+=chunk.length;if(size>48*1024*1024)fail('WORKSPACE_BRIDGE_RESPONSE_TOO_LARGE');chunks.push(chunk);}
    const result=JSON.parse(Buffer.concat(chunks).toString('utf8'));if(result.error)fail('WORKSPACE_BRIDGE_REQUEST_FAILED');return result;
  }
  async remoteFile(s,args) {
    if(s.type==='bridge')return this.bridge(s,args);
    if(s.type==='wsl')return this.service.compute.adapter(s.config.id).file({...args,root:s.root});
    const code=`import base64;exec(compile(base64.b64decode('${Buffer.from(workerCode).toString('base64')}'),'science_workspace_bridge.py','exec'))`;
    const command=['python3','-c',code,'files'].map(shellQuote).join(' ');
    return this.rpc(sshExecutable(),[...this.ssh(s),command],{...args,root:s.root},{maxBytes:48*1024*1024,env:sshEnvironment(s.config)});
  }
  async target(s,path) {
    const fs=this.ctx.fs,root=await fs.resolve(s.root),target=await fs.resolve(path||'.',{cwd:s.root});
    if(!fs.contains(root,target))fail('WORKSPACE_PATH_OUTSIDE_ROOT');return {root,target};
  }
  async list(scope,id,path='',offset=0) {
    path=relativePath(path);integer(offset,0,1000000);const s=this.source(scope,id);
    if(s.type!=='local'){
      const result=await this.remoteFile(s,{action:'list',path,offset});
      if(!Array.isArray(result.entries)||result.entries.length>200)fail('WORKSPACE_INVALID_DIRECTORY_RESPONSE');
      for(const e of result.entries)if(typeof e.name!=='string'||!e.name||e.name.length>4096||e.name.includes('/')||['.','..'].includes(e.name)||!['file','directory','other'].includes(e.type))fail('WORKSPACE_INVALID_DIRECTORY_RESPONSE');
      if(result.next!==null)integer(result.next,offset+1,1000000);
      return {root:s.root,path,entries:result.entries,next:result.next};
    }
    const {root,target}=await this.target(s,path),all=await this.ctx.fs.listDir(target);
    const entries=all.map(e=>({name:e.name,type:this.ctx.fs.contains(root,e.target)?e.type:'other',size:e.size??null}))
      .sort((a,b)=>Number(b.type==='directory')-Number(a.type==='directory')||a.name.localeCompare(b.name));
    return {root:s.root,path,entries:entries.slice(offset,offset+200),next:entries.length>offset+200?offset+200:null};
  }
  async read(scope,id,path,{download=false}={}) {
    path=relativePath(path);const s=this.source(scope,id),mediaType=MEDIA[posix.extname(path).toLowerCase()]??'text/plain';
    const binary=mediaType.startsWith('image/')||mediaType==='application/pdf';
    const limit=download?MAX_DOWNLOAD:binary?MAX_PREVIEW:262144;let result;
    if(s.type==='local') {
      const {target}=await this.target(s,path),meta=await this.ctx.fs.stat(target);
      if(meta?.type!=='file')fail('WORKSPACE_NOT_A_REGULAR_FILE');
      if((download||binary)&&meta.size>limit)fail('WORKSPACE_FILE_TOO_LARGE');
      const bytes=download||binary?await this.ctx.fs.readBytes(target,undefined,limit):await this.ctx.fs.readByteRange(target,{offset:0,length:limit});
      result={base64:Buffer.from(bytes).toString('base64'),size:meta.size,truncated:meta.size>bytes.length};
    } else result=await this.remoteFile(s,{action:'read',path,limit,complete:download||binary});
    if(typeof result.base64!=='string'||result.base64.length>Math.ceil(limit/3)*4||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(result.base64))fail('WORKSPACE_INVALID_FILE_RESPONSE');
    integer(result.size,0,Number.MAX_SAFE_INTEGER);
    if(typeof result.truncated!=='boolean'||Buffer.from(result.base64,'base64').length>limit||((download||binary)&&result.truncated))fail('WORKSPACE_INVALID_FILE_RESPONSE');
    return {...result,name:posix.basename(path),mediaType};
  }
  terminal(scope,id) {
    const t=this.terminals.get(id);
    if(!t||t.session!==scope.session||t.project!==scope.project)fail('WORKSPACE_TERMINAL_NOT_FOUND');
    if(t.policy!==JSON.stringify(this.policy(scope))){this.stop(t).catch(()=>{});fail('WORKSPACE_TERMINAL_POLICY_CHANGED');}
    t.touched=Date.now();return t;
  }
  async open(scope,args) {
    if(this.closed)fail('WORKSPACE_CLOSED');
    const s=this.source(scope,args.source),path=relativePath(args.path??''),cols=integer(args.cols??100,2,500),rows=integer(args.rows??24,2,200);
    if([...this.terminals.values()].filter(t=>!t.closed&&t.session===scope.session).length>=4||[...this.terminals.values()].filter(t=>!t.closed).length>=32)fail('WORKSPACE_TERMINAL_LIMIT');
    const t={id:randomUUID(),session:scope.session,project:scope.project,sourceId:s.id,source:s,name:s.name,
      policy:JSON.stringify(this.policy(scope)),touched:Date.now(),cursor:0,buffer:[],bytes:0,closed:false};
    // Reserve before the first await so concurrent tabs cannot exceed the limit.
    this.terminals.set(t.id,t);
    try {
      if(s.type==='bridge') {
        if(!s.terminal)fail('WORKSPACE_BRIDGE_TERMINAL_DISABLED');
        const remote=await this.bridge(s,{action:'terminal-open',path,cols,rows});
        if(typeof remote.id!=='string'||remote.id.length>128)fail('WORKSPACE_BRIDGE_TERMINAL_INVALID');
        t.remoteId=remote.id;
      } else {
        let argv,cwd=scope.root;
        if(s.type==='local') {
          const {target}=await this.target(s,path);if((await this.ctx.fs.stat(target))?.type!=='directory')fail('WORKSPACE_NOT_A_DIRECTORY');
          cwd=this.ctx.fs.processPath(target);if(!cwd)fail('WORKSPACE_LOCAL_PROCESS_PATH_UNAVAILABLE');
          argv=await terminalArgv(name=>this.ctx.subprocess.resolveExecutable(name));
        } else if(s.type==='wsl')argv=await this.service.compute.adapter(s.config.id).terminal(scope.project,path);
        else argv=[sshExecutable(),...this.ssh(s,true),`cd ${shellQuote(posix.join(s.root,path))} && exec "\${SHELL:-/bin/sh}" -l`];
        if(!this.ctx.subprocess.spawnTerminal)fail('WORKSPACE_NATIVE_TERMINAL_UNAVAILABLE');
        const policy=this.policy(scope);
        const confined=policy.mode==='danger-full-access'?{argv}:await this.ctx.sandbox.confine(argv,policy);
        if(policy.mode!=='danger-full-access'&&(!confined.enforcement||confined.enforcement==='none'))fail('WORKSPACE_TERMINAL_SANDBOX_UNAVAILABLE');
        t.handle=await this.ctx.subprocess.spawnTerminal({argv:confined.argv,cwd,cols,rows,terminalType:'xterm-256color',graceMs:1000,
          env:s.type==='ssh'?sshEnvironment(s.config):{}});
        t.decoder=new StringDecoder('utf8');
        t.handle.output.on('data',data=>this.append(t,Buffer.from(data)));
        t.handle.done.then(result=>{t.closed=true;t.exitCode=result.exitCode;},()=>{t.closed=true;t.exitCode=null;});
      }
      if(this.closed||t.closed||t.policy!==JSON.stringify(this.policy(scope))){await this.stop(t);fail('WORKSPACE_TERMINAL_CLOSED');}
      return {id:t.id,name:t.name,source:s.id};
    } catch(error) {await this.stop(t);this.terminals.delete(t.id);throw error;}
  }
  append(t,data) {
    t.buffer.push({cursor:++t.cursor,data});t.bytes+=data.length;
    while(t.bytes>1024*1024)t.bytes-=t.buffer.shift().data.length;
  }
  async poll(scope,id,cursor=0) {
    integer(cursor,0,Number.MAX_SAFE_INTEGER);const t=this.terminal(scope,id);
    if(t.remoteId){const value=await this.bridge(t.source,{action:'terminal-poll',id:t.remoteId,cursor});t.closed=value.closed===true;return value;}
    return {cursor:t.cursor,base64:Buffer.concat(t.buffer.filter(c=>c.cursor>cursor).map(c=>c.data)).toString('base64'),
      lost:!!t.buffer.length&&cursor<t.buffer[0].cursor-1,closed:t.closed,exitCode:t.exitCode??null};
  }
  async input(scope,id,base64) {
    if(typeof base64!=='string'||base64.length>87384||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(base64))fail('WORKSPACE_TERMINAL_INPUT_LIMIT');
    if(Buffer.from(base64,'base64').length>65536)fail('WORKSPACE_TERMINAL_INPUT_LIMIT');
    const t=this.terminal(scope,id);if(t.closed)fail('WORKSPACE_TERMINAL_CLOSED');
    if(t.remoteId)return this.bridge(t.source,{action:'terminal-input',id:t.remoteId,base64});
    await t.handle.write(t.decoder.write(Buffer.from(base64,'base64')));return {ok:true};
  }
  async resize(scope,id,cols,rows) {
    integer(cols,2,500);integer(rows,2,200);const t=this.terminal(scope,id);if(t.closed)return {ok:true};
    if(t.remoteId)return this.bridge(t.source,{action:'terminal-resize',id:t.remoteId,cols,rows});
    await t.handle.resize(cols,rows);return {ok:true};
  }
  async stop(t) {
    if(t.remoteId){try{await this.bridge(t.source,{action:'terminal-close',id:t.remoteId});}catch{}t.remoteId=null;}
    if(t.handle)await t.handle.terminate();t.closed=true;
  }
  async closeTerminal(scope,id) {const t=this.terminal(scope,id);await this.stop(t);this.terminals.delete(t.id);return {ok:true};}
  async disconnect(scope,id) {
    const s=this.connections.get(id);if(!s||s.session!==scope.session||s.project!==scope.project)fail('WORKSPACE_CONNECTION_NOT_FOUND');
    await Promise.allSettled([...this.terminals.values()].filter(t=>t.sourceId===id).map(async t=>{await this.stop(t);this.terminals.delete(t.id);}));
    this.connections.delete(id);if(s.controlDirectory){
      if(!windows)await this.rpc(sshExecutable(),[...this.ssh(s).slice(0,-2),'-O','exit',s.config.host],{}, {timeoutMs:3000,env:sshEnvironment(s.config)}).catch(()=>{});
      rmSync(s.controlDirectory,{recursive:true,force:true});
    }
    return {ok:true};
  }
  sweep() {
    for(const t of this.terminals.values()){
      let changed=false;try{changed=t.policy!==JSON.stringify(this.policy(this.service.scope(t.session)));}catch{changed=true;}
      if(changed||Date.now()-t.touched>600000){this.stop(t).catch(()=>{});this.terminals.delete(t.id);}
    }
  }
  async close() {
    this.monitor.close();
    this.closed=true;clearInterval(this.timer);
    await Promise.allSettled([...this.terminals.values()].map(t=>this.stop(t)));
    for(const s of [...this.connections.values()])await this.disconnect({session:s.session,project:s.project},s.id).catch(()=>{});
    this.terminals.clear();this.connections.clear();
  }
}
