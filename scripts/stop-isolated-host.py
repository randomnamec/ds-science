#!/usr/bin/env python3
"""Stop only the exact process recorded by this project's launcher; never use pkill."""
import pathlib,json,subprocess,os,signal,time,datetime,sys
root=pathlib.Path(__file__).resolve().parents[1]
clean='--clean' in sys.argv
port='18972' if clean else '18971'
record=json.loads((root/'.phase1'/('host-clean-process.json' if clean else 'host-process.json')).read_text());pid=record['pid']
p=subprocess.run(['/bin/ps','-p',str(pid),'-o','command='],capture_output=True,text=True)
if p.returncode==0:
 expected=str(root/'.phase1/upstream/apps/cli/lib/bin.js')
 if expected not in p.stdout or '--profile science' not in p.stdout or ('--port '+port) not in p.stdout:raise SystemExit('Refusing to stop unmatched process')
 os.kill(pid,signal.SIGTERM)
 for _ in range(100):
  try:os.kill(pid,0)
  except ProcessLookupError:break
  time.sleep(.1)
 else:raise SystemExit('Host did not finish graceful stop in 10 seconds; preserved for inspection')
record['stopped_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
(root/'audit/phase1/logs'/f"stopped-{pid}.json").write_text(json.dumps(record,indent=2)+'\n')
print('Stopped isolated host',pid)
