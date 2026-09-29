#!/usr/bin/env node
import { spawnSync, spawn } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync, existsSync, realpathSync, lstatSync } from 'node:fs';
import { resolve, join, dirname, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { createInterface } from 'node:readline';
import { catalog } from '../mcp/catalog.mjs';
import { skillDefinitions, skillCatalog, discover } from '../src/skills.mjs';
import { kdenseIndex, verifyKdense } from '../src/kdense.mjs';
const version=JSON.parse(readFileSync(new URL('../package.json',import.meta.url),'utf8')).version;
const args=process.argv.slice(2);const command=args.shift();
const option=(key,fallback)=>{const i=args.indexOf(key);return i<0?fallback:args[i+1];};
const hash=b=>createHash('sha256').update(b).digest('hex');
const emit=v=>console.log(JSON.stringify(v,null,2));
const safePath=(root,path)=>{if(typeof path!=='string'||isAbsolute(path)||path.split(/[\\/]/).includes('..')||path.includes('\0'))throw Error('UNSAFE_BUNDLE_PATH');const target=resolve(root,path);if(target===root||!target.startsWith(root+'/'))throw Error('UNSAFE_BUNDLE_PATH');return target;};
async function main(){
  if(command==='nfcore'){
    const python=option('--python','python3');const index=args.indexOf('--python');
    if(index>=0){if(!args[index+1])throw Error('NFCORE_PYTHON_PATH_REQUIRED');args.splice(index,2);}
    const script=fileURLToPath(new URL('../skills/science-nfcore/scripts/nfcore.py',import.meta.url));
    const child=spawn(python,[script,...args],{stdio:'inherit'});
    const interrupt=()=>child.kill('SIGINT');const terminate=()=>child.kill('SIGTERM');
    process.on('SIGINT',interrupt);process.on('SIGTERM',terminate);
    try{process.exitCode=await new Promise((accept,reject)=>{child.once('error',reject);child.once('exit',(code)=>accept(code??1));});}
    finally{process.off('SIGINT',interrupt);process.off('SIGTERM',terminate);}
    return;
  }
  if(command==='doctor'){
    const python=option('--python','python3'),r=option('--r','Rscript');
    const probe=(exe,argv)=>{const p=spawnSync(exe,argv,{encoding:'utf8',timeout:15000,maxBuffer:64000,env:{...process.env,PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1',R_ENVIRON_USER:'/dev/null',R_PROFILE_USER:'/dev/null'}});return{executable:exe,status:p.status===0?'PROBE_PASS':'UNAVAILABLE',detail:(p.stdout||p.stderr||p.error?.code||'').slice(0,2000)};};
    emit({version,node:process.version,python:probe(python,['-c','import sys,json;print(json.dumps({"version":sys.version,"executable":sys.executable}))']),r:probe(r,['--vanilla','-e','cat(as.character(getRversion()), " jsonlite=", requireNamespace("jsonlite",quietly=TRUE)); if(!requireNamespace("jsonlite",quietly=TRUE)) quit(status=2)']),skills:skillCatalog().length,skillLibrary:{workbench:skillDefinitions().length,kdense:kdenseIndex().skills.length,commit:kdenseIndex().commit,dependencies:'NOT_PROBED'},connectorGroups:catalog().length,modelLive:'NOT_RUN',scientificValidation:'NOT_RUN'});return;
  }
  if(command==='catalog'){emit(catalog(args[0]));return;}
  if(command==='skills'){
    if(args[0]==='verify'){const report=verifyKdense();emit(report);if(report.status!=='PASS')process.exitCode=1;return;}
    if(args[0]==='search'){if(!args[1])throw Error('SKILL_QUERY_REQUIRED');emit(discover(args[1],8,option('--source','all')));return;}
    if(args[0]==='info'){const entry=skillCatalog().find(s=>s.name===args[1]);if(!entry)throw Error('SKILL_NOT_FOUND');const {content,...summary}=entry;emit(summary);return;}
    if(args.length&&args[0]!=='--source')throw Error('UNKNOWN_SKILLS_COMMAND');
    emit(skillCatalog(option('--source','all')).map(({name,description,source,commit})=>({name,description,source,...commit?{commit}:{}})));return;
  }
  if(command==='mcp-config'){emit({name:'@deepseek-ai/dsh-mcp-client',config:{transport:'stdio',serverName:'science',command:process.execPath,args:[fileURLToPath(new URL('../mcp/server.mjs',import.meta.url))],env:{},cwd:process.cwd(),failOnStartupError:false,toolCallTimeoutMs:40000}});return;}
  if(command==='unpack'||command==='replay'){
    const bundle=JSON.parse(readFileSync(args[0],'utf8'));if(bundle.format!=='science-reproduction-bundle/1'||!Array.isArray(bundle.cells)||!Array.isArray(bundle.artifacts))throw Error('INVALID_BUNDLE');
    if(bundle.cells.length>500||bundle.artifacts.length>48)throw Error('BUNDLE_LIMIT');
    const dest=resolve(args[1]);if(existsSync(dest))throw Error('DESTINATION_MUST_BE_NEW');mkdirSync(dest,{recursive:true,mode:0o700});
    if(realpathSync(dest)!==dest)throw Error('DESTINATION_MUST_BE_CANONICAL');
    const blobs=new Map(bundle.blobs.map(b=>{const bytes=Buffer.from(b.base64,'base64');if(bytes.length>32*1024*1024||hash(bytes)!==b.sha256)throw Error('BLOB_HASH_MISMATCH');return[b.sha256,bytes];}));
    const inputIds=new Set(bundle.replayInputs??bundle.run.inputs??[]);
    for(const artifact of bundle.artifacts){if(!blobs.has(artifact.sha256))throw Error('MISSING_BLOB');if(inputIds.has(artifact.id)&&artifact.source?.kind==='workspace'){const target=safePath(dest,artifact.source.path);mkdirSync(dirname(target),{recursive:true});writeFileSync(target,blobs.get(artifact.sha256),{flag:'wx'});}}
    for(const path of bundle.run.declaredOutputs??[])mkdirSync(dirname(safePath(dest,path)),{recursive:true});
    writeFileSync(join(dest,'reproduction-manifest.json'),JSON.stringify(bundle,null,2));
    if(command==='unpack'){emit({status:'UNPACKED_RERUN_NOT_RUN',directory:dest});return;}
    if(!args.includes('--execute'))throw Error('REPLAY_REQUIRES_EXPLICIT_--execute');
    if(!['python','r'].includes(bundle.run.language))throw Error('LANGUAGE_INVALID');
    const language=bundle.run.language;const exe=option(language==='python'?'--python':'--r',language==='python'?'python3':'Rscript');
    const worker=fileURLToPath(new URL(language==='python'?'../workers/python.py':'../workers/r.R',import.meta.url));
    const child=spawn(exe,[...(language==='python'?['-u','-B']:['--vanilla']),worker],{cwd:dest,stdio:['pipe','pipe','pipe'],env:{...process.env,PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1',MPLBACKEND:'Agg',R_PROFILE_USER:'/dev/null',R_ENVIRON_USER:'/dev/null'}});
    let stderr='';child.stderr.on('data',b=>{stderr=(stderr+b).slice(-12000);});const lines=createInterface({input:child.stdout});const iterator=lines[Symbol.asyncIterator]();
    const timeout=setTimeout(()=>child.kill('SIGKILL'),Math.min(3600000,Number(option('--timeout-ms','120000'))));const cells=[];
    try{
      for(let i=0;i<bundle.cells.length;i++){child.stdin.write(JSON.stringify({id:String(i),code:bundle.cells[i].code})+'\n');const next=await iterator.next();if(next.done)throw Error('REPLAY_KERNEL_EXITED:'+stderr);const result=JSON.parse(next.value);if(result.id!==String(i))throw Error('REPLAY_PROTOCOL_ERROR');cells.push(result);}
      const comparisons=(bundle.run.outputs??[]).map(id=>{const a=bundle.artifacts.find(x=>x.id===id);const path=safePath(dest,a.source.path);const safe=existsSync(path)&&!lstatSync(path).isSymbolicLink()&&realpathSync(path).startsWith(dest+'/');const actual=safe?hash(readFileSync(path)):null;return{id,path:a.source.path,expected:a.sha256,actual,match:actual===a.sha256};});
      const status=bundle.run.status!=='COMPLETED'||!cells.at(-1)?.ok?'FAIL':!comparisons.length?'INCONCLUSIVE_NO_OUTPUTS':comparisons.every(c=>c.match)?'PASS_EXACT_OUTPUT_BYTES':'DIFFERENT_OUTPUT_BYTES';
      const report={status,scientificValidation:'NOT_IMPLIED',originalRun:bundle.run.id,comparisons,cells,recordedEnvironment:bundle.run.environment,replayedEnvironment:cells.at(-1)?.environment,caveats:bundle.caveats};
      writeFileSync(join(dest,'replay-report.json'),JSON.stringify(report,null,2));emit({status,directory:dest,report:join(dest,'replay-report.json')});if(status!=='PASS_EXACT_OUTPUT_BYTES')process.exitCode=2;
    }finally{clearTimeout(timeout);child.stdin.end();child.kill('SIGTERM');lines.close();}
    return;
  }
  console.log('Science Workbench '+version+'\n  doctor [--python executable] [--r executable]\n  skills [--source all|workbench|kdense]\n  skills search QUERY [--source all|workbench|kdense]\n  skills info NAME | skills verify\n  catalog [group] | mcp-config\n  nfcore [--python executable] <doctor|catalog|list|inspect|sheet|prepare|launch|resume|status|docker> [args]\n  unpack bundle.json NEW_DIRECTORY\n  replay bundle.json NEW_DIRECTORY --execute [--python executable] [--r executable]\n\nInstall: dsh plugin --profile <profile> add <package.tgz>\nSelect the Science agent preset. Replays execute the bundle\'s captured code in a new directory.');
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
