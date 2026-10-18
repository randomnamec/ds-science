"""Exercise the actual wsl.conf edit without requiring root or altering the host."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT/'packages/dsh-science-workbench/bin/windows/setup-wsl-ubuntu.sh'
CODE = compile(SCRIPT.read_text().split("<<'PY'\n", 1)[1].split('\nPY', 1)[0], str(SCRIPT), 'exec')


class ConfigurationTest(unittest.TestCase):
    def test_existing_settings_backup_and_repeat(self):
        original = '# local configuration\n[boot]\ncommand=echo ready\nsystemd=false\n[network]\ngenerateResolvConf=false\n[automount]\nroot=/data\n'
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)/'wsl.conf'
            target.write_text(original)
            with patch('pathlib.Path', return_value=target):
                exec(CODE, {})
                first = target.read_text()
                exec(CODE, {})
            self.assertEqual(target.read_text(), first)
            self.assertEqual(target.with_suffix('.conf.science-backup').read_text(), original)
            self.assertIn('systemd=true\n', first)
            for setting in ('command=echo ready','[network]\ngenerateResolvConf=false','[automount]\nroot=/data'):
                self.assertIn(setting, first)

    def test_missing_file_and_missing_boot_section(self):
        for original in (None, '[network]\ngenerateResolvConf=false\n'):
            with self.subTest(original=original), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary)/'wsl.conf'
                if original is not None: target.write_text(original)
                with patch('pathlib.Path', return_value=target): exec(CODE, {})
                self.assertEqual(target.read_text().count('[boot]'), 1)
                self.assertIn('systemd=true', target.read_text())
                if original: self.assertIn(original, target.read_text())


if __name__ == '__main__': unittest.main(verbosity=2)
