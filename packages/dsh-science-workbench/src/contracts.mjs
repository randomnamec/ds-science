import { readFileSync } from 'node:fs';
import { fail } from './store.mjs';
export const schemas=Object.fromEntries(['claim','evidence','gap','synthesis','review-v2','source','search-log','software-check','version-decision','plot-spec','parameter','analysis-recipe','workflow','figure-reference','figure-recipe','figure-data-contract','figure-validation','figure-source-resolution','figure-digitization','compute-environment','compute-observation','compute-backend-config','compute-backend-request','compute-grant','compute-job-plan','compute-code','compute-resources'].map(name=>[name,JSON.parse(readFileSync(new URL(`../schemas/${name}.schema.json`,import.meta.url),'utf8'))]));
// Deliberately supports only the keywords used in our closed, versioned contracts.
export function validate(schema,value,path='$') {
  if(Array.isArray(schema.type)){for(const type of schema.type){try{return validate({...schema,type},value,path);}catch{}}fail(`SCIENCE_SCHEMA_INVALID:${path}: expected union`);}
  const reject=()=>fail(`SCIENCE_SCHEMA_INVALID:${path}: expected ${schema.type??'contract'}; inspect declared schema and correct this field once`);
  if(schema.type==='object') {
    if(!value||typeof value!=='object'||Array.isArray(value))reject();
    const missing=schema.required?.find(k=>!Object.hasOwn(value,k)||value[k]===undefined);if(missing)fail(`SCIENCE_SCHEMA_INVALID:${path}.${missing}: required field; inspect declared schema and correct once`);
    for(const [k,v] of Object.entries(value)){if(!schema.properties||!Object.hasOwn(schema.properties,k)){if(schema.additionalProperties===true)continue;fail(`SCIENCE_SCHEMA_INVALID:${path}.${k}: unknown or server-owned field; remove it`);}validate(schema.properties[k],v,`${path}.${k}`);}
  } else if(schema.type==='array') {
    if(!Array.isArray(value)||value.length>(schema.maxItems??Infinity))reject();
    if(value.length<(schema.minItems??0)||(schema.uniqueItems&&new Set(value.map(v=>JSON.stringify(v))).size!==value.length))reject();
    value.forEach((v,i)=>schema.items&&validate(schema.items,v,`${path}[${i}]`));
  } else if(schema.type==='string') {
    if(typeof value!=='string'||value.length>(schema.maxLength??Infinity)||value.length<(schema.minLength??0))reject();
    if(schema.pattern&&!new RegExp(schema.pattern).test(value))reject();
  } else if(schema.type==='null') {if(value!==null)reject();
  } else if(schema.type==='boolean') {if(typeof value!=='boolean')reject();
  } else if(schema.type==='number') {if(typeof value!=='number'||!Number.isFinite(value)||value<(schema.minimum??-Infinity)||value>(schema.maximum??Infinity))reject();
  } else if(schema.type==='integer') {
    if(!Number.isSafeInteger(value)||value<(schema.minimum??-Infinity)||value>(schema.maximum??Infinity))reject();
  }
  if(schema.enum&&!schema.enum.includes(value))reject();
  return value;
}
export const evidenceDefaults=Object.freeze({enabled:true,textWindowUnits:12000,maxSourceIndexBytes:8388608,maxRegisteredClaimsPerSynthesis:1000,maxReportBytes:524288,maxReviewInputBytes:64000,maxReviewClaimsPerCall:20,maxReviewCallsPerReportVersion:2,reviewMaxTokens:3000,reviewerAutoRun:true,maxPublicCalls:40,maxPublicRecords:2000});
export function evidenceConfig(value={}) {
  for(const k of Object.keys(value))if(!(k in evidenceDefaults))fail(`SCIENCE_CONFIG_UNKNOWN:${k}`);
  const c={...evidenceDefaults,...value};
  for(const [k,v] of Object.entries(c)) {
    if(typeof evidenceDefaults[k]==='boolean'){if(typeof v!=='boolean')fail(`SCIENCE_CONFIG_INVALID:${k}`);}
    else if(!Number.isSafeInteger(v)||v<1||v>({textWindowUnits:24000,maxReviewClaimsPerCall:20,maxReviewCallsPerReportVersion:2,maxSourceIndexBytes:33554432,maxRegisteredClaimsPerSynthesis:10000,maxReportBytes:33554432,maxReviewInputBytes:1048576,reviewMaxTokens:16000,maxPublicCalls:1000,maxPublicRecords:100000}[k]))fail(`SCIENCE_CONFIG_INVALID:${k}`);
  }
  if(c.textWindowUnits<2)fail('SCIENCE_CONFIG_AUTORUN_OR_WINDOW_INVALID');
  return c;
}
