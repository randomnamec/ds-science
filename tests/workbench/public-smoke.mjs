import { query } from '../../packages/dsh-science-workbench/mcp/catalog.mjs';
import { mkdirSync,writeFileSync } from 'node:fs';
const cases=[
 ['bio','taxonomy_search',{query:'Escherichia coli',limit:1}],['biomart','lookup_symbol',{species:'homo_sapiens',query:'TP53'}],
 ['biorxiv','interval',{from:'2026-01-01',to:'2026-01-01'}],['cancer_models','studies',{limit:1}],['cellguide','collections',{}],
 ['chembl','molecules',{query:'aspirin',limit:1}],['chemistry','properties',{query:'aspirin'}],['clinical_genomics','search',{query:'BRCA1',limit:1}],
 ['clinical_trials','search',{query:'type 2 diabetes',limit:1}],['drug_regulatory','labels',{query:'openfda.generic_name:aspirin',limit:1}],
 ['expression','search',{query:'TP53',limit:1}],['genes_ontologies','gene',{species:'homo_sapiens',query:'TP53'}],['genomes','assembly',{species:'homo_sapiens'}],
 ['human_genetics','studies',{limit:1}],['literature','search',{query:'TP53',limit:1}],['omics_archives','geo_search',{query:'TP53',limit:1}],
 ['protein_annotation','entry',{id:'P04637'}],['pubmed','search',{query:'TP53',limit:1}],['regulation','search',{query:'TP53',limit:1}],
 ['research_resources','search',{query:'TP53',limit:1}],['rna','record',{id:'URS0000000001'}],['structures_interactions','structure',{id:'4HHB'}],
 ['variants','variant',{species:'homo_sapiens',id:'rs699'}],['zinc','substance',{id:'ZINC000000000451'}],
];
const results=[];
for(let i=0;i<cases.length;i+=4)await Promise.all(cases.slice(i,i+4).map(async([group,operation,params])=>{
 const started=Date.now();try{const v=await query({group,operation,params});let parseable=true;if(v.contentType.includes('json'))try{JSON.parse(v.body);}catch{parseable=false;}
 const item={group,operation,status:parseable?'HTTP_AND_FORMAT_PASS':'FORMAT_FAIL',bytes:v.provenance.rawBytes,source:v.provenance.target,contentType:v.contentType,elapsedMs:Date.now()-started};results.push(item);console.log(JSON.stringify(item));}
 catch(error){const item={group,operation,status:'UNAVAILABLE_IN_THIS_PROBE',error:error.message,cause:error.cause?.code,elapsedMs:Date.now()-started};results.push(item);console.log(JSON.stringify(item));}
}));
mkdirSync('audit/workbench',{recursive:true});writeFileSync('audit/workbench/public-connectors.json',JSON.stringify({testedAt:new Date().toISOString(),scope:'One representative read per family; scientific semantics and unprobed operations NOT_VERIFIED',results},null,2));
