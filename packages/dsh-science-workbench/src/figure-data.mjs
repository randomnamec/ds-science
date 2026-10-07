import { fail } from './store.mjs';

export function readInput(store,scope,id) {
 const artifact=store.get(id,scope.project,'artifact');if(artifact.bytes>8*1024*1024)fail('SCIENCE_PLOT_INLINE_DATA_LIMIT_USE_FIXED_MANIFEST');
 const text=store.readBlob(artifact.sha256).toString();
 if(artifact.mediaType==='application/json'||artifact.name.endsWith('.json'))return JSON.parse(text);
 if(!['text/csv','text/tab-separated-values'].includes(artifact.mediaType))fail('SCIENCE_FIGURE_NORMALIZED_JSON_OR_TABLE_REQUIRED');
 const delimiter=artifact.mediaType==='text/csv'?',':'\t',records=[],record=[];let field='',quoted=false;
 for(let i=0;i<=text.length;i++){const c=text[i]??'\n';if(c==='"'){if(quoted&&text[i+1]==='"'){field+='"';i++;}else quoted=!quoted;}else if(!quoted&&(c===delimiter||c==='\n')){record.push(field.replace(/\r$/,''));field='';if(c==='\n'){if(record.some(v=>v!==''))records.push(record.splice(0));else record.length=0;}}else field+=c;}
 if(quoted||records.length<2)fail('SCIENCE_FIGURE_TABLE_INVALID');const [columns,...rows]=records;
 if(new Set(columns).size!==columns.length||columns.some(k=>['__proto__','constructor','prototype'].includes(k)))fail('SCIENCE_FIGURE_TABLE_COLUMNS_INVALID');
 if(rows.some(r=>r.length!==columns.length))fail('SCIENCE_FIGURE_TABLE_RAGGED');
 return {rows:rows.map(r=>Object.fromEntries(columns.map((k,i)=>[k,r[i].trim()!==''&&Number.isFinite(Number(r[i]))?Number(r[i]):r[i]])))};
}
export function approximateInput(store,scope,id,seen=new Set()) {
 if(seen.has(id))return false;seen.add(id);const a=store.get(id,scope.project,'artifact');
 let declared=false;if(a.mediaType==='application/json'&&a.bytes<=8*1024*1024){try{const data=JSON.parse(store.readBlob(a.sha256));declared=data.dataBasis==='APPROXIMATE_DIGITIZATION'||data.measuredData===false&&!!data.sourceHash;}catch{}}
 return declared||a.source?.dataBasis==='APPROXIMATE_DIGITIZATION'||a.source?.kind==='figure-digitization'||(a.inputs??[]).some(dep=>approximateInput(store,scope,dep,seen));
}
export function inspectData(type,data,p={},binding={}) {
 const fields=[];const field=(role,available,description,derivable=false)=>fields.push({role,state:available?'AVAILABLE':derivable?'DERIVABLE':'MISSING',description,required:true});
 const rows=data?.rows??[],matrix=data?.matrix;
 const validMatrix=Array.isArray(matrix)&&matrix.length>0&&Array.isArray(data.features)&&matrix.every(r=>Array.isArray(r)&&r.length===data.features.length&&r.every(Number.isFinite));
 const column=(role,name,numeric=false)=>field(role,rows.length>0&&rows.every(r=>Object.hasOwn(r,name)&&r[name]!==null&&(!numeric||Number.isFinite(r[name]))),`row column ${name}`);
 if(['bar','line','scatter','box','violin'].includes(type)){column('x',p.x??'x');column('y',p.y??'y',true);column('group',p.group??'group');}
 if(type==='correlation')field('numeric_columns',rows.length>1&&(p.columns??['x','y']).every(c=>rows.every(r=>Number.isFinite(r[c]))),'numeric observations × variables');
 if(['volcano','heatmap','pca','umap','tsne','gene_expression','cluster'].includes(type)){
  if(type==='volcano'&&data.differential)field('differential_statistics',data.differential.length>0&&data.differential.every(r=>typeof r.gene==='string'&&['logFC','p','padj'].every(k=>Number.isFinite(r[k]))&&r.p>=0&&r.p<=1&&r.padj>=0&&r.padj<=1),'fixed supplied differential statistics; upstream method must be sourced');
  else if(['umap','tsne'].includes(type)&&data.fixedEmbedding)field('fixed_embedding',Array.isArray(data.embedding)&&data.embedding.length>0&&data.embedding.every(r=>r.length===2&&r.every(Number.isFinite)),'fixed coordinates; embedding recomputation NOT_RUN');
  else {field('expression_matrix',validMatrix,'sample/cell × feature finite numeric matrix');field('feature_identity',validMatrix&&new Set(data.features).size===data.features.length,'unique gene/protein/feature identifiers');field('sample_identity',validMatrix&&data.samples?.length===matrix.length&&new Set(data.samples).size===matrix.length,'unique sample/cell identifiers');}
  const fixedEmbedding=['umap','tsne'].includes(type)&&data.fixedEmbedding===true;const count=fixedEmbedding?data.embedding?.length:matrix?.length;
  if(!data.differential)field('group',Array.isArray(data.groups)&&data.groups.length===count,'condition/cell type per observation');
  if(['pca','umap','tsne','cluster'].includes(type)&&!fixedEmbedding)field('coordinates',false,'computed by native adapter from fixed matrix',true);
 }
 if(['enrichment_dot','enrichment_bar','gsea'].includes(type)){field('gene_sets',!!data.geneSets&&Object.values(data.geneSets).every(Array.isArray),'fixed pathway → identifiers');for(const key of ['geneSetVersion','species','identifierType'])field(key,typeof data[key]==='string'&&!!data[key],`fixed ${key}`);if(type==='gsea')field('ranked_scores',data.ranked?.length>0&&data.ranked.every(r=>typeof r.gene==='string'&&Number.isFinite(r.score)),'ranked gene identifier/score');else{field('genes',data.genes?.length>0,'selected gene identifiers');field('universe',data.background?.length>0,'explicit enrichment background');}}
 if(type==='cell_proportion'){column('group',p.group??'group');column('cell_type',p.category??'cell');}
 if(['km','forest'].includes(type)){column('time',p.time??'time',true);column('event',p.event??'event',true);if(type==='km')column('group',p.group??'group');else for(const c of p.covariates??['age'])column('covariate:'+c,c,true);}
 if(type==='roc'){column('label',p.label??'label');column('score',p.score??'score',true);field('validation_scope',!!data.validation,'provided cohort; no training/holdout inferred');}
 const deferredColumns={grouped_bar:['category','group','value'],stacked_bar:['category','group','value'],dot_matrix:['feature','category','value'],ridge:['group','value'],sankey:['source','target','value'],alluvial:['source','target','value'],chord:['source','target','value'],circos:['source','target','value'],genomic_track:['chromosome','start','end','value'],trajectory:['x','y','branch','pseudotime'],pseudotime:['x','y','branch','pseudotime'],cell_communication:['source','target','ligand','receptor','score'],waterfall:['id','value'],oncoplot:['sample','gene','alteration'],manhattan:['chromosome','position','p']};
 if(deferredColumns[type])for(const key of deferredColumns[type])column(key,key,['value','score','start','end','position','p','x','y','pseudotime'].includes(key));
 if(['genomic_track','manhattan','circos'].includes(type))field('genome_assembly',typeof data.assembly==='string'&&!!data.assembly,'explicit genome assembly/coordinate convention');
 if(['trajectory','pseudotime'].includes(type))field('trajectory_root',!!data.root,'declared root/orientation; never inferred from geometry');
 if(['upset','venn'].includes(type))field('set_membership',!!data.geneSets&&Object.values(data.geneSets).every(Array.isArray),'fixed set name → member identities; overlap/universe semantics');
 if(type==='phylogenetic')field('tree',typeof data.newick==='string'&&!!data.newick,'Newick tree and tip identities; parsing/rendering deferred');
 if(type==='dendrogram'){field('linkage',Array.isArray(data.linkage)&&data.linkage.length>0,'fixed linkage/distance hierarchy; method must be sourced');field('labels',Array.isArray(data.labels)&&data.labels.length>0,'observation/feature identity');}
 if(!fields.length)field('geometry_specific_data',false,`Required data for ${type}; unknown/deferred adapter`);
 for(const req of binding.requirements??[]){const found=fields.find(f=>f.role===req.role);
  if(req.state==='DERIVABLE'&&(!found||!['AVAILABLE','DERIVABLE'].includes(found.state))){if(found)Object.assign(found,{requestedState:'DERIVABLE',reason:'No supported derivation establishes this missing input'});else fields.push({...req,state:'AMBIGUOUS',requestedState:'DERIVABLE',required:true,description:'No supported derivation: '+req.reason});}
  else if(found)Object.assign(found,req);else fields.push({...req,required:true,description:req.reason});
 }
 const ready=fields.filter(f=>['AVAILABLE','DERIVABLE'].includes(f.state)).length,total=fields.length;
 const blocked=fields.some(f=>['MISSING','AMBIGUOUS'].includes(f.state));
 const requiredObjectType=type==='volcano'&&data.differential?'PRECOMPUTED_DIFFERENTIAL_STATISTICS':['umap','tsne'].includes(type)&&data.fixedEmbedding===true?'FIXED_EMBEDDING':['volcano','heatmap','pca','umap','tsne','gene_expression','cluster'].includes(type)?'SAMPLE_FEATURE_MATRIX':deferredColumns[type]?'GEOMETRY_SPECIFIC_ROW_TABLE':['upset','venn'].includes(type)?'SET_MEMBERSHIP':['phylogenetic','dendrogram'].includes(type)?'TREE_OR_LINKAGE':['gsea','enrichment_dot','enrichment_bar'].includes(type)?'FIXED_GENESETS_WITH_RANK_OR_UNIVERSE':'ROW_TABLE';
 return {requiredObjectType,fields,readinessPercent:Math.round(100*ready/total),status:!blocked?'DATA_READY':ready?'DATA_PARTIAL':'DATA_MISSING',rowUnit:binding.rowUnit??'UNRESOLVED',columnUnit:binding.columnUnit??'UNRESOLVED',dataState:binding.dataState??'UNKNOWN',preprocessing:binding.transformations??[]};
}
