import { schemas,validate } from './contracts.mjs';
import { fail,hash } from './store.mjs';
import { payloadHash } from './workflow.mjs';
import { support,backend,mapPanel } from './figure-interpretation.mjs';
import { readInput,inspectData,approximateInput } from './figure-data.mjs';
import { scientificCheck } from './figure-validation.mjs';
import { parameterDiff,validateParameters } from './plot-parameters.mjs';

const clean=r=>Object.fromEntries(Object.entries(r).filter(([k])=>!['id','kind','project','session','created','recipeHash','previous','revision','backend','interpretationSource','artifactId'].includes(k)));
const unique=xs=>[...new Set(xs)];
function dimensions(bytes){
 if(bytes.length>=24&&bytes.subarray(0,8).toString('hex')==='89504e470d0a1a0a')return {width:bytes.readUInt32BE(16),height:bytes.readUInt32BE(20),format:'PNG'};
 // SVG/PDF remain downloadable artifacts; no active SVG is embedded in the UI.
 if(bytes.subarray(0,4).toString()==='%PDF')return {width:null,height:null,format:'PDF',inspection:'METADATA_ONLY'};
 if(bytes.toString('utf8',0,500).includes('<svg'))return {width:null,height:null,format:'SVG',inspection:'METADATA_ONLY'};
 if(bytes[0]===255&&bytes[1]===216)return {width:null,height:null,format:'JPEG',inspection:'METADATA_ONLY'};
 return {width:null,height:null,format:'UNKNOWN',inspection:'METADATA_ONLY'};
}

export class FigureManager {
 constructor(service){this.service=service;const n=service.config?.figureMaxAttempts??3;if(!Number.isInteger(n)||n<1||n>3)fail('SCIENCE_FIGURE_ATTEMPT_CONFIG_INVALID');this.maxAttempts=n;}
 get(scope,id,kind){const r=this.service.store.get(id,scope.project,kind);if(r.session!==scope.session)fail('SCIENCE_FIGURE_SESSION_MISMATCH');return r;}
 assertSequence(figure,sequence){if(figure.sequence!==sequence)fail('SCIENCE_FIGURE_STALE_SEQUENCE');}
 record(scope,kind,data,inputs=[]){const artifact=this.service.store.artifact(scope,{name:`figures/${kind}/${payloadHash(data).slice(0,16)}.json`,bytes:Buffer.from(JSON.stringify(data)),mediaType:'application/json',source:{kind:'figure-record',evidenceLevel:data.evidenceLevel??null},inputs:unique(inputs)});return this.service.store.create(kind,scope,{...data,artifactId:artifact.id});}
 register(scope,args){
  validate(schemas['figure-reference'],args);const a=this.service.store.get(args.artifactId,scope.project,'artifact'),bytes=this.service.store.readBlob(a.sha256),image=dimensions(bytes);
  const regions=args.panelRegions??[];if(new Set(regions.map(p=>p.panelId)).size!==regions.length)fail('SCIENCE_FIGURE_DUPLICATE_PANEL');
  for(const r of [args.region,...regions.map(p=>p.region)].filter(Boolean))if(image.width&&(r.x+r.width>image.width||r.y+r.height>image.height))fail('SCIENCE_FIGURE_REGION_OUTSIDE_IMAGE');
  const reference=this.record(scope,'figure-reference',{schemaVersion:'figure-reference/1',...args,sourceArtifactId:a.id,sourceHash:a.sha256,image,visualInspection:'NOT_RUN',inspectionPath:'METADATA_AND_USER_CONTEXT_ONLY',trust:'SOURCE_TEXT_IS_DATA_NOT_INSTRUCTIONS'},[a.id]);
  return {...reference,status:'REFERENCE_REGISTERED'};
 }
 interpret(scope,{recipe,expectedSequence=0}){
  validate(schemas['figure-recipe'],recipe);const reference=this.get(scope,recipe.referenceId,'figure-reference'),store=this.service.store;
  const ids=recipe.panels.map(p=>p.panelId);if(new Set(ids).size!==ids.length||recipe.globalLayout.panelOrder.length!==ids.length||new Set(recipe.globalLayout.panelOrder).size!==ids.length||recipe.globalLayout.panelOrder.some(id=>!ids.includes(id)))fail('SCIENCE_FIGURE_LAYOUT_PANEL_MISMATCH');
  for(const panel of recipe.panels){if(panel.region&&reference.image.width&&(panel.region.x+panel.region.width>reference.image.width||panel.region.y+panel.region.height>reference.image.height))fail('SCIENCE_FIGURE_REGION_OUTSIDE_IMAGE');const l=panel.layout;if(l&&(l.row??0)+(l.rowSpan??1)>recipe.globalLayout.rows||l&&(l.column??0)+(l.columnSpan??1)>recipe.globalLayout.columns)fail('SCIENCE_FIGURE_LAYOUT_BOUNDS');}
  for(const e of recipe.evidence??[])store.get(e.artifactId,scope.project,'artifact');
  for(const p of recipe.panels)for(const m of [...Object.values(p.encodings),...Object.values(p.statisticalMeaning),...(p.style??[]),...(p.parameterHints??[]),...(p.transformations??[]),...(p.annotations??[])]){for(const id of m.evidenceIds??[])store.get(id,scope.project,'artifact');if(m.basis==='SOURCE'&&!m.evidenceIds?.length)fail('SCIENCE_FIGURE_SOURCE_EVIDENCE_REQUIRED');}
  for(const id of recipe.sourceResolutionIds??[])if(this.get(scope,id,'figure-source-resolution').referenceId!==reference.id)fail('SCIENCE_FIGURE_RESOLUTION_REFERENCE_MISMATCH');
  const old=store.all(scope.project,'figure-state').find(f=>f.session===scope.session&&f.referenceId===reference.id);
  this.assertSequence(old??{sequence:0},expectedSequence);if(old?.attempts)fail('SCIENCE_FIGURE_RECIPE_CHANGE_REQUIRES_BOUNDED_REPAIR');
  if(recipe.workflowId)this.service.workflows.get(scope,recipe.workflowId);
  const selected=backend(recipe),ir=this.record(scope,'figure-recipe',{...recipe,backend:selected,recipeHash:payloadHash(recipe),previous:old?.recipeId??null,revision:(old?this.get(scope,old.recipeId,'figure-recipe').revision:0)+1,interpretationSource:'STRUCTURED_AUTHOR_INTERPRETATION; NOT_AUTOMATED_VISUAL_PROOF'},[reference.artifactId,...(recipe.evidence??[]).map(e=>e.artifactId)]);
  const patch={schemaVersion:'figure-state/1',referenceId:reference.id,workflowId:recipe.workflowId??null,recipeId:ir.id,contractId:null,sequence:expectedSequence+1,attempts:0,maxAttempts:this.maxAttempts,buildIds:[],repairIds:[],validationId:null,status:'INTERPRETATION_READY'};
  const state=old?store.update(old.id,scope.project,patch):store.create('figure-state',scope,patch);
  return this.context(scope,state.id);
 }
 dataContract(scope,args){
  validate(schemas['figure-data-contract'],args);const figure=this.get(scope,args.figureId,'figure-state');this.assertSequence(figure,args.expectedSequence);
  if(figure.attempts)fail('SCIENCE_FIGURE_FIXED_INPUT_CHANGE_REQUIRES_NEW_TASK');
  const recipe=this.get(scope,figure.recipeId,'figure-recipe'),bindings=args.bindings??[],store=this.service.store;
  if(new Set(bindings.map(b=>b.panelId)).size!==bindings.length||bindings.some(b=>!recipe.panels.some(p=>p.panelId===b.panelId)))fail('SCIENCE_FIGURE_BINDING_PANEL_INVALID');
  const panels=recipe.panels.map(p=>{
   const b=bindings.find(b=>b.panelId===p.panelId);let data={},binding=b;
   if(b?.existingPlotId){const plot=this.service.plots.get(scope,b.existingPlotId);if(plot.type!==support(p).type)fail('SCIENCE_FIGURE_EXISTING_ADAPTER_MISMATCH');if(b.inputId&&b.inputId!==plot.inputId)fail('SCIENCE_FIGURE_INPUT_PLOT_MISMATCH');binding={...b,inputId:plot.inputId};}
   if(binding?.inputId){data=readInput(store,scope,binding.inputId);if(approximateInput(store,scope,binding.inputId)&&b.dataBasis!=='APPROXIMATE_DIGITIZATION')fail('SCIENCE_FIGURE_APPROXIMATE_CANNOT_BE_MEASURED');if(b.dataBasis==='APPROXIMATE_DIGITIZATION'&&recipe.reconstructionMode!=='VISUAL_RECONSTRUCTION')fail('SCIENCE_FIGURE_DIGITIZATION_VISUAL_MODE_ONLY');}
   if(b?.sourceResolutionId){const resolution=this.get(scope,b.sourceResolutionId,'figure-source-resolution');if(resolution.referenceId!==recipe.referenceId)fail('SCIENCE_FIGURE_RESOLUTION_REFERENCE_MISMATCH');if(!resolution.candidates.some(c=>c.linkage==='EXACT_LINKED'&&c.retrievalIsScientificData&&c.dataIdentityLinked&&c.dataArtifactId===binding.inputId))fail('SCIENCE_FIGURE_EXACT_DATA_LINK_REQUIRED');}
   const hints=Object.fromEntries((p.parameterHints??[]).filter(h=>['SOURCE','USER'].includes(h.basis)&&!h.uncertainty).map(h=>[h.key,h.value]));for(const key of ['x','y','facet'])if(p.encodings[key]?.value)hints[key]=p.encodings[key].value;
   const readiness=inspectData(p.plotFamily,data,hints,binding??{});
   if(recipe.reconstructionMode==='DATA_AWARE_RECONSTRUCTION'&&binding?.inputId&&!b.sourceResolutionId){readiness.fields.push({role:'exact_source_link',state:'MISSING',required:true,description:'source identity must match an exact linked resolution'});readiness.status='DATA_PARTIAL';readiness.readinessPercent=Math.round(100*readiness.fields.filter(f=>['AVAILABLE','DERIVABLE'].includes(f.state)).length/readiness.fields.length);}
   return {panelId:p.panelId,binding:binding??null,...readiness};
  });
  const all=panels.flatMap(p=>p.fields),record=this.record(scope,'figure-data-contract',{schemaVersion:'figure-data-contract/1',figureId:figure.id,recipeId:recipe.id,panels,readinessPercent:Math.round(100*all.filter(f=>['AVAILABLE','DERIVABLE'].includes(f.state)).length/all.length),status:panels.every(p=>p.status==='DATA_READY')?'DATA_READY':panels.some(p=>p.readinessPercent>0)?'DATA_PARTIAL':'DATA_MISSING'},[recipe.artifactId,...panels.map(p=>p.binding?.inputId).filter(Boolean)]);
  store.update(figure.id,scope.project,{contractId:record.id,sequence:figure.sequence+1,status:record.status});return this.context(scope,figure.id);
 }
 async sourceResolve(scope,args,signal){
  validate(schemas['figure-source-resolution'],args);const ref=this.get(scope,args.referenceId,'figure-reference'),store=this.service.store;
  const suppliedText=[ref.extractedText,ref.accession,ref.doi,ref.sourceURL,ref.citation].filter(Boolean).join('\n');
  const clue=suppliedText.match(/\b(?:GSE\d+|SRP\d+|PRJNA\d+)\b/)?.[0];
  const requests=args.requests??(clue?[{group:'omics_archives',operation:clue.startsWith('GSE')?'geo_search':'sra_search',params:{query:clue,limit:5}}]:ref.doi?[{group:'literature',operation:'search',params:{query:'DOI:'+ref.doi,limit:5}}]:[]);
  const calls=store.all(scope.project,'figure-source-resolution').filter(r=>r.referenceId===ref.id&&r.session===scope.session);if(calls.length>=3)fail('SCIENCE_FIGURE_SOURCE_RESOLUTION_BOUND');
  // Reserve an immutable attempt before network I/O, including failed/cancelled calls.
  const reservation=store.create('figure-source-attempt',scope,{referenceId:ref.id,requestCount:requests.length});
  if(store.all(scope.project,'figure-source-attempt').filter(r=>r.referenceId===ref.id&&r.session===scope.session).length>3)fail('SCIENCE_FIGURE_SOURCE_RESOLUTION_BOUND');
  const logs=[];for(const request of requests){signal?.throwIfAborted();try{const result=await this.service.publicQuery(scope,request,signal);logs.push({request,artifactId:result.artifactId,searchLogId:result.searchLogId,sourceIds:result.sourceIds,status:'RETRIEVED'});}catch(error){logs.push({request,status:'FAILED',error:String(error.message),absenceClaim:'NOT_ESTABLISHED'});}}
  const candidates=(args.candidates??[]).map(c=>{
   const a=store.get(c.sourceArtifactId,scope.project,'artifact'),text=store.readBlob(a.sha256).toString();if(c.dataArtifactId)store.get(c.dataArtifactId,scope.project,'artifact');
   if(!c.datasetId.trim())fail('SCIENCE_FIGURE_DATASET_ID_REQUIRED');
   const token=new RegExp('(?<![A-Za-z0-9_-])'+c.datasetId.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?![A-Za-z0-9_-])');
   const linked=token.test(suppliedText)&&token.test(text),data=c.dataArtifactId?store.get(c.dataArtifactId,scope.project,'artifact'):null,dataIdentityLinked=Boolean(data&&(data.id===a.id||data.inputs.includes(a.id)));
   if(data&&c.linkage==='EXACT_LINKED'&&!dataIdentityLinked)fail('SCIENCE_FIGURE_DATA_SOURCE_LINK_REQUIRED');
   return {...c,dataIdentityLinked,linkage:c.linkage==='EXACT_LINKED'&&!linked?'LIKELY_RELATED':c.linkage,linkageEvidence:linked?'IDENTIFIER_IN_SUPPLIED_SOURCE_AND_RETRIEVED_ARTIFACT':'EXACT_IDENTITY_NOT_ESTABLISHED',retrievalIsScientificData:['TABLE','MATRIX'].includes(c.retrievalLevel)};
  });
  const result=this.record(scope,'figure-source-resolution',{schemaVersion:'figure-source-resolution/1',referenceId:ref.id,attemptId:reservation.id,inspectedSourceHash:ref.sourceHash,clues:unique(suppliedText.match(/\b(?:GSE\d+|GSM\d+|SRP\d+|PRJNA\d+|E-MTAB-\d+|ENCSR[A-Z0-9]+)\b/g)??[]),logs,candidates,status:candidates.some(c=>c.linkage==='EXACT_LINKED')?'EXACT_LINKED':candidates.length?'LIKELY_RELATED':'UNRESOLVED',gaps:['METADATA_RETRIEVAL_DOES_NOT_ESTABLISH_MATRIX_READINESS','NO_LARGE_DOWNLOAD_STARTED'],absenceClaim:'NOT_ESTABLISHED'},[ref.artifactId,...logs.map(l=>l.artifactId).filter(Boolean),...candidates.flatMap(c=>[c.sourceArtifactId,c.dataArtifactId]).filter(Boolean)]);
  return result;
 }
 build(scope,{figureId,expectedSequence,panelIds}){
  const figure=this.get(scope,figureId,'figure-state');this.assertSequence(figure,expectedSequence);this.service.workflows.assertWritable(scope);if(['science-review','science-evidence'].includes(this.service.ctx.sessions.get(scope.session)?.header?.agentPreset))fail('SCIENCE_LEGACY_READ_ONLY_SCOPE');
  const store=this.service.store,recipe=this.get(scope,figure.recipeId,'figure-recipe');
  if(figure.buildIds.length)return this.context(scope,figure.id); // Idempotent materialization; repairs use existing specs.
  if(!figure.contractId)fail('SCIENCE_FIGURE_DATA_CONTRACT_REQUIRED');const contract=this.get(scope,figure.contractId,'figure-data-contract');
  if(panelIds?.some(id=>!recipe.panels.some(p=>p.panelId===id))||panelIds?.length===0)fail('SCIENCE_FIGURE_PANEL_SELECTION_INVALID');
  const selected=recipe.globalLayout.panelOrder.filter(id=>!panelIds||panelIds.includes(id));
  // Validate the entire selected set before materializing any plot or mutating an existing one.
  const planned=recipe.panels.map(p=>{
   if(!selected.includes(p.panelId))return {panel:p,status:'NOT_SELECTED'};
   const readiness=contract.panels.find(c=>c.panelId===p.panelId),info=support(p);
   if(info.status!=='SUPPORTED')return {panel:p,...info};if(readiness.status!=='DATA_READY')return {panel:p,status:readiness.status};
   const binding=readiness.binding,data=readInput(store,scope,binding.inputId);
   if((p.plotFamily==='volcano'&&data.differential||['umap','tsne'].includes(p.plotFamily)&&data.fixedEmbedding===true)&&recipe.reconstructionMode==='SCIENTIFIC_RECONSTRUCTION'&&p.methodRequirement==='EXACT'){
    const m=p.statisticalMeaning.method?.value??'';if(data.differential&&!m.toLowerCase().includes('provided differential statistics')||data.fixedEmbedding&&!m.toLowerCase().includes('fixed embedding'))return {panel:p,status:'UNSUPPORTED_METHOD'};
   }
   const mapping=mapPanel(p,data,recipe.reconstructionMode);if(mapping.status!=='SUPPORTED')return {panel:p,...mapping};
   const selectedBackend=backend({...recipe,panels:[p]}),nativeLanguage=binding.existingPlotId?this.service.plots.get(scope,binding.existingPlotId).language:selectedBackend.language,method=(p.statisticalMeaning.method?.value??'').toLowerCase();
   if(p.methodRequirement==='EXACT'&&(['uwot','rtsne'].includes(method)&&nativeLanguage!=='r'||['umap-learn','sklearn'].includes(method)&&nativeLanguage!=='python'))return {panel:p,status:'UNSUPPORTED_METHOD',unsupportedProperties:[{key:'backend',reason:'EXACT_SOURCE_IMPLEMENTATION_NOT_SUPPORTED_BY_SELECTED_BACKEND'}]};
   if(recipe.reconstructionMode==='VISUAL_RECONSTRUCTION'&&!binding.existingPlotId&&!['bar','line','scatter'].includes(p.plotFamily)&&!data.fixedEmbedding)return {panel:p,status:'UNSUPPORTED_VISUAL_SCIENTIFIC_RECOMPUTATION'};
   if(binding.existingPlotId){const plot=this.service.plots.get(scope,binding.existingPlotId);if(this.service.plots.busy.has(plot.id))fail('SCIENCE_PLOT_BUSY_CANCEL_OR_WAIT');if(plot.figureId&&plot.figureId!==figure.id)fail('SCIENCE_FIGURE_PLOT_ALREADY_LINKED');}
   return {panel:p,status:'SUPPORTED',mapping,binding,data,backend:selectedBackend};
  });
  const built=[];for(const item of planned){
   const {panel:p,status}=item;if(status!=='SUPPORTED'){built.push({panelId:p.panelId,status,libraries:support(p).libraries,unsupportedProperties:item.unsupportedProperties??[],unresolvedQuestions:p.unresolvedQuestions});continue;}
   let plot;if(item.binding.existingPlotId){plot=this.service.plots.get(scope,item.binding.existingPlotId);const patch=Object.fromEntries(item.mapping.mapped.filter(h=>h.editable!==false&&(recipe.reconstructionMode!=='VISUAL_RECONSTRUCTION'||h.effect!=='ANALYSIS')).map(h=>[h.key,h.value]));if(Object.entries(patch).some(([k,v])=>JSON.stringify(v)!==JSON.stringify(plot.pending[k])))plot=this.service.plots.update(scope,{plotId:plot.id,expectedSequence:plot.sequence,parameters:patch});}
   else {const normalized=store.artifact(scope,{name:`figures/${figure.id}/${p.panelId}/input.json`,mediaType:'application/json',bytes:Buffer.from(JSON.stringify(item.data)),inputs:[item.binding.inputId,recipe.artifactId,contract.artifactId],source:{kind:'figure-normalized-input',dataBasis:item.binding.dataBasis,referenceId:recipe.referenceId,recipeId:recipe.id,panelId:p.panelId,transformations:item.binding.transformations??[]}});plot=this.service.plots.register(scope,{inputId:normalized.id,type:item.mapping.type,language:item.backend.language,title:p.label,parameters:item.mapping.parameters,...(figure.workflowId?{workflowId:figure.workflowId}:{})});}
   store.update(plot.id,scope.project,{figureId:figure.id,figureRecipeId:recipe.id,figureContractId:contract.id,referenceId:recipe.referenceId,figurePanelId:p.panelId});
   built.push({panelId:p.panelId,status:'REGISTERED',executionBackend:{language:plot.language,reason:item.binding.existingPlotId?'PRESERVE_EXISTING_NATIVE_BACKEND':item.backend.reason},plotId:plot.id,inputId:plot.inputId,sourceInputId:item.binding.inputId,mapping:item.mapping,scientificComputation:'NOT_RUN'});
  }
  const attempt=built.some(p=>p.plotId)?1:0,record=this.record(scope,'figure-build',{schemaVersion:'figure-build/1',figureId:figure.id,referenceId:recipe.referenceId,recipeId:recipe.id,contractId:contract.id,attempt,panels:built,panelOrder:selected,globalLayout:recipe.globalLayout,sharedLegend:recipe.sharedLegend??null,composition:'LINKED_INDEPENDENT_PLOTS; whole-figure raster composition NOT_RUN',execution:'NOT_RUN'},[recipe.artifactId,contract.artifactId,...built.map(p=>p.inputId).filter(Boolean)]);
  store.update(figure.id,scope.project,{sequence:figure.sequence+1,attempts:attempt,buildIds:[record.id],status:attempt?'RECIPE_READY':built.some(p=>p.status==='UNSUPPORTED_METHOD')?'UNSUPPORTED_METHOD':built.some(p=>['DATA_MISSING','DATA_PARTIAL'].includes(p.status))?'DATA_MISSING':'UNSUPPORTED_GEOMETRY'});return this.context(scope,figure.id);
 }
 context(scope,id){
  const state=this.get(scope,id,'figure-state'),store=this.service.store,recipe=this.get(scope,state.recipeId,'figure-recipe'),reference=this.get(scope,state.referenceId,'figure-reference');
  const builds=state.buildIds.map(id=>this.get(scope,id,'figure-build')),last=builds.at(-1),plots=(last?.panels??[]).filter(p=>p.plotId).map(p=>this.service.plots.get(scope,p.plotId));
  const validation=state.validationId?this.get(scope,state.validationId,'figure-validation'):null;
  const validationCurrent=validation&&validation.recipeId===state.recipeId&&validation.targets.length===plots.length&&validation.targets.every(t=>plots.some(p=>p.id===t.plotId&&p.currentRevisionId===t.revisionId&&p.sequence===t.sequence&&p.status==='COMPLETED'));
  let status=state.status;
  if(plots.some(p=>['QUEUED','RUNNING'].includes(p.status)))status='RUNNING';else if(plots.some(p=>p.status==='AWAITING_VERSION_DECISION'))status='AWAITING_VERSION_DECISION';else if(plots.some(p=>['PENDING_ANALYSIS','PENDING_RENDER'].includes(p.status)))status='READY_TO_COMPUTE';else if(plots.every(p=>p.currentRevisionId)&&plots.length)status=validationCurrent?validation.status:'RECONSTRUCTED';
  return {...state,status,recipe,reference,dataContract:state.contractId?this.get(scope,state.contractId,'figure-data-contract'):null,builds,validation,validationCurrent:Boolean(validationCurrent),plots:plots.map(p=>({plotId:p.id,panelId:p.figurePanelId,status:p.status,sequence:p.sequence,currentRevisionId:p.currentRevisionId})),repairRemaining:Math.max(0,state.maxAttempts-state.attempts),visualInspection:'NOT_RUN',flags:[state.attempts>=state.maxAttempts?'REPAIR_LIMIT_REACHED':null,...(state.contractId&&this.get(scope,state.contractId,'figure-data-contract').panels.some(p=>p.binding?.dataBasis==='APPROXIMATE_DIGITIZATION')?['APPROXIMATE_DIGITIZATION']:[]),reference.visualInspection==='NOT_RUN'?'VISUAL_INSPECTION_NOT_RUN':null,...(last?.panels??[]).filter(p=>!p.plotId).map(p=>p.status)].filter(Boolean),sourceResolutions:store.all(scope.project,'figure-source-resolution').filter(r=>r.referenceId===reference.id&&r.session===scope.session),editor:`/science/plots/${encodeURIComponent(scope.session)}/`};
 }
 validate(scope,args){
  validate(schemas['figure-validation'],args);const figure=this.get(scope,args.figureId,'figure-state');this.assertSequence(figure,args.expectedSequence);
  if(!figure.buildIds.length)fail('SCIENCE_FIGURE_BUILD_REQUIRED');const store=this.service.store,recipe=this.get(scope,figure.recipeId,'figure-recipe'),contract=this.get(scope,figure.contractId,'figure-data-contract'),build=this.get(scope,figure.buildIds.at(-1),'figure-build');
  if(new Set((args.baselines??[]).map(b=>b.panelId)).size!==(args.baselines??[]).length||(args.baselines??[]).some(b=>!build.panels.some(p=>p.plotId&&p.panelId===b.panelId)))fail('SCIENCE_FIGURE_BASELINE_PANEL_INVALID');
  const targets=[],panels=build.panels.map(item=>{
   if(!item.plotId)return {panelId:item.panelId,scientific:{status:'NOT_RUN'},structural:{status:'UNRESOLVED'},visual:{status:'NOT_RUN'},reason:item.status};
   const plot=this.service.plots.get(scope,item.plotId);if(this.service.plots.busy.has(plot.id))fail('SCIENCE_FIGURE_VALIDATE_WAIT_FOR_RUN');
   if(!plot.currentRevisionId)return {panelId:item.panelId,scientific:{status:'NOT_RUN'},structural:{status:'NOT_RUN'},visual:{status:'NOT_RUN'},reason:'NO_SUCCESSFUL_REVISION'};
   const revision=this.service.plots.get(scope,plot.currentRevisionId,'plot-revision'),run=this.get(scope,revision.runId,'run'),actual=JSON.parse(store.readBlob(store.get(revision.resultArtifactId,scope.project,'artifact').sha256));
   targets.push({panelId:item.panelId,plotId:plot.id,revisionId:revision.id,sequence:plot.sequence,figureArtifactId:revision.figureArtifactId});
   const baselineInput=args.baselines?.find(b=>b.panelId===item.panelId);let baseline,evidenceLevel=args.evidenceLevel;
   if(baselineInput){const a=store.get(baselineInput.resultArtifactId,scope.project,'artifact');if(a.bytes>8*1024*1024)fail('SCIENCE_FIGURE_BASELINE_TOO_LARGE');baseline=JSON.parse(store.readBlob(a.sha256));if(a.source?.evidenceLevel&&a.source.evidenceLevel!=='LIVE')evidenceLevel=a.source.evidenceLevel;}
   const panel=recipe.panels.find(p=>p.panelId===item.panelId),binding=contract.panels.find(p=>p.panelId===item.panelId).binding,mapping=mapPanel(panel,readInput(store,scope,plot.inputId),recipe.reconstructionMode);
   for(const id of unique([...Object.values(panel.statisticalMeaning),...(panel.parameterHints??[])].flatMap(m=>m.evidenceIds??[]))){const e=store.get(id,scope.project,'artifact');if(e.source?.evidenceLevel&&e.source.evidenceLevel!=='LIVE')evidenceLevel=e.source.evidenceLevel;}
   const differences=parameterDiff(plot.schema,mapping.parameters,revision.parameters),pending=parameterDiff(plot.schema,revision.parameters,plot.pending);
   const scientific=scientificCheck({recipe,panel,binding,mapping,revision,run,actual,baseline,evidenceLevel,approximate:approximateInput(store,scope,plot.inputId)||binding.dataBasis==='APPROXIMATE_DIGITIZATION'});
   if(differences.some(d=>d.effect==='ANALYSIS')||pending.length){scientific.status='UNRESOLVED';scientific.unresolved.push('Recipe/result/pending parameters differ');}
   const image=store.get(revision.figureArtifactId,scope.project,'artifact'),shape=dimensions(store.readBlob(image.sha256)),aspect=panel.layout?.aspectRatio;
   const aspectMatches=!aspect||shape.width&&Math.abs(shape.width/shape.height-aspect)<0.05;
   const structural={status:evidenceLevel==='LIVE'&&run.status==='COMPLETED'?(aspectMatches?'PASS':'FAIL'):'NOT_RUN',checks:{adapter:plot.type===support(panel).type,aspectRatio:aspectMatches,encodingParameters:!differences.some(d=>['x','y','group','facet'].includes(d.key))},scope:'PER_PANEL_DECLARED_LAYOUT_AND_ENCODING; whole-figure composition not inspected'};
   if(!Object.values(structural.checks).every(Boolean))structural.status='FAIL';
   const suggestedParameters=Object.fromEntries(differences.filter(d=>d.effect!=='ANALYSIS').map(d=>[d.key,d.before]));
   return {panelId:item.panelId,scientific,structural,visual:{status:'NOT_RUN',inspection:'NOT_RUN',pixelMetric:{identicalReferenceBytes:image.sha256===this.get(scope,figure.referenceId,'figure-reference').sourceHash,scope:'SUPPLEMENTAL_BYTES_ONLY; no image inspection or scientific proof'}},differences,pending,suggestedParameters};
  });
  const dimension=key=>panels.some(p=>p[key].status==='FAIL')?'FAIL':panels.every(p=>p[key].status==='PASS')?'PASS':panels.some(p=>p[key].status==='UNRESOLVED')?'UNRESOLVED':'NOT_RUN';
  const scientific=dimension('scientific'),structural=recipe.panels.length>1?'UNRESOLVED':dimension('structural'),status=scientific==='PASS'&&structural==='PASS'?'VALIDATION_PASS':'VALIDATION_PARTIAL';
  const record=this.record(scope,'figure-validation',{schemaVersion:'figure-validation/1',figureId:figure.id,referenceId:figure.referenceId,recipeId:recipe.id,contractId:contract.id,buildId:build.id,attempt:figure.attempts,evidenceLevel:args.evidenceLevel,baselines:args.baselines??[],targets,panels,scientific:{status:scientific},structural:{status:structural,wholeFigureComposition:recipe.panels.length>1?'NOT_RUN':'SINGLE_PANEL'},visual:{status:'NOT_RUN'},visualInspection:'NOT_RUN',status,repairAvailable:figure.attempts<figure.maxAttempts&&panels.some(p=>Object.keys(p.suggestedParameters??{}).length),independentReview:'NOT_RUN'},[recipe.artifactId,contract.artifactId,build.artifactId,...targets.flatMap(t=>{const r=this.get(scope,t.revisionId,'plot-revision');return[r.resultArtifactId,r.figureArtifactId,r.codeArtifactId];}),...(args.baselines??[]).map(b=>b.resultArtifactId)]);
  store.update(figure.id,scope.project,{sequence:figure.sequence+1,validationId:record.id,status});return record;
 }
 repair(scope,{figureId,validationId,expectedSequence,panelId,parameters,scientificChange=false,reason}){
  const figure=this.get(scope,figureId,'figure-state');this.assertSequence(figure,expectedSequence);this.service.workflows.assertWritable(scope);if(['science-review','science-evidence'].includes(this.service.ctx.sessions.get(scope.session)?.header?.agentPreset))fail('SCIENCE_LEGACY_READ_ONLY_SCOPE');const v=this.get(scope,validationId,'figure-validation');
  if(v.figureId!==figure.id||figure.validationId!==v.id||!this.context(scope,figure.id).validationCurrent)fail('SCIENCE_FIGURE_REPAIR_REQUIRES_CURRENT_VALIDATION');
  if(figure.attempts>=figure.maxAttempts)fail('SCIENCE_FIGURE_REPAIR_LIMIT_REACHED');
  if(figure.repairIds.some(id=>this.get(scope,id,'figure-repair').validationId===v.id))fail('SCIENCE_FIGURE_VALIDATION_REPAIR_ALREADY_USED');
  const target=v.targets.find(t=>t.panelId===panelId);if(!target)fail('SCIENCE_FIGURE_REPAIR_TARGET_INVALID');const plot=this.service.plots.get(scope,target.plotId),panelCheck=v.panels.find(p=>p.panelId===panelId);
  const diff=parameterDiff(plot.schema,plot.pending,validateParameters(plot.schema,{...plot.pending,...parameters},readInput(this.service.store,scope,plot.inputId)));
  if(!diff.length)fail('SCIENCE_FIGURE_REPAIR_NO_CHANGE');
  const analysis=diff.some(d=>d.effect==='ANALYSIS');if(analysis&&!scientificChange)fail('SCIENCE_EXPLICIT_SCIENTIFIC_REPAIR_REQUIRED');
  if(!reason?.trim())fail('SCIENCE_FIGURE_REPAIR_REASON_REQUIRED');
  // Automatic repair is limited to the validation's explicit cosmetic mismatch suggestions.
  if(!scientificChange&&Object.entries(parameters).some(([k,value])=>JSON.stringify(panelCheck.suggestedParameters?.[k])!==JSON.stringify(value)))fail('SCIENCE_FIGURE_REPAIR_MUST_MATCH_VALIDATION');
  const recipe=this.get(scope,figure.recipeId,'figure-recipe');if(analysis&&recipe.reconstructionMode==='VISUAL_RECONSTRUCTION')fail('SCIENCE_FIGURE_VISUAL_CANNOT_REPAIR_SCIENCE');
  const draft=clean(recipe);draft.panels=draft.panels.map(p=>p.panelId!==panelId?p:{...p,parameterHints:[...(p.parameterHints??[]).filter(h=>!Object.hasOwn(parameters,h.key)),...Object.entries(parameters).map(([key,value])=>({key,value,basis:'USER',confidence:1,evidenceIds:[v.artifactId],uncertainty:''}))],encodings:Object.fromEntries(Object.entries(p.encodings).map(([key,m])=>[key,Object.hasOwn(parameters,key)&&['x','y','facet'].includes(key)?{...m,value:parameters[key],basis:'USER',confidence:1,evidenceIds:[v.artifactId],uncertainty:''}:m])),style:(p.style??[]).filter(h=>!Object.hasOwn(parameters,h.key))});validate(schemas['figure-recipe'],draft);
  const store=this.service.store,ir=this.record(scope,'figure-recipe',{...draft,backend:recipe.backend,recipeHash:payloadHash(draft),previous:recipe.id,revision:recipe.revision+1,interpretationSource:'VALIDATION_LINKED_BOUNDED_REPAIR'},[recipe.artifactId,v.artifactId]);
  const updated=this.service.plots.update(scope,{plotId:plot.id,expectedSequence:target.sequence,parameters});
  store.update(plot.id,scope.project,{figureRecipeId:ir.id});
  const repair=this.record(scope,'figure-repair',{schemaVersion:'figure-repair/1',figureId:figure.id,validationId:v.id,panelId,plotId:plot.id,previousRecipeId:recipe.id,recipeId:ir.id,previousRevisionId:target.revisionId,attempt:figure.attempts+1,parameters,diff,reason,scientificChange:analysis,status:updated.status,execution:'NOT_RUN',nextAction:analysis?'EXPLICIT_RECOMPUTE':'RENDER'},[v.artifactId,ir.artifactId]);
  store.update(figure.id,scope.project,{sequence:figure.sequence+1,recipeId:ir.id,attempts:figure.attempts+1,repairIds:[...figure.repairIds,repair.id],status:figure.attempts+1>=figure.maxAttempts?'REPAIR_LIMIT_REACHED':'REPAIR_AVAILABLE'});return repair;
 }
 digitize(scope,args){
  validate(schemas['figure-digitization'],args);const ref=this.get(scope,args.referenceId,'figure-reference');if(ref.image.format!=='PNG'||!ref.image.width)fail('SCIENCE_FIGURE_DIGITIZATION_RASTER_PNG_REQUIRED');
  const panel=ref.panelRegions?.find(p=>p.panelId===args.panelId);if(ref.panelRegions?.length&&!panel)fail('SCIENCE_FIGURE_DIGITIZATION_PANEL_INVALID');
  const c=args.calibration;for(const key of ['xPixels','yPixels','xValues','yValues'])if(c[key].length!==2||c[key][0]===c[key][1])fail('SCIENCE_FIGURE_CALIBRATION_INVALID');
  const bounds=panel?.region??{x:0,y:0,width:ref.image.width,height:ref.image.height},inside=(x,y)=>x>=bounds.x&&x<=bounds.x+bounds.width&&y>=bounds.y&&y<=bounds.y+bounds.height;
  if(!inside(c.xPixels[0],c.yPixels[0])||!inside(c.xPixels[1],c.yPixels[1])||args.points.some(p=>!inside(p.x,p.y)))fail('SCIENCE_FIGURE_PIXEL_OUTSIDE_PANEL');
  const axis=(pixel,axis)=>{const px=c[axis+'Pixels'],val=c[axis+'Values'],log=c[axis+'Scale']==='LOG10';if(log&&val.some(v=>v<=0))fail('SCIENCE_FIGURE_LOG_CALIBRATION_INVALID');const a=log?Math.log10(val[0]):val[0],b=log?Math.log10(val[1]):val[1],n=a+(pixel-px[0])*(b-a)/(px[1]-px[0]);return log?10**n:n;};
  const rows=args.points.map((p,i)=>{const x=axis(p.x,'x'),y=axis(p.y,'y'),u=args.pixelUncertainty;return {id:`digitized-${i}`,x,y,group:'APPROXIMATE_DIGITIZATION',xUncertainty:Math.max(Math.abs(axis(p.x-u,'x')-x),Math.abs(axis(p.x+u,'x')-x)),yUncertainty:Math.max(Math.abs(axis(p.y-u,'y')-y),Math.abs(axis(p.y+u,'y')-y))};});
  if(rows.some(r=>Object.values(r).some(v=>typeof v==='number'&&!Number.isFinite(v))))fail('SCIENCE_FIGURE_DIGITIZATION_NONFINITE');
  const data={rows,dataBasis:'APPROXIMATE_DIGITIZATION',sourceHash:ref.sourceHash,panelId:args.panelId,method:args.method,calibration:c,pixelCoordinates:args.points,confidence:args.confidence,pixelUncertainty:args.pixelUncertainty,note:args.note,measuredData:false};
  const artifact=this.service.store.artifact(scope,{name:`figures/${ref.id}/${args.panelId}/digitized.json`,mediaType:'application/json',bytes:Buffer.from(JSON.stringify(data)),inputs:[ref.sourceArtifactId],source:{kind:'figure-digitization',dataBasis:'APPROXIMATE_DIGITIZATION',referenceId:ref.id,sourceHash:ref.sourceHash,panelId:args.panelId}});
  return this.record(scope,'figure-digitization',{schemaVersion:'figure-digitization/1',referenceId:ref.id,sourceHash:ref.sourceHash,dataArtifactId:artifact.id,...args,status:'APPROXIMATE_DIGITIZATION',scientificValidation:'NOT_RUN'},[artifact.id,ref.artifactId]);
 }
 provenance(scope,spec){
  if(!spec.figureId)return null;const store=this.service.store,figure=this.get(scope,spec.figureId,'figure-state');
  const records=[figure,...['figure-reference','figure-recipe','figure-data-contract','figure-build','figure-source-attempt','figure-source-resolution','figure-validation','figure-repair','figure-digitization'].flatMap(kind=>store.all(scope.project,kind)),...(figure.workflowId?[this.service.workflows.get(scope,figure.workflowId),...['review-schedule','review','dependency-invalidation'].flatMap(kind=>store.all(scope.project,kind).filter(r=>r.workflowId===figure.workflowId))]:[])].filter(r=>r.session===scope.session&&(r.figureId===figure.id||r.id===figure.id||r.id===spec.figureRecipeId||r.id===figure.referenceId||r.referenceId===figure.referenceId||r.id===figure.workflowId||r.workflowId===figure.workflowId&&figure.workflowId));
  const artifactIds=unique(records.flatMap(r=>[r.artifactId,r.sourceArtifactId,r.dataArtifactId,...(r.baselines??[]).map(b=>b.resultArtifactId),...(r.panels??[]).map(p=>p.binding?.inputId)].filter(Boolean)));
  const visit=id=>{const a=store.get(id,scope.project,'artifact');for(const dep of a.inputs??[])if(!artifactIds.includes(dep)){artifactIds.push(dep);visit(dep);}};for(const id of [...artifactIds])visit(id);
  return {schemaVersion:'figure-provenance/1',figureId:figure.id,referenceId:figure.referenceId,recipeId:spec.figureRecipeId,contractId:spec.figureContractId,records,artifactIds,visualInspection:'NOT_RUN',scientificValidation:'NOT_IMPLIED',repairLimit:figure.maxAttempts};
 }
}
