"""Bounded metadata/privacy/artifact inspection; no credential, cookie or private-session reads."""
import datetime,hashlib,json,os,pathlib,re,socket,subprocess,tarfile
import psutil
from record import ROOT as R,AREA as A,environment
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
old=json.loads((R/'audit/phase1/production-metadata-midrun.json').read_text());production=[]
for entry in old['files']:
 p=pathlib.Path(entry['path'])
 try:s=p.lstat();now={'path':str(p),'size':s.st_size,'mtime_ns':s.st_mtime_ns,'ctime_ns':s.st_ctime_ns,'mode':s.st_mode,'symlink_target':os.readlink(p) if p.is_symlink() else None}
 except FileNotFoundError:now={'path':str(p),'exists':False}
 assert now==entry,(str(p),'selected metadata changed');production.append({'path':str(p),'unchanged_since_phase1_sample':True,'method':'lstat/readlink only; contents not read'})
source=R/'.phase1/upstream';env=environment();head=subprocess.check_output(['/usr/bin/git','-C',str(source),'rev-parse','HEAD'],env=env,text=True).strip();dirty=subprocess.check_output(['/usr/bin/git','-C',str(source),'status','--porcelain'],env=env,text=True).strip();assert head=='477b4f420553e8a52c2fbccc464d7561b239c443' and not dirty
lock=json.loads((R/'docs/UPSTREAM_LOCK.json').read_text());assert digest(A/'host/cli/lib/bin.js')==lock['cli_sha256'];node=json.loads((R/'.phase2/layout.json').read_text())['node'];cli=subprocess.check_output([node,str(A/'host/cli/lib/bin.js'),'--version'],env=env,text=True).strip();assert cli=='0.1.7-rc.2'
processes=[];identities=0;profiles=[]
for base in [A,A/'second']:
 meta=json.loads((base/'processes.json').read_text())
 for kind in ['host_pid','broker_pid']:
  pid=meta.get(kind)
  if pid:assert not psutil.pid_exists(pid),(kind,pid,'still exists')
  processes.append({'base':str(base),'kind':kind,'pid':pid,'stopped':True})
 for f in (base/'dsh-home/science-execution/kernels').glob('*/identity.json'):
  x=json.loads(f.read_text());identities+=1
  try:p=psutil.Process(x['pid']);assert p.create_time()!=x['create_time'],('owned kernel still exists',x['kernel_id'])
  except psutil.NoSuchProcess:pass
 assert not list((base/'dsh-home/science-execution/kernels').glob('*/connection-*.json'))
 assert not (base/'broker.sock').exists()
 m=json.loads((base/'dsh-home/profiles/science/package.json').read_text());assert m['dsh']['profile']['bundles']==['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app'];assert not m.get('dependencies',{}).get('dsh-lab-science') and not m.get('dependencies',{}).get('phase2-test-driver')
 profiles.append({'base':str(base),'native_plugins_removed':True,'base_web_bundles_preserved':True,'connection_files':0,'private_socket_removed':True})
ports=[]
for port in [18981,18982]:
 with socket.socket() as s:s.settimeout(.5);closed=s.connect_ex(('127.0.0.1',port))!=0
 assert closed,port;ports.append({'port':port,'closed':True})
latest=json.loads((R/'audit/phase2/latest-package.json').read_text());archive=R/latest['file'];assert digest(archive)==latest['sha256'];members=[]
with tarfile.open(archive) as t:
 for member in t:
  assert member.isfile() and member.name.startswith('package/');name=member.name.removeprefix('package/');assert not any(x in name.lower() for x in ['connection-','node_modules','test-driver','.env','cookie']);b=t.extractfile(member).read();assert b==(R/'packages/dsh-lab-science'/name).read_bytes(),name;members.append(name)
scanned=[];hits=[];canary_hits=[]
for base in [R/'audit/phase2/runtime-evidence',R/'audit/phase2/logs',R/'audit/phase2/browser']:
 for p in base.rglob('*'):
  if not p.is_file() or p.suffix not in ['.json','.jsonl','.log','.txt','.md'] or p.stat().st_size>32*1024*1024:continue
  text=p.read_text(errors='replace');scanned.append(str(p.relative_to(R)))
  if re.search(r'[?&](?:token|auth|key)=[A-Za-z0-9_-]{20,}',text,re.I):hits.append(str(p.relative_to(R)))
  if base.name=='runtime-evidence' and any(x in text for x in ['SYNTHETIC_HOST_DENIED_CANARY_1c420','SYNTHETIC_PRIVATE_MARKER_9e1bf']):canary_hits.append(str(p.relative_to(R)))
assert not hits,hits;assert not canary_hits,canary_hits
original=json.loads((R/'audit/phase1/EVIDENCE_MANIFEST.json').read_text());unchanged=[]
for x in original['files']:
 p=R/x['path']
 if x['path'].startswith(('audit/phase1/','dist/','docs/PHASE1_')) or x['path'] in ['science-record.schema.json','records.json','ACCEPTANCE_POLICY (1).json','05_ACCEPTANCE_PLAN.md','PHASE1_AUTHORIZATION.md']:
  assert p.exists() and digest(p)==x['sha256'],x['path'];unchanged.append(x['path'])
result={'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'mode':'BOUNDED_FINAL_METADATA_AND_OWNED_SYNTHETIC_EVIDENCE_INSPECTION','source_commit':head,'source_dirty':False,'cli_version':cli,'cli_sha256':digest(A/'host/cli/lib/bin.js'),'production_metadata':production,'production_limit':'Selected Phase1 metadata comparison only; no credential/config content reads, no exhaustive global filesystem comparison','owned_processes':processes,'owned_kernel_identities_checked':identities,'profiles':profiles,'ports':ports,'package':latest,'package_members_match_source':len(members),'query_token_scan':{'files':len(scanned),'hits':hits,'current_runtime_canary_hits':canary_hits,'limit':'Pattern and known synthetic-canary checks only; not exhaustive secret detection'},'historical_files_verified':unchanged,'MODEL_LIVE_TEST':'NOT_RUN','test_instances_stopped':True,'NEXT_PHASE_AUTHORIZED':'NO'}
(R/'audit/phase2/final-inspection.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS final inspection:',identities,'owned kernel identities,',len(unchanged),'historical files,',len(scanned),'bounded evidence text files; no active owned hosts/kernels')
