import {readFileSync} from 'node:fs';
import {mkdtemp,rm,writeFile,rename} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {randomUUID} from 'node:crypto';

export const PACKAGE='dsh-science-workbench';
export const REPOSITORY='https://github.com/randomnamec/ds-science.git';
const installedManifest=JSON.parse(readFileSync(new URL('../../package.json',import.meta.url),'utf8'));
const execute=promisify(execFile);
const HASH=/^[a-f0-9]{40}$/;
const VERSION=/^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$/;
const PROCESS_START=Math.round(Date.now()/1000-process.uptime());

export function compareVersions(a,b) {
  const parse=value=>{const match=VERSION.exec(value??'');if(!match)throw Error('INVALID_VERSION');return {core:match.slice(1,4).map(Number),pre:match[4]?.split('.')};};
  const left=parse(a),right=parse(b);
  for(let i=0;i<3;i++)if(left.core[i]!==right.core[i])return left.core[i]>right.core[i]?1:-1;
  if(!left.pre&&!right.pre)return 0;
  if(!left.pre)return 1;if(!right.pre)return -1;
  for(let i=0;i<Math.max(left.pre.length,right.pre.length);i++) {
    const x=left.pre[i],y=right.pre[i];if(x===y)continue;
    if(x===undefined)return -1;if(y===undefined)return 1;
    const nx=/^\d+$/.test(x),ny=/^\d+$/.test(y);
    if(nx&&ny)return Number(x)>Number(y)?1:-1;
    if(nx!==ny)return nx?-1:1;
    return x>y?1:-1;
  }
  return 0;
}

function installedDependency(profile) {
  try {
    return JSON.parse(readFileSync(join(profile.dir,'package.json'),'utf8')).dependencies?.[PACKAGE]??null;
  } catch {return null;}
}
export function installedRevision(profile) {
  const spec=installedDependency(profile),prefix='git+'+REPOSITORY+'#';
  return typeof spec==='string'&&spec.startsWith(prefix)&&HASH.test(spec.slice(prefix.length))?spec.slice(prefix.length):null;
}

// A filtered, bare clone reads only Git metadata and package.json, using the
// profile's existing Git credentials. No checkout, install or lifecycle script.
export async function discoverUpdate({profile,current,signal}) {
  const env={...process.env,...profile?.packageManager?.env,GIT_TERMINAL_PROMPT:'0',GIT_LFS_SKIP_SMUDGE:'1'};
  const options={env,signal,timeout:30000,maxBuffer:1024*1024};
  const git=async args=>(await execute('git',['-c','credential.interactive=never','-c','http.lowSpeedLimit=1024','-c','http.lowSpeedTime=15',...args],options)).stdout.trim();
  const revision=(await git(['ls-remote','--exit-code',REPOSITORY,'refs/heads/main'])).split(/\s/)[0];
  if(!HASH.test(revision))throw Error('INVALID_REVISION');
  if(current.revision===revision)return {revision,version:current.version};
  const area=await mkdtemp(join(tmpdir(),'science-update-metadata-'));
  try {
    const repo=join(area,'repo');
    await git(['clone','--bare','--filter=blob:none','--depth=1','--single-branch','--branch','main',REPOSITORY,repo]);
    const cloned=await git(['-C',repo,'rev-parse','HEAD']);
    if(!HASH.test(cloned))throw Error('INVALID_REVISION');
    const manifest=JSON.parse(await git(['-C',repo,'show',cloned+':package.json']));
    if(manifest.name!==PACKAGE||!VERSION.test(manifest.version??'')||manifest.dsh?.bundle?.patch!=='./packages/dsh-science-workbench/cordis.patch.yml')throw Error('INVALID_MANIFEST');
    return {revision:cloned,version:manifest.version};
  } finally {await rm(area,{recursive:true,force:true});}
}

function errorCode(error) {
  if(error?.code==='ENOENT')return 'GIT_REQUIRED';
  if(['INVALID_REVISION','INVALID_MANIFEST','INVALID_VERSION'].includes(error?.message))return error.message;
  return 'NETWORK_OR_ACCESS';
}

function installationError(result) {
  if(result?.packageResult?.timedOut||result?.packageResult?.kind==='timeout')return 'INSTALL_TIMEOUT';
  if(result?.packageResult?.kind==='network')return 'NETWORK_OR_ACCESS';
  if(result?.error?.code==='incompatible-version')return 'INSTALL_INCOMPATIBLE';
  if(result?.pendingBuilds?.length)return 'BUILD_APPROVAL_REQUIRED';
  return 'INSTALL_UNCONFIRMED';
}

export class PluginUpdater {
  constructor(ctx,{discover=discoverUpdate,install=(...args)=>ctx.pluginManager.installBundle(...args),version=installedManifest.version,revision=installedRevision(ctx.profileContext),clock=Date.now}={}) {
    this.ctx=ctx;this.discover=discover;this.install=install;this.clock=clock;
    this.current={version,revision};this.checking=null;this.installing=null;this.closed=false;
    this.checkedAt=0;this.target=null;this.abort=new AbortController();
    this.state={status:'IDLE',current:this.current,latest:null,checkedAt:null,error:null};
    this.receiptFile=ctx.profileContext?.dir?join(ctx.profileContext.dir,'.science-plugin-update.json'):null;
    try {
      const receipt=JSON.parse(readFileSync(this.receiptFile,'utf8'));
      if(receipt.package===PACKAGE&&receipt.dependency===installedDependency(ctx.profileContext)&&HASH.test(receipt.target?.revision)&&VERSION.test(receipt.target?.version??'')&&
        ((receipt.pid===process.pid&&receipt.processStart===PROCESS_START)||compareVersions(receipt.target.version,version)>0)) {
        if(receipt.pid===process.pid&&receipt.processStart===PROCESS_START&&VERSION.test(receipt.previous?.version??'')&&(receipt.previous.revision===null||HASH.test(receipt.previous.revision)))this.current={...receipt.previous};
        this.state={...this.state,current:this.current,status:'RESTART_REQUIRED',latest:receipt.target};
      }
    } catch {}
  }
  snapshot(){return structuredClone(this.state);}
  available(){return !!this.ctx.pluginManager&&!!this.ctx.profileContext?.dir;}
  async check({manual=false}={}) {
    if(this.closed)return this.snapshot();
    if(['UPDATING','RESTART_REQUIRED','UPDATED'].includes(this.state.status))return this.snapshot();
    if(this.checking)return this.checking;
    if(this.checkedAt&&!(manual&&['CHECK_FAILED','UPDATE_FAILED'].includes(this.state.status))&&this.clock()-this.checkedAt<(manual?5000:3600000))return this.snapshot();
    if(!this.available()){this.state={...this.state,status:'UNAVAILABLE',error:'PROFILE_MANAGEMENT_REQUIRED'};return this.snapshot();}
    this.state={...this.state,status:'CHECKING',error:null};
    this.checking=(async()=>{
      try {
        const latest=await this.discover({profile:this.ctx.profileContext,current:this.current,signal:this.abort.signal});
        if(!HASH.test(latest.revision)||!VERSION.test(latest.version??''))throw Error('INVALID_MANIFEST');
        const comparison=compareVersions(latest.version,this.current.version);
        this.target=latest;
        const status=comparison<0?'AHEAD':comparison>0||this.current.revision&&latest.revision!==this.current.revision?'AVAILABLE':'CURRENT';
        this.state={...this.state,status,latest,error:null};
      } catch(error) {this.target=null;this.state={...this.state,status:'CHECK_FAILED',latest:null,error:errorCode(error)};}
      this.checkedAt=this.clock();this.state.checkedAt=this.checkedAt;
      return this.snapshot();
    })();
    try {return await this.checking;} finally {this.checking=null;}
  }
  start(revision) {
    if(this.closed)throw Error('UPDATER_CLOSED');
    if(this.installing||this.state.status==='UPDATING')throw Error('UPDATE_IN_PROGRESS');
    if(!this.available())throw Error('PROFILE_MANAGEMENT_REQUIRED');
    if(this.state.status!=='AVAILABLE'||!this.target||revision!==this.target.revision||!HASH.test(revision))throw Error('UPDATE_TARGET_CHANGED');
    if(this.clock()-this.checkedAt>3600000)throw Error('UPDATE_CHECK_EXPIRED');
    const target={...this.target},requestId=randomUUID();
    this.state={...this.state,status:'UPDATING',error:null};
    this.installing=Promise.resolve().then(async()=>{
      try {
        const result=await this.install(PACKAGE+'@git+'+REPOSITORY+'#'+target.revision,{enabled:true,requestId});
        if(result.application==='restart-required'&&result.bundle===PACKAGE&&result.packageResult?.exitCode===0) {
          if(this.receiptFile) {
            const temporary=this.receiptFile+'.'+requestId;
            try {
              await writeFile(temporary,JSON.stringify({package:PACKAGE,target,previous:this.current,dependency:installedDependency(this.ctx.profileContext),pid:process.pid,processStart:PROCESS_START})+'\n',{mode:0o600,flag:'wx'});
              await rename(temporary,this.receiptFile);
            } catch {await rm(temporary,{force:true}).catch(()=>{});}
          }
          this.state={...this.state,status:'RESTART_REQUIRED',error:null};
        }
        else if(result.application==='applied'&&result.bundle===PACKAGE&&result.packageResult?.exitCode===0)
          this.state={...this.state,status:'UPDATED',error:null};
        else this.state={...this.state,status:'UPDATE_FAILED',error:installationError(result)};
      } catch {this.state={...this.state,status:'UPDATE_FAILED',error:'INSTALL_UNCONFIRMED'};}
      finally {this.installing=null;}
      return this.snapshot();
    });
    return this.snapshot();
  }
  close(){this.closed=true;this.abort.abort();}
}
