"""Fixed SSH-side operations for nf-core; no arbitrary remote shell requests."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile

BUNDLE_FILES = ('scripts/nfcore.py', 'scripts/docker_runtime.py', 'scripts/version_policy.py', 'scripts/run_monitor.py',
                'references/catalog.json', 'docker/Dockerfile', 'docker/entrypoint.py', 'docker/smoke.nf')
METADATA = ('plan.json', 'params.json', 'samplesheet.csv', 'samplesheet.tsv', 'nextflow_schema.json', 'inspection.json',
            'nfcore-helper.py', 'version_policy.py', 'run_monitor.py', 'software-check.json', 'current.json', 'attempts')
COMMANDS = {'doctor', 'catalog', 'list', 'inspect', 'sheet', 'prepare', 'versions',
            'choose-versions', 'launch', 'resume', 'status'}


def fail(message):
    raise ValueError('SCIENCE_NFCORE_REMOTE_' + message)


def sha(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def relative(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or '..' in path.parts or str(path) != value or '\\' in value or ':' in value or any(ord(c) < 32 for c in value):
        fail('INVALID_RELATIVE_PATH')
    return path


def project(value, create=False):
    raw = Path(value)
    if not raw.is_absolute() or any(c in value for c in ',\r\n\0'):
        fail('ABSOLUTE_PROJECT_REQUIRED')
    root = raw.resolve()
    if root in (Path('/'), Path.home().resolve()) or raw.is_symlink():
        fail('SPECIFIC_PROJECT_REQUIRED')
    if create:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not root.is_dir():
        fail('PROJECT_NOT_FOUND_RUN_SETUP')
    return root


def inside(root, value):
    path = root / str(relative(value))
    if not path.resolve().is_relative_to(root):
        fail('PATH_OUTSIDE_PROJECT:' + value)
    return path


def bundle_id(hashes):
    if set(hashes) != set(BUNDLE_FILES) or any(not re.fullmatch('[0-9a-f]{64}', h) for h in hashes.values()):
        fail('BUNDLE_MANIFEST_INVALID')
    return hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def bundle_path(root, hashes):
    return inside(root, '.science-nfcore-helpers/' + bundle_id(hashes))


def verify_bundle(root, hashes):
    directory = bundle_path(root, hashes)
    for name, expected in hashes.items():
        file = inside(root, str((directory / name).relative_to(root)))
        if not file.is_file() or sha(file) != expected:
            fail('HELPER_MISSING_OR_CHANGED_RUN_SETUP:' + name)
    return directory


def setup(request):
    root = project(request['project'], create=True)
    hashes, files = request['hashes'], request['files']
    directory = bundle_path(root, hashes)
    if set(files) != set(BUNDLE_FILES):
        fail('BUNDLE_FILES_INVALID')
    if directory.exists():
        verify_bundle(root, hashes)
    else:
        parent = inside(root, '.science-nfcore-helpers')
        parent.mkdir(mode=0o700, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='staging-', dir=parent) as temporary:
            staging = Path(temporary) / 'bundle'
            staging.mkdir(mode=0o700)
            for name in BUNDLE_FILES:
                data = base64.b64decode(files[name], validate=True)
                if hashlib.sha256(data).hexdigest() != hashes[name]:
                    fail('BUNDLE_HASH_MISMATCH:' + name)
                path = staging / name
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                path.write_bytes(data)
                path.chmod(0o600)
            staging.rename(directory)
    return {'status': 'HELPERS_READY', 'project': str(root), 'bundle': bundle_id(hashes),
            'runtimeInstallation': 'NOT_RUN', 'pipelineExecution': 'NOT_RUN'}


def doctor(request):
    executable = shutil.which('docker')
    info, error = {}, None
    if executable:
        result = subprocess.run([executable, 'info', '--format', '{{json .}}'], capture_output=True, text=True, timeout=25)
        if result.returncode == 0:
            info = json.loads(result.stdout)
        else:
            error = result.stderr[-700:]
    return {'status': 'DOCKER_DAEMON_READY' if info.get('ID') else 'DOCKER_NOT_READY',
            'python': sys.version.split()[0], 'docker': executable, 'daemonId': info.get('ID'),
            'architecture': info.get('Architecture'), 'cpus': info.get('NCPU'), 'memoryBytes': info.get('MemTotal'),
            'error': error, 'pipelineExecution': 'NOT_RUN', 'runtimeImageValidation': 'NOT_RUN'}


def run(request):
    root = project(request['project'])
    directory = verify_bundle(root, request['hashes'])
    command = request['command']
    if not command or command[0] not in COMMANDS or any(not isinstance(a, str) or '\0' in a for a in command):
        fail('HELPER_COMMAND_REQUIRED')
    if command[0] == 'prepare' and '--profile' not in command:
        command = [*command, '--profile', 'docker']
    args = [sys.executable, str(directory / 'scripts/nfcore.py'), 'docker', 'run', '--project', str(root)]
    if request.get('image'):
        args += ['--image', request['image']]
    for value in request.get('read_roots', []):
        args += ['--read-root', value]
    args += ['--', *command]
    os.chdir(root)
    # Foreground ownership stays with the native SSH job; no detached launcher.
    os.execv(sys.executable, args)


def walk_files(root, start, ancestors=()):
    resolved = start.resolve(strict=True)
    if not resolved.is_relative_to(root):
        fail('OUTPUT_SYMLINK_OUTSIDE_PROJECT:' + str(start.relative_to(root)))
    mode = resolved.stat().st_mode
    if stat.S_ISDIR(mode):
        if resolved in ancestors:
            fail('OUTPUT_SYMLINK_CYCLE')
        for child in sorted(start.iterdir()):
            yield from walk_files(root, child, (*ancestors, resolved))
    elif stat.S_ISREG(mode):
        yield start
    else:
        fail('REGULAR_OUTPUT_FILES_REQUIRED')


def inventory(request):
    root = project(request['project'])
    directory = inside(root, request['run_dir'])
    if not directory.is_dir() or directory.resolve() == root:
        fail('SPECIFIC_RUN_DIRECTORY_REQUIRED')
    plan_path = inside(root, str((directory / 'plan.json').relative_to(root)))
    current_path = inside(root, str((directory / 'current.json').relative_to(root)))
    plan = json.loads(plan_path.read_text())
    current = json.loads(current_path.read_text())
    attempt = str(relative(current['attempt']))
    if not attempt.startswith('attempts/'):
        fail('ATTEMPT_DIRECTORY_INVALID')
    result = json.loads(inside(root, str((directory / attempt / 'result.json').relative_to(root))).read_text())
    state = result['state']
    if (directory / 'run.lock').exists() or state in ('RUNNING', 'VALIDATING'):
        fail('RUN_STILL_ACTIVE')
    if state != 'EXECUTION_COMPLETED_OUTPUTS_PRESENT' and not request.get('allow_partial'):
        fail('INCOMPLETE_RUN_REQUIRES_ALLOW_PARTIAL:' + state)
    configs = plan.get('configs', [])
    if any(not re.fullmatch(r'infrastructure-[0-9]+\.config', name) for name in configs):
        fail('PLAN_CONFIG_PATH_INVALID')
    requested = request.get('include') or ['results', *METADATA, *configs]
    if not request.get('include'):
        for name in plan.get('frozenFiles', {}):
            if len(relative(name).parts) != 1 or not inside(root, str((directory / name).relative_to(root))).is_file():
                fail('FROZEN_RUN_METADATA_MISSING')
    paths = {}
    total = 0
    for name in requested:
        parts = relative(name).parts
        if parts[0] not in ('results', *METADATA, *configs):
            fail('ONLY_PUBLISHED_RESULTS_AND_RUN_METADATA_ALLOWED')
        start = inside(root, str((directory / name).relative_to(root)))
        if not start.exists():
            if request.get('include'):
                fail('REQUESTED_OUTPUT_MISSING:' + name)
            continue
        for path in walk_files(root, start):
            key = str(path.relative_to(directory))
            relative(key)
            if key in paths:
                continue
            size = path.stat().st_size
            total += size
            if total > request['max_bytes'] or len(paths) >= request['max_files']:
                fail('TRANSFER_LIMIT_EXCEEDED_SELECT_OUTPUTS_OR_RAISE_LIMIT')
            file_hash = sha(path)
            frozen = plan.get('frozenFiles', {}).get(key)
            if frozen and frozen != file_hash:
                fail('FROZEN_RUN_METADATA_CHANGED:' + key)
            paths[key] = {'path': key, 'bytes': size, 'sha256': file_hash}
    if not paths:
        fail('NO_PUBLISHED_RESULTS')
    if not request.get('include') and not request.get('allow_partial') and not any(name.startswith('results/') for name in paths):
        fail('PUBLISHED_RESULTS_MISSING_SELECT_METADATA_EXPLICITLY')
    return {'format': 'science-nfcore-transfer/1', 'project': str(root), 'runDirectory': str(directory),
            'pipeline': plan['pipeline'], 'revision': plan['revision'], 'planSha256': sha(directory / 'plan.json'),
            'executionState': state, 'scientificValidation': 'NOT_RUN', 'files': sorted(paths.values(), key=lambda f: f['path']),
            'totalBytes': total, 'remoteFilesDeleted': False}


def export(request, stream):
    manifest = inventory(request)
    stream.write((json.dumps(manifest, separators=(',', ':')) + '\n').encode())
    stream.flush()
    root = Path(manifest['project'])
    directory = Path(manifest['runDirectory'])
    for entry in manifest['files']:
        path = inside(root, str((directory / entry['path']).relative_to(root)))
        digest, count = hashlib.sha256(), 0
        with path.open('rb') as source:
            for data in iter(lambda: source.read(1024 * 1024), b''):
                count += len(data)
                if count > entry['bytes']:
                    fail('OUTPUT_CHANGED_DURING_TRANSFER')
                digest.update(data)
                stream.write(data)
        if count != entry['bytes'] or digest.hexdigest() != entry['sha256']:
            fail('OUTPUT_CHANGED_DURING_TRANSFER')
    stream.flush()


def main(request):
    if request['action'] == 'export':
        export(request, sys.stdout.buffer)
        return
    if request['action'] == 'run':
        run(request)
        return
    value = {'doctor': doctor, 'setup': setup}[request['action']](request)
    print(json.dumps(value, indent=2))


if __name__ == '__main__':
    try:
        encoded = sys.argv[1]
        raw = sys.stdin.buffer.read(2 * 1024 * 1024 + 1) if encoded == '-' else base64.b64decode(encoded, validate=True)
        if len(raw) > 2 * 1024 * 1024:
            fail('REQUEST_TOO_LARGE')
        main(json.loads(raw))
    except Exception as error:
        print(json.dumps({'status': 'ERROR', 'error': str(error)[:1500], 'pipelineSuccess': 'NOT_ESTABLISHED'}), file=sys.stderr)
        sys.exit(2)
