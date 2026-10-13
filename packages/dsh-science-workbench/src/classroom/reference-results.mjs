// Maintainer reference runs. A maintainer really executes a lesson once and
// records a provenance-bearing summary in reference-results/<lessonId>.json.
// Learners compare their own outputs with it. Without a recorded file the
// honest status is NOT_RUN; nothing here is invented teaching data.
import {readFileSync,existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const directory=fileURLToPath(new URL('./reference-results/',import.meta.url));
const required=['runAt','operator','computeTarget','dataScope','pipeline','software','inputs','steps'];

export function validateReference(value){
  const errors=[];
  if(value?.status!=='RECORDED')return ['status must be RECORDED'];
  for(const key of required)if(value[key]===undefined)errors.push('missing '+key);
  if(!['local','remote'].includes(value.computeTarget))errors.push('computeTarget must be local or remote');
  if(!['subset','full'].includes(value.dataScope))errors.push('dataScope must be subset or full');
  if(!Array.isArray(value.inputs)||!value.inputs.every(item=>typeof item.accession==='string'&&/^[a-f0-9]{32}$/.test(item.md5??'')))errors.push('inputs need accession and md5');
  for(const [stepId,methods] of Object.entries(value.steps??{}))for(const [methodId,entry] of Object.entries(methods??{})){
    if(typeof entry?.summary?.en!=='string'||typeof entry?.summary?.zh!=='string')errors.push(`steps.${stepId}.${methodId}.summary needs en/zh`);
    if(!Array.isArray(entry?.files)||!entry.files.every(file=>typeof file.path==='string'&&/^[a-f0-9]{64}$/.test(file.sha256??'')))errors.push(`steps.${stepId}.${methodId}.files need path and sha256`);
  }
  return errors;
}

export function referenceFor(lessonId){
  const file=directory+lessonId+'.json';
  if(!/^[a-z0-9-]+$/.test(lessonId)||!existsSync(file))return {status:'NOT_RUN'};
  try{const value=JSON.parse(readFileSync(file,'utf8'));const errors=validateReference(value);return errors.length?{status:'INVALID',errors}:value;}
  catch(error){return {status:'INVALID',errors:[String(error.message).slice(0,200)]};}
}
