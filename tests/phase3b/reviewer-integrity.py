"""Targeted installed-worker tests with a separate SQLite store and owned fixture.
No host, remote HTTP, model request, real credential or official ledger writes.
"""
import asyncio,copy,hashlib,json,pathlib,sys,types,traceback
R=pathlib.Path(__file__).resolve().parents[2];L=json.loads((R/'.phase3b/layout.json').read_text())
D=R/json.loads((R/'.phase3b/live-remediation.json').read_text())['relay_continuation']
P=pathlib.Path(L['area'])/'dsh-home/profiles/science/node_modules/dsh-lab-science'
sys.path.insert(0,str(P/'worker'))
from store import Store,ScienceError
from research import Research
out=D/'reviewer-integrity';out.mkdir(exist_ok=False)
rows=[];result={'mode':'INSTALLED_WORKER_REAL_SQLITE_OWNED_FIXTURE','MODEL_LIVE_TEST':'NOT_RUN','official_requests_added':0,'public_api_increment':0,'status':'FAIL','rows':rows}
before=pathlib.Path(L['model_ledger']).read_bytes()
def denied(name,fn,expected):
 try:fn()
 except ScienceError as e:
  assert str(e)==expected,(name,str(e));rows.append({'name':name,'status':'PASS','error':str(e)});return
 raise AssertionError(name+' was accepted')
async def main():
 s=Store(out/'authority');s.project('A')
 b=types.SimpleNamespace(store=s,state=out,prefix=pathlib.Path(L['prefix']),config={'public_knowledge':{'enabled':True}},context=lambda c:('A','owned-review-fixture',out))
 r=Research(b);r.budget.limits['interval']=0
 raw=(R/'audit/phase3b/offline/uniprot.fetch.fixture').read_bytes()
 async def fixture(*_):return {'status':'OK','http_status':200,'headers':{},'bytes':len(raw),'body':raw,'sent':True}
 r.http.transport=fixture;c={'project_id':'A','agent_scope':'owned-review-fixture'}
 try:
  task=r.plan(c,{'template':'brief','question':'Owned offline evidence integrity fixture','gene':'TP53','taxon':9606})
  q=await r.query(c,{'task_id':task['id'],'provider':'uniprot','operation':'fetch','identifier':'P04637'},asyncio.Event())
  e=r.evidence(c,{'source_version_id':q['source_versions'][0]['id']})
  claim=r.claim(c,{'task_id':task['id'],'text':'Owned fixture annotation only','category':'LITERATURE','claim_type':'metadata','relations':[{'evidence_id':e['id'],'relation':'supports'}]})
  bundle=r.reviewer_bundle(c,{'claim_id':claim['id']});assert bundle['bundle']['evidence'][0]['span']==e
  args={'claim_id':claim['id'],'input_manifest_sha256':bundle['input_manifest_sha256'],'test_mode':'SCRIPTED_REVIEWER_PROTOCOL_ONLY','response':{'assessment':'SUPPORTED','evidence_ids':[e['id']],'limitations':['Owned fixture, not scientific verification'],'suggested_revision':'Keep bounded'},'provider':'phase3-scripted','model':'fixture','request_id':'owned'}
  for name,key,value in [('empty locator','locator',''),('wrong source version digest','content_sha256','0'*64)]:
   changed=copy.deepcopy(e);changed[key]=value;denied(name,lambda:r.inspect_span('A',changed),'SCIENCE_LOCATOR_MISMATCH')
  denied('nonexistent claim',lambda:r.reviewer_bundle(c,{'claim_id':'ClaimRevision-missing'}),'SCIENCE_RESEARCH_NOT_FOUND')
  changed=copy.deepcopy(args);changed['input_manifest_sha256']='0'*64
  denied('stale bundle manifest',lambda:r.reviewer_commit(c,changed),'SCIENCE_REVIEW_MANIFEST_MISMATCH')
  changed=copy.deepcopy(args);changed['response']['evidence_ids']=['EvidenceSpan-missing']
  denied('unknown cited evidence',lambda:r.reviewer_commit(c,changed),'SCIENCE_REVIEW_OUTPUT_INVALID')
  changed=copy.deepcopy(args);changed['response']['evidence_ids']=[]
  denied('support without locator',lambda:r.reviewer_commit(c,changed),'SCIENCE_REVIEW_LOCATOR_REQUIRED')
  review=r.reviewer_commit(c,args);assert review['semantic_support']['status']=='NOT_ASSESSED'
  revised=r.claim(c,{'task_id':task['id'],'text':'Owned fixture restricted revision','category':'LITERATURE','claim_type':'metadata','previous_claim_id':claim['id'],'relations':[{'evidence_id':e['id'],'relation':'limits'}]})
  assert revised['revision']==2 and r.facts.get('A',claim['id'])==claim
  n=r.budget.summary()['attempts'];report=r.report(c,{'task_id':task['id']});r.history(c,{'record_id':report['id']});assert r.budget.summary()['attempts']==n
  (out/'report.md').write_text(report['markdown'])
  (out/'records.json').write_text(json.dumps({'source':q,'evidence':e,'claim':claim,'bundle':bundle,'review':review,'revision':revised,'report':report},ensure_ascii=False,indent=2)+'\n')
  rows.append({'name':'original evidence, review, immutable revision, readonly report replay','status':'PASS','source_mode':'OFFLINE_HTTP_FIXTURE','model':'SCRIPTED_REVIEWER_PROTOCOL_ONLY'})
  result['status']='PASS'
 finally:r.budget.close();s.db.close()
try:asyncio.run(main())
except Exception:result['error']=traceback.format_exc()
assert pathlib.Path(L['model_ledger']).read_bytes()==before
result['official_ledger_bytes_unchanged']=True
(out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':result['status'],'checks':len(rows),'error':result.get('error')}))
sys.exit(result['status']!='PASS')
