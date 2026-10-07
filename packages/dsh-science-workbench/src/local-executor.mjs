// Explicit standalone CLI context. Host tools always use native services instead.
import { spawn,spawnSync } from 'node:child_process';
import { accessSync,constants } from 'node:fs';
import { isAbsolute } from 'node:path';
export function localContext(){return {sessions:{get:()=>({})},sandboxPolicy:{resolve:()=>({mode:'danger-full-access'})},subprocess:{
 async resolveExecutable(name){if(isAbsolute(name)){try{accessSync(name,constants.X_OK);return name;}catch{return null;}}const r=spawnSync('which',[name],{encoding:'utf8'});return r.status===0?r.stdout.trim():null;},
 spawn({argv,cwd,env}){const child=spawn(argv[0],argv.slice(1),{cwd,env:{...process.env,...env},stdio:['pipe','pipe','pipe']});let stderr='';child.stderr.on('data',b=>stderr=(stderr+b).slice(-16000));const done=new Promise((accept,reject)=>{child.once('error',reject);child.once('exit',(code,signal)=>accept({exitCode:code,signal}));});return {stdin:child.stdin,stdout:child.stdout,done,terminate:()=>child.kill('SIGTERM'),collected:{stderr:{readFrom:()=>({text:stderr})}}};}
 }};}
