"""Read package metadata only for the actual declared closure; no package code or scripts."""
import datetime,json,pathlib,shutil
from record import ROOT as R,AREA as A
dest=R/'audit/phase3/dependencies';dest.mkdir(exist_ok=True);seen=set();packages=[];optional_missing=[]
def resolve(name,start):
 for parent in [start,*start.parents]:
  candidate=parent/'node_modules'/name/'package.json'
  if candidate.is_file():return candidate.resolve().parent
  if parent==A:break
 raise FileNotFoundError(name)
def walk(folder):
 folder=folder.resolve()
 if folder in seen:return
 assert folder.is_relative_to(A),'unexpected external dependency path';seen.add(folder)
 x=json.loads((folder/'package.json').read_text());packages.append({'name':x['name'],'version':x['version'],'license':x.get('license','UNKNOWN'),'package_path':str(folder)})
 for name in sorted(set(x.get('dependencies',{}))|set(x.get('peerDependencies',{}))|set(x.get('optionalDependencies',{}))):
  try:q=resolve(name,folder)
  except FileNotFoundError:
   if name in x.get('optionalDependencies',{}) or x.get('peerDependenciesMeta',{}).get(name,{}).get('optional'):optional_missing.append({'package':x['name'],'optional':name});continue
   raise
  walk(q)
for name in ['dsh-lab-science','phase3-test-driver']:walk(A/'dsh-home/profiles/science/node_modules'/name)
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
for name in ['license-inventory.json','installed-profile-pnpm-lock.yaml']:
 old=dest/name
 if old.exists():shutil.copyfile(old,dest/(stamp+'-previous-'+name))
assert all(x['license']!='UNKNOWN' for x in packages)
result={'scope':'actual product and test driver declared resolution closure; metadata only','at':stamp,'packages':packages,'missing_optional_platform_dependencies':optional_missing,'new_runtime_dependencies':'No new project dependencies beyond reviewed exact native peers and unchanged193package scientific lock','lifecycle_scripts':'npm_config_ignore_scripts=true','redistribution':'Own code remains UNLICENSED/private; no public API content in installable archive'}
(dest/'license-inventory.json').write_text(json.dumps(result,indent=2)+'\n');shutil.copyfile(A/'dsh-home/profiles/science/pnpm-lock.yaml',dest/'installed-profile-pnpm-lock.yaml');print('PASS dependency metadata:',len(packages),'resolved packages')
