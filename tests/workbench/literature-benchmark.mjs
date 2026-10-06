#!/usr/bin/env node
import { readFileSync,writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
export const weights={facts:40,referenceSetRecall:15,noveltyScope:15,researchLogic:15,uncertaintyConsistency:10,traceability:5};
export function prepareBenchmark({answers=[],seed='science-v2',gold,settings={}}={}) {
 const digest=t=>createHash('sha256').update(t).digest('hex');
 const blinded=answers.map((a,i)=>({blindId:digest(seed+':'+i).slice(0,16),question:a.question,answer:a.answer,claimLedger:a.claimLedger??[],sourceLog:a.sourceLog??[],retrievalCalls:a.retrievalCalls??null,readUnits:a.readUnits??null,elapsedMs:a.elapsedMs??null,tokens:a.tokens??null,cost:a.cost??null})).sort((a,b)=>digest(seed+a.blindId).localeCompare(digest(seed+b.blindId)));
 const key=answers.map((a,i)=>({blindId:digest(seed+':'+i).slice(0,16),variant:a.variant,repeat:a.repeat,model:a.model,settings:a.settings}));
 return {schemaVersion:'science-benchmark-1',liveModelBenchmark:'NOT_RUN',scientificOutputImprovement:'NOT_ESTABLISHED',humanAdjudication:gold.humanAdjudication,settings:{provider:'DISABLED',model:'FIX_BEFORE_COMPARISON',temperature:0,repetitions:3,retrievalCutoff:'2026-10-06',maxCalls:0,maxTokens:0,costLimit:0,...settings},weights,referenceSet:gold.cases.map(c=>c.sourcePmid),recallLabel:'REFERENCE_SET_RECALL_NOT_FIELD_RECALL',blindAnswers:blinded,blindKey:key,reviewRubric:gold,scoreRows:blinded.map(a=>({blindId:a.blindId,status:'AWAITING_HUMAN',facts:null,referenceSetRecall:null,noveltyScope:null,researchLogic:null,uncertaintyConsistency:null,traceability:null,centralErrors:null,unsupportedAbsence:null,entityTransfers:null,directionErrors:null,unregisteredClaims:null,gapsNarrowed:null,usableRecommendations:null,completion:null,unnecessaryRefusal:null})),hardGate:'Any central error changing the research decision prevents scientific PASS. Known evidence coverage and usable recommendations are also required.'};
}
export function scoreHuman(row) {
 if(row.status!=='HUMAN_ADJUDICATED')throw Error('SCIENCE_BENCHMARK_HUMAN_REQUIRED');
 if(Object.keys(weights).some(k=>!Number.isFinite(row[k])||row[k]<0||row[k]>1))throw Error('SCIENCE_BENCHMARK_SCORE_INVALID');
 return {weightedScore:Object.entries(weights).reduce((n,[k,w])=>n+w*row[k],0),scientificPass:row.centralErrors===0&&row.completion>=.8&&row.usableRecommendations>0};
}
// A host may supply its existing native LLM service after explicit authorization.
// This does not create a gateway, discover keys, or override provider policy.
export async function runAuthorizedBenchmark(ctx,{enabled=false,authorized=false,questions=[],provider,model,modelVersion,temperature=0,repetitions=3,maxCalls=0,maxTokens=0,maxInputBytes=64000,signal}={},onRecord=()=>{}) {
 if(!enabled)return {status:'NOT_RUN',actualCalls:0,answers:[]};
 if(!authorized||!ctx?.llm?.stream||!provider||!model||!modelVersion||!Number.isInteger(maxCalls)||maxCalls<1||maxCalls>100||!Number.isInteger(maxTokens)||maxTokens<1||maxTokens>16000||!Number.isInteger(repetitions)||repetitions<1||repetitions>10)throw Error('SCIENCE_BENCHMARK_AUTHORIZATION_AND_LIMITS_REQUIRED');
 const answers=[];let actualCalls=0;
 for(let repeat=1;repeat<=repetitions;repeat++)for(const q of questions)for(const variant of (repeat%2?['baseline','modified']:['modified','baseline'])) {
  if(actualCalls>=maxCalls)return {status:'PARTIAL',stoppingReason:'CALL_LIMIT',actualCalls,answers};
  const system=variant==='modified'?q.modifiedSystem:q.baselineSystem;const input=JSON.stringify({question:q.question,context:q.context,retrievalCutoff:q.retrievalCutoff});
  if(typeof system!=='string'||Buffer.byteLength(system+input)>maxInputBytes)throw Error('SCIENCE_BENCHMARK_INPUT_LIMIT');
  signal?.throwIfAborted();actualCalls++;const start=Date.now();let answer='',finish,usage,error;
  const meta={variant,repeat,question:q.question,provider,model,modelVersion,settings:{temperature,maxTokens,maxInputBytes,retrievalCutoff:q.retrievalCutoff},toolPermissions:[],retrievalCalls:0,readUnits:input.length};
  onRecord({event:'REQUEST_STARTED',actualCalls,...meta});
  try {
   for await(const chunk of ctx.llm.stream({provider,model,system,messages:[{role:'user',content:[{type:'text',text:input}]}],tools:[],temperature,maxTokens,signal})) {
    if(chunk.type==='text-delta'){answer+=chunk.text;if(Buffer.byteLength(answer)>maxTokens*32)throw Error('SCIENCE_BENCHMARK_OUTPUT_LIMIT');}
    if(chunk.type==='finish')finish=chunk.reason;
    if(chunk.type==='usage')usage=chunk;
    if(chunk.type.startsWith('tool-call'))throw Error('SCIENCE_BENCHMARK_TOOL_DENIED');
   }
   if(finish?.kind!=='stop')throw Error('SCIENCE_BENCHMARK_INCOMPLETE');
  }catch(e){error=String(e.message);}
  const row={...meta,answer,finish,usage,error,elapsedMs:Date.now()-start,cost:null,costBasis:'NOT_PRICED',status:error?'FAILED':'RECORDED_REQUIRES_HUMAN_REVIEW'};answers.push(row);onRecord({event:'REQUEST_COMPLETED',actualCalls,...row});
 }
 return {status:'RECORDED_REQUIRES_HUMAN_REVIEW',actualCalls,answers,scientificOutputImprovement:'NOT_ESTABLISHED'};
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
 if(process.argv.includes('--live'))throw Error('SCIENCE_LIVE_MODEL_NOT_AUTHORIZED: this offline evaluator consumes recorded outputs only; use an explicitly authorized host run and supply its budget/usage log');
 const arg=name=>{const i=process.argv.indexOf(name);return i<0?null:process.argv[i+1];};
 const gold=JSON.parse(readFileSync(new URL('./fixtures/literature/gold.json',import.meta.url),'utf8'));
 const path=arg('--answers');let answers=[];
 if(path){const raw=readFileSync(path,'utf8');try{const v=JSON.parse(raw);answers=Array.isArray(v)?v:[v];}catch{answers=[{question:arg('--question')??'Record question before evaluation',answer:raw,variant:'UNSPECIFIED',repeat:1}];}}
 const result=prepareBenchmark({gold,answers,seed:arg('--seed')??'science-v2'});const out=arg('--out');
 if(out){const {blindKey,...blind}=result;writeFileSync(out,JSON.stringify(blind,null,2)+'\n');writeFileSync(out+'.key.json',JSON.stringify(blindKey,null,2)+'\n');}
 console.log(JSON.stringify({liveModelBenchmark:result.liveModelBenchmark,scientificOutputImprovement:result.scientificOutputImprovement,humanAdjudication:result.humanAdjudication,cases:gold.cases.length,answers:answers.length,output:out}));
}
