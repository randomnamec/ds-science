"""Audited native CLI lifecycle for an explicitly selected isolated profile."""
import datetime,json,pathlib,subprocess,sys
from record import ROOT as R,AREA as A,environment
target=sys.argv[1];assert target in ['main','second'];base=A if target=='main' else A/'second';env=environment();env.update(HOME=str(base/'home'),TMPDIR=str(base/'tmp'),DSH_HOME=str(base/'dsh-home'))
node=json.loads((R/'.phase3b/layout.json').read_text())['node'];command=[node,str(A/'host/cli/lib/bin.js'),'plugin','--profile','science',*sys.argv[2:]]
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');stem=R/'audit/phase3b/logs'/(stamp+'-'+target+'-native-'+sys.argv[2]);log=pathlib.Path(str(stem)+'.log')
with log.open('w') as f:p=subprocess.run(command,cwd=base/'unrelated',env=env,stdout=f,stderr=subprocess.STDOUT,timeout=120)
pathlib.Path(str(stem)+'.json').write_text(json.dumps({'command':command,'cwd':str(base/'unrelated'),'DSH_HOME':str(base/'dsh-home'),'started_at':stamp,'exit_code':p.returncode,'mode':'REAL_NATIVE_CLI','log':str(log.relative_to(R))},indent=2)+'\n');print(log,p.returncode);sys.exit(p.returncode)
