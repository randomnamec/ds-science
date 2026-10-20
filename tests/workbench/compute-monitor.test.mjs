import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync, realpathSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { payloadHash } from '../../packages/dsh-science-workbench/src/workflow.mjs';
import { buildMetro } from '../../packages/dsh-science-workbench/src/compute/metro.mjs';
import { ComputeMonitor,cleanMetrics } from '../../packages/dsh-science-workbench/src/compute/monitor.mjs';
import { workspaceHandler } from '../../packages/dsh-science-workbench/src/workspace/http.mjs';
const task=(name,status='RUNNING')=>({name:'NFCORE_RNASEQ:RNASEQ:'+name,status});
const metro=(tasks,state='RUNNING',pipeline='nf-core/rnaseq',parameters={})=>buildMetro({pipeline,state,tasks,parameters});

test('each curated pipeline has its own stages and unknown pipelines use observed steps',()=>{
  const maps=['rnaseq','scrnaseq','atacseq','chipseq','sarek'].map(p=>metro([], 'RUNNING','nf-core/'+p));
  assert.equal(new Set(maps.map(m=>JSON.stringify(m.nodes.map(n=>[n.id,n.label])))).size,5);
  const unknown=metro([task('REAL_PROCESS (sample)')],'RUNNING','nf-core/mag');
  assert.equal(unknown.knownMap,false);assert.equal(unknown.nodes[0].label,'REAL_PROCESS');
  assert.equal(unknown.nodes[0].state,'running');assert.match(unknown.lines[0].label,/不代表依赖/);
});
test('concurrent samples and branches preserve completed, active, failed and pending evidence',()=>{
  const m=metro([task('FASTQC (a)','CACHED'),task('STAR_ALIGN (a)','COMPLETED'),task('STAR_ALIGN (b)'),task('HISAT2_ALIGN (c)'),task('SAMTOOLS_INDEX (a)','COMPLETED')]);
  const node=id=>m.nodes.find(n=>n.id===id);
  assert.equal(node('qc').state,'completed');assert.equal(node('star').state,'running');assert.equal(node('star').completed,1);
  assert.equal(node('post').completed,1,'BAM indexing must not map to genome preparation');
  assert.equal(node('report').state,'pending');assert.equal(node('rsem').state,'pending');
  assert.ok(m.lines.find(l=>l.id==='hisat').active);
  assert.equal(m.completedTasks,3);assert.equal(m.observedTasks,5);
  assert.equal(metro([task('STAR_ALIGN (a)','FAILED')]).nodes.find(n=>n.id==='star').state,'failed');
});
test('terminal or unknown run states never leave stale tasks blinking',()=>{
  for(const state of ['EXECUTION_FAILED','STOP_REQUESTED_STATE_UNKNOWN','MONITORING_UNAVAILABLE']){
    const m=metro([task('STAR_ALIGN (a)')],state);assert.equal(m.nodes.find(n=>n.id==='star').state,'unknown');
  }
  const complete=metro([task('FASTQC','COMPLETED')],'EXECUTION_COMPLETED_OUTPUTS_PRESENT');
  assert.equal(complete.nodes.find(n=>n.id==='report').state,'pending','no invented completion for optional steps');
});
test('RNA-seq pseudo-alignment parameters select the matching branch',()=>{
  const m=metro([task('SALMON_QUANT (sample)')],'RUNNING','nf-core/rnaseq',{skip_alignment:true});
  assert.equal(m.nodes.find(n=>n.id==='pseudo').state,'running');assert.equal(m.nodes.find(n=>n.id==='salmon').state,'pending');
  const hisat=metro([task('SAMTOOLS_SORT (sample)')],'RUNNING','nf-core/rnaseq',{aligner:'hisat2'});
  assert.deepEqual(hisat.lines.filter(l=>l.active).map(l=>l.id),['hisat']);
});
test('invalid metrics never become a fake zero percent reading',()=>{
  const value=cleanMetrics({scope:'HOST',cpuPercent:Infinity,memoryUsed:200,memoryTotal:100,diskUsed:-1,diskTotal:100,sampledAt:NaN});
  assert.equal(value.cpuPercent,null);assert.equal(value.memoryUsed,null);assert.equal(value.diskUsed,null);assert.equal(value.sampledAt,null);
});
function fixture(t,{rpc,blocked=false}={}){
  const root=realpathSync(mkdtempSync(join(tmpdir(),'compute-monitor-'))),scope={root,project:'owned',session:'session'};
  const service={config:{},store:{all:()=>[]},compute:{backend:()=>({type:'ssh',name:'PI'})}};
  const monitor=new ComputeMonitor(service,{remoteAllowed(){if(blocked)throw Error('WORKSPACE_REMOTE_REQUIRES_FULL_ACCESS_SESSION');}},{rpc});
  const registry=join(root,'.science/monitor/runs');mkdirSync(registry,{recursive:true});
  const register=(id,entry)=>writeFileSync(join(registry,id.repeat(24)+'.json'),JSON.stringify({format:'science-run-monitor/1',registeredAt:Date.now(),...entry}));
  t.after(()=>{monitor.close();rmSync(root,{recursive:true,force:true});});return {monitor,register,root,scope,service,registry};
}
test('local sampler reads real host metrics and the retained current run',async t=>{
  const f=fixture(t),run=join(f.root,'run'),attempt=join(run,'attempts/one');mkdirSync(attempt,{recursive:true});
  writeFileSync(join(run,'plan.json'),JSON.stringify({format:'science-nfcore-plan/1',pipeline:'nf-core/rnaseq'}));
  writeFileSync(join(run,'current.json'),JSON.stringify({attempt:'attempts/one',runName:'fixture'}));
  writeFileSync(join(attempt,'result.json'),JSON.stringify({state:'RUNNING'}));
  writeFileSync(join(attempt,'nextflow.log'),'Submitted process > NFCORE_RNASEQ:RNASEQ:STAR_ALIGN (a)\n');
  f.register('a',{source:'local',runDirectory:run});
  const value=await f.monitor.snapshot(f.scope);
  assert.ok(value.hosts[0].metrics.memoryTotal>0);assert.ok(value.hosts[0].metrics.diskTotal>0);
  assert.equal(value.active,true);assert.equal(value.runs[0].nodes.find(n=>n.id==='star').state,'running');
  assert.strictEqual(await f.monitor.snapshot(f.scope),value,'concurrent header/pane reads share one sample');
});
test('SSH samplers batch runs, quote literal paths, and preserve unavailable data',async t=>{
  const calls=[],f=fixture(t,{rpc:async(executable,args,request)=>{calls.push({executable,args,request});return {metrics:{scope:'HOST',cpuPercent:42,sampledAt:Date.now()},runs:request.runs.map((runDirectory,i)=>({id:i,pipeline:'nf-core/atacseq',runDirectory,state:'RUNNING',tasks:[{name:'BOWTIE2_ALIGN (a)',status:'RUNNING'}]}))};}});
  f.register('a',{source:'ssh',alias:'PI',remoteProject:'/data/literal $(never); project',runDirectory:'run one'});
  f.register('b',{source:'ssh',alias:'PI',remoteProject:'/data/literal $(never); project',runDirectory:'run two'});
  const value=await f.monitor.snapshot(f.scope);assert.equal(calls.length,1);assert.equal(calls[0].request.runs.length,2);
  assert.ok(calls[0].args.includes('StrictHostKeyChecking=yes'));assert.ok(calls[0].args.includes('PI'));
  assert.equal(value.hosts.find(h=>h.type==='ssh').metrics.cpuPercent,42);
  assert.equal(value.runs.length,2);
});
test('restricted sessions perform no SSH calls and do not hide local metrics',async t=>{
  let calls=0;const f=fixture(t,{blocked:true,rpc:async()=>{calls++;}});
  f.register('a',{source:'ssh',alias:'PI',remoteProject:'/data/project',runDirectory:'run'});
  const value=await f.monitor.snapshot(f.scope);assert.equal(calls,0);assert.ok(value.hosts[0].metrics.memoryTotal>0);
  assert.equal(value.hosts[1].status,'PERMISSION_REQUIRED');assert.equal(value.runs[0].state,'MONITORING_UNAVAILABLE');
});
test('a lost SSH connection retains last observations without an active blinking stage',async t=>{
  let broken=false;const f=fixture(t,{rpc:async()=>{
    if(broken)throw Error('CONNECTION_LOST');
    return {metrics:{scope:'HOST',cpuPercent:27,sampledAt:Date.now()},runs:[{id:'retained',pipeline:'nf-core/rnaseq',state:'RUNNING',tasks:[task('STAR_ALIGN (a)')]}]};
  }});
  f.register('a',{source:'ssh',alias:'PI',remoteProject:'/data/project',runDirectory:'run'});
  const first=await f.monitor.snapshot(f.scope);assert.equal(first.runs[0].nodes.find(n=>n.id==='star').state,'running');
  broken=true;f.monitor.cache.clear();const next=await f.monitor.snapshot(f.scope);
  assert.equal(next.hosts[1].status,'UNAVAILABLE');assert.equal(next.hosts[1].metrics.cpuPercent,27);
  assert.equal(next.runs[0].id,first.runs[0].id);assert.equal(next.runs[0].nodes.find(n=>n.id==='star').state,'unknown');
});
test('registry ignores traversal, symlinks and invalid remote aliases',async t=>{
  const f=fixture(t);f.register('a',{source:'local',runDirectory:'../../outside'});
  f.register('b',{source:'ssh',alias:'-oProxyCommand=bad',remoteProject:'/data/project',runDirectory:'run'});
  const outside=join(f.root,'outside.json');writeFileSync(outside,'{}');symlinkSync(outside,join(f.registry,'c'.repeat(24)+'.json'));
  assert.deepEqual(await f.monitor.registry(f.root),[]);
});
test('running jobs show the exact frozen source, scoped to this session without duplicate parent code',async t=>{
  const f=fixture(t),code='import pandas as pd\nprint("<script>literal</script>")\n',spec={project:f.scope.project,session:f.scope.session,code,language:'python',code_hash:createHash('sha256').update(code).digest('hex')};
  const plan={spec,spec_hash:payloadHash(spec)},job={id:'job',session:f.scope.session,backend_id:'local',plan_id:'plan',plan_hash:plan.spec_hash,status:'RUNNING',last_observed:new Date().toISOString()};
  f.service.store.get=()=>plan;
  f.service.store.all=(_p,kind)=>kind==='compute-job'?[job,{...job,id:'other-session',session:'someone-else'}]:[{id:'parent',session:f.scope.session,status:'RUNNING',computeJobIds:['job'],code:'OLDER ADAPTER'}];
  const value=await f.monitor.snapshot(f.scope);
  assert.equal(value.executingCode.length,1);assert.equal(value.executingCode[0].code,code);
  assert.equal(value.executingCode[0].status,'RUNNING');assert.equal(value.executingCode[0].source,'FROZEN_COMPUTE_PLAN');
  job.health={status:'MONITORING_UNAVAILABLE'};f.monitor.cache.clear();
  assert.equal((await f.monitor.snapshot(f.scope)).executingCode[0].status,'MONITORING_UNAVAILABLE');
});
test('queued jobs do not masquerade as executing code and tampered snapshots never supply code',async t=>{
  const f=fixture(t),spec={project:f.scope.project,session:f.scope.session,code:'print(1)',code_hash:'bad',language:'python'},plan={spec,spec_hash:payloadHash(spec)};
  const job={id:'job',session:f.scope.session,backend_id:'local',plan_id:'plan',plan_hash:plan.spec_hash,status:'QUEUED'};
  f.service.store.all=(_p,kind)=>kind==='compute-job'?[job]:[];f.service.store.get=()=>plan;
  assert.deepEqual((await f.monitor.snapshot(f.scope)).executingCode,[]);
  job.status='RUNNING';f.monitor.cache.clear();const value=await f.monitor.snapshot(f.scope);
  assert.equal(value.executingCode[0].code,null);assert.equal(value.executingCode[0].reason,'SOURCE_SNAPSHOT_INVALID');
});
test('nf-core code retains its host and workflow binding and becomes uncertain on lost SSH',async t=>{
  let broken=false;const f=fixture(t,{rpc:async()=>{
    if(broken)throw Error('LOST');return {runs:[{id:'run',pipeline:'nf-core/rnaseq',state:'RUNNING',tasks:[task('STAR_ALIGN (a)')],executingCode:[{name:'STAR_ALIGN (a)',code:'STAR --readFilesIn actual.fastq\n',language:'shell'}]}]};
  }});
  f.register('a',{source:'ssh',alias:'PI',remoteProject:'/data/project',runDirectory:'run'});
  const first=await f.monitor.snapshot(f.scope),item=first.executingCode[0];
  assert.equal(item.runId,first.runs[0].id);assert.equal(item.hostId,first.hosts[1].id);assert.equal(item.source,'NEXTFLOW_TASK');
  broken=true;f.monitor.cache.clear();assert.equal((await f.monitor.snapshot(f.scope)).executingCode[0].status,'MONITORING_UNAVAILABLE');
});
test('monitor endpoint resolves the authenticated session and is read-only',async()=>{
  const seen=[],scope={root:'/owned',project:'p',session:'s'};
  const handler=workspaceHandler({connection:{authorizeIndex:()=>true},sessions:{get:()=>true}}, {scope:id=>{assert.equal(id,'s');return scope;}}, {monitor:{snapshot:async s=>{seen.push(s);return {hosts:[],runs:[]};}}},new Map());
  async function send(method,path){const res={status:200,headers:{},setHeader(k,v){this.headers[k]=v;},writeHead(n){this.status=n;return this;},end(value){this.body=value;}};await handler({url:path,method},res);return res;}
  const response=await send('GET','/science/workspace/monitor-state?session=s');assert.equal(response.status,200);assert.equal(seen[0],scope);assert.equal(response.headers['Cache-Control'],'no-store');
  assert.equal((await send('POST','/science/workspace/monitor-state?session=s')).status,405);
  assert.equal((await send('GET','/science/workspace/monitor-state')).status,400);
  const page=await send('GET','/science/workspace/monitor?session=s');assert.match(page.body,/monitor\.js/);assert.match(page.headers['Content-Security-Policy'],/frame-ancestors 'self'/);
});
test('native host button auto-opens once per new activity and stops polling on unmount',async()=>{
  let plugin,Component,effect,dispose,timeout,opened=0,value={active:true,activityIds:['run-a']};
  const source=readFileSync(new URL('../../packages/dsh-science-workbench/src/workspace/dsh-client.js',import.meta.url),'utf8');
  const react={createElement:(type,props,...children)=>({type,props,children}),useState:v=>[v,()=>{}],useEffect(fn){effect=fn;}};
  runInNewContext(source,{window:{__ModuleLoader__:{load:b=>{plugin=b.factory(()=>react);}}},document:{visibilityState:'visible',addEventListener(){},removeEventListener(){}},
    AbortController,AbortSignal,fetch:async()=>({ok:true,json:async()=>value}),setTimeout:fn=>{timeout=fn;return 1;},clearTimeout(){}});
  plugin.apply({effect(fn,label){if(label==='science-monitor.header')fn();},slots:{inject:(_slot,fn)=>fn(),register(meta,c){Component=c;return()=>{};}}});
  Component({scienceSessionId:'s',openMonitor:()=>opened++});dispose=effect();
  const settle=async()=>{for(let i=0;i<4;i++)await new Promise(r=>setImmediate(r));};await settle();assert.equal(opened,1);
  await timeout();await settle();assert.equal(opened,1);
  value={active:true,activityIds:['run-a','run-b']};await timeout();await settle();assert.equal(opened,2);dispose();
});
