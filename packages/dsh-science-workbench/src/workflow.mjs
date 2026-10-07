import { bounded, fail, hash } from './store.mjs';

// Routing describes the work. It never grants permission or spends a budget.
export const taskTypes=['QUICK_FACT','LITERATURE_REVIEW','TARGET_DOSSIER','SYSTEMATIC_REVIEW','DATA_ANALYSIS','PIPELINE_RUN','PLOT_EDIT','METHOD_REVIEW','MIXED_RESEARCH','FIGURE_RECONSTRUCTION'];
export function routeTask({ question, stages = 1, estimatedMinutes = 1, remote = false, paid = false, uncertainty = false, taskType = 'ANALYSIS_OR_OTHER' }) {
  bounded(question, 4000);
  if(![...taskTypes,'NARRATIVE_REVIEW','ANALYSIS_OR_OTHER'].includes(taskType))fail('SCIENCE_TASK_TYPE_INVALID');
  if (!Number.isInteger(stages) || stages < 1 || stages > 100 || !Number.isFinite(estimatedMinutes) || estimatedMinutes < 0) fail('SCIENCE_TASK_ESTIMATE_INVALID');
  const reasons = [stages > 1 && 'MULTIPLE_STAGES', estimatedMinutes > 5 && 'LONG_COMPUTATION', remote && 'REMOTE_RESOURCE', paid && 'PAID_RESOURCE', uncertainty && 'UNRESOLVED_METHOD'].filter(Boolean);
  return { question, taskType, mode: reasons.length ? 'PLAN' : 'DIRECT', reasons, requiresApproval: remote || paid,
    next: reasons.length ? 'Record inputs, checks, stopping conditions and any scoped authorization with science_plan.' : 'Complete the task directly and preserve its deliverable.' };
}

const common = ['science_status','science_discover','science_route','science_record','science_artifact_read','science_artifact_context','science_artifact_find','science_kernel_inspect','science_recover','science_connector_catalog'];
export const experts = {
  evidence: { name: '证据检索', preset: 'science-evidence', methods: ['source identification','evidence tables','contradictory evidence'], tools: [...common,'science_query','science_annotate','science_source_index','science_evidence_span_register','science_claim_register','science_search_screen','science_gap_register','science_synthesis_register','science_synthesis_finalize'], limitations: 'No computation, endpoint invocation, repair claims or automatic delegation tools.' },
  analysis: { name: '数据分析', preset: 'science-analysis', methods: ['data quality','statistical design','Python/R analysis','reproduction'], tools: [...common,'science_source_index','science_evidence_span_register','science_claim_register','science_search_screen','science_gap_register','science_synthesis_register','science_synthesis_finalize','science_plan','science_run','science_kernel_reset','science_kernel_interrupt','science_artifact','science_annotate','science_claim_repair','science_branch','science_continue','science_reproduction'], limitations: 'Local analysis tools; no configured endpoint or remote submission tools. Host sandbox controls file and network access.' },
  review: { name: '方法审查', preset: 'science-review', methods: ['assumption audit','claim-evidence checks','repair verification'], tools: [...common,'science_annotate'], limitations: 'Reads existing evidence and adds annotations. It cannot execute code, claim repairs, resolve findings, or launch another reviewer.' },
};
export function expertProfile(id = 'general') {
  if (id === 'general') return { id, name: '科研协作', preset: 'science', tools: null, methods: ['compose relevant skills as needed'] };
  if (!experts[id]) fail('SCIENCE_EXPERT_UNKNOWN');
  return { id, ...experts[id] };
}
export const payloadHash = value => hash(JSON.stringify(canonical(value)));
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().map(k => [k, canonical(value[k])]));
  return value;
}
export function authorizationTerms(plan) {
  return payloadHash({ project:plan.project, session:plan.session, title:plan.title, steps:plan.steps, checks:plan.checks, stopConditions:plan.stopConditions, authorization:plan.authorization });
}
export function validateAuthorization(value) {
  if (!value || !['run','endpoint','remote'].includes(value.action)) fail('SCIENCE_AUTHORIZATION_ACTION_REQUIRED');
  bounded(value.resource, 300);
  if (!value.resource || !Number.isInteger(value.maxCalls) || value.maxCalls < 1 || value.maxCalls > 100) fail('SCIENCE_AUTHORIZATION_CALL_LIMIT_REQUIRED');
  if (!Number.isInteger(value.maxRuntimeMs) || value.maxRuntimeMs < 1000 || value.maxRuntimeMs > 3600000) fail('SCIENCE_AUTHORIZATION_RUNTIME_REQUIRED');
  if (!Number.isFinite(Date.parse(value.expiresAt)) || Date.parse(value.expiresAt) <= Date.now()) fail('SCIENCE_AUTHORIZATION_EXPIRY_REQUIRED');
  if (value.action === 'run' && !['python','r'].includes(value.resource)) fail('SCIENCE_LANGUAGE_INVALID');
  for (const field of ['inputs','outputs']) {
    if (!Array.isArray(value[field]) || value[field].length > 24) fail('SCIENCE_AUTHORIZATION_OBJECTS_REQUIRED');
    for (const text of value[field]) bounded(text, 4096);
  }
  if (value.action === 'endpoint' && !/^[a-f0-9]{64}$/.test(value.payloadHash ?? '')) fail('SCIENCE_ENDPOINT_PAYLOAD_HASH_REQUIRED');
  return value;
}
