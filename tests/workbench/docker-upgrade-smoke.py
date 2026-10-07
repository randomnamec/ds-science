"""Real tiny Docker/Nextflow cache test with labelled, simulated terminal user choices."""
import json, os, pty, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'packages/dsh-science-workbench/skills/science-nfcore/scripts'
sys.path.insert(0,str(HERE));import docker_runtime as d
AUDIT=ROOT/'audit/upgrade-0.10.0-dev.1/docker';AUDIT.mkdir(parents=True,exist_ok=True)
PROJECT=Path('/home/crafy/media/sdb/dsh/runtime/science-upgrade-docker-0.10.0-dev.1');PROJECT.mkdir(parents=True,exist_ok=True)
args=d.parser().parse_args(['run','--project',str(PROJECT),'--image','science-nfcore-runtime:0.8.0','--','versions','--pipeline','science/engineering-smoke','--revision','1.0.0','--out',str(PROJECT/'check.json')])
prefix,daemon=d.daemon();runtime,_=d.runtime_for(args,prefix,daemon,args.helper_args[1:]);
command=d.container_command(prefix,runtime,'science-version-smoke-check',['versions','--pipeline','science/engineering-smoke','--revision','1.0.0','--out',str(PROJECT/'check.json')])
probe=subprocess.run(command,capture_output=True,text=True,timeout=120);(AUDIT/'preflight.log').write_text(probe.stdout+'\n'+probe.stderr);assert probe.returncode==0,probe.stderr
receipt=json.loads((PROJECT/'check.json').read_text());assert receipt['environment']['container']['imageId']==runtime['imageId'];assert receipt['environment']['software'][-1]['currentVersion']!=sys.version.split()[0]
# This is a test-owned pseudo-terminal, not a production user decision.
master,slave=pty.openpty();child=subprocess.Popen([sys.executable,str(HERE/'nfcore.py'),'choose-versions','--receipt',str(PROJECT/'check.json'),'--out',str(PROJECT/'choice.json')],stdin=slave,stdout=slave,stderr=slave);os.close(slave);os.write(master,('keep\n'*len(receipt['software'])).encode());console=b'';deadline=time.time()+30
import select
while child.poll() is None and time.time()<deadline:
 if select.select([master],[],[],.2)[0]:
  try:console+=os.read(master,65536)
  except OSError:break
assert child.wait(timeout=10)==0;os.close(master);(AUDIT/'simulated-choice.log').write_bytes(console)
smoke=subprocess.run([sys.executable,str(HERE/'nfcore.py'),'docker','smoke','--project',str(PROJECT),'--image',runtime['imageId'],'--version-receipt',str(PROJECT/'choice.json'),'--execute'],capture_output=True,text=True,timeout=300);(AUDIT/'smoke.log').write_text(smoke.stdout+'\n'+smoke.stderr);assert smoke.returncode==0,smoke.stdout[-2000:]+'\n'+smoke.stderr[-2000:]
result=json.loads(smoke.stdout);assert result['status']=='REAL_DOCKER_SMOKE_PASS';(AUDIT/'report.json').write_text(json.dumps({'status':'PASS','scope':'LIVE_DOCKER_NEXTFLOW_TINY_MOUNT_AND_RESUME; NOT_FASTQ_OR_BIOLOGICAL_ANALYSIS','versionChoice':'SIMULATED_TEST_OWNED_TERMINAL_EVENT','containerImage':runtime['imageId'],'observed':receipt['environment'],'result':result},indent=2));print('PASS real Docker version gate and tiny Nextflow resume')
