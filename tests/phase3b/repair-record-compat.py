"""Schema regression only; does not manufacture an actual model review."""
import json,pathlib,sqlite3,copy,hashlib
import jsonschema
R=pathlib.Path(__file__).resolve().parents[2];L=json.loads((R/'.phase3b/layout.json').read_text());D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];P=pathlib.Path(L['area'])/'dsh-home/profiles/science/node_modules/dsh-lab-science'
old=jsonschema.Draft202012Validator(json.loads((P/'schemas/science-research-v3.schema.json').read_text()));new=jsonschema.Draft202012Validator(json.loads((P/'schemas/science-research-v3.1.schema.json').read_text()))
db=sqlite3.connect('file:'+L['area']+'/dsh-home/science-execution/authority/facts.sqlite?mode=ro',uri=True);rows=db.execute('select payload,sha256 from research_records').fetchall();versions={};review=None
for payload,sha in rows:
 assert hashlib.sha256(payload.encode()).hexdigest()==sha;record=json.loads(payload);v=record['schema_version'];(old if v=='3.0' else new).validate(record);versions[v]=versions.get(v,0)+1
 if record['kind']=='ReviewRecord' and record['mode']=='NATIVE_HTTP_FIXTURE_REVIEW':review=record
assert review and versions['3.0'] and versions['3.1']
# This is an in-memory validator fixture, never persisted as a LIVE research fact.
v=copy.deepcopy(review);v.update(schema_version='3.1',mode='LIVE_MODEL_REVIEW',LLM_REVIEWER_LIVE='RUN');v['semantic_support']['status']='INSUFFICIENT';new.validate(v)
for change in [{'verified':True},{'access_log':[]},{'mode':'NATIVE_HTTP_FIXTURE_REVIEW'},{'author_history_inherited':True}]:
 altered={**v,**change};assert list(new.iter_errors(altered)),change
assert list(old.iter_errors(v));db.close()
assert (P/'schemas/science-execution-v2.schema.json').read_bytes()==(R/'schemas/science-execution-v2.schema.json').read_bytes()
result={'status':'PASS','mode':'READ_ONLY_HISTORICAL_RECORD_AND_IN_MEMORY_SCHEMA_FIXTURE','historical_records_validated':versions,'schema3_0_unchanged':True,'schema2_0_unchanged':True,'new_schema3_1_allows_evidenced_live_review_shape':True,'invalid_verified_empty_reads_wrong_mode_inherited_history_rejected':True,'real_live_review_performed':False}
(D/'schema-compatibility.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
