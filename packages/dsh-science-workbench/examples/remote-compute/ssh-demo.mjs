// Explicit synthetic SSH acceptance example. All generated payloads are public
// test code/numbers; no workspace files or research datasets are uploaded.
import {mkdirSync,realpathSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {Store,hash} from '../../src/store.mjs';
import {localContext} from '../../src/local-executor.mjs';
import {ComputeService} from '../../src/compute/service.mjs';
import {VersionPolicy} from '../../src/version-check.mjs';
const args=process.argv.slice(2),option=name=>args[args.indexOf(name)+1];
if(!args.includes('--execute')||!args.includes('--keep-current')||!args.includes('--alias')||!args.includes('--output'))throw Error('Use --execute --keep-current --alias EXISTING_ALIAS --output NEW_DIRECTORY');
const output=resolve(option('--output'));mkdirSync(output,{mode:0o700});
const directory=realpathSync(output),root=join(directory,'project'),state=join(directory,'state');mkdirSync(root,{mode:0o700});
const scope={root,project:'project-'+hash(root).slice(0,24),session:'explicit-synthetic-ssh-cli'},store=new Store(state);
const service={store,ctx:localContext(),config:{python:'python3',r:'Rscript'},workflows:{assertWritable:()=>{}},tasks:new Set()};
service.versions=new VersionPolicy(service);
const compute=new ComputeService(service),actor={actor:'user',identity:'explicit-synthetic-ssh-cli',source:'TRUSTED_CONFIGURATION'};
const language=args.includes('--r')?'r':'python',alias=option('--alias');let job;
try{
  const request=compute.requestBackend(scope,{type:'ssh',name:alias,alias}),setup=await compute.setupSSH(scope,request.id,{alias},actor),backendId=setup.backendId;
  const terms={backend_id:backendId,operations:['connect','probe','execute','read','upload','download','cancel','cleanup'],input_ids:[],output_paths:['result.json'],
    resources:{cpus:1,memory_mb:512,gpus:0,disk_mb:16},max_concurrent:1,max_plot_seconds:300,unbounded_analysis:false,max_analysis_seconds:60,health_interval_seconds:1,
    expires_at:new Date(Date.now()+3600000).toISOString(),required_enforcement:['filesystem','network','process_tree','cpu','memory','wall_time','monitoring'],data_labels:['SYNTHETIC'],network_destinations:[],cost_usd:0};
  const authorize=overrides=>{const req=compute.requestGrant(scope,{...terms,...overrides});return compute.approveGrant(scope,req.id,actor);};authorize();
  const code=compute.registerCode(scope,{language,code:language==='python'?'import json\nopen("result.json","w").write(json.dumps({"synthetic_mean":sum([1,2,3,4])/4,"seed":42}))':'x <- c(1,2,3,4); writeLines(sprintf(\'{"synthetic_mean":%.17g,"seed":42}\',mean(x)),"result.json")'});
  compute.reviewCode(scope,code.id,actor);
  // Keep-current applies only to this explicit test, with no installs or updates.
  const policy=compute.versionPolicy(compute.backend(backendId));policy.fetch=async()=>{throw Error('OFFICIAL_RELEASE_NETWORK_NOT_RUN; explicit --keep-current');};
  const spec={backend_id:backendId,code_id:code.id,input_ids:[],output_paths:['result.json'],resources:terms.resources,runtime_mode:'bounded',wall_time_seconds:60,idempotency_key:'explicit-synthetic-ssh-'+language};
  let plan;
  for(let attempt=0;attempt<12;attempt++){
    const before=new Set(store.all(scope.project,'artifact').map(a=>a.id));let error;
    try{plan=await compute.plan(scope,spec);}catch(e){error=e;}
    const payloads=store.all(scope.project,'artifact').filter(a=>!before.has(a.id)&&a.source?.kind==='managed-compute-payload'&&a.source.backend_id===backendId);
    for(const payload of payloads){compute.labelData(scope,payload.id,'SYNTHETIC',actor,'Exact generated synthetic example code, fixed metadata and numbers; no research inputs.');authorize({operations:['upload'],input_ids:[payload.id]});}
    if(payloads.length)continue;
    if(error)throw error;
    if(plan.check_id){
      spec.check_id=plan.check_id;
      const check=store.get(plan.check_id,scope.project,'software-check');
      if(plan.status!=='READY'&&plan.status!=='BLOCKED')policy.decide(scope,{checkId:check.id,choices:check.software.map(s=>({id:s.id,action:'KEEP'}))},{actor:'user',identity:'explicit --keep-current for synthetic test',source:'INTERACTIVE_CLI'});
    }
    if(plan.status==='READY')break;
    if(plan.status==='BLOCKED')throw Error(JSON.stringify(plan));
  }
  if(plan?.status!=='READY')throw Error('SSH_DEMO_PLAN_NOT_READY');
  job=await compute.submit(scope,plan.id);await compute.wait(scope,job.id);await compute.collect(scope,job.id);
  const completed=compute.getJob(scope,job.id),artifact=store.get(completed.outputs[0],scope.project,'artifact'),bytes=store.readBlob(artifact.sha256);
  if(JSON.parse(bytes).synthetic_mean!==2.5)throw Error('SSH_DEMO_RESULT_INVALID');
  writeFileSync(join(directory,'result.json'),bytes);
  const evidence={status:'PASS_SSH_EXECUTION',alias,language,backendId,job:completed,artifact,capabilities:setup.capabilities,scientific_review:'NOT_RUN',authorization:'EXPLICIT_SYNTHETIC_SSH_ACCEPTANCE_ONLY',stateDirectory:state};
  writeFileSync(join(directory,'evidence.json'),JSON.stringify(evidence,null,2));
  console.log(JSON.stringify({status:evidence.status,alias,language,job_id:job.id,result:join(directory,'result.json'),sha256:artifact.sha256,scientific_review:'NOT_RUN'}));
}finally{if(job&&!['COMPLETED','FAILED','CANCELLED','TIMEOUT'].includes(compute.getJob(scope,job.id).status))await compute.cancel(scope,job.id);await compute.close();store.close();}
