"""Create Phase3B isolation from reviewed local closures; never inspect credentials."""
import pathlib,json,hashlib,tempfile,tarfile,shutil
R=pathlib.Path(__file__).resolve().parents[2]; old=json.loads((R/'.phase3/layout.json').read_text());layout=R/'.phase3b/layout.json'
assert not layout.exists(),'Do not reset an existing Phase3B environment or budget'
A=pathlib.Path(tempfile.mkdtemp(prefix='dsh-science-phase3b-',dir='/Volumes/d'))
for name in ['home','tmp','bin','tools','unrelated','evidence','releases','logs','dsh-home/profiles/science']:(A/name).mkdir(parents=True,exist_ok=True)
L={**old,'area':str(A),'ports':[19001,19002],'public_ledger':old['area']+'/public-budget.sqlite','model_ledger':str(A/'phase3b-model-budget.sqlite'),'isolation':'separate DSH_HOME, profile, CWD, host closure, ports and processes; shared scientific quota and read-only scientific environment'}
layout.parent.mkdir(exist_ok=True);layout.write_text(json.dumps(L,indent=2)+'\n')
archive=R/'dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz';digest=hashlib.sha256(archive.read_bytes()).hexdigest();assert digest=='796ed9396b5e48182187275491ea7538e30156516da0ac122eede41ea30dc426'
with tarfile.open(archive) as t:
 for m in t.getmembers():assert not pathlib.PurePosixPath(m.name).is_absolute() and '..' not in pathlib.PurePosixPath(m.name).parts
 t.extractall(A)
assert hashlib.sha256((A/'host/cli/lib/bin.js').read_bytes()).hexdigest()=='935e95d05f4dc70a8a013eea59da80028946b5c139e45c6351dcaf2810ca00a1'
for p in (A/'host').rglob('*'):
 if p.is_symlink():assert p.resolve().is_relative_to(A/'host')
shutil.copytree(pathlib.Path(old['area'])/'tools/pnpm',A/'tools/pnpm',symlinks=True)
for n,target in [('node',old['node']),('python',old['prefix']+'/bin/python'),('pnpm','../tools/pnpm/bin/pnpm.mjs')]: (A/'bin'/n).symlink_to(target)
for alias in ['A','B']:
 p=A/'projects'/alias;p.mkdir(parents=True);(p/'known.txt').write_text('abc' if alias=='A' else 'synthetic B');shutil.copyfile(R/'packages/dsh-lab-science/examples/data.csv',p/'data.csv')
driver=A/'test-driver';driver.mkdir()
for name in ['index.mjs','privacy-probes.mjs']:
 s=(R/'tests/phase3b/driver'/name).read_text().replace('18991','19001');(driver/name).write_text(s)
(driver/'package.json').write_text(json.dumps({'name':'phase3-test-driver','version':'0.3.1-phase3b.1','private':True,'type':'module','license':'UNLICENSED','exports':{'.':'./index.mjs'},'files':['index.mjs','privacy-probes.mjs','cordis.patch.yml'],'dsh':{'bundle':{'patch':['./cordis.patch.yml']}},'peerDependencies':{'@deepseek-ai/dsh-llm':'0.1.7-rc.2'}},indent=2)+'\n')
(driver/'cordis.patch.yml').write_text(json.dumps([{'insert':[{'id':'phase3-test-driver','name':'phase3-test-driver'}]}]))
import runpy
runpy.run_path(str(R/"scripts/phase3b/configure-profile.py"),run_name="__main__")
print(A)
