"""Version every tested artifact; never overwrite a previously tested tarball."""
import json,pathlib,re,subprocess,sys,time,shutil
from record import ROOT as R,AREA as A,run
subprocess.run([sys.executable,str(R/'scripts/phase2/host.py'),'stop'],check=True)
pid=json.loads((A/'processes.json').read_text())['host_pid'] if (A/'processes.json').exists() else (json.loads((A/'host-process.json').read_text())['pid'] if (A/'host-process.json').exists() else None)
for _ in range(150):
 if pid is None or subprocess.run(['/bin/ps','-p',str(pid)],stdout=subprocess.DEVNULL).returncode:break
 time.sleep(.1)
else:raise SystemExit('Host did not stop')
versions=[int(p.name.split('phase2.')[1].split('.tgz')[0]) for p in (R/'dist').glob('dsh-lab-science-0.2.0-phase2.*.tgz')];version='0.2.0-phase2.'+str(max(versions,default=0)+1)
p=R/'packages/dsh-lab-science/package.json';m=json.loads(p.read_text());m['version']=version;p.write_text(json.dumps(m,indent=2)+'\n');p=R/'packages/dsh-lab-science/src/contracts.mjs';p.write_text(re.sub(r"export const VERSION = '[^']+'",f"export const VERSION = '{version}'",p.read_text()))
subprocess.run([sys.executable,str(R/'scripts/phase2/pack.py')],check=True)
shutil.copyfile(R/'dist'/f'dsh-lab-science-{version}.tgz',A/'releases'/f'dsh-lab-science-{version}.tgz')
node=json.loads((R/'.phase2/layout.json').read_text())['node'];sys.exit(run('install-'+version,R,[node,str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',str(A/'releases'/f'dsh-lab-science-{version}.tgz')]))
