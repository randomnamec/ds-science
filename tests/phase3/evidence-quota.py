"""Twenty distinct task spans are allowed, the twenty-first is refused atomically; no HTTP."""
import datetime,json,pathlib,sys,tempfile,traceback,types
R=pathlib.Path(__file__).resolve().parents[2];L=json.loads((R/'.phase3/layout.json').read_text());A=pathlib.Path(L['area'])
worker=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else R/'packages/dsh-lab-science/worker';sys.path.insert(0,str(worker))
from store import Store,ScienceError,digest
from research import Research
from connectors import uniprot_entry
result={'mode':'OWNED_SYNTHETIC_NO_HTTP','worker':str(worker.resolve()),'assertions':['20 distinct spans allowed; 21st refused without revision change','duplicate retries do not consume a slot','public evidence cannot silently move to unrelated task','synthetic evidence requires explicit task','five bounded templates and background relation']}
folder=pathlib.Path(tempfile.mkdtemp(dir=A/'tmp'));s=Store(folder/'authority');s.project('A');b=types.SimpleNamespace(store=s,state=folder,prefix=pathlib.Path(L['prefix']),config={},context=lambda c:('A','agent',folder));r=Research(b);c={'agent_scope':'agent'}
try:
 task=r.plan(c,{'template':'brief','question':'owned quota boundary','taxon':9606})
 query=r.facts.put('A','SearchRun',{'task_id':task['id'],'provider':'uniprot','operation':'uniprot.fetch','status':'OK','attempts':[],'cache_hit':False,'response_bytes':0,'parser_version':'own fixture','started_at':0,'ended_at':0})
 source=uniprot_entry({'primaryAccession':'P04637','entryType':'UniProtKB reviewed (Swiss-Prot)','organism':{'taxonId':9606},'comments':[{'commentType':'FUNCTION','texts':[{'value':'0123456789abcdefghijklmnopqrstuvwxyz'}]}]});v=r.facts.source('A',source,query['id'],digest(b'owned fixture'))
 for end in range(1,21):e=r.evidence(c,{'task_id':task['id'],'source_version_id':v['id'],'end':end})
 before=s.db.execute("SELECT revision FROM projects WHERE id='A'").fetchone()[0]
 try:r.evidence(c,{'task_id':task['id'],'source_version_id':v['id'],'end':21})
 except ScienceError as err:assert str(err)=='SCIENCE_TASK_EVIDENCE_LIMIT'
 else:raise AssertionError('declared evidence_spans=20 but twenty-first unique span was accepted')
 assert before==s.db.execute("SELECT revision FROM projects WHERE id='A'").fetchone()[0]
 assert r.evidence(c,{'task_id':task['id'],'source_version_id':v['id'],'end':20})['id']==e['id']
 plans=[r.plan(c,{'template':name,'question':'owned '+name,'taxon':9606}) for name in ['entity','counterevidence','synthetic-report','next-steps']]
 assert any(x['action']=='registered_synthetic_recipe' for x in plans[2]['steps']);assert all(x['action']!='search' for x in plans[3]['steps'])
 for args,code in [({'run_id':'unknown'},'SCIENCE_EVIDENCE_TASK_REQUIRED'),({'task_id':plans[0]['id'],'source_version_id':v['id']},'SCIENCE_EVIDENCE_TASK_MISMATCH')]:
  try:r.evidence(c,args)
  except ScienceError as err:assert str(err)==code
  else:raise AssertionError('expected task boundary refusal')
 claim=r.claim(c,{'task_id':task['id'],'text':'Owned background only','category':'LITERATURE','relations':[{'evidence_id':e['id'],'relation':'background'}]});assert not claim['verified']
 assert r.budget.summary()['attempts']==0 and not s.db.execute('PRAGMA foreign_key_check').fetchall();result['status']='PASS'
except Exception:result['status']='FAIL';result['error']=traceback.format_exc()
finally:r.budget.close();s.db.close()
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');(R/'audit/phase3/offline'/('evidence-quota-'+stamp+'.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));sys.exit(result['status']!='PASS')
