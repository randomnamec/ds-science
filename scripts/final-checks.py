#!/usr/bin/env python3
"""Bounded integrity and cleanup checks. Never reads production configuration contents."""
import pathlib,json,hashlib,subprocess,datetime,os,re,socket
r=pathlib.Path(__file__).resolve().parents[1];up=r/'.phase1/upstream';now=datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
commit=subprocess.check_output(['/usr/bin/git','-C',str(up),'rev-parse','HEAD'],text=True).strip()
status=subprocess.check_output(['/usr/bin/git','-C',str(up),'status','--porcelain','--untracked-files=normal'],text=True)
assert commit=='477b4f420553e8a52c2fbccc464d7561b239c443' and status==''
rows=[]
for directory,dirs,files in os.walk(up):
 dirs[:]=[x for x in dirs if x not in ['node_modules','.git','vendor','.cache']]
 d=pathlib.Path(directory);parts=d.relative_to(up).parts
 for name in files:
  p=d/name
  if p.is_symlink():continue
  if 'lib' in parts or ('apps' in parts and 'dist' in parts) or name.endswith('.node') or name=='client-build-environment.json':
   rows.append({'path':str(p.relative_to(up)),'bytes':p.stat().st_size,'sha256':sha(p)})
assert 100<len(rows)<20000
artifact={'at':now,'source_commit':commit,'files':sorted(rows,key=lambda x:x['path']),'total_bytes':sum(x['bytes'] for x in rows),'exclusions':'node_modules, vendor and VCS are excluded; dependency lock independently pinned'}
manifest=r/'audit/phase1/host-build-integrity.json';manifest.write_text(json.dumps(artifact,indent=2)+'\n')
lock=json.loads((r/'docs/UPSTREAM_LOCK.json').read_text());lock.update({'source_dirty':False,'actual_cli':str(up/'apps/cli/lib/bin.js'),'source_package_version':json.loads((up/'package.json').read_text())['version'],'cli_package_version':json.loads((up/'apps/cli/package.json').read_text())['version'],'host_artifact_manifest':'audit/phase1/host-build-integrity.json','host_artifact_manifest_sha256':sha(manifest),'host_artifact_count':len(rows),'dependency_lock':'locks/upstream.pnpm-lock.yaml','dependency_lock_sha256':sha(up/'pnpm-lock.yaml'),'verified_at':now,'test_homes':[str(r/'.phase1/dsh-home'),str(r/'.phase1/clean-dsh-home')],'test_ports':[18971,18972],'compatibility_exemptions_used':False})
assert sha(r/'locks/upstream.pnpm-lock.yaml')==lock['dependency_lock_sha256'];(r/'docs/UPSTREAM_LOCK.json').write_text(json.dumps(lock,indent=2)+'\n')
meta=json.loads((r/'audit/phase1/production-metadata-midrun.json').read_text());comparison=[]
for entry in meta['files']:
 p=pathlib.Path(entry['path'])
 if entry.get('exists') is False:same=not p.exists()
 else:
  st=p.lstat();same=all(entry[k]==getattr(st,'st_'+k) for k in ['size','mtime_ns','ctime_ns','mode'])
 comparison.append({'path':str(p),'unchanged_since_midrun':same});assert same
cleanup=[]
for home in ['dsh-home','clean-dsh-home']:
 profile=r/'.phase1'/home/'profiles/science';m=json.loads((profile/'package.json').read_text());assert not m.get('dependencies');assert m['dsh']['profile']['bundles']==['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app']
 for name in ['dsh-lab-science','phase1-test-driver']:assert not (profile/'node_modules'/name).exists()
 locks=[str(p.relative_to(r)) for p in profile.rglob('*.lock') if 'node_modules' not in p.parts];assert not locks
 cleanup.append({'home':home,'packages_removed':True,'base_bundles_preserved':True,'locks':locks,'metadata_files':len(list((r/'.phase1'/home/'science-state').glob('*.json')))})
for port in [18971,18972]:
 s=socket.socket();s.settimeout(.5);assert s.connect_ex(('127.0.0.1',port))!=0;s.close()
owned=[]
for name in ['host-process.json','host-clean-process.json']:
 rec=json.loads((r/'.phase1'/name).read_text());p=subprocess.run(['/bin/ps','-p',str(rec['pid']),'-o','pid='],capture_output=True,text=True);assert p.returncode!=0;owned.append({'pid':rec['pid'],'stopped':True})
leaks=[];scan_count=0
for p in (r/'audit/phase1').rglob('*'):
 if p.suffix not in ['.log','.txt','.json','.jsonl','.md'] or not p.is_file() or p.stat().st_size>32*1024*1024:continue
 text=p.read_text(errors='replace');scan_count+=1
 if re.search(r'[?&]token=(?!\[REDACTED\])[^\s"<>]+',text):leaks.append(str(p.relative_to(r)))
assert not leaks
start=json.loads((r/'audit/phase1/phase1-start.json').read_text());unchanged=[]
for path,digest in start['baseline'].items():
 if path in ['PROJECT_STATE.json','docs/DECISION_LOG.md','docs/IMPLEMENTATION_BACKLOG.md']:continue
 assert sha(r/path)==digest,path;unchanged.append(path)
result={'at':now,'status':'PASS','test_mode':'BOUNDED_LOCAL_FINAL_INSPECTION','source_dirty':False,'host_build_files':len(rows),'production_metadata':comparison,'production_limit':'First Phase1 metadata sample was mid-run; no full pre/post config-content comparison. Selected mtimes predate Phase1, isolated runtime cannot read/write production home. No credentials/session contents read.','profiles':cleanup,'owned_processes':owned,'ports_closed':[18971,18972],'log_token_scan':{'files':scan_count,'unredacted_query_token_files':leaks,'limitation':'pattern scan, not exhaustive secret detection; no real credentials were ingested'},'unchanged_original_files':unchanged}
(r/'audit/phase1/final-inspection.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS: pinned source clean, artifacts hashed, both profiles uninstalled, processes/ports/locks cleaned, original files preserved, bounded privacy checks')
