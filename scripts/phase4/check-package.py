import hashlib,importlib.util,json,pathlib,subprocess,sys,tarfile,tempfile
from record import ROOT as R,AREA as A,LAYOUT as L,run
s=importlib.util.spec_from_file_location('pack_install',R/'scripts/phase4/pack-install.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
manifest=json.loads((R/'audit/phase4/package.json').read_text());installed=(A/'dsh-home/profiles/science/node_modules/dsh-lab-science-domains').resolve();source=R/'packages/dsh-lab-science-domains'
with tarfile.open(manifest['path']) as tf:
 for name,sha in manifest['members'].items():
  assert hashlib.sha256(tf.extractfile('package/'+name).read()).hexdigest()==sha
  assert hashlib.sha256((source/name).read_bytes()).hexdigest()==sha
  assert hashlib.sha256((installed/name).read_bytes()).hexdigest()==sha
assert run('installed-import',[L['node'],'--input-type=module','-e',"const m=await import("+json.dumps((installed/'src/tools.mjs').as_uri())+");if(typeof m.apply!=='function'||!m.inject.includes('scienceDomains'))throw Error('entry contract');console.log('PASS installed addon tools apply/inject');"] )==0
with tempfile.TemporaryDirectory(dir=A/'tmp',prefix='package-rejection-') as temp:
 p=pathlib.Path(temp);(p/'src').mkdir();(p/'out').mkdir()
 (p/'package.json').write_text(json.dumps({'name':'negative-syntax','version':'0','files':['src']}))
 with tarfile.open(R/'dist/dsh-lab-science-domains-0.4.0-alpha.1.tgz') as tf:(p/'src/tools.mjs').write_bytes(tf.extractfile('package/src/tools.mjs').read())
 try:m.pack(p,p/'out');raise AssertionError('bad source unexpectedly packaged')
 except subprocess.CalledProcessError:pass
 assert list((p/'out').iterdir())==[]
record={'status':'PASS','installed':str(installed),'package_sha256':manifest['sha256'],'source_archive_installed_members':len(manifest['members']),'installed_import':'PASS_NEW_NODE_PROCESS','alpha1_syntax_negative':'PASS_NONZERO_NO_ARCHIVE_CREATED','node':L['node']}
(R/'audit/phase4/package-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record))
