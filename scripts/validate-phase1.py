#!/usr/bin/env python3
import json,pathlib,hashlib,datetime
from jsonschema import Draft202012Validator
from importlib.metadata import version
r=pathlib.Path(__file__).resolve().parents[1]
def read(p):return json.loads((r/p).read_text())
v=read('docs/PHASE1_TEST_RESULTS.json');schema=read('schemas/phase1-test-results.schema.json');Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(v)
policy=read('ACCEPTANCE_POLICY (1).json');assert [x['id'] for x in v['parent_acceptance']]==policy['check_ids'];assert len(set(x['id'] for x in v['checks']))==12
assert [x['id'] for x in v['parent_acceptance'] if x['result']=='PASS']==['A01','A02','A04']
for row in v['checks']:
 for path in row['evidence']:assert (r/path).is_file(),path
 for cmd in row['commands']:assert (r/cmd['record']).is_file() and (r/cmd['log']).is_file()
contracts=read('contracts/phase1-v1.json')['tools'];count=0
for c in contracts.values():Draft202012Validator.check_schema(c['parameters']);Draft202012Validator.check_schema(c['output'])
def check(x):
 global count
 if isinstance(x,dict):
  m=x.get('meta')
  if isinstance(m,dict) and m.get('kind')=='dsh-lab-science':Draft202012Validator(contracts[m['tool']]['output']).validate(m['result']);count+=1
  for val in x.values():check(val)
 elif isinstance(x,list):
  for val in x:check(val)
latest=read('audit/phase1/latest-integration.json')
for p in (r/latest['evidence']).glob('*.json'):check(json.loads(p.read_text()))
check(read('audit/phase1/browser-baseline.json'));check(read('audit/phase1/clean-install-result.json'));assert count>10
base=read('audit/phase1/phase1-start.json');preserved=[]
for name in ['ACCEPTANCE_POLICY (1).json','05_ACCEPTANCE_PLAN.md','science-record.schema.json','records.json']:
 assert hashlib.sha256((r/name).read_bytes()).hexdigest()==base['baseline'][name];preserved.append(name)
for name,original in [('docs/DECISION_LOG.md','audit/phase1/baseline-DECISION_LOG.md'),('docs/IMPLEMENTATION_BACKLOG.md','audit/phase1/baseline-IMPLEMENTATION_BACKLOG.md')]:assert (r/name).read_bytes().startswith((r/original).read_bytes())
record={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'PASS','validator':'jsonschema '+version('jsonschema')+' Draft202012Validator (existing local dependency; no install/network)','test_results_schema':'schemas/phase1-test-results.schema.json','checks':12,'parent_checks':34,'validated_actual_success_envelopes_including_repeated_projections':count,'preserved_originals':preserved,'history_append_only':True}
(r/'audit/phase1/schema-validation.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record))
