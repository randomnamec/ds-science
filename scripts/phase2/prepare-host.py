"""Prepare an isolated offline DSH profile; no model or user configuration is inherited."""
import pathlib,json,tarfile,shutil
from record import ROOT as R,AREA as A
for alias in ['A','B']:
 p=A/'projects'/alias;p.mkdir(exist_ok=True,parents=True);(p/'known.txt').write_text('abc' if alias=='A' else 'synthetic B')
driver=A/'test-driver';driver.mkdir(exist_ok=True)
s=(R/'tests/integration/scripted-provider.mjs').read_text().replace('phase1','phase2').replace('PHASE1','PHASE2').replace('P1_CALL','P2_CALL').replace('p1-','p2-').replace('18971','18981').replace("!['science_doctor','science_project_open','science_file_fingerprint'].includes(task.tool)","!task.tool.startsWith('science_')")
(driver/'index.mjs').write_text(s);(driver/'privacy-probes.mjs').write_text((R/'tests/integration/privacy-probes.mjs').read_text().replace('phase1','phase2').replace('PHASE1','PHASE2'))
(driver/'package.json').write_text(json.dumps({'name':'phase2-test-driver','version':'0.0.1','private':True,'type':'module','license':'UNLICENSED','exports':{'.':'./index.mjs'},'files':['index.mjs','privacy-probes.mjs','cordis.patch.yml'],'dsh':{'bundle':{'patch':['./cordis.patch.yml']}},'peerDependencies':{'@deepseek-ai/dsh-llm':'0.1.7-rc.2'}},indent=2))
(driver/'cordis.patch.yml').write_text(json.dumps([{'insert':[{'id':'phase2-test-driver','name':'phase2-test-driver'}]}]))
with tarfile.open(R/'audit/phase2/phase2-test-driver-0.0.1.tgz','w:gz') as t:
 for p in driver.iterdir():t.add(p,arcname='package/'+p.name)
disabled=['llm-deepseek','llm-deepseek-account','llm-pi-ai','session-log-deepseek','session-telemetry-otel','session-title-llm','plugin-package-inventory-deepseek','deepseek-account','command-feedback','message-feedback','open-in-app','directory-picker','account-controller','workspace-changes','ui-deliverables']
patch=[{'id':x,'disabled':True} for x in disabled]+[{'id':'agent-default-model','config':{'provider':'phase2-scripted','model':'scripted-no-model'}},{'id':'agent-preset-registry','config':{'default':'research'}},{'id':'lab-science-projects','config':{'stateRoot':str(A/'dsh-home/science-state'),'projects':[{'alias':x,'root':str(A/'projects'/x)} for x in ['A','B']],'maxBytes':16777216,'timeoutMs':5000,'networkPolicy':'LOOPBACK_ONLY_OS_SANDBOX','isolation':'SYNTHETIC_DEV_ONLY'}},{'id':'preset-standard','config':{'id':'standard','name':'Standard (isolated control)','plugins':[]}},{'id':'preset-cordis','disabled':True},{'insert':[{'id':'directory-picker-browse','name':'@deepseek-ai/dsh-host-directory-picker-browse'},{'id':'ui-directory-picker-browse','name':'@deepseek-ai/dsh-client-ui-directory-picker-browse'}]}]
(A/'dsh-home/profiles/science/cordis.patch.yml').write_text(json.dumps(patch,indent=2)+'\n')
node=pathlib.Path(json.loads((R/'.phase2/layout.json').read_text())['node']);read=[str(A),str(node.parent.parent),'/System','/usr','/Library','/private/etc','/private/var/db','/private/var/folders','/bin','/sbin','/dev'];policy='(version 1)\n(allow default)\n(deny file-read-data)\n(deny file-write*)\n(deny network*)\n(allow file-read-metadata file-map-executable)\n(allow file-read-data (vnode-type DIRECTORY) '+''.join('(subpath '+json.dumps(x)+') ' for x in read)+')\n(allow file-read-data (literal '+json.dumps(str(R/'package.json'))+'))\n(allow file-write* (subpath '+json.dumps(str(A))+') (subpath "/dev"))\n(allow network-bind (local ip "localhost:*"))\n(allow network-inbound (local ip "localhost:*"))\n(allow network-outbound (remote ip "localhost:*"))\n'
(A/'host.sb').write_text(policy)
# Profile owns an explicit package boundary, and every imported dependency is installed by the native CLI.
print('prepared offline profile at',A)
