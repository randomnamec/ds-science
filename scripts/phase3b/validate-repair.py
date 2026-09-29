"""Current delivery checks; never changes scientific acceptance or calls a model."""
import json,pathlib,hashlib,tarfile,subprocess
from record import ROOT as R,AREA as A,environment
D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();m=json.loads((R/'audit/phase3b/EVIDENCE_MANIFEST.json').read_text());errors=[]
for f in m['files']:
 p=R/f['path']
 if not p.is_file() or sha(p)!=f['sha256']:errors.append(f['path'])
assert not errors,errors[:20]
s=json.loads((R/'PROJECT_STATE.json').read_text());old=json.loads((D/'baseline/PROJECT_STATE.json').read_text())
for k in ['phase0','phase1','phase2']:assert s[k]==old[k],k
mapnow=json.loads((R/'docs/PHASE3B_ACCEPTANCE_MAP.json').read_text());mapold=json.loads((D/'baseline/docs/PHASE3B_ACCEPTANCE_MAP.json').read_text());assert mapnow['parents']==mapold['parents'] and mapnow['original_count']==34
ledger=json.loads((D/'ledger-current.json').read_text());base=json.loads((D/'reconciliation-applied.json').read_text())['before'];assert ledger['requests']==base['requests'];assert ledger['events'][:len(base['events'])]==base['events'];assert sum(e['event']=='MANUAL_NON_SEND_RELEASE' for e in ledger['events'])==1;assert ledger['request_count']==18 and ledger['usage_estimated_USD']=='0.045224100' and ledger['unknown_reserved_USD']=='0.000000000';assert sum(e['event']=='TRANSPORT_DISPATCH' for e in ledger['events'])==17
assert ledger['requests'][-1]['status']=='U' and ledger['requests'][-1]['usage'] is None
P=R/'packages/dsh-lab-science'
with tarfile.open(R/'dist/dsh-lab-science-0.3.1-phase3b.10.tgz') as t:
 for rel in ['schemas/science-execution-v2.schema.json','schemas/science-research-v3.schema.json','runtime/deepseek_auth.py']:
  assert t.extractfile('package/'+rel).read()==(P/rel).read_bytes()
for p in D.rglob('*.json'):json.loads(p.read_text())
local=json.loads((D/'local-results.json').read_text());r=json.loads((R/local['rehearsal']).read_text());receiver=json.loads((R/local['rehearsal']).with_name('receiver.json').read_text());assert all(not any(x in json.dumps(y.get('body',{})) for x in ['scoring-private','expected_labels','synthetic_oracle','/Users/','/Volumes/']) for y in receiver)
result=subprocess.run(['/usr/bin/python3',str(R/'scripts/phase3b/launch_live.py'),'--prepare'],cwd=A/'unrelated',env=environment(),capture_output=True,text=True);assert result.returncode==0,result.stderr;preflight=json.loads(result.stdout);assert preflight['network_requests']==0 and preflight['credential_read'] is False
report={'status':'PASS','manifest_files':len(m['files']),'original_phase0_1_2_unchanged':True,'original_34_parent_records_unchanged':True,'all_18_historical_model_rows_unchanged':True,'all_73_original_events_retained':len(base['events'])==73,'manual_release_events':1,'official_http_sends':17,'new_official_http_sends':0,'execution_schema2_and_research_schema3_0_unchanged':True,'auth_resolver_unchanged':True,'current_configuration':s['phase3b']['current_repair']['product']['configuration_sha256'],'current_prepare_outside_repo':preflight,'NEXT_PHASE_AUTHORIZED':'NO'}
(D/'delivery-validation.json').write_text(json.dumps(report,indent=2)+'\n')
# Add only the validation artifact, avoiding a manifest self-hash cycle.
f=R/'audit/phase3b/EVIDENCE_MANIFEST.json';m['delivery_validation']=str((D/'delivery-validation.json').relative_to(R));m['files']=[x for x in m['files'] if x['path']!=m['delivery_validation']]+[{'path':m['delivery_validation'],'bytes':(D/'delivery-validation.json').stat().st_size,'sha256':sha(D/'delivery-validation.json'),'category':'DELIVERY_VALIDATION'}];f.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report))
