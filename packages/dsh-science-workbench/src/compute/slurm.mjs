import { fail } from '../store.mjs';
import { SSHBackend } from './ssh.mjs';
export const slurmStates=Object.freeze(Object.fromEntries(['PENDING','RUNNING','COMPLETING','COMPLETED','FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY','PREEMPTED'].map(x=>[x,x])));
export function slurmState(value){const key=value.trim().split(/[ +]/)[0];return slurmStates[key]??'UNKNOWN';}
export function slurmArguments(spec,policy){
  const args=['--parsable','--export=NONE','--cpus-per-task='+spec.resources.cpus,'--mem='+spec.resources.memory_mb+'M'];
  for(const [key,value] of Object.entries(spec.scheduler??{})){
    if(!['account','partition','qos'].includes(key)||! /^[A-Za-z0-9_-]{1,120}$/.test(value)||!policy[key]?.includes(value))fail('SCIENCE_SLURM_SCOPE:'+key);
    args.push('--'+key+'='+value);
  }
  if(spec.resources.gpus)args.push('--gpus='+spec.resources.gpus);
  if(spec.wall_time_seconds!==null){const seconds=spec.wall_time_seconds;if(policy.max_time_seconds&&seconds>policy.max_time_seconds)fail('SCIENCE_SLURM_PARTITION_MAXTIME');args.push('--time='+Math.ceil(seconds/60));}
  // For unbounded analysis omit --time; the partition's actual limit remains.
  return args;
}
export class SlurmBackend extends SSHBackend{
  async probe(){const r=await super.probe();if(r.scheduler!=='slurm')fail('SCIENCE_SLURM_NOT_DETECTED');return r;}
  validatePlan(spec){slurmArguments(spec,this.config.scheduler_policy??{});return {status:'VALID',external_limit_seconds:this.config.scheduler_policy?.max_time_seconds??'UNKNOWN'};}
}
