#!/usr/bin/env python3
"""Read only original run/ledger/package; append bounded request diagnostics."""
import collections, datetime, hashlib, json, pathlib, re, sqlite3, tarfile
from decimal import Decimal
R=pathlib.Path(__file__).resolve().parents[2]
ref=json.loads((R/'.phase3b/live-remediation.json').read_text());D=R/ref['relay_continuation'];run=R/ref['official_run']
def read(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,x):
 p=D/name
 assert not p.exists(),'PRESERVE_EXISTING_DIAGNOSTIC'
 p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
L=read(R/'.phase3b/layout.json');db=sqlite3.connect('file:'+L['model_ledger']+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
rows=[dict(x) for x in db.execute('SELECT * FROM requests ORDER BY rowid')]
events=[dict(x) for x in db.execute('SELECT * FROM events ORDER BY seq')]
official=read(run/'transport/ledger.json')
assert events==official['events']
assert all(all(x[k]==y[k] for k in y) for x,y in zip(rows,official['requests']))
db.close()
dispatch={e['request_id']:e for e in events if e['event']=='TRANSPORT_DISPATCH'}
u=[x for x in rows if x['status']=='U'];assert len(u)==1 and len(rows)==18 and len(dispatch)==17
u=u[0];assert u['id'] not in dispatch
attribution=[]
for req in rows:
 if req['id'] not in dispatch: continue
 p=run/'transport'/(req['id']+'.json');x=read(p)
 wire=[json.loads(line[6:]) for line in x['response'].splitlines() if line.startswith('data: ')]
 blocks={}
 for e in wire:
  if e['type']=='content_block_start':blocks[e['index']]=dict(e['content_block'])
  elif e['type']=='content_block_delta':
   b=blocks[e['index']];d=e['delta']
   if d['type']=='text_delta':b['text']=b.get('text','')+d['text']
   elif d['type']=='input_json_delta':b['partial_json']=b.get('partial_json','')+d['partial_json']
 texts=[b['text'] for b in blocks.values() if b['type']=='text'];text='\n'.join(texts)
 stop=next(e['delta']['stop_reason'] for e in reversed(wire) if e['type']=='message_delta' and e.get('delta',{}).get('stop_reason'))
 owner=x['binding']['owner'];task=next(t for t in read(run/'results.json')['rows'] if t.get('sessionId')==owner and (req['case_id']!='P3B-01' or t.get('label')=='P3B-01-first-loop'))
 observed=[b.get('text','') for ev in task.get('events',[]) if ev['event']['type']=='assistant/message' for b in (ev['event']['data'].get('message',{}).get('content',ev['event']['data'].get('content',[]))) if b['type']=='text']
 valid=None;labels=[]
 if req['case_id']=='P3B-06' and text:
  try:
   parsed=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',text));valid=True
   if isinstance(parsed,list):labels=[v.get('assessment') for v in parsed if isinstance(v,dict)]
  except (ValueError,TypeError):valid=False
 attribution.append({'reservation_id':req['id'],'case_id':req['case_id'],'role':x['binding']['role'],
  'source':str(p.relative_to(R)),'source_sha256':sha(p),'http_status':x['http_status'],
  'message_stop':any(e['type']=='message_stop' for e in wire),'stop_reason':stop,
  'raw_text_sha256':hashlib.sha256(text.encode()).hexdigest(),'raw_text_chars':len(text),
  'raw_text_blocks_match_persisted_host_messages':all(t in observed for t in texts),
  'tools':[{'name':b['name'],'id':b['id']} for b in blocks.values() if b['type']=='tool_use'],
  'json_document_valid':valid,'observed_assessment_labels':labels,
  'diagnosis':'OUTPUT_LIMIT_REACHED' if stop=='max_tokens' else 'COMPLETE_PROVIDER_MESSAGE; scientific task and JSON validity assessed separately'})
package=R/'dist/dsh-lab-science-0.3.1-phase3b.9.tgz';members={}
with tarfile.open(package) as tf:
 for name in ['src/model-transport.mjs','src/model-budget.mjs','src/model-native.mjs','runtime/launch.py']:
  body=tf.extractfile('package/'+name).read();members[name]={'sha256':hashlib.sha256(body).hexdigest(),'text':body.decode()}
def anchor(name,needle):
 t=members[name]['text'];return {'archive':str(package.relative_to(R)),'member':name,'sha256':members[name]['sha256'],'line':next(i for i,s in enumerate(t.splitlines(),1) if needle in s),'contains':needle,'category':'ARCHIVED_EXECUTED_PACKAGE_SOURCE'}
graph=[
 {'stage':'host wraps pinned native adapter; scope and serialized body sent through IPC','evidence':anchor('src/model-native.mjs','const prepared=JSON.parse')},
 {'stage':'prepare persists reservation then binding; nonce-bearing permit stays only in auth-process memory','evidence':anchor('src/model-transport.mjs','ledger.bind(reserved.id,binding)')},
 {'stage':'same-owner transaction rejects different binding BEFORE event insertion and before fetch','evidence':anchor('src/model-budget.mjs','consume(id,binding)')},
 {'stage':'DISPATCH is synchronously committed admission intent; save runs before fetch','evidence':anchor('src/model-transport.mjs','ledger.consume(entry.id,binding)')},
 {'stage':'sole authenticated HTTP send occurs only after consume returns; redirect:error; no automatic retry loop','evidence':anchor('src/model-transport.mjs','result=await fetch(url,')},
 {'stage':'exception records rejection, returns409; no queue/timeout callback creates a send','evidence':anchor('src/model-transport.mjs','appendFileSync(config.evidence')},
 {'stage':'close aborts active requests and retains unused permits as UNKNOWN; no resend','evidence':anchor('src/model-transport.mjs','close:async()')},
 {'stage':'restart marks dead-owner R as U; no request body persisted for outbound replay','evidence':anchor('src/model-budget.mjs','recoverAbandoned()')},
 {'stage':'SDK retryPolicy.maxRetries=0','evidence':anchor('src/model-native.mjs','maxRetries:0')},
 {'stage':'shared DB BEGIN IMMEDIATE, R concurrency check, owner nonce and logical-attempt uniqueness','evidence':anchor('src/model-budget.mjs',"if(t.R>0)fail('CONCURRENCY_LIMIT')")},
]
assert members['src/model-transport.mjs']['text'].count('await fetch(')==1
assert members['src/model-transport.mjs']['text'].index('ledger.consume(entry.id,binding)')<members['src/model-transport.mjs']['text'].index('await fetch(')
hostlogs=[]
for p in (R/'audit/phase3b/logs').glob('*official-phase3b.json'):
 if run.name < p.name < '20260927T131249':hostlogs.append({'path':str(p.relative_to(R)),'sha256':sha(p),'record':read(p)})
e18=[e for e in events if e['request_id']==u['id']]
rejects=[json.loads(x) for x in (run/'transport/rejected.jsonl').read_text().splitlines()]
error=[x for x in rejects if x['error']=='SCIENCE_MODEL_DISPATCH_BINDING_MISMATCH'];assert len(error)==1
assert e18[0]['at']<e18[1]['at']<error[0]['at']<e18[2]['at']
assert hostlogs and 'phase3b.9' in hostlogs[0]['record']['installed_package']
body=read(run/'P3B-06-1-0-review.json');assert body['status']=='FAILED'
assert body['sessionId']==json.loads(e18[1]['detail'])['owner']
turn_error=next(e for e in body['events'] if e['event']['type']=='turn/end')['event']
assert turn_error['data']['reason']['error']['code']=='TRANSPORT'
write('request18-reconciliation.json',{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'mode':'READ_ONLY_HISTORICAL_CLIENT_FORENSICS','classification':'PRE_DISPATCH_NON_SEND_ESTABLISHED',
 'scope':'Conditional technical finding for the audited .9 client path, not supplier billing reconciliation',
 'run':ref['official_run'],'case_id':'P3B-06','sample_ids':['case-01','case-02','case-03','case-04','case-05'],'repetition':1,'batch':0,'role':'reviewer',
 'reservation':u,'attempt_identity':'reservation.id is the physical attempt ID; attempt=0; logical_id retained separately',
 'generation':'owner_nonce from authoritative SQLite; OS process creation time was not captured',
 'package':{'file':str(package.relative_to(R)),'sha256':sha(package)},'host_identity':hostlogs,'event_chain':e18,'rejection':error[0],
 'error_correlation':'Unique binding-mismatch at .074 between this sole active reservation BOUND .073 and settlement .429; same owner/session generic TRANSPORT turn error at .075. Rejection log lacks request_id and host suppresses detailed cause; association is by full bounded event chain.',
 'host_terminal_event':turn_error,
 'call_graph':graph,'negative_controls':[
  {'path':ref['evidence']+'/utf8-1790515123952/results.json','result':'Archived .9 split UTF-8 reproduces same branch, receiver0; not a historical packet capture'},
  {'path':ref['evidence']+'/utf8-1790515303979/results.json','result':'Current .10 identical wire bytes pass; not used to infer old behavior'},
  {'path':'audit/phase3b/continuations/20260927T041019Z/transport-1790515366837/results.json','result':'21 current installed transport checks; reused regression, not old-run proof'},
  {'path':'audit/phase3b/continuations/20260927T041019Z/auth-process-1790516204456/results.json','result':'Current crash/restart retains unknown; not retrospective evidence'}],
 'reasoning':['The mismatching consume transaction throws before COMMIT and before the only authenticated fetch call.','DISPATCH is durable pre-send intent, not post-send telemetry. Write/export failure at this stage cannot send via this handler.','Binding validation and commit are synchronous; no outbound Promise or queue is created before them. Only local IPC has occurred.','Unused permits are memory-local; same-owner nonce, atomic R gate and consumed-ID checks block another process or duplicate send. RecoverAbandoned changes R to U without re-enqueueing.','Native retry count is zero, the rejected /send rejects awaited IPC, and close only retains/aborts. No same-permit delayed resend exists in the audited control flow.'],
 'assumptions':['Runtime code and owned ledger were not modified by a same-UID attacker, administrator or external process during the run; this project does not claim to resist that threat.','Filesystem/SQLite commits and retained .9 launch identity are trustworthy within the existing local threat model.','No externally injected authenticated sender, monkeypatch or unlogged manual permit replay; those are outside the audited authorized process path.'],
 'limitations':['No historical network capture or vendor statement. No claim about account-wide charges or external clients.','Original authentication process OS creation_time was not recorded; owner_pid/owner_nonce and persistent events are available.','Rejection metadata lacks explicit reservation_id; unique event and task correlation stated above is evidence, not an independently signed trace.'],
 'manual_proposal':{'status':'PROPOSED_NOT_APPROVED','reservation_id':u['id'],'amount_nanoUSD':u['reserved'],'action':'If user specifically approves client-side non-send reconciliation, append a versioned explicit reconciliation event while preserving original U/outcome and request counts. Do not fabricate usage=0.','implementation':'NO_RELEASE_API_IMPLEMENTED; exact transactional mechanism must be reviewed/tested before any authorized application.','release_applied':False,'case_slot_returned':False},
 'official_ledger_unchanged':True,'billing_reconciled':False,'NEXT_PHASE_AUTHORIZED':'NO'})
write('response-attribution.json',{'mode':'OFFLINE_ORIGINAL_RESPONSE_DIAGNOSTICS','responses':attribution,
 'parser_baseline':'Pinned native Messages translator unchanged between .9 and .10; raw SSE text compared to persisted host assistant messages. A separate replay against installed native adapter follows.',
 'assessment_contract':{'finding':'HARNESS_OUTPUT_CONTRACT_UNDERSPECIFIED','runtime_instruction':read(R/'tests/phase3b/runtime-challenges.json')['instruction'],'accepted_labels_not_enumerated_in_author_prompt':True,'required_fields_requested':True,'per_case_gold_remains_private':True,'frozen_prompt_modified':False,'historical_results_changed':False},
 'new_label_contract_proposal':'PROPOSED_ONLY: declare the existing five assessment enums and JSON schema to the author/reviewer as public output format, without any case-to-answer mapping. Version and approve frozen prompt change before live use; no retrospective normalization.',
 'original_complete_revisions':0,'required_final_observations':20,'official_requests_added':0})
print(json.dumps({'request18_finding':'PRE_DISPATCH_NON_SEND_ESTABLISHED_WITH_STATED_ASSUMPTIONS','release_applied':False,'responses':len(attribution),'P3B06':[{k:x[k] for k in ['reservation_id','stop_reason','raw_text_chars','json_document_valid','observed_assessment_labels','tools']} for x in attribution if x['case_id']=='P3B-06']},ensure_ascii=False))
