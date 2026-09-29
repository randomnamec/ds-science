"""Deterministic, immutable release archive with exact publication-set validation."""
import pathlib,json,tarfile,gzip,io,hashlib,subprocess,re
ROOT=pathlib.Path(__file__).resolve().parents[2];P=ROOT/'packages/dsh-science-workbench'
m=json.loads((P/'package.json').read_text());files=[P/'package.json']
for name in m['files']:
 p=P/name
 assert p.exists(),f'Missing publication member {name}'
 files.extend([x for x in p.rglob('*') if x.is_file() and '__pycache__' not in x.parts and x.suffix not in {'.pyc','.pyo'} and x.name!='.DS_Store'] if p.is_dir() else [p])
files=sorted(set(files))
for p in files:
 assert not p.is_symlink(),str(p)
 if 'third_party' in p.relative_to(P).parts:continue  # Unmodified upstream resources are checked against their pinned manifest below.
 if p.suffix in {'.mjs','.js'}:subprocess.run(['node','--check',str(p)],check=True)
 if p.suffix=='.py':compile(p.read_text(),str(p),'exec')
 if p.suffix=='.md':
  for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
   if re.match(r'^(https?://|#)',target):continue
   assert (p.parent/target.split('#')[0]).exists(),f'Broken link {p}: {target}'
for name in ['src','bin','mcp','workers','skills']:
 for p in [f for f in files if f.relative_to(P).parts[0]==name]:
  if p.suffix in {'.mjs','.json','.py','.R','.md'}:
   assert '/Users/sam/' not in p.read_text() and '/Volumes/d/' not in p.read_text(),f'Nonportable path in {p}'
vendor=json.loads((P/'third_party/kdense/index.json').read_text())
for path,expected in vendor['files'].items():
 assert hashlib.sha256((P/'third_party/kdense'/path).read_bytes()).hexdigest()==expected,f'Vendored resource changed: {path}'
actual_vendor={str(f.relative_to(P/'third_party/kdense')) for f in files if 'third_party' in f.relative_to(P).parts}
assert actual_vendor==set(vendor['files'])|{'index.json'},'Third-party publication set differs from pinned manifest'
raw=io.BytesIO()
with gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0) as gz,tarfile.open(fileobj=gz,mode='w') as tar:
 for p in files:
  data=p.read_bytes();info=tarfile.TarInfo('package/'+str(p.relative_to(P)));info.size=len(data)
  vendor_path=str(p.relative_to(P/'third_party/kdense')) if 'third_party' in p.relative_to(P).parts else None
  info.mode=int(vendor['modes'][vendor_path],8) if vendor_path in vendor['modes'] else 0o755 if p.parent.name=='bin' or p.name=='server.mjs' else 0o644
  tar.addfile(info,io.BytesIO(data))
data=raw.getvalue();target=ROOT/'dist'/f"{m['name']}-{m['version']}.tgz"
if target.exists():assert target.read_bytes()==data,'Release already exists with different bytes; increment version'
else:target.write_bytes(data)
with tarfile.open(target) as t:
 members=t.getmembers();assert len(members)==len(files)
 for member in members:assert member.isfile() and member.name.startswith('package/') and '..' not in pathlib.PurePosixPath(member.name).parts
manifest={'name':m['name'],'version':m['version'],'archive':str(target.relative_to(ROOT)),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'fileCount':len(files),'files':{str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files},'checks':['Workbench JavaScript syntax','Workbench Python syntax','Workbench local Markdown links','portable runtime paths','pinned third-party resource hashes and publication set','tar members','immutable release bytes']}
(ROOT/'audit/workbench/package.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({k:v for k,v in manifest.items() if k!='files'}))
