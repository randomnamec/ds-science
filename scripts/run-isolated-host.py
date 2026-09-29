#!/usr/bin/env python3
"""Launch the built, pinned DSH CLI under an OS allowlist; redact startup output before storing it."""
import datetime, json, os, pathlib, re, signal, subprocess, sys
r=pathlib.Path(__file__).resolve().parents[1]; area=r/'.phase1'
clean='--clean' in sys.argv
port='18972' if clean else '18971'
instance_home=area/('clean-dsh-home' if clean else 'dsh-home')
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S')
log=r/'audit/phase1/logs'/f'{stamp}-host.log'
env={'PATH':str(area/'tools/bin')+':/usr/bin:/bin','HOME':str(area/'home'),'DSH_HOME':str(instance_home),
     'XDG_CONFIG_HOME':str(area/'home/config'),'XDG_CACHE_HOME':str(area/'home/cache'),'XDG_DATA_HOME':str(area/'home/data'),
     'TMPDIR':str(area/'tmp'),'LANG':'en_US.UTF-8','NO_COLOR':'1','CI':'1',
     'PHASE1_DENIED_CANARY':str(r/'audit/phase1/privacy-private-canary.txt'),
     'PHASE1_PROJECT_A':str(area/'projects/A'),'PHASE1_PROJECT_B':str(area/'projects/B'),
     'PHASE1_REQUEST_LOG':str(r/'audit/phase1/logs'/f'{stamp}-requests.jsonl'),
     'PHASE1_EVENT_LOG':str(r/'audit/phase1/logs'/f'{stamp}-events.jsonl')}
cmd=['/usr/bin/sandbox-exec','-f',str(area/('host-clean.sb' if clean else 'host.sb')),str(area/'tools/bin/node'),'--import',str(r/'tests/integration/runtime-guard.mjs'),
     str(area/'upstream/apps/cli/lib/bin.js'),'--profile','science','--host','127.0.0.1','--port',port,'--no-open']
start=datetime.datetime.now(datetime.timezone.utc).isoformat()
p=subprocess.Popen(cmd,cwd=area/'projects/A',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
(area/('host-clean-process.json' if clean else 'host-process.json')).write_text(json.dumps({'pid':p.pid,'launcher_pid':os.getpid(),'command':cmd,'started_at':start,'log':str(log.relative_to(r))},indent=2))
def stop(*_):
    if p.poll() is None: p.send_signal(signal.SIGTERM)
signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
with log.open('w') as out:
    for line in p.stdout:
        safe=re.sub(r'(?i)([?&](?:token|key|auth)=)[^\s&#]+',r'\1[REDACTED]',line)
        safe=re.sub(r'(?i)((?:authorization|cookie|api[_-]?key)\s*[:=]\s*)\S+',r'\1[REDACTED]',safe)
        out.write(safe);out.flush()
        print(safe,end='',flush=True)
code=p.wait()
log.with_suffix('.json').write_text(json.dumps({'command':cmd,'started_at':start,'ended_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'exit_code':code,'environment_keys':sorted(env),'test_mode':'REAL_HOST_SCRIPTED_PROVIDER','log':str(log.relative_to(r))},indent=2)+'\n')
sys.exit(code if code>=0 else 128-code)
