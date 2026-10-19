import { isAbsolute } from 'node:path';
import { homedir } from 'node:os';
import { nativeEnvironment, sshExecutable } from '../platform.mjs';
import { spawn } from 'node:child_process';
import { readFileSync,realpathSync,lstatSync } from 'node:fs';
import { fail } from '../store.mjs';
import { hash } from '../store.mjs';

// RPC deadlines never describe computation duration. No shell, bounded I/O,
// and an explicit environment; only the SSH transport receives agent references.
export function rpcJSON(executable,args,request,{timeoutMs=30000,env={},maxBytes=4*1024*1024}={}){
  return new Promise((accept,reject)=>{
    const child=spawn(executable,args,{env:{...nativeEnvironment(),...env},windowsHide:true,stdio:['pipe','pipe','pipe'],shell:false});
    child.stdout.setEncoding('utf8');child.stderr.setEncoding('utf8');
    let out='',err='',settled=false;
    const finish=(error,result)=>{if(settled)return;settled=true;clearTimeout(timer);error?reject(error):accept(result);};
    const timer=setTimeout(()=>{child.kill('SIGKILL');finish(new Error('SCIENCE_COMPUTE_RPC_TIMEOUT_RESULT_UNKNOWN'));},timeoutMs);
    child.on('error',finish);child.stdin.on('error',finish);
    child.stdout.on('data',b=>{out+=b;if(Buffer.byteLength(out)>maxBytes){child.kill('SIGKILL');finish(new Error('SCIENCE_COMPUTE_RPC_OUTPUT_LIMIT'));}});
    child.stderr.on('data',b=>{err=(err+b).slice(-2000);});
    child.on('close',code=>{let result;try{result=JSON.parse(out);}catch(e){return finish(new Error(code!==0?'SCIENCE_COMPUTE_RPC_EXIT:'+code+':'+err:'SCIENCE_COMPUTE_RPC_INVALID_JSON:'+e.message));}if(result.error)return finish(new Error(result.error));if(code!==0)return finish(new Error('SCIENCE_COMPUTE_RPC_EXIT:'+code+':'+err));finish(null,result);});
    child.stdin.end(JSON.stringify(request)+'\n');
  });
}
export function shellQuote(value){if(typeof value!=='string'||/[\0\r\n]/.test(value))fail('SCIENCE_REMOTE_ARGUMENT_INVALID');return "'"+value.replaceAll("'","'\\''")+"'";}
export function sshConnectionArgv(config){
  if(!/^[A-Za-z0-9_-]{1,120}$/.test(config.alias??''))fail('SCIENCE_SSH_ALIAS_INVALID');
  // A dedicated reviewed config snapshot is required; -G cannot safely inspect
  // arbitrary Match exec / Include / ProxyCommand from an unreviewed config.
  if(!config.reviewed_config||!isAbsolute(config.config_path??''))fail('SCIENCE_SSH_REVIEWED_CONFIG_REQUIRED');
  if(config.config_sha256){const path=config.config_path;if(realpathSync(path)!==path||lstatSync(path).isSymbolicLink()||hash(readFileSync(path))!==config.config_sha256)fail('SCIENCE_SSH_CONFIG_CHANGED');validateSSHConfig(readFileSync(path,'utf8'));}
  else fail('SCIENCE_SSH_CONFIG_HASH_REQUIRED');
  return ['-F',config.config_path,'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ForwardAgent=no','-o','PermitLocalCommand=no','-o','ConnectTimeout=15',
    '-o','ClearAllForwardings=yes','-o','ControlMaster=no','-o','ControlPath=none','-T',config.alias];
}
export function sshArgv(config){
  const args=sshConnectionArgv(config);
  if(!config.runner_path?.startsWith('/')||!config.policy_path?.startsWith('/'))fail('SCIENCE_REMOTE_TRUSTED_RUNNER_REQUIRED');
  return [...args,['python3','-I',config.runner_path,'--policy',config.policy_path].map(shellQuote).join(' ')];
}
export function validateSSHConfig(text){
  const allowed=new Set(['host','hostname','user','port','identityfile','identityagent','identitiesonly','proxyjump','serveraliveinterval','serveralivecountmax','stricthostkeychecking','userknownhostsfile','globalknownhostsfile','forwardagent','batchmode','connecttimeout']);
  for(const raw of text.split(/\r?\n/)){const line=raw.trim();if(!line||line.startsWith('#'))continue;const key=line.split(/[=\s]/)[0].toLowerCase();if(!allowed.has(key))fail('SCIENCE_SSH_EXECUTABLE_OR_UNKNOWN_CONFIG_DENIED:'+key);if(key==='identityfile'&&/[\r\n\0]/.test(line))fail('SCIENCE_SSH_IDENTITY_REFERENCE_INVALID');}
  return {aliases:[...text.matchAll(/^\s*Host\s+([A-Za-z0-9_ -]+)\s*$/gm)].flatMap(m=>m[1].trim().split(/\s+/))};
}
export class SSHTransport{
  constructor(config,call=rpcJSON){this.config=config;this.call=call;}
  request(request){return this.call(sshExecutable(),sshArgv(this.config),request,{timeoutMs:30000,maxBytes:48*1024*1024,env:{HOME:this.config.home??homedir(),...process.env.SSH_AUTH_SOCK?{SSH_AUTH_SOCK:process.env.SSH_AUTH_SOCK}:{}}});}
}
