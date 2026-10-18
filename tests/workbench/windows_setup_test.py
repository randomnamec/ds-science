"""Real Windows PowerShell guide, dependency detection and failure-path checks."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
INSTALL = ROOT/'scripts/windows/install-workbench.ps1'


@unittest.skipUnless(os.name == 'nt', 'requires Windows')
class SetupTest(unittest.TestCase):
    def powershell(self, script, *, env=None, input=None, timeout=150):
        return subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', *script],
                              input=input, capture_output=True, text=True, encoding='utf-8', errors='replace',
                              env=env, timeout=timeout)

    def test_real_native_detection_is_read_only(self):
        with tempfile.TemporaryDirectory(prefix='science setup 中文 ') as temporary:
            env = {**os.environ, 'DSH_HOME': str(Path(temporary)/'uncreated'), 'R_LIBS_USER': str(Path(temporary)/'unrelated-r-library'),
                   'TEMP': temporary, 'TMP': temporary, 'TMPDIR': temporary}
            result = self.powershell(['-File', str(INSTALL), '-Runtime', 'Native', '-CheckOnly', '-Json'], env=env)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            report = json.loads(result.stdout)
            self.assertTrue(report['ready'], report)
            self.assertTrue(all(c['ok'] for c in report['checks']))
            self.assertFalse(Path(env['DSH_HOME']).exists())

    def test_interactive_runtime_choice_can_cancel_before_install(self):
        with tempfile.TemporaryDirectory(prefix='science guided ') as temporary:
            env = {**os.environ, 'DSH_HOME': str(Path(temporary)/'uncreated')}
            result = self.powershell(['-File', str(INSTALL)], env=env, input='1\nn\n')
            self.assertEqual(result.returncode, 2, result.stdout+result.stderr)
            self.assertIn('Windows native:', result.stdout)
            self.assertIn('WSL2:', result.stdout)
            self.assertIn('Ready. Install', result.stdout)
            self.assertFalse(Path(env['DSH_HOME']).exists())

    def test_validation_before_mutation(self):
        for args in (['-Runtime','WSL2','-LinuxUser','root'], ['-Runtime','WSL2','-Distribution','Ubuntu;whoami'], ['-Json']):
            result = self.powershell(['-File',str(INSTALL),*args])
            self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_missing_dependencies_versions_and_wsl_states(self):
        result = self.powershell(['-File',str(ROOT/'tests/workbench/windows-setup-fixtures.ps1')])
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertIn('SETUP_FIXTURES_PASS', result.stdout)

    def test_real_probe_unicode_literal_arguments_and_timeout(self):
        library = str(ROOT/'scripts/windows/setup-functions.ps1').replace("'", "''")
        code = f"""
. '{library}'
$r = Invoke-SetupProbe (Find-SetupCommand @('python.exe')) @('-I','-c','import json,sys; print(json.dumps(sys.argv[1:]))','中文 & space','literal " quote','C:\\trailing\\')
if ($r.code -ne 0) {{ throw $r.text }}
$r.text
$r = Invoke-SetupProbe (Find-SetupCommand @('python.exe')) @('-I','-c','import time;time.sleep(20)') '' 1
if ($r.code -ne 124) {{ throw 'Timeout was not detected' }}
"""
        result = self.powershell(['-Command',code])
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(json.loads(result.stdout.splitlines()[0]), ['中文 & space','literal " quote','C:\\trailing\\'])


if __name__ == '__main__': unittest.main(verbosity=2)
