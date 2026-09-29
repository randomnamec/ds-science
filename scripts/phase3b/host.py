"""Test wrapper around the launcher inside the actually installed release package."""
import json,pathlib,subprocess,sys,os,signal,time,datetime
from record import ROOT as R,AREA as A,environment
if sys.argv[1]=='stop':
 meta=A/'processes.json'
 if meta.exists():
  d=json.loads(meta.read_text());pid=d['host_pid']
  try:
   cmd=subprocess.check_output(['/bin/ps','-p',str(pid),'-o','command='],text=True)
   if str((A/'host/cli/lib/bin.js').resolve()) in cmd:os.kill(pid,signal.SIGTERM)
  except subprocess.CalledProcessError:pass
 else:
  old=A/'host-process.json'
  if old.exists():
   pid=json.loads(old.read_text())['pid']
   try:
    cmd=subprocess.check_output(['/bin/ps','-p',str(pid),'-o','command='],text=True)
    if str(A/'host/cli/lib/bin.js') in cmd:os.kill(pid,signal.SIGTERM)
   except subprocess.CalledProcessError:pass
 sys.exit()
label=sys.argv[2];cwd=pathlib.Path(sys.argv[3]) if len(sys.argv)>3 else R;stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');installed=(A/'dsh-home/profiles/science/node_modules/dsh-lab-science').resolve()
config={'mode':'SYNTHETIC_DEV_ONLY','area':str(A),'prefix':json.loads((R/'.phase3b/layout.json').read_text())['prefix'],'dsh_home':str(A/'dsh-home'),'host_cli':str((A/'host/cli/lib/bin.js').resolve()),'node':json.loads((R/'.phase3b/layout.json').read_text())['node'],'port':19001,'profile':'science','project_roots':[str(A/'projects'/x) for x in ['A','B']],'public_knowledge':{'enabled':False,'ledger_path':json.loads((R/'.phase3b/layout.json').read_text())['public_ledger']},'declared_manifests':[str(R/'package.json')],'test_environment':{'PHASE3_PROJECT_A':str(A/'projects/A'),'PHASE3_PROJECT_B':str(A/'projects/B'),'PHASE3_REQUEST_LOG':str(A/'evidence'/(stamp+'-requests.jsonl')),'PHASE3_EVENT_LOG':str(A/'evidence'/(stamp+'-events.jsonl')),'PHASE3_DENIED_CANARY':str(R/'audit/phase3b/denied-canary.txt')}}
if (A/'model.sock').is_socket():config['model_socket']=str(A/'model.sock')
if '--live-public' in sys.argv:config['public_knowledge']['enabled']=True
path=A/'launch.json';path.write_text(json.dumps(config,indent=2)+'\n');cmd=['/usr/bin/python3',str(installed/'runtime/launch.py'),'--config',str(path)];p=subprocess.Popen(cmd,cwd=cwd,env=environment());
def stop(*_):
 if p.poll() is None:p.terminate()
for sig in [signal.SIGTERM,signal.SIGINT]:signal.signal(sig,stop)
code=p.wait();(R/'audit/phase3b/logs'/(stamp+'-'+label+'.json')).write_text(json.dumps({'command':cmd,'cwd':str(cwd),'installed_package':str(installed),'exit_code':code,'mode':'INSTALLED_LAUNCHER_REAL_HOST','environment_keys':sorted(environment())},indent=2)+'\n');sys.exit(code)
