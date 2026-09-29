"""Build and actually install into the isolated profile through fixed native CLI."""
import pathlib,json,tarfile,shutil,subprocess,sys,re
from record import ROOT as R,AREA as A,run
# Every changed package gets a new version; retain all preceding failures and artifacts.
p=R/'packages/dsh-lab-science/package.json';m=json.loads(p.read_text());versions=[int(x.name.split('phase3.')[1].split('.tgz')[0]) for x in (R/'dist').glob('dsh-lab-science-0.3.0-phase3.*.tgz')];m['version']='0.3.0-phase3.'+str(max(versions,default=0)+1);p.write_text(json.dumps(m,indent=2)+'\n')
p=R/'packages/dsh-lab-science/src/contracts.mjs';p.write_text(re.sub(r"export const VERSION = '[^']+'",f"export const VERSION = '{m['version']}'",p.read_text()))
subprocess.run([sys.executable,str(R/'scripts/phase3/build.py')],check=True);subprocess.run([sys.executable,str(R/'scripts/phase3/pack.py')],check=True)
(A/'releases').mkdir(exist_ok=True);product=A/'releases'/f"dsh-lab-science-{m['version']}.tgz";shutil.copyfile(R/'dist'/product.name,product)
profile=A/'dsh-home/profiles/science'
if not (profile/'package.json').exists():(profile/'package.json').write_text(json.dumps({'name':'dsh-profile-science','private':True,'dsh':{'profile':{'bundles':['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app']}}},indent=2)+'\n')
driver=A/'test-driver';driver_version=m['version'];dm=json.loads((driver/'package.json').read_text());dm['version']=driver_version;(driver/'package.json').write_text(json.dumps(dm,indent=2)+'\n')
for p in (R/'tests/phase3/driver').glob('*.mjs'):shutil.copyfile(p,driver/p.name)
driver_tar=A/'releases'/f'phase3-test-driver-{driver_version}.tgz'
with tarfile.open(driver_tar,'w:gz') as t:
 for f in driver.iterdir():t.add(f,arcname='package/'+f.name)
shutil.copyfile(driver_tar,R/'audit/phase3'/driver_tar.name)
node=json.loads((R/'.phase3/layout.json').read_text())['node'];sys.exit(run('native-install-'+m['version'],A/'unrelated',[node,str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',str(product),str(driver_tar)]))
