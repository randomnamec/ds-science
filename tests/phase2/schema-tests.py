import pathlib,json,sys,copy,sqlite3,hashlib,time
import jsonschema
r=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'packages/dsh-lab-science/worker'));from compat import receipt_view
schema=json.loads((r/'schemas/science-execution-v2.schema.json').read_text());old_schema=json.loads((r/'science-record.schema.json').read_text());old=next(x for x in json.loads((r/'records.json').read_text())['records'] if x['entity_type']=='AnalysisRun');before=copy.deepcopy(old);jsonschema.validate(old,old_schema['$defs']['AnalysisRun']);view=receipt_view(old);assert old==before and not view['v2_executor_success_verified'];assert view['record']['status']=='not_run'
a=pathlib.Path(json.loads((r/'.phase2/layout.json').read_text())['area']);d=sqlite3.connect('file:'+str(a/'dsh-home/science-execution/authority/facts.sqlite')+'?mode=ro',uri=True);records=[json.loads(x[0]) for x in d.execute('select payload from runs')];valid=0
for x in records:jsonschema.validate(x,schema);valid+=1
success=next(x for x in records if x['request_status']=='succeeded');negative=[]
for name,mutate in [('fake_exit_zero',lambda x:x.update(kernel_process_exit_code=0)),('idle_without_reply',lambda x:x['completion_observed'].update(reply_ok=False)),('error_even_idle',lambda x:x['completion_observed'].update(error=True)),('uncommitted',lambda x:x.update(artifact_commit='incomplete')),('no_msg_id',lambda x:x.pop('msg_id'))]:
 x=copy.deepcopy(success);mutate(x)
 try:jsonschema.validate(x,schema)
 except jsonschema.ValidationError:negative.append(name)
 else:raise AssertionError(name)
legacy=copy.deepcopy(old);legacy.update(status='succeeded',exit_code=0,started_at='2026-09-26T00:00:00Z',finished_at='2026-09-26T00:00:01Z');jsonschema.validate(legacy,old_schema['$defs']['AnalysisRun']);assert not receipt_view(legacy)['v2_executor_success_verified']
result={'status':'PASS','mode':'SCHEMA_COMPATIBILITY_REAL_RECEIPTS_AND_EXPLICIT_NEGATIVE_FIXTURES','v2_receipts_validated':valid,'legacy_original_preserved':True,'legacy_view':view,'rejected':negative,'note':'Constructed legacy succeeded fixture is schema-only, never claimed as executed.'};out=r/'audit/phase2/runs'/('schema-'+str(time.time_ns()));out.mkdir();(out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
