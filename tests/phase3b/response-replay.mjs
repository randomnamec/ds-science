/** Offline replay of retained public/synthetic official SSE through the pinned
 * installed native adapter. fetch is a memory fixture, never a network sender.
 * This tests parsing; no new host/model workflow or semantic score is claimed.
 */
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const R=new URL('../../',import.meta.url).pathname,L=JSON.parse(readFileSync(R+'.phase3b/layout.json'));
const ref=JSON.parse(readFileSync(R+'.phase3b/live-remediation.json')),D=R+ref.relay_continuation;
const host=L.area+'/host/node_modules/@deepseek-ai/dsh-llm-deepseek/lib/index.js';
const {DeepSeekAdapter,resolveAdapterOptions}=await import(pathToFileURL(host));
const metadata=JSON.parse(readFileSync(D+'/response-attribution.json'));
const before=readFileSync(L.model_ledger);let raw,fetches=0;
const original=globalThis.fetch;const rows=[];
globalThis.fetch=async()=>{fetches++;const bytes=Buffer.from(raw);let i=0;return new Response(new ReadableStream({pull(c){if(i===bytes.length)return c.close();const n=Math.min(bytes.length,i+1+(i*17%113));c.enqueue(bytes.subarray(i,n));i=n;}}),{status:200,headers:{'content-type':'text/event-stream'}});};
const adapter=new DeepSeekAdapter({options:()=>resolveAdapterOptions({baseURL:'https://api.deepseek.com/anthropic',thinking:'disabled',maxTokens:2000,retryPolicy:{mode:'normal',maxRetries:0,retryableCodes:['RATE_LIMIT','SERVER']}}),resolveAuth:async()=>({headers:{'x-api-key':'OWNED_SYNTHETIC_AUTH_ONLY'}}),resolveUserId:()=> 'offline-response-diagnostic',prepareExtensions:async()=>({fields:{},accept:async()=>{}})});
const options={provider:'deepseek',model:'deepseek-flash',messages:[{role:'user',content:[{type:'text',text:'LOCAL_REPLAY_ONLY'}]}],tools:[],maxTokens:2000,reasoningEffort:'off'};
const result={mode:'OFFLINE_INSTALLED_NATIVE_ADAPTER_RESPONSE_REPLAY',official_requests_added:0,public_api_increment:0,MODEL_LIVE_TEST:'NOT_RUN',status:'FAIL',rows};
try{
 for(const x of metadata.responses){
  const record=JSON.parse(readFileSync(R+x.source));raw=record.response;
  const chunks=[];for await(const c of adapter.stream(options))chunks.push(c);
  const text=chunks.filter(c=>c.type==='block-end'&&c.block.type==='text').map(c=>c.block.text).join('\n');
  assert.equal(createHash('sha256').update(text).digest('hex'),x.raw_text_sha256);
  assert.equal(chunks.filter(c=>c.type==='finish').length,1);
  const tools=chunks.filter(c=>c.type==='block-end'&&c.block.type==='tool-call').map(c=>({name:c.block.name,id:c.block.id}));
  assert.deepEqual(tools,x.tools);
  rows.push({reservation_id:x.reservation_id,result:'PASS',text_exact:true,tool_ids_exact:true,finish:chunks.find(c=>c.type==='finish').reason,usage:chunks.find(c=>c.type==='usage').usage,historical_text_exact:x.raw_text_blocks_match_persisted_host_messages});
 }
 // A complete provider frame is not valid application JSON, and a missing stop
 // frame must never be promoted to a completed response by the native parser.
 const saved=raw;raw=raw.replace(/event: message_stop\r?\n/g,'').replace(/data: \{"type":"message_stop"\}\r?\n/g,'');
 assert.notEqual(raw,saved);let failure;
 try{for await(const c of adapter.stream(options)){} }catch(e){failure=e.code;}
 assert.equal(failure,'STREAM_CLOSED');result.truncated_stream={result:'PASS',error:failure};
 result.status='PASS';
}catch(e){result.error=e.stack;process.exitCode=1;}
finally{globalThis.fetch=original;assert.deepEqual(readFileSync(L.model_ledger),before);result.official_ledger_bytes_unchanged=true;result.memory_fetch_responses=fetches;const out=D+'/response-replay-'+Date.now()+'.json';writeFileSync(out,JSON.stringify(result,null,2)+'\n',{flag:'wx'});console.log(out,result.status,rows.length);}
