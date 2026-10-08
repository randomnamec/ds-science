import { fail } from '../store.mjs';
import { SSHTransport } from './transport.mjs';

export class SSHBackend{
  constructor(config,transport=new SSHTransport(config)){this.config=config;this.transport=transport;}
  async probe(){const r=await this.transport.request({action:'probe'});if(['pbs','lsf'].includes(r.scheduler))fail('UNSUPPORTED_SCHEDULER:'+r.scheduler);if(r.scheduler==='slurm'&&this.config.type!=='slurm')fail('SCIENCE_SLURM_COMPUTE_NODE_REQUIRED');return r;}
  validatePlan(spec){if(this.config.type==='ssh'&&spec.scheduler&&Object.keys(spec.scheduler).length)fail('SCIENCE_SCHEDULER_PARAMETERS_ON_SSH');return {status:'VALID'};}
  submit(spec,permit){return this.transport.request({action:'submit',spec,permit});}
  revoke(revocation){return this.transport.request({action:'revoke',revocation});}
  getStatus(jobs){return this.transport.request({action:'status',jobs:jobs.map(({id,remote_id,spec_hash})=>({id,remote_id,spec_hash}))});}
  readLogs(job){return this.transport.request({action:'logs',id:job.id,remote_id:job.remote_id,spec_hash:job.spec_hash});}
  cancel(job){return this.transport.request({action:'cancel',id:job.id,remote_id:job.remote_id,spec_hash:job.spec_hash});}
  collectArtifacts(job){return this.transport.request({action:'collect',id:job.id,remote_id:job.remote_id,spec_hash:job.spec_hash});}
  reconcile(job,closure){return this.transport.request({action:'reconcile',id:job.id,idempotency_key:job.idempotency_key,spec_hash:job.spec_hash,...closure?{closure}:{}});}
  resume(){return {status:'UNSUPPORTED',reason:'No algorithm-specific checkpoint implementation registered'};}
  environment(language,packages){return this.transport.request({action:'environment',language,packages});}
}
