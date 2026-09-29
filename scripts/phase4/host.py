import pathlib,json,subprocess,sys,signal,os
from record import ROOT as R,AREA as A,LAYOUT as L,environment
if sys.argv[1]=='stop':
 p=A/'processes.json'
 if p.exists():
  pid=json.loads(p.read_text())['host_pid']
  try:
   cmd=subprocess.check_output(['/bin/ps','-p',str(pid),'-o','command='],text=True)
   if str((A/'host/cli/lib/bin.js').resolve()) in cmd:os.kill(pid,signal.SIGTERM)
  except subprocess.CalledProcessError:pass
 sys.exit()
installed=(A/'dsh-home/profiles/science/node_modules/dsh-lab-science').resolve()
config={'mode':'SYNTHETIC_DEV_ONLY','area':str(A),'prefix':L['prefix'],'dsh_home':str(A/'dsh-home'),'host_cli':str((A/'host/cli/lib/bin.js').resolve()),'node':L['node'],'port':19011,'profile':'science','project_roots':[str(A/'projects'/x) for x in ['A','B']],'public_knowledge':{'enabled':False,'ledger_path':L['public_ledger']},'declared_manifests':[str(R/'package.json')],'test_environment':{'PHASE3_PROJECT_A':str(A/'projects/A'),'PHASE3_PROJECT_B':str(A/'projects/B'),'PHASE3_REQUEST_LOG':str(A/'evidence/requests.jsonl'),'PHASE3_EVENT_LOG':str(A/'evidence/events.jsonl'),'PHASE3_DENIED_CANARY':str(A/'denied-canary.txt')}}
path=A/'launch.json';path.write_text(json.dumps(config,indent=2)+'\n');p=subprocess.Popen(['/usr/bin/python3',str(installed/'runtime/launch.py'),'--config',str(path)],cwd=A/'unrelated',env=environment())
def stop(*_):
 if p.poll() is None:p.terminate()
for sig in [signal.SIGTERM,signal.SIGINT]:signal.signal(sig,stop)
sys.exit(p.wait())
