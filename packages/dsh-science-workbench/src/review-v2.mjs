import { independentReviewGuidance } from './prompts/unified-workbench.mjs';
import { assemblePrompt } from './runtime/prompt.mjs';
import { fail, bounded } from './store.mjs';
import { schemas, validate, evidenceDefaults } from './contracts.mjs';
import { scientificReview } from './prompts/scientific-review.mjs';
import { verifySynthesis, synthesisState } from './synthesis.mjs';
import { splitPair } from './evidence.mjs';
export const positiveByType={FACT:'SUPPORTED',INFERENCE:'REASONABLE_INFERENCE',HYPOTHESIS:'LABELLED_HYPOTHESIS',SEARCH_GAP:'BOUNDED_SEARCH_SUPPORTED'};
export function buildReviewPacket(store,scope,synthesisId,config=evidenceDefaults,reviewScope='CENTRAL_CLAIMS') {
  const s=verifySynthesis(store,scope,synthesisId);if(!['CENTRAL_CLAIMS','ALL_REGISTERED_CLAIMS'].includes(reviewScope))fail('SCIENCE_REVIEW_SCOPE_INVALID');
  const report=store.readBlob(s.reportSha256).toString('utf8');
  const all=s.claimIds.map(id=>store.get(id,scope.project,'claim'));
  const previous=store.all(scope.project,'review').filter(r=>r.synthesisId===s.id&&r.status==='COMPLETED');
  const assessed=new Set(previous.flatMap(r=>r.claimAssessments??[]).map(r=>r.claimId));
  const candidates=all.filter(c=>(reviewScope==='ALL_REGISTERED_CLAIMS'||c.importance==='CENTRAL')&&!assessed.has(c.id));
  const packet={schemaVersion:'science-review-v2',synthesisId:s.id,reportArtifactId:s.reportArtifactId,reportSha256:s.reportSha256,manifestArtifactId:s.manifestArtifactId,manifestSha256:s.manifestSha256,claims:[],spans:[],sources:[],premises:[],gaps:[],searchLogs:[],proposedRepairs:[],report:{text:'',start:0,end:0,totalUnits:report.length,offsetUnit:'UTF16_CODE_UNIT'},missing:[],reviewScope};
  const bytes=v=>Buffer.byteLength(JSON.stringify(v));
  // Input also includes system/schema. Leave explicit overhead for their bytes.
  const budget=config.maxReviewInputBytes-Buffer.byteLength(scientificReview+independentReviewGuidance)-bytes(schemas['review-v2'])-2000;
  if(budget<2000)fail('SCIENCE_REVIEW_INPUT_BUDGET_TOO_SMALL');
  const room=Math.min(report.length,Math.floor(budget/6));let end=room;if(splitPair(report,end))end--;
  packet.report={...packet.report,text:report.slice(0,end),end};if(end<report.length)packet.missing.push({type:'BODY_RANGE',start:end,end:report.length});
  const maxClaims=Math.min(config.maxReviewClaimsPerCall,Math.max(1,Math.floor(config.reviewMaxTokens/250)));
  for(const c of candidates.slice(0,maxClaims)) {
    const prior=structuredClone(packet);packet.claims.push(c);
    const gaps=s.dependencies.filter(d=>d.kind==='search-gap').map(d=>store.get(d.id,scope.project,'search-gap')).filter(g=>g.claimId===c.id);
    const related=new Map([[c.id,c]]);
    const addPremise=id=>{if(related.has(id))return;const p=store.get(id,scope.project,'claim');related.set(id,p);if(!packet.premises.some(x=>x.id===id))packet.premises.push(p);for(const next of p.premiseClaimIds??[])addPremise(next);};
    for(const id of c.premiseClaimIds??[])addPremise(id);
    for(const g of gaps){packet.gaps.push(g);for(const id of g.searchLogIds)if(!packet.searchLogs.some(l=>l.id===id))packet.searchLogs.push(store.get(id,scope.project,'search-log'));for(const id of g.priorArtClaimIds)addPremise(id);}
    for(const l of [...related.values()].flatMap(p=>p.evidenceLinks)) {
      if(packet.spans.some(p=>p.id===l.spanId))continue;
      const span=store.get(l.spanId,scope.project,'evidence-span'),source=store.get(span.sourceId,scope.project,'source');
      const a=store.get(span.textArtifactId,scope.project,'artifact'),text=store.readBlob(a.sha256).toString('utf8');
      if(a.sha256!==span.sha256||text.slice(span.start,span.end)!==span.quote)fail('SCIENCE_REVIEW_SPAN_BINDING_INVALID');
      let start=Math.max(0,span.start-500),end=Math.min(text.length,span.end+500);if(splitPair(text,start))start--;if(splitPair(text,end))end++;
      const entry={...span,context:text.slice(start,end),contextRange:{start,end,unit:'UTF16_CODE_UNIT'}};
      packet.spans.push(entry);if(!packet.sources.some(p=>p.id===source.id))packet.sources.push(source);
      if(bytes(packet)>budget){packet.spans.pop();packet.sources=packet.sources.filter(p=>packet.spans.some(sp=>sp.sourceId===p.id));packet.missing.push({type:'SPAN',claimId:c.id,spanId:l.spanId,reason:'INPUT_BUDGET'});}
    }
    if(bytes(packet)>budget){Object.assign(packet,prior);packet.missing.push({type:'CLAIM',claimId:c.id,reason:'INPUT_BUDGET'});break;}
  }
  for(const id of s.repairFindingIds??[]) {
    const f=store.get(id,scope.project,'finding');if(f.status!=='CLAIMED_FIXED'||f.repairArtifactId!==s.reportArtifactId)continue;
    packet.proposedRepairs.push(f);if(bytes(packet)>budget){packet.proposedRepairs.pop();packet.missing.push({type:'REPAIR',findingId:id});}
  }
  if(!packet.claims.length&&candidates.length)fail('SCIENCE_REVIEW_NO_CLAIM_FITS_BUDGET');
  packet.packetComplete=packet.claims.length===candidates.length&&!packet.missing.length&&reviewScope==='ALL_REGISTERED_CLAIMS';
  packet.bodyScanCoverage=end===report.length?'COMPLETE':'PARTIAL';
  if(bytes(packet)>budget)fail('SCIENCE_REVIEW_INPUT_LIMIT');
  return packet;
}
export function validatePacketCoverage(value,packet) {
  validate(schemas['review-v2'],value);
  const claims=new Map(packet.claims.map(c=>[c.id,c])),seen=new Set();const spans=new Set(packet.spans.map(s=>s.id));
  const artifacts=new Set([packet.reportArtifactId,packet.manifestArtifactId,...packet.spans.map(s=>s.textArtifactId),...packet.sources.flatMap(s=>[s.rawArtifactId,s.normalizedTextArtifactId])]);
  for(const row of value.claimAssessments) {
    const c=claims.get(row.claimId);if(!c||seen.has(c.id))fail('SCIENCE_REVIEW_CLAIM_ID_INVALID');seen.add(c.id);
    if(row.evidenceSpanIds.some(id=>!spans.has(id)))fail('SCIENCE_REVIEW_SPAN_NOT_DELIVERED');
    const positive=row.assessment===positiveByType[c.claimType];
    if(Object.values(positiveByType).includes(row.assessment)&&!positive)fail('SCIENCE_REVIEW_CLAIM_TYPE_MISMATCH');
    if(positive&&(!row.reason.trim()||packet.missing.some(m=>m.claimId===c.id)))fail('SCIENCE_REVIEW_UNSUPPORTED_ASSESSMENT');
    const supportClaims=[c,...packet.premises.filter(p=>(c.premiseClaimIds??[]).includes(p.id))];
    if(positive&&['FACT','INFERENCE'].includes(c.claimType)&&!row.evidenceSpanIds.some(id=>supportClaims.some(p=>p.evidenceLinks.some(l=>l.spanId===id&&(c.claimType==='INFERENCE'||l.relation==='SUPPORTS')))))fail('SCIENCE_REVIEW_SUPPORT_REQUIRED');
    if(positive&&c.claimType==='HYPOTHESIS'&&!/hypothes|假说|假设|可能|propos|might|may/i.test(c.text))fail('SCIENCE_REVIEW_HYPOTHESIS_LABEL_REQUIRED');
    if(positive&&c.claimType==='SEARCH_GAP'&&(!packet.gaps.some(g=>g.claimId===c.id)||!packet.searchLogs.length))fail('SCIENCE_REVIEW_GAP_BOUNDARY_REQUIRED');
    if(value.verdict==='PASS'&&!positive)fail('SCIENCE_REVIEW_UNSUPPORTED_PASS');
  }
  if(seen.size!==claims.size)fail('SCIENCE_REVIEW_COVERAGE_INCOMPLETE');
  for(const u of value.unregisteredClaims)if(u.start<packet.report.start||u.end>packet.report.end||u.start>=u.end||packet.report.text.slice(u.start-packet.report.start,u.end-packet.report.start)!==u.quote)fail('SCIENCE_REVIEW_BODY_ANCHOR_INVALID');
  for(const f of value.findings)if(!f.evidenceIds.length||f.evidenceIds.some(id=>!artifacts.has(id))||f.evidenceSpanIds.some(id=>!spans.has(id))||f.claimIds.some(id=>!claims.has(id)))fail('SCIENCE_REVIEW_FINDING_EVIDENCE_INVALID');
  if(value.resolvedFindingIds.some(id=>!packet.proposedRepairs.some(f=>f.id===id&&f.claimIds?.length&&f.claimIds.every(old=>packet.claims.some(c=>c.supersedes===old&&value.claimAssessments.some(a=>a.claimId===c.id&&a.assessment===positiveByType[c.claimType]))))))fail('SCIENCE_REVIEW_RESOLUTION_INVALID');
  if(value.verdict==='PASS'&&(value.unregisteredClaims.length||value.findings.length))fail('SCIENCE_REVIEW_INCONSISTENT');
  return value;
}
export async function reviewV2(ctx,store,scope,config,args,signal,prepareOnly=false) {
  if(config.reviewerEnabled!==true)fail('SCIENCE_REVIEWER_DISABLED_CONFIGURE_NATIVE_PROVIDER');
  const c=config.scienceEvidence??evidenceDefaults;if(!c.enabled)fail('SCIENCE_EVIDENCE_DISABLED');
  const previous=store.all(scope.project,'review').filter(r=>r.synthesisId===args.synthesisId);
  if(previous.length>=c.maxReviewCallsPerReportVersion)fail('SCIENCE_REVIEW_CALL_LIMIT_DELIVER_PARTIAL');
  const packet=buildReviewPacket(store,scope,args.synthesisId,c,args.reviewScope);
    const userInput=JSON.stringify({packet,outputSchema:schemas['review-v2'],question:bounded(args.question??'Check scoped support and reverse-scan supplied body.',8000)});
    if(Buffer.byteLength(userInput)+Buffer.byteLength(scientificReview+independentReviewGuidance)>c.maxReviewInputBytes)fail('SCIENCE_REVIEW_INPUT_LIMIT');
  if(prepareOnly)return {system:scientificReview+'\n'+independentReviewGuidance,user:userInput};
    config.authorizeReviewPayload?.({system:scientificReview+'\n'+independentReviewGuidance,user:userInput});
  const record=store.create('review',scope,{reviewBudgetId:args.reviewBudgetId??null,schemaVersion:'science-review-v2',mode:'LITERATURE_V2',status:'RUNNING',synthesisId:packet.synthesisId,artifactIds:[packet.reportArtifactId,packet.manifestArtifactId],reportSha256:packet.reportSha256,manifestSha256:packet.manifestSha256,provider:config.reviewerProvider,model:config.reviewerModel,modelVersion:'PROVIDER_REPORTED_ONLY',actualRequestOrdinal:previous.length+1,packet,independence:'SEPARATE_CONTEXT_NO_AUTHOR_HISTORY_NO_TOOLS',verdict:'INCONCLUSIVE'});
  let text='',finish,usage;
  try {
    for await(const chunk of ctx.llm.stream(assemblePrompt({provider:config.reviewerProvider,model:config.reviewerModel,sessionId:scope.session,systemBlocks:[scientificReview,independentReviewGuidance],messages:[{role:'user',content:[{type:'text',text:userInput}]}],tools:[],maxTokens:c.reviewMaxTokens,...(config.reviewerReasoningEffort?{reasoningEffort:config.reviewerReasoningEffort}:{}),signal}))) {
      if(chunk.type==='text-delta'){text+=chunk.text;if(Buffer.byteLength(text)>64000)fail('SCIENCE_REVIEW_OUTPUT_LIMIT');}
      if(chunk.type==='finish')finish=chunk.reason;
      if(chunk.type==='usage')usage=chunk;
      if(chunk.type.startsWith('tool-call'))fail('SCIENCE_REVIEW_TOOL_CALL_DENIED');
    }
    if(finish?.kind!=='stop')fail('SCIENCE_REVIEW_INCOMPLETE');
    const parsed=validatePacketCoverage(JSON.parse(text),packet);
    const findings=parsed.findings.map(f=>store.create('finding',scope,{...f,reviewId:record.id,synthesisId:packet.synthesisId,reportSha256:packet.reportSha256,status:'OPEN'}));
    const result=store.update(record.id,scope.project,{...parsed,status:'COMPLETED',findings:findings.map(f=>f.id),usage:usage??null,finish,bodyScanCoverage:packet.bodyScanCoverage,packetComplete:packet.packetComplete});
    if(parsed.verdict==='PASS')for(const id of parsed.resolvedFindingIds)store.update(id,scope.project,{status:'RESOLVED',verifiedBy:record.id},'reviewer');
    return {...result,reviewId:result.id,scopeCoverage:synthesisState(store,scope,store.get(packet.synthesisId,scope.project,'synthesis')).scopeCoverage};
  }catch(error){store.update(record.id,scope.project,{status:'FAILED',error:String(error.code??error.message).slice(0,2000),rawOutput:text,usage:usage??null,finish,verdict:'INCONCLUSIVE'});throw error;}
}
