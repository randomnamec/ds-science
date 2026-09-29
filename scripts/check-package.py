#!/usr/bin/env python3
"""Compare release archive, source and actual installed files; inspect only our known product files."""
import pathlib,tarfile,json,hashlib,datetime,shutil
r=pathlib.Path(__file__).resolve().parents[1];p=r/'dist/dsh-lab-science-0.1.0-phase1.2.tgz';rows=[]
with tarfile.open(p) as t:
 for x in t.getmembers():
  if not x.isfile():continue
  content=t.extractfile(x).read();rel=x.name.removeprefix('package/')
  assert rel in ['package.json','README.md','LICENSE','NOTICE','cordis.patch.yml','src/index.mjs','src/tools.mjs','src/contracts.mjs']
  source=r/'packages/dsh-lab-science'/rel;installed=r/'.phase1/dsh-home/profiles/science/node_modules/dsh-lab-science'/rel
  assert content==installed.read_bytes(),rel
  if rel=='package.json':assert json.loads(content)==json.loads(source.read_bytes())
  else:assert content==source.read_bytes(),rel
  assert all(s not in content for s in [b'/Users/sam',b'/Volumes/d',b'synthetic-local-only',b'phase1-test-driver'])
  rows.append({'path':x.name,'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest(),'archive_matches_installed_bytes':True,'source_comparison':'JSON value equality (pnpm removes final LF)' if rel=='package.json' else 'byte equality'})
assert len(rows)==8
(r/'audit/phase1/release-inspection.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'test_mode':'REAL_PACKAGE_BYTE_COMPARISON','status':'PASS','archive':str(p.relative_to(r)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'files':rows,'installed_path_is_symlink':(r/'.phase1/dsh-home/profiles/science/node_modules/dsh-lab-science').is_symlink(),'notes':'product only: no test driver, secrets, user absolute paths or third-party implementation'},indent=2)+'\n')
(r/'locks').mkdir(exist_ok=True)
shutil.copyfile(r/'.phase1/upstream/pnpm-lock.yaml',r/'locks/upstream.pnpm-lock.yaml')
shutil.copyfile(r/'.phase1/dsh-home/profiles/science/pnpm-lock.yaml',r/'locks/phase1-installed-profile.pnpm-lock.yaml')
shutil.copyfile(r/'.phase1/dsh-home/profiles/science/package.json',r/'audit/phase1/installed-profile-manifest.json')
print('Packaged files',len(rows),'all equal installed copies; source manifest differs only in packing whitespace; saved actual dependency locks')
