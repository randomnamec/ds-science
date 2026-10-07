import { payloadHash } from './workflow.mjs';
import { fail,now } from './store.mjs';
export function reviewUsage(service,scope,excludeScheduleId){
 const all=['review-budget','review-schedule','review'].flatMap(kind=>service.store.all(scope.project,kind)),budgets=all.filter(r=>r.kind==='review-budget'&&r.session===scope.session&&r.attemptedAt);
 const schedules=all.filter(r=>r.kind==='review-schedule'&&r.session===scope.session&&r.attemptedAt&&r.id!==excludeScheduleId&&!budgets.some(b=>b.scheduleId===r.id));
 const reviews=all.filter(r=>r.kind==='review'&&r.session===scope.session&&!budgets.some(b=>b.reviewId===r.id||b.id===r.reviewBudgetId)&&!all.some(s=>s.kind==='review-schedule'&&s.reviewId===r.id));
 const fallbackTokens=(service.config.scienceEvidence?.maxReviewInputBytes??64000)+(service.config.scienceEvidence?.reviewMaxTokens??3000);
 return [...budgets,...schedules,...reviews.map(r=>({...r,reservedTokens:fallbackTokens}))];
}
export class ReviewBudget {
 constructor(service){this.service=service;this.active=new Set();}
 close(){for(const controller of this.active)controller.abort();}
 async invoke(scope,args,signal,perform,{scheduleId,workflowId}={}){
  const s=this.service,p=s.config.reviewPolicy,usage=reviewUsage(s,scope,scheduleId),reservedTokens=(s.config.scienceEvidence?.maxReviewInputBytes??64000)+(s.config.scienceEvidence?.reviewMaxTokens??3000);
  workflowId??=s.store.all(scope.project,'workflow').findLast(w=>w.session===scope.session)?.id??scope.session;
  const pinned=args.synthesisId?s.store.get(args.synthesisId,scope.project,'synthesis'):(args.artifactIds??[]).map(id=>s.store.get(id,scope.project,'artifact'));
  const deliveryHash=payloadHash(pinned),priorVersions=new Set(usage.filter(r=>r.workflowId===workflowId).map(r=>r.deliveryHash).filter(Boolean));
  if(usage.length>=p.maxCallsPerTask||usage.reduce((n,r)=>n+(r.reservedTokens??0),0)+reservedTokens>p.maxTokensPerTask)fail('SCIENCE_REVIEW_TASK_BUDGET_EXHAUSTED');
  if(!priorVersions.has(deliveryHash)&&priorVersions.size>=p.maxRoundsPerTask)fail('SCIENCE_REVIEW_TASK_ROUND_LIMIT');
  const record=s.store.create('review-budget',scope,{workflowId,scheduleId:scheduleId??null,deliveryHash,attemptedAt:now(),reservedTokens,status:'RUNNING',source:scheduleId?'AUTO_SCHEDULE':'EXPLICIT_REVIEW_TOOL',budgetScope:'ALL_SESSION_REVIEW_ENTRYPOINTS'});
  const controller=new AbortController(),abort=()=>controller.abort();signal?.addEventListener('abort',abort,{once:true});if(signal?.aborted)abort();this.active.add(controller);const timer=setTimeout(abort,p.maxRuntimeMs);
  try{if(controller.signal.aborted)fail('SCIENCE_REVIEW_CANCELLED');const result=await perform(scope,args,controller.signal,{reviewBudgetId:record.id});s.store.update(record.id,scope.project,{status:result.status,reviewId:result.id,ended:now(),usage:result.usage});return result;}
  catch(error){s.store.update(record.id,scope.project,{status:'FAILED',reason:String(error.message),ended:now()});throw error;}
  finally{this.active.delete(controller);clearTimeout(timer);signal?.removeEventListener('abort',abort);}
 }
}
