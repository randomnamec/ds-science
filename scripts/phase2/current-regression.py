"""Sequential actual-host tests: no concurrent probes can contaminate replay counters."""
import json,sys,time,urllib.request
from record import ROOT as R,run
node=json.loads((R/'.phase2/layout.json').read_text())['node'];label=sys.argv[1]
deadline=time.monotonic()+30
while time.monotonic()<deadline:
 try:
  req=urllib.request.Request('http://127.0.0.1:18981/phase2-control',data=b'{"op":"snapshot"}',headers={'x-phase2-test':'synthetic-local-only'})
  if json.load(urllib.request.urlopen(req,timeout=2)).get('scienceServicePresent'):break
 except OSError:pass
 time.sleep(.1)
else:raise SystemExit('Native host not ready')
for test,args in [('cross-scope',[]),('host-suite',[]),('concurrency',[]),('integrity',[]),('contracts-privacy',[]),('portability',[label+'-dev']),('examples',[]),('reports',[]),('browser',['call'])]:
 code=run(label+'-'+test,R,[node,str(R/'tests/phase2'/f'{test}.mjs'),*args])
 if code:sys.exit(code)
