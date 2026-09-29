"""Repeat owned host/worker crash recovery on the final package; stop all owned instances afterward."""
import datetime,json,pathlib,shutil,subprocess,sys,time,urllib.request
from record import ROOT as R,AREA as A,environment,run
node=json.loads((R/'.phase2/layout.json').read_text())['node'];stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ');proc=None;handle=None
for p in (R/'audit/phase2').glob('recovery-*.json'):shutil.copyfile(p,R/'audit/phase2/history'/(stamp+'-pre-final-'+p.name))
def start(label):
 global proc,handle
 handle=(R/'audit/phase2/logs'/(stamp+'-cycle-'+label+'.log')).open('w');proc=subprocess.Popen([sys.executable,str(R/'scripts/phase2/host.py'),'start','release14-cycle-'+label,str(A/'unrelated')],cwd=R,env=environment(),stdout=handle,stderr=subprocess.STDOUT)
 deadline=time.monotonic()+30
 while time.monotonic()<deadline:
  try:
   req=urllib.request.Request('http://127.0.0.1:18981/phase2-control',data=b'{"op":"snapshot"}',headers={'x-phase2-test':'synthetic-local-only'})
   if json.load(urllib.request.urlopen(req,timeout=1)).get('scienceServicePresent'):return
  except OSError:pass
  time.sleep(.1)
 raise RuntimeError('Native host did not become ready')
def stop():
 global proc,handle
 subprocess.run([sys.executable,str(R/'scripts/phase2/host.py'),'stop'],check=True,cwd=R,env=environment())
 if proc:proc.wait(timeout=30)
 if handle:handle.close()
 proc=None;handle=None
def test(mode):
 if run('release14-final-recovery-'+mode,R,[node,str(R/'tests/phase2/recovery.mjs'),mode]):raise RuntimeError(mode)
try:
 start('before-host');test('prepare-host');proc.wait(timeout=30);handle.close();proc=None
 start('after-host');test('verify-host');test('prepare-worker');stop()
 start('after-worker');test('verify-worker');stop()
finally:
 if proc:stop()
print('PASS final host and worker recovery; owned instances stopped')
