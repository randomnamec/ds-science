#!/usr/bin/env python3
"""Append a local invocation's outcomes. Never upgrades a complete Phase 3 gate."""
import datetime,json,pathlib,sys,hashlib,shutil
from decimal import Decimal
R=pathlib.Path(__file__).resolve().parents[2];out=pathlib.Path(sys.argv[1]).resolve();assert out.is_relative_to(R/'audit/phase3b/live')
lp=out/'transport/ledger.json';rp=out/'results.json'
if not lp.exists():raise SystemExit(0)
ledger=json.loads(lp.read_text());observed=json.loads(rp.read_text()) if rp.exists() else {'rows':[]}
assert ledger['mode']=='AUTHORIZED_BUT_BLOCKED','OFFLINE_LEDGER_MUST_NOT_BE_REPORTED_AS_OFFICIAL'
at=datetime.datetime.now(datetime.timezone.utc).isoformat();previous=out/'previous-documents';previous.mkdir(exist_ok=True)
for rel in ['PROJECT_STATE.json','docs/PHASE3B_TEST_RESULTS.json','docs/PHASE3B_SUMMARY.md','docs/PHASE3_SUMMARY.md','audit/phase3b/EVIDENCE_MANIFEST.json','audit/phase3b/MODEL_BUDGET_LEDGER.json']:
 target=previous/rel;target.parent.mkdir(parents=True,exist_ok=True)
 if not target.exists():shutil.copyfile(R/rel,target)
dispatch={x['request_id'] for x in ledger['events'] if x['event']=='TRANSPORT_DISPATCH'}
requests=[x for x in ledger['requests'] if x['id'] in dispatch];count=len(requests)
review=any(x['request_id'] in dispatch and json.loads(x['detail']).get('role')=='reviewer' for x in ledger['events'] if x['event']=='TRANSPORT_BOUND')
failed_workflow=bool(observed.get('stop_reason')) or any(x.get('status')=='FAILED' for x in observed.get('rows',[]))
delta={'at':at,'evidence':str(out.relative_to(R)),'status':'PARTIAL' if count else 'BLOCKED','workflow_execution':'FAILED' if failed_workflow else 'OBSERVED_REQUIRES_ASSERTION_REVIEW','stop_reason':observed.get('stop_reason'),'MODEL_LIVE_TEST':'RUN' if count else 'NOT_RUN','LLM_REVIEWER_LIVE':'RUN' if review else 'NOT_RUN','actual_official_requests':count,'reservation_records':len(ledger['requests']),'ledger':str(lp.relative_to(R)),'NEXT_PHASE_AUTHORIZED':'NO'}
(R/'audit/phase3b/MODEL_BUDGET_LEDGER.json').write_text(json.dumps(ledger,indent=2)+'\n')
t=json.loads((R/'docs/PHASE3B_TEST_RESULTS.json').read_text());(t.setdefault('continuations',[])).append(delta)
for key in ['MODEL_LIVE_TEST','LLM_REVIEWER_LIVE']:t[key]=delta[key]
t['PHASE3B_STATUS']=delta['status'];t['STATUS']=delta['status'];t['PHASE3_OVERALL']='PARTIAL'
held_total=sum(Decimal(ledger[k]) for k in ['usage_estimated_USD','unknown_reserved_USD','active_reserved_USD'])
blockers=['RETAINED_RESERVATION_PREVENTS_NEXT_CAPACITY_BOUND_ADMISSION'] if held_total+Decimal('0.316972800')>Decimal('0.48') else ['LOCAL_CREDENTIAL_CLEARED_ON_EXIT']
if ledger.get('blocked'):blockers.append('PERSISTENT_LEDGER_BLOCKED')
t['preflight'].update(status='CLOSED_AFTER_LOCAL_INVOCATION',blockers=blockers,credential_was_supplied=True,local_transport='PASS',official_transport='RUN_REQUIRES_ASSERTION_REVIEW' if count else 'NOT_RUN')
for case in t['model_checks']:
 calls=[x for x in requests if x['case_id']==case['id']];case['actual_requests']=len(calls)
 rows=[x for x in observed.get('rows',[]) if x.get('case_id')==case['id']]
 case['result']='NOT_RUN' if not calls else 'FAILED' if any(x['outcome']!='COMPLETE' for x in calls) or any(x.get('status')=='FAILED' for x in rows) else 'PARTIAL'
 case['live_attempts']=calls;case['gate']='RAN' if calls else 'NOT_RUN';case['blockers']=[] if calls else ['NOT_COMPLETED_WITHIN_FROZEN_RUN']
 case['workflow_rows']=rows
 for assertion in case.get('assertion_results',[]):
  assertion['result']='NOT_RUN' if not calls else 'REQUIRES_EVIDENCE_REVIEW'
  assertion['reason']='No dispatch for this class' if not calls else 'Actual attempt retained; full criterion not inferred from connectivity'
t['model_budget'].update(actual_model_requests=count,usage_estimated_USD=ledger['usage_estimated_USD'],unknown_reserved_USD=ledger['unknown_reserved_USD'],active_reserved_USD=ledger['active_reserved_USD'],export='audit/phase3b/MODEL_BUDGET_LEDGER.json')
reported=[{'request_id':x['id'],'usage':json.loads(x['usage'])} for x in requests if x.get('usage')]
t['model_budget'].update(provider_usage=reported or None,provider_usage_status='RETURNED_FOR_'+str(len(reported))+'_DISPATCHED_REQUESTS' if count else 'NO_REQUESTS_NO_USAGE_RETURNED',reservation_records=len(ledger['requests']))
total=sum(Decimal(ledger[k]) for k in ['usage_estimated_USD','unknown_reserved_USD','active_reserved_USD'])
t['model_budget'].update(remaining_approved_USD=str(Decimal('0.60')-total),remaining_planned_USD=str(Decimal('0.48')-total),bound_activation='ACTIVATED_APPEND_ONLY_ORIGINAL_GRANT_RETAINED' if ledger.get('capacity_activation') else 'NOT_ACTIVATED')
if failed_workflow:t.setdefault('failures_and_retests',[]).append({'id':'LOCAL-INVOCATION-'+out.name,'result':'FAIL','mode':'AUTHORIZED_OFFICIAL_LAUNCH','official_attempts':count,'stop_reason':observed.get('stop_reason'),'evidence':str(rp.relative_to(R)),'limits':'Startup/workflow failure remains visible even if no model request was sent'})
(R/'docs/PHASE3B_TEST_RESULTS.json').write_text(json.dumps(t,indent=2)+'\n')
s=json.loads((R/'PROJECT_STATE.json').read_text());s['MODEL_LIVE_TEST']=delta['MODEL_LIVE_TEST'];s['LLM_REVIEWER_LIVE']=delta['LLM_REVIEWER_LIVE'];s['NEXT_PHASE_AUTHORIZED']=False;s['phase3b'].update(status=delta['status'],model_budget=t['model_budget'],MODEL_LIVE_TEST=delta['MODEL_LIVE_TEST'],LLM_REVIEWER_LIVE=delta['LLM_REVIEWER_LIVE'],test_instances_stopped=True,model_access_after_test='DISABLED',credential_ready=False,credential_was_supplied=True,blockers=blockers);s['phase3b'].setdefault('continuations',[]).append(delta);s['phase3'].update(phase3b_status=delta['status'],MODEL_LIVE_TEST=delta['MODEL_LIVE_TEST'],LLM_REVIEWER_LIVE=delta['LLM_REVIEWER_LIVE'],phase3_overall='PARTIAL');(R/'PROJECT_STATE.json').write_text(json.dumps(s,ensure_ascii=False,indent=2)+'\n')
summary=f"\n\n## Local terminal invocation {at}\n\nWorkflow execution: {delta['workflow_execution']}. Official attempts (cumulative): {count}; MODEL_LIVE_TEST: {delta['MODEL_LIVE_TEST']}; LLM_REVIEWER_LIVE: {delta['LLM_REVIEWER_LIVE']}. Phase 3 remains PARTIAL. S={ledger['usage_estimated_USD']}, U={ledger['unknown_reserved_USD']}, R={ledger['active_reserved_USD']} USD, cumulative ceiling USD 0.60. Raw failures, revisions and missing assertions: `{out.relative_to(R)}/results.json`. No complete Phase 3B or parent PASS inferred. Local key was supplied, then cleared from memory on exit; this does not prove official authentication. Model access closed; test processes stopped. NEXT_PHASE_AUTHORIZED: NO.\n"
for rel in ['docs/PHASE3B_SUMMARY.md','docs/PHASE3_SUMMARY.md']:
 p=R/rel;p.write_text(p.read_text()+summary)
m=json.loads((R/'audit/phase3b/EVIDENCE_MANIFEST.json').read_text());m.setdefault('continuations',[]).append(delta)
files={x['path']:x for x in m['files']}
for p in [*out.rglob('*'),R/'PROJECT_STATE.json',R/'docs/PHASE3B_SUMMARY.md',R/'docs/PHASE3B_TEST_RESULTS.json',R/'docs/PHASE3_SUMMARY.md',R/'audit/phase3b/MODEL_BUDGET_LEDGER.json']:
 if p.is_file():rel=str(p.relative_to(R));files[rel]={'path':rel,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'category':'PHASE3B_TERMINAL_CONTINUATION'}
m['files']=list(files.values());m['model_budget']=t['model_budget'];m.update(MODEL_LIVE_TEST=delta['MODEL_LIVE_TEST'],LLM_REVIEWER_LIVE=delta['LLM_REVIEWER_LIVE'],STATUS=delta['status'],PHASE3_OVERALL='PARTIAL');(R/'audit/phase3b/EVIDENCE_MANIFEST.json').write_text(json.dumps(m,indent=2)+'\n')
