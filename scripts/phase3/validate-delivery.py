"""Bounded validation of current local deliverables, frozen plans and old evidence only."""
import datetime,hashlib,json,pathlib,re,sqlite3
import jsonschema
from record import ROOT as R
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for line in (R/'audit/phase3/frozen-plan.sha256').read_text().splitlines():
 expected,path=line.split('  ',1);assert sha(R/path)==expected,path
for line in (R/'audit/phase3/semantic-challenges.sha256').read_text().splitlines():
 expected,path=line.split('  ',1);assert sha(R/path)==expected,path
state=json.loads((R/'PROJECT_STATE.json').read_text());baseline=json.loads((R/'audit/phase3/baseline/PROJECT_STATE.json').read_text())
for key in ['phase0','phase1','phase2']:assert state[key]==baseline[key]
results=json.loads((R/'docs/PHASE3_TEST_RESULTS.json').read_text());policy=json.loads((R/'ACCEPTANCE_POLICY (1).json').read_text());assert set(policy['check_ids'])=={x['id'] for x in results['parent_acceptance']} and len(results['parent_acceptance'])==34
assert results['PHASE3_OVERALL']=='PARTIAL' and results['MODEL_LIVE_TEST']==results['LLM_REVIEWER_LIVE']=='NOT_RUN';assert len(results['checks'])==22 and all(x['result']=='PASS' for x in results['checks']);assert len(results['model_checks'])==6 and all(x['result']=='NOT_RUN' for x in results['model_checks'])
for c in results['checks']:
 for p in c['evidence']:assert (R/p).is_file(),p
parsed=0
for base in [R/'audit/phase3',R/'tests/phase3',R/'packages/dsh-lab-science',R/'schemas']:
 for p in base.rglob('*.json'):
  if any(x in p.parts for x in ['node_modules','__pycache__']):continue
  json.loads(p.read_text());parsed+=1
for p in (R/'docs').glob('PHASE3*.json'):json.loads(p.read_text());parsed+=1
db=sqlite3.connect('file:'+str(R/'audit/phase3/snapshots/authority.sqlite')+'?mode=ro&immutable=1',uri=True)
assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)] and not db.execute('PRAGMA foreign_key_check').fetchall()
validated={}
for table,schema in [('runs','schemas/science-execution-v2.schema.json'),('research_records','schemas/science-research-v3.schema.json')]:
 validator=jsonschema.Draft202012Validator(json.loads((R/schema).read_text()));n=0
 for (payload,) in db.execute('SELECT payload FROM '+table):validator.validate(json.loads(payload));n+=1
 validated[table]=n
db.close();checked_links=[]
docs=[R/'README.md',R/'docs/COMPATIBILITY.md',R/'docs/DECISION_LOG.md',R/'docs/IMPLEMENTATION_BACKLOG.md',*R.glob('docs/PHASE3*.md'),R/'docs/ADR-027-PHASE3-BOUNDARIES.md',*R.glob('audit/phase3/delivery/example-*.md'),R/'audit/phase3/FAILURES_AND_RETESTS.md']
pending=['audit/phase3/EVIDENCE_MANIFEST.json']
for p in docs:
 for link in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)',p.read_text()):
  link=link.strip('<>');target=link.split('#')[0]
  if not target or re.match(r'[a-zA-Z][a-zA-Z0-9+.-]*:',target):continue
  q=(p.parent/target).resolve()
  if str(q.relative_to(R)) in pending:continue
  assert q.exists(),(str(p.relative_to(R)),target);checked_links.append({'document':str(p.relative_to(R)),'target':str(q.relative_to(R))})
result={'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'json_files_parsed':parsed,'frozen_plans_and_challenge_hashes':'UNCHANGED','historical_phase_objects':'UNCHANGED','original_34_ids':'PRESERVED','schema_validated':validated,'integrity_check':'ok','foreign_key_check':[],'local_markdown_links_checked':checked_links,'pending_manifest_link':'Generated and independently hash-verified immediately after this record','package_checks':'audit/phase3/final-inspection.json','MODEL_LIVE_TEST':'NOT_RUN','LLM_REVIEWER_LIVE':'NOT_RUN'}
(R/'audit/phase3/delivery-validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS JSON/schema/frozen hashes/history/links:',parsed,validated,len(checked_links))
