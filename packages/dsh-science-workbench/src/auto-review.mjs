import { reviewUsage } from './review-budget.mjs';
import { payloadHash } from './workflow.mjs';
import { fail,now } from './store.mjs';
export function reviewPolicy(value={},legacy){
 const p={mode:legacy===false?'DISABLED':'FULL_DELIVERABLES',maxRoundsPerTask:2,maxCallsPerTask:4,maxTokensPerTask:134000,maxRuntimeMs:180000,allowAutomaticRevision:false,...value};
 if(!['DISABLED','FULL_DELIVERABLES'].includes(p.mode))fail('SCIENCE_REVIEW_POLICY_INVALID');
 for(const [key,max] of Object.entries({maxRoundsPerTask:2,maxCallsPerTask:8,maxTokensPerTask:262144,maxRuntimeMs:600000}))if(!Number.isSafeInteger(p[key])||p[key]<1||p[key]>max)fail('SCIENCE_REVIEW_POLICY_INVALID:'+key);
 if(p.allowAutomaticRevision!==false)fail('SCIENCE_AUTOMATIC_AUTHOR_REVISION_UNSUPPORTED');return p;
}
export class AutoReview {
 constructor(service){this.service=service;}
 async schedule(scope,workflow,{synthesisId,artifactIds,question,round=1},signal){
  const s=this.service,policy=s.config.reviewPolicy;const pinned=synthesisId?s.store.get(synthesisId,scope.project,'synthesis'):(artifactIds??[]).map(id=>s.store.get(id,scope.project,'artifact'));
  const hash=payloadHash(pinned);const key=payloadHash({workflowId:workflow.id,hash,mode:synthesisId?'LITERATURE_V2':'METHOD_V1',coverage:'ALL_REGISTERED_CLAIMS'});
  const existing=s.store.all(scope.project,'review-schedule').find(x=>x.key===key);if(existing)return existing;
  const schedule=s.store.create('review-schedule',scope,{workflowId:workflow.id,key,deliveryHash:hash,synthesisId:synthesisId??null,artifactIds:artifactIds??[],round,status:'QUEUED',visualInspection:'NOT_RUN',experimentalValidation:'NOT_RUN'});
  const skip=reason=>s.store.update(schedule.id,scope.project,{status:'NOT_RUN',reason});
  if(!workflow.reviewRequired)return skip('PROPORTIONAL_TASK_NO_FULL_REVIEW');
  if(policy.mode==='DISABLED'||!s.config.reviewerEnabled)return skip('EXPLICIT_CONFIGURATION_DISABLED');
  if(!synthesisId&&!artifactIds?.length)return skip('NO_PINNED_DELIVERY');
  if(round>policy.maxRoundsPerTask)return skip('TASK_ROUND_LIMIT');
  const attempted=reviewUsage(s,scope);const tokens=attempted.reduce((n,r)=>n+(r.reservedTokens??0),0);const reservedTokens=(s.config.scienceEvidence?.maxReviewInputBytes??64000)+(s.config.scienceEvidence?.reviewMaxTokens??3000);
  const priorVersions=new Set(attempted.filter(r=>r.workflowId===workflow.id).map(r=>r.deliveryHash));if(!priorVersions.has(hash)&&priorVersions.size>=policy.maxRoundsPerTask)return skip('TASK_ROUND_LIMIT');
  // Reserve the worst allowed call before invoking; failed attempts also consume budget.
  if(attempted.length>=policy.maxCallsPerTask||tokens+reservedTokens>policy.maxTokensPerTask)return skip('TASK_BUDGET_EXHAUSTED');
  if(s.ctx.llm.listProviders&&!s.ctx.llm.listProviders().some(p=>p.id===s.config.reviewerProvider))return skip('NATIVE_PROVIDER_UNAVAILABLE');
  s.store.update(schedule.id,scope.project,{status:'RUNNING',attemptedAt:now(),reservedTokens});s.store.update(workflow.id,scope.project,{reviewCalls:attempted.filter(r=>r.workflowId===workflow.id).length+1,reviewRounds:new Set([...priorVersions,hash]).size});
  const controller=new AbortController();const abort=()=>controller.abort();signal?.addEventListener('abort',abort,{once:true});const timer=setTimeout(abort,policy.maxRuntimeMs);
  try{
   const result=await s.review(scope,{...(synthesisId?{synthesisId,reviewScope:'ALL_REGISTERED_CLAIMS'}:{artifactIds}),question},controller.signal,{scheduleId:schedule.id,workflowId:workflow.id});
   const status=result.status!=='COMPLETED'?'FAILED':result.packetComplete===false?'PARTIALLY_REVIEWED':result.verdict==='INCONCLUSIVE'?'INCONCLUSIVE':'COMPLETED';
   return s.store.update(schedule.id,scope.project,{status,reviewId:result.id,verdict:result.verdict,coverage:result.scopeCoverage??result.coverage??'SUPPLIED_ARTIFACT_PREVIEWS_ONLY',usage:result.usage,ended:now()});
  }catch(error){return s.store.update(schedule.id,scope.project,{status:'FAILED',reason:String(error.message).slice(0,2000),ended:now()});}
  finally{clearTimeout(timer);signal?.removeEventListener('abort',abort);}
 }
}
