#!/usr/bin/env python3
"""Run an authorized local development command with a clean environment and append evidence."""
import datetime, json, os, pathlib, subprocess, sys, time
root = pathlib.Path(__file__).resolve().parents[1]
args=sys.argv[1:]
clean=args and args[0]=='--clean'
if clean:args=args[1:]
label, cwd, *cmd = args
stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
base = root / 'audit/phase1/logs' / (stamp + '-' + label)
env = {'PATH': str(root/'.phase1/tools/bin')+':/usr/bin:/bin:/usr/sbin:/sbin',
       'HOME': str(root/'.phase1/home'), 'TMPDIR': str(root/'.phase1/tmp'),
       'XDG_CONFIG_HOME': str(root/'.phase1/home/config'), 'XDG_CACHE_HOME': str(root/'.phase1/home/cache'),
       'XDG_DATA_HOME': str(root/'.phase1/home/data'), 'CI':'1', 'LANG':'en_US.UTF-8',
       'npm_config_cache': str(root/'.phase1/home/npm-cache'), 'npm_config_ignore_scripts':'true',
       'PNPM_HOME': str(root/'.phase1/home/pnpm'), 'GIT_CONFIG_NOSYSTEM':'1',
       'GIT_TERMINAL_PROMPT':'0', 'PLAYWRIGHT_BROWSERS_PATH':str(root/'.phase1/browsers'),
       'PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD':'1', 'ELECTRON_SKIP_BINARY_DOWNLOAD':'1',
       'DSH_HOME':str(root/'.phase1/dsh-home'), 'NO_COLOR':'1'}
if clean:
    env['DSH_HOME']=str(root/'.phase1/clean-dsh-home')
pathlib.Path(env['TMPDIR']).mkdir(exist_ok=True)
start = time.time()
with pathlib.Path(str(base)+'.log').open('w') as output:
    try:
        result = subprocess.run(cmd, cwd=root/cwd, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=1200)
        code = result.returncode
    except subprocess.TimeoutExpired:
        output.write('\nCOMMAND_TIMEOUT_1200S\n'); code=124
record={'command':cmd,'cwd':cwd,'started_at':stamp,'ended_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'exit_code':code,'elapsed_s':round(time.time()-start,3),'environment_keys':sorted(env),
        'dsh_home':env['DSH_HOME'],'test_mode':'DEVELOPMENT_COMMAND','log':str(pathlib.Path(str(base)+'.log').relative_to(root))}
pathlib.Path(str(base)+'.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
sys.exit(code)
