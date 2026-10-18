"""Live native integration tests. Must run on Windows; no mocked kernel APIs."""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid

WORKERS = Path(__file__).resolve().parents[2]/'packages/dsh-science-workbench/workers/compute'
sys.path.insert(0, str(WORKERS))
if os.name == 'nt':
    import runner_windows as runner
    import win32_job as win
    core = runner.core


@unittest.skipUnless(os.name=='nt', 'requires real Windows AppContainer/Job Objects')
class WindowsCompute(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='science 中文 space ')
        self.root = Path(self.temp.name).resolve()
        win.private_directory(self.root)
        (self.root/'runner').mkdir()
        self.key = os.urandom(32)
        (self.root/'permit.key').write_bytes(self.key)
        r = shutil.which('Rscript')
        r_home = subprocess.check_output([r,'--vanilla','-e','cat(normalizePath(R.home(),winslash="/"))'],text=True).strip() if r else None
        self.policy = {'type':'local','backend_id':'compute-backend-local','state_root':str(self.root/'runner'),
                       'key_path':str(self.root/'permit.key'),'executables':[str(Path(sys.executable).resolve())]+([str(Path(r).resolve())] if r else []),
                       'runtime_roots':list(set([sys.prefix,sys.base_prefix]+([r_home] if r else []))), 'revoked_grants':[]}
        self.policy_path = self.root/'policy.json'
        core.atomic_json(self.policy_path,self.policy)
        self.jobs = []

    def tearDown(self):
        for job in self.jobs:
            try: self.rpc({'action':'cancel',**job})
            except Exception: pass
        self.temp.cleanup()

    def rpc(self, request):
        result = subprocess.run([sys.executable, str(WORKERS/'runner_windows.py'),'--policy',str(self.policy_path)],
                                input=json.dumps(request),text=True,encoding='utf-8',capture_output=True,timeout=90)
        response = json.loads(result.stdout)
        self.assertNotIn('error',response, (response,result.stderr))
        return response

    def launch(self, code, seconds=30, language='python', outputs=None):
        executable = self.policy['executables'][0 if language=='python' else 1]
        measured = core.environment_probe(self.policy,language,[],executable)
        if language == 'r':
            self.assertIsInstance(measured['libraryPaths'], list)
            self.assertTrue(all(Path(p).is_dir() for p in measured['libraryPaths']))
        job_id = 'compute-job-'+str(uuid.uuid4())
        outputs = outputs or ['result.json']
        spec = {'runner_version':'compute-runner/3','project':'windows-test','session':'windows',
                'job_kind':'analysis','runtime_mode':'unbounded' if seconds is None else 'bounded','wall_time_seconds':seconds,
                'language':language,'code':code,'code_hash':core.digest(code.encode()),'inputs':[],
                'output_paths':outputs,'health_interval_seconds':1,'resources':{'cpus':1,'memory_mb':512,'gpus':0,'disk_mb':16},
                'environment':{'executable':executable,'executable_hash':core.digest(Path(executable).read_bytes()),'locked':measured}}
        permit = {'job_id':job_id,'backend_id':self.policy['backend_id'],'project':'windows-test','grant_id':'grant-windows',
                  'spec_hash':core.digest(core.canonical(spec)),'admit_until':time.time()+120,'resources':spec['resources'],
                  'output_paths':outputs,'data_labels':['SYNTHETIC'],'unbounded_analysis':True}
        permit['signature'] = hmac.new(self.key,core.canonical(permit),hashlib.sha256).hexdigest()
        submitted = self.rpc({'action':'submit','spec':spec,'permit':permit})
        job = {'id':job_id,'remote_id':submitted['remote_id'],'spec_hash':permit['spec_hash']}
        self.jobs.append(job)
        return job

    def wait(self,job):
        deadline = time.monotonic()+75
        while time.monotonic()<deadline:
            log = Path(self.policy['state_root'])/job['id']/'supervisor.log'
            if log.exists() and '"error":' in log.read_text(encoding='utf-8',errors='replace'):
                self.fail(log.read_text(encoding='utf-8',errors='replace'))
            status = self.rpc({'action':'status','jobs':[job]})['jobs'][job['id']]
            if status.get('termination_confirmed'):
                if status['status']=='FAILED':
                    details = Path(self.policy['state_root'])/job['id']/'stderr.log'
                    self.fail('Native task failed: '+details.read_text(encoding='utf-8',errors='replace'))
                return status
            time.sleep(.25)
        log = Path(self.policy['state_root'])/job['id']/'supervisor.log'
        self.fail('Job did not finish: '+log.read_text(errors='replace'))

    def test_01_probe_isolation(self):
        response = self.rpc({'action':'probe'})
        self.assertEqual(response['capabilities']['self_test'],'PRIVATE_FILE_DENIED_NETWORK_DENIED_OUTPUT_WRITTEN')

    def test_02_python_hashes_environment_and_results(self):
        os.environ['SCIENCE_TEST_SECRET']='must-not-be-inherited'
        job = self.launch('import os,json,pathlib\nassert "SCIENCE_TEST_SECRET" not in os.environ\npathlib.Path("result.json").write_text(json.dumps({"value":42,"inputs":os.environ["SCIENCE_INPUTS"]}))')
        self.assertEqual(self.wait(job)['status'],'COMPLETED')
        output = self.rpc({'action':'collect',**job})['artifacts'][0]
        data = base64.b64decode(output['base64'])
        self.assertEqual(core.digest(data),output['sha256'])
        self.assertEqual(json.loads(data)['value'],42)
        self.assertIn('中文 space',json.loads(data)['inputs'])

    def test_03_timeout_kills_detached_child(self):
        job = self.launch('import subprocess,sys,time,pathlib\nchild=subprocess.Popen([sys.executable,"-c","import time;time.sleep(120)"],creationflags=0x8)\npathlib.Path("child.pid").write_text(str(child.pid))\ntime.sleep(120)',seconds=3)
        self.assertEqual(self.wait(job)['status'],'TIMEOUT')
        pid = int((Path(self.policy['state_root'])/job['id']/'work/outputs/child.pid').read_text())
        process = win.bind(win.K,'OpenProcess',[win.W.DWORD,win.W.BOOL,win.W.DWORD],win.W.HANDLE)(0x1000,False,pid)
        if process:
            try:self.assertIsNotNone(win.process_result(process),'detached child is still running')
            finally:win.close(process)

    def test_04_unbounded_cancel_and_revocation(self):
        job = self.launch('import time\ntime.sleep(120)',seconds=None)
        time.sleep(3)
        self.assertEqual(self.rpc({'action':'cancel',**job})['status'],'CANCELLED')
        job = self.launch('import time\ntime.sleep(120)',seconds=None)
        time.sleep(3)
        revocation = {'backend_id':self.policy['backend_id'],'project':'windows-test','grant_id':'grant-windows','action':'REVOKE','nonce':'test-revoke'}
        revocation['signature']=hmac.new(self.key,core.canonical(revocation),hashlib.sha256).hexdigest()
        self.rpc({'action':'revoke','revocation':revocation})
        self.assertEqual(self.wait(job)['status'],'CANCELLED')

    def test_05_r_native(self):
        self.assertGreater(len(self.policy['executables']),1,'Rscript must be installed for native Windows acceptance')
        for directory in self.policy['runtime_roots']:
            print('RUNTIME_ACL',directory,subprocess.check_output(['icacls.exe',directory]).decode('utf-8',errors='replace'),flush=True)
        r_home = subprocess.check_output([self.policy['executables'][1],'--vanilla','-e','cat(R.home())'],text=True).strip()
        diagnostic = '''import os,json,pathlib,ctypes
k=ctypes.WinDLL('kernel32',use_last_error=True)
k.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_void_p]
k.CreateFileW.restype=ctypes.c_void_p
k.GetFinalPathNameByHandleW.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_ulong,ctypes.c_ulong]
k.GetLongPathNameW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p,ctypes.c_ulong]
k.CloseHandle.argtypes=[ctypes.c_void_p]
report={}
for p in PATHS:
 row={}
 for name,fn in [('list',lambda:len(os.listdir(p))),('realpath',lambda:os.path.realpath(p,strict=True))]:
  try:row[name]=fn()
  except OSError as e:row[name]=str(e)
 buf=ctypes.create_unicode_buffer(4096)
 n=k.GetLongPathNameW(p,buf,4096);row['long']=[n,buf.value,ctypes.get_last_error()]
 h=k.CreateFileW(p,0,7,None,3,0x02000002,None);row['handle']=[h,ctypes.get_last_error()]
 if h not in (None,ctypes.c_void_p(-1).value):
  for flags in (0,8):
   n=k.GetFinalPathNameByHandleW(h,buf,4096,flags);row['final'+str(flags)]=[n,buf.value,ctypes.get_last_error()]
  k.CloseHandle(h)
 report[p]=row
pathlib.Path('result.json').write_text(json.dumps(report))
'''.replace('PATHS',repr([r_home,str(Path(r_home)/'library'),str(Path(r_home)/'library/compiler')]))
        probe = self.launch(diagnostic)
        self.wait(probe)
        print('R_DIRECTORY_DIAGNOSTIC',base64.b64decode(self.rpc({'action':'collect',**probe})['artifacts'][0]['base64']).decode(),flush=True)
        job = self.launch('png("figure.png"); plot(1:5,(1:5)^2); dev.off(); writeLines("{\\"value\\":42}","result.json"); writeLines(normalizePath(tempdir(),winslash="/"),"temp.txt")',language='r',outputs=['result.json','figure.png','temp.txt'])
        self.assertEqual(self.wait(job)['status'],'COMPLETED')
        output = self.rpc({'action':'collect',**job})['artifacts'][0]
        self.assertEqual(json.loads(base64.b64decode(output['base64']))['value'],42)
        figure = self.rpc({'action':'collect',**job})['artifacts'][1]
        self.assertEqual(base64.b64decode(figure['base64'])[:8], b'\x89PNG\r\n\x1a\n')
        scratch = self.rpc({'action':'collect',**job})['artifacts'][2]
        temporary = base64.b64decode(scratch['base64']).decode('utf-8').strip()
        self.assertNotIn(' ',temporary)
        self.assertFalse(Path(temporary).parent.exists(),'R scratch folder was not removed')

    def test_06_memory_and_affinity_limits(self):
        job = self.launch('import ctypes,json,pathlib\nk=ctypes.WinDLL("kernel32",use_last_error=True)\nk.GetCurrentProcess.restype=ctypes.c_void_p\nk.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]\nk.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]\nk.SetProcessAffinityMask(k.GetCurrentProcess(),3)\na,b=ctypes.c_size_t(),ctypes.c_size_t()\nassert k.GetProcessAffinityMask(k.GetCurrentProcess(),ctypes.byref(a),ctypes.byref(b))\nassert a.value.bit_count()==1,("affinity widened",a.value)\ntry:\n allocation=bytearray(800*1024*1024)\n raise AssertionError("memory limit bypassed")\nexcept MemoryError: pass\npathlib.Path("result.json").write_text("{}")')
        self.assertEqual(self.wait(job)['status'],'COMPLETED')


if __name__=='__main__':
    unittest.main(verbosity=2)
