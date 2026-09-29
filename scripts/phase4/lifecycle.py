import hashlib,json,pathlib,sqlite3,subprocess,sys
from record import ROOT as R,AREA as A,LAYOUT as L,run
def facts():
 c=sqlite3.connect('file:'+str(A/'dsh-home/science-execution/authority/facts.sqlite')+'?mode=ro',uri=True);c.execute('BEGIN')
 tables={t:c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ['runs','research_records','facts']}
 rows={t:c.execute('SELECT * FROM '+t+' ORDER BY 1').fetchall() for (t,) in c.execute("select name from sqlite_master where type='table' order by name").fetchall()};c.close()
 records={str(p.relative_to(A)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (A/'dsh-home/science-domain-state').glob('**/record-*.json')}
 models=sqlite3.connect('file:'+L['model_ledger']+'?mode=ro',uri=True);counts={t:models.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ['requests','events']};models.close()
 pub=sqlite3.connect('file:'+L['public_ledger']+'?mode=ro',uri=True);attempts=pub.execute('select count(*) from attempts').fetchone()[0];pub.close()
 return json.loads(json.dumps({'tables':tables,'ordered_rows':rows,'domain_records':records,'models':counts,'public_attempts':attempts}))
if __name__=='__main__':
 stage=sys.argv[1];out=R/'audit/phase4'/('lifecycle-v2-'+stage+'.json')
 if stage=='before':out.write_text(json.dumps(facts(),indent=2)+'\n');print('PASS baseline saved');sys.exit()
 if stage=='uninstall':
  assert run('native-uninstall',[L['node'],str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','remove','dsh-lab-science-domains','dsh-lab-science','phase3-test-driver'])==0
  manifest=json.loads((A/'dsh-home/profiles/science/package.json').read_text())
  for name in ['dsh-lab-science-domains','dsh-lab-science','phase3-test-driver']:assert name not in manifest.get('dependencies',{});assert name not in manifest.get('dsh',{}).get('profile',{}).get('bundles',[])
  assert facts()==json.loads((R/'audit/phase4/lifecycle-v2-before.json').read_text())
  out.write_text(json.dumps({'status':'PASS','native_manifest':manifest,'persistent_data_unchanged':True},indent=2)+'\n');print('PASS actual uninstall and retained data');sys.exit()
 if stage in ['after','closedown']:
  actual=facts();before=json.loads((R/'audit/phase4/lifecycle-v2-before.json').read_text())
  prior=before['ordered_rows']['audit'];current=actual['ordered_rows']['audit'];assert current[:len(prior)]==prior
  for _,event in current[len(prior):]:
   value=json.loads(event);allowed=[{'reconcile','time'},{'owned_orphan_cleanup','time'}]+([{'executor_shutdown_requested','time'}] if stage=='closedown' else []);assert set(value) in allowed,value
   if 'reconcile' in value:assert value['reconcile']=={'auto_executed':False,'incomplete_staging':[],'orphan_seals':[],'recovered_unknown':[]}
   if 'owned_orphan_cleanup' in value:assert value['owned_orphan_cleanup']==[]
   if 'executor_shutdown_requested' in value:assert value['executor_shutdown_requested'] is True
  compared=json.loads(json.dumps(actual));compared['ordered_rows']['audit']=prior;assert compared==before
  out.write_text(json.dumps({'status':'PASS','same_persistent_data_and_budgets':True,'actual':actual},indent=2)+'\n');print('PASS restart/replay did not execute or alter stored facts');sys.exit()
 raise ValueError(stage)
