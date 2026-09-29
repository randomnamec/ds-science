"""Build a deterministic local tarball with all runtime resources, excluding dev caches/tests."""
import pathlib,json,tarfile,hashlib,io,gzip
from record import ROOT as R
p=R/'packages/dsh-lab-science';m=json.loads((p/'package.json').read_text());target=R/'dist'/f"{m['name']}-{m['version']}.tgz";files=[p/'package.json']
for name in m['files']:
 q=p/name
 files.extend([x for x in q.rglob('*') if x.is_file() and '__pycache__' not in x.parts and x.suffix!='.pyc'] if q.is_dir() else [q])
raw=io.BytesIO()
with gzip.GzipFile(filename=target.name,fileobj=raw,mode='wb',mtime=0) as gz,tarfile.open(fileobj=gz,mode='w') as tf:
 for f in sorted(set(files)):
  info=tarfile.TarInfo('package/'+str(f.relative_to(p)));data=f.read_bytes();info.size=len(data);info.mode=0o644;info.mtime=0;tf.addfile(info,io.BytesIO(data))
data=raw.getvalue();sha=hashlib.sha256(data).hexdigest()
if target.exists():
 if hashlib.sha256(target.read_bytes()).hexdigest()!=sha:raise SystemExit('Refusing to overwrite a different historical package; increment the version')
else:target.write_bytes(data)
target.with_suffix('.tgz.sha256').write_text(sha+'  '+target.name+'\n');(R/'audit/phase3b/latest-package.json').write_text(json.dumps({'file':str(target.relative_to(R)),'sha256':sha,'files':[str(x.relative_to(p)) for x in files]},indent=2)+'\n');print(target,sha)
