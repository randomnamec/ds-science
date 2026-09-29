"""Correct the test adapter to the pinned SessionPageRequest contract. Product bytes unchanged."""
import json,tarfile,pathlib,shutil
from record import ROOT as R,AREA as A,run
p=A/'test-driver/index.mjs';s=p.read_text().replace("ctx.sessionController.page({ sessionId: input.sessionId }, new AbortController().signal)","ctx.sessionController.page({ address: { kind: 'session', sessionId: input.sessionId }, throughSeq: input.throughSeq, maxMessages: 500 }, new AbortController().signal)");p.write_text(s)
out=R/'tests/phase3b/driver';out.mkdir(exist_ok=True)
for name in ['index.mjs','privacy-probes.mjs']:shutil.copyfile(A/'test-driver'/name,out/name)
p=A/'test-driver/package.json';m=json.loads(p.read_text());m['version']='0.3.1-phase3b.2-testdriver.1';p.write_text(json.dumps(m,indent=2)+'\n')
archive=A/'releases'/('phase3-test-driver-'+m['version']+'.tgz')
with tarfile.open(archive,'w:gz') as t:
 for f in (A/'test-driver').iterdir():t.add(f,arcname='package/'+f.name)
shutil.copyfile(archive,R/'audit/phase3b'/archive.name)
node=json.loads((R/'.phase3b/layout.json').read_text())['node'];raise SystemExit(run('native-driver-page-contract-fix',A/'unrelated',[node,str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',str(archive)]))
