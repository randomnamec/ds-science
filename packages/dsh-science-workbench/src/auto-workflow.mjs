import { routeTask,payloadHash,taskTypes } from './workflow.mjs';
import { schemas,validate } from './contracts.mjs';
import { fail,bounded } from './store.mjs';
const composition={
 FIGURE_RECONSTRUCTION:['inspect-reference','decompose','interpret','resolve-data','data-contract','build-recipe','version-check','compute','validate','repair','deliver','review'],
 QUICK_FACT:['answer'],LITERATURE_REVIEW:['retrieve','scope-evidence','synthesize','review'],TARGET_DOSSIER:['retrieve','scope-evidence','prior-art','synthesize','review'],SYSTEMATIC_REVIEW:['design','retrieve','screen','synthesize','review'],DATA_ANALYSIS:['design','quality','version-check','compute','plot','interpret','review'],PIPELINE_RUN:['design','version-check','freeze','compute','quality','interpret','review'],PLOT_EDIT:['plot'],METHOD_REVIEW:['inspect','annotate'],MIXED_RESEARCH:['design','retrieve','version-check','compute','plot','scope-evidence','synthesize','review']};
export class AutoWorkflow {
 constructor(service){this.service=service;}
 register(scope,args){
  validate(schemas.workflow,args);
  if(args.workflowId){const previous=this.get(scope,args.workflowId);args={fixedInputs:previous.fixedInputs,checks:previous.checks,deliverables:previous.deliverables,stopConditions:previous.stopConditions,maxRuntimeMs:previous.resourceBounds.maxRuntimeMs,remote:previous.resourceBounds.remote,paid:previous.resourceBounds.paid,...args};}
  const type={NARRATIVE_REVIEW:'LITERATURE_REVIEW',ANALYSIS_OR_OTHER:'DATA_ANALYSIS'}[args.taskType]??args.taskType??'DATA_ANALYSIS';
  if(!taskTypes.includes(type))fail('SCIENCE_TASK_TYPE_INVALID');
  const route=routeTask({...args,taskType:type,stages:args.stages??composition[type].length});
  const stages=composition[type];const scientific=Boolean(args.scientificChange);
  const capabilities=[...new Set(stages.map(s=>['retrieve','screen','scope-evidence','prior-art','synthesize','resolve-data'].includes(s)?'EVIDENCE':['version-check','freeze','compute','quality'].includes(s)?'COMPUTATION':['plot','inspect-reference','decompose','interpret','build-recipe','render'].includes(s)?'VISUALIZATION':['review','inspect','annotate','validate','repair'].includes(s)?'REVIEW':'DESIGN'))];
  for(const id of args.fixedInputs??[])this.service.store.get(id,scope.project,'artifact');
  const data={schemaVersion:'workflow/1',goal:bounded(args.question,4000),deliverables:args.deliverables??[],taskType:type,capabilities,stages:stages.map(s=>({name:s,status:'PENDING'})),fixedInputs:args.fixedInputs??[],checks:args.checks??[],stopConditions:args.stopConditions??'Stop on invalid inputs, unresolved scientific decisions or exhausted resources.',resourceBounds:{maxRuntimeMs:args.maxRuntimeMs??120000,remote:Boolean(args.remote),paid:Boolean(args.paid)},readOnly:type==='METHOD_REVIEW',reviewRequired:stages.includes('review')||scientific,status:'ACTIVE',route,revision:1,reviewCalls:0,reviewRounds:0};
  if(args.workflowId){const old=this.get(scope,args.workflowId);return this.service.store.update(old.id,scope.project,{...data,revision:old.revision+1,readOnly:old.readOnly||data.readOnly,reviewCalls:old.reviewCalls,reviewRounds:old.reviewRounds,changeReason:bounded(args.changeReason??'User requirement refined',2000)});}
  return this.service.store.create('workflow',scope,{...data,contractHash:payloadHash(data)});
 }
 assertWritable(scope,id){const current=this.service.store.all(scope.project,'workflow').findLast(w=>w.session===scope.session);if(current?.readOnly||(id&&this.get(scope,id).readOnly))fail('SCIENCE_READ_ONLY_WORKFLOW');}
 get(scope,id){const r=this.service.store.get(id,scope.project,'workflow');if(r.session!==scope.session)fail('SCIENCE_WORKFLOW_SESSION_MISMATCH');return r;}
 async complete(scope,args,signal){
  const workflow=this.get(scope,args.workflowId);if(workflow.currentResultId){const current=this.service.store.get(workflow.currentResultId,scope.project,'analysis-result');if(args.synthesisId){const synthesis=this.service.store.get(args.synthesisId,scope.project,'synthesis');if(args.synthesisId===workflow.delivery?.synthesisId||!synthesis.dependencies.some(d=>d.id===current.artifactId))fail('SCIENCE_NEW_SCIENTIFIC_RESULT_REQUIRES_NEW_LINKED_REPORT');}else if(!args.artifactIds?.includes(current.artifactId))fail('SCIENCE_CURRENT_RESULT_MUST_BE_IN_DELIVERY');}
  const schedule=await this.service.autoReview.schedule(scope,workflow,args,signal);
  for(const plot of this.service.store.all(scope.project,'plot-spec').filter(p=>p.workflowId===workflow.id&&p.session===scope.session)){const revision=plot.currentRevisionId?this.service.store.get(plot.currentRevisionId,scope.project,'plot-revision'):null;if(revision&&(args.artifactIds??[]).includes(revision.resultArtifactId))this.service.store.update(plot.id,scope.project,{reviewStatus:schedule.status,reviewScheduleId:schedule.id});}
  return this.service.store.update(workflow.id,scope.project,{status:'DELIVERED',delivery:args,scheduleId:schedule.id,reviewStatus:schedule.status});
 }
 invalidate(scope,workflowId,resultId){if(!workflowId)return;const w=this.get(scope,workflowId);this.service.store.create('dependency-invalidation',scope,{workflowId,resultId,previousDelivery:w.delivery??null,reason:'SCIENTIFIC_PARAMETERS_CHANGED',status:'CLAIMS_AND_REPORT_NEED_REVISION'});this.service.store.update(w.id,scope.project,{status:'NEEDS_INTERPRETATION',reviewRequired:true,reviewStatus:'PENDING',currentResultId:resultId});}
}
