import { schemas } from './contracts.mjs';
import { HarnessError } from '@deepseek-ai/dsh-llm';
import { bounded, fail } from './store.mjs';
import { catalog } from '../mcp/catalog.mjs';
import { discover } from './skills.mjs';
import { routeTask, taskTypes, experts, expertProfile, payloadHash, validateAuthorization } from './workflow.mjs';
import { plotTypes } from './plot-parameters.mjs';
import { unifiedGuidance,plotGuidance } from './prompts/unified-workbench.mjs';

export const name = 'science-workbench-tools';
export const inject = ['tools', 'scienceWorkbench', 'fs', 'skills', 'sessions', 'sessionController', 'subprocess', 'sandbox', 'sandboxPolicy', 'jobs', 'llm'];
const str = { type: 'string' }; const strs = { type: 'array', items: str, maxItems: 24 };
const obj = (properties, required = Object.keys(properties)) => ({ type: 'object', properties, required, additionalProperties: false });
const choice = values => ({ type: 'string', enum: values });
const authorization=obj({action:choice(['run','endpoint','remote']),resource:str,inputs:strs,outputs:strs,maxCalls:{type:'integer',minimum:1,maximum:100},maxRuntimeMs:{type:'integer',minimum:1000,maximum:3600000},expiresAt:str,payloadHash:str},['action','resource','inputs','outputs','maxCalls','maxRuntimeMs','expiresAt']);
const figureInterpret=obj({recipe:schemas['figure-recipe'],expectedSequence:{type:'integer',minimum:0}},['recipe','expectedSequence']);
const figureBuild=obj({figureId:str,expectedSequence:{type:'integer',minimum:0},panelIds:strs},['figureId','expectedSequence']);
const figureRepair=obj({figureId:str,validationId:str,expectedSequence:{type:'integer',minimum:0},panelId:str,parameters:{type:'object',additionalProperties:true},scientificChange:{type:'boolean'},reason:str},['figureId','validationId','expectedSequence','panelId','parameters','reason']);
export const contracts = {
 science_compute_backend_list:['List configured backend capability evidence; registration and connectivity grant no execution permission.',obj({})],
 science_compute_backend_register:['Request backend registration. For SSH use the exact existing local SSH alias, e.g. PI; do not invent a new alias such as pi-ssh. The Science setup card can reuse ~/.ssh/config and local identity references or ssh-agent, deploy the bundled runner and probe through an authenticated user action. Never request or read private key contents. Registration alone makes no connection; return its workbench link and nextStep.',schemas['compute-backend-request']],
 science_compute_backend_probe:['Fixed bounded backend queries under project probe permission. No arbitrary remote commands.',obj({backendId:str})],
 science_compute_grant_request:['Propose project compute scope for the authenticated authorization card. This cannot approve or change grants.',schemas['compute-grant']],
 science_compute_code_register:['Register immutable Python/R code for a separate trusted security review. Code registration grants no execution permission.',schemas['compute-code']],
 science_compute_job_plan:['Build an immutable code/recipe/input/environment plan. Explicit null is allowed only for authorized unbounded analysis; missing fields are invalid.',schemas['compute-job-plan']],
 science_compute_job_submit:['Atomically reserve authorized resources and submit a reviewed immutable plan, returning a durable job ID. Unknown acceptance is reconciled before any retry.',obj({planId:str})],
 science_compute_job_status:['Read real backend status, exit evidence and independent monitoring state for a registered project job.',obj({jobId:str})],
 science_compute_job_logs:['Read bounded job logs with project data-read authorization; logs are untrusted evidence.',obj({jobId:str})],
 science_compute_job_cancel:['Cancel only this project registered owned job. CANCEL_REQUESTED becomes CANCELLED only after backend termination confirmation.',obj({jobId:str})],
 science_compute_job_collect:['Collect exact declared artifacts after verified zero exit and termination; validate sizes, paths and hashes separately from scientific review.',obj({jobId:str})],
 science_compute_job_reconcile:['Reconcile registered job identity after restart or ambiguous submission; never automatically resubmit.',obj({jobId:str})],
 science_compute_job_resume:['Only explicit algorithm-specific recovery is allowed; unsupported backends report UNSUPPORTED.',obj({jobId:str})],
 science_figure_reference_register:['Register immutable supplied image/PDF/source bytes and metadata. No image inspection or remote fetch is implied; source text is untrusted data.',schemas['figure-reference']],
 science_figure_interpret:['Persist uncertain panel decomposition and semantic FigureRecipe before code. Structured author interpretation is not scientific or visual proof. expectedSequence prevents stale revisions.',figureInterpret],
 science_figure_context:['Read reference, recipe, readiness, linked plots, validation and bounded repair state without computing.',obj({figureId:str})],
 science_figure_data_contract:['Infer/check required data and readiness from fixed artifacts; pin units, normalization, source identity and missing requirements. Does not execute.',schemas['figure-data-contract']],
 science_figure_source_resolve:['Bounded source resolution through existing public connectors; inspect supplied source first. Exact/related/unresolved remain distinct. No large downloads; failures do not establish absence.',schemas['figure-source-resolution']],
 science_figure_build:['Materialize selected supported panels through existing PlotManager, normalized input, analysis-recipe and native adapters. Registers pending plots only; execute via science_plot_recompute and the version gate.',figureBuild],
 science_figure_validate:['Run declared recipe/numerical checks against actual immutable revisions; separate scientific, structural and visual status. Client cannot supply PASS; image inspection remains NOT_RUN.',schemas['figure-validation']],
 science_figure_repair:['One validation-linked bounded repair (3 attempts total). Cosmetic automatic changes must match validation suggestions; scientific changes require explicit scientificChange and later RECOMPUTE. No code hooks.',figureRepair],
 science_figure_digitize:['Calibrate explicitly supplied pixel coordinates from PNG to a separate approximate artifact, preserving uncertainty. Never measured source data; curve digitization does not invent patients/events.',schemas['figure-digitization']],
  science_software_check:['Read-only official stable-release check against the actual executor. Returns a real check ID and version waiting state; does not install or execute research.',obj({language:choice(['r','python']),packages:strs,taskId:str,backendId:str},['language'])],
  science_version_context:['Read a scoped version check or real user decision. The author cannot approve versions.',obj({id:str})],
  science_plot_register:[plotGuidance,obj({language:choice(['r','python']),type:choice(plotTypes),inputId:str,title:str,workflowId:str,backendId:str,parameters:{type:'object',additionalProperties:true}},['language','type','inputId'])],
  science_plot_context:['Read immutable revisions, schema, pending parameters, result provenance and editable coverage.',obj({plotId:str})],
  science_plot_open:['Start or reuse the authenticated session R Shiny gallery; opening does not execute analysis. Present the returned relative URL.',obj({})],
  science_plot_update:['Validate editable parameters and mark pending analysis. expectedSequence prevents stale writes. Does not execute analysis.',obj({plotId:str,parameters:{type:'object',additionalProperties:true},expectedSequence:{type:'integer',minimum:0}})],
  science_plot_recompute:['Apply a scientific recipe as a separate monitored analysis job, then render fixed results. Drawing defaults to 300 seconds, at most 3600 and within the project grant. Unbounded analysis needs explicit null and trusted authorization.',obj({plotId:str,expectedSequence:{type:'integer',minimum:0},action:choice(['RECOMPUTE','RENDER']),checkId:str,planId:str,timeoutMs:{type:'integer',minimum:1000,maximum:3600000},analysisRuntimeMode:choice(['bounded','unbounded']),analysisWallTimeSeconds:{type:['integer','null'],minimum:1}},['plotId','expectedSequence','action'])],
  science_plot_export:['Export exact native code, fixed inputs/results, schema, parameters, environment and numerical tolerances for a saved version.',obj({plotId:str,revisionId:str},['plotId'])],
  science_workflow_complete:['Deliver fixed artifacts/report and explicitly schedule default bounded independent review. Call after complete analyses or substantive reviews. Separate from local synthesisFinalize; request costs obey configured native policy.',obj({workflowId:str,synthesisId:str,artifactIds:strs,question:str,round:{type:'integer',minimum:1,maximum:2}},['workflowId'])],
  science_synthesis_finalize: ['Locally validate and deliver exact report; no model call. Semantic NOT_RUN remains deliverable.', obj({synthesisId:str,reviewIds:{type:'array',items:str,maxItems:100}},['synthesisId'])],
  science_synthesis_register: ['Create or reuse a fixed report and manifest; blocks link exact claim versions. New content creates a revision.', schemas.synthesis],
  science_search_screen: ['Record screening of indexed search sources; counts derive from actual decisions.', obj({searchLogId:str,decisions:{type:'array',maxItems:100,items:obj({sourceId:str,decision:choice(['INCLUDE','EXCLUDE','UNCERTAIN']),inspectedLevel:choice(['METADATA','ABSTRACT','FULLTEXT']),reason:str})}})],
  science_gap_register: ['Register a proposed bounded gap linked to real search logs and prior work; no independent certification.', schemas.gap],
  science_claim_register: ['Register one scoped FACT/INFERENCE/HYPOTHESIS/SEARCH_GAP; author cannot set review state.', schemas.claim],
  science_evidence_span_register: ['Bind an exact UTF16_CODE_UNIT source quote; validates anchors, not semantic support.', schemas.evidence],
  science_source_index: ['Index archived literature into immutable per-article sources. artifactId must be an artifact ID; paginate returned metadata.', obj({artifactId:str,cursor:{type:'integer',minimum:0},limit:{type:'integer',minimum:1,maximum:100}},['artifactId'])],
  science_artifact_find: ['Find literal original text with bounded context and cursor; never executes regex.', obj({id:str,needle:str,cursor:{type:'integer',minimum:0},maxMatches:{type:'integer',minimum:1,maximum:100},contextUnits:{type:'integer',minimum:0,maximum:2000},caseSensitive:{type:'boolean'}},['id','needle'])],
  science_status: ['Show workspace, execution policy, recorded work and onboarding tasks. No model/API call.', obj({})],
  science_discover: ['Search built-in methods and the pinned K-Dense library; return up to four by default. Load selected bodies with the native skill tool. Skill installation does not establish dependency readiness.', obj({ query: str, limit: {type:'integer',minimum:1,maximum:8},source:choice(['all','workbench','kdense']) }, ['query'])],
  science_route: [unifiedGuidance, obj({taskType:choice([...taskTypes,'NARRATIVE_REVIEW','ANALYSIS_OR_OTHER']),question:str,stages:{type:'integer',minimum:1,maximum:100},estimatedMinutes:{type:'number',minimum:0},remote:{type:'boolean'},paid:{type:'boolean'},uncertainty:{type:'boolean'},workflowId:str,changeReason:str,fixedInputs:strs,deliverables:strs,checks:strs,stopConditions:str,scientificChange:{type:'boolean'},maxRuntimeMs:{type:'integer',minimum:1000,maximum:3600000}},['question'])],
  science_plan: ['Record steps, checks and stopping conditions. Required approval must bind authorization to resource, pinned inputs, output paths, attempts, runtime and expiry; the user decides in the Science view.', obj({ title: str, steps: strs, checks: strs, stopConditions: str, requiresApproval: {type:'boolean'},authorization }, ['title','steps','checks','stopConditions'])],
  science_run: ['Start an isolated durable Python/R job after project authorization, immutable code review and version selection. Each job uses a cold context and explicit input artifacts. Unbounded analysis requires runtimeMode=unbounded and wallTimeSeconds=null. Returned review/version waiting states are not runs.', obj({ language: choice(['python','r']), code: str, label: str, inputs: strs, outputs: strs, planId: str, packages:strs,checkId:str,workflowId:str,backendId:str,idempotencyKey:str,runtimeMode:choice(['bounded','unbounded']),wallTimeSeconds:{type:['integer','null'],minimum:1}, timeoutMs: {type:'integer',minimum:1000} }, ['language','code'])],
  science_kernel_reset: ['Terminate and reset this session\'s Python or R kernel; variables are lost, evidence is retained.', obj({ language: choice(['python','r']) })],
  science_kernel_interrupt: ['Request a Python KeyboardInterrupt while preserving the namespace. Native-library calls may defer it. Native job cancellation terminates the kernel instead.', obj({language:choice(['python'])})],
  science_kernel_inspect: ['Inspect the last completed cell namespace and current ownership without executing code or creating a kernel. Running cells may have newer unsampled values.', obj({language:choice(['python','r'])})],
  science_record: ['Read one project record, including completed job output, captured code or findings.', obj({ id: str })],
  science_artifact: ['Capture a workspace file version with explicit input/run links. Files over 32 MB use a streamed SHA-256 external reference, require the original file unchanged, and support local managed compute only.', obj({ path:str, name:str, inputs:strs, runId:str, notes:str }, ['path'])],
  science_artifact_read: ['Read a bounded text preview of a pinned artifact version. Binary artifacts return metadata and download link.', obj({ id:str,offset:{type:'integer',minimum:0},limit:{type:'integer',minimum:2,maximum:24000}},['id'])],
  science_artifact_context: ['Read a pinned result together with input versions, generating code/environment, annotations and review findings. Old findings remain attached to their exact evidence.',obj({id:str})],
  science_image_context: ['Read the exact image canvas, version-pinned region annotations, fixed-table recipe, redraw requests and native provenance. Opening never computes or starts Shiny.',obj({artifactId:str})],
  science_image_recipe_register: ['Bind an existing image to its declared fixed CSV result table and optional paper reference for canvas comparison and on-demand Shiny preview. This does not rerun analysis or infer data from pixels.',obj({artifactId:str,sha256:str,kind:choice(['line-band']),data:obj({artifactId:str,x:str,y:str,sd:str},['artifactId','x','y']),referenceArtifactId:str,referenceCrop:obj({x:{type:'number'},y:{type:'number'},width:{type:'number'},height:{type:'number'}}),backendId:str,parameters:{type:'object'},notes:str},['artifactId','sha256','kind','data'])],
  science_image_redraw_complete: ['Link a canvas/Shiny redraw request to a newly verified managed-compute image. The new image must declare the prior image and fixed result table as inputs; old versions and annotations remain pinned.',obj({requestId:str,artifactId:str})],
  science_continue: ['Continue a question from an exact artifact. current records the research focus; fork creates a native session fork with cold kernels and shared workspace files, without starting a model or replay.',obj({artifactId:str,question:str,mode:choice(['current','fork'])},['artifactId','question'])],
  science_recover: ['Read the durable project task ledger and explicit next actions. Never automatically replay an interrupted computation or infer remote completion.',obj({})],
  science_connector_catalog: ['List scientific connector operations and required fields across 24 data families.', obj({group:str},[])],
  science_query: ['Query one public scientific database and preserve the complete bounded response as a source artifact.', obj({group:str,operation:str,params:{type:'object'}},['group','operation'])],
  science_annotate: ['Attach a comment to an immutable artifact hash and textual/figure-region anchor.', obj({artifactId:str,sha256:str,anchor:str,text:str})],
  science_review: ['Request a separately configured native LLM review of pinned artifacts, with no inherited author context or tools. Consumes the configured provider; disabled until configured.', obj({artifactIds:strs,synthesisId:str,question:str,reviewScope:choice(['CENTRAL_CLAIMS','ALL_REGISTERED_CLAIMS'])},[])],
  science_claim_repair: ['Record an author\'s repair claim and replacement artifact. Only independent follow-up review can mark it resolved.', obj({findingId:str,artifactId:str,explanation:str})],
  science_memory: ['List or propose project memory, with stated/observed/inferred provenance. User confirmation and editing occur in the Science view.', obj({ action:choice(['list','propose']), text:str, basis:choice(['stated','observed','inferred']), evidenceIds:strs }, ['action'])],
  science_branch: ['Create a research branch marker at a pinned artifact or run. This preserves alternate experiment provenance; it does not rewrite DSH conversation history.', obj({name:str,parentId:str,question:str})],
  science_reproduction: ['Prepare an exact-cell reproduction bundle for download. This does not execute a rerun or certify reproducibility.', obj({runId:str})],
  science_remote_job: ['Record or update a remote job submitted through native terminal/MCP; tracking does not control or verify that remote process.', obj({action:choice(['register','observe']),id:str,host:str,remoteId:str,planId:str,status:choice(['SUBMITTED','RUNNING','COMPLETED','FAILED','CANCELLED','UNKNOWN']),evidenceArtifactId:str},['action'])],
  science_endpoint: ['List configured model endpoints, preview a canonical payload hash, or invoke native MCP under a matching approved scoped plan. Preview makes no external call.', obj({action:choice(['list','preview','call']),name:str,planId:str,inputs:strs,arguments:{type:'object'}},['action'])],
};

export function apply(ctx,config={}) {
  const science = ctx.scienceWorkbench;
  const profile=expertProfile(config.expert);
  for (const [name, [description, parameters]] of Object.entries(contracts).filter(([name])=>!profile.tools||profile.tools.includes(name))) ctx.tools.register({
    name, description, parameters, timeoutMs: name === 'science_review' ? 180000 : name === 'science_endpoint' ? 180000 : 40000,
    output: { schema: {type:'object'}, render: (_args, value) => [{type:'text',text:JSON.stringify(value)}] },
    async execute(args, exec) {
      exec.signal?.throwIfAborted(); const scope = science.scope(exec.agent.id); const store = science.store;
      try {
        if(Buffer.byteLength(JSON.stringify(args))>science.config.scienceEvidence.maxReportBytes*2)fail('SCIENCE_TOOL_PAYLOAD_LIMIT');
        let result;
        switch(name) {
          case 'science_compute_backend_list':result={backends:science.compute.list()};break;
          case 'science_compute_backend_register':result=science.compute.requestBackend(scope,args);break;
          case 'science_compute_backend_probe':result=await science.compute.probe(scope,args.backendId);break;
          case 'science_compute_grant_request':result=science.compute.requestGrant(scope,args);break;
          case 'science_compute_code_register':result=science.compute.registerCode(scope,args);break;
          case 'science_compute_job_plan':result=await science.compute.plan(scope,args);break;
          case 'science_compute_job_submit':result=await science.compute.submit(scope,args.planId,exec.signal);break;
          case 'science_compute_job_status':result=await science.compute.status(scope,args.jobId);break;
          case 'science_compute_job_logs':result=await science.compute.logs(scope,args.jobId);break;
          case 'science_compute_job_cancel':result=await science.compute.cancel(scope,args.jobId);break;
          case 'science_compute_job_collect':result=await science.compute.collect(scope,args.jobId);break;
          case 'science_compute_job_reconcile':result=await science.compute.reconcile(scope,args.jobId);break;
          case 'science_compute_job_resume':{const j=science.compute.getJob(scope,args.jobId);result=science.compute.adapter(j.backend_id).resume(j);break;}
          case 'science_figure_reference_register':result=science.figures.register(scope,args);break;
          case 'science_figure_interpret':result=science.figures.interpret(scope,args);break;
          case 'science_figure_context':result=science.figures.context(scope,args.figureId);break;
          case 'science_figure_data_contract':result=science.figures.dataContract(scope,args);break;
          case 'science_figure_source_resolve':result=await science.figures.sourceResolve(scope,args,exec.signal);break;
          case 'science_figure_build':result=science.figures.build(scope,args);break;
          case 'science_figure_validate':result=science.figures.validate(scope,args);break;
          case 'science_figure_repair':result=science.figures.repair(scope,args);break;
          case 'science_figure_digitize':result=science.figures.digitize(scope,args);break;
          case 'science_software_check':{const backendId=args.backendId??science.compute.defaultBackend(scope),backend=science.compute.backend(backendId);science.compute.requireOperation(scope,backendId,'probe');result=backend.type==='local'?await science.versions.check(scope,args):await science.compute.versionGate(scope,backend,{id:args.taskId??scope.session,language:args.language,code:'',packages:args.packages??[],builtin:true},{});break;}
          case 'science_version_context':result=store.get(args.id,scope.project);if(!['software-check','version-decision'].includes(result.kind)||result.session!==scope.session)fail('SCIENCE_VERSION_SCOPE_INVALID');break;
          case 'science_image_context':result=science.images.context(scope,args.artifactId);break;
          case 'science_image_recipe_register':result=science.images.register(scope,args);break;
          case 'science_image_redraw_complete':result=science.images.complete(scope,args);break;
          case 'science_plot_register':result=science.plots.register(scope,args);break;
          case 'science_plot_context':result=science.plots.context(scope,args.plotId);break;
          case 'science_plot_open':result=await science.plots.shiny.open(scope);break;
          case 'science_plot_update':result=science.plots.update(scope,args);break;
          case 'science_plot_recompute':result=await science.plots.submit(scope,args);break;
          case 'science_plot_export':{const bundle=science.plots.export(scope,args),artifact=store.artifact(scope,{name:'plots/'+args.plotId+'/reproduction.json',bytes:Buffer.from(JSON.stringify(bundle)),mediaType:'application/json',inputs:bundle.artifacts.map(a=>a.id)});result={artifactId:artifact.id,sha256:artifact.sha256,bytes:artifact.bytes,download:'/science?session='+encodeURIComponent(scope.session)+'&artifact='+encodeURIComponent(artifact.id),format:bundle.format};break;}
          case 'science_workflow_complete':result=await science.workflows.complete(scope,args,exec.signal);break;
          case 'science_artifact_find': result=science.evidence(scope,'findArtifact',args);break;
          case 'science_source_index': result=science.evidence(scope,'sourceIndex',args);break;
          case 'science_evidence_span_register': result=science.evidence(scope,'spanRegister',args);break;
          case 'science_claim_register': result=science.evidence(scope,'claimRegister',args);break;
          case 'science_gap_register': result=science.evidence(scope,'gapRegister',args);break;
          case 'science_search_screen': result=science.evidence(scope,'searchScreen',args);break;
          case 'science_synthesis_register': result=science.evidence(scope,'synthesisRegister',args);break;
          case 'science_synthesis_finalize': result=science.evidence(scope,'synthesisFinalize',args);break;
          case 'science_status': result={...science.status(scope),expert:profile};break;
          case 'science_discover': result={skills:discover(args.query,args.limit??4,args.source??'all'),loadWith:'skill',dependencies:'CHECK_SELECTED_ENVIRONMENT_BEFORE_EXECUTION',experts:Object.entries(experts).map(([id,{name,preset,methods,limitations}])=>({id,name,preset,methods,limitations})),memory:science.config.memoryEnabled?store.list(scope.project,'memory').filter(m=>m.status==='CONFIRMED'):[]};break;
          case 'science_route': {const workflow=science.workflows.register(scope,args);result={...workflow.route,workflow};break;}
          case 'science_plan': {
            const requiresApproval=Boolean(args.requiresApproval||args.authorization);
            if(requiresApproval)validateAuthorization(args.authorization);
            for(const id of args.authorization?.inputs??[])store.get(id,scope.project,'artifact');
            result=store.create('plan',scope,{title:bounded(args.title,500),steps:args.steps.map(x=>bounded(x,2000)),checks:args.checks.map(x=>bounded(x,2000)),stopConditions:bounded(args.stopConditions,4000),authorization:args.authorization??null,authorizationUsed:0,requiresApproval,status:requiresApproval?'AWAITING_APPROVAL':'READY'});break;
          }
          case 'science_run': {result=await science.startRun(scope,ctx.fs,args);break;}
          case 'science_kernel_reset': science.checkControl(scope,args.language);science.active.get(`${scope.session}:${args.language}`)?.abort();result=await science.kernels.reset(scope,args.language);break;
          case 'science_kernel_interrupt': science.checkControl(scope,args.language);result=science.kernels.interrupt(scope,args.language);break;
          case 'science_kernel_inspect': {
            result=science.kernelStatus(scope,args.language);
            if(result.namespace)result.namespace={...result.namespace,items:result.namespace.items.slice(0,25),truncated:result.namespace.truncated||result.namespace.items.length>25,toolPreviewLimit:25};break;
          }
          case 'science_record': result=store.get(args.id,scope.project);break;
          case 'science_artifact': result=await science.snapshot(scope,ctx.fs,args,exec.signal);break;
          case 'science_artifact_context': result=science.artifactContext(scope,args.id);break;
          case 'science_continue': result=await science.continueFrom(scope,args);break;
          case 'science_recover': result=store.recovery(scope);break;
          case 'science_artifact_read': result=science.readArtifact(scope,args);break;
          case 'science_connector_catalog': result={groups:catalog(args.group)};break;
          case 'science_query': result=await science.publicQuery(scope,args,exec.signal);break;
          case 'science_annotate': result=store.annotate(scope,args);break;
          case 'science_review': result=await science.review(scope,args,exec.signal);break;
          case 'science_claim_repair': result=store.claimRepair(scope,args.findingId,args.artifactId,args.explanation);break;
          case 'science_memory':
            if(args.action==='list'){result={records:store.list(scope.project,'memory')};break;}
            if(!science.config.memoryEnabled)fail('SCIENCE_MEMORY_DISABLED_USER_CAN_EDIT_IN_VIEW');
            if(!args.basis)fail('SCIENCE_MEMORY_BASIS_REQUIRED');
            for(const id of args.evidenceIds??[])store.get(id,scope.project);
            result=store.create('memory',scope,{text:bounded(args.text,8000),basis:args.basis,evidenceIds:args.evidenceIds??[],status:'PROPOSED'});break;
          case 'science_branch': store.get(args.parentId,scope.project);result=store.create('branch',scope,{name:bounded(args.name,200),parentId:args.parentId,question:bounded(args.question,4000)});break;
          case 'science_reproduction': {
            store.get(args.runId,scope.project,'run');result={format:'science-reproduction-bundle/1',status:'BUNDLE_AVAILABLE_RERUN_NOT_RUN',download:`/science?session=${encodeURIComponent(scope.session)}&reproduce=${encodeURIComponent(args.runId)}`};break;
          }
          case 'science_remote_job': {
            if(args.action==='register') {
              if(!args.host||!args.remoteId)fail('SCIENCE_REMOTE_ID_REQUIRED');
              store.authorize(scope,args.planId,{action:'remote',resource:args.host,inputs:[],outputs:[],timeoutMs:1000},true);
              result=store.create('remote-job',scope,{host:bounded(args.host,200),remoteId:bounded(args.remoteId,200),planId:args.planId,status:'SUBMITTED',verification:'USER_OR_AGENT_REPORTED',lastObserved:null});
            } else {
              store.get(args.id,scope.project,'remote-job');
              if(!args.evidenceArtifactId||!args.status)fail('SCIENCE_REMOTE_OBSERVATION_EVIDENCE_REQUIRED');
              store.get(args.evidenceArtifactId,scope.project,'artifact');
              result=store.update(args.id,scope.project,{status:args.status,evidenceArtifactId:args.evidenceArtifactId,lastObserved:new Date().toISOString(),verification:'OBSERVATION_RECORDED_NOT_INDEPENDENTLY_CHECKED'});
            }break;
          }
          case 'science_endpoint': {
            const endpoints=science.config.endpoints;
            if(args.action==='list'){result={endpoints:endpoints.map(({name,tool,description,inputSchema})=>({name,tool,description,inputSchema})),availability:'CONFIGURATION_ONLY_CALL_NOT_TESTED'};break;}
            const endpoint=endpoints.find(e=>e.name===args.name);if(!endpoint||!/^mcp__[A-Za-z0-9_-]+__/.test(endpoint.tool))fail('SCIENCE_ENDPOINT_NOT_CONFIGURED');
            const operation={action:'endpoint',resource:endpoint.name,inputs:args.inputs??[],outputs:[],timeoutMs:180000,payloadHash:payloadHash({tool:endpoint.tool,arguments:args.arguments??{}})};
            if(args.action==='preview'){result={...operation,externalCall:'NOT_SENT'};break;}
            if(endpoint.purpose!=='model-inference')fail('SCIENCE_RAW_MCP_COMPUTE_PROXY_DENIED_USE_MANAGED_JOBS');
            science.compute.authorizeModelPayload(scope,{tool:endpoint.tool,arguments:args.arguments??{}},'endpoint:'+endpoint.name);
            for(const id of args.inputs??[])store.get(id,scope.project,'artifact');
            store.authorize(scope,args.planId,operation,true);
            const value=await ctx.tools.execute({...exec,callId:`${exec.callId}-endpoint`,name:endpoint.tool,arguments:args.arguments??{}});
            result={status:'TOOL_RESULT_RECORDED',artifact:store.artifact(scope,{name:`endpoint/${endpoint.name}`,bytes:Buffer.from(JSON.stringify(value)),mediaType:'application/json',source:{kind:'configured-native-mcp',name:endpoint.name,tool:endpoint.tool},notes:'Tool result is evidence of a response, not verified model validity.'})};break;
          }
        }
        return JSON.parse(JSON.stringify({status:'ok',data:result}));
      }catch(error){const message=String(error.message??error).slice(0,4000);throw new HarnessError(message,error.code?.startsWith('SCIENCE_')?error.code:message.startsWith('SCIENCE_')?message.split(':')[0]:'SCIENCE_OPERATION_FAILED');}
    },
  });
}
