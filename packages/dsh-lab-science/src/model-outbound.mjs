/** Explicit typed projection for prepared public/synthetic materials. Not a generic prompt sanitizer.
 * Callers must still supply reviewed public excerpts and bounded data; a regex is not a DLP boundary.
 */
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
const catalog=JSON.parse(readFileSync(new URL('../examples/catalog.json',import.meta.url),'utf8'));
const approvedAnalysisHashes=new Set(['python:analysis','r:analysis'].map(k=>catalog[k].sha256));
const fail=()=>{throw Error('SCIENCE_OUTBOUND_DENIED');};
const forbidden=/(?:\/Users\/|\/Volumes\/|\/home\/|[A-Z]:\\|(?:api[_-]?key|authorization|cookie|secret|synthetic_oracle|expected_labels?)\s*[=:]|SYNTHETIC_SECRET_CANARY)/i;
function text(x,max=2000){if(typeof x!=='string'||!x.length||x.length>max||forbidden.test(x))fail();return x;}
function id(x){if(typeof x!=='string'||! /^[a-zA-Z0-9_:#.\/-]{1,128}$/.test(x)||x.startsWith('/')||x.includes('..')||x.includes('://'))fail();return x;}
function digest(x){if(!/^[a-f0-9]{64}$/.test(x??''))fail();return x;}
function fields(o,names){if(!o||typeof o!=='object'||Array.isArray(o)||Object.keys(o).some(x=>!names.includes(x)))fail();}
export function publicExcerpt(source){
 fields(source,['source_id','source_mode','version_sha256','locator','license','text']);
 if(!['LIVE','SNAPSHOT','CACHE','FIXTURE'].includes(source.source_mode)||!['CC0','CC-BY','LIMITED_QUOTATION','OWNED_FIXTURE'].includes(source.license))fail();
 return {source_id:id(source.source_id),source_mode:source.source_mode,version_sha256:digest(source.version_sha256),locator:text(source.locator,512),license:source.license,text:text(source.text,source.license==='LIMITED_QUOTATION'?500:4000)};
}
export function syntheticExecution(input){
 fields(input,['mode','recipe_id','code_sha256','reviewed_code','receipt','table','reproduction']);if(input.mode!=='SYNTHETIC_DEV_ONLY')fail();
 if(!approvedAnalysisHashes.has(input.code_sha256)||createHash('sha256').update(input.reviewed_code??'').digest('hex')!==input.code_sha256)fail();
 const r=input.receipt;fields(r,['run_id','status','executor','request_status','exit_code','artifact_sha256']);
 if(!['succeeded','failed','cancelled','interrupted'].includes(r.status))fail();
 if(!['persistent_kernel','subprocess'].includes(r.executor)||!['ok','error','abort',null].includes(r.request_status)||!(r.exit_code===null||Number.isSafeInteger(r.exit_code)))fail();
 if(r.status==='succeeded'&&((r.executor==='persistent_kernel'&&(r.request_status!=='ok'||r.exit_code!==null))||(r.executor==='subprocess'&&r.exit_code!==0)))fail();
 fields(input.reproduction,['status','run_id','source_run_id']);
 if(!['PASS','FAIL','NOT_RUN'].includes(input.reproduction.status))fail();
 return {mode:input.mode,recipe_id:id(input.recipe_id),code_sha256:digest(input.code_sha256),reviewed_code:text(input.reviewed_code,16000),receipt:{...r,run_id:id(r.run_id),artifact_sha256:digest(r.artifact_sha256)},table:text(input.table,8000),reproduction:{status:input.reproduction.status,run_id:id(input.reproduction.run_id),source_run_id:id(input.reproduction.source_run_id)}};
}
export function reviewerRequest({claim,excerpts,synthetic=[]}){
 if(!Array.isArray(excerpts)||excerpts.length>12||!Array.isArray(synthetic)||synthetic.length>2)fail();
 const content={claim:text(claim,3000),evidence:excerpts.map(publicExcerpt),synthetic:synthetic.map(syntheticExecution)};
 const serialized=JSON.stringify(content);if(Buffer.byteLength(serialized)>48000)fail();
 return {input_manifest_sha256:createHash('sha256').update(serialized).digest('hex'),tools:[],messages:[{role:'user',content:[{type:'text',text:serialized}]}],author_history_inherited:false,mode:'PREPARED_ONLY_NOT_SENT'};
}
export function runtimeChallenges(fixture){
 if(!Array.isArray(fixture?.cases)||fixture.cases.length!==10)fail();
 return {mode:'SELF_AUTHORED_SYNTHETIC_FIXTURE',cases:fixture.cases.map((c,i)=>({case_id:'case-'+String(i+1).padStart(2,'0'),claim:text(c.claim,2000),evidence:[{locator:'fixture-'+String(i+1).padStart(2,'0')+'#text',text:text(c.evidence,4000),source_mode:'FIXTURE'}]}))};
}
/** Projection of bytes actually read by the science broker; no author history. */
export function projectReviewerBundle(prepared){
 const b=prepared.bundle;
 const excerpts=b.evidence.map(x=>publicExcerpt({source_id:x.span.id,source_mode:x.source_mode??(x.span.origin==='SYNTHETIC_COMPUTE'?'FIXTURE':'SNAPSHOT'),version_sha256:x.span.content_sha256,locator:x.span.locator,license:x.span.origin==='SYNTHETIC_COMPUTE'?'OWNED_FIXTURE':x.source?.license?.id==='CC0'?'CC0':x.source?.license?.id?.startsWith('CC-BY')?'CC-BY':'LIMITED_QUOTATION',text:x.span.text.slice(0,x.source?.license?.id?.startsWith('CC-')?3500:500)}));
 const synthetic=b.compute.map(x=>{
  const r=x.receipt,repro=x.reproductions.at(-1),art=r.artifacts.find(a=>a.relative_path?.endsWith('.csv')||a.path?.endsWith('.csv'))??r.artifacts[0];
  return syntheticExecution({mode:'SYNTHETIC_DEV_ONLY',recipe_id:r.recipe_id,code_sha256:createHash('sha256').update(x.code).digest('hex'),reviewed_code:x.code,receipt:{run_id:r.run_id,status:r.request_status,executor:'persistent_kernel',request_status:r.request_status==='succeeded'?'ok':r.request_status==='cancelled'?'abort':'error',exit_code:r.kernel_process_exit_code,artifact_sha256:art?.sha256??art?.content?.sha256},table:x.table,reproduction:{status:repro?.status==='PASS'?'PASS':repro?'FAIL':'NOT_RUN',run_id:repro?.replay_run_id??repro?.run_id??r.run_id,source_run_id:r.run_id}});
 });
 return reviewerRequest({claim:b.claim.text,excerpts,synthetic});
}
