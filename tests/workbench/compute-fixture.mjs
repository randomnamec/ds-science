import { pythonExecutable, nativeEnvironment } from '../../packages/dsh-science-workbench/src/platform.mjs';
import { mkdtempSync,realpathSync,readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Store,hash } from '../../packages/dsh-science-workbench/src/store.mjs';
import { ComputeService } from '../../packages/dsh-science-workbench/src/compute/service.mjs';
import { spawnSync } from 'node:child_process';
import { resourcePath } from '../../packages/dsh-science-workbench/src/executor.mjs';
const python=process.env.SCIENCE_PYTHON??pythonExecutable();
const measuredPython=JSON.parse(spawnSync(python,['-B',resourcePath('workers/software_probe.py'),'{"packages":[]}'],{encoding:'utf8',env:{...nativeEnvironment(),PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1'}}).stdout);
export const user={actor:'user',identity:'owned-local-test',source:'OWNED_TEST'};
export function fixture({adapter,clock,storage,projectRoot,monitor=false}={}){
  const root=projectRoot??realpathSync(mkdtempSync(join(tmpdir(),'compute-project-'))),state=storage??realpathSync(mkdtempSync(join(tmpdir(),'compute-policy-'))),scope={root,project:'owned-compute',session:'s'};
  const store=new Store(state),environment={...measuredPython,executorPath:python,fingerprint:'owned-test-environment',language:'python'};
  const service={store,config:{python,r:'/usr/bin/Rscript'},tasks:new Set(),workflows:{assertWritable:()=>{}},kernels:{policy:()=>({mode:'danger-full-access'})},versions:{gate:async()=>({id:'owned-version-check',status:'READY',lockedEnvironment:environment}),execution:()=>({env:{}})}};
  const compute=new ComputeService(service,{},{adapters:adapter?{'compute-backend-local':adapter}:{},clock});service.compute=compute;
  return {root,state,scope,store,service,compute,environment,async close(){await compute.close();await Promise.allSettled([...service.tasks]);store.close();}};
}
export function grant(f,overrides={}){
  const terms={backend_id:'compute-backend-local',operations:['connect','probe','execute','read','download','cancel','cleanup','port_forward'],input_ids:[],output_paths:['result.json'],resources:{cpus:2,memory_mb:1024,gpus:0,disk_mb:64},max_concurrent:2,max_plot_seconds:3600,unbounded_analysis:true,max_analysis_seconds:7200,health_interval_seconds:1,expires_at:new Date((f.compute.clock?.()??Date.now())+86400000).toISOString(),required_enforcement:['filesystem','network','process_tree','wall_time','cpu','memory','monitoring'],data_labels:['PUBLIC','SYNTHETIC'],network_destinations:[],cost_usd:0,...overrides};
  const req=f.compute.requestGrant(f.scope,terms);return f.compute.approveGrant(f.scope,req.id,user);
}
export function code(f,text='import json\nopen("result.json","w").write(json.dumps({"value":42}))',kind='analysis'){
  const c=f.compute.registerCode(f.scope,{language:'python',code:text});f.compute.reviewCode(f.scope,c.id,user);return c;
}
export async function plan(f,c,overrides={}){
  return f.compute.plan(f.scope,{backend_id:'compute-backend-local',code_id:c.id,input_ids:[],output_paths:['result.json'],resources:{cpus:1,memory_mb:256,gpus:0,disk_mb:16},runtime_mode:'unbounded',wall_time_seconds:null,idempotency_key:'owned-key',...overrides});
}
export class MockBackend{
  constructor(){this.calls=[];this.states=new Map();this.capabilities={enforcement:Object.fromEntries(['filesystem','network','process_tree','wall_time','cpu','memory','monitoring','cost'].map(k=>[k,true]))};}
  async probe(){this.calls.push('probe');return {scheduler:'none',capabilities:this.capabilities,runner_version:'compute-runner/3'};}
  validatePlan(){return {status:'VALID'};}
  async submit(spec,permit){this.calls.push({action:'submit',spec,permit});this.states.set(permit.job_id,{status:'RUNNING',supervised:true});return {remote_id:'owned-'+permit.job_id};}
  async getStatus(jobs){this.calls.push({action:'status',jobs:jobs.map(j=>j.id)});return {jobs:Object.fromEntries(jobs.map(j=>[j.id,this.states.get(j.id)]))};}
  async cancel(job){this.calls.push({action:'cancel',id:job.id});return {status:'CANCEL_REQUESTED'};}
  async revoke(r){this.calls.push({action:'revoke',grant_id:r.grant_id});return {status:'REVOKED',backend_id:r.backend_id,grant_id:r.grant_id};}
  async reconcile(job){this.calls.push({action:'reconcile',id:job.id});return {status:'SUBMITTED',remote_id:'owned-'+job.id};}
  async collectArtifacts(){return this.artifacts;}
  async readLogs(){return {stdout:'owned logs',stderr:''};}
}
