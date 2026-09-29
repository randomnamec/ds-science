"""Create a separate host from the already audited fixed binary closure; no downloads."""
import pathlib,json,tarfile,shutil,hashlib
from record import ROOT as R,AREA as A,PREFIX
host=A/'host'
if not host.exists():
 with tarfile.open(R/'dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz') as t:
  for m in t.getmembers():
   assert not pathlib.PurePosixPath(m.name).is_absolute() and '..' not in pathlib.PurePosixPath(m.name).parts
  t.extractall(A)
assert hashlib.sha256((host/'cli/lib/bin.js').read_bytes()).hexdigest()=='935e95d05f4dc70a8a013eea59da80028946b5c139e45c6351dcaf2810ca00a1'
for p in host.rglob('*'):
 if p.is_symlink():assert p.resolve().is_relative_to(host)
(A/'unrelated').mkdir(exist_ok=True);(A/'bin').mkdir(exist_ok=True)
node=json.loads((R/'.phase3/layout.json').read_text())['node']
for name,target in [('node',node),('python',str(PREFIX/'bin/python'))]:
 link=A/'bin'/name
 if not link.exists():link.symlink_to(target)
for alias in ['A','B']:
 p=A/'projects'/alias;p.mkdir(exist_ok=True,parents=True);(p/'known.txt').write_text('abc' if alias=='A' else 'synthetic B');shutil.copy(R/'packages/dsh-lab-science/examples/data.csv',p/'synthetic.csv')
driver=A/'test-driver';driver.mkdir(exist_ok=True)
for name in ['index.mjs','privacy-probes.mjs']:
 s=(R/'tests/phase2/driver'/name).read_text().replace('phase2','phase3').replace('PHASE2','PHASE3').replace('P2_CALL','P3_CALL').replace('p2-','p3-').replace('18981','18991')
 (R/'tests/phase3/driver').mkdir(exist_ok=True)
 (R/'tests/phase3/driver'/name).write_text(s);(driver/name).write_text(s)
(driver/'package.json').write_text(json.dumps({'name':'phase3-test-driver','version':'0.0.1','private':True,'type':'module','license':'UNLICENSED','exports':{'.':'./index.mjs'},'files':['index.mjs','privacy-probes.mjs','cordis.patch.yml'],'dsh':{'bundle':{'patch':['./cordis.patch.yml']}},'peerDependencies':{'@deepseek-ai/dsh-llm':'0.1.7-rc.2'}},indent=2))
(driver/'cordis.patch.yml').write_text(json.dumps([{'insert':[{'id':'phase3-test-driver','name':'phase3-test-driver'}]}]))
disabled=['llm-deepseek','llm-deepseek-account','llm-pi-ai','session-log-deepseek','session-telemetry-otel','session-title-llm','plugin-package-inventory-deepseek','deepseek-account','command-feedback','message-feedback','open-in-app','directory-picker','account-controller','workspace-changes','ui-deliverables']
patch=[{'id':x,'disabled':True} for x in disabled]+[{'id':'agent-default-model','config':{'provider':'phase3-scripted','model':'scripted-no-model'}},{'id':'agent-preset-registry','config':{'default':'research'}},{'id':'lab-science-reviewer','config':{'offlineProvider':'phase3-scripted'}},{'id':'lab-science-projects','config':{'stateRoot':str(A/'dsh-home/science-state'),'projects':[{'alias':x,'root':str(A/'projects'/x)} for x in ['A','B']],'maxBytes':16777216,'timeoutMs':5000,'networkPolicy':'CONTROLLED_PUBLIC_BROKER_HOST_LOOPBACK_ONLY','isolation':'SYNTHETIC_DEV_ONLY'}},{'id':'preset-standard','config':{'id':'standard','name':'Standard (isolated control)','plugins':[]}},{'id':'preset-cordis','disabled':True},{'insert':[{'id':'directory-picker-browse','name':'@deepseek-ai/dsh-host-directory-picker-browse'},{'id':'ui-directory-picker-browse','name':'@deepseek-ai/dsh-client-ui-directory-picker-browse'}]}]
(A/'dsh-home/profiles/science/cordis.patch.yml').write_text(json.dumps(patch,indent=2)+'\n')
(R/'audit/phase3/host-lock-verification.json').write_text(json.dumps({'source_archive':'dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64.tgz','version':'0.1.7-rc.2','commit':'477b4f420553e8a52c2fbccc464d7561b239c443','cli':str((host/'cli/lib/bin.js').resolve()),'sha256':hashlib.sha256((host/'cli/lib/bin.js').read_bytes()).hexdigest(),'external_symlinks':False,'production_changed':False},indent=2)+'\n')
print('PASS isolated fixed host extracted, relative dependency closure preserved')
