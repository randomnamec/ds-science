import { schemas,validate } from './contracts.mjs';
import { DatabaseSync } from 'node:sqlite';
import { mkdirSync, writeFileSync, readFileSync, lstatSync, realpathSync, chmodSync, unlinkSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createHash, randomUUID } from 'node:crypto';
import { authorizationTerms, validateAuthorization } from './workflow.mjs';
import { blobLimit, inspectExternal } from './artifact-files.mjs';

export const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const now = () => new Date().toISOString();
export function fail(code) { const error = new Error(code); error.code = code; throw error; }
export function bounded(value, max = 65536) { if (typeof value !== 'string' || Buffer.byteLength(value) > max) fail('SCIENCE_TEXT_LIMIT'); return value; }
export class Store {
  recordObservers = new Set();
  observeRecords(observer) { this.recordObservers.add(observer); return () => this.recordObservers.delete(observer); }
  recordChanged(operation, record, actor) {
    for (const observer of this.recordObservers) {
      const result=observer({operation,record,actor});
      if(result&&typeof result.then==='function')fail('SCIENCE_ASYNC_RECORD_OBSERVER_DENIED');
    }
  }
  transactionDepth = 0;
  transaction(operation) {
    if(operation.constructor?.name==='AsyncFunction')fail('SCIENCE_ASYNC_TRANSACTION_DENIED');
    const savepoint = `science_${this.transactionDepth}`;
    this.db.exec(`SAVEPOINT ${savepoint}`);
    this.transactionDepth++;
    try {
      const result = operation();
      if (result && typeof result.then === 'function') fail('SCIENCE_ASYNC_TRANSACTION_DENIED');
      this.db.exec(`RELEASE ${savepoint}`);
      return result;
    } catch (error) {
      this.db.exec(`ROLLBACK TO ${savepoint}; RELEASE ${savepoint}`);
      throw error;
    } finally { this.transactionDepth--; }
  }
  constructor(root) {
    this.root = resolve(root);
    mkdirSync(this.root, { recursive: true, mode: 0o700 });
    if (lstatSync(this.root).isSymbolicLink() || realpathSync(this.root) !== this.root) fail('SCIENCE_UNSAFE_STORAGE');
    this.lockPath=join(this.root,'owner.json');this.lockToken=randomUUID();
    const owner=JSON.stringify({pid:process.pid,token:this.lockToken});
    try{writeFileSync(this.lockPath,owner,{flag:'wx',mode:0o600});}
    catch(error){
      if(error.code!=='EEXIST')throw error;
      const stat=lstatSync(this.lockPath);if(!stat.isFile()||stat.isSymbolicLink()||stat.size>1000)fail('SCIENCE_UNSAFE_STORAGE_LOCK');
      const priorText=readFileSync(this.lockPath,'utf8');const prior=JSON.parse(priorText);
      if(!Number.isSafeInteger(prior.pid)||prior.pid<1)fail('SCIENCE_UNSAFE_STORAGE_LOCK');
      try{process.kill(prior.pid,0);fail('SCIENCE_STORAGE_ALREADY_IN_USE');}catch(e){if(e.code!=='ESRCH')throw e;}
      if(readFileSync(this.lockPath,'utf8')!==priorText)fail('SCIENCE_STORAGE_LOCK_CHANGED');
      unlinkSync(this.lockPath);writeFileSync(this.lockPath,owner,{flag:'wx',mode:0o600});
    }
    this.blobs = join(this.root, 'blobs'); mkdirSync(this.blobs, { mode: 0o700, recursive: true });
    const dbPath = join(this.root, 'science.sqlite');
    try { if (lstatSync(dbPath).isSymbolicLink()) fail('SCIENCE_UNSAFE_STORAGE'); } catch (e) { if (e.code !== 'ENOENT') throw e; }
    this.db = new DatabaseSync(dbPath); chmodSync(dbPath, 0o600);
    this.db.exec(`PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;
      CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, kind TEXT NOT NULL, project TEXT NOT NULL, session TEXT NOT NULL, data TEXT NOT NULL, created TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS record_scope ON records(project,kind,created);
      CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, project TEXT NOT NULL, session TEXT NOT NULL, at TEXT NOT NULL, type TEXT NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL);
      PRAGMA user_version=1;`);
    for (const row of this.db.prepare("SELECT * FROM records WHERE kind='run'").all()) {
      const data = JSON.parse(row.data);
      if (data.status === 'RUNNING' || data.status === 'QUEUED') this.update(row.id, row.project, data.computeJobIds?.length?{status:'HOST_DETACHED',error:'Host restarted; reconcile durable compute jobs; no replay'}:{ status: 'INTERRUPTED', error: 'Host restarted; process result unknown', ended: now() }, 'recovery');
    }
    for (const row of this.db.prepare("SELECT * FROM records WHERE kind IN ('review','continuation','plot-service','review-schedule','review-budget','plot-spec','classroom-turn','classroom-execution')").all()) {
      const data=JSON.parse(row.data);
      if ((['review','plot-service','review-schedule','review-budget','plot-spec'].includes(row.kind)&&['RUNNING','STARTING','QUEUED'].includes(data.status))||(row.kind==='continuation'&&data.status==='PREPARING')||(['classroom-turn','classroom-execution'].includes(row.kind)&&['RUNNING','SUBMITTING'].includes(data.status))) this.update(row.id,row.project,{status:'INTERRUPTED',error:'Host restarted before the result was recorded'},'recovery');
    }
  }
  close() { this.db.close();if(JSON.parse(readFileSync(this.lockPath,'utf8')).token===this.lockToken)unlinkSync(this.lockPath); }
  event(project, session, type, id, data) {
    this.db.prepare('INSERT INTO events(project,session,at,type,record_id,payload) VALUES(?,?,?,?,?,?)').run(project, session, now(), type, id, JSON.stringify(data));
  }
  create(kind, scope, data, id = `${kind}-${randomUUID()}`) {
    return this.transaction(() => {
    const created = now();
    this.db.prepare('INSERT INTO records VALUES(?,?,?,?,?,?)').run(id, kind, scope.project, scope.session, JSON.stringify(data), created);
    this.event(scope.project, scope.session, `${kind}.created`, id, data);
    const record={ ...data, id, kind, project: scope.project, session: scope.session, created };
    this.recordChanged('created',record);
    return record;
    });
  }
  get(id, project, kind) {
    const row = this.db.prepare('SELECT * FROM records WHERE id=? AND project=?').get(id, project);
    if (!row) fail('SCIENCE_RECORD_NOT_FOUND');
    if(kind&&row.kind!==kind)fail(`SCIENCE_RECORD_TYPE_INVALID: expected ${kind}, received ${row.kind}; use science_record to inspect links, then supply the declared ID type`);
    return { ...JSON.parse(row.data), id: row.id, kind: row.kind, project: row.project, session: row.session, created: row.created };
  }
  all(project, kind) {
    return this.db.prepare('SELECT * FROM records WHERE project=? AND kind=? ORDER BY rowid').all(project,kind).map(row=>({...JSON.parse(row.data),id:row.id,kind:row.kind,project:row.project,session:row.session,created:row.created}));
  }
  createDomain(kind,scope,data) {
    for(const field of ['id','project','session','kind','created','hash','reviewedBy','evidenceStatus'])if(field in data)fail(`SCIENCE_SERVER_FIELD_DENIED:${field}`);
    const record={schemaVersion:'science-evidence-v2',...data};
    if(['source','search-log'].includes(kind))validate(schemas[kind],record);
    return this.create(kind,scope,record);
  }
  list(project, kind, limit = 200) {
    return this.db.prepare('SELECT * FROM records WHERE project=? AND (? IS NULL OR kind=?) ORDER BY rowid DESC LIMIT ?').all(project, kind ?? null, kind ?? null, Math.min(limit, 2000))
      .map(row => ({ ...JSON.parse(row.data), id: row.id, kind: row.kind, project: row.project, session: row.session, created: row.created }));
  }
  update(id, project, patch, actor = 'agent') {
    return this.transaction(() => {
    const current = this.get(id, project);
    if(current.kind==='compute-revocation-control'&&!['trusted-compute','trusted-monitor'].includes(actor))fail('SCIENCE_TRUSTED_REVOCATION_CONTROL_REQUIRED');
    if(['compute-remote-artifact','compute-plan','compute-code','compute-code-review','compute-grant','compute-grant-request','compute-backend-request','compute-data-label','compute-revocation','artifact','source','source-index','evidence-span','claim','search-log','search-gap','screening','synthesis','synthesis-check','plot-revision','image-recipe','analysis-recipe','analysis-result','version-decision','figure-reference','figure-recipe','figure-data-contract','figure-build','figure-source-attempt','figure-source-resolution','figure-validation','figure-repair','figure-digitization'].includes(current.kind))fail('SCIENCE_IMMUTABLE_RECORD_CREATE_REVISION');
    if(current.kind==='finding'&&patch.status==='RESOLVED'&&actor!=='reviewer')fail('SCIENCE_REVIEWER_RESOLUTION_REQUIRED');
    const { id: _i, kind, project: _p, session, created: _c, ...data } = current;
    const next = { ...data, ...patch, updated: now() };
    this.db.prepare('UPDATE records SET data=? WHERE id=? AND project=?').run(JSON.stringify(next), id, project);
    this.event(project, session, `${kind}.updated`, id, { actor, patch });
    const record=this.get(id, project);
    this.recordChanged('updated',record,actor);
    return record;
    });
  }
  blob(bytes) {
    if (bytes.byteLength > 32 * 1024 * 1024) fail('SCIENCE_ARTIFACT_LIMIT_32MB');
    const sha256 = hash(bytes); const target = join(this.blobs, sha256);
    try { writeFileSync(target, bytes, { flag: 'wx', mode: 0o600 }); } catch (e) { if (e.code !== 'EEXIST') throw e; }
    if (hash(readFileSync(target)) !== sha256) fail('SCIENCE_BLOB_CORRUPT');
    return { sha256, bytes: bytes.byteLength };
  }
  readBlob(sha256) {
    if (!/^[a-f0-9]{64}$/.test(sha256)) fail('SCIENCE_INVALID_HASH');
    const bytes = readFileSync(join(this.blobs, sha256));
    if (hash(bytes) !== sha256) fail('SCIENCE_BLOB_CORRUPT');
    return bytes;
  }
  verifyArtifact(artifact) {
    if (artifact.storage?.kind === 'external') return inspectExternal(artifact.storage, { expected:artifact });
    this.readBlob(artifact.sha256);
    return { sha256:artifact.sha256, bytes:artifact.bytes };
  }
  readArtifactBytes(artifact, { maxBytes = blobLimit } = {}) {
    if (artifact.storage?.kind !== 'external') return this.readBlob(artifact.sha256).subarray(0,maxBytes);
    return inspectExternal(artifact.storage, { expected:artifact, maxBytes }).prefix;
  }
  exportArtifacts(artifacts) {
    for (const a of artifacts) this.verifyArtifact(a);
    return { blobs:artifacts.filter(a=>a.storage?.kind!=='external').map(a=>({sha256:a.sha256,base64:this.readBlob(a.sha256).toString('base64')})),
      externalInputs:artifacts.filter(a=>a.storage?.kind==='external').map(a=>({id:a.id,sha256:a.sha256,bytes:a.bytes,storage:a.storage,availability:'REQUIRES_ORIGINAL_FILE_AND_HASH_VERIFICATION'})) };
  }
  artifactFreshness(project) {
    const artifacts=this.all(project,'artifact'), byId=new Map(artifacts.map(a=>[a.id,a])), latest=new Map(), cache=new Map();
    for(const a of artifacts)latest.set(a.name,a);
    const visit=a=>{
      if(cache.has(a.id))return cache.get(a.id);
      const stale=new Map();cache.set(a.id,[]);
      for(const id of a.inputs??[]){const input=byId.get(id);if(!input)continue;const current=latest.get(input.name);
        // A newer downstream version may explicitly depend on its own prior version.
        if(current.version>input.version&&current.id!==a.id)stale.set(id,{id,name:input.name,version:input.version,latestId:current.id,latestVersion:current.version});
        for(const dependency of visit(input))if(dependency.latestId!==a.id)stale.set(dependency.id,dependency);
      }
      const result=[...stale.values()];cache.set(a.id,result);return result;
    };
    return new Map(artifacts.map(a=>{const staleInputs=visit(a);return [a.id,{status:staleInputs.length?'STALE_INPUT':'SAVED',staleInputs}];}));
  }
  artifact(scope, { name, bytes, external, mediaType = 'application/octet-stream', source = null, inputs = [], runId = null, notes = '' }) {
    bounded(name, 300); bounded(notes);
    if (runId) this.get(runId, scope.project, 'run');
    const deps = inputs.map(id => this.get(id, scope.project, 'artifact').id);
    const latest=this.db.prepare("SELECT id,data FROM records WHERE project=? AND kind='artifact' AND json_extract(data,'$.name')=? ORDER BY rowid DESC LIMIT 1").get(scope.project,name);
    const previous=latest?{...JSON.parse(latest.data),id:latest.id}:null;
    if(external&&(!/^[a-f0-9]{64}$/.test(external.sha256)||!Number.isSafeInteger(external.bytes)||external.bytes<=blobLimit||external.storage?.kind!=='external'))fail('SCIENCE_EXTERNAL_REFERENCE_INVALID');
    return this.create('artifact', scope, { name, ...(external??this.blob(bytes)), mediaType, source, inputs: deps, runId, notes,
      version: (previous?.version ?? 0) + 1, previous: previous?.id ?? null, dependencyCapture: 'DECLARED_INPUTS_ONLY' });
  }
  annotate(scope, args) {
    const artifact = this.get(args.artifactId, scope.project, 'artifact');
    if (artifact.sha256 !== args.sha256) fail('SCIENCE_ANNOTATION_VERSION_MISMATCH');
    return this.create('annotation', scope, { artifactId: artifact.id, sha256: artifact.sha256, anchor: bounded(args.anchor, 2000), text: bounded(args.text, 8000), status: 'OPEN' });
  }
  claimRepair(scope, findingId, artifactId, explanation) {
    const finding = this.get(findingId, scope.project, 'finding');
    if (finding.status === 'RESOLVED') fail('SCIENCE_FINDING_ALREADY_RESOLVED');
    this.get(artifactId, scope.project, 'artifact');
    return this.update(findingId, scope.project, { status: 'CLAIMED_FIXED', repairArtifactId: artifactId, explanation: bounded(explanation, 8000) });
  }
  decidePlan(scope, id, approved) {
    const plan = this.get(id, scope.project, 'plan');
    if (plan.session !== scope.session) fail('SCIENCE_PLAN_SESSION_MISMATCH');
    if (approved && plan.authorization) validateAuthorization(plan.authorization);
    return this.update(plan.id, scope.project, { status: approved ? 'APPROVED' : 'REJECTED', approvedTermsHash: approved ? authorizationTerms(plan) : null, decidedBy: 'user' }, 'user');
  }
  checkPlan(scope, id, required = false) {
    if (!id) { if (required) fail('SCIENCE_APPROVED_PLAN_REQUIRED'); return; }
    const plan = this.get(id, scope.project, 'plan');
    if (plan.session !== scope.session) fail('SCIENCE_PLAN_SESSION_MISMATCH');
    if (plan.status === 'REJECTED' || ((required || plan.requiresApproval) && plan.status !== 'APPROVED')) fail('SCIENCE_PLAN_NOT_APPROVED');
    return plan;
  }
  authorize(scope, id, operation, required = false) {
    const plan = this.checkPlan(scope, id, required);
    if (!plan || (!required && !plan.requiresApproval && !plan.authorization)) return;
    if (plan.status !== 'APPROVED') fail('SCIENCE_PLAN_NOT_APPROVED');
    const grant = validateAuthorization(plan.authorization);
    if (plan.approvedTermsHash !== authorizationTerms(plan)) fail('SCIENCE_AUTHORIZATION_TERMS_CHANGED');
    if (grant.action !== operation.action || grant.resource !== operation.resource) fail('SCIENCE_AUTHORIZATION_RESOURCE_MISMATCH');
    for (const field of ['inputs','outputs']) if ((operation[field] ?? []).some(x => !grant[field].includes(x))) fail('SCIENCE_AUTHORIZATION_OBJECT_MISMATCH');
    if ((operation.timeoutMs ?? 120000) > grant.maxRuntimeMs) fail('SCIENCE_AUTHORIZATION_RUNTIME_EXCEEDED');
    if (grant.action === 'endpoint' && grant.payloadHash !== operation.payloadHash) fail('SCIENCE_AUTHORIZATION_PAYLOAD_MISMATCH');
    const used = plan.authorizationUsed ?? 0;
    if (used >= grant.maxCalls) fail('SCIENCE_AUTHORIZATION_EXHAUSTED');
    // Synchronous check-and-consume under the single-host store lock. A failed attempt
    // remains consumed; retrying an external action is a new authorized attempt.
    this.update(plan.id, scope.project, { authorizationUsed:used + 1 }, 'authorization');
    this.event(scope.project, scope.session, 'authorization.consumed', plan.id, operation);
  }
  artifactContext(scope, id) {
    const artifact = this.get(id, scope.project, 'artifact');
    const rows = this.db.prepare(`SELECT * FROM records WHERE project=? AND (
      (kind='annotation' AND json_extract(data,'$.artifactId')=?) OR
      (kind='review' AND EXISTS(SELECT 1 FROM json_each(records.data,'$.artifactIds') WHERE value=?)) OR
      (kind='finding' AND (json_extract(data,'$.repairArtifactId')=? OR EXISTS(SELECT 1 FROM json_each(records.data,'$.evidenceIds') WHERE value=?)))
    ) ORDER BY rowid DESC LIMIT 21`).all(scope.project,id,id,id,id);
    const linked = rows.slice(0,20).map(r=>{const d=JSON.parse(r.data);return Object.fromEntries(Object.entries({id:r.id,kind:r.kind,status:d.status,verdict:d.verdict,artifactId:d.artifactId,sha256:d.sha256,anchor:d.anchor?.slice(0,160),text:d.text?.slice(0,500),summary:d.summary?.slice(0,500),issue:d.issue?.slice(0,500),repair:d.repair?.slice(0,500),evidenceIds:d.evidenceIds,repairArtifactId:d.repairArtifactId,verifiedBy:d.verifiedBy}).filter(([,v])=>v!==undefined));});
    const run = artifact.runId ? this.get(artifact.runId, scope.project, 'run') : null;
    let generatingCompute=null;
    if(artifact.source?.kind==='managed-compute'){
      try{
        const job=this.get(artifact.source.job_id,scope.project,'compute-job');
        const plan=this.get(job.plan_id,scope.project,'compute-plan');
        const code=this.get(plan.spec.code_id,scope.project,'compute-code');
        if(!job.outputs?.includes(artifact.id)||artifact.source.spec_hash!==job.spec_hash||artifact.source.backend_id!==job.backend_id||
          plan.spec_hash!==job.plan_hash||plan.spec.backend_id!==job.backend_id||code.code_hash!==plan.spec.code_hash||hash(code.code)!==code.code_hash)
          fail('SCIENCE_ARTIFACT_COMPUTE_LINEAGE_MISMATCH');
        generatingCompute={kind:'managed-compute',jobId:job.id,status:job.status,backendId:job.backend_id,
          collectionStatus:job.collection_status??null,terminationConfirmed:job.termination_confirmed??false,
          planId:plan.id,specHash:job.spec_hash,codeId:code.id,codeHash:code.code_hash,language:code.language,
          codePreview:code.code.slice(0,4000),codeTruncated:code.code.length>4000,
          environment:plan.spec.environment?.locked??null,scientificReview:job.scientific_review??'NOT_RUN'};
      }catch{
        generatingCompute={kind:'managed-compute',status:'UNRESOLVED',reason:'GENERATOR_RECORDS_NOT_VERIFIED'};
      }
    }
    const scientific=this.db.prepare("SELECT id,kind FROM records WHERE project=? AND kind IN ('source','evidence-span','synthesis') AND (json_extract(data,'$.rawArtifactId')=? OR json_extract(data,'$.textArtifactId')=? OR json_extract(data,'$.reportArtifactId')=?)").all(scope.project,id,id,id);
    return { artifact, scientificLinks:scientific, inputs:artifact.inputs.map(id=>{const a=this.get(id,scope.project,'artifact');return {id:a.id,name:a.name,version:a.version,sha256:a.sha256};}),
      generatingRun:run ? {id:run.id,status:run.status,language:run.language,codePreview:run.code.slice(0,4000),codeTruncated:run.code.length>4000,environment:run.environment,dependencyCapture:run.dependencyCapture} : null,
      generatingCompute,linkedRecords:linked, linkedRecordsTruncated:rows.length>20, linkedRecordsArePreviews:true,reproducibility:run?.reproducibility??'NOT_RUN' };
  }
  kernelOwner(scope, language) {
    const row = this.db.prepare("SELECT data FROM records WHERE project=? AND session=? AND kind='kernel-control' AND json_extract(data,'$.language')=? ORDER BY rowid DESC LIMIT 1").get(scope.project,scope.session,language);
    return row ? JSON.parse(row.data).owner : 'agent';
  }
  setKernelOwner(scope, language, owner) {
    if (!['python','r'].includes(language) || !['user','agent'].includes(owner)) fail('SCIENCE_KERNEL_CONTROL_INVALID');
    return this.create('kernel-control',scope,{language,owner,decidedBy:'user'});
  }
  recovery(scope) {
    const rows = this.db.prepare(`SELECT id,kind,session,data FROM records WHERE project=? AND (
      (kind='run' AND json_extract(data,'$.status') IN ('QUEUED','RUNNING','INTERRUPTED','FAILED')) OR
      (kind='review' AND json_extract(data,'$.status') IN ('RUNNING','INTERRUPTED')) OR
      (kind='finding' AND json_extract(data,'$.status')!='RESOLVED') OR
      (kind='plan' AND json_extract(data,'$.status')='AWAITING_APPROVAL') OR
      (kind='compute-job' AND json_extract(data,'$.status') NOT IN ('COMPLETED','FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY','PREEMPTED','BACKEND_TERMINATED')) OR
      (kind='remote-job' AND json_extract(data,'$.status') NOT IN ('COMPLETED','CANCELLED','FAILED')) OR
      (kind='continuation' AND json_extract(data,'$.status') IN ('READY','FAILED','INTERRUPTED')) OR (kind='synthesis' AND NOT EXISTS(SELECT 1 FROM records c WHERE c.project=records.project AND c.kind='synthesis-check' AND json_extract(c.data,'$.synthesisId')=records.id))
    ) ORDER BY rowid DESC LIMIT 101`).all(scope.project);
    const actions = {synthesis:'FINALIZE_FIXED_REPORT_WITH_ACCURATE_REVIEW_STATUS',run:'INSPECT_CODE_AND_OUTPUTS_BEFORE_REPLAY',review:'RECHECK_REVIEW_RESULT',finding:'VERIFY_REPAIR_WITH_EVIDENCE',plan:'USER_DECISION', 'compute-job':'RECONCILE_MANAGED_JOB_NO_RESUBMIT','remote-job':'RECHECK_REMOTE_STATUS',continuation:'CONTINUE_FROM_PINNED_ARTIFACT'};
    const cursor = this.db.prepare('SELECT MAX(seq) AS seq FROM events WHERE project=?').get(scope.project).seq ?? 0;
    return {cursor, automaticReplay:false, kernelRestoration:'NEW_HOST_HAS_NO_LIVE_VARIABLES', truncated:rows.length>100,
      items:rows.slice(0,100).map(r=>{const d=JSON.parse(r.data);return {id:r.id,kind:r.kind,session:r.session,status:d.status,label:String(d.name??d.title??d.question??d.issue??d.language??d.remoteId??r.id).slice(0,200),next:actions[r.kind]};})};
  }
}
