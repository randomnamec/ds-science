"""Bounded delivery consistency checks. No credentials or network are accessed."""
import collections, datetime, hashlib, json, pathlib, re, socket, sqlite3, tarfile

R=pathlib.Path(__file__).resolve().parents[2]
D=R/json.loads((R/'.phase3b/continuation.json').read_text())['evidence']
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
L=read(R/'.phase3b/layout.json');A=pathlib.Path(L['area'])
s=read(R/'PROJECT_STATE.json');t=read(R/'docs/PHASE3B_TEST_RESULTS.json')
old=read(D/'baseline/PROJECT_STATE.json')
for key in ['phase0','phase1','phase2']:assert s[key]==old[key],key
assert s['phase3b']['blockers']==t['preflight']['blockers']==['CREDENTIAL_NOT_CONFIGURED']
assert s['phase3b']['status']==t['PHASE3B_STATUS']=='BLOCKED'
assert s['phase3']['phase3_overall']==t['PHASE3_OVERALL']=='PARTIAL'
assert t['MODEL_LIVE_TEST']==t['LLM_REVIEWER_LIVE']=='NOT_RUN'
assert t['NEXT_PHASE_AUTHORIZED']=='NO' and s['NEXT_PHASE_AUTHORIZED'] is False
assert all(x['result']=='NOT_RUN' and x['actual_requests']==0 for x in t['model_checks'])
assert len(t['model_checks'])==6 and len(t['challenge_results'])==20
am=read(R/'docs/PHASE3B_ACCEPTANCE_MAP.json')
parents={x['id']:x['result'] for x in am['parents']}
assert parents==old['phase3']['original_parent_results'] and len(parents)==34
assert dict(collections.Counter(parents.values()))=={'PASS':11,'NOT_RUN':22,'LIVE_PASS':1}
proof=read(R/'.phase3b/capacity-proof.json')
for field,path in [('authorization_sha256','PHASE3B_AUTHORIZATION.md'),('proposal_sha256','docs/PHASE3_MODEL_BUDGET_PROPOSAL.md'),('plan_sha256','docs/PHASE3B_TEST_PLAN.json'),('addendum_sha256','PHASE3B_UNBLOCK_ADDENDUM.md')]:assert sha(R/path)==proof[field]
assert proof['bound']['inputTokens']*300+proof['bound']['outputTokens']*1200==316972800
gate=read(R/'.phase3b/unblock-ready.json')
for path,h in gate['entrypoint_hashes'].items():assert sha(R/path)==h,path
assert sha(R/gate['transport_results'])==gate['transport_results_sha256']
assert sha(R/gate['auth_process_results'])==gate['auth_process_results_sha256']
transport=read(R/gate['transport_results'])
assert transport['package']==gate['version']=='0.3.1-phase3b.9'
assert len(transport['results'])==21 and all(x['status']=='PASS' for x in transport['results'])
ledger=read(R/'audit/phase3b/MODEL_BUDGET_LEDGER.json')
assert ledger['request_count']==0 and ledger['capacity_activation'] is None
assert ledger['grant_sha256']==read(D/'baseline/audit/phase3b/MODEL_BUDGET_LEDGER.json')['grant_sha256']
assert all(ledger[x]=='0.000000000' for x in ['usage_estimated_USD','unknown_reserved_USD','active_reserved_USD'])
db=sqlite3.connect('file:'+L['model_ledger']+'?mode=ro',uri=True)
assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
assert db.execute('SELECT count(*) FROM requests').fetchone()[0]==0;db.close()
db=sqlite3.connect('file:'+str(D/'snapshots/public-budget.sqlite')+'?mode=ro',uri=True)
assert db.execute('SELECT count(*) FROM attempts').fetchone()[0]==50;db.close()
assert not (A/'model.sock').exists() and not (A/'broker.sock').exists()
for port in L['ports']:
    with socket.socket() as sock:
        sock.settimeout(.2);assert sock.connect_ex(('127.0.0.1',port))!=0
package=read(R/'audit/phase3b/latest-package.json');assert sha(R/package['file'])==package['sha256']
members=0
with tarfile.open(R/package['file']) as tf:
    for m in tf:
        name=m.name.removeprefix('package/');data=tf.extractfile(m).read()
        assert data==(R/'packages/dsh-lab-science'/name).read_bytes()
        assert data==(A/'dsh-home/profiles/science/node_modules/dsh-lab-science'/name).read_bytes();members+=1
links=0
for name in ['docs/PHASE3B_SUMMARY.md','docs/PHASE3B_PREFLIGHT.md','README.md']:
    p=R/name
    for target in re.findall(r'\]\(([^\s)]+)\)',p.read_text()):
        if target.startswith(('https://','http://','#')):continue
        assert (p.parent/target).resolve().is_file(),(name,target);links+=1
manifest=read(R/'audit/phase3b/EVIDENCE_MANIFEST.json')
paths=set()
for x in manifest['files']:
    assert x['path'] not in paths;paths.add(x['path']);p=R/x['path']
    assert p.is_file() and p.stat().st_size==x['bytes'] and sha(p)==x['sha256'],x['path']
root=read(R/'audit/EVIDENCE_MANIFEST.json')
assert root['phase3b']['manifest_sha256']==sha(R/'audit/phase3b/EVIDENCE_MANIFEST.json')
result={'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'manifest_files_verified':len(paths),'package_source_installed_members_verified':members,
        'current_markdown_local_links_verified':links,'original_34_unchanged':True,
        'phase0_to_2_state_unchanged':True,'formal_grant_unchanged':True,
        'official_requests':0,'local_transport_assertions':21,'only_blocker':'CREDENTIAL_NOT_CONFIGURED',
        'ports_closed':L['ports'],'MODEL_LIVE_TEST':'NOT_RUN','LLM_REVIEWER_LIVE':'NOT_RUN',
        'NEXT_PHASE_AUTHORIZED':'NO'}
# No manifest digest in this result: including it in the next index avoids a hash cycle.
(D/'delivery-validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
