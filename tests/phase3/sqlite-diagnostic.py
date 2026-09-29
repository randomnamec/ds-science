"""Predeclared finite diagnostic comparisons after reproduced auxiliary failure."""
import datetime,hashlib,json,pathlib,shutil,subprocess,sys
R=pathlib.Path(__file__).resolve().parents[2];layout=json.loads((R/'.phase3/layout.json').read_text());A=pathlib.Path(layout['area']);O=R/'audit/phase3/sqlite';W=A/'sqlite/diagnostic';W.mkdir()
matrix={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'reason':'Original-like system Python readonly WAL failure reproduced in SQ-02/03; compare exact library/open-mode effects on safe copies, no original mutation','cases':['mode=ro fresh copy','mode=ro&immutable=1 closed exported copy only','mode=rw safe copy','mode=ro after pinned library rw open/checkpoint close on safe copy'],'readers':['/usr/bin/python3',str(pathlib.Path(layout['prefix'])/'bin/python')],'repetitions':'4 variants x2 readers once + exactly10 reopened readonly queries per reader on separate safe copies','root_cause_policy':'Version/open-mode association does not prove historical root cause; preserve UNKNOWN where inference remains'}
(O/'DIAGNOSTIC_ADDENDUM.json').write_text(json.dumps(matrix,indent=2)+'\n')
src=R/'audit/phase2/snapshots/authority-main.sqlite';before=hashlib.sha256(src.read_bytes()).hexdigest();rows=[]
code='''import sqlite3,json,sys,pathlib
p=pathlib.Path(sys.argv[1]);r={'python':sys.version,'sqlite':sqlite3.sqlite_version,'mode':sys.argv[2],'path_exists':p.exists(),'sidecars_before':[x.name for x in p.parent.glob(p.name+'-*')]}
try:
 d=sqlite3.connect('file:'+str(p)+'?'+sys.argv[2],uri=True)
 r['integrity_check']=d.execute('PRAGMA integrity_check').fetchall();r['foreign_key_check']=d.execute('PRAGMA foreign_key_check').fetchall();r['runs']=d.execute('select count(*) from runs').fetchone()[0];r['compile_options']=[x[0] for x in d.execute('pragma compile_options')];r['status']='PASS';d.close()
except Exception as e:r.update(status='FAIL',error=repr(e),sqlite_errorcode=getattr(e,'sqlite_errorcode',None),sqlite_errorname=getattr(e,'sqlite_errorname',None))
r['sidecars_after']=[x.name for x in p.parent.glob(p.name+'-*')];print(json.dumps(r));sys.exit(0 if r['status']=='PASS' else 1)
'''
def run(reader,path,mode,label):
 p=subprocess.run([reader,'-c',code,str(path),mode],capture_output=True,text=True,timeout=30);row={'label':label,'command':p.args,'exit_code':p.returncode,'stdout':json.loads(p.stdout) if p.stdout else None,'stderr':p.stderr};rows.append(row);(O/(label+'.json')).write_text(json.dumps(row,indent=2)+'\n');return row
for i,reader in enumerate(matrix['readers']):
 for j,mode in enumerate(['mode=ro','mode=ro&immutable=1','mode=rw','mode=ro']):
  p=W/f'variant-{i}-{j}.sqlite';shutil.copyfile(src,p)
  if j==3:
   init=subprocess.run([matrix['readers'][1],'-c',"import sqlite3,sys;d=sqlite3.connect(sys.argv[1]);d.execute('PRAGMA wal_checkpoint(TRUNCATE)');d.close()",str(p)],capture_output=True,text=True,timeout=30);assert init.returncode==0;rows.append({'label':f'prepare-{i}','exit_code':init.returncode,'stderr':init.stderr,'command':init.args})
  run(reader,p,mode,f'diagnostic-{i}-{j}')
 p=W/f'repeated-{i}.sqlite';shutil.copyfile(src,p)
 for j in range(10):run(reader,p,'mode=ro',f'diagnostic-repeat-{i}-{j}')
assert hashlib.sha256(src.read_bytes()).hexdigest()==before
result={'matrix':matrix,'observations':rows,'original_snapshot_unchanged_sha256':before,'status':'DIAGNOSTIC_COMPLETE_NOT_ALL_READERS_PASS','ROOT_CAUSE':'UNKNOWN_PENDING_ANALYSIS','product_library':matrix['readers'][1]}
(O/'diagnostic-results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps([{k:x[k] for k in ['label','exit_code']}|({'sqlite':x['stdout'].get('sqlite'),'status':x['stdout'].get('status'),'error':x['stdout'].get('error')} if x.get('stdout') else {}) for x in rows],indent=2))
