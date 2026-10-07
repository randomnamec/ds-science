import { plotTypes, parameterSchema, defaults, validateParameters } from './plot-parameters.mjs';
import { fail } from './store.mjs';

export const deferredFamilies = {
 grouped_bar:['ggplot2','matplotlib'],stacked_bar:['ggplot2','matplotlib'],dot_matrix:['ComplexHeatmap','matplotlib'],ridge:['ggridges','joypy'],sankey:['ggalluvial','plotly'],alluvial:['ggalluvial'],chord:['circlize'],circos:['circlize'],genomic_track:['Gviz','pyGenomeTracks'],trajectory:['monocle3','scvelo'],pseudotime:['monocle3','scanpy'],cell_communication:['CellChat','networkx'],upset:['ComplexUpset','upsetplot'],venn:['ggVennDiagram','matplotlib-venn'],waterfall:['GenVisR'],oncoplot:['maftools'],manhattan:['qqman'],phylogenetic:['ggtree','Bio.Phylo'],dendrogram:['stats','scipy.cluster.hierarchy'],mechanism_illustration:[]
};
export function support(panel) {
 const supported=plotTypes.includes(panel.plotFamily)&&(!panel.currentAdapterType||panel.currentAdapterType===panel.plotFamily);
 return {panelId:panel.panelId,type:supported?panel.plotFamily:null,status:supported?'SUPPORTED':panel.plotFamily==='mechanism_illustration'?'ILLUSTRATION_WORKFLOW':'UNSUPPORTED_GEOMETRY',libraries:deferredFamilies[panel.plotFamily]??[],unresolvedQuestions:panel.unresolvedQuestions};
}
export function backend(recipe) {
 const methods=(recipe.panels??[]).map(p=>p.statisticalMeaning?.method).filter(m=>m&&['SOURCE','USER'].includes(m.basis)&&m.confidence===1&&!m.uncertainty).map(m=>m.value.toLowerCase());
 const methodPreference=methods.some(m=>['uwot','rtsne'].includes(m))?'R':methods.some(m=>['umap-learn','sklearn'].includes(m))?'PYTHON':'UNKNOWN';
 const preference=recipe.languagePreference==='AUTO'?(recipe.sourceEcosystem&&recipe.sourceEcosystem!=='UNKNOWN'?recipe.sourceEcosystem:methodPreference):recipe.languagePreference;
 return {language:preference==='R'?'r':'python',reason:preference==='UNKNOWN'?'DEFAULT_NATIVE_PYTHON; dependencies still gated, no algorithm substitution':`EXPLICIT_OR_SOURCE_ECOSYSTEM_${preference}`,availability:'CHECK_AT_EXISTING_VERSION_GATE'};
}
export function mapPanel(panel,data,mode) {
 const info=support(panel);if(!info.type)return {...info,unsupportedProperties:[panel.plotFamily]};
 const schema=parameterSchema(info.type,data),parameters=defaults(schema),mapped=[],unsupportedProperties=[];
 const hints=[...(panel.style??[]),...(panel.parameterHints??[])];
 // Row-table encodings are column identities, not expressions or code.
 for(const key of ['x','y','facet'])if(panel.encodings[key]?.value&&schema.parameters.some(p=>p.key===key))hints.push({key,...panel.encodings[key]});
 const grouping=panel.statisticalMeaning.grouping;if(grouping?.value&&data.rows?.some(r=>Object.hasOwn(r,grouping.value))&&!hints.some(h=>h.key==='group')&&schema.parameters.some(p=>p.key==='group'))hints.push({key:'group',...grouping});
 for(const hint of hints){
  const p=schema.parameters.find(p=>p.key===hint.key);
  if(!p){unsupportedProperties.push({key:hint.key,reason:'NO_DECLARED_PARAMETER'});continue;}
  if(p.editable===false&&JSON.stringify(hint.value)!==JSON.stringify(p.default)){unsupportedProperties.push({key:hint.key,effect:p.effect,reason:'FIXED_INPUT_METADATA'});continue;}
  if(p.effect==='ANALYSIS'&&(!['SOURCE','USER'].includes(hint.basis)||hint.uncertainty||mode==='VISUAL_RECONSTRUCTION')){unsupportedProperties.push({key:hint.key,effect:p.effect,reason:'SCIENTIFIC_INFERENCE_UNRESOLVED_OR_STYLE_ONLY'});continue;}
  parameters[p.key]=hint.value;mapped.push({...hint,effect:p.effect,editable:p.editable});
 }
 validateParameters(schema,parameters,data);
 const method=panel.statisticalMeaning.method;
 const methods={volcano:['Welch t','paired t','provided differential statistics'],gsea:['weighted preranked GSEA','gene-label permutation'],enrichment_dot:['hypergeometric ORA'],enrichment_bar:['hypergeometric ORA'],pca:['SVD'],umap:['uwot','umap-learn','fixed embedding'],tsne:['Rtsne','sklearn','fixed embedding'],cluster:['Louvain'],km:['Kaplan-Meier'],forest:['Cox','Breslow'],roc:['ROC'],correlation:['pearson','spearman']};
 if(panel.methodRequirement==='EXACT'&&(!method||!['SOURCE','USER'].includes(method.basis)||method.uncertainty||!(methods[info.type]??['fixed data mapping']).some(m=>method.value.toLowerCase()===m.toLowerCase())))return {...info,status:'UNSUPPORTED_METHOD',unsupportedProperties:[...unsupportedProperties,{key:'method',reason:'EXACT_METHOD_NOT_ESTABLISHED_OR_ADAPTER_NOT_EQUIVALENT'}]};
 return {...info,parameters,schema,mapped,unsupportedProperties:[...unsupportedProperties,...schema.unsupported.map(key=>({key,reason:'EXISTING_ADAPTER_BOUNDARY'}))]};
}
