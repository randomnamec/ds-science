# -*- coding: utf-8 -*-
"""Collect current no-cost evidence and freeze the continuation entrypoint hashes."""
import ast,hashlib,json,pathlib,socket,subprocess,tarfile,os
from record import ROOT as R,AREA as A,environment
D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];cfg=json.loads((R/'.phase3b/repair-config.json').read_text());L=json.loads((R/'.phase3b/layout.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();rel=lambda p:str(p.relative_to(R));version=cfg['package_version'];P=A/'dsh-home/profiles/science/node_modules/dsh-lab-science'
latest=sorted(D.glob('rehearsal-*/results.json'))[-1];rehearsal=json.loads(latest.read_text());assert rehearsal['status']=='PASS';assert rehearsal['state']['configuration_sha256']==cfg['proof']['configuration_sha256'];assert rehearsal['empty_evidence_zero_admission'] and rehearsal['restart_no_resend']
replay=pathlib.Path(json.loads((latest.parent/'workflow/replay-latest.json').read_text())['result']);assert json.loads(replay.read_text())['status']=='PASS' and json.loads(replay.read_text())['real_png_rendered']
transport=sorted((R/json.loads((R/'.phase3b/continuation.json').read_text())['evidence']).glob('transport-*/results.json'))[-1];v=json.loads(transport.read_text());assert v['status']=='PASS' and v['package']==version
paths=[D/'budget-tests.json',D/'format-tests.json',D/'schema-compatibility.json',D/'regression-results.json',D/'native-uninstalled.json',D/'native-reinstalled.json',latest,replay,transport]
for p in paths:assert json.loads(p.read_text())['status']=='PASS',rel(p)
package=R/'dist'/f'dsh-lab-science-{version}.tgz';members=[]
with tarfile.open(package) as t:
 for m in t:
  assert m.isfile() and m.name.startswith('package/');name=m.name[len('package/'):];data=t.extractfile(m).read();assert data==(R/'packages/dsh-lab-science'/name).read_bytes()==(P/name).read_bytes();assert not any(x in name for x in ['node_modules','scoring-private','runtime-challenges','.env','auth.json','audit/']);members.append(name)
for p in (R/'scripts/phase3b').glob('*repair*.py'):ast.parse(p.read_text(),filename=str(p))
for p in [R/'scripts/phase3b/launch_live.py',R/'tests/phase3b/seed-review-fixture.py']:ast.parse(p.read_text(),filename=str(p))
head=subprocess.check_output(['/usr/bin/git','-C',L['upstream'],'rev-parse','HEAD'],env=environment(),text=True).strip();assert head=='477b4f420553e8a52c2fbccc464d7561b239c443';assert not subprocess.check_output(['/usr/bin/git','-C',L['upstream'],'status','--porcelain'],env=environment(),text=True)
for p in [A/'model.sock',A/'broker.sock']:assert not p.exists(),str(p)
for port in [19001,19002]:
 s=socket.socket();s.settimeout(.1);assert s.connect_ex(('127.0.0.1',port))!=0;s.close()
proc=json.loads((A/'processes.json').read_text());states={}
for k in ['host_pid','broker_pid']:
 pid=proc.get(k)
 if pid:
  try:os.kill(pid,0);states[k]='ALIVE'
  except ProcessLookupError:states[k]='STOPPED'
assert all(v=='STOPPED' for v in states.values()),states
result={'status':'PASS','scope':'CURRENT_INSTALLED_NATIVE_ENGINEERING_ONLY_NO_OFFICIAL_REPAIRED_MODEL_CALL','product_version':version,'package':rel(package),'package_sha256':sha(package),'configuration_sha256':cfg['proof']['configuration_sha256'],'rehearsal':rel(latest),'browser':rel(replay),'transport':rel(transport),'transport_assertions':len(v['results']),'evidence':[rel(p) for p in paths],'artifact_members_match_source_and_installed':len(members),'upstream':head,'upstream_dirty':False,'ports_closed':[19001,19002],'model_access':'DISABLED','owned_processes':states,'MODEL_LIVE_TEST':'NOT_RUN_CURRENT_BUILD','original_scientific_failure_statuses_unchanged':True,'SQLite_root_cause':'UNKNOWN','NEXT_PHASE_AUTHORIZED':'NO'}
(D/'local-results.json').write_text(json.dumps(result,indent=2)+'\n')
entrypoints=['scripts/phase3b/launch_live.py','scripts/phase3b/host.py','scripts/phase3b/record.py','scripts/phase3b/configure-profile.py','scripts/phase3b/finish_repair.py','scripts/phase3b/post-repair-replay.py','tests/phase3b/resume-workflow.mjs','tests/phase3b/repair-browser-replay.mjs','tests/phase3b/driver/index.mjs','tests/phase3b/client.mjs']
gate={'status':'PASS','version':version,'configuration_sha256':cfg['proof']['configuration_sha256'],'evidence':{rel(p):sha(p) for p in [*paths,D/'local-results.json']},'entrypoint_hashes':{p:sha(R/p) for p in entrypoints},'scope':'LOCAL_ENGINEERING_ONLY','official_admission':'SAME_LEDGER_CAPACITY_CHECK_PLUS_PRIVATE_LOCAL_CREDENTIAL'}
(R/'.phase3b/repair-ready.json').write_text(json.dumps(gate,indent=2)+'\n');print(json.dumps(result))
