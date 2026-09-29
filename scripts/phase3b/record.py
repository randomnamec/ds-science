#!/usr/bin/env python3
"""Audited development commands; no inherited user configuration or secrets."""
import datetime,json,os,pathlib,re,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[2]
AREA=pathlib.Path(json.loads((ROOT/'.phase3b/layout.json').read_text())['area'])
PREFIX=pathlib.Path(json.loads((ROOT/'.phase3b/layout.json').read_text())['prefix'])
def environment():
 return {'PATH':str(AREA/'bin')+':/usr/bin:/bin:/usr/sbin:/sbin','HOME':str(AREA/'home'),'TMPDIR':str(AREA/'tmp'),'XDG_CONFIG_HOME':str(AREA/'home/config'),'XDG_CACHE_HOME':str(AREA/'home/cache'),'XDG_DATA_HOME':str(AREA/'home/data'),'DSH_HOME':str(AREA/'dsh-home'),'MAMBA_ROOT_PREFIX':str(AREA/'mamba'),'JUPYTER_CONFIG_DIR':str(AREA/'jupyter/config'),'JUPYTER_DATA_DIR':str(AREA/'jupyter/data'),'JUPYTER_RUNTIME_DIR':str(AREA/'jupyter/runtime'),'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1','R_ENVIRON_USER':'/dev/null','R_PROFILE_USER':'/dev/null','R_LIBS_USER':str(PREFIX/'lib/R/library'),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','TZ':'UTC','LANG':'en_US.UTF-8','CI':'1','NO_COLOR':'1','npm_config_ignore_scripts':'true','npm_config_cache':str(AREA/'home/npm'),'PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD':'1','ELECTRON_SKIP_BINARY_DOWNLOAD':'1','GIT_CONFIG_NOSYSTEM':'1','GIT_TERMINAL_PROMPT':'0'}
def run(label,cwd,cmd,timeout=1800):
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');base=ROOT/'audit/phase3b/logs'/(stamp+'-'+label);env=environment();start=time.monotonic()
 with pathlib.Path(str(base)+'.log').open('w') as f:
  try:p=subprocess.run(cmd,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout);code=p.returncode
  except subprocess.TimeoutExpired:code=124;f.write('\nDEVELOPMENT_COMMAND_TIMEOUT\n')
 record={'command':cmd,'cwd':str(cwd),'started_at':stamp,'elapsed_s':time.monotonic()-start,'exit_code':code,'environment_keys':sorted(env),'mode':'DEVELOPMENT_COMMAND','log':str(pathlib.Path(str(base)+'.log').relative_to(ROOT))}
 pathlib.Path(str(base)+'.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True);return code
if __name__=='__main__':sys.exit(run(sys.argv[1],sys.argv[2],sys.argv[3:]))
