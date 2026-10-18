import { existsSync, realpathSync } from 'node:fs';
import { delimiter, dirname, isAbsolute, join, parse, win32 } from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const windows = process.platform === 'win32';
export const nullDevice = windows ? 'NUL' : '/dev/null';
export function nativeEnvironment() {
  if (!windows) return {PATH:'/usr/local/bin:/usr/bin:/bin', LANG:'C.UTF-8'};
  // Credentials and arbitrary application environment variables stay out of RPCs.
  return Object.fromEntries(['SystemRoot','WINDIR','ComSpec','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA']
    .filter(k=>process.env[k]).map(k=>[k,process.env[k]]).concat([['PATH',process.env.PATH??process.env.Path??''],['PYTHONUTF8','1']]));
}
export function nativeExecutable(name) {
  if(isAbsolute(name)) return existsSync(name) ? realpathSync(name) : name;
  const names=windows && !/\.exe$/i.test(name) ? [name+'.exe',name] : [name];
  for(const dir of (process.env.PATH??process.env.Path??'').split(delimiter))
    for(const file of names) {const path=join(dir.replace(/^"|"$/g,''),file);if(existsSync(path))return realpathSync(path);}
  if(windows && name==='Rscript' && process.env.R_HOME) return join(process.env.R_HOME,'bin','Rscript.exe');
  return name;
}
export const pythonExecutable = () => nativeExecutable(windows?'python':'python3');
export const sshExecutable = () => windows ? join(process.env.SystemRoot??'C:\\Windows','System32','OpenSSH','ssh.exe') : '/usr/bin/ssh';
export async function terminalArgv(resolveExecutable) {
  if(windows) {
    for(const name of ['pwsh.exe',join(process.env.SystemRoot??'C:\\Windows','System32','WindowsPowerShell','v1.0','powershell.exe')]) {
      const executable=await resolveExecutable(name);
      if(executable)return [executable,'-NoLogo','-NoProfile','-NoExit','-Command',
        '$OutputEncoding = [System.Text.UTF8Encoding]::new($false); [Console]::InputEncoding = $OutputEncoding; [Console]::OutputEncoding = $OutputEncoding'];
    }
    throw Error('WORKSPACE_POWERSHELL_NOT_FOUND');
  }
  const shell=await resolveExecutable('/bin/bash')??await resolveExecutable('/bin/sh');
  if(!shell)throw Error('WORKSPACE_SHELL_NOT_FOUND');
  return [shell,'-l'];
}
// File identifiers are portable relative names, even when the host uses drive letters.
export function portableRelative(value, {empty=false}={}) {
  return typeof value==='string' && (empty||value.length>0) && !/[\\\x00-\x1f:]/.test(value)
    && !value.startsWith('/') && value.split('/').every(p=>p!=='.'&&p!=='..'&&(!p?empty:true)
      && !/[. ]$/.test(p) && !/[<>"|?*]/.test(p) && !/^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/i.test(p));
}
export const hostRoot = root => parse(root).root;
export const absoluteHostPath = value => typeof value==='string' && isAbsolute(value) && (!windows || win32.parse(value).root.length>1);
export function protectControlDirectory(path, python=pythonExecutable()) {
  if(!windows)return;
  const script=fileURLToPath(new URL('../workers/compute/',import.meta.url));
  const result=spawnSync(python,['-I','-c','import sys;sys.path.insert(0,sys.argv[1]);import win32_job;win32_job.private_directory(sys.argv[2])',script,path],{env:nativeEnvironment(),encoding:'utf8',windowsHide:true});
  if(result.status!==0)throw Error('SCIENCE_WINDOWS_PRIVATE_ACL_FAILED:'+result.stderr);
}
export function localRuntimeDefaults(python=pythonExecutable(), r=nativeExecutable('Rscript')) {
  if(!windows)return {executables:['/usr/bin/python3','/usr/bin/Rscript'],runtime_roots:[]};
  const executables=[python,r].filter(p=>isAbsolute(p)&&existsSync(p));
  const result=spawnSync(python,['-I','-c','import json,sys; print(json.dumps([sys.prefix,sys.base_prefix]))'],{encoding:'utf8',env:nativeEnvironment(),windowsHide:true});
  const roots=result.status===0?JSON.parse(result.stdout):[];
  if(isAbsolute(r)&&existsSync(r)){
    const home=spawnSync(r,['--vanilla','-e','cat(normalizePath(c(R.home(),.libPaths()),winslash="/"),sep="\\n")'],{encoding:'utf8',env:nativeEnvironment(),windowsHide:true});
    if(home.status===0)roots.push(...home.stdout.trim().split(/\r?\n/));
  }
  return {executables,runtime_roots:[...new Set(roots)]};
}
