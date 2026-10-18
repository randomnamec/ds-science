"""Regression checks for native Windows environment discovery and atomic state writes."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]/'packages/dsh-science-workbench/workers'
sys.path.insert(0, str(ROOT/'compute'))
import runner
spec = importlib.util.spec_from_file_location('science_software_probe', ROOT/'software_probe.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class RuntimeProbeTest(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'requires native Windows kernel API')
    def test_native_architecture_does_not_depend_on_wmi(self):
        with patch.object(probe.platform, 'machine', side_effect=AssertionError('WMI must not be queried')):
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=8) as pool:
                values = list(pool.map(lambda _: probe.machine_architecture(), range(80)))
        self.assertEqual(set(values), {'AMD64'})  # CI and supported Windows target are x64.

    def test_transient_windows_sharing_error_retries_atomic_replace(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)/'health.json'
            target.write_text('{"old":true}')
            original = os.replace
            busy = PermissionError('sharing denied'); busy.winerror = 5
            calls = []
            def replace(source, destination):
                calls.append(source)
                if len(calls) < 3: raise busy
                original(source, destination)
            with patch.object(runner.os, 'name', 'nt'), patch.object(runner.os, 'replace', side_effect=replace), patch.object(runner.time,'sleep'):
                runner.atomic_json(target, {'new': True})
            self.assertEqual(len(calls), 3)
            self.assertEqual(json.loads(target.read_text()), {'new': True})
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_permanent_failure_preserves_previous_state_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)/'health.json'; target.write_text('{"old":true}')
            busy = PermissionError('sharing denied'); busy.winerror = 5
            with patch.object(runner.os,'name','nt'), patch.object(runner.os,'replace',side_effect=busy) as replace, patch.object(runner.time,'sleep'):
                with self.assertRaises(PermissionError): runner.atomic_json(target, {'new': True})
            self.assertEqual(replace.call_count,40)
            self.assertEqual(json.loads(target.read_text()), {'old': True})
            self.assertEqual(list(target.parent.iterdir()), [target])


if __name__ == '__main__': unittest.main(verbosity=2)
