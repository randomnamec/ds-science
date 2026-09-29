"""Install the same release in a fresh native profile outside the source checkout."""
import datetime,hashlib,json,pathlib,shutil,subprocess,sys
from record import ROOT as R,AREA as A,environment
S=A/'second';S.mkdir(exist_ok=True)
for name in ['home','tmp','evidence','unrelated','projects/A','projects/B','dsh-home/profiles/science']:(S/name).mkdir(parents=True,exist_ok=True)
profile=S/'dsh-home/profiles/science'
assert not (profile/'package.json').exists(),'Do not overwrite a previous independent install'
(profile/'package.json').write_text(json.dumps({'name':'dsh-profile-science','private':True,'dsh':{'profile':{'bundles':['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app']}}},indent=2)+'\n')
patch=(A/'dsh-home/profiles/science/cordis.patch.yml').read_text().replace(str(A/'dsh-home'),str(S/'dsh-home')).replace(str(A/'projects'),str(S/'projects'))
(profile/'cordis.patch.yml').write_text(patch)
layout=json.loads((R/'.phase2/layout.json').read_text());node=layout['node'];latest=json.loads((R/'audit/phase2/latest-package.json').read_text());product=sorted((A/'releases').glob('dsh-lab-science-0.2.0-phase2.*.tgz'),key=lambda p:int(p.name.split('phase2.')[1].split('.')[0]))[-1];driver=A/'releases/phase2-test-driver-0.0.3.tgz'
env=environment();env.update({'HOME':str(S/'home'),'DSH_HOME':str(S/'dsh-home'),'TMPDIR':str(S/'tmp')})
cmd=[node,str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',str(product),str(driver)]
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');log=R/'audit/phase2/logs'/(stamp+'-second-native-install.log')
with log.open('w') as f:p=subprocess.run(cmd,cwd=S/'unrelated',env=env,stdout=f,stderr=subprocess.STDOUT)
assert p.returncode==0,log
installed=(profile/'node_modules/dsh-lab-science').resolve()
for alias in ['A','B']:
 shutil.copyfile(installed/'examples/data.csv',S/'projects'/alias/'data.csv');(S/'projects'/alias/'known.txt').write_text('abc')
config={'mode':'SYNTHETIC_DEV_ONLY','area':str(S),'prefix':str(A/'env2'),'dsh_home':str(S/'dsh-home'),'host_cli':str((A/'host/cli/lib/bin.js').resolve()),'node':node,'port':18982,'profile':'science','project_roots':[str(S/'projects'/x) for x in ['A','B']],'test_environment':{'PHASE2_PROJECT_A':str(S/'projects/A'),'PHASE2_PROJECT_B':str(S/'projects/B'),'PHASE2_REQUEST_LOG':str(S/'evidence/requests.jsonl'),'PHASE2_EVENT_LOG':str(S/'evidence/events.jsonl')}}
(S/'launch.json').write_text(json.dumps(config,indent=2)+'\n')
(R/'audit/phase2/second-native-install.json').write_text(json.dumps({'status':'PASS','command':cmd,'cwd':str(S/'unrelated'),'installed':str(installed),'package_sha256':hashlib.sha256(product.read_bytes()).hexdigest(),'prefix':str(A/'env2'),'config':config,'log':str(log.relative_to(R)),'exit_code':p.returncode,'test_mode':'REAL_NATIVE_CLI_INSTALL'},indent=2)+'\n')
print(installed/'runtime/launch.py')
