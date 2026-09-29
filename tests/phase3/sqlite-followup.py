"""Fixed bounded SQLite matrix using real on-disk databases; no original writes."""
import datetime,hashlib,json,os,pathlib,shutil,sqlite3,subprocess,sys,time
R=pathlib.Path(__file__).resolve().parents[2]
layout=json.loads((R/'.phase3/layout.json').read_text());A=pathlib.Path(layout['area']);OUT=R/'audit/phase3/sqlite';WORK=A/'sqlite'
sys.path.insert(0,str(R/'packages/dsh-lab-science/worker'))
from store import Store,ScienceError,canonical
rows=[]
def check(name,fn):
 start=time.time()
 try:detail=fn();result={'id':name,'status':'PASS','detail':detail}
 except Exception as e:result={'id':name,'status':'FAIL','error':repr(e)}
 rows.append({**result,'started_at':start,'ended_at':time.time()});print(name,result['status'],flush=True)
def hashed(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=R/'audit/phase2/snapshots/authority-main.sqlite';before=hashed(source);copy=WORK/'phase2-safe-copy.sqlite'
assert not copy.exists();shutil.copyfile(source,copy)
def original():
 note=json.loads((R/'audit/phase2/replay-read-note.json').read_text())
 return {'preserved_note':note,'candidate_command_from_source':'python3 scripts/phase2/replay-move.py move','candidate_target':layout['phase2_area_readonly']+'/dsh-home/science-execution/authority/facts.sqlite','command_confidence':'RECONSTRUCTED_FROM_SCRIPT_AND_NOTE_NOT_ORIGINAL_TRANSCRIPT','raw_stderr_file':'UNKNOWN: bounded search of Phase2 logs/browser/runs found no matching raw traceback','original_exit_code':'UNKNOWN','original_time':'UNKNOWN; note says immediately after host stop','classification':'system Python sqlite3 module auxiliary read, not evidence of system sqlite3 CLI failure; no product corruption proven','not_reexecuted':'original move script mutates work paths, so only readonly opening pattern reproduced on safe copy'}
check('SQ-01',original)
read_script='''import sqlite3,json,sys
d=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True)
integrity=d.execute('PRAGMA integrity_check').fetchall();fk=d.execute('PRAGMA foreign_key_check').fetchall()
assert integrity==[('ok',)] and fk==[],(integrity,fk)
assert d.execute('SELECT count(*) FROM facts f LEFT JOIN projects p ON f.project=p.id WHERE p.id IS NULL').fetchone()[0]==0
assert d.execute('SELECT count(*) FROM runs r LEFT JOIN projects p ON r.project=p.id WHERE p.id IS NULL').fetchone()[0]==0
facts={x[0]:x[1] for x in d.execute('SELECT id,project FROM facts')}
for p,raw in d.execute('SELECT project,payload FROM runs'):
 for key,value in json.loads(raw).items():
  if key in ('snapshot_id','code_id','recipe_id','environment_id','recipe_environment_id'): assert facts[value]==p,(key,value)
print(json.dumps({'sqlite_version':sqlite3.sqlite_version,'integrity':integrity,'foreign_keys':fk,'foreign_key_declarations':sum(len(d.execute('PRAGMA foreign_key_list('+t+')').fetchall()) for t in ['projects','facts','runs']),'runs':d.execute('SELECT count(*) FROM runs').fetchone()[0],'facts':len(facts),'application_relationships':'PASS'}))
d.close()
'''
readers=['/usr/bin/python3',str(pathlib.Path(layout['prefix'])/'bin/python')]
def capture(cmd,label):
 start=time.time();p=subprocess.run(cmd,capture_output=True,text=True,timeout=30,env={'PATH':'/usr/bin:/bin','HOME':str(A/'home'),'TMPDIR':str(A/'tmp'),'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1'})
 record={'command':cmd,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr,'started_at':start,'ended_at':time.time()};(OUT/(label+'.json')).write_text(json.dumps(record,indent=2)+'\n');assert p.returncode==0,record;return record
def integrity():
 out=[capture([reader,'-c',read_script,str(copy)],f'initial-reader-{i}') for i,reader in enumerate(readers)]
 out.append(capture(['/usr/bin/sqlite3','-readonly',str(copy),'PRAGMA integrity_check; PRAGMA foreign_key_check;'],'initial-sqlite-cli'))
 assert out[-1]['stdout'].strip()=='ok';return out
check('SQ-02',integrity)
def repeated():
 out=[]
 for i,reader in enumerate(readers):
  for n in range(10):out.append(capture([reader,'-c',read_script,str(copy)],f'reopen-{i}-{n}'))
 assert len({json.loads(x['stdout'])['runs'] for x in out})==1
 return {'observations':len(out),'failures':0,'fixed_repetitions':10,'no_until_pass_loop':True}
check('SQ-03',repeated)
fresh=WORK/'fresh';s=Store(fresh);s.project('P');s.project('Q');s.db.close()
writer='''import sys;sys.path.insert(0,sys.argv[1]);from store import Store
s=Store(sys.argv[2])
for i in range(25):s.put('P','SyntheticTransactionFixture',{'writer':sys.argv[3],'i':i})
s.db.close()
'''
def concurrent():
 children=[subprocess.Popen([sys.executable,'-c',writer,str(R/'packages/dsh-lab-science/worker'),str(fresh),str(i)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for i in range(4)]
 for i,p in enumerate(children):
  stdout,stderr=p.communicate(timeout=30);(OUT/f'writer-{i}.json').write_text(json.dumps({'command':p.args,'exit_code':p.returncode,'stdout':stdout,'stderr':stderr}));assert p.returncode==0,stderr
 s=Store(fresh);assert len(s.list('P'))==s.project('P')==100;assert not s.list('Q');s.db.close();return {'writers':4,'writes_each':25,'exact_records_and_revision':100}
check('SQ-04',concurrent)
def conflicts():
 s=Store(fresh);old=s.list('P')[0]
 try:s.put('P','bad',{'i':999},revision=0)
 except ScienceError:pass
 else:raise AssertionError('stale write allowed')
 try:s.get('Q',old['id'])
 except ScienceError:pass
 else:raise AssertionError('cross-project read')
 assert s.get('P',old['id'])==old;s.db.close();return {'stale_revision':'REJECTED','cross_project':'REJECTED','original_fact':'UNCHANGED'}
check('SQ-05',conflicts)
crash='''import sys,os;sys.path.insert(0,sys.argv[1]);from store import Store
s=Store(sys.argv[2]);s.db.execute('BEGIN IMMEDIATE');s.put('P','CrashFixture',{'point':sys.argv[3]})
if sys.argv[3]=='before':os._exit(81)
s.db.execute('COMMIT');os._exit(82)
'''
def crashes():
 for point,code in [('before',81),('after',82)]:
  cmd=[sys.executable,'-c',crash,str(R/'packages/dsh-lab-science/worker'),str(fresh),point];p=subprocess.run(cmd,capture_output=True,text=True,timeout=30);(OUT/('crash-'+point+'.json')).write_text(json.dumps({'command':cmd,'exit_code':p.returncode,'stderr':p.stderr}));assert p.returncode==code
 s=Store(fresh);items=[x for x in s.list('P') if x.get('point')];assert len(items)==1 and items[0]['point']=='after';assert s.db.execute('PRAGMA integrity_check').fetchall()==[('ok',)];assert s.db.execute('PRAGMA foreign_key_check').fetchall()==[];s.db.close();return {'before_commit':'ROLLED_BACK','after_commit':'PERSISTED','integrity':'ok','foreign_keys':[]}
check('SQ-06',crashes)
def recovery():
 s=Store(fresh);x={'run_id':'SYNTHETIC_STORAGE_FIXTURE_NOT_EXECUTED','project_id':'P','request_status':'queued','artifact_commit':'NOT_RUN'};s.reserve('P','agent','fixture-key',x);s.db.close();s=Store(fresh);rec=s.recover();run=s.run('P',x['run_id']);assert run['request_status']=='unknown' and rec['auto_executed'] is False;assert s.reserve('P','agent','fixture-key',x)==(run,False);s.db.close();s=Store(fresh);assert s.run('P',x['run_id'])==run;s.db.close();return {'recovery':rec,'reopened_status':'unknown','fixture_receipt_not_real_execution':True}
check('SQ-07',recovery)
def preserve():
 assert hashed(source)==before;return {'source_sha256_unchanged':before,'original_note_preserved':True,'ROOT_CAUSE':'UNKNOWN','repair_claimed':False}
check('SQ-08',preserve)
result={'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','ROOT_CAUSE':'UNKNOWN','repair_claimed':False,'sqlite_product_version':sqlite3.sqlite_version,'matrix':'audit/phase3/sqlite/FROZEN_MATRIX.json','tests':rows,'limited_conclusion':'No corruption/loss found in fixed disk matrix. This does not explain the original auxiliary read error. Old schema has no SQL FK declarations; explicit application-link checks supplement foreign_key_check.'}
(OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(result['status'],result['ROOT_CAUSE']);sys.exit(0 if result['status']=='PASS' else 1)
