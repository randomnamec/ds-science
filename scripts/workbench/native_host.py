"""Fresh, credential-free DSH profile for real host integration tests."""
import json,pathlib,tempfile,os,subprocess,sys,tarfile,io,gzip,hashlib,time,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[2]
LAYOUT=ROOT/'.science-workbench-test.json'
OLD=json.loads((ROOT/'.phase4/layout.json').read_text())
def pack(source,target):
 m=json.loads((source/'package.json').read_text()); files=[source/'package.json']
 for name in m['files']:
  q=source/name
  if q.exists(): files.extend([x for x in q.rglob('*') if x.is_file() and '__pycache__' not in x.parts] if q.is_dir() else [q])
 with target.open('wb') as out,gzip.GzipFile(fileobj=out,mode='wb',mtime=0) as gz,tarfile.open(fileobj=gz,mode='w') as tar:
  for f in sorted(set(files)):
   data=f.read_bytes();info=tarfile.TarInfo('package/'+str(f.relative_to(source)));info.size=len(data);info.mode=0o755 if f.stat().st_mode&0o111 or f.parent.name=='bin' or f.name=='server.mjs' else 0o644;tar.addfile(info,io.BytesIO(data))
def environment(a):
 return {'PATH':str(a/'bin')+':/usr/bin:/bin:/usr/sbin:/sbin','HOME':str(a/'home'),'TMPDIR':str(a/'tmp'),'DSH_HOME':str(a/'dsh-home'),'XDG_CONFIG_HOME':str(a/'home/config'),'XDG_CACHE_HOME':str(a/'home/cache'),'XDG_DATA_HOME':str(a/'home/data'),'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1','R_ENVIRON_USER':'/dev/null','R_PROFILE_USER':'/dev/null','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','TZ':'UTC','LANG':'en_US.UTF-8','CI':'1','NO_COLOR':'1','npm_config_ignore_scripts':'true','npm_config_cache':str(a/'home/npm'),'npm_config_offline':'true','PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD':'1','GIT_CONFIG_NOSYSTEM':'1'}
def config(a):
 disabled=['llm-deepseek','llm-deepseek-account','llm-pi-ai','session-log-deepseek','session-telemetry-otel','session-title-llm','plugin-package-inventory-deepseek','deepseek-account','command-feedback','message-feedback','open-in-app','directory-picker','account-controller','workspace-changes','ui-deliverables']
 patch=[{'id':x,'disabled':True} for x in disabled]+[
 {'id':'agent-default-model','config':{'provider':'science-fixture','model':'fixture'}},
 {'id':'agent-preset-registry','config':{'default':'science'}},
 {'id':'sandbox-policy','config':{'mode':'workspace-write','workspaceRoot':str(a/'project')}},
 {'id':'science-workbench-service','config':{'stateRoot':str(a/'dsh-home/science-workbench'),'python':OLD['prefix']+'/bin/python','r':OLD['prefix']+'/bin/Rscript','reviewerEnabled':True,'reviewerProvider':'science-fixture','reviewerModel':'fixture'}},
 {'id':'preset-cordis','disabled':True},
 {'insert':[{'id':'directory-picker-browse','name':'@deepseek-ai/dsh-host-directory-picker-browse'},{'id':'ui-directory-picker-browse','name':'@deepseek-ai/dsh-client-ui-directory-picker-browse'}]}]
 (a/'dsh-home/profiles/workbench/cordis.patch.yml').write_text(json.dumps(patch,indent=2))
if not LAYOUT.exists():
 a=pathlib.Path(tempfile.mkdtemp(prefix='dsh-science-workbench-',dir='/Volumes/d'))
 for p in ['bin','home','tmp','logs','releases','project','other-project','dsh-home/profiles/workbench']:(a/p).mkdir(parents=True,exist_ok=True)
 for n,target in [('node',OLD['node']),('python',OLD['prefix']+'/bin/python'),('python3',OLD['prefix']+'/bin/python'),('Rscript',OLD['prefix']+'/bin/Rscript'),('pnpm',OLD['area']+'/tools/pnpm/bin/pnpm.mjs')]: (a/'bin'/n).symlink_to(target)
 (a/'project/data.csv').write_text('group,value\ncontrol,1\ncontrol,2\ncontrol,3\ntreated,4\ntreated,5\ntreated,6\n')
 (a/'dsh-home/profiles/workbench/package.json').write_text(json.dumps({'name':'science-workbench-integration-profile','private':True,'dsh':{'profile':{'bundles':['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app']}}}))
 LAYOUT.write_text(json.dumps({'area':str(a),'cli':OLD['area']+'/host/cli/lib/bin.js','node':OLD['node'],'port':19021,'profile':'workbench','externalModel':'DISABLED'},indent=2));config(a)
l=json.loads(LAYOUT.read_text());a=pathlib.Path(l['area']);env=environment(a)
if sys.argv[1] in ['install','install-release']:
 config(a)
 pack(ROOT/'tests/workbench/driver',a/'releases/driver.tgz')
 manifest=json.loads((ROOT/'packages/dsh-science-workbench/package.json').read_text())
 target=ROOT/'dist'/f"{manifest['name']}-{manifest['version']}.tgz" if sys.argv[1]=='install-release' else a/'releases/science-development.tgz'
 if sys.argv[1]=='install':pack(ROOT/'packages/dsh-science-workbench',target)
 logpath=a/'logs'/(sys.argv[1]+'.log')
 with logpath.open('w') as log:
  result=subprocess.run([l['node'],l['cli'],'plugin','--profile',l['profile'],'add',str(target),str(a/'releases/driver.tgz')],env=env,cwd=a,stdout=log,stderr=subprocess.STDOUT)
 print(json.dumps({'exit_code':result.returncode,'log':str(logpath),'area':str(a)}));sys.exit(result.returncode)
elif sys.argv[1]=='start':
 config(a)
 with (a/'logs/host.log').open('a') as log:
  p=subprocess.Popen([l['node'],l['cli'],'--profile',l['profile'],'--host','127.0.0.1','--port',str(l['port']),'--no-open'],cwd=a/'project',env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 (a/'pid').write_text(str(p.pid));print(json.dumps({'pid':p.pid,'log':str(a/'logs/host.log')}))
elif sys.argv[1]=='stop':
 pid=int((a/'pid').read_text());cmd=subprocess.run(['/bin/ps','-p',str(pid),'-o','command='],capture_output=True,text=True).stdout
 if l['cli'] in cmd:os.kill(pid,15)
 print('owned host stopped')
