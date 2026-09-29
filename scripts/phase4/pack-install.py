import pathlib,json,tarfile,hashlib,io,gzip,shutil,subprocess
from record import ROOT as R,AREA as A,LAYOUT as L,run
def pack(p,out):
 m=json.loads((p/'package.json').read_text());files=[p/'package.json']
 for name in m['files']:
  q=p/name;files.extend([x for x in q.rglob('*') if x.is_file()] if q.is_dir() else [q])
 # Runtime-generated Python/OS caches are never publication source members.
 files=[f for f in files if '__pycache__' not in f.relative_to(p).parts and f.suffix not in {'.pyc','.pyo'} and f.name!='.DS_Store']
 # Check exactly the final publication set before creating or selecting any archive.
 for f in sorted(set(files)):
  if f.suffix in {'.js','.mjs','.cjs'}:subprocess.run([L['node'],'--check',str(f)],check=True)
 raw=io.BytesIO()
 with gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0) as gz,tarfile.open(fileobj=gz,mode='w') as tf:
  for f in sorted(set(files)):
   info=tarfile.TarInfo('package/'+str(f.relative_to(p)));data=f.read_bytes();info.size=len(data);info.mode=0o644;tf.addfile(info,io.BytesIO(data))
 target=out/f"{m['name']}-{m['version']}.tgz";data=raw.getvalue()
 if target.exists():assert target.read_bytes()==data,'Increment version; do not replace historical packages'
 else:target.write_bytes(data)
 return target,{'path':str(target),'sha256':hashlib.sha256(data).hexdigest(),'members':{str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(set(files))}}
def main():
 p=R/'packages/dsh-lab-science-domains'
 tar,manifest=pack(p,R/'dist');driver,_=pack(A/'test-driver',A/'releases')
 core=R/'dist/dsh-lab-science-0.3.1-phase3b.14.tgz';assert hashlib.sha256(core.read_bytes()).hexdigest()=='9c39d5bf5606e8d87899205549a7991e6341cc88df329ac7ad2ac310222bfdab'
 for f in [core,tar]:shutil.copyfile(f,A/'releases'/f.name)
 assert run('native-install',[L['node'],str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',str(A/'releases'/core.name),str(A/'releases'/tar.name),str(driver)])==0
 (R/'audit/phase4/package.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print('PASS packaged and native installed',tar)
if __name__=='__main__':main()
