import { cpus, freemem, totalmem, hostname } from 'node:os';
import { readdir, readFile, lstat, realpath, statfs } from 'node:fs/promises';
import { join, resolve, relative, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';
import { rpcJSON, shellQuote } from './transport.mjs';
import { pythonExecutable, sshExecutable } from '../platform.mjs';
import { buildMetro } from './metro.mjs';
import { createHash } from 'node:crypto';
import { payloadHash } from '../workflow.mjs';

const worker=fileURLToPath(new URL('../../skills/science-nfcore/scripts/run_monitor.py',import.meta.url));
const terminal=new Set(['COMPLETED','FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY','DISK_FULL','PREEMPTED','BACKEND_TERMINATED']);
const inside=(root,path)=>{const r=relative(root,path);return r===''||r!=='..'&&!r.startsWith('..'+(process.platform==='win32'?'\\':'/'))&&!isAbsolute(r);};
export function cleanMetrics(value){
  if(!value||typeof value!=='object')return null;
  const number=(key,max=Number.MAX_SAFE_INTEGER)=>typeof value[key]==='number'&&Number.isFinite(value[key])&&value[key]>=0&&value[key]<=max?value[key]:null;
  const pair=(used,total)=>{const u=number(used),t=number(total);return t>0&&u!==null&&u<=t?[u,t]:[null,null];};
  const [memoryUsed,memoryTotal]=pair('memoryUsed','memoryTotal'),[diskUsed,diskTotal]=pair('diskUsed','diskTotal');
  return {scope:value.scope==='HOST'?'HOST':'UNAVAILABLE',sampledAt:number('sampledAt'),cpuPercent:number('cpuPercent',100),memoryUsed,memoryTotal,diskUsed,diskTotal,
    diskPath:typeof value.diskPath==='string'?value.diskPath.slice(0,4096):null,hostname:typeof value.hostname==='string'?value.hostname.slice(0,256):null,
    reason:typeof value.reason==='string'?value.reason.slice(0,200):null};
}
const ticks=()=>cpus().reduce((v,c)=>({total:v.total+Object.values(c.times).reduce((a,b)=>a+b,0),idle:v.idle+c.times.idle}),{total:0,idle:0});

export class ComputeMonitor{
  constructor(service,workspace,{rpc=rpcJSON,clock=Date.now}={}){
    this.service=service;this.workspace=workspace;this.rpc=rpc;this.clock=clock;this.cache=new Map();this.remoteCache=new Map();this.previous=ticks();
  }
  close(){this.cache.clear();this.remoteCache.clear();}
  async registry(root){
    const directory=join(root,'.science','monitor','runs');
    try{
      if(!inside(await realpath(root),await realpath(directory)))return [];
      const files=(await readdir(directory)).filter(n=>/^[a-f0-9]{24}\.json$/.test(n)).slice(-48);
      const result=await Promise.all(files.map(async name=>{
        try{const path=join(directory,name),info=await lstat(path);if(info.isSymbolicLink()||!info.isFile()||info.size>16384)return null;
          const r=JSON.parse(await readFile(path,'utf8'));
          if(r.format!=='science-run-monitor/1'||!['local','ssh'].includes(r.source)||typeof r.runDirectory!=='string'||r.runDirectory.length>4096||/[\0\r\n]/.test(r.runDirectory))return null;
          if(r.source==='local'&&!inside(resolve(root),resolve(root,r.runDirectory)))return null;
          if(r.source==='ssh'&&(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(r.alias)||typeof r.remoteProject!=='string'||!r.remoteProject.startsWith('/')||/[\0\r\n]/.test(r.remoteProject)||r.remoteProject.length>4096))return null;
          return {...r,id:name.slice(0,-5)};
        }catch{return null;}
      }));return result.filter(Boolean).sort((a,b)=>(b.registeredAt??0)-(a.registeredAt??0)).slice(0,24);
    }catch{return [];}
  }
  async localMetrics(root){
    const current=ticks(),delta=current.total-this.previous.total,idle=current.idle-this.previous.idle;this.previous=current;
    const value={scope:'HOST',sampledAt:this.clock(),hostname:hostname(),cpuPercent:delta>0?Math.max(0,Math.min(100,100*(1-idle/delta))):null,memoryTotal:totalmem(),memoryUsed:totalmem()-freemem()};
    try{const disk=await statfs(root);value.diskTotal=disk.blocks*disk.bsize;value.diskUsed=(disk.blocks-disk.bfree)*disk.bsize;value.diskPath=root;}catch{}
    return cleanMetrics(value);
  }
  jobCode(scope,job){
    const observed=Date.parse(job.last_observed??''),fresh=Number.isFinite(observed)&&this.clock()-observed<=Math.max(15000,(job.health_interval_seconds??60)*2500);
    const unknown=!fresh||['MONITORING_UNAVAILABLE','BACKEND_TERMINATED'].includes(job.health?.status);
    const item={id:job.id,hostId:job.backend_id,name:job.id,source:'FROZEN_COMPUTE_PLAN',status:unknown?'MONITORING_UNAVAILABLE':job.status,observedAt:job.last_observed,code:null,reason:'SOURCE_SNAPSHOT_INVALID'};
    try{
      const plan=this.service.store.get(job.plan_id,scope.project,'compute-plan'),spec=plan.spec;
      if(spec.project!==scope.project||spec.session!==scope.session||plan.spec_hash!==job.plan_hash||payloadHash(spec)!==plan.spec_hash||typeof spec.code!=='string'||createHash('sha256').update(spec.code).digest('hex')!==spec.code_hash)return item;
      return {...item,language:spec.language,code:spec.code,sha256:spec.code_hash,reason:null};
    }catch{return item;}
  }
  async snapshot(scope){
    const key=scope.project+'\0'+scope.session,old=this.cache.get(key);
    if(old&&this.clock()-old.at<4000)return old.promise;
    const promise=this.collect(scope).catch(()=>({sampledAt:this.clock(),hosts:[],runs:[],jobs:[],executingCode:[],active:false,error:'MONITORING_UNAVAILABLE'}));
    this.cache.set(key,{at:this.clock(),promise});
    if(this.cache.size>64)this.cache.delete(this.cache.keys().next().value);
    return promise;
  }
  async collect(scope){
    const jobs=(this.service.store?.all(scope.project,'compute-job')??[]).filter(j=>j.session===scope.session).slice(-40);
    const nativeRuns=(this.service.store?.all(scope.project,'run')??[]).filter(j=>j.session===scope.session&&['RUNNING','QUEUED'].includes(j.status));
    const entries=await this.registry(scope.root),local=entries.filter(r=>r.source==='local'),remote=entries.filter(r=>r.source==='ssh');
    const hosts=[{id:'local',name:'本机',type:'local',metrics:await this.localMetrics(scope.root),status:'LIVE',intervalSeconds:4}];
    let runs=[];
    if(local.length){
      try{const result=await this.rpc(this.service.config?.python??pythonExecutable(),[worker],{root:scope.root,runs:local.map(r=>r.runDirectory)},{timeoutMs:6000,maxBytes:4*1024*1024});
        runs.push(...result.runs.map(r=>({...buildMetro(r),id:'local:'+r.id,hostId:'local'})));
      }catch{runs.push(...local.map(r=>({id:'local:'+r.id,hostId:'local',runDirectory:r.runDirectory,state:'MONITORING_UNAVAILABLE',nodes:[],lines:[]})));}
    }
    const groups=new Map();
    for(const r of remote){const key=r.alias+'\0'+r.remoteProject;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(r);}
    // One bounded request per host/project. No background remote scans or reconnection loops.
    await Promise.all([...groups.values()].slice(0,8).map(async group=>{
      const first=group[0],id='ssh:'+first.alias+':'+first.remoteProject,cacheKey=scope.project+'\0'+scope.session+'\0'+id;
      try{
        this.workspace.remoteAllowed(scope);
        const source=await readFile(worker,'utf8'),code="import base64;exec(compile(base64.b64decode('"+Buffer.from(source).toString('base64')+"'),'science_run_monitor.py','exec'))";
        const command=['python3','-c',code].map(shellQuote).join(' ');
        const result=await this.rpc(sshExecutable(),['-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ForwardAgent=no','-o','PermitLocalCommand=no','-o','ConnectTimeout=5',first.alias,command],{root:first.remoteProject,runs:group.map(r=>r.runDirectory)},{timeoutMs:8000,maxBytes:4*1024*1024});
        if(!Array.isArray(result.runs))throw Error('MONITOR_RESPONSE_INVALID');
        const host={id,name:first.alias,type:'ssh',status:'LIVE',metrics:cleanMetrics(result.metrics),intervalSeconds:4};
        const observed=result.runs.map(r=>({...buildMetro(r),id:id+':'+r.id,hostId:id}));
        this.remoteCache.set(cacheKey,{host,runs:observed});if(this.remoteCache.size>64)this.remoteCache.delete(this.remoteCache.keys().next().value);
        hosts.push(host);runs.push(...observed);
      }catch(error){
        const denied=/FULL_ACCESS/.test(error.message),previous=denied?null:this.remoteCache.get(cacheKey);
        hosts.push({...(previous?.host??{id,name:first.alias,type:'ssh',metrics:null,intervalSeconds:4}),status:denied?'PERMISSION_REQUIRED':'UNAVAILABLE'});
        if(previous)runs.push(...previous.runs.map(r=>buildMetro({...r,state:'MONITORING_UNAVAILABLE'})));
        else runs.push(...group.map(r=>({id:id+':'+r.id,hostId:id,runDirectory:r.runDirectory,state:'MONITORING_UNAVAILABLE',nodes:[],lines:[]})));
      }
    }));
    const ids=[...new Set(jobs.filter(j=>!terminal.has(j.status)).map(j=>j.backend_id))];
    for(const id of ids){
      const backend=this.service.compute.backend(id);if(backend.type==='local')continue;
      if(backend.ownerProject&&backend.ownerProject!==scope.project)continue;
      const job=jobs.filter(j=>j.backend_id===id).sort((a,b)=>(b.host_metrics?.sampledAt??0)-(a.host_metrics?.sampledAt??0))[0];
      hosts.push({id,name:backend.name??backend.alias??id,type:backend.type,status:job.host_metrics?'LIVE':'UNAVAILABLE',metrics:cleanMetrics(job.host_metrics),intervalSeconds:job.health_interval_seconds??60});
    }
    runs.sort((a,b)=>String(b.started??'').localeCompare(String(a.started??'')));
    const candidates=jobs.filter(j=>['RUNNING','COMPLETING'].includes(j.status)).reverse().map(j=>this.jobCode(scope,j));
    // Linked managed jobs carry the exact submitted source; the parent plot may
    // still hold an earlier adapter and must not appear as a second running body.
    for(const run of nativeRuns.filter(r=>r.status==='RUNNING'&&!r.computeJobIds?.length&&!r.plotId)){
      candidates.push({id:run.id,name:run.id,hostId:'local',language:run.language,code:typeof run.code==='string'?run.code:null,source:'RUN_RECORD',status:run.status});
    }
    let budget=256*1024;
    const executingCode=candidates.slice(0,12).map(item=>{
      if(typeof item.code!=='string')return item;
      const bytes=Buffer.from(item.code),limit=Math.min(64*1024,budget);budget-=Math.min(bytes.length,limit);
      return {...item,code:limit?bytes.subarray(0,limit).toString('utf8'):null,truncated:bytes.length>limit,reason:limit?null:'CODE_LIMIT'};
    });
    for(const run of runs){
      for(const [index,item] of (run.executingCode??[]).entries())executingCode.push({...item,id:run.id+':code:'+index,runId:run.id,hostId:run.hostId,source:'NEXTFLOW_TASK',status:run.state==='RUNNING'?'SUBMITTED':'MONITORING_UNAVAILABLE'});
    }
    const active=jobs.some(j=>!terminal.has(j.status))||nativeRuns.length>0||runs.some(r=>['RUNNING','VALIDATING'].includes(r.state));
    return {sampledAt:this.clock(),hosts,runs:runs.map(({executingCode,...r})=>r),executingCode,codeTasksOmitted:Math.max(0,candidates.length-12),jobs:jobs.map(({id,backend_id,status})=>({id,hostId:backend_id,status})),active,
      activityIds:[...jobs.filter(j=>!terminal.has(j.status)).map(j=>j.id),...nativeRuns.map(r=>r.id),...runs.filter(r=>['RUNNING','VALIDATING'].includes(r.state)).map(r=>r.id+':'+r.attempt)]};
  }
}
