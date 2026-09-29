import assert from 'node:assert/strict';
export const sleep=ms=>new Promise(r=>setTimeout(r,ms));
export const port=process.argv.includes('--second')?19002:19001;
export async function control(body){const r=await fetch(`http://127.0.0.1:${port}/phase3-control`,{method:'POST',headers:{'x-phase3-test':'synthetic-local-only'},body:JSON.stringify(body)});const x=await r.json();if(!r.ok)throw Error(JSON.stringify(x));return x;}
export async function until(predicate,ms=180000){const deadline=Date.now()+ms;while(Date.now()<deadline){const s=await control({op:'snapshot'});if(predicate(s))return s;await sleep(80);}throw Error('bounded host wait expired');}
export async function invoke(sessionId,tool,args){const before=await control({op:'snapshot'});const n=before.events.length;const ends=before.events.filter(x=>x.session===sessionId&&x.event.type==='turn/end').length;await control({op:'prompt',sessionId,tool,args});const after=await until(s=>s.events.filter(x=>x.session===sessionId&&x.event.type==='turn/end').length>ends);const events=after.events.slice(n).filter(x=>x.session===sessionId);const result=events.findLast(x=>x.event.type==='tool/result')?.event.data;assert.ok(result,'real persisted tool result required');return {result,events};}
export function data(record){assert.equal(record.result.message.isError,false,JSON.stringify(record.result));return JSON.parse(record.result.message.content.find(x=>x.type==='text').text).data;}
export async function session(project='A'){const id=`p3-${project}-${Date.now()}-${Math.random().toString(16).slice(2,6)}`;await control({op:'create',project,sessionId:id});const opened=data(await invoke(id,'science_project_open',{project}));return {session:id,project:opened.project_id};}

export async function ready(ms=30000){const deadline=Date.now()+ms;while(Date.now()<deadline){try{if((await control({op:'snapshot'})).ready)return;}catch{}await sleep(100);}throw Error('native host not ready within bounded startup wait');}
