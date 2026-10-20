import test from 'node:test';
import assert from 'node:assert/strict';
import {Readable} from 'node:stream';
import {readPlotData,recommendWorkspaceData} from '../../packages/dsh-science-workbench/src/workspace/plot-data.mjs';
import {workspaceHandler} from '../../packages/dsh-science-workbench/src/workspace/http.mjs';

const scope={session:'owned',root:'/owned',project:'science'};
const table=(text)=>({name:'data.tsv',base64:Buffer.from(text).toString('base64'),size:Buffer.byteLength(text),truncated:false});

test('workspace recommendations prioritize the selected scoped table and transfer its complete bytes',async()=>{
  const calls=[],full='gene,log2FC,padj\nA,2,0.01\n';
  const workspace={async list(s,id,path){assert.equal(s,scope);return {entries:path?[]:[{name:'data.tsv',type:'file',size:24}]};},
    async read(s,id,path,options){assert.equal(s,scope);calls.push({id,path,options});return options?.download?table(full):{...table(full.slice(0,10)),size:Buffer.byteLength(full),truncated:true};}};
  const chosen={source:'backend:owned',path:'results/current.tsv'};
  const result=await recommendWorkspaceData(workspace,scope,chosen,{analyze:async tables=>{assert.equal(tables[0].text,full);return [{recommendations:[{skill_id:'plot-volcano'}]}];}});
  assert.deepEqual(result.file,chosen);assert.equal(result.checked_files,1);
  assert.deepEqual(calls.map(c=>c.id),['backend:owned','backend:owned']);
  assert.equal(calls[1].options.download,true);assert.ok(!JSON.stringify(result).includes('log2FC'));
});

test('automatic discovery uses bounded workspace directories and selects a compatible table',async()=>{
  const directories=[],workspace={async list(_s,id,path){assert.equal(id,'local');directories.push(path);return {entries:path==='results'?[{name:'deseq.tsv',type:'file',size:30}]:path?[]:[{name:'results',type:'directory'},{name:'secrets',type:'directory'},{name:'notes.csv',type:'file',size:10}]};},async read(){return table('a,b\n1,2\n');}};
  const result=await recommendWorkspaceData(workspace,scope,null,{analyze:async tables=>tables.map((_,i)=>({recommendations:i?[{skill_id:'plot-volcano'}]:[]}))});
  assert.deepEqual(directories,['','results']);assert.equal(result.file.path,'results/deseq.tsv');
});

test('truncated, oversized, non-table and invalid UTF-8 data cannot be transferred',async()=>{
  const selected={source:'local',path:'data.tsv'};
  await assert.rejects(readPlotData({read:async()=>({...table('a,b\n'),size:9*1024*1024})},scope,selected),/MAX_8_MIB/);
  await assert.rejects(readPlotData({read:async()=>({...table('a,b\n'),truncated:true})},scope,selected),/INCOMPLETE/);
  await assert.rejects(readPlotData({read:async()=>({base64:'/w==',size:1,truncated:false})},scope,selected),/encoded data/);
  await assert.rejects(readPlotData({},scope,{source:'local',path:'passwords.json'}),/TABLE_REQUIRED/);
});

test('recommendation HTTP endpoint requires a valid session before reading data',async()=>{
  let reads=0;
  const handler=workspaceHandler({connection:{authorizeIndex:()=>true},sessions:new Map([['owned',{}]]),sessionController:{resolveAgent:async()=>{throw Error('SESSION_NOT_FOUND');}}},
    {scope:()=>{throw Error('SESSION_SCOPE_DENIED');}},{list:()=>{reads++;}},new Map());
  const call=async url=>{const req=Readable.from([]);Object.assign(req,{url,method:'GET',headers:{}});const res={status:200,setHeader(){},writeHead(status){this.status=status;return this;},end(body){this.body=JSON.parse(body);}};await handler(req,res);return res;};
  assert.equal((await call('/science/workspace/plot-recommendations')).body.error,'WORKSPACE_SESSION_REQUIRED');
  assert.equal((await call('/science/workspace/plot-recommendations?session=foreign')).body.error,'SESSION_NOT_FOUND');
  assert.equal((await call('/science/workspace/plot-recommendations?session=owned')).body.error,'SESSION_SCOPE_DENIED');
  assert.equal(reads,0);
});
