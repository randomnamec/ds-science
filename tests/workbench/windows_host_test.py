"""Install the release and launch its real DSH web profile using Windows wrappers."""
import json
import hashlib
import os
from pathlib import Path
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.name=='nt', 'requires native Windows DSH installation')
class NativeHost(unittest.TestCase):
    def test_install_launch_and_science_tools(self):
        with tempfile.TemporaryDirectory(prefix='science host 中文 ') as temporary:
            area = Path(temporary).resolve()
            build = runpy.run_path(str(ROOT/'scripts/workbench/package.py'))['main']
            build.__globals__['ROOT'] = area
            build()
            # Exercise the repository-root bundle used by GitHub installation,
            # in addition to the product archive checked by the launcher suite.
            root_builder=area/'scripts/workbench/package-root.py'
            root_builder.parent.mkdir(parents=True)
            shutil.copyfile(ROOT/'scripts/workbench/package-root.py',root_builder)
            for name in ('package.json','README.md'): shutil.copyfile(ROOT/name,area/name)
            packed=subprocess.run([sys.executable,str(root_builder)],capture_output=True,text=True,encoding='utf-8',timeout=60)
            self.assertEqual(packed.returncode,0,packed.stdout+packed.stderr)
            package = next((area/'dist').glob('*-root.tgz'))
            # When release archives are committed, require byte-identical
            # native rebuilds before installing that exact root bundle.
            for rebuilt in (area/'dist').glob('*.tgz'):
                published = ROOT/'dist'/rebuilt.name
                if published.exists():
                    self.assertEqual(hashlib.sha256(rebuilt.read_bytes()).hexdigest(),
                                     hashlib.sha256(published.read_bytes()).hexdigest(),rebuilt.name)
            helper = runpy.run_path(str(ROOT/'scripts/workbench/native_host.py'))
            driver = area/'driver.tgz'
            helper['pack'](ROOT/'tests/workbench/driver',driver)
            env = {k:v for k,v in os.environ.items() if not k.startswith(('DEEPSEEK_','OPENAI_','ANTHROPIC_'))}
            env.update({'DSH_HOME':str(area/'dsh-home'),'SCIENCE_TEST_NONCE':'windows-native-owned-fixture',
                        'npm_config_cache':str(area/'npm-cache'),'CI':'1'})
            layout = {'area':str(area),'python':sys.executable,'r':shutil.which('Rscript')}
            (area/'project').mkdir()
            profile=area/'dsh-home/profiles/workbench'
            profile.mkdir(parents=True)
            (profile/'package.json').write_text(json.dumps({'name':'science-windows-test-profile','private':True,
                'dsh':{'profile':{'bundles':['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app']}}}),encoding='utf-8')
            helper['write_profile_config'](layout)
            runtime = Path(os.environ['SCIENCE_TEST_DSH_RUNTIME'])
            cli = runtime/'node_modules/@deepseek-ai/dsh/lib/bin.js'
            installed = subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',
                str(ROOT/'scripts/windows/install-workbench.ps1'),'-Profile','workbench','-Package',str(package),'-Runtime','Native','-NonInteractive'],
                cwd=area,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
            self.assertEqual(installed.returncode,0,installed.stdout+installed.stderr)
            installed = subprocess.run(['node',str(cli),'plugin','--profile','workbench','add',str(driver)],
                cwd=area,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
            self.assertEqual(installed.returncode,0,installed.stdout+installed.stderr)
            with socket.socket() as address:
                address.bind(('127.0.0.1',0)); port=address.getsockname()[1]
            def request(data):
                req = urllib.request.Request(f'http://127.0.0.1:{port}/science-test',
                    data=json.dumps(data).encode('utf-8'),headers={'x-science-test':'owned-isolated-fixture','content-type':'application/json'})
                with urllib.request.urlopen(req,timeout=5) as response:
                    return json.load(response)
            log_path=area/'host.log'
            with log_path.open('wb') as log:
                process=subprocess.Popen(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',
                    str(ROOT/'scripts/windows/start-workbench.ps1'),'-Profile','workbench',
                    '-HostAddress','127.0.0.1','-Port',str(port),'-NoOpen'],
                    cwd=area/'project',env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
                try:
                    deadline=time.monotonic()+90
                    while time.monotonic()<deadline:
                        self.assertIsNone(process.poll(),log_path.read_text(encoding='utf-8',errors='replace'))
                        try:
                            ready=request({'op':'ready'})
                            break
                        except OSError: time.sleep(.5)
                    else: self.fail(log_path.read_text(encoding='utf-8',errors='replace'))
                    self.assertEqual(ready['readinessNonce'],env['SCIENCE_TEST_NONCE'])
                    self.assertEqual([p['id'] for p in ready['providers']],['science-fixture'])
                    session=request({'op':'create','path':str(area/'project')})['sessionId']
                    schemas=request({'op':'schemas','session':session})
                    self.assertTrue(any(s['name']=='science_run' for s in schemas))
                    result=request({'op':'call','session':session,'name':'science_status','args':{}})
                    self.assertFalse(result.get('isError'),result)
                    self.assertIn('workspace-write',json.dumps(result))
                finally:
                    if process.poll() is None:
                        subprocess.run(['taskkill.exe','/PID',str(process.pid),'/T','/F'],capture_output=True)
                        process.wait(timeout=20)


if __name__=='__main__': unittest.main(verbosity=2)
