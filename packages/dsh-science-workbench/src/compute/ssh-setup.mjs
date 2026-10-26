import { globSync, readFileSync, writeFileSync, mkdirSync, realpathSync, lstatSync, existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve, isAbsolute } from 'node:path';
import { randomBytes, createHash } from 'node:crypto';
import { fail } from '../store.mjs';
import { resourcePath } from '../executor.mjs';
import { sshExecutable } from '../platform.mjs';
import { trustedUser } from './policy.mjs';
import { rpcJSON, sshConnectionArgv, shellQuote, validateSSHConfig } from './transport.mjs';

const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const aliasPattern=/^[A-Za-z0-9_-]{1,120}$/;
const allowed=new Set(['hostname','user','port','identityfile','identityagent','identitiesonly','proxyjump','serveraliveinterval','serveralivecountmax','userknownhostsfile','globalknownhostsfile']);
// These preferences cannot relax the fixed transport policy. Never copy local
// commands, forwarding rules, control sockets or unknown directives into it.
const ignored=new Set(['stricthostkeychecking','forwardagent','batchmode','connecttimeout','addkeystoagent','usekeychain','requesttty','compression','loglevel','controlmaster','controlpath','controlpersist','localforward','remoteforward','dynamicforward','exitonforwardfailure']);
function words(line){
  const result=[];let word='',quote=null,started=false;
  for(let i=0;i<line.length;i++){
    const c=line[i];if(c==='\\'&&line[i+1]!==undefined){word+=line[++i];started=true;continue;}
    if(quote){if(c===quote)quote=null;else word+=c;started=true;continue;}
    if(c==='"'||c==="'"){quote=c;started=true;continue;}
    if(c==='#')break;
    if(/\s/.test(c)){if(started){result.push(word);word='';started=false;}}else{word+=c;started=true;}
  }
  if(quote)fail('SCIENCE_SSH_CONFIG_UNTERMINATED_QUOTE');if(started)result.push(word);return result;
}
const quote=value=>'"'+value.replaceAll('\\','\\\\').replaceAll('"','\\"')+'"';
function matches(pattern,host){return new RegExp('^'+pattern.replace(/[.+^${}()|[\]\\]/g,'\\$&').replaceAll('*','.*').replaceAll('?','.')+'$','i').test(host);}
const hostMatches=(patterns,host)=>patterns.some(p=>!p.startsWith('!')&&matches(p,host))&&!patterns.some(p=>p.startsWith('!')&&matches(p.slice(1),host));

// Read configuration text only. In particular, ssh -G against the original file
// is unsafe: Match exec can execute a local command even during inspection.
export function importSSHConfig(alias,{configPath=join(homedir(),'.ssh','config'),home=homedir()}={}){
  if(!aliasPattern.test(alias??''))fail('SCIENCE_SSH_ALIAS_INVALID');
  const sources=new Set(),visiting=new Set(),hosts=new Map();let total=0;
  const expand=value=>value==='~'?home:value.startsWith('~/')?join(home,value.slice(2)):value;
  function hostOptions(host){
    if(hosts.has(host))return;
    if(visiting.has(host)||visiting.size>=8)fail('SCIENCE_SSH_PROXYJUMP_CYCLE');visiting.add(host);
    let active=true,found=false;const options=new Map(),stack=new Set();
    function load(path,depth=0){
      path=realpathSync(path);if(depth>8||stack.has(path)||sources.size>=64)fail('SCIENCE_SSH_INCLUDE_LIMIT');
      const stat=lstatSync(path);if(!stat.isFile()||stat.size>262144)fail('SCIENCE_SSH_CONFIG_FILE_INVALID');
      const bytes=readFileSync(path);total+=bytes.length;if(total>2*1024*1024)fail('SCIENCE_SSH_CONFIG_SIZE_LIMIT');
      sources.add(path);stack.add(path);
      for(const raw of bytes.toString('utf8').split(/\r?\n/)){
        if(/[\0]/.test(raw))fail('SCIENCE_SSH_CONFIG_INVALID');
        const tokens=words(raw.trim().replace(/^([A-Za-z]+)\s*=\s*/,'$1 '));if(!tokens.length)continue;
        const key=tokens.shift().toLowerCase();
        if(key==='host'){active=hostMatches(tokens,host);if(active)found=true;continue;}
        if(key==='match')fail('SCIENCE_SSH_MATCH_REQUIRES_MANUAL_SNAPSHOT');
        if(!active)continue;
        if(key==='include'){
          for(const pattern of tokens){const full=expand(pattern),absolute=isAbsolute(full)?full:join(home,'.ssh',full);for(const file of [...globSync(absolute)].sort())load(file,depth+1);}
          continue;
        }
        if(ignored.has(key))continue;
        if(!allowed.has(key))fail('SCIENCE_SSH_EXECUTABLE_OR_UNKNOWN_CONFIG_DENIED:'+key);
        if(!tokens.length||tokens.some(v=>/[\r\n\0]/.test(v)))fail('SCIENCE_SSH_CONFIG_VALUE_INVALID');
        let values=tokens;
        if(['identityfile','identityagent','userknownhostsfile','globalknownhostsfile'].includes(key))values=tokens.map(v=>expand(v).replaceAll('%d',home));
        if(key==='identityfile'){options.set(key,[...(options.get(key)??[]),values]);}
        else if(!options.has(key))options.set(key,[values]);
      }
      stack.delete(path);
    }
    load(configPath);
    if(!found)fail('SCIENCE_SSH_ALIAS_NOT_FOUND:'+host);
    const jump=options.get('proxyjump')?.[0]?.[0];
    if(jump&&jump!=='none')for(const destination of jump.split(',')){
      const match=destination.match(/^(?:[A-Za-z0-9_.-]+@)?([A-Za-z0-9_-]+)(?::\d+)?$/);if(!match)fail('SCIENCE_SSH_PROXYJUMP_REQUIRES_ALIAS');hostOptions(match[1]);
    }
    visiting.delete(host);hosts.set(host,options);
  }
  hostOptions(alias);
  const text=[...hosts].map(([host,options])=>['Host '+host,...[...options].flatMap(([key,rows])=>rows.map(values=>'  '+key+' '+values.map(quote).join(' '))),
    '  BatchMode yes','  StrictHostKeyChecking yes','  ForwardAgent no'].join('\n')).join('\n')+'\n';
  validateSSHConfig(text);return {text,sha256:digest(text),sources:[...sources],aliases:[...hosts.keys()]};
}

export function createSSHConfiguration({alias,backendId,directory,configPath,home=homedir()},actor){
  trustedUser(actor);if(!/^compute-backend-[A-Za-z0-9_-]+$/.test(backendId))fail('SCIENCE_SSH_BACKEND_ID_INVALID');
  const snapshot=importSSHConfig(alias,{configPath,home});
  directory=resolve(directory);mkdirSync(directory,{recursive:true,mode:0o700});if(realpathSync(directory)!==directory)fail('SCIENCE_UNSAFE_STORAGE');
  const config_path=join(directory,backendId+'.ssh-config'),permit_key_path=join(directory,backendId+'.permit-key');
  for(const [path,bytes] of [[config_path,Buffer.from(snapshot.text)],[permit_key_path,randomBytes(32)]]){
    if(existsSync(path))fail('SCIENCE_SSH_SETUP_DESTINATION_EXISTS');writeFileSync(path,bytes,{flag:'wx',mode:0o600});
  }
  return {type:'ssh',paid:false,alias,home,reviewed_config:true,config_path,config_sha256:snapshot.sha256,permit_key_path};
}

const bundleFiles=['workers/compute/runner.py','workers/python_defaults.py','workers/software_probe.py','workers/software_probe.R'];
const bootstrap="import base64,json,sys; p=json.loads(sys.stdin.buffer.readline(8*1048576)); ns={'__name__':'science_ssh_setup'}; exec(compile(base64.b64decode(p.pop('installer')),'science_ssh_setup.py','exec'),ns); print(json.dumps(ns['install'](p)))";
export async function deploySSHRunner(config,actor,{call=rpcJSON}={}){
  trustedUser(actor);
  const files=Object.fromEntries(bundleFiles.map(path=>[path,readFileSync(resourcePath(path)).toString('base64')]));
  const bundle_hash=digest(JSON.stringify(files));
  const result=await call(sshExecutable(),[...sshConnectionArgv(config),['python3','-I','-c',bootstrap].map(shellQuote).join(' ')],
    {installer:readFileSync(resourcePath('workers/ssh_setup.py')).toString('base64'),files,bundle_hash,backend_id:config.id,key:readFileSync(config.permit_key_path).toString('hex')},
    {timeoutMs:60000,maxBytes:1024*1024,env:{HOME:config.home??homedir(),...process.env.SSH_AUTH_SOCK?{SSH_AUTH_SOCK:process.env.SSH_AUTH_SOCK}:{}}});
  if(result.protocol!=='science-ssh-setup/1'||result.backend_id!==config.id||result.bundle_hash!==bundle_hash||![result.runner_path,result.policy_path].every(p=>typeof p==='string'&&p.startsWith('/')&&!/[\0\r\n]/.test(p)))fail('SCIENCE_SSH_SETUP_RESPONSE_INVALID');
  return {runner_path:result.runner_path,policy_path:result.policy_path,setupEvidence:result};
}
