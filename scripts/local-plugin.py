#!/usr/bin/env python3
"""Package/install/remove ONLY in this project's .phase1 DSH_HOME and science profile."""
import hashlib,json,pathlib,subprocess,sys
r=pathlib.Path(__file__).resolve().parents[1]
op=sys.argv[1] if len(sys.argv)>1 else ''
lock=json.loads((r/'docs/UPSTREAM_LOCK.json').read_text());cli=r/'.phase1/upstream/apps/cli/lib/bin.js'
if hashlib.sha256(cli.read_bytes()).hexdigest()!=lock['cli_sha256']:raise SystemExit('Pinned CLI integrity mismatch')
m=json.loads((r/'packages/dsh-lab-science/package.json').read_text());artifact=r/'dist'/f"{m['name']}-{m['version']}.tgz"
if op=='pack':
 subprocess.run([str(r/'.phase1/tools/bin/node'),str(r/'scripts/build.mjs')],check=True,cwd=r)
 cmd=['pnpm','pack','--pack-destination','../../dist'];cwd='packages/dsh-lab-science'
elif op=='install':
 if not artifact.is_file():raise SystemExit('Run pack first')
 cmd=['node',str(cli),'plugin','--profile','science','add',str(artifact)];cwd='.'
elif op=='uninstall':
 cmd=['node',str(cli),'plugin','--profile','science','remove','dsh-lab-science'];cwd='.'
else:raise SystemExit('Use pack, install or uninstall; never production/global flags')
subprocess.run([sys.executable,str(r/'scripts/record-command.py'),'product-'+op,cwd,*cmd],cwd=r,check=True)
if op=='pack':
 digest=hashlib.sha256(artifact.read_bytes()).hexdigest();(artifact.with_suffix('.tgz.sha256')).write_text(digest+'  '+artifact.name+'\n');print('Packaged',artifact.name,digest)
