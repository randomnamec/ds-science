import datetime,json,pathlib,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[2]
LAYOUT=json.loads((ROOT/'.phase4/layout.json').read_text());AREA=pathlib.Path(LAYOUT['area']);PREFIX=pathlib.Path(LAYOUT['prefix'])
def environment():
 return {'PATH':str(AREA/'bin')+':/usr/bin:/bin:/usr/sbin:/sbin','HOME':str(AREA/'home'),'TMPDIR':str(AREA/'tmp'),'DSH_HOME':str(AREA/'dsh-home'),'XDG_CONFIG_HOME':str(AREA/'home/config'),'XDG_CACHE_HOME':str(AREA/'home/cache'),'XDG_DATA_HOME':str(AREA/'home/data'),'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1','R_ENVIRON_USER':'/dev/null','R_PROFILE_USER':'/dev/null','R_LIBS_USER':str(PREFIX/'lib/R/library'),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','TZ':'UTC','LANG':'en_US.UTF-8','CI':'1','NO_COLOR':'1','npm_config_ignore_scripts':'true','npm_config_cache':str(AREA/'home/npm'),'npm_config_offline':'true','PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD':'1','GIT_CONFIG_NOSYSTEM':'1'}
def run(label,cmd,cwd=None,timeout=300):
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');stem=ROOT/'audit/phase4'/(stamp+'-'+label);start=time.monotonic()
 log=pathlib.Path(str(stem)+'.log');meta=pathlib.Path(str(stem)+'.json')
 with log.open('w') as f:
  try:p=subprocess.run(cmd,cwd=cwd or AREA/'unrelated',env=environment(),stdout=f,stderr=subprocess.STDOUT,timeout=timeout);code=p.returncode
  except subprocess.TimeoutExpired:code=124
 rec={'command':cmd,'cwd':str(cwd or AREA/'unrelated'),'environment_keys':sorted(environment()),'exit_code':code,'elapsed_s':time.monotonic()-start,'log':str(log.relative_to(ROOT))};meta.write_text(json.dumps(rec,indent=2)+'\n');print(json.dumps(rec),flush=True);return code
if __name__=='__main__':sys.exit(run(sys.argv[1],sys.argv[2:]))
