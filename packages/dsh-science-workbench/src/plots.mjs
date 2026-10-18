import { randomUUID } from 'node:crypto';
import { resolve,relative } from 'node:path';
import { readFileSync } from 'node:fs';
import { fail,now } from './store.mjs';
import { payloadHash } from './workflow.mjs';
import { parameterSchema,defaults,validateParameters,parameterDiff,plotTypes } from './plot-parameters.mjs';
import { resourcePath } from './executor.mjs';
import { ShinyService } from './shiny-service.mjs';
import { schemas,validate } from './contracts.mjs';

export class PlotManager {
 constructor(service){this.service=service;this.busy=new Map();this.shiny=new ShinyService(service);}
 get(scope,id,kind='plot-spec'){const r=this.service.store.get(id,scope.project,kind);if(r.session!==scope.session)fail('SCIENCE_PLOT_SESSION_MISMATCH');return r;}
 data(scope,inputId){const a=this.service.store.get(inputId,scope.project,'artifact');if(a.bytes>8*1024*1024)fail('SCIENCE_PLOT_INLINE_DATA_LIMIT_USE_FIXED_MANIFEST');return JSON.parse(this.service.store.readBlob(a.sha256));}
 register(scope,args){
  validate(schemas["plot-spec"],args);
  if(!['r','python'].includes(args.language)||!plotTypes.includes(args.type))fail('SCIENCE_PLOT_ADAPTER_UNSUPPORTED');
  const data=this.data(scope,args.inputId),schema=parameterSchema(args.type,data),parameters=validateParameters(schema,{...defaults(schema),...args.parameters},data);
  if(args.workflowId)this.service.workflows.get(scope,args.workflowId);
  const recipe=this.service.store.create('analysis-recipe',scope,{schemaVersion:'analysis-recipe/1',language:args.language,type:args.type,adapterVersion:'1',inputId:args.inputId,inputHash:this.service.store.get(args.inputId,scope.project,'artifact').sha256,codeHash:payloadHash(readFileSync(resourcePath(`renderers/${args.language==='r'?'r/recipe.R':'python/recipe.py'}`),'utf8')),graph:[['input','analyze'],['analyze','result'],['result','render'],['result','claims'],['claims','report'],['report','review']],invalidation:'FULL_RECIPE_RECOMPUTATION',seed:parameters.seed??null});
  return this.service.store.create('plot-spec',scope,{schemaVersion:'plot-spec/1',title:args.title??args.type,language:args.language,type:args.type,fixedInputKind:['umap','tsne'].includes(args.type)&&data.fixedEmbedding===true?'FIXED_EMBEDDING':args.type==='volcano'&&data.differential?'FIXED_DIFFERENTIAL_STATISTICS':null,recipeId:recipe.id,inputId:args.inputId,workflowId:args.workflowId??null,schema,parameters,pending:parameters,sequence:0,status:'REGISTERED',backendId:args.backendId??this.service.compute?.defaultBackend(scope)??'compute-backend-local',currentRevisionId:null,reviewStatus:'NOT_RUN',visualInspection:'NOT_RUN'});
 }
 context(scope,id){const spec=this.get(scope,id);return {...spec,revisions:this.service.store.all(scope.project,'plot-revision').filter(r=>r.plotId===spec.id).slice(-10).map(({schema,environment,...r})=>r),historyListing:'LATEST_10; complete revisions remain in the Store',workbench:`/science?session=${encodeURIComponent(scope.session)}#${spec.id}`,editor:`/science/plots/${encodeURIComponent(scope.session)}/`,parameterCoverage:{declared:spec.schema.parameters.filter(p=>p.editable!==false).length,controls:spec.schema.parameters.filter(p=>p.editable!==false).length,fixedMetadata:spec.schema.parameters.filter(p=>p.editable===false).length,unsupported:spec.schema.unsupported}};}
 update(scope,{plotId,parameters,expectedSequence}){
  const spec=this.get(scope,plotId);if(expectedSequence!==spec.sequence)fail('SCIENCE_PLOT_STALE_REVISION');
  if(this.busy.has(plotId))fail('SCIENCE_PLOT_BUSY_CANCEL_OR_WAIT');
  const next=validateParameters(spec.schema,{...spec.pending,...parameters},this.data(scope,spec.inputId));const diff=parameterDiff(spec.schema,spec.parameters,next),scientific=diff.some(d=>d.effect==='ANALYSIS');
  return this.service.store.update(spec.id,scope.project,{pending:next,sequence:spec.sequence+1,diff,status:scientific?'PENDING_ANALYSIS':'PENDING_RENDER',impact:{invalidated:scientific?['full analysis recipe','result','figure','dependent claims and report','review']:['figure'],cached:scientific?['fixed input']:['fixed input','analysis result'],automaticCompute:false}});
 }
 async submit(scope,args){
  const s=this.service,spec=this.get(scope,args.plotId);if(['science-review','science-evidence'].includes(s.ctx.sessions.get(scope.session)?.header?.agentPreset))fail('SCIENCE_LEGACY_READ_ONLY_SCOPE');if(args.expectedSequence!==spec.sequence)fail('SCIENCE_PLOT_STALE_REVISION');if(this.busy.has(spec.id))return this.get(scope,spec.id);
  s.workflows.assertWritable(scope,spec.workflowId);
  const data=this.data(scope,spec.inputId);validateParameters(spec.schema,spec.pending,data);
  const diff=parameterDiff(spec.schema,spec.parameters,spec.pending);const scientific=!spec.currentRevisionId||diff.some(x=>x.effect==='ANALYSIS');
  if(scientific&&args.action!=='RECOMPUTE')fail('SCIENCE_EXPLICIT_APPLY_AND_RECOMPUTE_REQUIRED');
  if(!s.compute)fail('SCIENCE_COMPUTE_SERVICE_REQUIRED');s.compute.requireOperation(scope,spec.backendId??'compute-backend-local','execute');
  const packages=this.dependencies(spec);const check=await s.compute.versionGate(scope,s.compute.backend(spec.backendId??'compute-backend-local'),{id:spec.id,version_task_id:spec.workflowId??spec.id,language:spec.language,code:'',packages,builtin:true},{check_id:args.checkId,workflow_id:spec.workflowId});
  if(check.status!=='READY'){s.store.update(spec.id,scope.project,{status:check.status,checkId:check.id});return {status:check.status,checkId:check.id,software:check.software};}
  // Recheck ownership-free dedicated executor immediately before dispatch; never resets a kernel.
  if(this.busy.has(spec.id))return this.get(scope,spec.id);if(this.get(scope,spec.id).sequence!==spec.sequence)fail('SCIENCE_PLOT_STALE_REVISION');
  s.store.authorize(scope,args.planId,{action:'run',resource:spec.language,inputs:[spec.inputId],outputs:[],timeoutMs:args.timeoutMs??300000});
  const run=s.store.create('run',scope,{language:spec.language,code:readFileSync(resourcePath(`renderers/${spec.language==='r'?'r/recipe.R':'python/recipe.py'}`),'utf8'),inputs:[spec.inputId],outputs:[],declaredOutputs:[],status:'QUEUED',plotId:spec.id,workflowId:spec.workflowId,sequence:spec.sequence,parameters:spec.pending,softwareCheckId:check.id,lockedEnvironment:check.lockedEnvironment,scientificRecompute:scientific,dependencyCapture:'FIXED_JSON_INPUT_AND_VERSIONED_ADAPTER',...(spec.figureId?{figureId:spec.figureId,figureRecipeId:spec.figureRecipeId,figureContractId:spec.figureContractId,referenceId:spec.referenceId,figurePanelId:spec.figurePanelId}:{})});
  const controller=new AbortController();this.busy.set(spec.id,{controller,runId:run.id});s.store.update(spec.id,scope.project,{status:'QUEUED',runId:run.id});
  let jobId;try{jobId=s.ctx.jobs.start({kind:'science-plot',label:`${spec.language} ${spec.type}`,owner:scope.session,outputLimitBytes:12000,run:job=>{
   const done=(async()=>{
    try{
     s.store.update(run.id,scope.project,{status:'RUNNING',started:now()});s.store.update(spec.id,scope.project,{status:'RUNNING'});
     const recheck=await s.compute.probeEnvironment(scope,spec.backendId??'compute-backend-local',spec.language,packages);if(recheck.fingerprint!==check.lockedEnvironment.fingerprint)fail('SCIENCE_PLOT_EXECUTOR_DRIFTED');
     const dir=resolve(scope.root,'.science-plots',randomUUID());const fs=s.ctx.fs;
     const write=async(name,text)=>{const target=await fs.resolve(resolve(dir,name),{cwd:scope.root});await fs.writeText(target,text);return resolve(dir,name);};
     const input=await write('input.json',JSON.stringify(data));let fixedResults;
     const previous=spec.currentRevisionId?this.get(scope,spec.currentRevisionId,'plot-revision'):null;
     if(!scientific&&previous){if(previous.environmentFingerprint!==check.lockedEnvironment.fingerprint)fail('SCIENCE_STYLE_REQUIRES_ORIGINAL_LOCKED_ENVIRONMENT');fixedResults=await write('fixed-results.json',s.store.readBlob(s.store.get(previous.resultArtifactId,scope.project,'artifact').sha256).toString());}
     const cacheKey=payloadHash({input:recipeHash(s,scope,spec),parameters:Object.fromEntries(spec.schema.parameters.filter(p=>p.effect==='ANALYSIS').map(p=>[p.key,spec.pending[p.key]])),environment:check.lockedEnvironment.fingerprint,adapter:'1'});
     const cached=scientific?s.store.all(scope.project,'analysis-result').find(r=>r.cacheKey===cacheKey&&r.session===scope.session):null;
     if(cached)fixedResults=await write('fixed-results.json',s.store.readBlob(s.store.get(cached.artifactId,scope.project,'artifact').sha256).toString());
     const request={input,directory:dir,type:spec.type,parameters:spec.pending,...fixedResults?{fixedResults}:{}};const requestPath=await write('request.json',JSON.stringify(request));
     const script=resourcePath(`renderers/${spec.language==='r'?'r/recipe.R':'python/recipe.py'}`);
     const result=await s.compute.executePlot(scope,{spec,data,fixedResults:fixedResults?await fs.readBytes(await fs.resolve(fixedResults,{cwd:scope.root})).then(b=>b.toString()):null,check,timeoutMs:args.timeoutMs??300000,analysisRuntimeMode:args.analysisRuntimeMode,analysisWallTimeSeconds:args.analysisWallTimeSeconds,signal:controller.signal,runId:run.id});
     if(!result.ok)fail('SCIENCE_PLOT_FAILED');controller.signal.throwIfAborted();
     const captured=(path,name,inputs)=>{const id=result.outputArtifacts?.[path];if(!id)fail('SCIENCE_PLOT_MANAGED_OUTPUT_EVIDENCE_REQUIRED');const a=s.store.get(id,scope.project,'artifact');return s.store.artifact(scope,{name,bytes:s.store.readBlob(a.sha256),mediaType:a.mediaType,runId:run.id,inputs,source:{...a.source,source_artifact_id:a.id,plot_id:spec.id}});};
     const resultArtifact=captured('results.json',`plots/${spec.id}/results.json`,[spec.inputId]);
     const figure=captured('figure.'+spec.pending.format,`plots/${spec.id}/figure.${spec.pending.format}`,[spec.inputId,resultArtifact.id]);
     const preview=result.previewPath&&result.previewPath!==result.figurePath?captured('preview.png',`plots/${spec.id}/preview.png`,[spec.inputId,resultArtifact.id]):figure;
     const codeArtifact=s.store.artifact(scope,{name:`plots/${spec.id}/recipe.${spec.language==='r'?'R':'py'}`,bytes:Buffer.from(run.code),mediaType:'text/plain',runId:run.id,inputs:[spec.inputId]});
     controller.signal.throwIfAborted();
     const analysis=scientific?s.store.create('analysis-result',scope,{schemaVersion:'analysis-result/1',recipeId:spec.recipeId,artifactId:resultArtifact.id,cacheKey,runId:run.id,source:cached?.id??null,method:result.scientificMethod,environment:check.lockedEnvironment}):s.store.get(previous.analysisResultId,scope.project,'analysis-result');
     const revision=s.store.create('plot-revision',scope,{schemaVersion:'plot-revision/1',plotId:spec.id,revision:(previous?.revision??0)+1,previous:previous?.id??null,sequence:spec.sequence,parameters:spec.pending,schema:spec.schema,inputId:spec.inputId,resultArtifactId:resultArtifact.id,analysisResultId:analysis.id,figureArtifactId:figure.id,previewArtifactId:preview.id,codeArtifactId:codeArtifact.id,runId:run.id,environmentFingerprint:check.lockedEnvironment.fingerprint,environment:check.lockedEnvironment,scientificRecompute:scientific,cacheHit:Boolean(cached),...(spec.figureId?{figureId:spec.figureId,figureRecipeId:spec.figureRecipeId,figureContractId:spec.figureContractId,figureProvenance:this.service.figures.provenance(scope,spec)}:{}),numericalTolerance:{rtol:1e-7,atol:1e-9},visualInspection:'NOT_RUN'});
     const current=this.get(scope,spec.id);if(current.sequence!==spec.sequence)fail('SCIENCE_PLOT_LATE_RESULT_RECORDED_NOT_SELECTED');
     s.store.update(spec.id,scope.project,{status:'COMPLETED',parameters:spec.pending,pending:spec.pending,currentRevisionId:revision.id,reviewStatus:scientific?'PENDING':spec.reviewStatus,visualInspection:'NOT_RUN'});
     if(scientific)s.workflows.invalidate(scope,spec.workflowId,analysis.id);
     s.store.update(run.id,scope.project,{status:'COMPLETED',outputs:[resultArtifact.id,figure.id,codeArtifact.id],environment:check.lockedEnvironment,result:result,ended:now()});job.append('Figure and scientific result saved as immutable versions.');
     return {status:'completed',result:JSON.stringify({revisionId:revision.id,figureArtifactId:figure.id})};
    }catch(error){const status=controller.signal.aborted?(s.store.get(run.id,scope.project,'run').computeJobIds??[]).every(id=>s.compute.getJob(scope,id).termination_confirmed)?'CANCELLED':'CANCEL_REQUESTED':'FAILED';s.store.update(run.id,scope.project,{status,error:String(error.message),ended:now()});s.store.update(spec.id,scope.project,{status,error:String(error.message),lastSuccessfulRevision:spec.currentRevisionId});return {status:status==='CANCELLED'?'killed':'failed',detail:String(error.message).slice(0,200)};}
    finally{this.busy.delete(spec.id);}
   })();s.tasks.add(done);done.finally(()=>s.tasks.delete(done));return {done,cancel:()=>controller.abort()};
  }});
  }catch(error){this.busy.delete(spec.id);s.store.update(run.id,scope.project,{status:'FAILED',error:String(error.message)});s.store.update(spec.id,scope.project,{status:'FAILED',error:String(error.message)});throw error;}
  s.store.update(run.id,scope.project,{jobId});return {id:run.id,status:'QUEUED',jobId,plotId:spec.id};
 }
 dependencies(spec){if(spec.language==='python')return ['numpy','scipy','matplotlib','sklearn',...['umap','cluster'].includes(spec.type)&&spec.fixedInputKind!=='FIXED_EMBEDDING'?['umap']:[],...spec.type==='cluster'?['networkx']:[]];return ['jsonlite','ggplot2',...['umap','cluster'].includes(spec.type)&&spec.fixedInputKind!=='FIXED_EMBEDDING'?['uwot']:[],...spec.type==='tsne'&&spec.fixedInputKind!=='FIXED_EMBEDDING'?['Rtsne']:[],...spec.type==='cluster'?['igraph']:[],...['km','forest'].includes(spec.type)?['survival']:[]];}
 export(scope,{plotId,revisionId}){
  const spec=this.get(scope,plotId),revision=this.get(scope,revisionId??spec.currentRevisionId,'plot-revision');if(revision.plotId!==spec.id)fail('SCIENCE_PLOT_REVISION_MISMATCH');
  const figureAudit=spec.figureId?this.service.figures.provenance(scope,{...spec,figureRecipeId:revision.figureRecipeId??spec.figureRecipeId}):null;
  const analysisResult=this.get(scope,revision.analysisResultId,'analysis-result'),analysisLineage=[];let current=analysisResult;
  while(current){if(analysisLineage.some(a=>a.id===current.id)||analysisLineage.length>=64)fail('SCIENCE_ANALYSIS_LINEAGE_INVALID');analysisLineage.push(current);current=current.source?this.get(scope,current.source,'analysis-result'):null;}
  const runs=[...new Set([revision.runId,...analysisLineage.map(a=>a.runId)])].map(id=>this.get(scope,id,'run'));
  const computeEvidence=this.service.compute.evidenceSnapshot(scope,runs.flatMap(r=>r.computeJobIds??[]));
  const artifacts=[...new Set([spec.inputId,revision.resultArtifactId,revision.figureArtifactId,revision.codeArtifactId,...analysisLineage.map(a=>a.artifactId),...runs.flatMap(r=>r.outputs??[]),...computeEvidence.records.flatMap(r=>[...r.plan.spec.input_ids,...r.job.outputs]),...(revision.figureProvenance?.artifactIds??[]),...(figureAudit?.artifactIds??[])])].map(id=>this.service.store.get(id,scope.project,'artifact'));
  return {format:'science-plot-reproduction/1',spec,revision,run:this.get(scope,revision.runId,'run'),analysisRecipe:this.get(scope,spec.recipeId,'analysis-recipe'),analysisResult,analysisLineage,runs,computeEvidence,legacyExecutionEvidence:runs.filter(r=>!r.computeJobIds?.length).map(r=>({runId:r.id,status:'NOT_AVAILABLE_IN_LEGACY_RECORD'})),...(figureAudit?{figureProvenance:revision.figureProvenance,figureAudit}:{}),artifacts,blobs:artifacts.map(a=>({sha256:a.sha256,base64:this.service.store.readBlob(a.sha256).toString('base64')})),README:'Use science-workbench plot-replay BUNDLE NEW_DIRECTORY --execute --python EXECUTABLE or --r EXECUTABLE. Compare numerical results separately from image bytes. Compute snapshots contain the analysis lineage, plans, observations, bounded captured logs and remote references; credentials are excluded. No source data is recovered from pixels.',scientificValidation:'NOT_IMPLIED'};
 }
 cancel(scope,id){this.get(scope,id);this.busy.get(id)?.controller.abort();return {status:this.busy.has(id)?'CANCEL_REQUESTED':'IDLE'};}
 async close(){for(const b of this.busy.values())b.controller.abort();await this.shiny.close();}
}
function recipeHash(s,scope,spec){const r=s.store.get(spec.recipeId,scope.project,'analysis-recipe');return {inputHash:r.inputHash,codeHash:r.codeHash,type:spec.type};}
