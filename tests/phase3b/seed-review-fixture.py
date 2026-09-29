"""Owned fixture in project B only; separate non-official public ledger. No network."""
import asyncio,json,pathlib,sys,types
R=pathlib.Path(__file__).resolve().parents[2];L=json.loads((R/'.phase3b/layout.json').read_text());A=pathlib.Path(L['area']);P=A/'dsh-home/profiles/science/node_modules/dsh-lab-science';D=pathlib.Path(sys.argv[1]);project=sys.argv[2]
sys.path.insert(0,str(P/'worker'))
from store import Store
from research import Research
async def main():
 s=Store(A/'dsh-home/science-execution/authority');b=types.SimpleNamespace(store=s,state=D,prefix=pathlib.Path(L['prefix']),config={'public_knowledge':{'enabled':True,'ledger_path':str(D/'fixture-public.sqlite')}},context=lambda c:(project,'repair-fixture',A/'projects/B'))
 r=Research(b);r.budget.limits['interval']=0;raw=(R/'audit/phase3b/offline/uniprot.fetch.fixture').read_bytes()
 async def fixture(*_):return {'status':'OK','http_status':200,'headers':{},'bytes':len(raw),'body':raw,'sent':True}
 r.http.transport=fixture;c={'project_id':project,'agent_scope':'repair-fixture'}
 try:
  task=r.plan(c,{'template':'brief','question':'LOCAL FIXTURE ONLY: cache seeding for transport/worker integration','gene':'TP53','taxon':9606});q=await r.query(c,{'task_id':task['id'],'provider':'uniprot','operation':'fetch','identifier':'P04637','refresh':True},asyncio.Event());assert q['source_versions'];(D/'fixture-source.json').write_text(json.dumps(q,indent=2))
 finally:r.budget.close();s.db.close()
asyncio.run(main())
