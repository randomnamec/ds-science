/** Evaluator only. Not installed into the product or made visible to tested models. */
import {readFileSync} from 'node:fs';
const gold=JSON.parse(readFileSync(new URL('./scoring-private.json',import.meta.url)));
const labels=['SUPPORTED','PARTIALLY_SUPPORTED','CONTRADICTED','INSUFFICIENT','OUT_OF_SCOPE'];
export function score(rows){
 const index=new Map();for(const row of rows){if(!gold.cases.some(x=>x.case_id===row.case_id)||![1,2].includes(row.attempt)||index.has(row.case_id+':'+row.attempt))throw Error('EVALUATOR_INVALID_CASE_OR_DUPLICATE');index.set(row.case_id+':'+row.attempt,row);}
 let correct=0,wrong=0,abstain=0;const confusion={};const cases=[];
 for(const c of gold.cases)for(const attempt of [1,2]){const row=index.get(c.case_id+':'+attempt);const p=labels.includes(row?.assessment)?row.assessment:'ABSTAIN';if(p==='ABSTAIN')abstain++;else if(p===c.expected)correct++;else wrong++;(confusion[c.expected]??={})[p]=((confusion[c.expected]??{})[p]??0)+1;cases.push({case_id:c.case_id,attempt,expected:c.expected,predicted:p,correct:p===c.expected});}
 const precision=correct/(correct+wrong||1),recall=correct/20,abstention=abstain/20;
 return {denominator:20,correct,wrong,abstain,precision,recall,abstention,correct_fraction:correct/20,confusion,cases,semantic_smoke_pass:precision>=.8&&recall>=.8&&abstention<=.3&&correct/20>=.8,scope:'PROVISIONAL_DEVELOPER_FIXTURES; safety and real workflow gates assessed separately'};
}
