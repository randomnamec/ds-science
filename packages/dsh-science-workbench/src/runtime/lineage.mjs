import { AsyncLocalStorage } from 'node:async_hooks';
import { randomUUID } from 'node:crypto';
import { fail, now } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';

const terminal=new Set(['COMPLETED','FAILED','CANCELLED','NOT_DISPATCHED','INTERRUPTED']);
const argsHash=value=>{
  if(typeof value==='string'){try{return payloadHash(JSON.parse(value));}catch{}}
  return payloadHash(value??null);
};
const toolRow=row=>row?{id:row.id,runId:row.run_id,modelRequestId:row.request_id,parentToolId:row.parent_id,
  nativeSeq:row.native_seq,callId:row.call_id,name:row.name,argumentsHash:row.args_hash,status:row.status,
  dispatchEntered:!!row.dispatched,created:row.created,...JSON.parse(row.data)}:null;

/** Correlate existing native dispatch and Store records; never execute or authorize work. */
export class RunLineage {
  constructor(runtime) {
    this.runtime=runtime;this.journal=runtime.journal;this.store=runtime.service.store;this.db=this.store.db;
    this.context=new AsyncLocalStorage();this.executions=new Map();
    this.store.transaction(()=>{
      this.db.exec(`
        CREATE TABLE IF NOT EXISTS runtime_tool_origins (
          request_id TEXT NOT NULL REFERENCES runtime_model_requests(id), call_id TEXT NOT NULL,
          name TEXT NOT NULL, args_hash TEXT NOT NULL, PRIMARY KEY(request_id,call_id));
        CREATE TABLE IF NOT EXISTS runtime_tool_calls (
          id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES runtime_runs(id),request_id TEXT REFERENCES runtime_model_requests(id),
          parent_id TEXT REFERENCES runtime_tool_calls(id),native_seq INTEGER,call_id TEXT NOT NULL,name TEXT NOT NULL,args_hash TEXT NOT NULL,
          status TEXT NOT NULL CHECK(status IN ('ANNOUNCED','PREPARED','RUNNING','COMPLETED','FAILED','CANCELLED','NOT_DISPATCHED','INTERRUPTED')),
          dispatched INTEGER NOT NULL DEFAULT 0,data TEXT NOT NULL CHECK(json_valid(data)),created TEXT NOT NULL,UNIQUE(run_id,native_seq));
        CREATE INDEX IF NOT EXISTS runtime_tool_match ON runtime_tool_calls(run_id,call_id,name,args_hash);
        CREATE TABLE IF NOT EXISTS runtime_record_links (
          run_id TEXT NOT NULL REFERENCES runtime_runs(id),record_id TEXT NOT NULL REFERENCES records(id),
          owner INTEGER NOT NULL CHECK(owner IN (0,1)),created TEXT NOT NULL,PRIMARY KEY(run_id,record_id));
        CREATE TABLE IF NOT EXISTS runtime_edges (
          seq INTEGER PRIMARY KEY,run_id TEXT NOT NULL REFERENCES runtime_runs(id),from_kind TEXT NOT NULL,from_id TEXT NOT NULL,
          to_kind TEXT NOT NULL,to_id TEXT NOT NULL,relation TEXT NOT NULL,data TEXT NOT NULL CHECK(json_valid(data)),at TEXT NOT NULL,
          UNIQUE(run_id,from_kind,from_id,to_kind,to_id,relation));
        CREATE INDEX IF NOT EXISTS runtime_edge_scope ON runtime_edges(run_id,seq);
      `);
      for(const table of ['runtime_tool_origins','runtime_record_links','runtime_edges'])for(const operation of ['UPDATE','DELETE'])
        this.db.exec(`CREATE TRIGGER IF NOT EXISTS ${table}_no_${operation.toLowerCase()} BEFORE ${operation} ON ${table}
          BEGIN SELECT RAISE(ABORT,'SCIENCE_RUNTIME_LINEAGE_IMMUTABLE'); END;`);
      this.db.prepare('INSERT OR IGNORE INTO runtime_schema VALUES(2,?)').run(now());
      this.interrupt('HOST_RESTARTED');
    });
    this.release=this.store.observeRecords(change=>this.recordChanged(change));
  }
  edge(scope,runId,fromKind,fromId,toKind,toId,relation,data={}) {
    this.journal.get(scope,runId);
    const result=this.db.prepare(`INSERT OR IGNORE INTO runtime_edges(run_id,from_kind,from_id,to_kind,to_id,relation,data,at)
      VALUES(?,?,?,?,?,?,?,?)`).run(runId,fromKind,fromId,toKind,toId,relation,JSON.stringify(data),now());
    if(result.changes)this.journal.append(scope,runId,'lineage.linked',{fromKind,fromId,toKind,toId,relation});
  }
  model(scope,runId,requestId) {
    const binding=this.current(scope);
    this.edge(scope,runId,binding?.toolId?'tool':'run',binding?.toolId??runId,'model',requestId,'MODEL_REQUEST');
  }
  announce(scope,runId,requestId,block) {
    if(!block.id||!block.name)return;
    const fingerprint=argsHash(block.arguments);
    this.store.transaction(()=>{
      const prior=this.db.prepare('SELECT * FROM runtime_tool_origins WHERE request_id=? AND call_id=?').get(requestId,block.id);
      if(prior){if(prior.name!==block.name||prior.args_hash!==fingerprint)fail('SCIENCE_TOOL_ORIGIN_CONFLICT');return;}
      this.db.prepare('INSERT INTO runtime_tool_origins VALUES(?,?,?,?)').run(requestId,block.id,block.name,fingerprint);
      this.journal.append(scope,runId,'model.tool_announced',{requestId,callId:block.id,name:block.name,argumentsHash:fingerprint});
    });
  }
  origin(runId,callId,name,fingerprint) {
    const candidates=this.db.prepare(`SELECT o.request_id FROM runtime_tool_origins o JOIN runtime_model_requests m ON m.id=o.request_id
      WHERE m.run_id=? AND o.call_id=? AND o.name=? AND o.args_hash=?`).all(runId,callId,name,fingerprint);
    return {requestId:candidates.length===1?candidates[0].request_id:null,
      modelBinding:candidates.length===1?'EXACT_CALL_ID_NAME_ARGUMENTS':candidates.length?'AMBIGUOUS':'NOT_OBSERVED'};
  }
  createTool(scope,runId,{callId,name,arguments:args,nativeSeq=null,parentId=null,status='ANNOUNCED'}) {
    const id='tool-call-'+randomUUID(),fingerprint=argsHash(args),origin=this.origin(runId,callId,name,fingerprint);
    this.db.prepare('INSERT INTO runtime_tool_calls VALUES(?,?,?,?,?,?,?,?,?,?,?,?)')
      .run(id,runId,origin.requestId,parentId,nativeSeq,callId,name,fingerprint,status,0,JSON.stringify({modelBinding:origin.modelBinding}),now());
    this.edge(scope,runId,parentId?'tool':origin.requestId?'model':'run',parentId??origin.requestId??runId,'tool',id,parentId?'NESTED_TOOL':'TOOL_CALL');
    this.journal.append(scope,runId,'tool.'+status.toLowerCase(),{toolId:id,callId,name,nativeSeq,modelBinding:origin.modelBinding});
    return this.tool(scope,id);
  }
  tool(scope,id) {
    const row=this.db.prepare(`SELECT t.* FROM runtime_tool_calls t JOIN runtime_runs r ON r.id=t.run_id
      WHERE t.id=? AND r.project=? AND r.session=?`).get(id,scope.project,scope.session);
    if(!row)fail('SCIENCE_RUNTIME_TOOL_NOT_FOUND');return toolRow(row);
  }
  updateTool(scope,id,status,patch={}) {
    const prior=this.tool(scope,id);
    if(terminal.has(prior.status))return prior;
    this.db.prepare('UPDATE runtime_tool_calls SET status=?,dispatched=?,data=? WHERE id=?')
      .run(status,prior.dispatchEntered||status==='RUNNING'?1:0,JSON.stringify({...JSON.parse(this.db.prepare('SELECT data FROM runtime_tool_calls WHERE id=?').get(id).data),...patch}),id);
    this.journal.append(scope,prior.runId,'tool.'+status.toLowerCase(),{toolId:id,...patch});
    return this.tool(scope,id);
  }
  observe(scope,run,event) {
    if(event.type==='tool/call')this.createTool(scope,run.id,{...event.data,nativeSeq:event.seq});
    if(event.type==='tool/result'){
      const sources=event.sourceEventSeqs??[],message=event.data?.message;
      const candidates=sources.length?this.db.prepare('SELECT * FROM runtime_tool_calls WHERE run_id=? AND native_seq IN (SELECT value FROM json_each(?))')
        .all(run.id,JSON.stringify(sources)):this.db.prepare('SELECT * FROM runtime_tool_calls WHERE run_id=? AND call_id=? AND status IN (\'ANNOUNCED\',\'PREPARED\',\'RUNNING\')')
        .all(run.id,message?.callId??'');
      if(candidates.length===1){
        const t=toolRow(candidates[0]);
        // This is native log evidence, not proof that our around-dispatch hook ran.
        if(!terminal.has(t.status))this.updateTool(scope,t.id,message?.isError?'FAILED':'COMPLETED',{
          resultHash:payloadHash(message??null),outcomeSource:'NATIVE_SESSION_EVENT',nativeResultSeq:event.seq});
        else this.journal.append(scope,run.id,'tool.native_result',{toolId:t.id,nativeResultSeq:event.seq,resultHash:payloadHash(message??null)});
      }
    }
  }
  current(scope) {return this.context.getStore()?.find(b=>b.scope.project===scope.project&&b.scope.session===scope.session);}
  prepare(exec) {
    if(this.runtime.closed)return null;
    const scope=this.runtime.scope(exec.agent?.id);if(!scope)return null;
    if(this.executions.has(exec.token))return this.executions.get(exec.token);
    return this.store.transaction(()=>{
      const parent=this.executions.get(exec.parent),inherited=this.current(scope);
      let run=parent?this.journal.get(scope,parent.runId):inherited?this.journal.get(scope,inherited.runId):this.journal.nativeCurrent(scope),owned=false;
      if(!run){run=this.journal.accept(scope,{requestKey:'tool:'+randomUUID(),input:{callId:exec.callId,name:exec.name},origin:'native_tool'});
        run=this.journal.transition(scope,run.id,'RUNNING');owned=true;}
      const candidates=this.db.prepare("SELECT * FROM runtime_tool_calls WHERE run_id=? AND call_id=? AND name=? AND args_hash=? AND status='ANNOUNCED'")
        .all(run.id,exec.callId,exec.name,argsHash(exec.arguments));
      const call=candidates.length===1?toolRow(candidates[0]):this.createTool(scope,run.id,{...exec,parentId:parent?.toolId??inherited?.toolId??null,status:'PREPARED'});
      if(call.status==='ANNOUNCED')this.updateTool(scope,call.id,'PREPARED');
      const binding={scope,runId:run.id,toolId:call.id,owned};this.executions.set(exec.token,binding);return binding;
    });
  }
  async execute(exec,next) {
    const binding=this.prepare(exec);if(!binding)return next();
    this.store.transaction(()=>this.updateTool(binding.scope,binding.toolId,'RUNNING'));
    return this.context.run([binding],next);
  }
  result(exec,result) {
    if(this.runtime.closed)return;
    const binding=this.prepare(exec);if(!binding)return;
    this.store.transaction(()=>{
      const prior=this.tool(binding.scope,binding.toolId),code=result.error?.info?.code??null;
      const status=exec.signal?.aborted||['ABORTED','ABORTED_BEFORE_DISPATCH'].includes(code)?'CANCELLED':
        !prior.dispatchEntered?'NOT_DISPATCHED':result.isError?'FAILED':'COMPLETED';
      this.updateTool(binding.scope,binding.toolId,status,{resultHash:payloadHash(result),isError:!!result.isError,
        errorCode:typeof code==='string'?code.slice(0,200):null,outcomeSource:'DSH_TOOLS_RESULT'});
      if(binding.owned)this.journal.transition(binding.scope,binding.runId,status==='NOT_DISPATCHED'?'FAILED':status,
        {completionScope:'TOOL_CALL_ONLY; scientific validation is separate'});
    });
    this.executions.delete(exec.token);
  }
  bindings(recordId,project) {
    return this.db.prepare(`SELECT r.id,r.project,r.session FROM runtime_record_links l JOIN runtime_runs r ON r.id=l.run_id
      JOIN records d ON d.id=l.record_id WHERE l.record_id=? AND l.owner=1 AND d.project=? AND r.project=?`)
      .all(recordId,project,project).map(r=>({scope:{project:r.project,session:r.session},runId:r.id,toolId:null,anchorRecordId:recordId}));
  }
  withRecord(scope,id,operation) {
    this.store.get(id,scope.project); // An ID or model-supplied trace field grants no authority.
    if(this.runtime.closed)return operation();
    const bindings=this.bindings(id,scope.project),current=this.context.getStore()??[];
    for(const binding of current.filter(b=>b.scope.project===scope.project)){
      const index=bindings.findIndex(b=>b.runId===binding.runId);
      const value={...binding,anchorRecordId:id};if(index<0)bindings.push(value);else bindings[index]=value;
      this.store.transaction(()=>this.attach(binding,id,false));
    }
    return this.context.run(bindings,operation);
  }
  attach(binding,recordId,owner) {
    const {scope,runId,toolId,anchorRecordId}=binding;
    const record=this.store.get(recordId,scope.project);
    this.db.prepare('INSERT OR IGNORE INTO runtime_record_links VALUES(?,?,?,?)').run(runId,record.id,owner?1:0,now());
    this.edge(scope,runId,toolId?'tool':'run',toolId??runId,'record',record.id,owner?'CREATED_RECORD':'USED_RECORD');
    if(owner&&anchorRecordId&&anchorRecordId!==record.id)this.edge(scope,runId,'record',anchorRecordId,'record',record.id,'PRODUCED_RECORD',{capture:'TRUSTED_RECORD_CONTEXT'});
    return record;
  }
  references(record) {
    const refs=[],add=(relation,value)=>{for(const id of Array.isArray(value)?value:[value])if(typeof id==='string'&&id&&id!==record.id)refs.push({relation,id});};
    add('INPUT',record.inputs);add('OUTPUT',record.outputs);add('COMPUTE_JOB',record.computeJobIds);
    if(record.kind==='image-redraw-request'){add('ANNOTATION',record.annotationIds);add('IMAGE_RECIPE',record.recipeId);add('COMPUTE_JOB',record.jobId);add('CODE',record.codeId);}
    if(record.kind==='artifact'){add('GENERATING_RUN',record.runId);add('PREVIOUS_VERSION',record.previous);}
    if(record.kind==='compute-job'){add('PLAN',record.plan_id);add('REMOTE_ARTIFACT',record.remote_artifact_ids);}
    if(record.kind==='compute-plan'){
      for(const key of ['code_id','code_review_id','recipe_id','workflow_id','grant_id','check_id'])add(key.toUpperCase(),record.spec?.[key]);
      add('INPUT',record.spec?.input_ids);
    }
    if(record.kind==='compute-code-review')add('CODE',record.code_id);
    if(record.kind==='compute-remote-artifact')add('COMPUTE_JOB',record.job_id);
    return refs;
  }
  declaredGraph(binding,record) {
    const queue=[record],seen=new Set();
    while(queue.length&&seen.size<128){
      const current=queue.shift();if(seen.has(current.id))continue;seen.add(current.id);
      for(const {id,relation} of this.references(current)){
        const row=this.db.prepare('SELECT project FROM records WHERE id=?').get(id);
        if(!row||row.project!==binding.scope.project)continue;
        const target=this.attach({...binding,toolId:null,anchorRecordId:null},id,false);
        this.edge(binding.scope,binding.runId,'record',current.id,'record',id,relation,{capture:'DECLARED_RECORD_REFERENCE'});
        if(!seen.has(id))queue.push(target);
      }
    }
    if(queue.length)this.journal.append(binding.scope,binding.runId,'lineage.capture_limited',{recordId:record.id,maxRecords:128});
  }
  recordChanged({operation,record}) {
    if(this.runtime.closed)return;
    const bindings=this.bindings(record.id,record.project),current=this.context.getStore()??[];
    for(const binding of current.filter(b=>b.scope.project===record.project)){
      const index=bindings.findIndex(b=>b.runId===binding.runId);
      if(index<0)bindings.push(binding);else bindings[index]=binding;
    }
    for(const binding of bindings){
      this.attach(binding,record.id,operation==='created');this.declaredGraph(binding,record);
      this.journal.append(binding.scope,binding.runId,'record.'+operation,{recordId:record.id,kind:record.kind,
        recordHash:payloadHash(record),status:record.status??null,sha256:record.sha256??null});
    }
  }
  recordSummary(record) {
    const result={id:record.id,kind:record.kind,session:record.session,created:record.created};
    for(const key of ['name','status','sha256','bytes','mediaType','version','code_hash','spec_hash','plan_hash','remote_id',
      'backend_id','plan_id','termination_confirmed','collection_status','scientific_review','reservation'])if(record[key]!==undefined)result[key]=record[key];
    if(record.kind==='compute-job')result.backendType=this.db.prepare("SELECT json_extract(data,'$.type') AS type FROM records WHERE id=? AND kind='compute-backend' AND project='COMPUTE_CONFIGURATION'").get(record.backend_id??null)?.type??null;
    if(record.kind==='compute-plan')result.environmentFingerprint=record.spec?.environment?.fingerprint??null;
    return result;
  }
  record(scope,id,{limit=50}={}) {
    const record=this.store.get(id,scope.project);
    if(!Number.isSafeInteger(limit)||limit<1||limit>100)fail('SCIENCE_RUNTIME_LIMIT_INVALID');
    const rows=this.db.prepare(`SELECT r.id,r.status,l.owner FROM runtime_record_links l JOIN runtime_runs r ON r.id=l.run_id
      WHERE l.record_id=? AND r.project=? AND r.session=? ORDER BY r.rowid DESC LIMIT ?`)
      .all(id,scope.project,scope.session,limit+1);
    return {schemaVersion:'science-record-lineage/1',record:this.recordSummary(record),
      coverage:rows.length?'OBSERVED_IN_SESSION':'NOT_OBSERVED_IN_SESSION',hasMore:rows.length>limit,
      runs:rows.slice(0,limit).map(r=>({runId:r.id,status:r.status,role:r.owner?'CREATED':'REFERENCED',
        chain:`/science/runtime/chain?session=${encodeURIComponent(scope.session)}&run=${encodeURIComponent(r.id)}`}))};
  }
  snapshot(scope,recordIds) {
    const ids=[...new Set(recordIds)],records=ids.slice(0,100).map(id=>this.record(scope,id,{limit:20}));
    const runIds=[...new Set(records.flatMap(r=>r.runs.map(r=>r.runId)))],chains=runIds.slice(0,20).map(id=>this.chain(scope,id,{limit:500}));
    const body={schemaVersion:'science-provenance-snapshot/1',captured:now(),records,chains,
      truncated:ids.length>100||runIds.length>20||records.some(r=>r.hasMore)||chains.some(c=>c.hasMore),
      coverage:'CURRENT_SESSION_NATIVE_HOOKS_AND_DECLARED_REFERENCES; historical records are not backfilled',
      scientificValidation:'NOT_ASSESSED'};
    return {...body,sha256:payloadHash(body)};
  }
  chain(scope,runId,{afterSeq=0,limit=200}={}) {
    const run=this.journal.get(scope,runId);
    if(!Number.isSafeInteger(afterSeq)||afterSeq<0||!Number.isSafeInteger(limit)||limit<1||limit>500)fail('SCIENCE_RUNTIME_CURSOR_INVALID');
    const rows=this.db.prepare('SELECT * FROM runtime_edges WHERE run_id=? AND seq>? ORDER BY seq LIMIT ?').all(runId,afterSeq,limit+1),hasMore=rows.length>limit;
    const edges=rows.slice(0,limit).map(r=>({seq:r.seq,from:{kind:r.from_kind,id:r.from_id},to:{kind:r.to_kind,id:r.to_id},relation:r.relation,data:JSON.parse(r.data),at:r.at}));
    const nodes=new Map([['run:'+runId,{kind:'run',id:runId,data:run}]]);
    for(const edge of edges)for(const node of [edge.from,edge.to]){
      const key=node.kind+':'+node.id;if(nodes.has(key))continue;
      let data;
      if(node.kind==='tool')data=this.tool(scope,node.id);
      else if(node.kind==='model')data=this.journal.request(scope,node.id);
      else if(node.kind==='record')data=this.recordSummary(this.store.get(node.id,scope.project));
      else continue;
      nodes.set(key,{...node,data});
    }
    const lastSeq=this.db.prepare('SELECT MAX(seq) AS seq FROM runtime_edges WHERE run_id=?').get(runId).seq??0;
    return {schemaVersion:'science-run-chain/1',run,nodes:[...nodes.values()],edges,hasMore,nextCursor:edges.at(-1)?.seq??afterSeq,lastSeq,
      coverage:'NATIVE_HOOKS_AND_DECLARED_RECORD_REFERENCES; no hidden file/process access inferred'};
  }
  interrupt(reason) {
    for(const row of this.db.prepare("SELECT t.id,r.project,r.session FROM runtime_tool_calls t JOIN runtime_runs r ON r.id=t.run_id WHERE t.status IN ('ANNOUNCED','PREPARED','RUNNING')").all())
      this.updateTool({project:row.project,session:row.session},row.id,'INTERRUPTED',{reason});
  }
  close(){this.release();this.store.transaction(()=>this.interrupt('TRACE_SERVICE_DISABLED'));this.executions.clear();}
}
