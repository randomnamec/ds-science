import {readFileSync} from 'node:fs';
export const catalog=Object.freeze(JSON.parse(readFileSync(new URL('../domains/catalog.json',import.meta.url),'utf8')));
export const VERSION='0.4.0-alpha.3';
export const id={type:'string',minLength:1,maxLength:80,pattern:'^[A-Za-z0-9_-]+$'};
export const text={type:'string',minLength:1,maxLength:500};
export const obj=(properties,required=Object.keys(properties))=>({type:'object',properties,required,additionalProperties:false});
export const en=(...values)=>({type:'string',enum:values});
export const int=(minimum,maximum)=>({type:'integer',minimum,maximum});
const unit={type:'string',minLength:1,maxLength:32,pattern:'^[A-Za-z0-9µμ%. /_-]+$'};
const sample=obj({sample_id:id,biological_unit:id,condition:id,batch:id,unit,taxon:int(1,100000000),pair:id,cell_type:id},['sample_id']);
export const designSchema=obj({domain:en('oncology','single-cell','transcriptomics'),origin:en('SYNTHETIC'),intent:en('EXPLORATORY','CONFIRMATORY'),replicate_level:en('BIOLOGICAL_UNIT','TECHNICAL_WELL','CELL'),paired:{type:'boolean'},samples:{type:'array',items:sample,minItems:1,maxItems:48},parameters:obj({alpha:{type:'number',minimum:0.000001,maximum:0.1},effect_threshold:{type:'number',minimum:0,maximum:1000},exclusion_rule:text},[])},['domain','origin','intent','replicate_level','paired','samples','parameters']);
export function valid(v,s){
 if(s.enum&&!s.enum.includes(v))return false;
 switch(s.type){
 case 'string':return typeof v==='string'&&v.length>=(s.minLength??0)&&v.length<=(s.maxLength??1024)&&(!s.pattern||new RegExp(s.pattern).test(v));
 case 'integer':return Number.isSafeInteger(v)&&v>=s.minimum&&v<=s.maximum;
 case 'number':return typeof v==='number'&&Number.isFinite(v)&&v>=s.minimum&&v<=s.maximum;
 case 'boolean':return typeof v==='boolean';
 case 'array':return Array.isArray(v)&&v.length>=(s.minItems??0)&&v.length<=s.maxItems&&v.every(x=>valid(x,s.items));
 case 'object':return v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).every(k=>Object.hasOwn(s.properties,k)&&valid(v[k],s.properties[k]))&&s.required.every(k=>Object.hasOwn(v,k));
 default:return false;
 }
}
export function checkDesign(input){
 if(!valid(input,designSchema))throw Error('DOMAIN_INVALID_ARGUMENT');
 const findings=[];const add=(code,fields,message,severity='ERROR')=>findings.push({code,fields,message,severity});
 const samples=input.samples;const seen=new Set();
 for(const [i,s] of samples.entries()){
  if(!s.sample_id.startsWith('syn-'))add('SYNTHETIC_ID_REQUIRED',[`samples/${i}/sample_id`],'只接受明确标记的合成样本标识。');
  if(seen.has(s.sample_id))add('DUPLICATE_SAMPLE',[`samples/${i}/sample_id`],'样本标识重复，不能默默合并。');seen.add(s.sample_id);
  for(const k of ['condition','biological_unit','batch','unit','taxon'])if(s[k]===undefined)add('MISSING_'+k.toUpperCase(),[`samples/${i}/${k}`],'缺失信息需要明确补齐，不自动推断。');
  if(input.domain==='single-cell'&&!s.cell_type)add('MISSING_CELL_TYPE',[`samples/${i}/cell_type`],'聚合层级需声明细胞类型；未知不能自动命名。');
  if(input.domain==='transcriptomics'&&s.unit!=='raw_count')add('RAW_COUNT_REQUIRED',[`samples/${i}/unit`],'此计数方法契约要求原始计数，不接受TPM/log变换值。');
 }
 const groups=[...new Set(samples.map(s=>s.condition).filter(Boolean))];
 if(groups.length!==2)add('TWO_GROUP_CONTRACT',['samples/condition'],'首版检查限定两个已声明的组；不自动选择比较。');
 if(input.replicate_level!=='BIOLOGICAL_UNIT')add('PSEUDOREPLICATION',['replicate_level'],'技术孔或单个细胞不能直接计作独立生物学重复。');
 const counts=Object.fromEntries(groups.map(g=>[g,new Set(samples.filter(s=>s.condition===g).map(s=>s.biological_unit).filter(Boolean)).size]));
 if(Object.values(counts).some(n=>n<2))add('INSUFFICIENT_REPLICATES',['samples/biological_unit'],'某组少于两个声明的生物学单位；不代表满足功效要求。');
 for(const field of ['unit','taxon'])if(new Set(samples.map(s=>s[field]).filter(x=>x!==undefined)).size>1)add('MIXED_'+field.toUpperCase(),['samples/'+field],'单位或物种不一致，不能默默换算或合并。');
 const batches=[...new Set(samples.map(s=>s.batch).filter(Boolean))];
 if(groups.length===2&&batches.length>1&&batches.every(b=>new Set(samples.filter(s=>s.batch===b).map(s=>s.condition)).size===1))add('CONDITION_BATCH_CONFOUNDED',['samples/batch','samples/condition'],'批次与条件完全混杂，不能用统计调整虚构可识别性。');
 const biological=[...new Set(samples.map(s=>s.biological_unit).filter(Boolean))];
 for(const b of biological){
  const rows=samples.filter(s=>s.biological_unit===b);
  if(!input.paired&&new Set(rows.map(s=>s.condition)).size>1)add('UNPAIRED_UNIT_REUSED',['samples/biological_unit'],'未声明配对但同一生物学单位出现在两组。');
 }
 if(input.paired){
  for(const s of samples)if(!s.pair)add('PAIR_ID_MISSING',['samples/pair'],'配对设计需要显式配对标识。');
  for(const p of new Set(samples.map(s=>s.pair).filter(Boolean))){const rows=samples.filter(s=>s.pair===p);if(groups.some(g=>!rows.some(s=>s.condition===g)))add('INCOMPLETE_PAIR',['samples/pair'],'配对未覆盖所有声明的组。');}
 }
 if(input.intent==='CONFIRMATORY')for(const key of ['alpha','effect_threshold','exclusion_rule'])if(input.parameters[key]===undefined)add('CONFIRMATORY_PARAMETER_MISSING',['parameters/'+key],'确认性计划缺少声明参数，系统不自动挑选阈值。');
 return {status:findings.some(f=>f.severity==='ERROR')?'NEEDS_CORRECTION':'CHECKED_LIMITED',findings,biological_units_by_group:counts,declared_parameters:structuredClone(input.parameters),scientific_validity:'NOT_ASSESSED',preregistration:'NOT_ESTABLISHED',limitations:['只检查合成元数据的结构及列明规则；不替代领域专家审查或功效分析。','保存全部输入行；不移除不利结果，不自动选择阈值。'],source_urls:catalog.domains.find(d=>d.id===input.domain).sources};
}
