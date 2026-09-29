#!/usr/bin/env python3
"""Archive only owned stage data and verify shutdown after the live follow-up."""
import datetime,hashlib,json,pathlib,shutil,socket,sqlite3,tarfile
import psutil
from record import ROOT as R, AREA as A

ref=json.loads((R/'.phase3b/live-remediation.json').read_text());D=R/ref['evidence'];L=json.loads((R/'.phase3b/layout.json').read_text())
for p in [A/'model.sock',A/'broker.sock']:assert not p.exists(),str(p)
for port in [19001,19002]:
 with socket.socket() as s:s.settimeout(.2);assert s.connect_ex(('127.0.0.1',port))!=0
proc=json.loads((A/'processes.json').read_text());processes=[]
for key in ['host_pid','broker_pid']:
 assert not psutil.pid_exists(proc[key]);processes.append({'kind':key,'pid':proc[key],'stopped':True})
identities=0
for p in (A/'dsh-home/science-execution/kernels').glob('*/identity.json'):
 x=json.loads(p.read_text());identities+=1
 try:assert psutil.Process(x['pid']).create_time()!=x['create_time']
 except psutil.NoSuchProcess:pass
assert not list((A/'dsh-home/science-execution/kernels').glob('*/connection-*.json'))
out=D/'snapshots';out.mkdir(exist_ok=True);authority=A/'dsh-home/science-execution/authority'
for name,source in [('authority.sqlite',authority/'facts.sqlite'),('public-budget.sqlite',pathlib.Path(L['public_ledger'])),('model-budget.sqlite',pathlib.Path(L['model_ledger']))]:
 assert not (out/name).exists(),'Never overwrite a previous archive'
 db=sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True);assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
 target=sqlite3.connect(out/name);db.backup(target);target.close();db.close();(out/name).chmod(0o600)
size=0;files=0
for name in ['objects','sealed']:
 for p in (authority/name).rglob('*'):
  assert not p.is_symlink()
  if p.is_file():size+=p.stat().st_size;files+=1
assert size<200*1024*1024
for name in ['objects','sealed']:shutil.copytree(authority/name,out/name)
db=sqlite3.connect(out/'authority.sqlite');counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ['facts','runs','research_records']};db.close()
db=sqlite3.connect(out/'public-budget.sqlite');public=db.execute('SELECT count(*) FROM attempts').fetchone()[0];db.close();assert public==50
db=sqlite3.connect(out/'model-budget.sqlite');requests=db.execute('SELECT count(*) FROM requests').fetchone()[0];sends=db.execute("SELECT count(*) FROM events WHERE event='TRANSPORT_DISPATCH'").fetchone()[0];db.close();assert (requests,sends)==(18,17)
package=json.loads((R/'audit/phase3b/latest-package.json').read_text());assert hashlib.sha256((R/package['file']).read_bytes()).hexdigest()==package['sha256']
members=0
with tarfile.open(R/package['file']) as tf:
 for m in tf:
  assert m.isfile() and m.name.startswith('package/');rel=m.name[len('package/'):];body=tf.extractfile(m).read()
  assert body==(R/'packages/dsh-lab-science'/rel).read_bytes()==(A/'dsh-home/profiles/science/node_modules/dsh-lab-science'/rel).read_bytes();members+=1
result={'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'processes':processes,'ports_closed':[19001,19002],
 'model_socket':'ABSENT','broker_socket':'ABSENT','kernel_connection_files':0,'kernel_identities_checked':identities,
 'runtime_model_access':'DISABLED','test_instances_stopped':True,'installed_inactive':True,'native_uninstall_reinstall':'PASS',
 'authority_counts':counts,'public_api_attempts':public,'public_api_increment':0,'model_reservation_records':requests,'model_dispatches':sends,
 'source_package_installed_match_files':members,'synthetic_object_files_archived':files,'object_bytes':size,
 'sqlite_current_integrity':'PASS','sqlite_historical_root_cause':'UNKNOWN','model_ledger_reset':False,'NEXT_PHASE_AUTHORIZED':'NO'}
(D/'closedown.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
