"""Only affected current-build regression, using installed tools and both real kernels."""
import json,pathlib,subprocess,shutil,sys
from record import ROOT as R,AREA as A,environment,run
D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];L=json.loads((R/'.phase3b/layout.json').read_text());node=L['node']
for f in ['latest-examples.json','contracts-privacy-current.json','reports-current.json','research-workflow-latest.json']:
 p=R/'audit/phase3b'/f
 if p.exists() and not (D/'baseline'/f).exists():shutil.copyfile(p,D/'baseline'/f)
subprocess.run(['/usr/bin/python3',str(R/'scripts/phase3b/configure-profile.py')],env=environment(),check=True,stdout=subprocess.DEVNULL)
results=[]
with (D/'regression-host.log').open('w') as log:
 host=subprocess.Popen(['/usr/bin/python3',str(R/'scripts/phase3b/host.py'),'start','repair-regression',str(A/'unrelated')],env=environment(),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
 try:
  for name in ['examples','contracts-privacy','reports','research-workflow']:
   code=run('repair-'+name,R,[node,str(R/'tests/phase3b'/f'{name}.mjs')]);results.append({'name':name,'exit_code':code,'mode':'SCRIPTED_PROVIDER_REAL_TOOLS_KERNELS'})
   if code:break
 finally:
  host.terminate()
  try:host.wait(timeout=20)
  except subprocess.TimeoutExpired:host.kill();host.wait()
(D/'regression-results.json').write_text(json.dumps({'status':'PASS' if all(x['exit_code']==0 for x in results) and len(results)==4 else 'FAIL','package':json.loads((R/'packages/dsh-lab-science/package.json').read_text())['version'],'tests':results},indent=2)+'\n');sys.exit(any(x['exit_code'] for x in results))
