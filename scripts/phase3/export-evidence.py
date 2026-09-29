"""Only owned public/synthetic authority and redacted logs; never native auth/cookies/Jupyter keys."""
import datetime,hashlib,json,pathlib,shutil,sqlite3,sys
import jsonschema
from record import ROOT as R,AREA as A
out=R/'audit/phase3/delivery';out.mkdir(exist_ok=True);authority=A/'dsh-home/science-execution/authority';db=sqlite3.connect('file:'+str(authority/'facts.sqlite')+'?mode=ro',uri=True)
def sha(b):return hashlib.sha256(b).hexdigest()
def save(path,x):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def blob(ref):
 b=(authority/'objects'/ref['sha256']).read_bytes();assert sha(b)==ref['sha256'] and len(b)==ref['bytes'];return b
facts={x[0]:json.loads(x[1]) for x in db.execute('SELECT id,payload FROM facts')};runs={x[0]:json.loads(x[1]) for x in db.execute('SELECT id,payload FROM runs')};research=[json.loads(x[0]) for x in db.execute('SELECT payload FROM research_records ORDER BY created,id')]
validator=jsonschema.Draft202012Validator(json.loads((R/'schemas/science-research-v3.schema.json').read_text()))
for record in research:validator.validate(record)
assert all(x['test_mode']=='SYNTHETIC_DEV_ONLY' for x in runs.values())
assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)] and not db.execute('PRAGMA foreign_key_check').fetchall()
# Keep original source-scoped immutable records; no rewriting historical facts into a newer schema.
save(out/'research-records.json',research)
for rec in research:
 if rec['kind'] in ['SourceVersion','ReportVersion']:
  b=blob(rec['content']);folder=out/('sources' if rec['kind']=='SourceVersion' else 'reports');folder.mkdir(exist_ok=True);(folder/(rec['id']+('.json' if rec['kind']=='SourceVersion' else '.md'))).write_bytes(b)
latest={}
for p in sorted((R/'audit/phase3/public').glob('*/result.json')):
 x=json.loads(p.read_text())
 if x.get('status')!='PASS':continue
 latest['A' if 'A' in x else 'B']=(p,x)
index=[]
for label,(p,example) in latest.items():
 ref=example['reportA'] if label=='A' else example['report'];(out/('example-'+label+'.md')).write_bytes(blob(ref['content']));save(out/('example-'+label+'-records.json'),{'result_source':str(p.relative_to(R)),'record':example})
 if label=='B':
  for value in example['runs']:
   for kind,rid in [('first',value['run']['run_id']),('clean-replay',value['reproduction']['replay_run_id'])]:
    run=runs[rid];assert run['request_status']=='succeeded';folder=out/'compute'/value['language']/kind;folder.mkdir(parents=True,exist_ok=True);save(folder/'receipt.json',run);registered={k:facts[run[k]] for k in ['snapshot_id','code_id','recipe_id','environment_id']};save(folder/'registered-facts.json',registered)
    (folder/'data.csv').write_bytes(blob(registered['snapshot_id']['content']));(folder/('analysis.py' if value['language']=='python' else 'analysis.R')).write_bytes(blob(registered['code_id']['content']))
    for artifact in run['artifacts']:
     b=(authority/'sealed'/rid/artifact['name']).read_bytes();assert sha(b)==artifact['sha256'];(folder/artifact['name']).write_bytes(b)
    save(folder/'check.json',value['check']);save(folder/'reproduction.json',value['reproduction']);index.append({'language':value['language'],'kind':kind,'run_id':rid,'path':str(folder.relative_to(R))})
snap=R/'audit/phase3/snapshots';snap.mkdir(exist_ok=True)
for name,connection in [('authority',db),('public-budget',sqlite3.connect('file:'+str(A/'public-budget.sqlite')+'?mode=ro',uri=True))]:
 target=snap/(name+'.sqlite');assert not target.exists(),'never overwrite an earlier evidence snapshot';copy=sqlite3.connect(target);connection.backup(copy);copy.close()
 if name=='public-budget':
  attempts=[dict(zip(['id','operation','url','started','ended','reserved','bytes','status','sent','payload'],x)) for x in connection.execute('SELECT * FROM attempts ORDER BY started')]
  save(out/'public-http-attempts.json',attempts);summary={'attempts':len(attempts),'known_http_sent':sum(x['sent']==1 for x in attempts),'send_state_unknown':sum(x['sent']<0 for x in attempts),'decompressed_bytes_accounted':sum(x['bytes']+x['reserved'] for x in attempts),'fulltext_attempts':sum(x['operation']=='pmc.fulltext' for x in attempts),'includes':'all source and HTTPS DNS attempts, retries, failures, redirect hops','limits':{'attempts':200,'bytes':60*1024*1024,'fulltexts':5}};assert summary['attempts']<=200 and summary['decompressed_bytes_accounted']<=60*1024*1024 and summary['fulltext_attempts']<=5;save(out/'public-api-budget.json',summary)
  connection.close()
db.close();copied=[]
for sub,pattern in [('logs','*'),('evidence','*jsonl')]:
 for p in sorted((A/sub).glob(pattern)):
  if not p.is_file() or p.stat().st_size>32*1024*1024:continue
  dest=R/'audit/phase3/runtime-evidence'/sub/p.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);copied.append({'file':str(dest.relative_to(R)),'sha256':sha(dest.read_bytes())})
save(out/'export-index.json',{'status':'PASS','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'research_records':len(research),'synthetic_run_count':len(runs),'integrity_check':'ok','foreign_key_check':[],'research_schema':'3.0','execution_schema':'2.0 unchanged','compute':index,'logs':copied,'snapshots':'owned project authority only; native/private session databases and secrets never exported','license_scope':'public retained snapshots according to each SourceVersion; excluded from installable archive','MODEL_LIVE_TEST':'NOT_RUN'})
print('Exported',len(research),'research facts;',len(index),'actual original/replay compute examples;',len(copied),'owned logs')
