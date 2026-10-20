"""Foreground SSH nf-core Docker entry point and verified result recovery."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

import remote_worker as worker

HERE = Path(__file__).resolve().parent


def bundle():
    files = {name: (HERE.parent / name).read_bytes() for name in worker.BUNDLE_FILES}
    return ({name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
            {name: base64.b64encode(data).decode() for name, data in files.items()})


def ssh_command(alias, request, interactive=False):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', alias):
        worker.fail('EXISTING_SSH_ALIAS_REQUIRED')
    # Setup bundles can exceed SSH's single-argument limit; send those on stdin.
    encoded = '-' if request['action'] == 'setup' else base64.b64encode(json.dumps(request).encode()).decode()
    script = (HERE / 'remote_worker.py').read_text()
    command = shlex.join(['python3', '-c', script, encoded])
    return ['ssh', '-tt' if interactive else '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'ConnectTimeout=15', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=3', alias, command]


def receive(stream, destination, max_bytes, max_files):
    line = stream.readline(4 * 1024 * 1024 + 1)
    if not line.endswith(b'\n') or len(line) > 4 * 1024 * 1024:
        worker.fail('TRANSFER_MANIFEST_MISSING_OR_TOO_LARGE')
    manifest = json.loads(line)
    if manifest.get('format') != 'science-nfcore-transfer/1' or not isinstance(manifest.get('files'), list):
        worker.fail('TRANSFER_MANIFEST_INVALID')
    files, seen, total = manifest['files'], set(), 0
    if not files or len(files) > max_files:
        worker.fail('TRANSFER_FILE_LIMIT')
    for entry in files:
        name = entry['path']
        worker.relative(name)
        if name in seen or name in ('transfer-manifest.json', 'transfer-receipt.json'):
            worker.fail('DUPLICATE_OR_RESERVED_TRANSFER_PATH')
        seen.add(name)
        if type(entry['bytes']) is not int or entry['bytes'] < 0 or not re.fullmatch('[0-9a-f]{64}', entry['sha256']):
            worker.fail('TRANSFER_FILE_METADATA_INVALID')
        total += entry['bytes']
    if total > max_bytes or total != manifest['totalBytes']:
        worker.fail('TRANSFER_BYTE_LIMIT_OR_TOTAL_MISMATCH')
    destination = Path(destination)
    if destination.is_symlink() or destination.exists():
        worker.fail('NEW_LOCAL_DESTINATION_REQUIRED')
    destination.mkdir(mode=0o700, parents=True)
    (destination / 'transfer-manifest.json').write_bytes(line)
    for entry in files:
        path = destination / entry['path']
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        remaining = entry['bytes']
        digest = hashlib.sha256()
        # Exclusive creation: never replace existing local files or follow links.
        with path.open('xb') as output:
            while remaining:
                block = stream.read(min(1024 * 1024, remaining))
                if not block:
                    worker.fail('TRANSFER_INTERRUPTED')
                remaining -= len(block)
                digest.update(block)
                output.write(block)
        path.chmod(0o600)
        if digest.hexdigest() != entry['sha256']:
            worker.fail('TRANSFER_HASH_MISMATCH:' + entry['path'])
    if stream.read(1):
        worker.fail('UNEXPECTED_TRANSFER_TRAILING_BYTES')
    return manifest


def collect(args, request):
    destination = Path(args.out).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        worker.fail('NEW_LOCAL_DESTINATION_REQUIRED')
    command = ssh_command(args.ssh, request)
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=None, stdin=subprocess.DEVNULL)
    try:
        manifest = receive(process.stdout, destination, args.max_bytes, args.max_files)
        code = process.wait(timeout=30)
        if code:
            worker.fail('TRANSFER_REMOTE_FAILED:' + str(code))
        receipt = {'status': 'VERIFIED', 'sshAlias': args.ssh, 'localDirectory': str(destination),
                   'remoteProject': args.project, 'remoteRunDirectory': manifest['runDirectory'],
                   'files': len(manifest['files']), 'totalBytes': manifest['totalBytes'],
                   'manifestSha256': hashlib.sha256((destination / 'transfer-manifest.json').read_bytes()).hexdigest(),
                   'remoteFilesDeleted': False, 'scientificValidation': 'NOT_RUN'}
        (destination / 'transfer-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        return receipt
    except BaseException:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        raise
    finally:
        process.stdout.close()


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='action', required=True)
    for action in ['doctor', 'setup', 'run', 'collect']:
        sub = commands.add_parser(action)
        sub.add_argument('--ssh', required=True, help='Exact existing local OpenSSH alias, e.g. PI')
        if action != 'doctor':
            sub.add_argument('--project', required=True, help='Specific absolute directory on the server')
        if action == 'setup':
            sub.add_argument('--execute', action='store_true', help='Upload only the bundled helpers, never install Docker/images')
        if action == 'run':
            sub.add_argument('--image')
            sub.add_argument('--read-root', action='append', default=[])
            sub.add_argument('--interactive', action='store_true', help='Real user terminal for signed software choices')
            sub.add_argument('helper_args', nargs=argparse.REMAINDER)
        if action == 'collect':
            sub.add_argument('--run-dir', required=True, help='Run directory relative to the remote project')
            sub.add_argument('--out', required=True, help='New local destination, never overwritten')
            sub.add_argument('--include', action='append', default=[])
            sub.add_argument('--allow-partial', action='store_true')
            sub.add_argument('--max-bytes', type=int, default=20 * 1024**3)
            sub.add_argument('--max-files', type=int, default=20000)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    request = {'action': args.action}
    if args.action != 'doctor':
        request['project'] = args.project
    if args.action == 'collect':
        if args.max_bytes < 1 or not 1 <= args.max_files <= 100000:
            worker.fail('TRANSFER_LIMIT_INVALID')
        request.update(action='export', run_dir=args.run_dir, include=args.include, allow_partial=args.allow_partial,
                       max_bytes=args.max_bytes, max_files=args.max_files)
        print(json.dumps(collect(args, request), indent=2))
        return 0
    if args.action in ('setup', 'run'):
        hashes, files = bundle()
        request['hashes'] = hashes
        if args.action == 'setup':
            if not args.execute:
                worker.fail('SETUP_REQUIRES_EXECUTE_UPLOADS_HELPERS')
            request['files'] = files
        else:
            command = args.helper_args[1:] if args.helper_args[:1] == ['--'] else args.helper_args
            if not command or command[0] not in worker.COMMANDS:
                worker.fail('HELPER_COMMAND_REQUIRED')
            if args.interactive and not sys.stdin.isatty():
                worker.fail('INTERACTIVE_REQUIRES_REAL_USER_TERMINAL')
            request.update(command=command, image=args.image, read_roots=args.read_root)
    interactive = getattr(args, 'interactive', False)
    if args.action == 'run' and command[0] in ('launch', 'resume'):
        import run_monitor
        from docker_runtime import option
        run_monitor.register(Path.cwd(), option(command, '--run-dir'), alias=args.ssh, remote_project=args.project)
    result = subprocess.run(ssh_command(args.ssh, request, interactive),
                            input=json.dumps(request).encode() if args.action == 'setup' else None)
    if result.returncode == 255:
        print(json.dumps({'status': 'UNKNOWN_REMOTE_STATE_AFTER_TRANSPORT_FAILURE',
                          'next': 'Inspect recorded status and owned Docker tasks before any retry or resume.'}), file=sys.stderr)
    return result.returncode


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({'status': 'ERROR', 'error': str(error)[:1500]}), file=sys.stderr)
        sys.exit(2)
