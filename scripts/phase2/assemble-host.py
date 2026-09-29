"""Assemble a private portable host from the exact verified installation, without dependency re-resolution."""
import pathlib,json,hashlib,shutil,os,tarfile
R=pathlib.Path(__file__).resolve().parents[2];A=pathlib.Path(json.loads((R/'.phase2/layout.json').read_text())['area']);src=R/'.phase1/upstream/apps/cli';dest=A/'host';dest.mkdir(exist_ok=True);store=dest/'.packages';store.mkdir(exist_ok=True)
graph={};missing=[]
def lookup(p,name):
 for q in [p,*p.parents]:
  x=q/'node_modules'/name
  if (x/'package.json').is_file():return x.resolve()
 return None
def collect(p):
 p=p.resolve();key=str(p)
 if key in graph:return graph[key]
 m=json.loads((p/'package.json').read_text());n={'name':m['name'],'version':m['version'],'id':hashlib.sha256(key.encode()).hexdigest()[:16],'deps':{},'license':m.get('license','UNKNOWN')};graph[key]=n
 deps={**m.get('peerDependencies',{}),**m.get('dependencies',{}),**m.get('optionalDependencies',{})}
 for name in deps:
  q=lookup(p,name)
  if q is None:
   if name in m.get('dependencies',{}):missing.append([m['name'],name])
   continue
  qm=json.loads((q/'package.json').read_text())
  if qm.get('os') and 'darwin' not in qm['os'] and all(not x.startswith('!') for x in qm['os']):continue
  if qm.get('cpu') and 'arm64' not in qm['cpu'] and all(not x.startswith('!') for x in qm['cpu']):continue
  n['deps'][name]=collect(q)['id']
 return n
root=collect(src);assert not missing,missing
for path,n in graph.items():
 target=store/n['id']
 shutil.copytree(path,target,dirs_exist_ok=True,symlinks=False,ignore=shutil.ignore_patterns('node_modules','.git','__pycache__','.DS_Store'))
 modules=target/'node_modules';modules.mkdir(exist_ok=True)
 for name,ident in n['deps'].items():
  link=modules/name;link.parent.mkdir(exist_ok=True,parents=True)
  if not link.is_symlink():link.symlink_to(os.path.relpath(store/ident,link.parent))
# Preserve the pinned install's hoisted aliases used by native loaders. No external links.
hoists={}
for base in [R/'.phase1/upstream/node_modules/.pnpm/node_modules',R/'.phase1/upstream/node_modules']:
 for top in base.iterdir():
  for entry in (list(top.iterdir()) if top.name.startswith('@') and top.is_dir() else [top]):
   key=str(entry.resolve())
   if key not in graph:continue
   name=graph[key]['name'];ident=graph[key]['id'];hoists[name]=ident
for name,ident in hoists.items():
 link=dest/'node_modules'/name;link.parent.mkdir(parents=True,exist_ok=True)
 if not link.is_symlink():link.symlink_to(os.path.relpath(store/ident,link.parent))
(dest/'installation-resolutions.json').write_text(json.dumps(hoists,indent=2)+'\n')
link=dest/'cli'
if not link.is_symlink():link.symlink_to('.packages/'+root['id'])
# Archive carries no workspace references, absolute symlinks or undeclared NODE_PATH.
for p in dest.rglob('*'):
 if p.is_symlink():assert p.resolve().is_relative_to(dest),p
manifest={'upstream_commit':'477b4f420553e8a52c2fbccc464d7561b239c443','cli_sha256':hashlib.sha256((dest/'cli/lib/bin.js').read_bytes()).hexdigest(),'packages':list(graph.values()),'source':'existing Phase1 pinned source build and installed lock; no resolution or lifecycle execution','entry':'cli/lib/bin.js'}
(R/'audit/phase2/host-closure.json').write_text(json.dumps(manifest,indent=2)+'\n')
with tarfile.open(R/'dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz','w:gz') as t:t.add(dest,arcname='host',recursive=True)
print(json.dumps({'packages':len(graph),'entry':str(dest/'cli/lib/bin.js'),'cli_sha256':manifest['cli_sha256']}))
