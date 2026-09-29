"""Final bounded inspection of this stage's owned state and prior non-secret production metadata."""
import datetime,hashlib,json,os,pathlib,re,socket,subprocess,tarfile,sys
import psutil
from record import ROOT as R,AREA as A,environment
continuation='--continuation' in sys.argv
base=R/json.loads((R/'.phase3b/continuation.json').read_text())['evidence'] if continuation else R/'audit/phase3b'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
head=subprocess.check_output(['/usr/bin/git','-C',str(R/'.phase1/upstream'),'rev-parse','HEAD'],env=environment(),text=True).strip();dirty=subprocess.check_output(['/usr/bin/git','-C',str(R/'.phase1/upstream'),'status','--porcelain'],env=environment(),text=True).strip();assert head=='477b4f420553e8a52c2fbccc464d7561b239c443' and not dirty
lock=json.loads((R/'docs/UPSTREAM_LOCK.json').read_text());assert sha(A/'host/cli/lib/bin.js')==lock['cli_sha256'];node=json.loads((R/'.phase3b/layout.json').read_text())['node'];version=subprocess.check_output([node,str(A/'host/cli/lib/bin.js'),'--version'],env=environment(),text=True).strip();assert version=='0.1.7-rc.2'
processes=json.loads((A/'processes.json').read_text());states=[]
for key in ['host_pid','broker_pid']:
 pid=processes.get(key);assert not pid or not psutil.pid_exists(pid),(key,pid,'still alive');states.append({'kind':key,'pid':pid,'stopped':True})
identities=0
for f in (A/'dsh-home/science-execution/kernels').glob('*/identity.json'):
 x=json.loads(f.read_text());identities+=1
 try:p=psutil.Process(x['pid']);assert p.create_time()!=x['create_time'],'owned kernel still alive'
 except psutil.NoSuchProcess:pass
assert not list((A/'dsh-home/science-execution/kernels').glob('*/connection-*.json'));assert not (A/'broker.sock').exists();assert not (A/'model.sock').exists()
for port in [19001,19002]:
 with socket.socket() as s:s.settimeout(.3);assert s.connect_ex(('127.0.0.1',port))!=0,port
profile=json.loads((A/'dsh-home/profiles/science/package.json').read_text())
if continuation:
 assert all(x in profile.get('dependencies',{}) for x in ['dsh-lab-science','phase3-test-driver'])
 assert json.loads((base/'native-uninstalled.json').read_text())['status']=='PASS'
else:
 assert profile['dsh']['profile']['bundles']==['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app'];assert not any(x in profile.get('dependencies',{}) for x in ['dsh-lab-science','phase3-test-driver'])
latest=json.loads((R/'audit/phase3b/latest-package.json').read_text());archive=R/latest['file'];assert sha(archive)==latest['sha256'];files=[]
with tarfile.open(archive) as tf:
 for m in tf:
  assert m.isfile() and m.name.startswith('package/');name=m.name.removeprefix('package/');assert not any(x in name.lower() for x in ['connection-','node_modules','test-driver','.env','cookie','audit/']);data=tf.extractfile(m).read();assert data==(R/'packages/dsh-lab-science'/name).read_bytes();files.append(name)
  if continuation:assert data==(A/'dsh-home/profiles/science/node_modules/dsh-lab-science'/name).read_bytes()
production=[]
for old in json.loads((R/'audit/phase1/production-metadata-midrun.json').read_text())['files']:
 p=pathlib.Path(old['path'])
 try:s=p.lstat();now={'path':str(p),'size':s.st_size,'mtime_ns':s.st_mtime_ns,'ctime_ns':s.st_ctime_ns,'mode':s.st_mode,'symlink_target':os.readlink(p) if p.is_symlink() else None}
 except FileNotFoundError:now={'path':str(p),'exists':False}
 production.append({'path':str(p),'unchanged':now==old,'method':'lstat/readlink only; contents not read'})
 assert now==old,('selected production metadata changed; investigate without reading credentials',str(p))
original=json.loads((R/'audit/phase3/EVIDENCE_MANIFEST.json').read_text());unchanged=[]
for x in original['files']:
 name=x['path']
 if name.startswith(('audit/phase0/','audit/phase1/','audit/phase2/','audit/phase3/','docs/PHASE1_','docs/PHASE2_','locks/')) or name in ['science-record.schema.json','records.json','ACCEPTANCE_POLICY (1).json','05_ACCEPTANCE_PLAN.md','PHASE1_AUTHORIZATION.md','PHASE2_AUTHORIZATION.md','docs/ADR-020-PERSISTENT-RECEIPTS.md','schemas/science-execution-v2.schema.json'] or name.startswith('dist/'):
  p=R/name;assert p.exists() and sha(p)==x['sha256'],name;unchanged.append(name)
scanned=[];hits=[];canary_hits=[]
for scanbase in [base/'snapshots/runtime-evidence',R/'audit/phase3b/browser',R/'audit/phase3b/delivery',R/'audit/phase3b/logs',base]:
 for p in scanbase.rglob('*'):
  if not p.is_file() or p.suffix not in ['.json','.jsonl','.log','.txt','.md'] or p.stat().st_size>32*1024*1024:continue
  text=p.read_text(errors='replace');scanned.append(str(p.relative_to(R)))
  if re.search(r'[?&](?:token|auth|key)=[A-Za-z0-9_-]{20,}',text,re.I):hits.append(str(p.relative_to(R)))
  if scanbase.name=='runtime-evidence' and any(x in text for x in ['SYNTHETIC_HOST_DENIED_CANARY_1c420','SYNTHETIC_PRIVATE_MARKER_9e1bf']):canary_hits.append(str(p.relative_to(R)))
assert not hits,hits;assert not canary_hits,canary_hits
result={'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_commit':head,'source_dirty':False,'cli_version':version,'cli_sha256':sha(A/'host/cli/lib/bin.js'),'package':latest,'package_members_match_source':len(files),'owned_processes':states,'kernel_identities_checked':identities,'connection_files':0,'private_socket_removed':True,'ports_closed':[19001,19002],'native_plugins_removed':True,'base_web_profile_preserved':True,'production_metadata':production,'production_limit':'Only selected prior non-secret lstat/readlink observations; no credential/config content or global filesystem scan','historical_files_unchanged':unchanged,'privacy_scan':{'text_files':len(scanned),'query_token_hits':hits,'runtime_canary_hits':canary_hits,'scope':'own stage outputs and declared canaries; not exhaustive secret detection'},'test_instances_stopped':True,'MODEL_LIVE_TEST':'NOT_RUN','LLM_REVIEWER_LIVE':'NOT_RUN','NEXT_PHASE_AUTHORIZED':'NO'}
if continuation:
 result.update(native_plugins_removed=False,installed_inactive=True,uninstall_then_reinstall_verified=True,package_members_match_installed=len(files),model_socket_removed=True)
(base/'final-inspection.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS stopped processes/ports, preserved history, package/source/install match and bounded privacy checks')
