// Test-owned scheduling/files/auth boundaries; all probes/renderers/Shiny are real processes.
import { mkdir,readFile,writeFile } from 'node:fs/promises';
import { mkdtempSync,realpathSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve,join } from 'node:path';
import { Store } from '../../packages/dsh-science-workbench/src/store.mjs';
import { localContext } from '../../packages/dsh-science-workbench/src/local-executor.mjs';
import { FigureManager } from '../../packages/dsh-science-workbench/src/figures.mjs';
import { PlotManager } from '../../packages/dsh-science-workbench/src/plots.mjs';
import { VersionPolicy } from '../../packages/dsh-science-workbench/src/version-check.mjs';
import { AutoWorkflow } from '../../packages/dsh-science-workbench/src/auto-workflow.mjs';
import { evidenceConfig } from '../../packages/dsh-science-workbench/src/contracts.mjs';
export function harness(directory){
 const root=realpathSync(directory??mkdtempSync(join(tmpdir(),'figure-native-'))),scope={root,project:'owned-figure-acceptance',session:'owned-figure-session'},ctx=localContext(),store=new Store(join(root,'state'));
 ctx.sessions={get:()=>({header:{agentPreset:'science',cwd:root}})};ctx.fs={resolve:async(path,{cwd}={})=>resolve(cwd??root,path),contains:(r,p)=>p===r||p.startsWith(r+'/'),readBytes:async p=>readFile(p),writeText:async(p,text)=>{await mkdir(resolve(p,'..'),{recursive:true});await writeFile(p,text);}};
 const running=new Map();let job=0;ctx.jobs={start:spec=>{const id='owned-job-'+(++job),task=spec.run({append:()=>{}});running.set(id,task);task.done.finally(()=>running.delete(id));return id;}};
 const service={store,ctx,config:{python:process.env.SCIENCE_PYTHON??'/home/crafy/miniforge3/bin/python3',r:process.env.SCIENCE_R??'/usr/bin/Rscript',scienceEvidence:evidenceConfig()},tasks:new Set(),kernels:{policy:()=>({mode:'danger-full-access'})}};
 service.snapshot=async(sc,fs,args)=>{if(args.path.startsWith('/')||args.path.split('/').includes('..'))throw Error('OUTSIDE_WORKSPACE');return store.artifact(sc,{...args,name:args.name??args.path,bytes:await fs.readBytes(await fs.resolve(args.path,{cwd:sc.root})),mediaType:args.path.endsWith('.png')?'image/png':'application/json',source:{kind:'workspace',path:args.path}});};
 service.workflows=new AutoWorkflow(service);service.plots=new PlotManager(service);service.figures=new FigureManager(service);
 // Release discovery is deliberately unavailable in offline acceptance, never mocked UP_TO_DATE.
 service.versions=new VersionPolicy(service,{fetchImpl:async()=>{throw Error('OFFICIAL_RELEASE_NETWORK_NOT_RUN_IN_OFFLINE_ACCEPTANCE');}});
 return {root,scope,store,service,running,async close(){await service.plots.close();await Promise.allSettled([...service.tasks]);store.close();}};
}
export async function gatedSubmit(h,plotId,action){
 let plot=h.service.plots.get(h.scope,plotId),run=await h.service.plots.submit(h.scope,{plotId,action,expectedSequence:plot.sequence,checkId:plot.checkId});
 if(run.checkId){const check=h.service.versions.scoped(h.scope,run.checkId,'software-check');h.service.versions.decide(h.scope,{checkId:check.id,choices:check.software.map(s=>({id:s.id,action:'KEEP'}))},{actor:'user',identity:'owned-acceptance-simulated-user',source:'AUTHENTICATED_BROWSER'});run=await h.service.plots.submit(h.scope,{plotId,action,expectedSequence:plot.sequence,checkId:check.id});}
 if(!run.jobId)throw Error('No real native run: '+JSON.stringify(run));
 await Promise.all([...h.service.tasks]);return h.store.get(run.id,h.scope.project,'run');
}
