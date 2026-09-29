"""Reproduce the ancestor-manifest EPERM in a fresh home, then grant only the declared manifest."""
import pathlib,json,subprocess,time,urllib.request,re,os
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'scripts/phase2'));from record import ROOT as R,AREA as A,environment
home=R/'.phase2/resolution-home';home.mkdir(exist_ok=True);env=environment();env['DSH_HOME']=str(home);cli=A/'host/cli/lib/bin.js';node=json.loads((R/'.phase2/layout.json').read_text())['node']
for package in [R/'dist/dsh-lab-science-0.1.0-phase1.2.tgz',R/'audit/phase2/phase2-test-driver-0.0.2.tgz']:
 result=subprocess.run([node,str(cli),'plugin','--profile','science','add',str(package)],env=env,cwd=R,capture_output=True,text=True,timeout=60);assert result.returncode==0,result.stderr
p=home/'profiles/science/package.json';m=json.loads(p.read_text());m['dsh']['profile']['bundles'].insert(1,'@deepseek-ai/dsh-web-app');p.write_text(json.dumps(m,indent=2)+'\n')
patch=json.loads((A/'dsh-home/profiles/science/cordis.patch.yml').read_text());(home/'profiles/science/cordis.patch.yml').write_text(json.dumps(patch))
env.update({'PHASE2_PROJECT_A':str(A/'projects/A'),'PHASE2_PROJECT_B':str(A/'projects/B'),'PHASE2_REQUEST_LOG':str(A/'evidence/resolution-requests.jsonl'),'PHASE2_EVENT_LOG':str(A/'evidence/resolution-events.jsonl')})
base=(A/'host.sb').read_text();base='\n'.join(line for line in base.splitlines() if str(R/'package.json') not in line);base=base.replace('18981','18983')+'\n(allow file-read-data (subpath '+json.dumps(str(R/'.phase2'))+'))\n(allow file-write* (subpath '+json.dumps(str(R/'.phase2'))+'))\n'
results=[];stamp=str(time.time_ns())
for mode in ['manifest-denied','manifest-declared']:
 policy=base+('\n(allow file-read-data (literal '+json.dumps(str(R/'package.json'))+'))\n' if mode.endswith('declared') else '')
 sb=R/'.phase2'/('resolution-'+mode+'.sb');sb.write_text(policy);log=R/'audit/phase2/logs'/('resolution-'+stamp+'-'+mode+'.log')
 with log.open('w') as f:
  proc=subprocess.Popen(['/usr/bin/sandbox-exec','-f',str(sb),node,str(cli),'--profile','science','--host','127.0.0.1','--port','18983','--no-open'],env=env,cwd=R,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  # Drain in a background thread to retain original diagnostics without recording launch token.
  import threading
  def drain():
   for line in proc.stdout:f.write(re.sub(r'(?i)([?&]token=)[^\s&#]+',r'\1[REDACTED]',line));f.flush()
  t=threading.Thread(target=drain);t.start();ready=False
  for _ in range(50):
   try:
    req=urllib.request.Request('http://127.0.0.1:18983/phase2-control',data=b'{"op":"snapshot"}',headers={'x-phase2-test':'synthetic-local-only'});snapshot=json.load(urllib.request.urlopen(req,timeout=.3));ready=snapshot.get('ready') and snapshot.get('scienceServicePresent');break
   except Exception:time.sleep(.1)
  proc.terminate();proc.wait(timeout=15);t.join(timeout=2)
 text=log.read_text();results.append({'mode':mode,'ready':bool(ready),'exit_code':proc.returncode,'module_not_found_count':text.count('ERR_MODULE_NOT_FOUND'),'failed_imports':text.count('failed to import'),'log':str(log.relative_to(R)),'root_manifest_retained':(R/'package.json').is_file()})
assert not results[0]['ready'] and results[0]['failed_imports']==139,results
assert results[1]['ready'],results
(R/'audit/phase2/module-resolution-runtime.json').write_text(json.dumps({'status':'PASS','mode':'REAL_PINNED_HOST_BOUNDED_POLICY_AB','results':results},indent=2)+'\n');print(json.dumps(results,indent=2))
