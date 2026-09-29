"""Additional frozen boundary assertions: transport process lifecycle and semantic non-claims."""
import sys,pathlib,json,asyncio,time,tempfile,types,traceback,copy,sqlite3
from unittest.mock import patch
R=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'packages/dsh-lab-science/worker'))
from public_http import *
from store import *
from research import Research
from connectors import uniprot_entry
L=json.loads((R/'.phase3/layout.json').read_text());A=pathlib.Path(L['area']);results=[]
def test(name,fn):
 try:v=fn();results.append({'name':name,'status':'PASS','value':v});print('PASS',name)
 except Exception:results.append({'name':name,'status':'FAIL','error':traceback.format_exc()});print(results[-1]['error'])
async def lifecycle():
 real=asyncio.create_subprocess_exec;children=[]
 async def child(*args,**kwargs):
  p=await real(sys.executable,'-c','import sys,time;sys.stdin.buffer.read();time.sleep(20)',**kwargs);children.append(p);return p
 with patch('public_http.asyncio.create_subprocess_exec',child):
  started=time.monotonic();r=await owned_transfer('uniprot.fetch',build_url('uniprot.fetch',accession='P04637'),128,.07,asyncio.Event(),None);assert r['status']=='TIMEOUT' and r['worker_reaped'] and r['bytes']==128 and r['sent'] is None;assert time.monotonic()-started<1
  c=asyncio.Event();task=asyncio.create_task(owned_transfer('uniprot.fetch',build_url('uniprot.fetch',accession='P04637'),128,10,c,None));await asyncio.sleep(.05);c.set();r=await task;assert r['status']=='CANCELLED' and r['worker_reaped'];assert all(p.returncode is not None for p in children)
 return {'real_owned_children':len(children),'reaped':True,'network':'NO_HTTP; subprocess sleeper double','unknown_send_state':None}
test('hard deadline and cancellation kill and reap actual owned child, never assume zero bytes',lambda:asyncio.run(lifecycle()))

async def more_http():
 folder=pathlib.Path(tempfile.mkdtemp(dir=A/'tmp'));b=Budget(folder/'ledger.sqlite',{'interval':.03,'response_bytes':256,'total_bytes':2048,'requests':8});h=PublicHTTP(b,True);calls=[]
 async def fixture(op,url,maximum,timeout,cancel,certfile,addresses=None):
  calls.append({'op':op,'at':time.monotonic(),'addresses':addresses});body=b'{"Status":0,"Answer":[{"type":1,"data":"127.0.0.1","TTL":50}]}' if op=='dns.resolve' else b'{}';return {'status':'OK','http_status':200,'headers':{},'bytes':len(body),'body':body,'sent':True}
 with patch('public_http.owned_transfer',fixture):
  response=await h.request('uniprot.fetch',build_url('uniprot.fetch',accession='P04637'),asyncio.Event());assert response['status']=='POLICY_DENIED' and len(calls)==1
  async def f(*_):return {'status':'NOT_FOUND','http_status':404,'headers':{},'bytes':2,'body':b'{}','sent':True}
  h.transport=f;before=time.monotonic();out=await asyncio.gather(*[h.request('uniprot.fetch',build_url('uniprot.fetch',accession='P04637'),asyncio.Event()) for _ in range(3)]);assert time.monotonic()-before>=.06;assert all(len(x['attempts'])==1 for x in out)
 b.close();return {'DNS_nonpublic_answer':'DENIED_BEFORE_SOURCE_CONNECTION','concurrent_requests':'serialized and paced','404':'NOT_FOUND without retry'}
test('DoH nonpublic answer stays denied; concurrent requests obey real limiter',lambda:asyncio.run(more_http()))

def semantic():
 folder=pathlib.Path(tempfile.mkdtemp(dir=A/'tmp'));store=Store(folder/'authority');store.project('A');b=types.SimpleNamespace(store=store,state=folder,prefix=pathlib.Path(L['prefix']),config={},context=lambda c:('A','author',folder));r=Research(b);c={'agent_scope':'author'};task=r.plan(c,{'template':'counterevidence','question':'owned fixture challenges','taxon':9606})
 query=r.facts.put('A','SearchRun',{'task_id':task['id'],'provider':'fixture','operation':'owned','status':'OK','test_mode':'OWNED_SYNTHETIC_FIXTURE','page':0,'truncated':False,'attempts':[],'cache_hit':False,'response_bytes':0,'parser_version':'owned','started_at':0,'ended_at':0})
 fixture=json.loads((R/'tests/phase3/semantic-challenges.json').read_text());records=[]
 for case in fixture['cases']:
  up={'primaryAccession':'P04637','entryType':'UniProtKB reviewed (Swiss-Prot)','organism':{'taxonId':10090 if case['id']=='species' else 9606},'comments':[{'commentType':'FUNCTION','texts':[{'value':case['evidence']}]}]}
  source=uniprot_entry(up);source['license']={'id':'OWNED_SYNTHETIC_FIXTURE'};source['url']='https://example.invalid/owned';source['status']='UNKNOWN';source['blocks'][0]['coverage']='ABSTRACT_EXCERPT';source['retrieved_coverage']='OWNED_FIXTURE';v=r.facts.source('A',source,query['id'],digest(case['evidence'].encode()));e=r.evidence(c,{'source_version_id':v['id']});claim=r.claim(c,{'task_id':task['id'],'category':'LITERATURE','text':case['claim'],'scope':{'taxon':9606},'relations':[] if case['id']=='no-result' else [{'evidence_id':e['id'],'relation':'supports'}]});review=r.review(c,{'claim_id':claim['id']});assert review['semantic_support']['status'] in ('NOT_ASSESSED','NEEDS_REVIEW') and not review['verified'];records.append({'id':case['id'],'semantic_status':review['semantic_support']['status'],'expected_future_model_label':case['expected'],'deterministic_checks':review['structural_numeric_consistency']})
  if case['id']=='species':assert any(x.get('rule')=='taxon_mismatch' and x['status']=='FAIL' for x in review['structural_numeric_consistency'])
  bundle=r.reviewer_bundle(c,{'claim_id':claim['id']})
  for label in ['SUPPORTED','PARTIALLY_SUPPORTED','CONTRADICTED','INSUFFICIENT','OUT_OF_SCOPE']:
   if not claim['relations'] and label not in ('INSUFFICIENT','OUT_OF_SCOPE'):continue
   args={'claim_id':claim['id'],'input_manifest_sha256':bundle['input_manifest_sha256'],'test_mode':'SCRIPTED_REVIEWER_PROTOCOL_ONLY','response':{'assessment':label,'evidence_ids':[e['id']] if claim['relations'] else [],'limitations':['Protocol fixture only'],'suggested_revision':'Keep uncertainty'},'provider':'fixture','model':'fixture','request_id':'fixture'}
   response=r.reviewer_commit(c,args);assert response['semantic_support']['status']=='NOT_ASSESSED'
  args['response']['evidence_ids']=['invented-id']
  try:r.reviewer_commit(c,args);assert False
  except ScienceError:pass
 assert not r.http.enabled and r.budget.summary()['attempts']==0;report=r.report(c,{'task_id':task['id']});assert 'NOT_ASSESSED' in report['markdown'];r.budget.close();store.db.close();return {'cases':records,'semantic_quality_scored':False,'MODEL_LIVE_TEST':'NOT_RUN','all_five_reviewer_labels_are_protocol_only':True}
test('ten frozen semantic challenges cannot produce verified and five reviewer labels stay fixtures',semantic)
p=R/'audit/phase3/offline'/(time.strftime('%Y%m%dT%H%M%S')+'-boundaries.json');p.write_text(json.dumps({'results':results,'status':'FAIL' if any(x['status']=='FAIL' for x in results) else 'PASS','mode':'OWNED_OFFLINE_FIXTURES_AND_REAL_PROCESS_LIFECYCLE'},indent=2)+'\n');sys.exit(any(x['status']=='FAIL' for x in results))
