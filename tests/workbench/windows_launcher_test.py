import importlib.util
import json
import os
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
            for command in ([os.environ['ComSpec'],'/d','/c',str(Path(paths['command']))],
                            ['powershell.exe','-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',str(out/'open_shiny_studio.ps1')]):
                subprocess.run(command,check=True,capture_output=True,timeout=20)
                self.assertEqual(json.loads(capture.with_suffix('.json').read_text()),['--open-now','--skill','plot-volcano','--template',state['template_id'],'--port','8780'])

    def test_cli_doctor_and_skills(self):
        cli=ROOT/'packages/dsh-science-workbench/bin/science.mjs'
        result=subprocess.run(['node',str(cli),'doctor'],capture_output=True,text=True,encoding='utf-8',timeout=60)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['python']['status'],'PROBE_PASS')
        result=subprocess.run(['node',str(cli),'skills','verify'],capture_output=True,text=True,encoding='utf-8',timeout=60)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__': unittest.main(verbosity=2)
