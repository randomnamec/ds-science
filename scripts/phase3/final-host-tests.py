import sys,json
from record import ROOT as R,run
node=json.loads((R/'.phase3/layout.json').read_text())['node']
label_prefix=sys.argv[1] if len(sys.argv)>1 else 'current'
for label,cmd in [(label_prefix+'-regression',[sys.executable,str(R/'scripts/phase3/current-regression.py'),label_prefix]),(label_prefix+'-public-A',[node,str(R/'tests/phase3/public-examples.mjs')]),(label_prefix+'-public-B',[node,str(R/'tests/phase3/example-B.mjs')]),(label_prefix+'-browser',[node,str(R/'tests/phase3/browser.mjs'),'initial'])]:
 code=run(label,R,cmd)
 if code:sys.exit(code)
