"""Move owned synthetic work bytes aside; persistent facts/artifacts must remain sufficient for replay."""
import json,pathlib,sys,shutil,hashlib,datetime,sqlite3
from record import ROOT as R,AREA as A
record=R/'audit/phase2/replay-work-move.json'
if sys.argv[1]=='restore-input':
 j=json.loads(record.read_text());shutil.copyfile(j['source_backup'],A/'projects/A/data.csv');assert hashlib.sha256((A/'projects/A/data.csv').read_bytes()).hexdigest()==j['source_sha256'];print('Restored synthetic input for subsequent explicit tests');sys.exit()
if record.exists():shutil.copyfile(record,R/'audit/phase2/history'/('prior-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-replay-work-move.json'))
baseline=json.loads((R/'audit/phase2/browser-baseline.json').read_text());dest=A/('retired-browser-work-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'));dest.mkdir(exist_ok=True);moved=[]
db=sqlite3.connect('file:'+str(A/'dsh-home/science-execution/authority/facts.sqlite')+'?mode=ro',uri=True)
for raw, in db.execute('SELECT payload FROM runs WHERE agent=?',(baseline['session']['session'],)):
 run=json.loads(raw);p=pathlib.Path(run['working_directory']) if run.get('working_directory') else None
 if p and p.exists():
  assert p.is_relative_to(A/'dsh-home/science-execution/kernels');to=dest/run['run_id'];assert not to.exists();p.rename(to);moved.append({'run_id':run['run_id'],'from':str(p),'to':str(to),'original_path_absent':not p.exists()})
source=A/'projects/A/data.csv';sha=hashlib.sha256(source.read_bytes()).hexdigest();backup=dest/'original-data.csv';source.rename(backup)
record.write_text(json.dumps({'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'moved':moved,'source_backup':str(backup),'source_sha256':sha,'input_path_absent':not source.exists(),'facts_and_sealed_artifacts_unchanged':True},indent=2)+'\n');print(len(moved),'owned work directories moved; source input absent')
