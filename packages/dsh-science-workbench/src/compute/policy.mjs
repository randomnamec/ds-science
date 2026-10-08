import { isAbsolute, posix, relative, resolve } from 'node:path';
import { realpathSync } from 'node:fs';
import { schemas, validate } from '../contracts.mjs';
import { fail } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';

export const PLOT_DEFAULT_SECONDS=300, PLOT_MAX_SECONDS=3600;
export const terminalStates=new Set(['COMPLETED','FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY','DISK_FULL','PREEMPTED','BACKEND_TERMINATED']);
export function trustedUser(actor){
  if(actor?.actor!=='user'||!actor.identity||!['AUTHENTICATED_BROWSER','TRUSTED_CONFIGURATION','OWNED_TEST'].includes(actor.source))fail('SCIENCE_REAL_USER_COMPUTE_DECISION_REQUIRED');
}
export function workspaceBoundary(stateRoot, projectRoot){
  const state=realpathSync(stateRoot),project=realpathSync(projectRoot);
  const rel=relative(project,state);
  if(!rel||(!rel.startsWith('..'+posix.sep)&&rel!=='..'&&!isAbsolute(rel)))fail('SCIENCE_POLICY_STORAGE_INSIDE_COMPUTE_PROJECT');
}
export function safeOutput(path){
  if(typeof path!=='string'||!path||path.length>1024||path.includes('\\')||path.includes('\0')||posix.isAbsolute(path)||path.split('/').some(p=>['..','.',''].includes(p)))fail('SCIENCE_COMPUTE_OUTPUT_PATH_INVALID');
  return path;
}
export function runtime(jobKind,mode,seconds){
  if(!['plot','analysis'].includes(jobKind))fail('SCIENCE_TRUSTED_JOB_CLASSIFICATION_REQUIRED');
  if(jobKind==='plot'){
    if(mode!=='bounded'||!Number.isSafeInteger(seconds)||seconds<1||seconds>PLOT_MAX_SECONDS)fail('SCIENCE_PLOT_RUNTIME_INVALID');
  }else if(mode==='unbounded'){
    if(seconds!==null)fail('SCIENCE_UNBOUNDED_ANALYSIS_REQUIRES_EXPLICIT_NULL');
  }else if(mode!=='bounded'||!Number.isSafeInteger(seconds)||seconds<1)fail('SCIENCE_ANALYSIS_RUNTIME_INVALID');
  return {job_kind:jobKind,runtime_mode:mode,wall_time_seconds:seconds};
}
export function grantValid(grant,time=Date.now()){
  return grant.status==='ACTIVE'&&Number.isFinite(Date.parse(grant.terms.expires_at))&&Date.parse(grant.terms.expires_at)>time&&grant.termsHash===payloadHash(grant.terms);
}
export function checkGrant(grant,spec,backend,time=Date.now()){
  if(!grantValid(grant,time))fail('SCIENCE_COMPUTE_GRANT_MISSING_EXPIRED_OR_REVOKED');
  const t=validate(schemas['compute-grant'],grant.terms);
  if(t.backend_id!==spec.backend_id||!t.operations.includes('execute'))fail('SCIENCE_COMPUTE_GRANT_BACKEND_OR_OPERATION');
  if(spec.input_ids.some(id=>!t.input_ids.includes(id))||spec.output_paths.some(path=>!t.output_paths.includes(path)))fail('SCIENCE_COMPUTE_GRANT_OBJECT_SCOPE');
  for(const [k,v] of Object.entries(spec.resources))if(v>t.resources[k])fail('SCIENCE_COMPUTE_RESOURCE_SCOPE:'+k);
  if(spec.resources.gpus>0&&backend.capabilities?.enforcement?.gpu!==true)fail('POLICY_ENFORCEMENT_UNAVAILABLE: GPU device/resource isolation');
  runtime(spec.job_kind,spec.runtime_mode,spec.wall_time_seconds);
  if(spec.job_kind==='plot'&&spec.wall_time_seconds>t.max_plot_seconds)fail('SCIENCE_COMPUTE_PLOT_GRANT_EXCEEDED');
  if(spec.runtime_mode==='unbounded'&&!t.unbounded_analysis)fail('SCIENCE_UNBOUNDED_ANALYSIS_NOT_AUTHORIZED');
  if(spec.job_kind==='analysis'&&spec.runtime_mode==='bounded'&&spec.wall_time_seconds>t.max_analysis_seconds)fail('SCIENCE_COMPUTE_ANALYSIS_GRANT_EXCEEDED');
  if(t.network_destinations.length)fail('POLICY_ENFORCEMENT_UNAVAILABLE: network destination allowlist');
  if(t.cost_usd!==0||backend.paid)fail('POLICY_ENFORCEMENT_UNAVAILABLE: cost metering');
  for(const field of t.required_enforcement)if(backend.capabilities?.enforcement?.[field]!==true)fail('POLICY_ENFORCEMENT_UNAVAILABLE: '+field);
  if(['ssh','slurm','colab'].includes(backend.type)&&spec.data_labels.some(l=>!['PUBLIC','SYNTHETIC'].includes(l)))fail('SCIENCE_CLOUD_DATA_PUBLIC_OR_SYNTHETIC_REQUIRED');
  if(spec.data_labels.some(l=>!t.data_labels.includes(l)))fail('SCIENCE_COMPUTE_DATA_SCOPE');
  if(['ssh','slurm','colab'].includes(backend.type)&&!t.operations.includes('upload'))fail('SCIENCE_COMPUTE_UPLOAD_NOT_AUTHORIZED');
  if(!backend.capabilities?.enforcement?.monitoring)fail('MONITORING_UNAVAILABLE');
  const interval=Math.min(t.health_interval_seconds,backend.max_health_interval_seconds??(backend.type==='slurm'?120:60));
  const minimum=backend.min_health_interval_seconds??(backend.type==='slurm'?120:1);
  if(!Number.isSafeInteger(interval)||interval<minimum)fail('SCIENCE_COMPUTE_HEALTH_INTERVAL_INVALID_BACKEND_POLICY');
  return {grant_id:grant.id,health_interval_seconds:interval};
}
export function observeHealth(previous,observation,{time=Date.now(),stallSeconds=1800}={}){
  if(!observation.supervised)return {status:'MONITORING_UNAVAILABLE',at:time};
  if(observation.status==='PENDING')return {status:'QUEUED',reason:observation.reason??null,at:time,lastActivity:time};
  const activity=Boolean(observation.progress_changed||observation.cpu_active||observation.gpu_active||observation.io_active||observation.checkpoint_changed);
  const lastActivity=activity?time:(previous?.lastActivity??time);
  return {status:terminalStates.has(observation.status)?'TERMINAL':activity?'HEALTHY':time-lastActivity>stallSeconds*1000?'SUSPECTED_STALL':'QUIET',at:time,lastActivity,signals:observation.signals??{},progress:observation.progress??null};
}
