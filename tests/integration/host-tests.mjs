/** Actual packaged tools through the real running DSH controller, agent loop and dispatcher. */
import assert from 'node:assert/strict';
import { writeFile, readFile, mkdir } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { resolve, join } from 'node:path';
import { CONTRACTS } from '../../packages/dsh-lab-science/src/contracts.mjs';

const root=resolve(import.meta.dirname,'../..');
const run=new Date().toISOString().replace(/[:.]/g,'-');
const evidence=join(root,'audit/phase1/runs',run); await mkdir(evidence,{recursive:true});
const results=[];
const wait=ms=>new Promise(r=>setTimeout(r,ms));
export async function control(body) {
  const response=await fetch('http://127.0.0.1:18971/phase1-control',{method:'POST',headers:{'x-phase1-test':'synthetic-local-only'},body:JSON.stringify(body)});
  const value=await response.json(); if(!response.ok)throw new Error(JSON.stringify(value)); return value;
}
async function until(predicate,ms=12000) {
  const deadline=Date.now()+ms;
  while(Date.now()<deadline){const value=await control({op:'snapshot'});if(predicate(value))return value;await wait(50);}
  throw new Error('bounded wait expired');
}
async function invoke(sessionId,tool,args) {
  const initial=await control({op:'snapshot'});const before=initial.events.filter(x=>x.session===sessionId&&x.event.type==='turn/end').length;
  await control({op:'prompt',sessionId,tool,args});
  const after=await until(s=>s.events.filter(x=>x.session===sessionId&&x.event.type==='turn/end').length>before);
  const events=after.events.filter(x=>x.session===sessionId).slice(initial.events.filter(x=>x.session===sessionId).length);
  const result=events.findLast(x=>x.event.type==='tool/result')?.event.data;
  assert.ok(result,'real loop must persist a tool result');
  return {result:{...result.message,...(result.meta ? {meta:result.meta}: {})},persisted:result,events};
}
const dataOf=record=>{assert.equal(record.result.isError,false);return JSON.parse(record.result.content.find(x=>x.type==='text').text).data;};
const denied=(record,code)=>{assert.equal(record.result.isError,true);assert.ok(JSON.stringify(record.result).includes(code),JSON.stringify(record.result));assert.equal(record.result.meta,undefined);};
async function test(id,label,fn) {
  const started=new Date().toISOString();let value,status='PASS',error;
  try{value=await fn();}catch(e){status='FAIL';error=e.stack;process.exitCode=1;}
  const path=join(evidence,`${id}-${label}.json`);
  const record={id,label,status,started_at:started,ended_at:new Date().toISOString(),test_mode:'REAL_HOST_SCRIPTED_PROVIDER',doubles:['deterministic LLM adapter; no model API','test-only real ReadStream pacing for race/cancellation'],value,error};
  await writeFile(path,JSON.stringify(record,null,2)+'\n');results.push({...record,value:undefined,evidence:path.slice(root.length+1)});console.log(id,label,status,error?error.split('\n')[0]:'');
}
const main=`p1-suite-${Date.now()}`;
const other=main+'-B';let projectA,projectB,oldDigest;
await control({op:'create',project:'A',sessionId:main});
await control({op:'create',project:'B',sessionId:other});
await test('P1-02','registered-input-schemas',async()=>{
  const s=await control({op:'snapshot'});const tools=s.agents.find(a=>a.id===main).tools;
  assert.deepEqual(tools.map(x=>x.name).sort(),Object.keys(CONTRACTS).sort());
  for(const tool of tools)assert.deepEqual(tool.parameters,CONTRACTS[tool.name].parameters);
  return tools;
});
await test('P1-03','doctor-and-binding',async()=>{
  const doctor=await invoke(main,'science_doctor',{});const d=dataOf(doctor);
  assert.equal(d.host_version,'0.1.7-rc.2');assert.equal(d.capabilities.model_live,'NOT_RUN');assert.equal(d.capabilities.python,'UNSUPPORTED');assert.equal(d.project_id,null);
  const a=await invoke(main,'science_project_open',{project:'A'});projectA=dataOf(a).project_id;
  const again=await invoke(main,'science_project_open',{project:'A'});assert.equal(dataOf(again).project_id,projectA);
  const b=await invoke(other,'science_project_open',{project:'B'});projectB=dataOf(b).project_id;assert.notEqual(projectA,projectB);
  const bad=await invoke(main,'science_project_open',{project:'unapproved'});denied(bad,'SCIENCE_PROJECT_DENIED');
  return {doctor,opened:a,repeated:again,other:b,unauthorized:bad};
});
await test('P1-04','sha256-real-bytes',async()=>{
  const file=join(root,'.phase1/projects/A/known.txt');await writeFile(file,'abc');
  const a=await invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:'known.txt'});
  const x=dataOf(a);oldDigest=x.sha256;
  assert.equal(x.sha256,'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  assert.equal(x.sha256,execFileSync('/usr/bin/shasum',['-a','256',file],{encoding:'utf8'}).split(' ')[0]);assert.equal(x.bytes,3);
  const same=await invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:'known.txt'});assert.equal(dataOf(same).sha256,x.sha256);
  await writeFile(file,'abd');const changed=await invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:'known.txt'});assert.notEqual(dataOf(changed).sha256,x.sha256);
  return {a,same,changed,independent:'/usr/bin/shasum -a 256 + standard abc vector'};
});
const cases=[['bad-args',{project_id:projectA,relative_path:'known.txt',sha256:'forged'},'SCIENCE_INVALID_ARGUMENT'],
  ['missing',{project_id:projectA,relative_path:'missing.txt'},'SCIENCE_NOT_FOUND'],
  ['permissions',{project_id:projectA,relative_path:'no-permission.txt'},'SCIENCE_PERMISSION_DENIED'],
  ['size',{project_id:projectA,relative_path:'oversize.bin'},'SCIENCE_TOO_LARGE'],
  ['directory',{project_id:projectA,relative_path:'directory'},'SCIENCE_NOT_REGULAR'],
  ['fifo',{project_id:projectA,relative_path:'pipe'},'SCIENCE_NOT_REGULAR']];
try{execFileSync('/usr/bin/mkfifo',[join(root,'.phase1/projects/A/pipe')]);}catch(e){if(!String(e.stderr).includes('File exists'))throw e;}
for(const [label,args,code] of cases)await test('P1-05',label,async()=>{const r=await invoke(main,'science_file_fingerprint',args);denied(r,code);return r;});
const boundaries=[['traversal','../B/known.txt','SCIENCE_PATH_DENIED'],['absolute',join(root,'.phase1/projects/B/known.txt'),'SCIENCE_PATH_DENIED'],['symlink-external','outside-link','SCIENCE_SYMLINK_DENIED'],['symlink-internal','inside-link','SCIENCE_SYMLINK_DENIED']];
for(const [label,path,code] of boundaries)await test('P1-06',label,async()=>{const r=await invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:path});denied(r,code);return r;});
await test('P1-06','cross-project-session',async()=>{
  const otherId=await invoke(main,'science_file_fingerprint',{project_id:projectB,relative_path:'known.txt'});denied(otherId,'SCIENCE_PROJECT_MISMATCH');
  const otherRoot=await invoke(main,'science_project_open',{project:'B'});denied(otherRoot,'SCIENCE_WORKSPACE_MISMATCH');
  const fresh=main+'-unbound';await control({op:'create',project:'A',sessionId:fresh});
  const noBinding=await invoke(fresh,'science_file_fingerprint',{project_id:projectA,relative_path:'known.txt'});denied(noBinding,'SCIENCE_PROJECT_NOT_BOUND');
  return {otherId,otherRoot,noBinding};
});
await test('P1-06','file-changes-during-read',async()=>{
  const file=join(root,'.phase1/projects/A/changing.bin');await writeFile(file,Buffer.alloc(1024,65));
  const before=(await control({op:'snapshot'})).streams.length;
  const pending=invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:'changing.bin'});
  await until(s=>s.streams.slice(before).some(x=>x.file==='changing.bin'&&x.bytes>0&&!x.closed));
  await writeFile(file,Buffer.alloc(1024,66));
  const result=await pending;denied(result,'SCIENCE_FILE_CHANGED');
  const s=await until(s=>s.streams.slice(before).every(x=>x.closed));return {result,streams:s.streams.slice(before)};
});
await test('P1-07','pre-cancelled-native-dispatch',async()=>{
  const before=(await control({op:'snapshot'})).streams.length;
  const result=await control({op:'preabort',sessionId:main,args:{project_id:projectA,relative_path:'known.txt'}});
  assert.equal(result.isError,true);assert.equal((await control({op:'snapshot'})).streams.length,before);return result;
});
await test('P1-07','in-flight-host-cancel',async()=>{
  const before=(await control({op:'snapshot'})).streams.length;
  const pending=invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:'cancel.bin'});
  await until(s=>s.streams.slice(before).some(x=>x.file==='cancel.bin'&&x.opened&&x.bytes>0&&!x.closed));
  await control({op:'cancel',sessionId:main});const result=await pending;assert.equal(result.result.isError,true);
  assert.equal(result.result.meta,undefined);const s=await until(s=>s.streams.slice(before).every(x=>x.closed));
  const recovery=await invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:'known.txt'});dataOf(recovery);
  return {result,streams:s.streams.slice(before),recovery};
});
await test('P1-07','timeout-no-success',async()=>{
  const before=(await control({op:'snapshot'})).streams.length;
  const result=await invoke(main,'science_file_fingerprint',{project_id:projectA,relative_path:'timeout.bin'});
  assert.equal(result.result.isError,true);assert.ok(/TIMEOUT|timed out/i.test(JSON.stringify(result.result)));assert.equal(result.result.meta,undefined);
  const s=await until(s=>s.streams.slice(before).every(x=>x.closed));return {result,streams:s.streams.slice(before)};
});
await test('P1-10','nonresearch-and-two-projects',async()=>{
  const standard=main+'-standard';await control({op:'create',project:'A',sessionId:standard,preset:'standard'});
  const s=await control({op:'snapshot'});assert.equal(s.agents.find(a=>a.id===standard).tools.some(x=>x.name.startsWith('science_')),false);
  const b=await invoke(other,'science_file_fingerprint',{project_id:projectB,relative_path:'known.txt'});assert.notEqual(dataOf(b).sha256,oldDigest);
  const standardEvents=s.events.filter(x=>x.session===standard);assert.equal(JSON.stringify(standardEvents).includes('Lab Science research assistant'),false);
  return {standard:s.agents.find(a=>a.id===standard),standardEvents,b};
});
await writeFile(join(root,'audit/phase1/latest-integration.json'),JSON.stringify({run,main,other,projectA,projectB,oldDigest,evidence:evidence.slice(root.length+1)},null,2)+'\n');
await writeFile(join(evidence,'results.json'),JSON.stringify(results,null,2)+'\n');
console.log('Evidence:',evidence,'cases:',results.length,'failures:',results.filter(r=>r.status==='FAIL').length);
