#!/usr/bin/env node
import { pythonExecutable, nativeExecutable, nullDevice } from '../src/platform.mjs';
import { spawnSync, spawn } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync, existsSync, realpathSync, lstatSync, openSync, closeSync, readSync, writeSync, unlinkSync } from 'node:fs';
import { resolve, join, dirname, isAbsolute, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { createInterface } from 'node:readline';
import { catalog } from '../mcp/catalog.mjs';
import { skillDefinitions, skillCatalog, discover } from '../src/skills.mjs';
import { kdenseIndex, verifyKdense } from '../src/kdense.mjs';
const version=JSON.parse(readFileSync(new URL('../package.json',import.meta.url),'utf8')).version;
import { Store } from '../src/store.mjs';
import { VersionPolicy } from '../src/version-check.mjs';
import { localContext } from '../src/local-executor.mjs';
import { processJSON,resourcePath } from '../src/executor.mjs';
import { openExternal } from '../src/artifact-files.mjs';
const args=process.argv.slice(2);const command=args.shift();
const option=(key,fallback)=>{const i=args.indexOf(key);return i<0?fallback:args[i+1];};
const hash=b=>createHash('sha256').update(b).digest('hex');
const emit=v=>console.log(JSON.stringify(v,null,2));
const safePath=(root,path)=>{if(typeof path!=='string'||isAbsolute(path)||path.split(/[\\/]/).includes('..')||path.includes('\0'))throw Error('UNSAFE_BUNDLE_PATH');const target=resolve(root,path);if(target===root||!target.startsWith(root+sep))throw Error('UNSAFE_BUNDLE_PATH');return target;};
const packageLocks=rows=>rows.map(p=>[p.id,p.version,p.location??null,p.importFileSHA256??null,p.metadataMD5??null]);
function copyExternal(artifact,target,externalRoot){
  if(!externalRoot)throw Error('EXTERNAL_INPUT_REQUIRES_--external-root');
  const source=openExternal({...artifact.storage,root:resolve(externalRoot)}),digest=createHash('sha256');let output,bytes=0,complete=false;
  try{output=openSync(target,'wx',0o600);const chunk=Buffer.allocUnsafe(1024*1024);
    for(let n;(n=readSync(source,chunk,0,chunk.length,null))>0;){digest.update(chunk.subarray(0,n));bytes+=n;for(let offset=0;offset<n;)offset+=writeSync(output,chunk,offset,n-offset);}
    if(bytes!==artifact.bytes||digest.digest('hex')!==artifact.sha256)throw Error('EXTERNAL_INPUT_HASH_OR_SIZE_MISMATCH');complete=true;
  }finally{closeSync(source);if(output!==undefined){closeSync(output);if(!complete)unlinkSync(target);}}
}
async function main(){
  if(command==='compute-ssh-setup'){
    const {ComputeService}=await import('../src/compute/service.mjs');
    const root=realpathSync(resolve(option('--project-root',process.cwd()))),stateRoot=option('--state-root'),alias=option('--alias');
    if(!stateRoot||!alias||!args.includes('--connect-and-install'))throw Error('REQUIRES_--state-root_--alias_--connect-and-install');
    const store=new Store(resolve(stateRoot)),scope={root,project:`project-${hash(root).slice(0,24)}`,session:option('--session','interactive-cli')};
    const service={store,config:{python:pythonExecutable(),r:nativeExecutable('Rscript')}};const compute=new ComputeService(service);service.compute=compute;
    try{
      const requestId=option('--request-id')??compute.requestBackend(scope,{type:'ssh',name:alias,alias}).id;
      emit(await compute.setupSSH(scope,requestId,{alias},{actor:'user',identity:'local-cli-operator',source:'TRUSTED_CONFIGURATION'}));
    }finally{await compute.close();store.close();}
    return;
  }
  if(command==='software-check'||command==='software-decide'){
    const stateRoot=resolve(option('--state-root',join(process.cwd(),'.science-version-state'))),store=new Store(stateRoot);
    const scope={root:process.cwd(),project:hash(process.cwd()),session:'interactive-cli'},config={python:option('--python',pythonExecutable()),r:option('--r',nativeExecutable('Rscript'))},service={ctx:localContext(),config,store},policy=new VersionPolicy(service);
    try{
      if(command==='software-check'){emit(await policy.check(scope,{language:option('--language','python'),packages:option('--packages','').split(',').filter(Boolean),taskId:option('--task','cli')}));return;}
      if(!process.stdin.isTTY)throw Error('REAL_INTERACTIVE_USER_DECISION_REQUIRED');
      const check=policy.scoped(scope,args[0],'software-check'),rl=createInterface({input:process.stdin,output:process.stdout});
      const ask=prompt=>new Promise(accept=>rl.question(prompt,accept)),choices=[];
      try{for(const row of check.software){const answer=await ask(`${row.id}: installed=${row.currentVersion}, latest=${row.latestStable??'NOT_VERIFIED'} [keep/update/exact version]: `);choices.push({id:row.id,action:answer==='keep'?'KEEP':answer==='update'?'UPDATE':'SPECIFY',version:answer});}emit(policy.decide(scope,{checkId:check.id,choices},{actor:'user',identity:'interactive-local-operator',source:'INTERACTIVE_CLI'}));}finally{rl.close();}
    }finally{store.close();}return;
  }
  if(command==='plot-replay'){
    if(!args.includes('--execute'))throw Error('PLOT_REPLAY_REQUIRES_--execute');
    const bundle=JSON.parse(readFileSync(args[0],'utf8'));if(bundle.format!=='science-plot-reproduction/1')throw Error('INVALID_PLOT_BUNDLE');
    const dest=resolve(args[1]);if(existsSync(dest))throw Error('DESTINATION_MUST_BE_NEW');
    const {spec,revision}=bundle;const language=spec.language;if(!['r','python'].includes(language))throw Error('LANGUAGE_INVALID');
    const exe=option(language==='r'?'--r':'--python',language==='r'?nativeExecutable('Rscript'):pythonExecutable());
    const config={python:option('--python',pythonExecutable()),r:option('--r',nativeExecutable('Rscript'))};const policy=new VersionPolicy({ctx:localContext(),config});
    const observed=await policy.probe({root:process.cwd(),session:'cli'},language,revision.environment.packages.map(p=>p.importName??p.name),exe,language==='r'&&option('--r-library')?{R_LIBS_USER:option('--r-library')}:{});
    if(observed.version!==revision.environment.version||observed.identity.sha256!==revision.environment.identity.sha256||JSON.stringify(packageLocks(observed.packages))!==JSON.stringify(packageLocks(revision.environment.packages)))throw Error('PLOT_REPLAY_LOCKED_ENVIRONMENT_DRIFTED');
    mkdirSync(dest,{recursive:true,mode:0o700});if(realpathSync(dest)!==dest)throw Error('DESTINATION_MUST_BE_CANONICAL');
    const blobs=new Map(bundle.blobs.map(b=>{const bytes=Buffer.from(b.base64,'base64');if(bytes.length>32*1024*1024||hash(bytes)!==b.sha256)throw Error('BLOB_HASH_MISMATCH');return[b.sha256,bytes];}));
    const artifact=id=>{const a=bundle.artifacts.find(a=>a.id===id);if(!a||!blobs.has(a.sha256))throw Error('MISSING_ARTIFACT_BLOB');return blobs.get(a.sha256);};
    const inputPath=join(dest,'input.json'),codePath=join(dest,language==='r'?'recipe.R':'recipe.py');writeFileSync(inputPath,artifact(spec.inputId));writeFileSync(codePath,artifact(revision.codeArtifactId));writeFileSync(join(dest,'parameters.json'),JSON.stringify(revision.parameters,null,2));writeFileSync(join(dest,'ParameterSchema.json'),JSON.stringify(revision.schema,null,2));writeFileSync(join(dest,'environment.json'),JSON.stringify(revision.environment,null,2));writeFileSync(join(dest,'README.md'),bundle.README);
    if(bundle.figureProvenance)writeFileSync(join(dest,'figure-provenance.json'),JSON.stringify(bundle.figureProvenance,null,2));
    if(bundle.figureAudit)writeFileSync(join(dest,'figure-audit.json'),JSON.stringify(bundle.figureAudit,null,2));
    for(const record of bundle.figureAudit?.records??[]){if(record.artifactId){const bytes=artifact(record.artifactId);const directory=join(dest,'figure-artifacts');mkdirSync(directory,{recursive:true});writeFileSync(join(directory,hash(bytes)+'.json'),bytes);}}
    const requestPath=join(dest,'request.json');writeFileSync(requestPath,JSON.stringify({input:inputPath,directory:dest,type:spec.type,parameters:revision.parameters}));
    await processJSON(localContext(),{root:dest,session:'cli'},exe,[...(language==='r'?['--vanilla']:['-B']),codePath,requestPath],{timeoutMs:120000,env:language==='r'&&option('--r-library')?{R_LIBS_USER:option('--r-library')}:{}});
    const expected=JSON.parse(artifact(revision.resultArtifactId)),actual=JSON.parse(readFileSync(join(dest,'results.json')));const tolerance=revision.numericalTolerance;
    const equal=(a,b)=>typeof a==='number'&&typeof b==='number'?Math.abs(a-b)<=tolerance.atol+tolerance.rtol*Math.abs(a):Array.isArray(a)?Array.isArray(b)&&a.length===b.length&&a.every((x,i)=>equal(x,b[i])):a&&typeof a==='object'?b&&Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>equal(a[k],b[k])):a===b;
    const bytesEqual=hash(readFileSync(join(dest,'figure.'+revision.parameters.format)))===bundle.artifacts.find(a=>a.id===revision.figureArtifactId).sha256;
    const report={status:equal(expected,actual)?'PASS_NUMERICAL_EQUIVALENCE':'FAIL_NUMERICAL_RESULTS',imageBytesEqual:bytesEqual,numericalTolerance:tolerance,scientificValidation:'NOT_IMPLIED',originalRevision:revision.id};writeFileSync(join(dest,'replay-report.json'),JSON.stringify(report,null,2));emit(report);if(report.status!=='PASS_NUMERICAL_EQUIVALENCE')process.exitCode=2;return;
  }
  if(command==='nfcore'){
    const python=option('--python',pythonExecutable());const index=args.indexOf('--python');
    if(index>=0){if(!args[index+1])throw Error('NFCORE_PYTHON_PATH_REQUIRED');args.splice(index,2);}
    const script=fileURLToPath(new URL('../skills/science-nfcore/scripts/nfcore.py',import.meta.url));
    const child=spawn(python,[script,...args],{stdio:'inherit'});
    const interrupt=()=>child.kill('SIGINT');const terminate=()=>child.kill('SIGTERM');
    process.on('SIGINT',interrupt);process.on('SIGTERM',terminate);
    try{process.exitCode=await new Promise((accept,reject)=>{child.once('error',reject);child.once('exit',(code)=>accept(code??1));});}
    finally{process.off('SIGINT',interrupt);process.off('SIGTERM',terminate);}
    return;
  }
  if(command==='figure'||command==='plottie'){
    const python=option('--python',existsSync('/opt/homebrew/bin/python3')?'/opt/homebrew/bin/python3':pythonExecutable());const index=args.indexOf('--python');
    if(index>=0){if(!args[index+1])throw Error('PLOTTIE_PYTHON_PATH_REQUIRED');args.splice(index,2);}
    const script=fileURLToPath(new URL('../skills/science-figure-style/plottie/studio_hub.py',import.meta.url));
    const child=spawn(python,[script,...args],{stdio:'inherit'});
    const interrupt=()=>child.kill('SIGINT');const terminate=()=>child.kill('SIGTERM');
    process.on('SIGINT',interrupt);process.on('SIGTERM',terminate);
    try{process.exitCode=await new Promise((accept,reject)=>{child.once('error',reject);child.once('exit',(code)=>accept(code??1));});}
    finally{process.off('SIGINT',interrupt);process.off('SIGTERM',terminate);}
    return;
  }
  if(command==='doctor'){
    const python=option('--python',pythonExecutable()),r=option('--r',nativeExecutable('Rscript'));
    const probe=(exe,argv)=>{const p=spawnSync(exe,argv,{encoding:'utf8',timeout:15000,maxBuffer:64000,env:{...process.env,PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1',R_ENVIRON_USER:nullDevice,R_PROFILE_USER:nullDevice}});return{executable:exe,status:p.status===0?'PROBE_PASS':'UNAVAILABLE',detail:(p.stdout||p.stderr||p.error?.code||'').slice(0,2000)};};
    emit({version,node:process.version,python:probe(python,['-c','import sys,json;print(json.dumps({"version":sys.version,"executable":sys.executable}))']),shiny:probe(r,['--vanilla','-e','for(p in c("shiny","httpuv","curl","jsonlite")){cat(p,requireNamespace(p,quietly=TRUE),"\\n");if(!requireNamespace(p,quietly=TRUE))quit(status=2)}']),r:probe(r,['--vanilla','-e','cat(as.character(getRversion()), " jsonlite=", requireNamespace("jsonlite",quietly=TRUE)); if(!requireNamespace("jsonlite",quietly=TRUE)) quit(status=2)']),skills:skillCatalog().length,skillLibrary:{workbench:skillDefinitions().length,kdense:kdenseIndex().skills.length,commit:kdenseIndex().commit,dependencies:'NOT_PROBED'},connectorGroups:catalog().length,modelLive:'NOT_RUN',scientificValidation:'NOT_RUN'});return;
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
    for(const artifact of bundle.artifacts){if(artifact.storage?.kind!=='external'&&!blobs.has(artifact.sha256))throw Error('MISSING_BLOB');if(inputIds.has(artifact.id)&&artifact.source?.kind==='workspace'){const target=safePath(dest,artifact.source.path);mkdirSync(dirname(target),{recursive:true});if(artifact.storage?.kind==='external')copyExternal(artifact,target,option('--external-root'));else writeFileSync(target,blobs.get(artifact.sha256),{flag:'wx'});}}
    for(const path of bundle.run.declaredOutputs??[])mkdirSync(dirname(safePath(dest,path)),{recursive:true});
    writeFileSync(join(dest,'reproduction-manifest.json'),JSON.stringify(bundle,null,2));
    if(command==='unpack'){emit({status:'UNPACKED_RERUN_NOT_RUN',directory:dest});return;}
    if(!args.includes('--execute'))throw Error('REPLAY_REQUIRES_EXPLICIT_--execute');
    if(!['python','r'].includes(bundle.run.language))throw Error('LANGUAGE_INVALID');
    const language=bundle.run.language;const exe=option(language==='python'?'--python':'--r',language==='python'?pythonExecutable():nativeExecutable('Rscript'));
    if(bundle.run.lockedEnvironment){const locked=bundle.run.lockedEnvironment,policy=new VersionPolicy({ctx:localContext(),config:{python:option('--python',pythonExecutable()),r:option('--r',nativeExecutable('Rscript'))}});const observed=await policy.probe({root:process.cwd(),session:'cli'},language,locked.packages.map(p=>p.ecosystem==='cli'?'cli:'+p.name:p.importName??p.name),exe);if(observed.version!==locked.version||observed.identity.sha256!==locked.identity.sha256||JSON.stringify(packageLocks(observed.packages))!==JSON.stringify(packageLocks(locked.packages)))throw Error('REPLAY_LOCKED_ENVIRONMENT_DRIFTED_CREATE_NEW_RUN');}
    const worker=fileURLToPath(new URL(language==='python'?'../workers/python.py':'../workers/r.R',import.meta.url));
    const child=spawn(exe,[...(language==='python'?['-u','-B']:['--vanilla']),worker],{cwd:dest,stdio:['pipe','pipe','pipe'],env:{...process.env,PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1',MPLBACKEND:'Agg',R_PROFILE_USER:nullDevice,R_ENVIRON_USER:nullDevice}});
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
  console.log('Science Workbench '+version+'\n  software-check --language python|r --packages COMMA_LIST [--state-root DIR]\n  software-decide CHECK_ID (interactive user only)\n  plot-replay BUNDLE NEW_DIRECTORY --execute --python EXECUTABLE|--r EXECUTABLE\n  doctor [--python executable] [--r executable]\n  skills [--source all|workbench|kdense]\n  skills search QUERY [--source all|workbench|kdense]\n  skills info NAME | skills verify\n  catalog [group] | mcp-config\n  nfcore [--python executable] <doctor|catalog|list|inspect|sheet|prepare|launch|resume|status|docker> [args]\n  figure [--python executable] <list|verify|test|render|open-shiny|analyze|ingest|remove|studio|catalog> [args]\n  unpack bundle.json NEW_DIRECTORY\n  replay bundle.json NEW_DIRECTORY --execute [--python executable] [--r executable]\n\nInstall: dsh plugin --profile <profile> add <package.tgz>\nSelect the Science agent preset. Replays execute the bundle\'s captured code in a new directory.');
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
