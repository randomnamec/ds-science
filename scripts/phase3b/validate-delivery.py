"""Check the current delivery without running kernels, providers or new public requests."""
import ast,datetime,json,hashlib,pathlib,re,sqlite3,subprocess
import jsonschema
R=pathlib.Path(__file__).resolve().parents[2];A=R/'audit/phase3b';L=json.loads((R/'.phase3b/layout.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();checked=[]
for base in [R/'packages/dsh-lab-science',R/'scripts/phase3b',R/'tests/phase3b']:
 for p in base.rglob('*'):
  if not p.is_file() or '__pycache__' in p.parts:continue
  if p.suffix=='.py':ast.parse(p.read_text(),filename=str(p));checked.append(str(p.relative_to(R)))
  elif p.suffix=='.mjs':subprocess.run([L['node'],'--check',str(p)],check=True,capture_output=True);checked.append(str(p.relative_to(R)))
jsons=[]
for p in [*A.rglob('*.json'),*R.glob('PROJECT_STATE.json'),* (R/'docs').glob('PHASE3B*.json')]:
 if p.is_file():json.loads(p.read_text());jsons.append(str(p.relative_to(R)))
for p in (R/'schemas').glob('*.schema.json'):jsonschema.Draft202012Validator.check_schema(json.loads(p.read_text()))
execschema=json.loads((R/'schemas/science-execution-v2.schema.json').read_text());researchschema=json.loads((R/'schemas/science-research-v3.schema.json').read_text())
runs=json.loads((A/'snapshots/execution-receipts.json').read_text());validated=0
for run in runs:jsonschema.validate(run,execschema);validated+=1
conn=sqlite3.connect('file:'+str(A/'snapshots/authority.sqlite')+'?mode=ro',uri=True);rows=conn.execute('SELECT payload FROM research_records').fetchall();conn.close()
for (row,) in rows:jsonschema.validate(json.loads(row),researchschema)
plan=json.loads((R/'docs/PHASE3B_TEST_PLAN.json').read_text());result=json.loads((R/'docs/PHASE3B_TEST_RESULTS.json').read_text());state=json.loads((R/'PROJECT_STATE.json').read_text());base=json.loads((A/'baseline/PROJECT_STATE.json').read_text());
assert len(result['parent_acceptance'])==34 and len(result['model_checks'])==6 and len(result['challenge_results'])==20
assert all(x['result']=='NOT_RUN' and x['actual_requests']==0 for x in result['model_checks']);assert result['semantic_metrics']['actual_live_observations']==0
assert result['PHASE3_OVERALL']=='PARTIAL' and result['NEXT_PHASE_AUTHORIZED']=='NO' and state['NEXT_PHASE_AUTHORIZED'] is False
for key in ['phase0','phase1','phase2']:assert state[key]==base[key]
for path,digest in [('PHASE3B_AUTHORIZATION.md',plan['authorization_sha256']),('docs/PHASE3_MODEL_BUDGET_PROPOSAL.md',plan['proposal_sha256']),('tests/phase3b/runtime-challenges.json',plan['runtime_fixture_sha256']),('tests/phase3b/scoring-private.json',plan['scoring_private_sha256']),('docs/PHASE3B_TEST_PLAN.json',result['freeze']['sha256'])]:assert sha(R/path)==digest,path
assert sha(R/'audit/phase3/EVIDENCE_MANIFEST.json')==json.loads((A/'baseline-verification.json').read_text())['verified_phase3_manifest']
# Only links authored in current stage, not guessed remote URLs or historic workspace references.
links=[]
for p in [R/'README.md',* (R/'docs').glob('PHASE3B*.md')]:
 for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
  if target.startswith(('https://','http://','#')):continue
  target=target.split('#')[0];q=(p.parent/target).resolve();assert q.exists(),(p,target);links.append(target)
ledger=json.loads((A/'MODEL_BUDGET_LEDGER.json').read_text());assert ledger['request_count']==0 and ledger['usage_estimated_USD']=='0.000000000';assert ledger['unknown_reserved_USD']=='0.000000000' and ledger['approved_USD']=='0.600000000'
assert json.loads((A/'closedown.json').read_text())['status']=='PASS';assert json.loads((A/'final-inspection.json').read_text())['status']=='PASS'
result={'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'syntax_files':len(checked),'json_files':len(jsons),'execution_receipts_schema2':validated,'research_records_schema3':len(rows),'local_links':len(links),'frozen_hashes':'UNCHANGED','phase3a_manifest_bytes':'UNCHANGED','phase0_1_2_state_objects':'UNCHANGED','parent_acceptance_count':34,'new_parent_passes':0,'model_live_tests':'ALL_6_NOT_RUN_BLOCKED','model_requests':0,'budget_reset':False,'source':'local schema/hash/links checks; does not imply semantic/model/billing verification'}
(A/'delivery-validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
