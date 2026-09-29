"""Export only owned synthetic facts/artifacts and selected already-redacted test logs, never runtime keys."""
import datetime,hashlib,json,pathlib,shutil,sqlite3
from record import ROOT as R,AREA as A
out=R/'audit/phase2/example-artifacts';out.mkdir(exist_ok=True);index=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def save(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')
def envelope(x):return json.loads(next(b['text'] for b in x['result']['message']['content'] if b['type']=='text'))['data']
for label,base,pointer in [('main',A,'latest-examples.json'),('second',A/'second','second-examples.json')]:
 authority=base/'dsh-home/science-execution/authority';db=sqlite3.connect('file:'+str(authority/'facts.sqlite')+'?mode=ro',uri=True)
 facts={i:json.loads(p) for i,p in db.execute('SELECT id,payload FROM facts')};runs={i:json.loads(p) for i,p in db.execute('SELECT id,payload FROM runs')};assert all(x['test_mode']=='SYNTHETIC_DEV_ONLY' for x in runs.values())
 examples=json.loads((R/'audit/phase2'/pointer).read_text())
 for result in examples['results']:
  if 'language' not in result:continue
  language=result['language'];initial=envelope(result['run']);repro=envelope(result['reproduction']);assert repro['status']=='PASS'
  for kind,runid in [('first',initial['run_id']),('clean-replay',repro['replay_run_id'])]:
   run=runs[runid];assert run['request_status']=='succeeded';dest=out/label/language/kind;dest.mkdir(parents=True,exist_ok=True);save(dest/'receipt.json',run)
   relevant={key:facts[run[key]] for key in ['snapshot_id','code_id','recipe_id','environment_id']};save(dest/'registered-facts.json',relevant)
   for name,fact in [('data.csv',relevant['snapshot_id']),('analysis.py' if language=='python' else 'analysis.R',relevant['code_id'])]:
    ref=fact['content'];b=(authority/'objects'/ref['sha256']).read_bytes();assert sha(b)==ref['sha256'] and len(b)==ref['bytes'];(dest/name).write_bytes(b)
   for artifact in run['artifacts']:
    b=(authority/'sealed'/runid/artifact['name']).read_bytes();assert sha(b)==artifact['sha256'] and len(b)==artifact['bytes'];(dest/artifact['name']).write_bytes(b)
   checks=[x for x in facts.values() if x.get('kind')=='CheckRecord' and x.get('run_id')==runid];assert any(x['status']=='PASS' for x in checks);save(dest/'checks.json',checks)
   save(dest/'reproduction.json',repro);index.append({'instance':label,'language':language,'kind':kind,'run_id':runid,'recipe_id':run['recipe_id'],'environment_spec_id':run['environment_spec_id'],'prefix':run['observed_prefix'],'artifacts':run['artifacts'],'directory':str(dest.relative_to(R))})
 # SQLite backup is a consistent snapshot of synthetic authority facts, not native/private session storage.
 backup=R/'audit/phase2/snapshots'/('authority-'+label+'.sqlite');backup.parent.mkdir(exist_ok=True);assert not backup.exists();copy=sqlite3.connect(backup);db.backup(copy);copy.close();db.close()
assert {x['prefix'] for x in index}=={str(A/'env1'),str(A/'env2')};assert len({x['environment_spec_id'] for x in index})==1
save(out/'index.json',{'status':'PASS','mode':'READ_ONLY_EXPORT_OF_REAL_REGISTERED_SYNTHETIC_BYTES','entries':index,'package':json.loads((R/'audit/phase2/latest-package.json').read_text()),'numeric_tolerance':{'atol':1e-10,'rtol':1e-8},'MODEL_LIVE_TEST':'NOT_RUN'})
copied=[]
for label,base in [('main',A),('second',A/'second')]:
 for sub,pattern in [('logs','*'),('evidence','*jsonl')]:
  for p in sorted((base/sub).glob(pattern)):
   if not p.is_file() or p.stat().st_size>32*1024*1024:continue
   # Only current final release logs (second uses a single synthetic test log).
   if p.name[0].isdigit() and p.name<'20260926T1621':continue
   dest=R/'audit/phase2/runtime-evidence'/label/sub/p.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);copied.append({'source':str(p),'file':str(dest.relative_to(R)),'sha256':sha(dest.read_bytes())})
save(R/'audit/phase2/runtime-evidence/index.json',{'scope':'Owned synthetic test events and already-redacted launcher logs only; no Jupyter connection files, browser cookies, DSH auth storage or user/private sessions read','files':copied})
print('Exported',len(index),'real original/replay runs, 2 synthetic authority snapshots and',len(copied),'selected controlled logs')
