import { randomUUID } from 'node:crypto';
import { fail, now, hash } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';

const transitions = {
  ACCEPTED: ['RUNNING', 'FAILED', 'CANCELLED', 'INTERRUPTED'],
  RUNNING: ['WAITING', 'COMPLETED', 'FAILED', 'CANCELLED', 'INTERRUPTED'],
  WAITING: ['RUNNING', 'FAILED', 'CANCELLED', 'INTERRUPTED'],
};
const decode = row => row ? {...JSON.parse(row.data), id:row.id, project:row.project, session:row.session,
  requestKey:row.request_key, status:row.status, revision:row.revision, lastSeq:row.last_seq, created:row.created} : null;

/** Additive tables in the existing science.sqlite. Native DSH remains the agent scheduler. */
export class RunJournal {
  constructor(store) {
    this.store = store; this.db = store.db;
    this.db.exec('CREATE TABLE IF NOT EXISTS runtime_schema (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)');
    const schema=this.db.prepare('SELECT MAX(version) AS version FROM runtime_schema').get().version??0;
    if(schema>2)fail('SCIENCE_RUNTIME_SCHEMA_NEWER_THAN_CODE');
    store.transaction(()=>{
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS runtime_runs (
        id TEXT PRIMARY KEY, project TEXT NOT NULL, session TEXT NOT NULL, request_key TEXT NOT NULL,
        body_hash TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('ACCEPTED','RUNNING','WAITING','COMPLETED','FAILED','CANCELLED','INTERRUPTED')),
        revision INTEGER NOT NULL DEFAULT 0, last_seq INTEGER NOT NULL DEFAULT 0,
        data TEXT NOT NULL CHECK(json_valid(data)), created TEXT NOT NULL, UNIQUE(project,session,request_key));
      CREATE TABLE IF NOT EXISTS runtime_events (
        id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runtime_runs(id), seq INTEGER NOT NULL,
        type TEXT NOT NULL, data TEXT NOT NULL CHECK(json_valid(data)), at TEXT NOT NULL, UNIQUE(run_id,seq));
      CREATE TRIGGER IF NOT EXISTS runtime_events_no_update BEFORE UPDATE ON runtime_events
        BEGIN SELECT RAISE(ABORT,'SCIENCE_RUNTIME_EVENT_IMMUTABLE'); END;
      CREATE TRIGGER IF NOT EXISTS runtime_events_no_delete BEFORE DELETE ON runtime_events
        BEGIN SELECT RAISE(ABORT,'SCIENCE_RUNTIME_EVENT_IMMUTABLE'); END;
      CREATE INDEX IF NOT EXISTS runtime_scope ON runtime_runs(project,session,created);
      CREATE TABLE IF NOT EXISTS runtime_native_receipts (
        project TEXT NOT NULL, session TEXT NOT NULL, native_seq INTEGER NOT NULL,
        run_id TEXT REFERENCES runtime_runs(id), PRIMARY KEY(project,session,native_seq));
      CREATE TABLE IF NOT EXISTS runtime_model_requests (
        id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runtime_runs(id),
        manifest_hash TEXT NOT NULL, manifest_blob TEXT NOT NULL, route_json TEXT NOT NULL CHECK(json_valid(route_json)),
        status TEXT NOT NULL CHECK(status IN ('PREPARED','STREAMING','COMPLETED','FAILED','CANCELLED','INTERRUPTED')),
        result_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(result_json)), created TEXT NOT NULL, ended TEXT);
    `);
    this.db.prepare('INSERT OR IGNORE INTO runtime_schema VALUES(1,?)').run(now());
    });
    this.interrupt('HOST_RESTARTED');
  }
  interrupt(reason) {
    this.store.transaction(() => {
      for (const row of this.db.prepare("SELECT * FROM runtime_runs WHERE status IN ('ACCEPTED','RUNNING','WAITING')").all()) {
        this.transition({project:row.project,session:row.session},row.id,'INTERRUPTED',{
          reason, automaticReplay:false, nativeSessionRecovery:'OWNED_BY_DSH'});
      }
      for(const row of this.db.prepare(`SELECT m.id,r.project,r.session FROM runtime_model_requests m JOIN runtime_runs r ON r.id=m.run_id
        WHERE m.status IN ('PREPARED','STREAMING')`).all())this.finishModel({project:row.project,session:row.session},row.id,'INTERRUPTED',{reason,automaticReplay:false});
    });
  }
  accept(scope, {requestKey, input, origin='native'}) {
    if(typeof requestKey!=='string'||!requestKey||requestKey.length>256)fail('SCIENCE_REQUEST_KEY_REQUIRED');
    const bodyHash=payloadHash(input);
    return this.store.transaction(() => {
      const old=this.db.prepare('SELECT * FROM runtime_runs WHERE project=? AND session=? AND request_key=?').get(scope.project,scope.session,requestKey);
      if(old){if(old.body_hash!==bodyHash)fail('SCIENCE_IDEMPOTENCY_CONFLICT');return decode(old);}
      const id='request-'+randomUUID();
      this.db.prepare('INSERT INTO runtime_runs(id,project,session,request_key,body_hash,status,data,created) VALUES(?,?,?,?,?,?,?,?)')
        .run(id,scope.project,scope.session,requestKey,bodyHash,'ACCEPTED',JSON.stringify({origin,inputHash:bodyHash,automaticReplay:false}),now());
      this.append(scope,id,'run.accepted',{inputHash:bodyHash,origin});
      return this.get(scope,id);
    });
  }
  get(scope,id) {
    const row=this.db.prepare('SELECT * FROM runtime_runs WHERE id=? AND project=? AND session=?').get(id,scope.project,scope.session);
    if(!row)fail('SCIENCE_RUNTIME_RUN_NOT_FOUND');return decode(row);
  }
  list(scope,limit=50) {
    if(!Number.isSafeInteger(limit)||limit<1||limit>200)fail('SCIENCE_RUNTIME_LIMIT_INVALID');
    return this.db.prepare('SELECT * FROM runtime_runs WHERE project=? AND session=? ORDER BY rowid DESC LIMIT ?')
      .all(scope.project,scope.session,limit).map(decode);
  }
  append(scope,id,type,data={}) {
    return this.store.transaction(()=>{
      const run=this.get(scope,id),seq=run.lastSeq+1,at=now(),eventId=randomUUID();
      const body=JSON.stringify(data);if(Buffer.byteLength(body)>128000)fail('SCIENCE_RUNTIME_EVENT_LIMIT');
      this.db.prepare('UPDATE runtime_runs SET last_seq=? WHERE id=?').run(seq,id);
      this.db.prepare('INSERT INTO runtime_events VALUES(?,?,?,?,?,?)').run(eventId,id,seq,type,body,at);
      return {schemaVersion:1,eventId,runId:id,seq,type,at,data};
    });
  }
  transition(scope,id,status,patch={},expectedRevision) {
    return this.store.transaction(()=>{
      const run=this.get(scope,id);
      if(expectedRevision!==undefined&&expectedRevision!==run.revision)fail('SCIENCE_RUNTIME_REVISION_CONFLICT');
      if(!transitions[run.status]?.includes(status))fail('SCIENCE_RUNTIME_TRANSITION_INVALID');
      const data={...JSON.parse(this.db.prepare('SELECT data FROM runtime_runs WHERE id=?').get(id).data),...patch};
      this.db.prepare('UPDATE runtime_runs SET status=?,revision=revision+1,data=? WHERE id=?').run(status,JSON.stringify(data),id);
      this.append(scope,id,'run.'+status.toLowerCase(),patch);return this.get(scope,id);
    });
  }
  events(scope,id,{afterSeq=0,limit=200}={}) {
    this.get(scope,id);
    if(!Number.isSafeInteger(afterSeq)||afterSeq<0||!Number.isSafeInteger(limit)||limit<1||limit>500)fail('SCIENCE_RUNTIME_CURSOR_INVALID');
    return this.db.prepare('SELECT * FROM runtime_events WHERE run_id=? AND seq>? ORDER BY seq LIMIT ?').all(id,afterSeq,limit)
      .map(r=>({schemaVersion:1,eventId:r.id,runId:id,seq:r.seq,type:r.type,at:r.at,data:JSON.parse(r.data)}));
  }
  active(scope, nativeTurn) {
    return decode(this.db.prepare(`SELECT * FROM runtime_runs WHERE project=? AND session=?
      AND status IN ('RUNNING','WAITING') AND (? IS NULL OR json_extract(data,'$.nativeTurn')=?) ORDER BY rowid DESC LIMIT 1`)
      .get(scope.project,scope.session,nativeTurn??null,nativeTurn??null));
  }
  current(scope) {return this.active(scope);}
  nativeCurrent(scope) {
    return decode(this.db.prepare(`SELECT * FROM runtime_runs WHERE project=? AND session=?
      AND status IN ('RUNNING','WAITING') AND json_type(data,'$.nativeTurn') IS NOT NULL ORDER BY rowid DESC LIMIT 1`)
      .get(scope.project,scope.session));
  }
  observe(scope,event) {
    if(!Number.isSafeInteger(event.seq)||event.seq<0)fail('SCIENCE_NATIVE_EVENT_SEQ_REQUIRED');
    const supported=['user/message','turn/start','turn/end','tool/call','tool/result','request/header','request/context'];
    if(!supported.includes(event.type))return;
    return this.store.transaction(()=>{
      if(this.db.prepare('SELECT 1 FROM runtime_native_receipts WHERE project=? AND session=? AND native_seq=?').get(scope.project,scope.session,event.seq))return;
      let run=this.nativeCurrent(scope);const data=event.data??{};
      if(['tool/call','tool/result'].includes(event.type)&&data.turn!==undefined)run=this.active(scope,data.turn);
      if(event.type==='user/message'&&data.source?.kind==='user') {
        if(run?.nativeTurn!==undefined)this.append(scope,run.id,'run.intent_received',{nativeSeq:event.seq,inputHash:payloadHash(data)});
        else run=this.accept(scope,{requestKey:'native-user:'+event.seq,input:data,origin:'native_user'});
      } else if(event.type==='turn/start') {
        run=decode(this.db.prepare("SELECT * FROM runtime_runs WHERE project=? AND session=? AND status='ACCEPTED' ORDER BY rowid LIMIT 1").get(scope.project,scope.session))??this.accept(scope,{requestKey:'native-turn:'+data.turn+':event:'+event.seq,input:{turn:data.turn},origin:'native_turn'});
        run=this.transition(scope,run.id,'RUNNING',{nativeTurn:data.turn});
      } else if(event.type==='turn/end') {
        run=data.turn===undefined?null:this.active(scope,data.turn);
        if(run){
        const kind=data.reason?.kind;
        const status=kind==='error'?'FAILED':kind==='aborted'?'CANCELLED':['stop','completed'].includes(kind)?'COMPLETED':'INTERRUPTED';
        run=this.transition(scope,run.id,status,{nativeTurn:data.turn,finishKind:kind??'unknown',
          completionScope:'NATIVE_AGENT_TURN; scientific validation is separate'});
        }
      }
      if(run)this.append(scope,run.id,'native.'+event.type,{nativeSeq:event.seq,payloadHash:hash(JSON.stringify(data)),
        ...(event.type==='tool/call'?{toolName:data.name??data.call?.name,toolCallId:data.callId??data.id}: {})});
      this.db.prepare('INSERT INTO runtime_native_receipts VALUES(?,?,?,?)').run(scope.project,scope.session,event.seq,run?.id??null);
      return run;
    });
  }
  prepareModel(scope,run,manifest,route) {
    const blob=this.store.blob(Buffer.from(JSON.stringify(manifest))),id='model-request-'+randomUUID();
    this.store.transaction(()=>{
      this.get(scope,run.id);
      this.db.prepare('INSERT INTO runtime_model_requests(id,run_id,manifest_hash,manifest_blob,route_json,status,created) VALUES(?,?,?,?,?,?,?)')
        .run(id,run.id,payloadHash(manifest),blob.sha256,JSON.stringify(route),'PREPARED',now());
      this.append(scope,run.id,'model.prepared',{requestId:id,manifestHash:payloadHash(manifest),routeId:route.id});
    });return id;
  }
  finishModel(scope,id,status,result={}) {
    return this.store.transaction(()=>{
      const request=this.request(scope,id);
      if(!['PREPARED','STREAMING'].includes(request.status)||!['STREAMING','COMPLETED','FAILED','CANCELLED','INTERRUPTED'].includes(status))fail('SCIENCE_MODEL_REQUEST_TRANSITION_INVALID');
      this.db.prepare('UPDATE runtime_model_requests SET status=?,result_json=?,ended=? WHERE id=?').run(status,JSON.stringify(result),status==='STREAMING'?null:now(),id);
      this.append(scope,request.runId,'model.'+status.toLowerCase(),{requestId:id,...result});
    });
  }
  request(scope,id,{includeManifest=false}={}) {
    const row=this.db.prepare(`SELECT m.* FROM runtime_model_requests m JOIN runtime_runs r ON r.id=m.run_id
      WHERE m.id=? AND r.project=? AND r.session=?`).get(id,scope.project,scope.session);
    if(!row)fail('SCIENCE_RUNTIME_REQUEST_NOT_FOUND');
    return {id:row.id,runId:row.run_id,status:row.status,manifestHash:row.manifest_hash,route:JSON.parse(row.route_json),result:JSON.parse(row.result_json),
      ...(includeManifest?{manifest:JSON.parse(this.store.readBlob(row.manifest_blob).toString('utf8'))}:{})};
  }
}
