import {spawn} from 'node:child_process';
import {join} from 'node:path';
import {pythonExecutable} from '../platform.mjs';
import {plottieRoot} from '../plottie-templates.mjs';

const MAX_BYTES=8*1024*1024;
const tablePath=path=>typeof path==='string'&&/\.(csv|tsv|txt)$/i.test(path);

export async function readPlotData(workspace,scope,selection){
  if(!selection||!tablePath(selection.path))throw Error('PLOT_DATA_TABLE_REQUIRED');
  let file=await workspace.read(scope,selection.source,selection.path);
  if(file.size>MAX_BYTES)throw Error('PLOT_DATA_MAX_8_MIB');
  if(file.truncated)file=await workspace.read(scope,selection.source,selection.path,{download:true});
  if(file.truncated)throw Error('PLOT_DATA_INCOMPLETE');
  const bytes=Buffer.from(file.base64,'base64');
  if(bytes.length>MAX_BYTES||bytes.length!==file.size)throw Error('PLOT_DATA_INCOMPLETE');
  return {name:file.name,text:new TextDecoder('utf-8',{fatal:true}).decode(bytes)};
}

export function analyzePlotTables(tables,{python=pythonExecutable()}={}){
  return new Promise((resolve,reject)=>{
    const child=spawn(python,[join(plottieRoot,'data_recommendations.py')],{stdio:['pipe','pipe','pipe'],windowsHide:true});
    let output='',error='',done=false;
    const finish=(err,value)=>{if(done)return;done=true;clearTimeout(timeout);err?reject(err):resolve(value);};
    const timeout=setTimeout(()=>{child.kill();finish(Error('PLOT_DATA_CHECK_TIMEOUT'));},30000);
    child.on('error',e=>finish(e));child.stdin.on('error',e=>finish(e));
    child.stdout.on('data',chunk=>{output+=chunk;if(output.length>1024*1024){child.kill();finish(Error('PLOT_DATA_CHECK_TOO_LARGE'));}});
    child.stderr.on('data',chunk=>{if(error.length<1000)error+=chunk;});
    child.on('close',code=>{try{const value=JSON.parse(output);if(code!==0||value.error)throw Error(value.error||error||'PLOT_DATA_CHECK_FAILED');finish(null,value);}catch(e){finish(e);}});
    child.stdin.end(JSON.stringify({tables}));
  });
}

// Inspect only the session's workspace and conventional result directories.
// A selected remote table is read through WorkspaceService's normal scope checks.
export async function recommendWorkspaceData(workspace,scope,selection,{analyze=analyzePlotTables}={}){
  const files=[];
  const add=(source,path)=>{if(tablePath(path)&&!files.some(f=>f.source===source&&f.path===path))files.push({source,path});};
  if(selection)add(selection.source,selection.path);
  const dirs=[''];
  for(let i=0;i<dirs.length&&i<8;i++){
    try{
      const listing=await workspace.list(scope,'local',dirs[i]);
      for(const entry of listing.entries){
        const path=[dirs[i],entry.name].filter(Boolean).join('/');
        if(entry.type==='file'&&entry.size<=MAX_BYTES)add('local',path);
        else if(entry.type==='directory'&&/^(data|results?|outputs?|tables?)$/i.test(entry.name)&&dirs[i].split('/').filter(Boolean).length<2)dirs.push(path);
      }
    }catch(error){if(i===0&&!selection)throw error;}
  }
  const candidates=selection?files.slice(0,1):files.slice(0,6);
  const readable=[],errors=[];
  for(const file of candidates){try{readable.push({...await readPlotData(workspace,scope,file),file});}catch(e){errors.push({file,error:e.message});}}
  const reports=readable.length?await analyze(readable.map(({name,text})=>({name,text}))):[];
  const index=reports.findIndex(r=>r.recommendations?.length),chosen=index>=0?index:0;
  return {files:files.slice(0,100),file:readable[chosen]?.file??selection??null,report:reports[chosen]??null,
    error:reports[chosen]?.error??errors[0]?.error??null,checked_files:readable.length};
}

export async function transferPlotData(launched,data){
  const hub=new URL(launched.hubUrl);
  if(hub.protocol!=='http:'||hub.hostname!=='127.0.0.1'||hub.username||hub.password)throw Error('PLOT_STUDIO_LOCAL_URL_REQUIRED');
  const response=await fetch(new URL('/api/recommendations',hub),{method:'POST',redirect:'error',signal:AbortSignal.timeout(30000),
    headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();if(!response.ok||result.error)throw Error(result.error||'PLOT_DATA_TRANSFER_FAILED');return result;
}
