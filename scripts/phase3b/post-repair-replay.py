"""Restart only the isolated, model-disabled host for browser/history replay."""
import subprocess,sys,pathlib,json
from record import ROOT as R,AREA as A,environment
out=pathlib.Path(sys.argv[1]).resolve();assert out.is_relative_to(R/'audit/phase3b');L=json.loads((R/'.phase3b/layout.json').read_text());assert not (A/'model.sock').exists()
subprocess.run(['/usr/bin/python3',str(R/'scripts/phase3b/configure-profile.py')],env=environment(),check=True,stdout=subprocess.DEVNULL)
with (out/'replay-host.log').open('w') as f:
 p=subprocess.Popen(['/usr/bin/python3',str(R/'scripts/phase3b/host.py'),'start','repair-readonly-replay',str(A/'unrelated')],env=environment(),stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
 try:code=subprocess.call([L['node'],str(R/'tests/phase3b/repair-browser-replay.mjs'),str(out)],env=environment(),cwd=R,stdout=f,stderr=subprocess.STDOUT)
 finally:
  p.terminate()
  try:p.wait(timeout=20)
  except subprocess.TimeoutExpired:p.kill();p.wait()
print('Read-only restart replay exit:',code);sys.exit(code)
