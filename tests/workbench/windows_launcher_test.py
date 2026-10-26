import importlib.util
import json
import os
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT/'packages/dsh-science-workbench/skills/science-figure-style/plottie'
sys.path.insert(0,str(STUDIO))
import shiny_launcher as launcher


@unittest.skipUnless(os.name=='nt','requires native Windows launchers')
class LauncherTest(unittest.TestCase):
    def test_reopen_scripts_unicode_spaces_and_literal_arguments(self):
        with tempfile.TemporaryDirectory(prefix='science 图 & space ') as temporary:
            out = Path(temporary)
            state = {'studio_url':'http://127.0.0.1:8780/studio/plot-volcano/', 'hub_url':'http://127.0.0.1:8780/',
                     'studio_port':8780,'skill_id':'plot-volcano','template_id':"literal & ' 中文"}
            paths = launcher.write_reopen_artifacts(out,state)
            self.assertTrue(Path(paths['command']).name.endswith('.cmd'))
            # Exercise both generated launchers through their real interpreters;
            # capture argv at the application boundary without opening a desktop browser.
            capture = out/'capture.py'
            capture.write_text('import json,sys,pathlib\npathlib.Path(__file__).with_suffix(".json").write_text(json.dumps(sys.argv[1:]))',encoding='utf-8')
            state['launcher_script']=str(capture)
            (out/'shiny_studio_entry.json').write_text(json.dumps(state),encoding='utf-8')
            for command in (f'"{os.environ["ComSpec"]}" /d /s /c ""{paths["command"]}""',
                            ['powershell.exe','-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',str(out/'open_shiny_studio.ps1')]):
                result=subprocess.run(command,capture_output=True,timeout=20)
                self.assertEqual(result.returncode,0,result.stderr.decode(errors="replace"))
                self.assertEqual(json.loads(capture.with_suffix('.json').read_text()),['--open-now','--skill','plot-volcano','--template',state['template_id'],'--port','8780'])

    def test_start_and_install_scripts(self):
        with tempfile.TemporaryDirectory(prefix='science launch 中文 ') as temporary:
            folder=Path(temporary)
            # The real cmd/PowerShell wrappers pass only the intended argv.
            fake=folder/'dsh.cmd'
            (folder/'node_modules/@deepseek-ai/dsh/lib').mkdir(parents=True)
            (folder/'node_modules/@deepseek-ai/dsh/lib/bin.js').write_text('console.log("0.2.1-rc.3")')
            fake.write_text('@echo off\necho %* > "%~dp0args.txt"\necho %SCIENCE_WINDOWS_RUNTIME% %SCIENCE_WSL_DISTRIBUTION% %SCIENCE_WSL_USER% > "%~dp0runtime.txt"\nexit /b 0\n')
            env={**os.environ,'PATH':str(folder)+os.pathsep+os.environ['PATH'],'DSH_HOME':str(folder/'dsh-home')}
            start=ROOT/'scripts/windows/start-workbench.cmd'
            subprocess.run([os.environ['ComSpec'],'/d','/c',str(start),'-Profile','science'],env=env,check=True,capture_output=True,timeout=20)
            self.assertEqual((folder/'args.txt').read_text().strip(),'--profile science')
            package=folder/'workbench package.tgz';package.write_bytes(b'test boundary')
            subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'scripts/windows/install-workbench.ps1'),'-Package',str(package),'-Runtime','Native','-NonInteractive'],env=env,check=True,capture_output=True,timeout=20)
            self.assertIn('plugin --profile web add', (folder/'args.txt').read_text())
            self.assertIn('workbench package.tgz', (folder/'args.txt').read_text())
            subprocess.run([os.environ['ComSpec'],'/d','/c',str(start),'-Profile','web'],env=env,check=True,capture_output=True,timeout=20)
            self.assertTrue((folder/'runtime.txt').read_text().startswith('Native '))
            preference=folder/'dsh-home/science-windows/science.json'
            preference.write_text(json.dumps({'runtime':'WSL2','distribution':'Ubuntu-24.04','user':'science'}))
            saved=json.loads((folder/'dsh-home/science-windows/science.json').read_text(encoding='utf-8-sig'))
            self.assertEqual(saved['runtime'],'WSL2')
            subprocess.run([os.environ['ComSpec'],'/d','/c',str(start),'-Profile','science'],env=env,check=True,capture_output=True,timeout=20)
            self.assertEqual((folder/'runtime.txt').read_text().strip(),'WSL2 Ubuntu-24.04 science')
            subprocess.run([os.environ['ComSpec'],'/d','/c',str(start),'-Profile','science','-Runtime','Native'],env=env,check=True,capture_output=True,timeout=20)
            self.assertTrue((folder/'runtime.txt').read_text().startswith('Native '))

    def test_cli_doctor_and_skills(self):
        cli=ROOT/'packages/dsh-science-workbench/bin/science.mjs'
        result=subprocess.run(['node',str(cli),'doctor'],capture_output=True,text=True,encoding='utf-8',timeout=60)
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        self.assertEqual(json.loads(result.stdout)['python']['status'],'PROBE_PASS')
        result=subprocess.run(['node',str(cli),'skills','verify'],capture_output=True,text=True,encoding='utf-8',timeout=60)
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)

    def test_release_archive_on_native_windows(self):
        build = runpy.run_path(str(ROOT/'scripts/workbench/package.py'))['main']
        with tempfile.TemporaryDirectory(prefix='science package 中文 ') as temporary:
            build.__globals__['ROOT'] = Path(temporary)
            build()
            archives = list((Path(temporary)/'dist').glob('*.tgz'))
            self.assertEqual(len(archives),1)
            self.assertGreater(archives[0].stat().st_size,100000)


if __name__=='__main__': unittest.main(verbosity=2)
