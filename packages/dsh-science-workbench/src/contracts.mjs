import { readFileSync } from 'node:fs';
import { fail } from './store.mjs';
export const schemas=Object.fromEntries(['claim','evidence','gap','synthesis','review-v2','source','search-log'].map(name=>[name,JSON.parse(readFileSync(new URL(`../schemas/${name}.schema.json`,import.meta.url),'utf8'))]));
// Deliberately supports only the keywords used in our closed, versioned contracts.
export function validate(schema,value,path='$') {
  if(Array.isArray(schema.type)){if(value===null&&schema.type.includes('null'))return value;return validate({...schema,type:schema.type.find(t=>t!=='null')},value,path);}
  const reject=()=>fail(`SCIENCE_SCHEMA_INVALID:${path}: expected ${schema.type??'contract'}; inspect declared schema and correct this field once`);
  if(schema.type==='object') {
    if(!value||typeof value!=='object'||Array.isArray(value))reject();
    const missing=schema.required?.find(k=>value[k]===undefined);if(missing)fail(`SCIENCE_SCHEMA_INVALID:${path}.${missing}: required field; inspect declared schema and correct once`);
    for(const [k,v] of Object.entries(value)){if(!schema.properties?.[k]){if(schema.additionalProperties===true)continue;fail(`SCIENCE_SCHEMA_INVALID:${path}.${k}: unknown or server-owned field; remove it`);}validate(schema.properties[k],v,`${path}.${k}`);}
  } else if(schema.type==='array') {
    if(!Array.isArray(value)||value.length>(schema.maxItems??Infinity))reject();
    value.forEach((v,i)=>validate(schema.items,v,`${path}[${i}]`));
  } else if(schema.type==='string') {
    if(typeof value!=='string'||value.length>(schema.maxLength??Infinity)||value.length<(schema.minLength??0))reject();
  } else if(schema.type==='integer') {
    if(!Number.isSafeInteger(value)||value<(schema.minimum??-Infinity)||value>(schema.maximum??Infinity))reject();
  }
  if(schema.enum&&!schema.enum.includes(value))reject();
  return value;
}
export const evidenceDefaults=Object.freeze({enabled:true,textWindowUnits:12000,maxSourceIndexBytes:8388608,maxRegisteredClaimsPerSynthesis:1000,maxReportBytes:524288,maxReviewInputBytes:64000,maxReviewClaimsPerCall:20,maxReviewCallsPerReportVersion:2,reviewMaxTokens:3000,reviewerAutoRun:false,maxPublicCalls:40,maxPublicRecords:2000});
export function evidenceConfig(value={}) {
  for(const k of Object.keys(value))if(!(k in evidenceDefaults))fail(`SCIENCE_CONFIG_UNKNOWN:${k}`);
  const c={...evidenceDefaults,...value};
  for(const [k,v] of Object.entries(c)) {
    if(typeof evidenceDefaults[k]==='boolean'){if(typeof v!=='boolean')fail(`SCIENCE_CONFIG_INVALID:${k}`);}
    else if(!Number.isSafeInteger(v)||v<1||v>({textWindowUnits:24000,maxReviewClaimsPerCall:20,maxReviewCallsPerReportVersion:2,maxSourceIndexBytes:33554432,maxRegisteredClaimsPerSynthesis:10000,maxReportBytes:33554432,maxReviewInputBytes:1048576,reviewMaxTokens:16000,maxPublicCalls:1000,maxPublicRecords:100000}[k]))fail(`SCIENCE_CONFIG_INVALID:${k}`);
  }
  if(c.textWindowUnits<2||c.reviewerAutoRun)fail('SCIENCE_CONFIG_AUTORUN_OR_WINDOW_INVALID');
  return c;
}
