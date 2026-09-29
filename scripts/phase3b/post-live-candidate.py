"""Install an offline candidate only in the owned Phase4 test profile; keep Phase3B .14 frozen."""
import importlib.util,json,pathlib,shutil,sys,tarfile,hashlib,subprocess
R=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'scripts/phase4'))
from record import AREA as A,LAYOUT as L,environment,run
spec=importlib.util.spec_from_file_location('phase4_pack',R/'scripts/phase4/pack-install.py')
pack=importlib.util.module_from_spec(spec);spec.loader.exec_module(pack)
D=R/'audit/phase3b/continuations/20260927T151458Z-repair/post-live'/'clean-package16'
assert not (A/'model.sock').exists() and not (A/'broker.sock').exists()
if len(sys.argv)>1 and sys.argv[1]=='restore':
 paths=[A/'releases/dsh-lab-science-0.3.1-phase3b.14.tgz',A/'releases/dsh-lab-science-domains-0.4.0-alpha.3.tgz',A/'releases/phase3-test-driver-0.4.0-test.2.tgz']
 assert all(p.is_file() for p in paths)
 assert run('post-live-restore-profile',[L['node'],str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',*[str(p) for p in paths]])==0
 print('RESTORED inactive original .14 and test driver .2; candidate evidence retained')
 sys.exit()
archive,manifest=pack.pack(R/'packages/dsh-lab-science',R/'dist')
driver,_=pack.pack(R/'tests/phase4/driver',A/'releases')
shutil.copyfile(archive,A/'releases'/archive.name)
if '--verify' not in sys.argv:assert run('post-live-native-install',[L['node'],str(A/'host/cli/lib/bin.js'),'plugin','--profile','science','add',str(A/'releases'/archive.name),str(driver)])==0
installed=(A/'dsh-home/profiles/science/node_modules/dsh-lab-science').resolve()
for rel,sha in manifest['members'].items():assert hashlib.sha256((installed/rel).read_bytes()).hexdigest()==sha
probe="""import assert from 'node:assert/strict';
const m=await import(process.argv[1]);const callbacks=new Map();
m.apply({tools:{register:definition=>callbacks.set(definition.name,definition.execute)},scienceExecutor:{call:async()=>{throw Error('INTERNAL /private/should-not-leak') }}});
await assert.rejects(()=>callbacks.get('science_environment')({},{}),e=>e.message==='SCIENCE_EXECUTOR_ERROR'&&e.code==='SCIENCE_EXECUTOR_ERROR');
console.log('PASS unknown internal error sanitized in installed candidate');"""
assert run('post-live-safe-unknown-error',[L['node'],'--input-type=module','-e',probe,(installed/'src/scientific-tools.mjs').as_uri()])==0
manifest.update(installed=str(installed),status='PASS_SOURCE_ARCHIVE_INSTALLED_EQUAL',member_count=len(manifest['members']),official_retest='NOT_RUN',test_profile='isolated Phase4, restored after testing')
(D/'candidate-package.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('CANDIDATE installed',manifest['sha256'])
