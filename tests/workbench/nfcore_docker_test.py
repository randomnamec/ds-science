"""Docker adapter boundaries. No fake result is labeled as an actual Docker test."""
import contextlib
import io
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"packages/dsh-science-workbench/skills/science-nfcore/scripts"))
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'packages/dsh-science-workbench/skills/science-nfcore/scripts'
def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + '.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
docker, nf = load('docker_runtime'), load('nfcore')
IMAGE_ID = 'sha256:' + 'a' * 64


class DockerContracts(unittest.TestCase):
    def test_bootstrap_execute_flag_without_user_terminal_starts_no_image_build(self):
        with patch.object(docker,'daemon',return_value=(['docker'],{'id':'fixture','arch':'amd64'})),patch.object(docker.sys.stdin,'isatty',return_value=False),patch.object(docker.subprocess,'run') as run:
            with self.assertRaisesRegex(ValueError,'REAL_USER_BOOTSTRAP_VERSION_CHOICE'):docker.main(['build','--execute'])
            run.assert_not_called()

    def test_bootstrap_empty_choice_cannot_keep_and_existing_tag_cannot_be_overwritten(self):
        import version_policy
        args=docker.parser().parse_args(['build','--execute'])
        with patch.object(docker.sys.stdin,'isatty',return_value=True),patch.object(version_policy,'official',return_value='4.1.0'),patch('builtins.input',return_value=''),contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'EXPLICIT_CHOICE_REQUIRED'):docker.bootstrap_choice(['docker'],{'id':'fixture','arch':'amd64'},args)
        with patch.object(docker,'daemon',return_value=(['docker'],{'id':'fixture','arch':'amd64'})),patch.object(docker.sys.stdin,'isatty',return_value=True),patch.object(docker,'query',return_value='sha256:existing'),patch.object(docker.subprocess,'run') as run:
            with self.assertRaisesRegex(ValueError,'IMMUTABLE_EXISTING_IMAGE_TAG'):docker.main(['build','--execute'])
            run.assert_not_called()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='science-docker-test-')
        self.root = Path(self.temp.name).resolve(); self.project = self.root / 'project with spaces'
        self.project.mkdir(); self.data = self.root / 'readonly data'; self.data.mkdir()
        self.info = {'id': 'owned-daemon', 'socketSource': '/var/run/docker.sock'}
        self.prefix = ['docker', '--host', 'unix:///owned/socket']
        self.image = patch.object(docker, 'image_info', return_value={'id': IMAGE_ID, 'arch': 'arm64', 'os': 'linux', 'runtime': '1'})
        self.image.start()

    def tearDown(self):
        self.image.stop(); self.temp.cleanup()

    def args(self, *flags):
        return docker.parser().parse_args(['run', '--project', str(self.project), *flags, '--', 'doctor'])

    def runtime(self, *flags):
        return docker.runtime_for(self.args(*flags), self.prefix, self.info, ['doctor'])[0]

    def saved_plan(self):
        runtime = self.runtime('--read-root', str(self.data))
        run = self.project / 'run'; run.mkdir()
        helper = (SCRIPTS / 'nfcore.py').read_bytes(); (run / 'nfcore-helper.py').write_bytes(helper)
        value = {'dockerRuntime': runtime, 'frozenFiles': {'nfcore-helper.py': hashlib.sha256(helper).hexdigest()}}
        raw = json.dumps(value).encode(); (run / 'plan.json').write_bytes(raw)
        command = ['launch', '--run-dir', 'run', '--expected-plan-sha256', hashlib.sha256(raw).hexdigest(), '--execute']
        return runtime, command

    def test_prepare_gets_same_absolute_paths_and_no_docker_socket(self):
        runtime = self.runtime('--read-root', str(self.data))
        argv = docker.container_command(self.prefix, runtime, 'owned', ['prepare'])
        self.assertIn('type=bind,src='+str(self.project)+',dst='+str(self.project), argv)
        self.assertIn('type=bind,src='+str(self.data)+',dst='+str(self.data)+',readonly', argv)
        self.assertFalse(any('dst=/var/run/docker.sock' in arg for arg in argv))
        self.assertNotIn('--privileged', argv); self.assertNotIn('--detach', argv)
        self.assertEqual(argv[argv.index('--pull')+1], 'never')

    def test_execution_gets_owned_uid_and_explicit_socket(self):
        runtime = self.runtime(); argv = docker.container_command(self.prefix, runtime, 'owned', ['launch', '--execute'])
        self.assertEqual(argv[argv.index('--user')+1], f'{os.getuid()}:{os.getgid()}')
        self.assertIn('type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock', argv)
        self.assertIn(IMAGE_ID, argv)

    def test_broad_and_ambiguous_mounts_are_rejected(self):
        for value in ['/', str(Path.home())]:
            with self.assertRaisesRegex(ValueError, 'SPECIFIC_PROJECT'):docker.canonical_root(value)
        comma = self.root / 'with,comma'; comma.mkdir()
        with self.assertRaisesRegex(ValueError, 'SPECIFIC_PROJECT'):docker.canonical_root(comma)
        with self.assertRaisesRegex(ValueError, 'OVERLAPS'):self.runtime('--read-root', str(self.root))

    def test_remote_daemon_is_rejected_before_any_data_mount(self):
        with patch.dict(os.environ, {'DOCKER_HOST': 'ssh://remote.example'}, clear=True), patch.object(docker.shutil, 'which', return_value='docker'):
            with self.assertRaisesRegex(ValueError, 'LOCAL_UNIX'):docker.daemon()

    def test_existing_plan_uses_its_exact_image_and_mounts(self):
        old, command = self.saved_plan()
        actual, helper = docker.runtime_for(self.args(), self.prefix, self.info, command)
        self.assertEqual(actual, old)
        self.assertEqual(helper, str(self.project / 'run/nfcore-helper.py'))
        docker.image_info.assert_called_with(self.prefix, IMAGE_ID)

    def test_changed_image_or_daemon_cannot_resume_old_plan(self):
        _, command = self.saved_plan()
        docker.image_info.return_value = {'id': 'sha256:'+'b'*64, 'arch': 'arm64'}
        with self.assertRaisesRegex(ValueError, 'PLAN_IMAGE_CHANGED'):docker.runtime_for(self.args(), self.prefix, self.info, command)
        docker.image_info.return_value = {'id': IMAGE_ID, 'arch': 'arm64'}
        with self.assertRaisesRegex(ValueError, 'PLAN_RUNTIME_CHANGED'):docker.runtime_for(self.args(), self.prefix, {'id':'other','socketSource':'/var/run/docker.sock'}, command)

    def test_modified_plan_and_helper_are_rejected_before_controller_start(self):
        _, command = self.saved_plan(); plan = self.project / 'run/plan.json'; original = plan.read_bytes()
        plan.write_bytes(original + b' ')
        with self.assertRaisesRegex(ValueError, 'PLAN_HASH_MISMATCH'):docker.runtime_for(self.args(), self.prefix, self.info, command)
        plan.write_bytes(original); (self.project / 'run/nfcore-helper.py').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'PLAN_HELPER_CHANGED'):docker.runtime_for(self.args(), self.prefix, self.info, command)

    def test_outside_project_run_directory_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'OUTSIDE_PROJECT'):
            docker.runtime_for(self.args(), self.prefix, self.info, ['resume','--run-dir',str(self.data)])

    def test_container_plan_cannot_run_through_an_unrecorded_host_runtime(self):
        schema = b'{"type":"object"}'; (self.project / 'nextflow_schema.json').write_bytes(schema)
        inspection = {'format':'science-nfcore-inspection/1','pipeline':'nf-core/rnaseq','commit':'a'*40,'requestedRevision':'1.0.0','files':{'nextflow_schema.json':{'sha256':hashlib.sha256(schema).hexdigest()}}}
        (self.project/'inspection.json').write_text(json.dumps(inspection)); (self.project/'params.json').write_text('{}')
        args = nf.parser().parse_args(['prepare','--inspection',str(self.project/'inspection.json'),'--params',str(self.project/'params.json'),'--run-dir',str(self.project/'new-run'),'--profile','docker','--expect','result.txt'])
        with patch.dict(os.environ, {'SCIENCE_NFCORE_CONTAINER':json.dumps(self.runtime())}):prepared = nf.prepare(args)
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, 'DOCKER_RUNTIME_CHANGED'):nf.verify_plan(prepared['runDirectory'], prepared['planSha256'])


if __name__ == '__main__':unittest.main(verbosity=2)
