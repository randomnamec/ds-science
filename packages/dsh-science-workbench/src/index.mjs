import { pythonExecutable, nativeExecutable, windows } from './platform.mjs';
import { evidenceConfig } from './contracts.mjs';
import { sourceIndex, readArtifact, findArtifact, spanRegister, textWindow } from './evidence.mjs';
import { claimRegister,gapRegister,searchScreen,synthesisRegister,synthesisFinalize } from './synthesis.mjs';
import { Service } from '@deepseek-ai/cordis';
import { Store, fail, now, bounded, hash } from './store.mjs';
import { Kernels } from './kernel.mjs';
import { ComputeService } from './compute/service.mjs';
import { WindowsRuntime } from './windows-runtime.mjs';
import { review } from './reviewer.mjs';
import { resolve, extname, isAbsolute } from 'node:path';
import { catalog, query } from '../mcp/catalog.mjs';
import { kdenseIndex } from './kdense.mjs';
import { version } from './version.mjs';
import { payloadHash } from './workflow.mjs';
import { VersionPolicy } from './version-check.mjs';
import { FigureManager } from './figures.mjs';
import { skillDefinitions } from './skills.mjs';
import { PlotManager } from './plots.mjs';
import { AutoWorkflow } from './auto-workflow.mjs';
import { ReviewBudget } from './review-budget.mjs';
import { AutoReview,reviewPolicy } from './auto-review.mjs';

export const name = 'science-workbench';
export const inject = ['fs', 'sessions', 'sessionController', 'subprocess', 'sandbox', 'sandboxPolicy', 'jobs', 'llm','webServer','connection'];
export class ScienceWorkbench extends Service {
  static inject = inject;
  constructor(ctx, config = {}) {
    super(ctx, 'scienceWorkbench'); this.ctx = ctx;
    if (!isAbsolute(config.stateRoot ?? '')) fail('SCIENCE_ABSOLUTE_STATE_ROOT_REQUIRED');
    this.config = { python: pythonExecutable(), r: nativeExecutable('Rscript'), memoryEnabled:true, reviewerEnabled: true, reviewerProvider: 'deepseek', reviewerModel: 'deepseek-flash', endpoints: [], ...config };
    if(windows){this.config.python=nativeExecutable(["python","python3"].includes(this.config.python)?"python":this.config.python);this.config.r=nativeExecutable(this.config.r);}
    this.config.reviewPolicy=reviewPolicy(config.reviewPolicy,config.scienceEvidence?.reviewerAutoRun);
    this.config.reviewMigration={schemaVersion:'review-policy-migration/1',reviewerEnabled:this.config.reviewerEnabled,mode:this.config.reviewPolicy.mode,reason:config.reviewerEnabled===false?'EXPLICIT_DISABLED_PRESERVED':config.scienceEvidence?.reviewerAutoRun===false?'LEGACY_EXPLICIT_AUTORUN_FALSE_PRESERVED':'FULL_DELIVERABLES_DEFAULT_OR_ENABLED_CONFIGURATION',provenance:'RESOLVED_NATIVE_CONFIG; no inference about user intent from inherited false'};
    if(typeof this.config.reviewerEnabled!=='boolean'||typeof this.config.memoryEnabled!=='boolean'||!Array.isArray(this.config.endpoints))fail('SCIENCE_CONFIG_INVALID');
    for(const key of ['reviewerProvider','reviewerModel'])if(typeof this.config[key]!=='string'||!this.config[key]||this.config[key].length>200)fail(`SCIENCE_CONFIG_INVALID:${key}`);
    this.config.scienceEvidence=evidenceConfig(config.scienceEvidence);
    this.store = new Store(config.stateRoot); this.kernels = new Kernels(ctx, this.config); this.active = new Map();this.tasks=new Set();
    this.versions=new VersionPolicy(this);this.workflows=new AutoWorkflow(this);this.autoReview=new AutoReview(this);this.reviewBudget=new ReviewBudget(this);this.plots=new PlotManager(this);this.figures=new FigureManager(this);this.compute=new ComputeService(this,config.compute??{});this.windowsRuntime=new WindowsRuntime(this);
    ctx.on('session/event',(session,event)=>{if(event.type==='user/message'&&event.data?.source?.kind==='user')this.versions.observeUser(this.scope(session.id),event);});
    ctx.effect(() => async () => { this.reviewBudget.close();await this.compute.close();for (const controller of this.active.values()) controller.abort(); await this.plots.close();await this.kernels.close();await Promise.allSettled([...this.tasks]); this.store.close(); });
  }
  scope(session) {
    const host = this.ctx.sessions.get(session); const root = host?.header?.cwd;
    if (typeof root !== 'string' || !isAbsolute(root)) fail('SCIENCE_HOST_WORKSPACE_REQUIRED');
    return { session, root: resolve(root), project: `project-${hash(resolve(root)).slice(0, 24)}` };
  }
  status(scope) {
    const library = kdenseIndex();
    if(!this.store.all(scope.project,'configuration-migration').some(r=>r.session===scope.session&&r.configurationHash===payloadHash(this.config.reviewMigration)))this.store.create('configuration-migration',scope,{...this.config.reviewMigration,configurationHash:payloadHash(this.config.reviewMigration),status:'RECORDED'});
    return { version, ...scope, policy: this.kernels.policy(scope),
      skills: { workbench:skillDefinitions().length, kdense:library.skills.length, total:skillDefinitions().length+library.skills.length, commit:library.commit, bodyLoading:'ON_DEMAND', dependencies:'NOT_PROBED', excluded:library.excluded.map(x=>x.name) },
      workbench: `/science?session=${encodeURIComponent(scope.session)}`,
      records: this.store.list(scope.project,undefined,20).map(x=>({id:x.id,kind:x.kind,name:(x.name??x.title??x.text)?.slice(0,120),status:x.status,verdict:x.verdict,version:x.version,created:x.created})),
      recordListing:'LATEST_20_SUMMARIES; full history is available in the Science view',
      kernels:['python','r'].map(language=>{const {namespace,...state}=this.kernelStatus(scope,language);return state;}),
      researchFocus:this.store.list(scope.project,'continuation',20).filter(x=>x.session===scope.session&&x.status==='READY').map(({id,artifactId,question})=>({id,artifactId,question})),
      connectors: catalog().map(({group,title})=>({group,title})), scienceEvidence:this.config.scienceEvidence, reviewer: { enabled: this.config.reviewerEnabled, model: this.config.reviewerModel,policy:this.config.reviewPolicy,migration:this.config.reviewMigration },
      computeBackends:this.compute.list(),executionTarget:this.windowsRuntime.info(scope), capabilities: { execution: 'MANAGED_PYTHON_R_PROJECT_GRANTS', dependencies: 'DECLARED_INPUTS_ONLY', remote: 'SSH_SLURM_COLAB_CONTROLLED_ADAPTERS', scientificValidation: 'NOT_IMPLIED' },
      gettingStarted: ['检索一个问题的原始文献并保存证据', '分析工作区数据并生成可复查的图表', '核查已有结论与统计设计'] };
  }
  async snapshot(scope, fs, args, signal) {
    const path = bounded(args.path, 4096);
    if (isAbsolute(path) || path.split(/[\\/]/).includes('..')) fail('SCIENCE_RELATIVE_WORKSPACE_PATH_REQUIRED');
    const root = await fs.resolve(scope.root, { signal }); const target = await fs.resolve(path, { cwd: scope.root, signal });
    if (!fs.contains(root, target)) fail('SCIENCE_PATH_OUTSIDE_WORKSPACE');
    const bytes = await fs.readBytes(target, signal, 32 * 1024 * 1024);
    const types = { '.csv': 'text/csv', '.tsv': 'text/tab-separated-values', '.md': 'text/markdown', '.txt': 'text/plain', '.json': 'application/json', '.py': 'text/x-python', '.r': 'text/plain', '.png': 'image/png', '.pdf': 'application/pdf', '.svg': 'image/svg+xml', '.tiff':'image/tiff', '.tif':'image/tiff', '.pdb': 'text/plain', '.cif': 'text/plain' };
    return this.store.artifact(scope, { ...args, name: args.name ?? path, bytes, mediaType: types[extname(path).toLowerCase()] ?? 'application/octet-stream', source: { kind: 'workspace', path } });
  }
  kernelStatus(scope, language) { return {...this.kernels.inspect(scope,language),owner:this.store.kernelOwner(scope,language)}; }
  checkControl(scope, language, actor='agent') {
    if(['science-review','science-evidence'].includes(this.ctx.sessions.get(scope.session)?.header?.agentPreset))fail('SCIENCE_LEGACY_READ_ONLY_SCOPE');
    if (actor!=='user' && this.store.kernelOwner(scope,language)==='user') fail('SCIENCE_KERNEL_CONTROLLED_BY_USER');
  }
  async continueFrom(scope, {artifactId,question,mode='current'}) {
    const artifact=this.store.get(artifactId,scope.project,'artifact');
    bounded(question,4000);if(!question.trim())fail('SCIENCE_RESEARCH_QUESTION_REQUIRED');
    if(!['current','fork'].includes(mode))fail('SCIENCE_CONTINUATION_MODE_INVALID');
    const pending=this.store.create('continuation',scope,{artifactId,sha256:artifact.sha256,question,mode,status:'PREPARING',sourceSession:scope.session});
    try {
      let targetScope=scope;
      if(mode==='fork') {
        const child=await this.ctx.sessionController.fork({sessionId:scope.session});
        // Record the fork before resuming it, so a failed activation remains recoverable.
        this.store.update(pending.id,scope.project,{targetSession:child.sessionId});
        await this.ctx.sessionController.resolveAgent(child.sessionId);
        targetScope=this.scope(child.sessionId);
        if(targetScope.project!==scope.project)fail('SCIENCE_FORK_WORKSPACE_CHANGED');
        this.store.update(pending.id,scope.project,{status:'FORKED'});
      }
      const data={artifactId,sha256:artifact.sha256,question,mode,status:'READY',sourceSession:scope.session,targetSession:targetScope.session,parentContinuation:mode==='fork'?pending.id:null,kernelState:mode==='fork'?'COLD':'EXISTING_SESSION',files:'SHARED_WORKSPACE',modelRequest:'NOT_SENT'};
      const record=mode==='fork'?this.store.create('continuation',targetScope,data):this.store.update(pending.id,scope.project,data);
      return {record,workbench:`/science?session=${encodeURIComponent(targetScope.session)}&focus=${encodeURIComponent(artifactId)}`,contextTool:'science_artifact_context',next:'Open the continuation and state the next research instruction. No model request or replay was started.'};
    }catch(error){this.store.update(pending.id,scope.project,{status:'FAILED',error:String(error.message).slice(0,1000)});throw error;}
  }
  async startRun(scope, fs, args, actor='agent') {
    this.workflows.assertWritable(scope,args.workflowId);this.checkControl(scope,args.language,actor);
    return this.compute.startRun(scope,args,actor);
  }
  async publicQuery(scope, args, signal) {
    const calls=this.store.all(scope.project,'public-query-call').filter(c=>c.session===scope.session);
    const logs=this.store.all(scope.project,'search-log').filter(c=>c.session===scope.session);
    if(calls.length>=this.config.scienceEvidence.maxPublicCalls||logs.reduce((n,l)=>n+(l.recordsReturned??0),0)+(args.params?.limit??10)>this.config.scienceEvidence.maxPublicRecords)fail('SCIENCE_PUBLIC_QUERY_BUDGET_EXHAUSTED');
    if(args.params?.cursorMark&&logs.some(l=>l.database===args.group&&l.exactQuery===args.params.query&&l.pagination.cursorMark===args.params.cursorMark))fail('SCIENCE_PUBLIC_QUERY_REPEATED_CURSOR');
    this.store.create('public-query-call',scope,{group:args.group,operation:args.operation});
    const result = await query(args, { signal });
    const artifact = this.store.artifact(scope, { name: `${args.group}/${args.operation}/${result.requestHash.slice(0, 12)}`, bytes: Buffer.from(result.body), mediaType: result.contentType, source: result.provenance });
    const metadata=result.metadata;
    const index=this.config.scienceEvidence.enabled?sourceIndex(this.store,scope,{artifactId:artifact.id},this.config.scienceEvidence):{sourceIds:[],warnings:['SCIENCE_EVIDENCE_DISABLED']};
    const log=this.store.createDomain('search-log',scope,{database:args.group,operation:args.operation,exactQuery:args.params?.query??'',queryTranslation:metadata.queryTranslation??null,searchedFields:'AS_QUERY_SPECIFIED',aliases:[],executedAt:now(),requestedLimit:args.params?.limit??10,pagination:metadata.pagination??{},pageOrdinal:logs.filter(l=>l.database===args.group&&l.exactQuery===args.params?.query).length+1,totalHits:metadata.totalHits,recordsReturned:metadata.recordsReturned,resultArtifactId:artifact.id,sourceIds:this.store.all(scope.project,'source-index').find(i=>i.rawArtifactId===artifact.id)?.sourceIds??[],coverageStatus:metadata.coverageStatus,stoppingReason:metadata.stoppingReason});
    return {artifactId:artifact.id,rawArtifactId:artifact.id,source:result.provenance,sha256:artifact.sha256,...textWindow(result.body,{limit:this.config.scienceEvidence.textWindowUnits}),sourceIds:index.sourceIds,searchLogId:log.id,...metadata,indexSummary:index.indexSummary,indexWarnings:index.warnings,readHint:'science_artifact_read offset/limit; science_source_index cursor/limit; preview is not screening',scientificSupport:'NOT_ASSESSED'};
  }
  evidence(scope,operation,args) {
    if(!this.config.scienceEvidence.enabled)fail('SCIENCE_EVIDENCE_DISABLED');
    const operations={sourceIndex,findArtifact,spanRegister,claimRegister,gapRegister,searchScreen,synthesisRegister,synthesisFinalize};
    if(!operations[operation])fail('SCIENCE_EVIDENCE_OPERATION_INVALID');
    return operations[operation](this.store,scope,args,this.config.scienceEvidence);
  }
  readArtifact(scope,args){return readArtifact(this.store,scope,args,this.config.scienceEvidence);}
  async review(scope,args,signal,budgetContext){const config={...this.config,authorizeReviewPayload:payload=>this.compute.authorizeModelPayload(scope,payload,'reviewer:'+this.config.reviewerProvider+'/'+this.config.reviewerModel)};const payload=await review(this.ctx,this.store,scope,config,args,signal,true);config.authorizeReviewPayload(payload);const done=this.reviewBudget.invoke(scope,args,signal,(sc,a,sg,metadata)=>review(this.ctx,this.store,sc,config,{...a,...metadata},sg),budgetContext);this.tasks.add(done);done.finally(()=>this.tasks.delete(done)).catch(()=>{});return done;}
  export(scope, runId) {
    const run = this.store.get(runId, scope.project, 'run');
    const cells = [...(run.priorCells ?? []), { code: run.code, cellId: run.cellId }];
    const replayInputs=[...new Set([...(run.priorCells??[]).flatMap(c=>c.inputs??[]),...(run.inputs??[])])];
    const artifacts = [...new Set([...replayInputs, ...(run.outputs ?? [])])].map(id => this.store.get(id, scope.project, 'artifact'));
    return { format: 'science-reproduction-bundle/1', captured: now(), run, cells, replayInputs, computeEvidence:this.compute?.evidenceSnapshot(scope,run.computeJobIds??[])??{status:'NOT_AVAILABLE_LEGACY_RECORD'},artifacts, blobs: artifacts.map(a => ({ sha256: a.sha256, base64: this.store.readBlob(a.sha256).toString('base64') })),
      reproducibility: 'NOT_RUN', caveats: ['Exact submitted cells, including earlier failed cells, are recorded; external reads and hidden mutable inputs may be missing.', 'Package versions describe the observed runtime, not a complete environment lock.', 'Re-run in a new directory and compare outputs before claiming reproduction.'] };
  }
}
export default ScienceWorkbench;
