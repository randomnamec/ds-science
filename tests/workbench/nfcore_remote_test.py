"""Remote Docker dispatch and streaming-copy contract tests; no scientific run claims."""
import base64
import copy
import hashlib
import io
import json
from pathlib import Path
import shlex
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[2] / 'packages/dsh-science-workbench/skills/science-nfcore/scripts'
sys.path.insert(0, str(SCRIPTS))
import nfcore
import remote
import remote_worker as worker


class RemoteContracts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.project = self.root / 'remote project'
        self.project.mkdir()
        self.run = self.project / 'run'
        (self.run / 'attempts/one').mkdir(parents=True)
        (self.run / 'results').mkdir()
        (self.run / 'results/counts.tsv').write_text('sample\tcount\nsynthetic\t4\n')
        (self.run / 'plan.json').write_text(json.dumps({'pipeline': 'nf-core/fixture', 'revision': 'a' * 40}))
        (self.run / 'current.json').write_text(json.dumps({'attempt': 'attempts/one'}))
        self.result = self.run / 'attempts/one/result.json'
        self.result.write_text(json.dumps({'state': 'EXECUTION_COMPLETED_OUTPUTS_PRESENT'}))
        self.request = {'action': 'export', 'project': str(self.project), 'run_dir': 'run',
                        'include': [], 'max_bytes': 100000, 'max_files': 100}

    def tearDown(self):
        self.temp.cleanup()

    def test_stream_round_trip_and_dereference_owned_published_output(self):
        (self.run / 'work').mkdir()
        (self.run / 'work/owned.txt').write_text('published from work\n')
        (self.run / 'results/published.txt').symlink_to('../work/owned.txt')
        stream = io.BytesIO()
        worker.export(self.request, stream)
        stream.seek(0)
        destination = self.root / 'local results'
        manifest = remote.receive(stream, destination, 100000, 100)
        self.assertEqual((destination / 'results/published.txt').read_text(), 'published from work\n')
        self.assertFalse((destination / 'results/published.txt').is_symlink())
        self.assertFalse((destination / 'work').exists())
        self.assertTrue((self.run / 'work/owned.txt').exists())
        self.assertEqual(manifest['scientificValidation'], 'NOT_RUN')
        for entry in manifest['files']:
            self.assertEqual(hashlib.sha256((destination / entry['path']).read_bytes()).hexdigest(), entry['sha256'])

    def test_missing_partial_or_running_state_cannot_report_completed(self):
        self.result.write_text(json.dumps({'state': 'EXECUTION_FAILED'}))
        with self.assertRaisesRegex(ValueError, 'ALLOW_PARTIAL'):
            worker.inventory(self.request)
        partial = {**self.request, 'allow_partial': True}
        self.assertEqual(worker.inventory(partial)['executionState'], 'EXECUTION_FAILED')
        (self.run / 'run.lock').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'STILL_ACTIVE'):
            worker.inventory(partial)

    def test_transfer_limits_traversal_and_external_symlink_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'LIMIT_EXCEEDED'):
            worker.inventory({**self.request, 'max_bytes': 1})
        for name in ['../outside', '/tmp/outside', 'work', '.nextflow', 'results/../plan.json']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                worker.inventory({**self.request, 'include': [name]})
        external = self.root / 'not published'
        external.write_text('outside project')
        (self.run / 'results/bad').symlink_to(external)
        with self.assertRaisesRegex(ValueError, 'SYMLINK_OUTSIDE'):
            worker.inventory(self.request)

    def test_frozen_configuration_and_software_evidence_are_recovered(self):
        config = self.run / 'infrastructure-0.config'
        config.write_text('process.cpus = 1\n')
        (self.run / 'software-check.json').write_text('{"status":"FIXTURE_ONLY"}')
        plan = json.loads((self.run / 'plan.json').read_text())
        plan.update(configs=[config.name], frozenFiles={config.name: worker.sha(config)})
        (self.run / 'plan.json').write_text(json.dumps(plan))
        names = {entry['path'] for entry in worker.inventory(self.request)['files']}
        self.assertTrue({'software-check.json', config.name} <= names)
        config.write_text('changed')
        with self.assertRaisesRegex(ValueError, 'FROZEN_RUN_METADATA_CHANGED'):
            worker.inventory(self.request)
        config.unlink()
        with self.assertRaisesRegex(ValueError, 'FROZEN_RUN_METADATA_MISSING'):
            worker.inventory(self.request)

    def test_missing_published_outputs_cannot_be_hidden_by_metadata(self):
        (self.run / 'results/counts.tsv').unlink()
        with self.assertRaisesRegex(ValueError, 'PUBLISHED_RESULTS_MISSING'):
            worker.inventory(self.request)
        manifest = worker.inventory({**self.request, 'include': ['plan.json']})
        self.assertEqual([entry['path'] for entry in manifest['files']], ['plan.json'])

    def test_receiver_rejects_corruption_truncation_paths_and_duplicates(self):
        stream = io.BytesIO()
        worker.export(self.request, stream)
        raw = stream.getvalue()
        header, data = raw.split(b'\n', 1)
        manifest = json.loads(header)
        variants = [header + b'\n' + data[:-1], header + b'\n' + bytes([data[0] ^ 1]) + data[1:], raw + b'extra']
        for i, value in enumerate(variants):
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, 'TRANSFER_INTERRUPTED|HASH_MISMATCH|TRAILING'):
                remote.receive(io.BytesIO(value), self.root / ('bad' + str(i)), 100000, 100)
        for name in ['../escape', '/absolute', 'C:/escape', 'results/file:stream', 'transfer-receipt.json']:
            altered = copy.deepcopy(manifest)
            altered['files'][0]['path'] = name
            with self.subTest(name=name), self.assertRaises(ValueError):
                remote.receive(io.BytesIO(json.dumps(altered).encode() + b'\n' + data), self.root / 'not-created', 100000, 100)
        self.assertFalse((self.root / 'not-created').exists())
        destination = self.root / 'existing'
        destination.mkdir()
        with self.assertRaisesRegex(ValueError, 'NEW_LOCAL_DESTINATION'):
            remote.receive(io.BytesIO(raw), destination, 100000, 100)

    def test_helper_setup_is_content_pinned_and_never_installs_images(self):
        hashes, files = remote.bundle()
        request = {'project': str(self.project), 'hashes': hashes, 'files': files}
        with patch.object(worker.subprocess, 'run') as run:
            result = worker.setup(request)
            self.assertEqual(worker.setup(request), result)
            run.assert_not_called()
        installed = worker.verify_bundle(self.project, hashes)
        (installed / 'scripts/nfcore.py').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'MISSING_OR_CHANGED'):
            worker.setup(request)

    def test_remote_argv_preserves_paths_and_docker_default_with_no_shell(self):
        hashes, files = remote.bundle()
        worker.setup({'project': str(self.project), 'hashes': hashes, 'files': files})
        request = {'project': str(self.project), 'hashes': hashes,
                   'command': ['prepare', '--run-dir', 'new run'], 'read_roots': []}
        with patch.object(worker.os, 'chdir'), patch.object(worker.os, 'execv') as execute:
            worker.run(request)
        argv = execute.call_args.args[1]
        self.assertIn('docker', argv)
        self.assertEqual(argv[argv.index('--project') + 1], str(self.project))
        self.assertEqual(argv[-2:], ['--profile', 'docker'])
        command = remote.ssh_command('PI', {'action': 'run', 'command': ['status', 'a;echo unsafe']})
        self.assertIn('StrictHostKeyChecking=yes', command)
        self.assertIn('BatchMode=yes', command)
        parsed = shlex.split(command[-1])
        decoded = json.loads(base64.b64decode(parsed[-1]))
        self.assertEqual(decoded['command'][1], 'a;echo unsafe')
        self.assertNotIn('-tt', command)
        for alias in ['-oProxyCommand=bad', 'user@host', 'PI;bad']:
            with self.assertRaisesRegex(ValueError, 'EXISTING_SSH_ALIAS'):
                remote.ssh_command(alias, {'action': 'doctor'})
        self.assertEqual(shlex.split(remote.ssh_command('PI', {'action': 'setup'})[-1])[-1], '-')

    def test_parser_defaults_to_docker_and_remote_routes_without_an_analysis(self):
        args = nfcore.parser().parse_args(['prepare', '--inspection', 'i', '--params', 'p', '--run-dir', 'r', '--expect', 'counts.tsv'])
        self.assertEqual(args.profile, 'docker')
        with patch.object(remote.subprocess, 'run') as execute:
            with self.assertRaisesRegex(ValueError, 'SETUP_REQUIRES_EXECUTE'):
                remote.main(['setup', '--ssh', 'PI', '--project', str(self.project)])
            execute.assert_not_called()
        args = remote.parser().parse_args(['collect', '--ssh', 'PI', '--project', str(self.project), '--run-dir', 'run', '--out', 'local'])
        with patch.object(remote, 'collect', return_value={}) as collect, patch('builtins.print'):
            remote.main(['collect', '--ssh', 'PI', '--project', str(self.project), '--run-dir', 'run', '--out', 'local'])
        self.assertEqual(collect.call_args.args[1]['action'], 'export')


if __name__ == '__main__':
    unittest.main()
