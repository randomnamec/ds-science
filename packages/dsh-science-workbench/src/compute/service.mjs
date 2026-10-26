import { windows, localRuntimeDefaults, protectControlDirectory } from '../platform.mjs';
import { createHmac, randomBytes, randomUUID } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync, existsSync, realpathSync, lstatSync } from 'node:fs';
import { join, resolve, relative, delimiter } from 'node:path';
import { schemas, validate } from '../contracts.mjs';
import { hash, now, fail } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';
import { resourcePath } from '../executor.mjs';
import { mediaTypeFor, blobLimit, inspectExternal } from '../artifact-files.mjs';
import { VersionPolicy } from '../version-check.mjs';
import { version } from '../version.mjs';
import { LocalBackend } from './local.mjs';
import { WSLBackend } from './wsl.mjs';
import { SSHBackend } from './ssh.mjs';
import { SlurmBackend } from './slurm.mjs';
import { ColabBackend } from './colab.mjs';
import { cleanMetrics } from './monitor.mjs';
import { createSSHConfiguration, deploySSHRunner } from './ssh-setup.mjs';
import { checkGrant, grantValid, runtime, safeOutput, terminalStates, trustedUser, workspaceBoundary, observeHealth } from './policy.mjs';

const canonical=value=>JSON.stringify(sort(value));
function sort(value){return Array.isArray(value)?value.map(sort):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(k=>[k,sort(value[k])])):value;}
const cleanRecord=record=>Object.fromEntries(Object.entries(record).filter(([k])=>!['inputs','code','fixed_files'].includes(k)));
const outputMediaType=mediaTypeFor;
export class ComputeService{
  constructor(service,config={},{adapters={},clock=Date.now}={}){
    for(const k of Object.keys(config))if(!['backends','local_runtime_roots','local_executables'].includes(k))fail('SCIENCE_COMPUTE_CONFIG_UNKNOWN:'+k);
    this.service=service;this.store=service.store;this.config=config;this.clock=clock;this.adapters=new Map(Object.entries(adapters));this.versionPolicies=new Map();this.inflightSubmissions=new Set();this.sshSetups=new Map();this.polling=false;this.closed=false;
    const dir=join(this.store.root,'compute');mkdirSync(dir,{recursive:true,mode:0o700});protectControlDirectory(dir,service.config?.python);this.directory=dir;this.keyPath=join(dir,'permit.key');
    if(!existsSync(this.keyPath))writeFileSync(this.keyPath,randomBytes(32),{flag:'wx',mode:0o600});this.key=readFileSync(this.keyPath);
    const defaults=localRuntimeDefaults(service.config?.python,service.config?.r);
    const initial=[{id:'compute-backend-local',type:'local',name:windows?'Local Windows supervised':'Local Linux supervised',executables:config.local_executables??defaults.executables,runtime_roots:config.local_runtime_roots??defaults.runtime_roots,paid:false},...(config.backends??[])];
    for(const b of initial){validate(schemas['compute-backend-config'],b);
      const prior=this.store.db.prepare("SELECT project FROM records WHERE id=? AND kind='compute-backend'").get(b.id);
      if(!prior)this.store.create('compute-backend',{project:'COMPUTE_CONFIGURATION',session:'TRUSTED_CONFIGURATION'},{...b,status:'REGISTERED',capabilities:{enforcement:{}},configuredBy:'TRUSTED_CONFIGURATION'},b.id);
      else if(windows&&b.id==='compute-backend-local'){
        const old=this.backend(b.id);
        if(old.name==='Local Linux supervised'&&old.configuredBy==='TRUSTED_CONFIGURATION')this.store.update(b.id,'COMPUTE_CONFIGURATION',{...b,status:'REGISTERED',capabilities:{enforcement:{}}},'platform-migration');
      }
    }
    // One host owns Store. Persisted jobs retain their reservations on restart;
    // UNKNOWN is never converted to a new submission.
    this.timer=setInterval(()=>this.tick().catch(()=>{}),1000);this.timer.unref();
  }
  defaultBackend(scope){return this.service.windowsRuntime?.defaultBackend(scope)??'compute-backend-local';}
  localTarget(backend){return ['local','wsl'].includes(backend.type);}
  signingKey(backend){return this.localTarget(backend)?this.key:readFileSync(backend.permit_key_path);}
  backend(id){return this.store.get(id,'COMPUTE_CONFIGURATION','compute-backend');}
  list(){return this.store.all('COMPUTE_CONFIGURATION','compute-backend').map(({id,type,name,status,capabilities,external_limits,probeAt})=>({id,type,name,status,capabilities,external_limits,probeAt,requestable:true,usable:status==='PROBED'&&!this.revocationPending(id),revocationPending:this.revocationPending(id),liveValidation:'NOT_RUN_UNLESS_RECORDED'}));}
  requestBackend(scope,args){validate(schemas['compute-backend-request'],args);const record=this.store.create('compute-backend-request',scope,{...args,status:'AWAITING_USER_CONFIGURATION'});return {...record,workbench:`/science?session=${encodeURIComponent(scope.session)}#${record.id}`,nextStep:args.type==='ssh'?'Open the SSH setup card. Reuse the exact existing local SSH alias (for example PI), then connect and install the packaged runner. OpenSSH uses local identity references or ssh-agent; never request private key contents.':'Configure this request in the Science view.'};}
  configureBackend(scope,id,config,actor){
    trustedUser(actor);validate(schemas['compute-backend-config'],config);const request=this.store.get(id,scope.project,'compute-backend-request');
    if(config.type!==request.type||request.alias&&config.alias!==request.alias)fail('SCIENCE_BACKEND_TYPE_MISMATCH');
    const bid='compute-backend-'+randomUUID();return this.store.create('compute-backend',{project:'COMPUTE_CONFIGURATION',session:'TRUSTED_CONFIGURATION'},{...config,name:request.name,status:'REGISTERED',capabilities:{enforcement:{}},configuredBy:actor.identity,ownerProject:scope.project},bid);
  }
  async setupSSH(scope,requestId,{alias},actor,options={}){
    trustedUser(actor);workspaceBoundary(this.store.root,scope.root);
    const request=this.store.get(requestId,scope.project,'compute-backend-request');if(request.type!=='ssh')fail('SCIENCE_SSH_REQUEST_REQUIRED');
    const pending=this.sshSetups.get(requestId);if(pending)return pending;
    const task=this.applySSHSetup(scope,request,alias??request.alias,actor,options);this.sshSetups.set(requestId,task);
    try{return await task;}finally{this.sshSetups.delete(requestId);}
  }
  async applySSHSetup(scope,request,alias,actor,{configuration={},deployment={}}={}){
    let backend=this.store.all('COMPUTE_CONFIGURATION','compute-backend').find(b=>b.request_id===request.id&&b.ownerProject===scope.project);
    if(backend&&backend.alias!==alias)fail('SCIENCE_SSH_SETUP_ALIAS_CHANGED_CREATE_REQUEST');
    if(!backend){
      const id='compute-backend-'+randomUUID(),config=createSSHConfiguration({...configuration,alias,backendId:id,directory:this.directory},actor);
      backend=this.store.create('compute-backend',{project:'COMPUTE_CONFIGURATION',session:'TRUSTED_CONFIGURATION'},
        {...config,name:request.name,status:'REGISTERED',capabilities:{enforcement:{}},configuredBy:actor.identity,ownerProject:scope.project,request_id:request.id},id);
    }
    const attempt=this.store.create('compute-backend-setup',scope,{request_id:request.id,backend_id:backend.id,alias,status:'INSTALLING',decidedBy:actor.identity});
    try{
      const installed=await deploySSHRunner(backend,actor,deployment);
      backend=this.store.update(backend.id,'COMPUTE_CONFIGURATION',installed,'trusted-compute');this.adapters.delete(backend.id);
      if(!this.grants(scope,backend.id).some(g=>['connect','probe'].every(op=>g.terms.operations.includes(op)))){
        const terms={backend_id:backend.id,operations:['connect','probe'],input_ids:[],output_paths:[],resources:{cpus:1,memory_mb:256,gpus:0,disk_mb:16},
          max_concurrent:1,max_plot_seconds:300,unbounded_analysis:false,max_analysis_seconds:300,health_interval_seconds:60,
          expires_at:new Date(this.clock()+3600000).toISOString(),required_enforcement:[],data_labels:['PUBLIC','SYNTHETIC'],network_destinations:[],cost_usd:0};
        const grant=this.requestGrant(scope,terms);this.approveGrant(scope,grant.id,actor);
      }
      const result=await this.probe(scope,backend.id);
      this.store.update(attempt.id,scope.project,{status:'READY',ended:now(),capabilities:result.capabilities},'trusted-compute');
      return {backendId:backend.id,alias,status:'READY',capabilities:result.capabilities,execution:'REQUIRES_PROJECT_EXECUTION_GRANT_AND_CODE_REVIEW'};
    }catch(error){this.store.update(attempt.id,scope.project,{status:'FAILED',ended:now(),error:String(error.message).slice(0,2000)},'trusted-compute');throw error;}
  }
  adapter(id){
    if(this.adapters.has(id))return this.adapters.get(id);
    const b=this.backend(id);let a;
    if(b.type==='local'){
      const policyPath=join(this.directory,b.id==='compute-backend-local'?'local-policy.json':b.id+'.policy.json'),runnerRoot=join(this.directory,b.id==='compute-backend-local'?'runner':b.id+'-runner');mkdirSync(runnerRoot,{recursive:true,mode:0o700});
      const policy={backend_id:b.id,type:'local',state_root:runnerRoot,key_path:this.keyPath,executables:b.executables,runtime_roots:b.runtime_roots,revoked_grants:this.store.db.prepare("SELECT json_extract(data,'$.grant_id') AS id FROM records WHERE kind='compute-revocation'").all().map(r=>r.id)};
      writeFileSync(policyPath,canonical(policy),{mode:0o600});a=new LocalBackend({...b,policy_path:policyPath,runner_executable:this.service.config?.python});
    }else if(b.type==='wsl')a=new WSLBackend(b,{key:this.key});else if(b.type==='ssh')a=new SSHBackend(b);else if(b.type==='slurm')a=new SlurmBackend(b);else if(b.type==='colab')a=new ColabBackend(b);else fail('UNSUPPORTED_BACKEND');
    this.adapters.set(id,a);return a;
  }
  grants(scope,id){return this.store.all(scope.project,'compute-grant').filter(g=>g.terms.backend_id===id&&!this.store.all(scope.project,'compute-revocation').some(r=>r.grant_id===g.id)&&grantValid(g,this.clock()));}
  requireOperation(scope,backendId,operation,job){
    const b=this.backend(backendId);if(b.ownerProject&&b.ownerProject!==scope.project)fail('SCIENCE_COMPUTE_BACKEND_PROJECT_SCOPE');
    if(['cancel','cleanup'].includes(operation)&&job){if(job.project!==scope.project)fail('SCIENCE_COMPUTE_JOB_PROJECT_SCOPE');return {cleanupOnly:true};}
    const jobSpec=job?this.store.get(job.plan_id,scope.project,'compute-plan').spec:null;
    const grant=this.grants(scope,backendId).find(g=>g.terms.operations.includes(operation)&&(!jobSpec||(jobSpec.input_ids.every(id=>g.terms.input_ids.includes(id))&&jobSpec.output_paths.every(p=>g.terms.output_paths.includes(p)))));if(!grant)fail('SCIENCE_COMPUTE_OPERATION_NOT_AUTHORIZED:'+operation);
    return grant;
  }
  async probe(scope,id){this.requireOperation(scope,id,'probe');if(this.backend(id).type!=='local')this.requireOperation(scope,id,'connect');const result=await this.adapter(id).probe();if(['ssh','slurm'].includes(this.backend(id).type)&&result.runner_version!=='compute-runner/3')fail('SCIENCE_COMPUTE_RUNNER_UPGRADE_REQUIRED');return this.store.update(id,'COMPUTE_CONFIGURATION',{status:'PROBED',capabilities:result.capabilities,external_limits:result.external_limits??null,probeAt:now(),probeEvidence:result},'trusted-compute');}
  requestGrant(scope,terms){validate(schemas['compute-grant'],terms);this.backend(terms.backend_id);terms.output_paths.forEach(safeOutput);for(const id of terms.input_ids)this.store.get(id,scope.project,'artifact');return this.store.create('compute-grant-request',scope,{terms,termsHash:payloadHash(terms),status:'AWAITING_USER_APPROVAL'});}
  approveGrant(scope,id,actor){trustedUser(actor);workspaceBoundary(this.store.root,scope.root);const r=this.store.get(id,scope.project,'compute-grant-request');validate(schemas['compute-grant'],r.terms);if(r.termsHash!==payloadHash(r.terms)||Date.parse(r.terms.expires_at)<=this.clock()||!Number.isFinite(Date.parse(r.terms.expires_at)))fail('SCIENCE_INVALID_COMPUTE_GRANT');return this.store.create('compute-grant',scope,{terms:r.terms,termsHash:r.termsHash,request_id:id,status:'ACTIVE',decidedBy:actor.identity});}
  async connectBrowser(scope,id){this.requireOperation(scope,id,'connect');if(this.backend(id).type!=='colab')fail('UNSUPPORTED: browser connection only applies to Colab');return this.adapter(id).connectBrowser();}
  async revokeGrant(scope,id,actor){
    trustedUser(actor);const grant=this.store.get(id,scope.project,'compute-grant'),backend=this.backend(grant.terms.backend_id);
    this.store.create('compute-revocation',scope,{grant_id:id,decidedBy:actor.identity,status:'REVOKED'});
    let control=this.store.all(scope.project,'compute-revocation-control').findLast(r=>r.grant_id===id);
    if(!control)control=this.store.create('compute-revocation-control',scope,{grant_id:id,backend_id:backend.id,status:'PENDING',attempts:0,next_attempt_at:this.clock(),remote_acknowledged:false});
    else control=this.store.update(control.id,scope.project,{status:'PENDING',attempts:0,next_attempt_at:this.clock()},'trusted-compute');
    return this.retryRevocation(control);
  }
  async retryRevocation(control){
    const scope={project:control.project,session:control.session},backend=this.backend(control.backend_id);
    try{
      let acknowledged=control.remote_acknowledged;
      if(!acknowledged&&backend.type==='local'){
        const path=join(this.directory,backend.id==='compute-backend-local'?'local-policy.json':backend.id+'.policy.json');
        if(existsSync(path)){const p=JSON.parse(readFileSync(path));p.revoked_grants=[...new Set([...(p.revoked_grants??[]),control.grant_id])];writeFileSync(path,canonical(p),{mode:0o600});}
      }
      if(!acknowledged&&backend.type==='colab')acknowledged=true; // No admitted Colab execution is supported.
      else if(!acknowledged){
        const unsigned={backend_id:backend.id,project:scope.project,grant_id:control.grant_id,action:'REVOKE',nonce:control.id};
        const signature=createHmac('sha256',this.signingKey(backend)).update(canonical(unsigned)).digest('hex');
        const response=await this.adapter(backend.id).revoke({...unsigned,signature});
        validate({type:'object',properties:{status:{const:'REVOKED'},backend_id:{const:backend.id},grant_id:{const:control.grant_id}},required:['status','backend_id','grant_id'],additionalProperties:false},response);
        acknowledged=true;
      }
      this.store.update(control.id,scope.project,{remote_acknowledged:acknowledged},'trusted-compute');
      const jobs=this.store.all(scope.project,'compute-job').filter(j=>(j.grant_id===control.grant_id||j.upload_grant_id===control.grant_id)&&j.reservation!=='RELEASED');
      await Promise.allSettled(jobs.map(j=>this.cancel(scope,j.id)));
      const pending=jobs.filter(j=>this.getJob(scope,j.id).reservation!=='RELEASED');
      if(pending.length)throw Error('SCIENCE_REVOCATION_CLEANUP_NOT_CONFIRMED:'+pending.map(j=>j.id).join(','));
      return this.store.update(control.id,scope.project,{status:'CONFIRMED',remote_acknowledged:acknowledged,ended:now(),next_attempt_at:Number.MAX_SAFE_INTEGER},'trusted-compute');
    }catch(e){
      const attempts=(control.attempts??0)+1;
      return this.store.update(control.id,scope.project,{status:attempts>=5?'MANUAL_RECOVERY_REQUIRED':'PENDING',attempts,error:String(e.message).slice(0,1000),next_attempt_at:attempts>=5?Number.MAX_SAFE_INTEGER:this.clock()+Math.min(900,Math.max(backend.type==='slurm'?120:1,2**attempts))*1000},'trusted-compute');
    }
  }
  revocationPending(backendId){return Boolean(this.store.db.prepare("SELECT id FROM records WHERE kind='compute-revocation-control' AND json_extract(data,'$.backend_id')=? AND json_extract(data,'$.status')!='CONFIRMED' LIMIT 1").get(backendId));}

  labelData(scope,id,label,actor,sourceRef){trustedUser(actor);if(!['PUBLIC','SYNTHETIC','PRIVATE','UNKNOWN'].includes(label))fail('SCIENCE_DATA_LABEL_INVALID');if(typeof sourceRef!=='string'||!sourceRef.trim()||sourceRef.length>2000)fail('SCIENCE_DATA_SOURCE_MARKER_REQUIRED');const a=this.store.get(id,scope.project,'artifact');return this.store.create('compute-data-label',scope,{artifact_id:id,sha256:a.sha256,label,source_reference:sourceRef,decidedBy:actor.identity});}
  registerCode(scope,args){validate(schemas['compute-code'],args);if(args.recipe_id)this.store.get(args.recipe_id,scope.project,'analysis-recipe');return this.store.create('compute-code',scope,{...args,code_hash:hash(args.code),job_kind:args.recipe_id?'plot':'analysis',reviewStatus:'PENDING'});}
  reviewCode(scope,id,actor,jobKind='analysis'){trustedUser(actor);const c=this.store.get(id,scope.project,'compute-code');if(!['analysis','plot'].includes(jobKind)||c.recipe_id&&jobKind!=='plot')fail('SCIENCE_TRUSTED_JOB_CLASSIFICATION_REQUIRED');return this.store.create('compute-code-review',scope,{code_id:id,code_hash:c.code_hash,recipe_id:c.recipe_id??null,job_kind:jobKind,verdict:'SECURITY_REVIEWED',reviewedBy:actor.identity,scientific_verdict:'NOT_RUN'});}
  reviewed(scope,code){const r=this.store.all(scope.project,'compute-code-review').findLast(r=>r.code_id===code.id&&r.code_hash===code.code_hash&&r.recipe_id===(code.recipe_id??null)&&r.verdict==='SECURITY_REVIEWED');if(!r)fail('SCIENCE_CODE_REVIEW_REQUIRED');return r;}
  dataLabels(scope,inputs){return inputs.map(a=>this.store.all(scope.project,'compute-data-label').findLast(l=>l.artifact_id===a.id&&l.sha256===a.sha256)?.label??'UNKNOWN');}
  authorizeModelPayload(scope,payload,destination){
    // Classify the exact outgoing context, including embedded code, questions,
    // source metadata and repairs. Declared input IDs alone cannot bound it.
    const bytes=Buffer.from(canonical(payload)),sha256=hash(bytes);
    const artifact=this.store.all(scope.project,'artifact').find(a=>a.sha256===sha256&&a.source?.kind==='managed-model-payload'&&a.source.destination===destination)??this.store.artifact(scope,{name:'model-payload/'+sha256+'.json',bytes,mediaType:'application/json',source:{kind:'managed-model-payload',destination},notes:'Exact outgoing model context; requires trusted data classification and a scoped upload grant.'});
    const label=this.dataLabels(scope,[artifact])[0];
    if(!['PUBLIC','SYNTHETIC'].includes(label))fail('SCIENCE_CLOUD_PAYLOAD_CLASSIFICATION_REQUIRED:'+artifact.id);
    const grant=this.grants(scope,'compute-backend-local').find(g=>['upload','network'].every(op=>g.terms.operations.includes(op))&&g.terms.input_ids.includes(artifact.id)&&g.terms.data_labels.includes(label)&&g.terms.network_destinations.includes(destination)&&g.terms.cost_usd===0);
    if(!grant)fail('SCIENCE_MODEL_PAYLOAD_UPLOAD_NOT_AUTHORIZED:'+artifact.id+':'+destination);
    return {artifact_id:artifact.id,sha256,destination,grant_id:grant.id};
  }
  wire(scope,spec,code){return {...spec,inputs:spec.input_hashes.map((a,i)=>{const artifact=this.store.get(a.id,scope.project,'artifact');if(artifact.sha256!==a.sha256||artifact.bytes!==a.bytes)fail('SCIENCE_COMPUTE_INPUT_CHANGED');
    if(artifact.storage?.kind==='external'){if(this.backend(spec.backend_id).type!=='local')fail('SCIENCE_EXTERNAL_INPUT_LOCAL_BACKEND_REQUIRED');this.store.verifyArtifact(artifact);return {...a,label:spec.data_labels[i],external:artifact.storage};}
    const bytes=this.store.readBlob(a.sha256);return {...a,label:spec.data_labels[i],base64:bytes.toString('base64')};}),...code.fixed_files?{fixed_files:code.fixed_files,argv:code.argv}:{}};}
  authorizeComputePayload(scope,payload,backendId){
    const bytes=Buffer.from(canonical(payload)),sha256=hash(bytes);
    // The authorization evidence covers the entire wire, so several individually
    // bounded input blobs can exceed the per-artifact inline limit after base64.
    // Keep that exact, hash-locked evidence in managed storage rather than dropping
    // inputs from the authorization snapshot or raising the general blob limit.
    if(bytes.length>256*1024*1024)fail('SCIENCE_COMPUTE_PAYLOAD_LIMIT_256MB');
    let artifact=this.store.all(scope.project,'artifact').find(a=>a.sha256===sha256&&a.source?.kind==='managed-compute-payload'&&a.source.backend_id===backendId);
    if(!artifact){
      let content={bytes};
      if(bytes.length>blobLimit){
        const directory=join(this.directory,'payloads');mkdirSync(directory,{recursive:true,mode:0o700});
        if(lstatSync(directory).isSymbolicLink()||realpathSync(directory)!==directory)fail('SCIENCE_UNSAFE_COMPUTE_PAYLOAD_STORAGE');
        const path=join(directory,sha256+'.json');
        try{writeFileSync(path,bytes,{flag:'wx',mode:0o600});}catch(e){if(e.code!=='EEXIST')throw e;}
        const storage={kind:'external',root:this.store.root,path:'compute/payloads/'+sha256+'.json'};
        inspectExternal(storage,{expected:{sha256,bytes:bytes.length}});
        content={external:{sha256,bytes:bytes.length,storage}};
      }
      artifact=this.store.artifact(scope,{name:'compute-payload/'+sha256+'.json',...content,mediaType:'application/json',source:{kind:'managed-compute-payload',backend_id:backendId},notes:'Entire outgoing data payload, including embedded code, fixed results and metadata; classify and authorize upload before any transfer.'});
    }
    this.store.verifyArtifact(artifact);
    const label=this.dataLabels(scope,[artifact])[0];
    if(!['PUBLIC','SYNTHETIC'].includes(label))fail('SCIENCE_COMPUTE_PAYLOAD_CLASSIFICATION_REQUIRED:'+artifact.id);
    const grant=this.grants(scope,backendId).find(g=>g.terms.operations.includes('upload')&&g.terms.input_ids.includes(artifact.id)&&g.terms.data_labels.includes(label)&&g.terms.cost_usd===0);
    if(!grant)fail('SCIENCE_COMPUTE_PAYLOAD_UPLOAD_NOT_AUTHORIZED:'+artifact.id);
    return {artifact_id:artifact.id,sha256,label,grant_id:grant.id};
  }
  async versionGate(scope,backend,code,args){
    if(backend.type==='local')return this.service.versions.gate(scope,{language:code.language,code:code.builtin?'':code.code,packages:code.packages??[],checkId:args.check_id,taskId:code.version_task_id??args.workflow_id??code.id});
    this.requireOperation(scope,backend.id,'probe');this.requireOperation(scope,backend.id,'connect');
    return this.versionPolicy(backend).gate(scope,{language:code.language,code:code.builtin?'':code.code,packages:code.packages??[],checkId:args.check_id,taskId:code.version_task_id??args.workflow_id??code.id,role:args.role??'COMPUTE'});
  }
  versionPolicy(backend){
    if(backend.type==='local')return this.service.versions;
    if(!this.versionPolicies.has(backend.id)){
      const v=new VersionPolicy(this.service);v.backendId=backend.id;
      v.probe=(sc,language,packages=[],executable,overrides={},role='COMPUTE')=>{
        const execution=v.execution(sc,language,role);
        return this.remoteEnvironment(sc,backend.id,language,packages,executable??execution.executable,{...execution.env,...overrides},role);
      };
      if(backend.type==='wsl'){
        v.process=(sc,request)=>this.adapter(backend.id).software(request);
        v.isAbsolute=value=>typeof value==='string'&&value.startsWith('/')&&!value.includes('\\');
      }
      this.versionPolicies.set(backend.id,v);
    }
    return this.versionPolicies.get(backend.id);
  }

  async plan(scope,args){
    validate(schemas['compute-job-plan'],args);workspaceBoundary(this.store.root,scope.root);this.assertExecutable(scope,args.workflow_id);
    const backend=this.backend(args.backend_id);if(this.revocationPending(backend.id))return {status:'BLOCKED',missing:['SCIENCE_REMOTE_REVOCATION_OR_CLEANUP_PENDING'],sideEffects:'NONE'};if(this.store.db.prepare("SELECT id FROM records WHERE kind='compute-job' AND json_extract(data,'$.backend_id')=? AND json_extract(data,'$.health.status') IN ('MONITORING_UNAVAILABLE','BACKEND_TERMINATED') AND json_extract(data,'$.reservation')!='RELEASED' LIMIT 1").get(backend.id))return {status:'BLOCKED',missing:['MONITORING_UNAVAILABLE'],sideEffects:'NONE'};const code=this.store.get(args.code_id,scope.project,'compute-code');
    if((args.recipe_id??null)!==(code.recipe_id??null))fail('SCIENCE_COMPUTE_CODE_RECIPE_MISMATCH');
    const codeReview=this.store.all(scope.project,'compute-code-review').findLast(r=>r.code_id===code.id&&r.code_hash===code.code_hash),jobKind=code.builtin?code.job_kind:codeReview?.job_kind??code.job_kind;
    const rt=runtime(jobKind,args.runtime_mode,args.wall_time_seconds);args.output_paths.forEach(safeOutput);
    const inputs=args.input_ids.map(id=>this.store.get(id,scope.project,'artifact'));for(const a of inputs)this.store.verifyArtifact(a);
    if(backend.type!=='local'&&inputs.some(a=>a.storage?.kind==='external'))return {status:'BLOCKED',missing:['SCIENCE_EXTERNAL_INPUT_LOCAL_BACKEND_REQUIRED'],sideEffects:'NONE'};
    const spec={...args,...rt,execution_version:version,runner_version:'compute-runner/3',python_defaults:code.language==='python'?'matplotlib-svg/1':null,project:scope.project,session:scope.session,code:code.code,code_hash:code.code_hash,language:code.language,packages:code.packages??[],input_hashes:inputs.map(a=>({id:a.id,sha256:a.sha256,bytes:a.bytes})),data_labels:this.dataLabels(scope,inputs)};
    const available=this.grants(scope,backend.id);const grant=available.find(g=>{try{checkGrant(g,spec,backend,this.clock());return true;}catch{return false;}})??available[0];
    const missing=[];let limits;
    try{limits=checkGrant(grant??{},spec,backend,this.clock());}catch(e){missing.push(e.message);}
    try{this.reviewed(scope,code);}catch(e){missing.push(e.message);}
    if(missing.length)return {status:'BLOCKED',missing,spec:cleanRecord(spec),sideEffects:'NONE'};
    if(!this.localTarget(backend))try{const preflight={...spec};delete preflight.check_id;this.authorizeComputePayload(scope,this.wire(scope,preflight,code),backend.id);}catch(e){return {status:'BLOCKED',missing:[e.message],spec:cleanRecord(spec),sideEffects:'NONE',...(args.check_id?{check_id:args.check_id}:{})};}
    this.requireOperation(scope,backend.id,'probe');const gate=await this.versionGate(scope,backend,code,args);if(gate.status!=='READY')return {status:gate.status,check_id:gate.id,software:gate.software};
    this.adapter(backend.id).validatePlan(spec);
    const executable=gate.lockedEnvironment.executorPath??gate.lockedEnvironment.identity.path;
    const executionEnv=this.localTarget(backend)?this.versionPolicy(backend).execution(scope,code.language).env??{}:backend.environment_env??{};
    // R's selected user library augments the measured search path. Preserve
    // that whole path when the job's isolated HOME has no default libraries.
    const environment={fingerprint:gate.lockedEnvironment.fingerprint,locked:gate.lockedEnvironment,executable,executable_hash:gate.lockedEnvironment.identity.sha256,env:{...executionEnv,...code.language==='r'?{R_LIBS_USER:(gate.lockedEnvironment.libraryPaths??[]).join(backend.type==='local'?delimiter:':')}:{}}};
    const full={...spec,code_review_id:codeReview.id,environment,check_id:gate.id,health_interval_seconds:limits.health_interval_seconds,grant_id:grant.id,external_limits:backend.external_limits??null};
    let transferEvidence=null;
    if(!this.localTarget(backend))try{transferEvidence=this.authorizeComputePayload(scope,this.wire(scope,full,code),backend.id);}catch(e){return {status:'BLOCKED',missing:[e.message],check_id:gate.id,spec:cleanRecord(full),sideEffects:'METADATA_ONLY; NO_SCIENTIFIC_JOB_OR_DATA_SUBMIT'};}
    const snapshot=this.store.create('compute-plan',scope,{spec:full,spec_hash:payloadHash(full),transfer_evidence:transferEvidence,status:'READY',scientific_review:'NOT_RUN'});
    return {...snapshot,spec:cleanRecord(full)};
  }
  getJob(scope,id){return this.store.get(id,scope.project,'compute-job');}
  async submit(scope,planId,signal){
    const operation=()=>this.submitPlan(scope,planId,signal);
    return this.service.runtime?this.service.runtime.withRecord(scope,planId,operation):operation();
  }
  async submitPlan(scope,planId,signal){
    signal?.throwIfAborted();const plan=this.store.get(planId,scope.project,'compute-plan');workspaceBoundary(this.store.root,scope.root);this.assertExecutable(scope,plan.spec.workflow_id);
    if(plan.spec.session!==scope.session||plan.spec_hash!==payloadHash(plan.spec))fail('SCIENCE_IMMUTABLE_PLAN_MISMATCH');
    const spec=plan.spec,b=this.backend(spec.backend_id),code=this.store.get(spec.code_id,scope.project,'compute-code');const review=this.reviewed(scope,code);if(review.id!==spec.code_review_id||!code.builtin&&review.job_kind!==spec.job_kind)fail('SCIENCE_CODE_REVIEW_OR_CLASSIFICATION_CHANGED');
    if(code.code_hash!==spec.code_hash||hash(code.code)!==spec.code_hash)fail('SCIENCE_COMPUTE_CODE_CHANGED');
    const existing=this.store.all(scope.project,'compute-job').find(j=>j.backend_id===b.id&&j.idempotency_key===spec.idempotency_key);
    if(existing){if(existing.plan_hash!==plan.spec_hash)fail('SCIENCE_COMPUTE_IDEMPOTENCY_CONFLICT');return existing;}
    const grant=this.grants(scope,b.id).find(g=>g.id===spec.grant_id);checkGrant(grant??{},spec,b,this.clock());
    const gate=await this.versionGate(scope,b,code,{...spec,check_id:spec.check_id});if(gate.status!=='READY')return {status:gate.status,check_id:gate.id};if(gate.lockedEnvironment.fingerprint!==spec.environment.fingerprint)fail('SCIENCE_COMPUTE_ENVIRONMENT_CHANGED');
    signal?.throwIfAborted();
    const labels=this.dataLabels(scope,spec.input_hashes.map(a=>this.store.get(a.id,scope.project,'artifact')));if(payloadHash(labels)!==payloadHash(spec.data_labels))fail('SCIENCE_COMPUTE_DATA_CLASSIFICATION_CHANGED');
    const wire=this.wire(scope,spec,code),wireHash=payloadHash(wire);
    const transferEvidence=this.localTarget(b)?null:this.authorizeComputePayload(scope,wire,b.id);
    if(transferEvidence&&transferEvidence.artifact_id!==plan.transfer_evidence?.artifact_id)fail('SCIENCE_COMPUTE_PAYLOAD_CHANGED');
    const jobId='compute-job-'+randomUUID();let job;
    this.store.db.exec('BEGIN IMMEDIATE');
    try{
      // Revalidate after every await, inside the atomic reservation transaction.
      checkGrant(this.grants(scope,b.id).find(g=>g.id===grant.id)??{},spec,this.backend(b.id),this.clock());
      this.assertExecutable(scope,spec.workflow_id);if(this.reviewed(scope,code).id!==spec.code_review_id)fail('SCIENCE_CODE_REVIEW_OR_CLASSIFICATION_CHANGED');
      if(this.revocationPending(b.id))fail('SCIENCE_REMOTE_REVOCATION_OR_CLEANUP_PENDING');
      if(b.type!=='local')this.requireOperation(scope,b.id,'connect');if(!this.localTarget(b))this.authorizeComputePayload(scope,wire,b.id);
      const raced=this.store.all(scope.project,'compute-job').find(j=>j.backend_id===b.id&&j.idempotency_key===spec.idempotency_key);if(raced){this.store.db.exec('COMMIT');if(raced.plan_hash!==plan.spec_hash)fail('SCIENCE_COMPUTE_IDEMPOTENCY_CONFLICT');return raced;}
      const projects=this.store.db.prepare("SELECT DISTINCT project FROM records WHERE kind='compute-job'").all();
      const active=projects.flatMap(p=>this.store.all(p.project,'compute-job')).filter(j=>j.backend_id===b.id&&j.reservation!=='RELEASED');
      if(active.some(j=>['MONITORING_UNAVAILABLE','BACKEND_TERMINATED'].includes(j.health?.status)))fail('MONITORING_UNAVAILABLE: no new admissions');
      if(active.length>=Math.min(b.max_concurrent??2,grant.terms.max_concurrent))fail('SCIENCE_COMPUTE_CONCURRENCY_EXCEEDED');
      for(const [k,v] of Object.entries(b.capabilities.available_resources??{}))if(active.reduce((n,j)=>n+j.resources[k],0)+spec.resources[k]>v)fail('SCIENCE_COMPUTE_BACKEND_RESOURCE_RESERVATION_EXCEEDED:'+k);
      const owned=active.filter(j=>j.grant_id===grant.id);
      for(const [k,v] of Object.entries(spec.resources))if(owned.reduce((n,j)=>n+j.resources[k],0)+v>grant.terms.resources[k])fail('SCIENCE_COMPUTE_RESOURCE_RESERVATION_EXCEEDED:'+k);
      job=this.store.create('compute-job',scope,{backend_id:b.id,grant_id:grant.id,upload_grant_id:transferEvidence?.grant_id??null,plan_id:planId,plan_hash:plan.spec_hash,spec_hash:wireHash,idempotency_key:spec.idempotency_key,resources:spec.resources,status:'SUBMITTING',remote_id:null,health_interval_seconds:spec.health_interval_seconds,next_poll_at:this.clock(),scientific_review:'NOT_RUN',reservation:'HELD',outputs:[]},jobId);this.store.db.exec('COMMIT');
    }catch(e){if(this.store.db.isTransaction)this.store.db.exec('ROLLBACK');throw e;}
    try{
      const signingKey=this.signingKey(b);
      const unsigned={job_id:jobId,spec_hash:wireHash,backend_id:b.id,project:scope.project,grant_id:grant.id,resources:grant.terms.resources,output_paths:spec.output_paths,data_labels:grant.terms.data_labels,unbounded_analysis:grant.terms.unbounded_analysis,admit_until:Math.floor(this.clock()/1000)+60,...transferEvidence?{upload_grant_id:transferEvidence.grant_id,outbound_payload_label:transferEvidence.label,outbound_payload_hash:transferEvidence.sha256}:{}};
      const permit={...unsigned,signature:createHmac('sha256',signingKey).update(canonical(unsigned)).digest('hex')};
      this.inflightSubmissions.add(job.id);
      const response=await this.adapter(b.id).submit(wire,permit);if(!response.remote_id)fail('SCIENCE_SUBMIT_REMOTE_ID_MISSING');const accepted=this.store.update(job.id,scope.project,{status:'SUBMITTED',reservation:'HELD',remote_id:response.remote_id,submitted:now(),binding:this.adapter(b.id).binding??null},'trusted-compute');return accepted.user_cancel_pending?await this.cancel(scope,job.id):accepted;}
    catch(error){return this.store.update(job.id,scope.project,{status:'SUBMISSION_UNKNOWN',error:String(error.message).slice(0,1000),next_poll_at:this.clock()+spec.health_interval_seconds*1000},'trusted-compute');}
    finally{this.inflightSubmissions.delete(job.id);}
  }
  async reconcile(scope,id){
    const job=this.getJob(scope,id);if(this.inflightSubmissions.has(id))return job;
    const backend=this.backend(job.backend_id),unsigned={action:'CLOSE_ADMISSION',backend_id:backend.id,project:scope.project,job_id:id,spec_hash:job.spec_hash};
    const signature=createHmac('sha256',this.signingKey(backend)).update(canonical(unsigned)).digest('hex');
    const result=await this.adapter(job.backend_id).reconcile(job,{...unsigned,signature});validate(schemas['compute-observation'],result);
    const current=this.getJob(scope,id);if(this.inflightSubmissions.has(id)||current.remote_id&&current.remote_id!==result.remote_id)return current;
    if(result.remote_id)this.store.update(id,scope.project,{remote_id:result.remote_id,status:'SUBMITTED',reservation:'HELD',reconciliation:result},'trusted-compute');
    else{const closed=result.verified_absence===true&&result.admission_closed===true&&result.job_id===id&&result.spec_hash===job.spec_hash&&result.project===scope.project;this.store.update(id,scope.project,{status:closed?'FAILED':'RECOVERY_REQUIRED',reconciliation:result,reservation:closed?'RELEASED':'HELD'},'trusted-compute');}
    return this.getJob(scope,id);
  }
  async pollJobs(backendId,jobs){
    if(!jobs.length)return;
    const backend=this.backend(backendId);if(backend.type==='slurm'&&this.clock()-(backend.last_query_at??-Infinity)<(backend.min_health_interval_seconds??120)*1000)return;
    if(backend.type==='slurm')this.store.update(backendId,'COMPUTE_CONFIGURATION',{last_query_at:this.clock()},'trusted-monitor');
    const result=await this.adapter(backendId).getStatus(jobs);
    for(const job of jobs){
      const o=result.jobs?.[job.id];if(!o||!['SUBMITTED','PENDING','RUNNING','COMPLETING','UNKNOWN','CANCEL_REQUESTED',...terminalStates].includes(o.status))fail('SCIENCE_COMPUTE_STATUS_EVIDENCE_INVALID');
      validate(schemas['compute-observation'],o);
      const confirmed=terminalStates.has(o.status)&&o.supervised===true&&o.termination_confirmed===true&&(o.status!=='COMPLETED'||o.exit_code===0);
      const activity={...o,cpu_active:o.cpu_active===true||Number(o.signals?.CPUUsageNSec)>Number(job.observation?.signals?.CPUUsageNSec??Infinity)};
      const health=observeHealth(job.health,activity,{time:this.clock()});
      this.store.update(job.id,job.project,{observation:o,host_metrics:cleanMetrics(result.host_metrics),health,monitoring_failures:0,status:terminalStates.has(o.status)&&!confirmed?'RECOVERY_REQUIRED':o.status,next_poll_at:this.clock()+job.health_interval_seconds*1000,last_observed:now(),reservation:confirmed?'RELEASED':'HELD',termination_confirmed:confirmed,...this.clock()-(job.summary_at??0)>=900000?{summary_at:this.clock(),summary:{status:o.status,health:health.status,at:now(),maximum_check_interval_seconds:job.health_interval_seconds}}:{}},'trusted-monitor');
    }
  }
  async status(scope,id){const job=this.getJob(scope,id);if(!job.remote_id)return this.reconcile(scope,id);let batch=[job];if(this.backend(job.backend_id).type==='slurm'){const projects=this.store.db.prepare("SELECT DISTINCT project FROM records WHERE kind='compute-job'").all();batch=projects.flatMap(p=>this.store.all(p.project,'compute-job')).filter(j=>j.backend_id===job.backend_id&&j.remote_id&&j.reservation!=='RELEASED');if(!batch.some(j=>j.id===job.id))batch.push(job);}await this.pollJobs(job.backend_id,batch);return this.getJob(scope,id);}
  async logs(scope,id){const job=this.getJob(scope,id);this.requireOperation(scope,job.backend_id,'read',job);const result=await this.adapter(job.backend_id).readLogs(job);validate({type:'object',properties:{stdout:{type:'string',maxLength:20000},stderr:{type:'string',maxLength:5000}},required:['stdout','stderr'],additionalProperties:false},result);this.requireOperation(scope,job.backend_id,'read',job);this.store.update(id,scope.project,{log_snapshot:{...result,sha256:payloadHash(result),captured_at:now(),coverage:'BOUNDED_TAIL; NOT_COMPLETE_LOG',status:'CAPTURED'}},'trusted-compute');return result;}
  async cancel(scope,id){let job=this.getJob(scope,id);this.requireOperation(scope,job.backend_id,'cancel',job);job=this.store.update(id,scope.project,{status:'CANCEL_REQUESTED',user_cancel_pending:true},'trusted-compute');if(!job.remote_id){job=await this.reconcile(scope,id);if(!job.remote_id)return job;}await this.adapter(job.backend_id).cancel(job);await this.pollJobs(job.backend_id,[job]);return this.getJob(scope,id);}
  async collect(scope,id){
    const operation=()=>this.collectOutputs(scope,id);
    return this.service.runtime?this.service.runtime.withRecord(scope,id,operation):operation();
  }
  async collectOutputs(scope,id){
    const job=this.getJob(scope,id),plan=this.store.get(job.plan_id,scope.project,'compute-plan');this.requireOperation(scope,job.backend_id,'download',job);
    if(job.status!=='COMPLETED'||!job.termination_confirmed||job.observation?.exit_code!==0)fail('SCIENCE_COMPUTE_RESULT_NOT_VERIFIED');
    const result=await this.adapter(job.backend_id).collectArtifacts(job);if(result.exit_code!==0||result.termination_confirmed!==true)fail('SCIENCE_COMPUTE_RESULT_NOT_VERIFIED');
    this.requireOperation(scope,job.backend_id,'download',job);
    const names=(result.artifacts??[]).map(a=>a.path);if(payloadHash([...names].sort())!==payloadHash([...plan.spec.output_paths].sort()))fail('SCIENCE_COMPUTE_DECLARED_ARTIFACTS_MISSING');
    let bytesTotal=0,downloadBytes=0;const outputs=[],refs=[],verified=[];
    for(const a of result.artifacts){
      safeOutput(a.path);if(!Number.isSafeInteger(a.bytes)||a.bytes<0||!/^[a-f0-9]{64}$/.test(a.sha256))fail('SCIENCE_COMPUTE_ARTIFACT_HASH_OR_SIZE');bytesTotal+=a.bytes;
      if(bytesTotal>plan.spec.resources.disk_mb*1024*1024)fail('SCIENCE_COMPUTE_ARTIFACT_HASH_OR_SIZE');
      if(a.remote_ref===true){if(a.available!==true)fail('SCIENCE_REMOTE_ARTIFACT_UNAVAILABLE');verified.push({ref:a});continue;}
      const bytes=Buffer.from(a.base64,'base64');downloadBytes+=bytes.length;if(downloadBytes>32*1024*1024||bytes.length!==a.bytes||hash(bytes)!==a.sha256)fail('SCIENCE_COMPUTE_ARTIFACT_HASH_OR_SIZE');verified.push({artifact:a,bytes});
    }
    for(const entry of verified){if(entry.ref){const a=entry.ref;refs.push(this.store.create('compute-remote-artifact',scope,{backend_id:job.backend_id,job_id:id,path:a.path,bytes:a.bytes,sha256:a.sha256,spec_hash:job.spec_hash,version:1,available:true,verified_at:now()}));}else{const {artifact:a,bytes}=entry;outputs.push(this.store.artifact(scope,{name:'compute/'+id+'/'+a.path,bytes,mediaType:outputMediaType(a.path),inputs:plan.spec.input_ids,source:{kind:'managed-compute',job_id:id,backend_id:job.backend_id,remote_path:a.path,spec_hash:job.spec_hash,exit_code:0}}));}}
    this.store.update(id,scope.project,{outputs:outputs.map(a=>a.id),remote_artifact_ids:refs.map(a=>a.id),collection_status:'VERIFIED',scientific_review:'NOT_RUN',collected:now()},'trusted-compute');
    try{await this.logs(scope,id);}catch{this.store.update(id,scope.project,{log_snapshot:{status:'NOT_CAPTURED',reason:'READ_PERMISSION_OR_TRANSPORT_UNAVAILABLE',coverage:'NOT_RUN'}},'trusted-compute');}
    return this.getJob(scope,id);
  }
  evidenceSnapshot(scope,jobIds){
    const records=[...new Set(jobIds)].map(id=>{const job=this.getJob(scope,id),plan=this.store.get(job.plan_id,scope.project,'compute-plan'),code=this.store.get(plan.spec.code_id,scope.project,'compute-code'),review=this.store.get(plan.spec.code_review_id,scope.project,'compute-code-review');if(plan.spec_hash!==payloadHash(plan.spec)||plan.spec_hash!==job.plan_hash)fail('SCIENCE_COMPUTE_EVIDENCE_PLAN_MISMATCH');return {job,plan,code,codeReview:review,remoteArtifacts:(job.remote_artifact_ids??[]).map(id=>this.store.get(id,scope.project,'compute-remote-artifact')),inputLabels:plan.spec.input_hashes.map(a=>({id:a.id,sha256:a.sha256,label:plan.spec.data_labels[plan.spec.input_hashes.indexOf(a)]})),logStatus:job.log_snapshot?.status??'NOT_CAPTURED'};});
    return {format:'science-compute-evidence/1',captured:now(),records,sha256:payloadHash(records),verification:'IMMUTABLE_PLAN_AND_CAPTURED_JOB_METADATA; NOT_EXTERNAL_SIGNATURE_CERTIFICATION',credentialCoverage:'NO_PERMIT_OR_SIGNING_KEY_INCLUDED'};
  }
  async tick(){
    if(this.polling||this.closed)return;this.polling=true;
    try{
      const revocations=this.store.db.prepare("SELECT project FROM records WHERE kind='compute-revocation-control' GROUP BY project").all().flatMap(r=>this.store.all(r.project,'compute-revocation-control')).filter(r=>r.status==='PENDING'&&r.next_attempt_at<=this.clock());
      for(const control of revocations)await this.retryRevocation(control);
      const rows=this.store.db.prepare("SELECT project FROM records WHERE kind='compute-job' GROUP BY project").all();
      const all=rows.flatMap(r=>this.store.all(r.project,'compute-job')).filter(j=>!terminalStates.has(j.status)&&j.next_poll_at<=this.clock());
      for(const backendId of new Set(all.map(j=>j.backend_id))){
        const jobs=all.filter(j=>j.backend_id===backendId);
        try{for(const j of jobs.filter(j=>!j.remote_id))await this.reconcile({project:j.project,session:j.session},j.id);for(const j of jobs.filter(j=>j.remote_id&&(j.user_cancel_pending||this.store.all(j.project,'compute-revocation').some(r=>r.grant_id===j.grant_id||r.grant_id===j.upload_grant_id))))await this.adapter(backendId).cancel(j);await this.pollJobs(backendId,jobs.filter(j=>j.remote_id));}
        catch(e){for(const j of jobs){const failures=(j.monitoring_failures??0)+1,terminated=/BACKEND_TERMINATED|SESSION_OWNERSHIP_CHANGED/.test(e.message);this.store.update(j.id,j.project,{monitoring_failures:failures,health:{status:terminated?'BACKEND_TERMINATED':'MONITORING_UNAVAILABLE',at:this.clock()},...terminated?{status:'RECOVERY_REQUIRED'}:{},error:String(e.message).slice(0,1000),next_poll_at:failures>=5?Number.MAX_SAFE_INTEGER:this.clock()+Math.min(900,j.health_interval_seconds*2**failures)*1000},'trusted-monitor');}}
      }
    }finally{this.polling=false;}
  }
  async wait(scope,id,signal){
    let cancelled=false;
    for(;;){
      if(this.closed)fail('SCIENCE_COMPUTE_MONITOR_DETACHED_JOB_CONTINUES');
      if(signal?.aborted&&!cancelled){cancelled=true;await this.cancel(scope,id);}
      const j=this.getJob(scope,id);if(terminalStates.has(j.status)){if(j.status!=='COMPLETED')fail('SCIENCE_COMPUTE_JOB_'+j.status);return j;}
      if(['RECOVERY_REQUIRED','SUBMISSION_UNKNOWN'].includes(j.status)||j.health?.status==='MONITORING_UNAVAILABLE')fail('SCIENCE_COMPUTE_JOB_REQUIRES_RECONCILIATION');
      await this.tick();await new Promise(r=>setTimeout(r,200));
    }
  }
  async startRun(scope,args,actor){
    this.store.checkPlan(scope,args.planId);
    workspaceBoundary(this.store.root,scope.root);const backendId=args.backendId??this.defaultBackend(scope);
    const grant=this.grants(scope,backendId).find(g=>g.terms.operations.includes('execute'));if(!grant)fail('SCIENCE_COMPUTE_GRANT_MISSING_EXPIRED_OR_REVOKED');
    const code=this.store.all(scope.project,'compute-code').find(c=>!c.builtin&&c.code===args.code&&c.language===args.language&&payloadHash(c.packages??[])===payloadHash(args.packages??[]))??this.registerCode(scope,{language:args.language,code:args.code,packages:args.packages??[]});
    try{this.reviewed(scope,code);}catch{return {id:code.id,codeId:code.id,kind:'compute-code',status:'AWAITING_CODE_REVIEW',workbench:`/science?session=${encodeURIComponent(scope.session)}#${code.id}`};}
    const mode=args.runtimeMode??'bounded',seconds=mode==='unbounded'?args.wallTimeSeconds:args.timeoutMs===undefined?args.wallTimeSeconds??grant.terms.max_analysis_seconds:args.timeoutMs/1000;
    const plan=await this.plan(scope,{backend_id:backendId,code_id:code.id,input_ids:args.inputs??[],output_paths:args.outputs??[],resources:{cpus:1,memory_mb:Math.min(2048,grant.terms.resources.memory_mb),gpus:0,disk_mb:Math.min(64,grant.terms.resources.disk_mb)},runtime_mode:mode,wall_time_seconds:seconds,...args.checkId?{check_id:args.checkId}:{},...args.workflowId?{workflow_id:args.workflowId}:{},idempotency_key:args.idempotencyKey??'run-'+randomUUID()});
    if(plan.status!=='READY')return {...plan,kind:plan.check_id?'software-check':'compute-plan',id:plan.check_id??null,checkId:plan.check_id};
    if(args.planId){if(mode==='unbounded')fail('SCIENCE_LEGACY_PLAN_CANNOT_AUTHORIZE_UNBOUNDED');this.store.authorize(scope,args.planId,{action:'run',resource:args.language,inputs:args.inputs??[],outputs:args.outputs??[],timeoutMs:seconds*1000},true);}
    const job=await this.submit(scope,plan.id);if(!job.id)return job;
    const run=this.store.create('run',scope,{actor,language:args.language,code:args.code,codeId:code.id,inputs:args.inputs??[],declaredOutputs:args.outputs??[],outputs:[],status:job.status,computeJobIds:[job.id],lockedEnvironment:this.store.get(plan.id,scope.project,'compute-plan').spec.environment.locked,dependencyCapture:'IMMUTABLE_DECLARED_INPUTS_IN_ISOLATED_JOB',kernelSemantics:'COLD_MANAGED_CONTEXT; USE_EXPLICIT_ARTIFACTS_BETWEEN_JOBS',reproducibility:'NOT_RUN'});
    const done=(async()=>{try{await this.wait(scope,job.id);await this.collect(scope,job.id);const current=this.getJob(scope,job.id),logs=await this.logs(scope,job.id);this.store.update(run.id,scope.project,{status:'COMPLETED',outputs:current.outputs,stdout:logs.stdout,stderr:logs.stderr,ended:now(),environment:this.store.get(plan.id,scope.project,'compute-plan').spec.environment});}catch(e){const j=this.getJob(scope,job.id);this.store.update(run.id,scope.project,{status:j.status,error:String(e.message),ended:now()});}})();
    this.service.tasks.add(done);done.finally(()=>this.service.tasks.delete(done));return {...run,computeJobId:job.id};
  }
  builtinCode(scope,{spec,request,jobKind,packages}){
    const code=readFileSync(resourcePath(`renderers/${spec.language==='python'?'python/recipe.py':'r/recipe.R'}`),'utf8');
    const recipe=this.store.get(spec.recipeId,scope.project,'analysis-recipe');if(recipe.codeHash!==payloadHash(code))fail('SCIENCE_NATIVE_RECIPE_CHANGED_RE_REGISTER');
    const c=this.store.create('compute-code',scope,{language:spec.language,code,code_hash:hash(code),recipe_id:spec.recipeId,job_kind:jobKind,builtin:true,version_task_id:spec.workflowId??spec.id,packages,fixed_files:{'request.json':JSON.stringify(request)},argv:['/inputs/request.json']});
    this.store.create('compute-code-review',scope,{code_id:c.id,code_hash:c.code_hash,recipe_id:spec.recipeId,verdict:'SECURITY_REVIEWED',reviewedBy:'PACKAGED_FIXED_ADAPTER',scientific_verdict:'NOT_RUN'});return c;
  }
  async executePlot(scope,{spec,data,fixedResults,check,timeoutMs=300000,analysisRuntimeMode,analysisWallTimeSeconds,signal,runId}){
    signal?.throwIfAborted();
    if(!Number.isSafeInteger(timeoutMs)||timeoutMs<1000||timeoutMs>3600000)fail('SCIENCE_PLOT_RUNTIME_INVALID');
    const backendId=spec.backendId??this.defaultBackend(scope),grant=this.grants(scope,backendId).find(g=>g.terms.operations.includes('execute')&&g.terms.input_ids.includes(spec.inputId));
    if(!grant)fail('SCIENCE_COMPUTE_GRANT_MISSING_EXPIRED_OR_REVOKED');
    let resultText=fixedResults;const packages=this.service.plots.dependencies(spec),jobs=[];
    const launch=async(kind,request,outputs,mode,seconds)=>{
      const c=this.builtinCode(scope,{spec,request,jobKind:kind,packages});
      const p=await this.plan(scope,{backend_id:backendId,code_id:c.id,recipe_id:spec.recipeId,input_ids:[spec.inputId],output_paths:outputs,resources:{cpus:1,memory_mb:Math.min(2048,grant.terms.resources.memory_mb),gpus:0,disk_mb:Math.min(64,grant.terms.resources.disk_mb)},runtime_mode:mode,wall_time_seconds:seconds,check_id:check.id,...spec.workflowId?{workflow_id:spec.workflowId}:{},idempotency_key:`plot-${spec.id}-${spec.sequence}-${runId}-${kind}`});
      if(p.status!=='READY')fail('SCIENCE_COMPUTE_PLOT_PLAN_BLOCKED:'+JSON.stringify(p.missing??p.status));
      signal?.throwIfAborted();const j=await this.submit(scope,p.id,signal);jobs.push(j.id);this.store.update(runId,scope.project,{computeJobIds:[...jobs]});await this.wait(scope,j.id,signal);await this.collect(scope,j.id);return this.getJob(scope,j.id);
    };
    const request={input:'/inputs/'+spec.inputId,directory:'/outputs',type:spec.type,parameters:spec.pending};
    if(!resultText){
      const mode=analysisRuntimeMode??'bounded',seconds=mode==='unbounded'?analysisWallTimeSeconds:analysisWallTimeSeconds??grant.terms.max_analysis_seconds;
      runtime('analysis',mode,seconds);
      const analyzed=await launch('analysis',{...request,analysisOnly:true},['results.json'],mode,seconds);
      resultText=this.store.readBlob(this.store.get(analyzed.outputs[0],scope.project,'artifact').sha256).toString();
    }
    const renderRequest={...request,fixedResults:'/inputs/fixed-results.json'};
    const c=this.builtinCode(scope,{spec,request:renderRequest,jobKind:'plot',packages});
    // Include fixed results in the immutable, signed JobSpec, never a live path.
    const original=this.store.get(c.id,scope.project,'compute-code');
    const rc=this.store.create('compute-code',scope,{...Object.fromEntries(Object.entries(original).filter(([k])=>!['id','kind','project','session','created'].includes(k))),fixed_files:{...original.fixed_files,'fixed-results.json':resultText}});
    this.store.create('compute-code-review',scope,{code_id:rc.id,code_hash:rc.code_hash,recipe_id:spec.recipeId,verdict:'SECURITY_REVIEWED',reviewedBy:'PACKAGED_FIXED_ADAPTER',scientific_verdict:'NOT_RUN'});
    const outputPaths=['results.json','figure.'+spec.pending.format,...spec.pending.format!=='png'?['preview.png']:[]];
    const p=await this.plan(scope,{backend_id:backendId,code_id:rc.id,recipe_id:spec.recipeId,input_ids:[spec.inputId],output_paths:outputPaths,resources:{cpus:1,memory_mb:Math.min(2048,grant.terms.resources.memory_mb),gpus:0,disk_mb:Math.min(64,grant.terms.resources.disk_mb)},runtime_mode:'bounded',wall_time_seconds:timeoutMs/1000,check_id:check.id,...spec.workflowId?{workflow_id:spec.workflowId}:{},idempotency_key:`plot-${spec.id}-${spec.sequence}-${runId}-render`});
    if(p.status!=='READY')fail('SCIENCE_COMPUTE_PLOT_PLAN_BLOCKED:'+JSON.stringify(p.missing??p.status));
    signal?.throwIfAborted();const j=await this.submit(scope,p.id,signal);jobs.push(j.id);this.store.update(runId,scope.project,{computeJobIds:[...jobs]});await this.wait(scope,j.id,signal);await this.collect(scope,j.id);
    const collected=this.getJob(scope,j.id),dir=resolve(scope.root,'.science-plots',runId);mkdirSync(dir,{recursive:true,mode:0o700});if(realpathSync(dir)!==dir||relative(realpathSync(scope.root),realpathSync(dir)).startsWith('..'))fail('SCIENCE_PLOT_OUTPUT_OUTSIDE_PROJECT');
    for(let i=0;i<outputPaths.length;i++)writeFileSync(join(dir,outputPaths[i]),this.store.readBlob(this.store.get(collected.outputs[i],scope.project,'artifact').sha256));
    const result=JSON.parse(resultText);return {ok:true,resultPath:join(dir,'results.json'),figurePath:join(dir,'figure.'+spec.pending.format),previewPath:join(dir,spec.pending.format==='png'?'figure.png':'preview.png'),scientificMethod:result.method??'fixed cohort summary',computeJobIds:jobs,outputArtifacts:Object.fromEntries(outputPaths.map((path,i)=>[path,collected.outputs[i]])),enforcement:windows&&this.backend(backendId).type==='local'?'APPCONTAINER_AND_JOB_OBJECT':'BUBBLEWRAP_AND_SUPERVISOR; see backend capabilities'};
  }
  // Old native kernels cannot offer cgroup lifetime/credential exclusion. The
  // durable managed job tool is required whenever those invariants are needed.
  guardLegacy(scope,operation){const grant=this.requireOperation(scope,'compute-backend-local',operation);workspaceBoundary(this.store.root,scope.root);if(this.service.kernels.policy(scope).mode==='danger-full-access')fail('POLICY_ENFORCEMENT_UNAVAILABLE: persistent native kernel; use science_compute_job tools');return grant;}
  assertExecutable(scope,workflowId){if(['science-review','science-evidence'].includes(this.service.ctx?.sessions?.get(scope.session)?.header?.agentPreset))fail('SCIENCE_LEGACY_READ_ONLY_SCOPE');this.service.workflows.assertWritable(scope,workflowId);}
  async remoteEnvironment(scope,backendId,language,packages=[],executable,overrides={},role='COMPUTE'){
    this.requireOperation(scope,backendId,'probe');this.requireOperation(scope,backendId,'connect');
    if(this.revocationPending(backendId))fail('SCIENCE_REMOTE_REVOCATION_OR_CLEANUP_PENDING');
    const request={action:'environment',language,packages};
    validate({type:'object',properties:{action:{const:'environment'},language:{enum:['python','r']},packages:{type:'array',maxItems:200,items:{type:'string',minLength:1,maxLength:200}}},required:['action','language','packages'],additionalProperties:false},request);
    // Gate the actual RPC after import inference, including callers that query
    // environment metadata directly. Package names can themselves contain data.
    if(!this.localTarget(this.backend(backendId)))this.authorizeComputePayload(scope,request,backendId);
    const backend=this.backend(backendId);
    const cli=backend.type==='wsl'?packages.filter(p=>p.startsWith('cli:')).map(p=>p.slice(4)):[];
    const env=backend.type==='wsl'?await this.adapter(backendId).environment(language,packages.filter(p=>!p.startsWith('cli:')),{executable,env:overrides}):await this.adapter(backendId).environment(language,packages);
    if(cli.length)env.packages.push(...(await this.adapter(backendId).software({mode:'cli',software:cli})).packages);
    validate(schemas['compute-environment'],env);if(env.language!==language||!env.identity?.sha256||!env.version)fail('SCIENCE_REMOTE_ENVIRONMENT_EVIDENCE_REQUIRED');
    this.requireOperation(scope,backendId,'probe');this.requireOperation(scope,backendId,'connect');if(!this.localTarget(this.backend(backendId)))this.authorizeComputePayload(scope,request,backendId);
    const data={...env,executionRole:role,backend_id:backendId};return {...data,fingerprint:payloadHash(data)};
  }
  async probeEnvironment(scope,backendId,language,packages=[]){return this.versionPolicy(this.backend(backendId)).probe(scope,language,packages);}
  async close(){this.closed=true;clearInterval(this.timer);for(const a of this.adapters.values())a.close?.();while(this.polling)await new Promise(r=>setTimeout(r,10));}
}
