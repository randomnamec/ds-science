"""Read-only snapshots around candidate restart/uninstall; run using locked Python."""
import json,pathlib,sqlite3,hashlib,sys,subprocess
R=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'scripts/phase4'))
from record import AREA as A,LAYOUT as L,run
D=R/'audit/phase3b/continuations/20260927T151458Z-repair/post-live'/'clean-package16'
def snapshot():
 c=sqlite3.connect((A/'dsh-home/science-execution/authority/facts.sqlite').as_uri()+'?mode=ro',uri=True);c.execute('BEGIN')
 rows={t:c.execute('SELECT * FROM '+t+' ORDER BY 1').fetchall() for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()};c.close()
 counts={}
 for name,path,table in [('model',L['model_ledger'],'requests'),('events',L['model_ledger'],'events'),('public',L['public_ledger'],'attempts')]:
  c=sqlite3.connect(pathlib.Path(path).as_uri()+'?mode=ro',uri=True);counts[name]=c.execute('SELECT count(*) FROM '+table).fetchone()[0];c.close()
 return json.loads(json.dumps({'rows':rows,'budgets':counts,'domain_records':{str(p.relative_to(A)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (A/'dsh-home/science-domain-state').glob('**/record-*.json')}}))
stage=sys.argv[1]
if stage=='before':
 p=D/'candidate-lifecycle-before.json';assert not p.exists();p.write_text(json.dumps(snapshot(),indent=2)+'\n');print('Saved stopped candidate baseline')
elif stage=='after-replay':
 before=json.loads((D/'candidate-lifecycle-before.json').read_text());after=snapshot();old=before['rows']['audit'];new=after['rows']['audit'];assert new[:len(old)]==old
 changes=new[len(old):]
 for _,raw in changes:
  v=json.loads(raw)
  assert set(v) in [{'reconcile','time'},{'owned_orphan_cleanup','time'},{'executor_shutdown_requested','time'}]
  if 'reconcile' in v:assert v['reconcile']=={'auto_executed':False,'incomplete_staging':[],'orphan_seals':[],'recovered_unknown':[]}
  if 'owned_orphan_cleanup' in v:assert v['owned_orphan_cleanup']==[]
  if 'executor_shutdown_requested' in v:assert v['executor_shutdown_requested'] is True
 after['rows']['audit']=old;assert after==before
 (D/'candidate-replay-comparison.json').write_text(json.dumps({'status':'PASS_READ_ONLY_RESTART','protected_rows_equal':True,'budget_counts':after['budgets'],'allowed_audit_additions':changes},indent=2)+'\n');print('PASS candidate restart/read-only replay retained all protected records')
elif stage=='uninstall':
 # The optional addon has an exact .14 peer. Removing only the core would make
 # pnpm try the unpublished registry name. Remove its owned dependent as well.
 before=snapshot();assert run('post-live-native-uninstall',[L['node'],str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','remove','dsh-lab-science-domains','dsh-lab-science','phase3-test-driver'])==0
 assert not (A/'dsh-home/profiles/science/node_modules/dsh-lab-science').exists()
 assert not (A/'dsh-home/profiles/science/node_modules/phase3-test-driver').exists()
 assert snapshot()==before
 (D/'candidate-uninstalled.json').write_text(json.dumps({'status':'PASS_NATIVE_UNINSTALL_DATA_RETAINED','budget_counts':before['budgets']},indent=2)+'\n');print('PASS candidate native uninstall retained data')
else:raise ValueError(stage)
