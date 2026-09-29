"""Run the preserved Phase2 assertions against the current installed Phase3 artifact."""
import json,sys,datetime,pathlib,shutil
from record import ROOT as R,run
node=json.loads((R/'.phase3b/layout.json').read_text())['node'];label=sys.argv[1];suite=['cross-scope','host-suite','concurrency','integrity','contracts-privacy','portability','examples','reports']
code=run(label+'-ready',R,[node,'--input-type=module','-e',"import {ready} from './tests/phase3b/client.mjs';await ready();"]);assert code==0
for test in suite:
 args=[label] if test=='portability' else []
 code=run(label+'-'+test,R,[node,str(R/'tests/phase3b'/f'{test}.mjs'),*args])
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');archive=R/'audit/phase3b/regression-snapshots'/stamp;archive.mkdir(parents=True)
 for p in (R/'audit/phase3b').glob('*.json'):shutil.copyfile(p,archive/p.name)
 if code:sys.exit(code)
