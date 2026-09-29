"""Install reviewed local product and test driver with the fixed native CLI."""
import pathlib,json,tarfile,shutil,sys,subprocess,hashlib
from record import ROOT as R,AREA as A,run
m=json.loads((R/'packages/dsh-lab-science/package.json').read_text())
for step in ['build.py','pack.py']:subprocess.run([sys.executable,str(R/'scripts/phase3b'/step)],check=True)
product=A/'releases'/f"dsh-lab-science-{m['version']}.tgz";shutil.copyfile(R/'dist'/product.name,product)
driver=A/'test-driver';dm=json.loads((driver/'package.json').read_text());dm['version']=m['version']+'-driver.'+hashlib.sha256((driver/'index.mjs').read_bytes()+(driver/'privacy-probes.mjs').read_bytes()).hexdigest()[:12];(driver/'package.json').write_text(json.dumps(dm,indent=2)+'\n')
driver_tar=A/'releases'/f"phase3-test-driver-{dm['version']}.tgz"
if driver_tar.exists():
 with tarfile.open(driver_tar) as t:
  for f in driver.iterdir():assert t.extractfile('package/'+f.name).read()==f.read_bytes()
else:
 with tarfile.open(driver_tar,'w:gz') as t:
  for f in driver.iterdir():t.add(f,arcname='package/'+f.name)
shutil.copyfile(driver_tar,R/'audit/phase3b'/driver_tar.name)
node=json.loads((R/'.phase3b/layout.json').read_text())['node'];sys.exit(run('native-install-'+m['version'],A/'unrelated',[node,str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',str(product),str(driver_tar)]))
