import { fail, bounded, hash } from './store.mjs';
import { schemas,validate,evidenceDefaults } from './contracts.mjs';
export function claimRegister(store,scope,args) {
  validate(schemas.claim,args);bounded(args.text,8000);if(!args.text.trim())fail('SCIENCE_CLAIM_TEXT_REQUIRED');
  const links=args.evidenceLinks.map(l=>({...l,spanId:store.get(l.spanId,scope.project,'evidence-span').id}));
  const premises=(args.premiseClaimIds??[]).map(id=>store.get(id,scope.project,'claim').id);
  if(args.claimType==='FACT'&&!links.some(l=>l.relation==='SUPPORTS'))fail('SCIENCE_FACT_SUPPORT_REQUIRED:evidenceLinks; register an exact source span first');
  if(args.claimType==='INFERENCE'&&!premises.length)fail('SCIENCE_INFERENCE_PREMISE_REQUIRED:premiseClaimIds; use existing claim IDs');
  if(args.scope.perturbationType==='SINGLE_KO'&&args.scope.entitiesActuallyPerturbed.length!==1)fail('SCIENCE_SINGLE_KO_SCOPE_INVALID');
  if(args.scope.perturbationType==='COMBINED_KO'&&args.scope.entitiesActuallyPerturbed.length<2)fail('SCIENCE_COMBINED_KO_SCOPE_INVALID');
  const prior=args.supersedes?store.get(args.supersedes,scope.project,'claim'):null;
  const r=store.createDomain('claim',scope,{...args,evidenceLinks:links,premiseClaimIds:premises,proposedBy:'AUTHOR',revision:(prior?.revision??0)+1});
  return {...r,claimId:r.id,structuralWarnings:args.claimType==='SEARCH_GAP'?['SEARCH_BOUNDARY_REQUIRED_BEFORE_FINALIZE']:[]};
}
export function gapRegister(store,scope,args) {
  validate(schemas.gap,args);const claim=store.get(args.claimId,scope.project,'claim');if(claim.claimType!=='SEARCH_GAP')fail('SCIENCE_GAP_CLAIM_TYPE_INVALID');
  if(!args.searchLogIds.length)fail('SCIENCE_GAP_SEARCH_LOG_REQUIRED');
  for(const id of args.searchLogIds)store.get(id,scope.project,'search-log');for(const id of args.priorArtClaimIds)store.get(id,scope.project,'claim');
  const r=store.createDomain('search-gap',scope,{...args,authorStatus:'PROPOSED',semanticStatus:'NOT_RUN'});return {...r,gapId:r.id};
}
export function searchScreen(store,scope,args) {
  const log=store.get(args.searchLogId,scope.project,'search-log');
  if(!Array.isArray(args.decisions)||args.decisions.length>100)fail('SCIENCE_SCREEN_DECISIONS_INVALID');
  const index=store.all(scope.project,'source-index').find(x=>x.rawArtifactId===log.resultArtifactId);const allowed=index?.sourceIds??[];
  for(const d of args.decisions){if(!allowed.includes(d.sourceId)||!['INCLUDE','EXCLUDE','UNCERTAIN'].includes(d.decision)||!['METADATA','ABSTRACT','FULLTEXT'].includes(d.inspectedLevel))fail('SCIENCE_SCREEN_SOURCE_OR_LEVEL_INVALID');bounded(d.reason,2000);const s=store.get(d.sourceId,scope.project,'source');if(d.inspectedLevel==='FULLTEXT'&&s.retrievedLevel!=='FULLTEXT')fail('SCIENCE_SCREEN_FULLTEXT_NOT_RETRIEVED');}
  const r=store.createDomain('screening',scope,args);return {...r,screeningRecordId:r.id,...searchCounts(store,scope,log)};
}
export function searchCounts(store,scope,log) {
  const index=store.all(scope.project,'source-index').find(x=>x.rawArtifactId===log.resultArtifactId);
  const sources=(index?.sourceIds??[]).map(id=>store.get(id,scope.project,'source'));
  const decisions=new Map(store.all(scope.project,'screening').filter(x=>x.searchLogId===log.id).flatMap(x=>x.decisions).map(x=>[x.sourceId,x]));
  const keys=sources.map(s=>s.publicationIdentity.doi||s.publicationIdentity.pmid||s.publicationIdentity.pmcid||s.id);
  const screened=decisions.size;return {updatedDerivedCounts:{recordsReturned:log.recordsReturned,retrievedUnique:new Set(keys).size,screened,fulltextInspected:[...decisions.values()].filter(d=>d.inspectedLevel==='FULLTEXT').length},coverageStatus:log.coverageStatus==='RETRIEVAL_COMPLETE'&&sources.length&&screened===sources.length&&![...decisions.values()].some(d=>d.decision==='UNCERTAIN')?'SCREENING_COMPLETE':log.coverageStatus};
}
function fixedDependencies(store,scope,claimIds,searchLogIds) {
  const seen=new Map();const visit=(id,kind)=> {
    const r=store.get(id,scope.project,kind);if(seen.has(id))return;seen.set(id,r);
    if(kind==='claim'){for(const l of r.evidenceLinks)visit(l.spanId,'evidence-span');for(const p of r.premiseClaimIds??[])visit(p,'claim');if(r.claimType==='SEARCH_GAP'){const gaps=store.all(scope.project,'search-gap').filter(g=>g.claimId===r.id);if(!gaps.length)fail('SCIENCE_GAP_BOUNDARY_REQUIRED');for(const g of gaps)visit(g.id,'search-gap');}}
    if(kind==='search-gap'){for(const p of r.priorArtClaimIds)visit(p,'claim');for(const l of r.searchLogIds)visit(l,'search-log');}
    if(kind==='evidence-span'){visit(r.sourceId,'source');visit(r.textArtifactId,'artifact');}
    if(kind==='source'){visit(r.rawArtifactId,'artifact');visit(r.normalizedTextArtifactId,'artifact');}
    if(kind==='search-log'){visit(r.resultArtifactId,'artifact');const idx=store.all(scope.project,'source-index').find(x=>x.rawArtifactId===r.resultArtifactId);for(const s of idx?.sourceIds??[])visit(s,'source');}
    if(kind==='artifact'){store.readBlob(r.sha256);for(const input of r.inputs??[])visit(input,'artifact');}
  };
  claimIds.forEach(id=>visit(id,'claim'));searchLogIds.forEach(id=>visit(id,'search-log'));
  return [...seen.values()];
}
const markdownEscape=t=>String(t).replace(/[\\`*_{}\[\]<>]/g,'\\$&').replace(/[\r\n]+/g,' ');
function citation(s) {
  const p=s.publicationIdentity;const key=p.doi?`DOI ${p.doi}`:p.pmid?`PMID ${p.pmid}`:p.pmcid?`PMCID ${p.pmcid}`:'';
  const href=p.doi?`https://doi.org/${encodeURIComponent(p.doi)}`:p.pmid?`https://pubmed.ncbi.nlm.nih.gov/${encodeURIComponent(p.pmid)}/`:null;
  return `${markdownEscape(p.title)} (${markdownEscape(p.year??'')}) ${href?`[${markdownEscape(key)}](${href})`:markdownEscape(key)} · ${s.retrievedLevel}`;
}
export function synthesisRegister(store,scope,args,config=evidenceDefaults) {
  validate(schemas.synthesis,args);bounded(args.title,200);if(!args.title.trim()||/[\r\n]/.test(args.title))fail('SCIENCE_SYNTHESIS_TITLE_INVALID');
  for(const section of args.sections)for(const block of section.blocks){
    // Reports are Markdown artifacts, not executable HTML. Reject active links/markup.
    if(/<(?:script|iframe|object|embed|svg|style|a)\b|\bon\w+\s*=|(?:javascript|vbscript|data)\s*:/i.test(block.markdown.replace(/&#(?:x([\da-f]+)|(\d+));/gi,(_,x,n)=>String.fromCodePoint(x?parseInt(x,16):Number(n)))))fail('SCIENCE_REPORT_ACTIVE_CONTENT_DENIED');
  }
  const prior=args.supersedes?store.get(args.supersedes,scope.project,'synthesis'):null;
  const bodyClaimIds=[...new Set(args.sections.flatMap(s=>s.blocks.flatMap(b=>b.claimIds)))];
  if(bodyClaimIds.length>config.maxRegisteredClaimsPerSynthesis)fail('SCIENCE_SYNTHESIS_CLAIM_LIMIT:split into bounded reports');
  const deps=fixedDependencies(store,scope,bodyClaimIds,args.searchLogIds??[]);
  const claimIds=deps.filter(d=>d.kind==='claim').map(d=>d.id);
  if(claimIds.length>config.maxRegisteredClaimsPerSynthesis)fail('SCIENCE_SYNTHESIS_CLAIM_LIMIT:dependency claims also require coverage; split the report');
  for(const id of args.repairFindingIds??[]){const f=store.get(id,scope.project,'finding');if(!prior||f.synthesisId!==prior.id)fail('SCIENCE_REPAIR_REPORT_MISMATCH');}
  const sections=args.sections.map((s,si)=>({...s,blocks:s.blocks.map((b,bi)=>({...b,blockId:`section-${si+1}-block-${bi+1}`}))}));
  const content={...args,sections,bodyClaimIds,claimIds,dependencies:deps.map(r=>({id:r.id,kind:r.kind,contentHash:hash(JSON.stringify(r)),sha256:r.sha256??null}))};const contentHash=hash(JSON.stringify(content));
  const same=store.all(scope.project,'synthesis').find(r=>r.contentHash===contentHash);if(same)return {...same,synthesisId:same.id,reused:true};
  const sources=deps.filter(r=>r.kind==='source');
  const body=`# ${args.title}\n\n${sections.map(s=>`## ${s.title}\n\n${s.blocks.map(b=>`${b.markdown}\n\n${b.claimIds.map(id=>`[Claim: ${id}]`).join(' ')}`).join('\n\n')}`).join('\n\n')}\n\n## 固定版本结论台账\n\n${deps.filter(r=>r.kind==='claim').map(c=>`- ${c.id} · ${c.claimType}: ${c.text}`).join('\n')}\n\n## 来源\n\n${sources.map(s=>`- ${s.id}: ${citation(s)}`).join('\n')}\n`;
  bounded(body,config.maxReportBytes);
  const inputs=deps.filter(r=>r.kind==='artifact').map(r=>r.id);
  const report=store.artifact(scope,{name:`reports/${args.title}.md`,bytes:Buffer.from(body),mediaType:'text/markdown',inputs});
  const manifest=store.artifact(scope,{name:`reports/${args.title}.manifest.json`,bytes:Buffer.from(JSON.stringify({...content,reportArtifactId:report.id,reportSha256:report.sha256},null,2)),mediaType:'application/json',inputs:[...inputs,report.id]});
  const r=store.createDomain('synthesis',scope,{...content,contentHash,revision:(prior?.revision??0)+1,reportArtifactId:report.id,reportSha256:report.sha256,manifestArtifactId:manifest.id,manifestSha256:manifest.sha256,draftState:'DRAFT'});
  return {...r,synthesisId:r.id};
}
export function verifySynthesis(store,scope,synthesisId) {
  const s=store.get(synthesisId,scope.project,'synthesis');
  for(const [id,sha] of [[s.reportArtifactId,s.reportSha256],[s.manifestArtifactId,s.manifestSha256]]){if(store.get(id,scope.project,'artifact').sha256!==sha)fail('SCIENCE_SYNTHESIS_VERSION_MISMATCH');store.readBlob(sha);}
  for(const d of s.dependencies){const r=store.get(d.id,scope.project,d.kind);if(hash(JSON.stringify(r))!==d.contentHash)fail('SCIENCE_SYNTHESIS_DEPENDENCY_CHANGED');if(r.kind==='artifact')store.readBlob(r.sha256);}
  return s;
}
export function synthesisState(store,scope,s,reviewIds) {
  const selected=(reviewIds??[]).map(id=>store.get(id,scope.project,'review'));
  if(selected.some(r=>r.synthesisId!==s.id))fail('SCIENCE_REVIEW_REPORT_VERSION_MISMATCH');
  // Explicit IDs may assert association, never suppress adverse same-version reviews.
  const reviews=store.all(scope.project,'review').filter(r=>r.synthesisId===s.id);
  if(reviews.some(r=>r.synthesisId!==s.id||r.reportSha256!==s.reportSha256||r.manifestSha256!==s.manifestSha256))fail('SCIENCE_REVIEW_REPORT_VERSION_MISMATCH');
  const complete=reviews.filter(r=>r.status==='COMPLETED');const assessed=new Map(complete.flatMap(r=>r.claimAssessments??[]).map(a=>[a.claimId,a]));
  const all=s.claimIds.length;const central=s.claimIds.filter(id=>store.get(id,scope.project,'claim').importance==='CENTRAL');
  const covered=s.claimIds.filter(id=>assessed.has(id)).length,centralCovered=central.filter(id=>assessed.has(id)).length;
  const bodyComplete=complete.some(r=>r.bodyScanCoverage==='COMPLETE');
  const issue=complete.some(r=>r.verdict!=='PASS'||r.unregisteredClaims?.length||r.findings?.length);
  const fully=covered===all&&bodyComplete&&complete.length;
  return {workflowStatus:store.all(scope.project,'synthesis-check').some(r=>r.synthesisId===s.id)?'FINALIZED':'DRAFT',structuralCheck:'PASS',semanticReview:complete.some(r=>r.verdict==='FAIL')?'FAIL':complete.some(r=>r.verdict==='INCONCLUSIVE')?'INCONCLUSIVE':issue?'WARN':complete.length?'PASS':reviews.length?'INCONCLUSIVE':'NOT_RUN',reviewScope:fully?'ALL_REGISTERED_CLAIMS':'CENTRAL_CLAIMS',registeredClaimCoverage:!complete.length?'NOT_RUN':covered===all?'COMPLETE':'PARTIAL',centralClaimCoverage:!complete.length?'NOT_RUN':centralCovered===central.length?'COMPLETE':'PARTIAL',bodyScanCoverage:!complete.length?'NOT_RUN':bodyComplete?'COMPLETE':'PARTIAL',evidenceStatus:issue?'REVIEWED_WITH_ISSUES':fully?'EVIDENCE_REVIEWED':complete.length?'PARTIALLY_REVIEWED':'UNREVIEWED',scopeCoverage:{assessed:covered,total:all,centralAssessed:centralCovered,centralTotal:central.length},reviewIds:reviews.map(r=>r.id),issues:complete.flatMap(r=>r.findings??[])};
}
export function synthesisFinalize(store,scope,{synthesisId,reviewIds}) {
  const s=verifySynthesis(store,scope,synthesisId);const state=synthesisState(store,scope,s,reviewIds);
  const check=store.create('synthesis-check',scope,{synthesisId:s.id,reportSha256:s.reportSha256,manifestSha256:s.manifestSha256,...state,workflowStatus:'FINALIZED'});
  return {synthesisId:s.id,reportArtifactId:s.reportArtifactId,manifestArtifactId:s.manifestArtifactId,checkId:check.id,...state,workflowStatus:'FINALIZED',download:`/science?session=${encodeURIComponent(scope.session)}&artifact=${s.reportArtifactId}`,modelRequests:0};
}
