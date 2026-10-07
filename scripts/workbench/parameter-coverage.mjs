import {writeFileSync} from 'node:fs';
import {plotTypes,parameterSchema} from '../../packages/dsh-science-workbench/src/plot-parameters.mjs';
import {plotData} from '../../tests/workbench/plot-fixtures.mjs';
const header=['plot_type','language','native_libraries_verified','adapter_version','parameter_key','label','control','data_type','effect','recompute','editable','applicability','default','constraints','support','validation_evidence'];
const rows=[];let editable=0,fixed=0;
for(const language of ['r','python'])for(const type of plotTypes){
 const libraries=language==='r'?'R 4.5.1; jsonlite 2.0.0; ggplot2 4.0.2'+(['umap','cluster'].includes(type)?'; uwot 0.2.4':'')+(type==='tsne'?'; Rtsne 0.17':'')+(type==='cluster'?'; igraph 2.2.2':'')+(['km','forest'].includes(type)?'; survival 3.8.3':''):'Python 3.12.10; numpy 1.26.4; scipy 1.15.3; matplotlib 3.10.3; scikit-learn 1.7.0'+(['umap','cluster'].includes(type)?'; umap-learn 0.5.7':'')+(type==='cluster'?'; networkx 3.3':'');
 for(const p of parameterSchema(type,plotData()).parameters){
  const control=p.editable===false?'fixed-metadata':p.control==='range'?'bounded JSON [min,max] or null':p.control==='multiselect'?'multiselect':p.enum?'select':p.type==='boolean'?'checkbox':['number','integer'].includes(p.type)?'numeric':p.control==='color'?'validated hex text':'text';
  if(p.editable===false)fixed++;else editable++;
  rows.push([type,language,libraries,'1',p.key,p.label,control,JSON.stringify(p.type),p.effect,p.effect==='ANALYSIS'?'EXPLICIT_APPLY_FULL_RECIPE':'FIXED_RESULT_REDRAW',p.editable!==false,p.applicability,JSON.stringify(p.default),JSON.stringify(Object.fromEntries(['enum','minimum','maximum','items','minItems','maxItems','pattern'].filter(k=>k in p).map(k=>[k,p[k]]))),p.editable===false?'FIXED_INPUT_METADATA':p.applicability==='适用于此 adapter'?'DECLARED_NATIVE':'CONDITIONAL_NATIVE',`audit/upgrade-0.10.0-dev.1/engines/${language}/${type}/results.json; schema validated for all rows; representative browser actions, not every field clicked`]);
 }
}
const quote=x=>'"'+String(x??'').replaceAll('"','""')+'"';
writeFileSync(new URL('../../packages/dsh-science-workbench/docs/PARAMETER_COVERAGE.csv',import.meta.url),[header,...rows].map(row=>row.map(quote).join(',')).join('\n')+'\n');
writeFileSync(new URL('../../packages/dsh-science-workbench/examples/upgrade/plot-data.json',import.meta.url),JSON.stringify(plotData(),null,2)+'\n');
console.log(JSON.stringify({types:plotTypes.length,languages:2,parameterRows:rows.length,editableRows:editable,fixedRows:fixed,uniqueMeaning:'type-language-key; counts are not globally unique keys'}));
