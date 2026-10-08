// Explicit, local-only synthetic example. Does not connect to remote accounts.
import { mkdtempSync,readFileSync,writeFileSync,mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join,resolve } from 'node:path';
import { Store } from '../../src/store.mjs';
import { localContext } from '../../src/local-executor.mjs';
import { VersionPolicy } from '../../src/version-check.mjs';
import { ComputeService } from '../../src/compute/service.mjs';
if(!process.argv.includes('--execute')||!process.argv.includes('--keep-current'))throw Error('Use --execute --keep-current to authorize this local synthetic example and its current installed versions');
const language=process.argv.includes('--r')?'r':'python',output=resolve(process.argv[process.argv.indexOf('--output')+1]??'');
if(!process.argv.includes('--output'))throw Error('--output NEW_DIRECTORY is required');
mkdirSync(output,{recursive:false});
const workspace=mkdtempSync(join(tmpdir(),'science-demo-project-')),state=mkdtempSync(join(tmpdir(),'science-demo-policy-'));
const scope={project:'owned-local-example',session:'explicit-cli',root:workspace},store=new Store(state),ctx=localContext();
const service={store,ctx,config:{python:'/usr/bin/python3',r:'/usr/bin/Rscript'},workflows:{assertWritable:()=>{}},tasks:new Set()};
service.versions=new VersionPolicy(service,{fetchImpl:async()=>{throw Error('OFFICIAL_RELEASE_NETWORK_NOT_RUN; explicit --keep-current');}});
const compute=new ComputeService(service),actor={actor:'user',identity:'explicit-local-example-cli',source:'TRUSTED_CONFIGURATION'};
try{
  const req=compute.requestGrant(scope,{backend_id:'compute-backend-local',operations:['probe','execute','read','download','cancel','cleanup'],input_ids:[],output_paths:['result.json'],resources:{cpus:1,memory_mb:512,gpus:0,disk_mb:16},max_concurrent:1,max_plot_seconds:300,unbounded_analysis:true,max_analysis_seconds:3600,health_interval_seconds:1,expires_at:new Date(Date.now()+3600000).toISOString(),required_enforcement:['filesystem','network','process_tree','cpu','memory','wall_time','monitoring'],data_labels:['SYNTHETIC'],network_destinations:[],cost_usd:0});
  compute.approveGrant(scope,req.id,actor);await compute.probe(scope,'compute-backend-local');
  const code=compute.registerCode(scope,{language,code:language==='python'?'import json\nopen("result.json","w").write(json.dumps({"synthetic_mean":sum([1,2,3,4])/4,"seed":42}))':'x <- c(1,2,3,4); writeLines(sprintf(\'{"synthetic_mean":%.17g,"seed":42}\',mean(x)),"result.json")'});
  compute.reviewCode(scope,code.id,actor);
  const args={backend_id:'compute-backend-local',code_id:code.id,input_ids:[],output_paths:['result.json'],resources:{cpus:1,memory_mb:512,gpus:0,disk_mb:16},runtime_mode:'unbounded',wall_time_seconds:null,idempotency_key:'explicit-synthetic-demo'};
  let plan=await compute.plan(scope,args);
  if(plan.check_id){const check=store.get(plan.check_id,scope.project,'software-check');service.versions.decide(scope,{checkId:check.id,choices:check.software.map(r=>({id:r.id,action:'KEEP'}))},{actor:'user',identity:'explicit --keep-current',source:'INTERACTIVE_CLI'});plan=await compute.plan(scope,{...args,check_id:check.id});}
  if(plan.status!=='READY')throw Error(JSON.stringify(plan));
  const job=await compute.submit(scope,plan.id);await compute.wait(scope,job.id);await compute.collect(scope,job.id);
  const completed=compute.getJob(scope,job.id),artifact=store.get(completed.outputs[0],scope.project,'artifact');
  writeFileSync(join(output,'result.json'),store.readBlob(artifact.sha256));
  writeFileSync(join(output,'evidence.json'),JSON.stringify({language,plan:store.get(plan.id,scope.project,'compute-plan'),job:completed,artifact,backend:compute.list(),authorization:'EXPLICIT_LOCAL_CLI_SYNTHETIC_EXAMPLE; not remote authorization',scientific_review:'NOT_RUN',stateDirectory:state},null,2));
  console.log(JSON.stringify({status:'PASS_LOCAL_EXECUTION',job_id:job.id,result:join(output,'result.json'),sha256:artifact.sha256,scientific_review:'NOT_RUN'}));
}finally{await compute.close();store.close();}
