"""Real cross-process SVG comparisons for persistent and managed entry points."""
import hashlib
import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import time
import unittest

WORKERS = Path(__file__).resolve().parents[2] / 'packages/dsh-science-workbench/workers'
CODE = '''import json, sys
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
ax.plot([0, 1, 2], [1, 3, 2], marker='o')
ax.set_title('RNA-seq counts')
fig.savefig('figure.svg')
fig.savefig('figure.png')
plt.close(fig)
open('summary.json', 'w').write(json.dumps({'counts':[1,3,2]}))
'''


class PythonDefaultsTests(unittest.TestCase):
    def environment(self, root):
        env = {**os.environ, 'MPLCONFIGDIR':str(root/'mpl'), 'PYTHONDONTWRITEBYTECODE':'1'}
        env.pop('SOURCE_DATE_EPOCH', None)
        env.pop('MPLBACKEND', None)
        return env

    def test_without_optional_matplotlib_preserves_script_argv(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root/'analysis.py'
            script.write_text('import sys,os,json\nprint(json.dumps([sys.argv,os.environ["MPLBACKEND"],os.environ["SOURCE_DATE_EPOCH"]]))')
            result = subprocess.run([sys.executable,'-S','-B',str(WORKERS/'python_defaults.py'),str(script),'request.json'], cwd=root,env=self.environment(root),capture_output=True,text=True,check=True)
            self.assertEqual(json.loads(result.stdout), [[str(script),'request.json'],'Agg','0'])

    @unittest.skipUnless(importlib.util.find_spec('matplotlib'), 'requires optional matplotlib for real SVG comparison')
    def test_svg_png_json_are_identical_across_both_entrypoints_and_processes(self):
        with tempfile.TemporaryDirectory() as directory:
            hashes = []
            for index, entry in enumerate(['persistent','managed','persistent']):
                root = Path(directory)/str(index)
                root.mkdir()
                if entry == 'persistent':
                    result = subprocess.run([sys.executable,'-B',str(WORKERS/'python.py')],input=json.dumps({'id':'owned','code':CODE})+'\n',cwd=root,env=self.environment(root),capture_output=True,text=True,check=True)
                    record = json.loads(result.stdout)
                    self.assertTrue(record['ok'], record.get('error'))
                else:
                    script = root/'analysis.py'
                    script.write_text(CODE)
                    subprocess.run([sys.executable,'-B',str(WORKERS/'python_defaults.py'),str(script)],cwd=root,env=self.environment(root),capture_output=True,text=True,check=True)
                hashes.append({name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ['figure.svg','figure.png','summary.json']})
                self.assertIn('1970-01-01', (root/'figure.svg').read_text())
                if index == 0:
                    time.sleep(1.1)  # Ensure an unfixed wall-clock Date would differ.
            self.assertEqual(hashes[0], hashes[1])
            self.assertEqual(hashes[0], hashes[2])
            # Exercise the actual exported-bundle CLI, including its verdict.
            artifacts = [{'id':name,'sha256':hashes[0][name], 'source':{'kind':'workspace','path':name}} for name in hashes[0]]
            bundle = {'format':'science-reproduction-bundle/1', 'cells':[{'code':CODE}],
                      'artifacts':artifacts, 'blobs':[{'sha256':a['sha256'], 'base64':base64.b64encode((Path(directory)/'0'/a['id']).read_bytes()).decode()} for a in artifacts],
                      'run':{'id':'owned-svg-replay','status':'COMPLETED','language':'python','inputs':[], 'outputs':list(hashes[0]), 'declaredOutputs':list(hashes[0])}}
            bundle_path = Path(directory)/'bundle.json'
            bundle_path.write_text(json.dumps(bundle))
            cli = WORKERS.parent/'bin/science.mjs'
            result = subprocess.run([shutil.which('node') or 'node',str(cli),'replay',str(bundle_path),str((Path(directory)/'replayed').resolve()),'--execute','--python',sys.executable],env=self.environment(Path(directory)),capture_output=True,text=True,timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr+result.stdout)
            self.assertEqual(json.loads(result.stdout)['status'], 'PASS_EXACT_OUTPUT_BYTES')


if __name__ == '__main__':
    unittest.main()
