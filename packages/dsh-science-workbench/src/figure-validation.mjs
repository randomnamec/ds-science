// Executed numerical equivalence and recipe semantics are independent of image similarity.
export function numericalEqual(a,b,{rtol=1e-7,atol=1e-9}={}) {
 if(typeof a==='number')return typeof b==='number'&&Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=atol+rtol*Math.abs(a);
 if(Array.isArray(a))return Array.isArray(b)&&a.length===b.length&&a.every((v,i)=>numericalEqual(v,b[i],{rtol,atol}));
 if(a&&typeof a==='object')return b&&typeof b==='object'&&Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>Object.hasOwn(b,k)&&numericalEqual(a[k],b[k],{rtol,atol}));
 return a===b;
}
export function scientificCheck({recipe,panel,binding,mapping,revision,run,baseline,actual,evidenceLevel,approximate}) {
 const unresolved=[...panel.unresolvedQuestions,...recipe.uncertainty];
 for(const [key,m] of Object.entries(panel.statisticalMeaning))if(['INFERRED','UNKNOWN','OBSERVED_VISUAL'].includes(m.basis)||m.uncertainty||m.confidence<1)unresolved.push(`${key}: ${m.uncertainty||m.basis}`);
 for(const property of mapping.unsupportedProperties??[])if(property.effect==='ANALYSIS')unresolved.push(`${property.key}: requested scientific property is unsupported or uncertain`);
 const declared=new Set(mapping.mapped.filter(h=>['SOURCE','USER'].includes(h.basis)&&!h.uncertainty).map(h=>h.key));
 for(const p of mapping.schema.parameters.filter(p=>p.effect==='ANALYSIS'&&p.editable!==false))if(!declared.has(p.key)||mapping.mapped.find(h=>h.key===p.key)?.confidence<1)unresolved.push(`${p.key}: adapter default is not a reference scientific fact`);
 if(!binding?.rowUnit||binding.rowUnit==='UNRESOLVED'||binding.dataState==='UNKNOWN')unresolved.push('experimental unit/input normalization unresolved');
 for(const key of ['experimentalUnit','statistic','normalization','method','grouping'])if(!panel.statisticalMeaning[key]?.value?.trim())unresolved.push(`${key}: reference semantics missing`);
 const eligible=evidenceLevel==='LIVE'&&!approximate&&recipe.reconstructionMode!=='VISUAL_RECONSTRUCTION'&&run?.status==='COMPLETED';
 const matched=baseline!==undefined?numericalEqual(baseline,actual,revision.numericalTolerance):null;
 const status=!eligible?'NOT_RUN':matched===false?'FAIL':unresolved.length?'UNRESOLVED':matched===true?'PASS':'NOT_RUN';
 return {status,numericalComparison:!eligible||matched===null?'NOT_RUN':matched?'PASS':'FAIL',unresolved,scope:'DECLARED_RECIPE_SEMANTICS_AND_NUMERICAL_EQUIVALENCE_ONLY',biologicalValidity:'NOT_RUN',independentScientificReview:'NOT_RUN',dataBasis:approximate?'APPROXIMATE_DIGITIZATION':binding?.dataBasis??'MISSING'};
}
