import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

source = Path(__file__).resolve().parents[2] / 'packages/dsh-science-workbench/workers/ssh_setup.py'
spec = importlib.util.spec_from_file_location('ssh_setup', source)
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class SSHInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name).resolve()
        self.home_patch = patch.object(setup.Path, 'home', return_value=self.home)
        self.home_patch.start()
        self.platform_patch = patch.object(setup.sys, 'platform', 'linux')
        self.platform_patch.start()
        self.mask = os.umask(0o077)
        files = {name: base64.b64encode(b'# packaged synthetic fixture\n').decode()
                 for name in sorted(setup.FILES)}
        self.payload = {'backend_id': 'compute-backend-test', 'key': 'ab' * 32,
                        'files': files, 'bundle_hash': hashlib.sha256(
                            json.dumps(files, separators=(',', ':')).encode()).hexdigest()}

    def tearDown(self):
        os.umask(self.mask)
        self.platform_patch.stop()
        self.home_patch.stop()
        self.temp.cleanup()

    def test_private_idempotent_install_and_conflict_detection(self):
        result = setup.install(self.payload)
        self.assertEqual(result, setup.install(self.payload))
        policy = json.loads(Path(result['policy_path']).read_text())
        self.assertTrue(Path(result['runner_path']).is_file())
        self.assertEqual(Path(policy['key_path']).read_bytes(), bytes.fromhex('ab' * 32))
        self.assertEqual(Path(policy['key_path']).stat().st_mode & 0o777, 0o600)
        self.assertIn('language_executables', policy)
        self.assertEqual(policy['backend_id'], self.payload['backend_id'])
        with self.assertRaisesRegex(ValueError, 'CONFLICT'):
            setup.install({**self.payload, 'key': 'cd' * 32})

    def test_rejects_tampering_and_unlisted_files_before_install(self):
        with self.assertRaisesRegex(ValueError, 'HASH_INVALID'):
            setup.install({**self.payload, 'bundle_hash': '0' * 64})
        with self.assertRaisesRegex(ValueError, 'FILES_INVALID'):
            setup.install({**self.payload, 'files': {'../escape.py': ''}})
        with self.assertRaisesRegex(ValueError, 'BACKEND_ID_INVALID'):
            setup.install({**self.payload, 'backend_id': '../escape'})

    def test_rejects_control_symlinks_and_public_permissions(self):
        base = self.home / '.local/share/ds-science/backends'
        base.mkdir(parents=True)
        target = self.home / 'elsewhere'
        target.mkdir()
        (base / self.payload['backend_id']).symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'SYMLINK_DENIED'):
            setup.install(self.payload)
        (base / self.payload['backend_id']).unlink()
        (base / self.payload['backend_id']).mkdir(mode=0o755)
        (base / self.payload['backend_id']).chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'PERMISSIONS_INVALID'):
            setup.install(self.payload)


if __name__ == '__main__':
    unittest.main()
