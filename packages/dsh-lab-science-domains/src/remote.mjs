import {digest} from './journal.mjs';
import {catalog,valid,obj,id,en} from './design.mjs';
export const remoteSpec={cpus:{type:'integer',minimum:1,maximum:2},memory_mb:{type:'integer',minimum:64,maximum:256},time_s:{type:'integer',minimum:1,maximum:120}};
/** Pure protocol boundary. Production transport deliberately has no SSH execution implementation. */
export class DisabledTransport{async submit(){throw Error('REMOTE_LIVE_BLOCKED_NO_APPROVED_HOST_OR_BUDGET');}async lookup(){throw Error('REMOTE_LIVE_BLOCKED_NO_APPROVED_HOST_OR_BUDGET');}async cancel(){throw Error('REMOTE_LIVE_BLOCKED_NO_APPROVED_HOST_OR_BUDGET');}}
export function parseSubmission(text){if(typeof text!=='string'||!/^\d{1,12}(;[A-Za-z0-9_-]{1,64})?\n?$/.test(text))throw Error('REMOTE_SUBMIT_RESPONSE_INVALID');const [job_id,cluster]=text.trim().split(';');return {job_id,cluster:cluster??null,state:'QUEUED',execution:'NOT_OBSERVED'};}
export function slurmArguments(action,{job_id,request_key,cpus,memory_mb,time_s}={}){
 if(!['submit','query','cancel'].includes(action))throw Error('REMOTE_OPERATION_INVALID');
 if(action==='submit'){
  if(!/^[a-zA-Z0-9_-]{1,80}$/.test(request_key??'')||!Number.isInteger(cpus)||cpus<1||cpus>2||!Number.isInteger(memory_mb)||memory_mb<64||memory_mb>256||!Number.isInteger(time_s)||time_s<1||time_s>120)throw Error('REMOTE_RESOURCE_DENIED');
  return ['sbatch','--parsable','--export=NONE','--job-name=science-'+request_key,'--cpus-per-task='+cpus,'--mem='+memory_mb+'M','--time='+Math.ceil(time_s/60),'reviewed-job.sh'];
 }
 if(!/^\d{1,12}$/.test(job_id??''))throw Error('REMOTE_JOB_ID_INVALID');
 return action==='cancel'?['scancel',job_id]:['sacct','--noheader','--parsable2','--jobs='+job_id,'--format=JobIDRaw,State,ExitCode'];
}
export function parseSlurmReceipt(text,jobId){
 if(!/^\d{1,12}$/.test(jobId)||typeof text!=='string'||text.length>16384)throw Error('REMOTE_RESPONSE_INVALID');
 const rows=text.trim().split('\n').map(r=>r.split('|')).filter(r=>r[0]===jobId);
 if(rows.length!==1)return {state:'UNKNOWN',reason:'No unique top-level accounting row; do not resubmit'};
 const [,state,exit]=rows[0];const mapped={PENDING:'QUEUED',RUNNING:'RUNNING',COMPLETED:'SUCCEEDED',FAILED:'FAILED',TIMEOUT:'FAILED',OUT_OF_MEMORY:'FAILED',CANCELLED:'CANCELLED'}[state];
 if(!mapped||!/^\d+:\d+$/.test(exit??''))return {state:'UNKNOWN',reason:'Unrecognized accounting response'};
 if(mapped==='SUCCEEDED'&&exit!=='0:0')return {state:'FAILED',exit_code:exit,reason:'Completion state contradicts exit status'};
 return {state:mapped,exit_code:exit,scientific_artifacts:'NOT_REGISTERED'};
}
export class RemoteJobs{
 constructor(journal,transport=new DisabledTransport()){this.journal=journal;this.transport=transport;this.enabled=!(transport instanceof DisabledTransport);if(this.enabled&&(!valid(transport.target,id)||!valid(transport.owner,id)))throw Error('REMOTE_FIXTURE_IDENTITY_REQUIRED');}
 async act(project,args){
  if(!this.enabled)throw Error('REMOTE_LIVE_BLOCKED_NO_APPROVED_HOST_OR_BUDGET');
  const schema=obj({action:en('submit','status','cancel','reconcile'),request_key:id,method_id:en(...catalog.methods.map(m=>m.id)),resources:obj(remoteSpec)},['action','request_key']);
  if(!valid(args,schema)||(args.action==='submit'&&(!args.method_id||!args.resources)))throw Error('REMOTE_INVALID_ARGUMENT');
  return this.journal.transact(project,async(rows,append)=>{
   const prior=rows.filter(r=>r.type==='RemoteJobEvent'&&r.data.request_key===args.request_key);let latest=prior.at(-1)?.data;
   if(args.action==='submit'){
    const request={project_id:project,target:this.transport.target,owner:this.transport.owner,method_id:args.method_id,resources:args.resources};const hash=digest(request);
    if(latest){if(latest.request_sha256!==hash)throw Error('REMOTE_REQUEST_KEY_CONFLICT');return prior.at(-1);}
    const base={request_key:args.request_key,request_sha256:hash,request,target:this.transport.target,owner:this.transport.owner,phase:'INTENT_DURABLE',mode:'LOCAL_SCHEDULER_FIXTURE',remote_live:'NOT_RUN',state:'UNKNOWN',reason:'Submission intent durable; receipt not yet observed'};
    await append('RemoteJobEvent',base);
    try{const result=await this.transport.submit(project,args.request_key,request);return await append('RemoteJobEvent',{...base,...this.receipt(result,project,base),phase:'RESPONSE_OBSERVED'});}catch{return append('RemoteJobEvent',{...base,phase:'SUBMISSION_OUTCOME_UNCERTAIN',reason:'Submission response unavailable; reconcile before any future action'});}
   }
   if(!latest)throw Error('REMOTE_REQUEST_NOT_FOUND');
   if(['SUCCEEDED','FAILED','CANCELLED'].includes(latest.state))return prior.at(-1);
   if(latest.target!==this.transport.target||latest.owner!==this.transport.owner)throw Error('REMOTE_TARGET_OWNER_CHANGED');
   try{const value=args.action==='cancel'?await this.transport.cancel(project,args.request_key,latest.remote_job_id):await this.transport.lookup(project,args.request_key,latest.remote_job_id);return await append('RemoteJobEvent',{...latest,...this.receipt(value,project,latest),phase:'RECONCILIATION_OBSERVED'});}catch{return append('RemoteJobEvent',{...latest,state:'UNKNOWN',reason:'Transport unavailable; no retry or duplicate submission'});}
  });
 }
 receipt(matches,project,prior){
  if(!Array.isArray(matches)||matches.length!==1)return {state:'UNKNOWN',reason:Array.isArray(matches)&&matches.length>1?'MULTIPLE_REMOTE_MATCHES_CONFLICT':'NO_CONCLUSIVE_REMOTE_MATCH'};
  const r=matches[0];if(r.project_id!==project||r.request_key!==prior.request_key||r.request_sha256!==prior.request_sha256||r.target!==prior.target||r.owner!==prior.owner||!/^\d{1,12}$/.test(r.remote_job_id??'')||!['QUEUED','RUNNING','SUCCEEDED','FAILED','CANCELLED'].includes(r.state))return {state:'UNKNOWN',reason:'REMOTE_IDENTITY_OR_STATE_MISMATCH'};
  if(prior.remote_job_id&&prior.remote_job_id!==r.remote_job_id)return {state:'UNKNOWN',reason:'REMOTE_JOB_ID_CHANGED'};
  if(r.state==='SUCCEEDED'&&r.exit_code!=='0:0')return {state:'UNKNOWN',reason:'COMPLETION_RECEIPT_MISSING'};
  return {remote_job_id:r.remote_job_id,state:r.state,exit_code:r.exit_code??null,scientific_artifacts:'NOT_REGISTERED'};
 }
}
