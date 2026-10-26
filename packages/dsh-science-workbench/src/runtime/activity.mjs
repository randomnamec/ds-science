import { fail } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';

const active=new Set(['ACCEPTED','ANNOUNCED','PREPARED','STREAMING','RUNNING','PENDING','SUBMITTING','SUBMITTED','COMPLETING','CANCEL_REQUESTED']);
const waiting=new Set(['WAITING','RECOVERY_REQUIRED','SUBMISSION_UNKNOWN','UNKNOWN']);
const broken=new Set(['FAILED','NOT_DISPATCHED']);
const code=value=>typeof value==='string'&&/^[A-Z][A-Z0-9_]{0,95}$/.test(value)?value:null;
export function activityStatus(items) {
  const states=items.map(item=>item.status);
  return !states.length?'NOT_OBSERVED':states.some(s=>active.has(s))?'RUNNING':states.some(s=>waiting.has(s))?'WAITING':
    states.some(s=>broken.has(s))?'FAILED':states.includes('INTERRUPTED')?'INTERRUPTED':states.includes('CANCELLED')?'CANCELLED':
    states.every(s=>s==='COMPLETED')?'COMPLETED':'NOT_OBSERVED';
}
const limits={runs:10,tools:200,models:50,records:200};

/** Bounded, read-only presentation of P1 facts. Never infer unobserved stages or execution success. */
export function activitySnapshot(runtime,scope,{turn=null,runId=null}={}) {
  const {db}=runtime.service.store,{journal,lineage}=runtime;
  if(turn!==null&&(!Number.isSafeInteger(turn)||turn<0))fail('SCIENCE_RUNTIME_CURSOR_INVALID');
  let runs;
  if(runId)runs=[journal.get(scope,runId)];
  else if(turn!==null){
    const rows=db.prepare("SELECT id FROM runtime_runs WHERE project=? AND session=? AND json_extract(data,'$.nativeTurn')=? ORDER BY rowid DESC LIMIT ?")
      .all(scope.project,scope.session,turn,limits.runs+1);
    runs=rows.map(r=>journal.get(scope,r.id));
  }else{
    // Keep an older background SSH job visible when newer agent turns finish.
    const rows=db.prepare(`SELECT r.id FROM runtime_runs r WHERE r.project=? AND r.session=? ORDER BY
      CASE WHEN r.status IN ('ACCEPTED','RUNNING','WAITING') OR EXISTS (
        SELECT 1 FROM runtime_record_links l JOIN records d ON d.id=l.record_id WHERE l.run_id=r.id AND d.kind='compute-job'
        AND json_extract(d.data,'$.status') IN ('SUBMITTING','SUBMITTED','PENDING','RUNNING','COMPLETING','CANCEL_REQUESTED','RECOVERY_REQUIRED','SUBMISSION_UNKNOWN','UNKNOWN')) THEN 0 ELSE 1 END,
      r.rowid DESC LIMIT ?`).all(scope.project,scope.session,limits.runs+1);
    runs=rows.map(r=>journal.get(scope,r.id));
  }
  const hasMore=runs.length>limits.runs;
  const values=runs.slice(0,limits.runs).map(run=>{
    const toolIds=db.prepare('SELECT id FROM runtime_tool_calls WHERE run_id=? ORDER BY rowid LIMIT ?').all(run.id,limits.tools+1);
    const tools=toolIds.slice(0,limits.tools).map(row=>{
      const t=lineage.tool(scope,row.id);
      return {id:t.id,name:t.name,callId:t.callId,parentToolId:t.parentToolId,modelRequestId:t.modelRequestId,
        status:t.status,dispatchEntered:t.dispatchEntered,modelBinding:t.modelBinding,argumentsHash:t.argumentsHash,
        resultHash:t.resultHash??null,errorCode:code(t.errorCode),outcomeSource:t.outcomeSource??null};
    });
    const modelIds=db.prepare('SELECT id FROM runtime_model_requests WHERE run_id=? ORDER BY rowid DESC LIMIT ?').all(run.id,limits.models+1);
    const models=modelIds.slice(0,limits.models).reverse().map(row=>{
      const m=journal.request(scope,row.id);
      return {id:m.id,status:m.status,provider:m.route.provider,model:m.route.model,manifestHash:m.manifestHash,errorCode:code(m.result.errorCode)};
    });
    const recordIds=db.prepare(`SELECT l.record_id,l.owner FROM runtime_record_links l JOIN records d ON d.id=l.record_id
      WHERE l.run_id=? AND d.project=? AND d.kind IN ('artifact','compute-job','run')
      AND (d.kind<>'artifact' OR COALESCE(json_extract(d.data,'$.source.kind'),'')<>'managed-compute-payload') ORDER BY d.rowid LIMIT ?`)
      .all(run.id,scope.project,limits.records+1);
    const records=recordIds.slice(0,limits.records).map(row=>{
      const r=runtime.service.store.get(row.record_id,scope.project);
      return {...lineage.recordSummary(r),role:row.owner?'CREATED':'REFERENCED',
        ...(r.kind==='artifact'?{previewable:row.owner===1&&r.storage?.kind!=='external'&&r.mediaType==='image/png',
          download:`/science?session=${encodeURIComponent(scope.session)}&artifact=${encodeURIComponent(r.id)}`,
          context:`/science?session=${encodeURIComponent(scope.session)}&focus=${encodeURIComponent(r.id)}`}:{})};
    });
    const jobs=records.filter(r=>r.kind==='compute-job'),artifacts=records.filter(r=>r.kind==='artifact'&&r.role==='CREATED');
    const failures=[...models.map(m=>({...m,kind:'model',label:m.model})),...tools.map(t=>({...t,kind:'tool',label:t.name})),
      ...jobs.map(j=>({...j,kind:'compute-job',label:j.backendType==='ssh'?'SSH 作业':'计算作业'}))]
      .filter(item=>broken.has(item.status)||['CANCELLED','INTERRUPTED','RECOVERY_REQUIRED','SUBMISSION_UNKNOWN'].includes(item.status))
      .map(item=>({id:item.id,kind:item.kind,label:item.label,status:item.status,errorCode:code(item.errorCode)}));
    if(!failures.length&&['FAILED','CANCELLED','INTERRUPTED'].includes(run.status))
      failures.push({id:run.id,kind:'run',label:'Agent turn',status:run.status,errorCode:code(run.errorCode)});
    // The detail lists are bounded. Stage facts must still cover the whole run:
    // a live 51st request must not look completed behind the 50-request limit.
    const modelStates=db.prepare('SELECT status,COUNT(*) AS n FROM runtime_model_requests WHERE run_id=? GROUP BY status').all(run.id);
    const toolStates=db.prepare('SELECT status,COUNT(*) AS n FROM runtime_tool_calls WHERE run_id=? GROUP BY status').all(run.id);
    const stages=[{id:'model',label:'模型请求',status:activityStatus(modelStates),count:modelStates.reduce((n,row)=>n+row.n,0)},
      {id:'tools',label:'工具调用',status:activityStatus(toolStates),count:toolStates.reduce((n,row)=>n+row.n,0)},
      {id:'compute',label:jobs.some(j=>j.backendType==='ssh')?'SSH 作业':'计算作业',status:activityStatus(jobs),count:jobs.length},
      {id:'artifacts',label:'产物登记',status:artifacts.length?'RECORDED':'NOT_OBSERVED',count:artifacts.length}];
    return {id:run.id,status:run.status,nativeTurn:run.nativeTurn??null,created:run.created,lastSeq:run.lastSeq,
      stages,models,tools,jobs,artifacts,failures,scientificValidation:'NOT_ASSESSED',
      chain:`/science/runtime/chain?session=${encodeURIComponent(scope.session)}&run=${encodeURIComponent(run.id)}&limit=500`,
      truncated:toolIds.length>limits.tools||modelIds.length>limits.models||recordIds.length>limits.records};
  });
  const body={schemaVersion:'science-activity/1',session:scope.session,runs:values,hasMore,limits,
    coverage:'P1_NATIVE_OBSERVATIONS; artifacts are created records, not referenced inputs'};
  return {...body,revision:payloadHash(body)};
}
