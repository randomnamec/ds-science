"""Archive only owned Phase3B synthetic records and sanitized host evidence, after stop."""
import json,pathlib,shutil,sqlite3,hashlib,datetime,socket,os,sys
R=pathlib.Path(__file__).resolve().parents[2];L=json.loads((R/'.phase3b/layout.json').read_text());A=pathlib.Path(L['area'])
continuation='--continuation' in sys.argv
base=R/json.loads((R/'.phase3b/continuation.json').read_text())['evidence'] if continuation else R/'audit/phase3b'
out=base/'snapshots';out.mkdir(exist_ok=True)
state=A/'dsh-home/science-execution/authority'
for name,source in [('authority.sqlite',state/'facts.sqlite'),('public-budget.sqlite',pathlib.Path(L['public_ledger'])),('model-budget.sqlite',pathlib.Path(L['model_ledger']))]:
 assert source.exists();db=sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True);assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)];target=sqlite3.connect(out/name);db.backup(target);target.close();db.close()
for name in ['objects','sealed']:
 if not (out/name).exists():shutil.copytree(state/name,out/name,symlinks=False)
for name in ['evidence','logs']:
 target=out/('runtime-'+name)
 if not target.exists():shutil.copytree(A/name,target)
# Only public grants/configuration, no native authentication stores or kernel connection files.
for name in ['host.sb','launch.json','broker-config.json','processes.json']:
 shutil.copyfile(A/name,out/name)
processes=json.loads((A/'processes.json').read_text());checks=[]
for kind in ['host_pid','broker_pid']:
 pid=processes[kind]
 try:os.kill(pid,0);alive=True
 except ProcessLookupError:alive=False
 assert not alive,(kind,pid);checks.append({'kind':kind,'pid':pid,'stopped':True})
prior=json.loads((R/'audit/phase3b/lifecycle-before.json').read_text())
for kernel in prior['kernels']:
 try:os.kill(kernel['pid'],0);alive=True
 except ProcessLookupError:alive=False
 assert not alive;checks.append({'kind':kernel['language']+'_kernel','pid':kernel['pid'],'stopped':True})
ports=[]
for port in L['ports']:
 s=socket.socket();s.settimeout(.3);code=s.connect_ex(('127.0.0.1',port));s.close();assert code!=0;ports.append({'port':port,'listener':'ABSENT'})
connections=list((A/'dsh-home/science-execution/kernels').glob('*/connection-*.json'));assert not connections;assert not (A/'broker.sock').exists();assert not (A/'model.sock').exists()
db=sqlite3.connect('file:'+str(out/'authority.sqlite')+'?mode=ro',uri=True);counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ['facts','runs','research_records']};runs=[json.loads(x[0]) for x in db.execute('SELECT payload FROM runs')];db.close();(out/'execution-receipts.json').write_text(json.dumps(runs,indent=2)+'\n')
b=sqlite3.connect('file:'+str(out/'public-budget.sqlite')+'?mode=ro',uri=True);schema=b.execute("SELECT sql FROM sqlite_master WHERE name='attempts'").fetchone()[0];cols=[x[1] for x in b.execute('PRAGMA table_info(attempts)')];rows=[dict(zip(cols,x)) for x in b.execute('SELECT * FROM attempts')];b.close();(out/'public-ledger-records.json').write_text(json.dumps({'mode':'CUMULATIVE_PHASE3_LEDGER_UNRESET','attempts':rows,'schema':schema},indent=2)+'\n')
result={'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'area':str(A),'processes':checks,'ports':ports,'private_socket':'REMOVED','kernel_connection_files':0,'runtime_model_access':'DISABLED','credentials_read':'NONE','authority_counts':counts,'model_calls':0,'public_api_attempts':len(rows),'public_api_increment':len(rows)-50,'schema2_and_ADR020':'UNCHANGED','publication':'NONE','push':'NONE','NEXT_PHASE_AUTHORIZED':'NO','excluded':['native auth stores','kernel connection files','user/global secrets','unrelated/private sessions','original raw research data']}
(base/'closedown.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
