# -*- coding: utf-8 -*-
"""Collect bounded local delivery facts. No network, model, credential or execution."""
import datetime,hashlib,json,pathlib,shutil,socket,sqlite3,subprocess,sys,tarfile,uuid
from record import ROOT as R,AREA as A,LAYOUT as L,environment
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(rel,x):
 p=R/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n' if not isinstance(x,str) else x)
at=datetime.datetime.now(datetime.timezone.utc).isoformat();pkg=json.loads((R/'audit/phase4/package.json').read_text());baseline=json.loads((R/'audit/phase4/baseline-hashes.json').read_text())
core_checks={p:sha(R/p)==value for p,value in baseline.items() if p.startswith('packages/dsh-lab-science/') or p.startswith('.phase3b/')}
assert core_checks and all(core_checks.values())
write('audit/phase5/core-preservation.json',{'at':at,'status':'PASS','unchanged':core_checks,'no_new_core_package':True})
profile=A/'dsh-home/profiles/science';components=[]
# Current resolution links, not every retained package version in the pnpm store.
manifests=[]
for base in [profile/'node_modules',profile/'node_modules/.pnpm/node_modules']:
 manifests.extend(sorted(base.glob('*/package.json'))+sorted(base.glob('@*/*/package.json')))
for path in manifests:
 x=json.loads(path.read_text());key=(x['name'],x['version'])
 if any((c['name'],c['version'])==key for c in components):continue
 components.append({'type':'library','bom-ref':x['name']+'@'+x['version'],'name':x['name'],'version':x['version'],'licenses':[{'license':{'name':x.get('license','UNKNOWN')}}],'hashes':[{'alg':'SHA-256','content':sha(path)}],'properties':[{'name':'scope','value':'isolated profile package manifest; not complete host/Python/R inventory'},{'name':'manifest_path','value':str(path.resolve())}]})
write('audit/phase5/SBOM.cdx.json',{'bomFormat':'CycloneDX','specVersion':'1.5','serialNumber':'urn:uuid:'+str(uuid.uuid4()),'version':1,'metadata':{'timestamp':at,'component':{'type':'application','name':'dsh-lab-science-domains-local-evaluation','version':'0.4.0-alpha.3'}},'components':components})
locks=R/'audit/phase5/locks';locks.mkdir(parents=True,exist_ok=True)
for path in [profile/'pnpm-lock.yaml',R/'packages/dsh-lab-science/locks/science-osx-arm64-explicit.txt',R/'packages/dsh-lab-science/locks/science-osx-arm64-lock.json',R/'docs/UPSTREAM_LOCK.json']:shutil.copyfile(path,locks/path.name)
archive=R/pkg['path'] if not pathlib.Path(pkg['path']).is_absolute() else pathlib.Path(pkg['path']);hits=[]
with tarfile.open(archive) as tf:
 for m in tf.getmembers():
  assert m.isfile() and not m.name.startswith('/') and '..' not in pathlib.PurePosixPath(m.name).parts
  assert not any(x in m.name for x in ['node_modules','fixture','driver','auth.json','.env','__pycache__'])
  data=tf.extractfile(m).read()
  for pattern in [b'-----BEGIN PRIVATE KEY',b'DSH_SCIENCE_DEEPSEEK_API_KEY=',b'access_token=',b'sk-test-',b'127.0.0.1:19011']:
   if pattern in data:hits.append({'path':m.name,'pattern':pattern.decode()})
assert not hits
write('audit/phase5/package-privacy.json',{'status':'PASS_LIMITED_SCAN','members':len(pkg['members']),'test_driver_excluded':True,'credential_files_excluded':True,'literal_pattern_hits':hits,'scope':'Addon archive allowlist and selected markers only. No claim of exhaustive secret detection or same-UID isolation.'})
examples=json.loads((R/'audit/phase4/latest-examples.json').read_text());summaries=[]
for row in examples['results']:
 if 'language' not in row:continue
 def data(key):return row[key]['result']['meta']['result']['data']
 run=data('run');check=data('check');repro=data('reproduction');assert run['request_status']=='succeeded' and check['status']==repro['status']=='PASS'
 out=R/'audit/phase5/examples'/row['language'];out.mkdir(parents=True,exist_ok=True)
 for artifact in run['artifacts']:
  path=A/'dsh-home/science-execution/authority/sealed'/run['run_id']/artifact['name'];assert sha(path)==artifact['sha256'];shutil.copyfile(path,out/artifact['name'])
 for key in ['snapshot','recipe','run','check','reproduction']:write(str(out.relative_to(R)/(key+'.json')),data(key))
 summaries.append({'language':row['language'],'run_id':run['run_id'],'replay_run_id':repro['replay_run_id'],'request_status':run['request_status'],'kernel_process_exit_code':run['kernel_process_exit_code'],'check':check['status'],'reproduce':repro['status'],'details':check['details'],'directory':str(out.relative_to(R))})
write('audit/phase5/examples/results.json',{'status':'PASS_BOTH_REAL_KERNELS','mode':'SCRIPTED_PROVIDER_REAL_INSTALLED_HOST_REAL_COMPUTATION','results':summaries,'not_model_or_biological_validation':True})
processes=json.loads((A/'processes.json').read_text());closed=[]
for key in ['host_pid','broker_pid']:
 p=subprocess.run(['/bin/ps','-p',str(processes[key]),'-o','command='],capture_output=True,text=True);owned=p.returncode==0 and str(A) in p.stdout;assert not owned;closed.append({'role':key,'pid':processes[key],'owned_process_running':False})
for port in L['ports']:
 with socket.socket() as s:s.settimeout(.3);assert s.connect_ex(('127.0.0.1',port))!=0
assert not (A/'broker.sock').exists() and not (A/'model.sock').exists()
write('audit/phase4/closedown.json',{'at':at,'status':'PASS','processes':closed,'ports_closed':L['ports'],'model_socket':False,'broker_socket':False,'public_access':'DISABLED','model_access':'DISABLED','data_retained':True,'profile_installed_inactive':True,'production_modified':False})
p3=json.loads((R/'.phase3b/layout.json').read_text());installed=(pathlib.Path(p3['area'])/'dsh-home/profiles/science/node_modules/dsh-lab-science').resolve()
code='import {PersistentModelBudget as B} from '+json.dumps((installed/'src/model-budget.mjs').as_uri())+';const b=new B(process.argv[1]);console.log(JSON.stringify(b.snapshot()));b.close();'
p=subprocess.run([L['node'],'--input-type=module','-e',code,L['model_ledger']],capture_output=True,text=True,env=environment(),check=True);budget=json.loads(p.stdout);assert budget['request_count']==18 and budget['usage_estimated_USD']=='0.045224100' and budget['unknown_reserved_USD']=='0.000000000'
write('audit/phase5/model-budget-observed.json',{'at':at,'snapshot':budget,'new_official_requests_this_phase':0,'credential_socket_present':(pathlib.Path(p3['area'])/'model.sock').exists(),'supplier_bill_reconciled':False})
ready=subprocess.run(['/usr/bin/python3',str(R/'scripts/phase3b/launch_live.py'),'--prepare'],cwd=R,env=environment(),capture_output=True,text=True,check=True)
write('audit/phase5/phase3b-continuation-ready.json',json.loads(ready.stdout))
write('audit/phase5/compatibility-observed.json',{'at':at,'upstream_commit':subprocess.check_output(['git','-C',str(R/'.phase1/upstream'),'rev-parse','HEAD'],text=True).strip(),'upstream_dirty':bool(subprocess.check_output(['git','-C',str(R/'.phase1/upstream'),'status','--porcelain'],text=True).strip()),'node':subprocess.check_output([L['node'],'--version'],text=True).strip(),'host_version':'0.1.7-rc.2','addon':'0.4.0-alpha.3','core':'0.3.1-phase3b.14','profile':str(profile),'cwd_outside_repository':str(A/'unrelated'),'production_version':'0.1.1-rc.2 (historical selected metadata; not invoked or modified)','other_platforms':'NOT_RUN'})
print('PASS delivery artifacts, locked component inventory, real kernel exports, closedown, unchanged core and Phase3B no-cost readiness')
