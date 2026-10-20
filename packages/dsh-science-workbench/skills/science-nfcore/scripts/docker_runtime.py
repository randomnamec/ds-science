#!/usr/bin/env python3
"""Docker-only nf-core runtime. Host requirements: Docker plus Python 3."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
DEFAULT_IMAGE = 'science-nfcore-runtime:0.10.0-dev.4'
IMAGE = re.compile(r'(?:sha256:[0-9a-f]{64}|[a-z0-9][a-z0-9._/:-]*(?:@sha256:[0-9a-f]{64})?)\Z')
COMMANDS = {'doctor', 'catalog', 'list', 'inspect', 'sheet', 'prepare', 'launch', 'resume', 'status','versions','choose-versions'}


def fail(message):
    raise ValueError('SCIENCE_DOCKER_' + message)


def client_environment():
    env = dict(os.environ)
    for key in ['DOCKER_CONTEXT', 'DOCKER_HOST', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH']:
        env.pop(key, None)
    return env


def query(argv, timeout=15):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env=client_environment())
    if result.returncode:
        fail('COMMAND_FAILED:' + result.stderr.strip()[:700])
    return result.stdout.strip()


def daemon():
    executable = shutil.which('docker')
    if not executable:
        fail('CLI_MISSING')
    # Resolve only the active endpoint, never read Docker auth/config files.
    context = os.environ.get('DOCKER_CONTEXT')
    if context:
        endpoint = query([executable, 'context', 'inspect', context, '--format', '{{.Endpoints.docker.Host}}'])
    elif os.environ.get('DOCKER_HOST'):
        endpoint = os.environ['DOCKER_HOST']
    else:
        endpoint = query([executable, 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'])
    if not endpoint.startswith('unix:///'):
        fail('LOCAL_UNIX_DAEMON_REQUIRED_REMOTE_HOSTS_NEED_REMOTE_WORKSPACE')
    prefix = [executable, '--host', endpoint]
    fmt = '{"id":{{json .ID}},"os":{{json .OSType}},"system":{{json .OperatingSystem}},"arch":{{json .Architecture}},"cpus":{{json .NCPU}},"memory":{{json .MemTotal}},"version":{{json .ServerVersion}}}'
    info = json.loads(query([*prefix, 'info', '--format', fmt]))
    if info.get('os') != 'linux' or not info.get('id') or not info.get('version'):
        fail('LINUX_DAEMON_NOT_READY')
    socket = '/var/run/docker.sock' if 'docker desktop' in info.get('system', '').lower() else endpoint[len('unix://'):]
    info.update(endpoint=endpoint, socketSource=socket)
    return prefix, info


def image_info(prefix, image):
    if not IMAGE.fullmatch(image):
        fail('IMAGE_REFERENCE_INVALID')
    fmt = '{"id":{{json .Id}},"os":{{json .Os}},"arch":{{json .Architecture}},"runtime":{{json (index .Config.Labels "science.nfcore.runtime")}}}'
    info = json.loads(query([*prefix, 'image', 'inspect', '--format', fmt, image]))
    if info.get('runtime') != '1' or info.get('os') != 'linux':
        fail('BUILD_THE_BUNDLED_RUNTIME_IMAGE_FIRST')
    return info


def bootstrap_choice(prefix, info, args):
    """Provisioning has its own real-user choice; --execute is not that choice."""
    if not sys.stdin.isatty():fail('AWAITING_REAL_USER_BOOTSTRAP_VERSION_CHOICE_RUN_IN_USER_TERMINAL')
    import version_policy
    pinned = 'nfcore/tools:4.1.0@sha256:39d1e36d62fb834faff31dd2ec7d47ad3450115cd0d99fc9cc2f1b88869b32ed'
    rows=[]
    for name,(url,kind) in version_policy.OFFICIAL.items():
        try:latest=version_policy.official(url,kind);error=None
        except Exception as problem:latest=None;error=str(problem)
        rows.append({'id':name,'currentVersion':None,'currentObservation':'TARGET_NOT_OBSERVED','latestStable':latest,'sourceURL':url,'checkedAt':datetime.now(timezone.utc).isoformat(),'verification':'LIVE' if latest else 'LATEST_NOT_VERIFIED','error':error})
    plan={'format':'science-docker-bootstrap/1','status':'AWAITING_VERSION_DECISION','scope':'INSTALL_FIXED_IMAGE_ONLY; NOT_SCIENTIFIC_EXECUTION','targetTag':args.image,'daemonId':info['id'],'platform':args.platform or info.get('arch'),'plannedBase':pinned,'software':rows}
    print(json.dumps(plan,indent=2),file=sys.stderr)
    print('目标环境尚未安装/观测；固定镜像选择只授权引导安装。正式分析仍须实际版本预检。',file=sys.stderr)
    answer=input('keep 保留固定镜像 / update 解析已发布 nf-core 最新镜像 / specify 输入固定 nfcore/tools:VERSION@sha256:DIGEST：').strip()
    if answer=='keep':selected=pinned;action='KEEP'
    elif answer=='update':
        latest=next(row['latestStable'] for row in rows if row['id']=='nf-core')
        if not latest:fail('BOOTSTRAP_LATEST_NOT_VERIFIED_NO_SILENT_FALLBACK')
        reference='nfcore/tools:'+latest
        manifest=json.loads(query([*prefix,'manifest','inspect','--verbose',reference],timeout=30));entries=manifest if isinstance(manifest,list) else [manifest]
        wanted=(args.platform or ('linux/'+str(info.get('arch','amd64')).replace('x86_64','amd64').replace('aarch64','arm64'))).split('/')[-1]
        digests=[entry.get('Descriptor',{}).get('digest') for entry in entries if entry.get('Descriptor',{}).get('platform',{}).get('architecture',wanted)==wanted]
        if not digests or not re.fullmatch(r'sha256:[0-9a-f]{64}',digests[0] or ''):fail('BOOTSTRAP_NEW_IMAGE_DIGEST_UNRESOLVED')
        selected=reference+'@'+digests[0];action='UPDATE'
    elif answer=='specify':selected=input('固定镜像 reference：').strip();action='SPECIFY'
    else:fail('BOOTSTRAP_EXPLICIT_CHOICE_REQUIRED_SILENCE_IS_NOT_KEEP')
    if not re.fullmatch(r'nfcore/tools:[0-9][a-zA-Z0-9.+_-]*@sha256:[0-9a-f]{64}',selected):fail('BOOTSTRAP_RESOLVED_OFFICIAL_IMAGE_REQUIRED')
    receipt=version_policy.sign({**plan,'status':'READY_FOR_BOOTSTRAP_ONLY','selectedBase':selected,'action':action,'choiceSource':'INTERACTIVE_CLI_USER','decidedAt':datetime.now(timezone.utc).isoformat()})
    return selected,receipt


def canonical_root(value):
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_dir() or path == Path('/') or path == Path.home() or any(c in str(path) for c in ',\n\r'):
        fail('SPECIFIC_PROJECT_OR_DATA_DIRECTORY_REQUIRED')
    return str(path)


def option(args, key):
    if key not in args:
        return None
    index = args.index(key)
    if index + 1 == len(args):
        fail('OPTION_VALUE_REQUIRED:' + key)
    return args[index + 1]


def runtime_for(args, prefix, info, command):
    project = canonical_root(args.project)
    read_roots = sorted(set(canonical_root(p) for p in args.read_root))
    if project in read_roots or any(Path(project).is_relative_to(Path(p)) for p in read_roots):
        fail('READ_ROOT_OVERLAPS_WRITABLE_PROJECT')
    selected = args.image or DEFAULT_IMAGE
    previous = None
    helper = None
    output_key = '--out' if command[0] == 'inspect' else '--run-dir' if command[0] in ['prepare', 'launch', 'resume', 'status'] else None
    if output_key and option(command, output_key):
        output = (Path(project) / option(command, output_key)).resolve()
        if not output.is_relative_to(Path(project)):
            fail('RUN_DIRECTORY_OUTSIDE_PROJECT')
    if command[0] in ['launch', 'resume']:
        run_dir = option(command, '--run-dir')
        if not run_dir:
            fail('RUN_DIRECTORY_REQUIRED')
        directory = (Path(project) / run_dir).resolve()
        if not directory.is_relative_to(Path(project)):
            fail('RUN_DIRECTORY_OUTSIDE_PROJECT')
        raw = (directory / 'plan.json').read_bytes()
        if hashlib.sha256(raw).hexdigest() != option(command, '--expected-plan-sha256'):
            fail('PLAN_HASH_MISMATCH')
        plan = json.loads(raw)
        previous = plan.get('dockerRuntime')
        if not previous:
            fail('PREPARE_THIS_PLAN_WITH_DOCKER_FIRST')
        if previous['project'] != project:
            fail('PLAN_PROJECT_CHANGED')
        if args.read_root and previous['readRoots'] != read_roots:
            fail('PLAN_MOUNTS_CHANGED')
        read_roots = [canonical_root(p) for p in previous['readRoots']]
        selected = args.image or previous['imageId']
        helper = str(directory / 'nfcore-helper.py')
        if hashlib.sha256(Path(helper).read_bytes()).hexdigest() != plan['frozenFiles']['nfcore-helper.py']:
            fail('PLAN_HELPER_CHANGED')
    image = image_info(prefix, selected)
    if previous and image['id'] != previous['imageId']:
        fail('PLAN_IMAGE_CHANGED')
    runtime = {'format': 'science-nfcore-docker/1', 'imageId': image['id'], 'imageArchitecture': image['arch'],
               'daemonId': info['id'], 'project': project, 'readRoots': read_roots,
               'cacheRoot': str(Path(project) / '.science-nfcore-runtime' / image['id'].split(':')[1][:16]),
               'uid': os.getuid(), 'gid': os.getgid(), 'socketSource': args.socket_source or info['socketSource']}
    if previous and runtime != previous:
        fail('PLAN_RUNTIME_CHANGED_PREPARE_NEW_PLAN')
    return runtime, helper


def container_command(prefix, runtime, name, command, helper=None):
    socket_required = command[0] in ['launch', 'resume', '_smoke']
    argv = [*prefix, 'run', '--rm', '--init', '--pull', 'never', '--name', name, '--hostname', name,
            '--label', 'science.nfcore.dispatch=' + name, '--user', f"{runtime['uid']}:{runtime['gid']}",
            '--workdir', runtime['project'], '--env', 'SCIENCE_NFCORE_CONTAINER=' + json.dumps(runtime),
            '--mount', 'type=bind,src=' + runtime['project'] + ',dst=' + runtime['project']]
    for root in runtime['readRoots']:
        argv += ['--mount', 'type=bind,src=' + root + ',dst=' + root + ',readonly']
    if socket_required:
        source = runtime['socketSource']
        if not source.startswith('/') or any(c in source for c in ',\n\r'):
            fail('SOCKET_SOURCE_INVALID')
        # Desktop daemon socket belongs to root inside its VM; rootless Linux uses its own group.
        group = os.stat(source).st_gid if Path(source).exists() and sys.platform != 'darwin' else 0
        argv += ['--group-add', str(group), '--env', 'DOCKER_HOST=unix:///var/run/docker.sock',
                 '--mount', 'type=bind,src=' + source + ',dst=/var/run/docker.sock']
    import version_policy
    authority=version_policy.ensure_authority();analysis=command[0] in ['launch','resume','_smoke'];source=authority/'public.pem' if analysis else authority;target='/opt/science/version-authority/public.pem' if analysis else '/opt/science/version-authority'
    argv+=['--env','SCIENCE_VERSION_AUTHORITY=/opt/science/version-authority','--mount','type=bind,src='+str(source)+',dst='+target+',readonly','--mount','type=bind,src='+str(HERE)+',dst=/opt/science/current-helpers,readonly']
    if command[0]=='_smoke':argv+=['--mount','type=bind,src='+str(HERE.parent/'docker')+',dst=/opt/science/current-docker,readonly','--entrypoint','python3']
    argv.append(runtime['imageId'])
    if command[0]=='_smoke':argv.append('/opt/science/current-docker/entrypoint.py')
    if command[0]!='_smoke':
        argv += ['--plan-helper', helper or '/opt/science/current-helpers/nfcore.py']
    return [*argv, *command]


def run_container(args, prefix, info, command):
    if not command or command[0] not in COMMANDS | {'_smoke'}:
        fail('HELPER_COMMAND_REQUIRED')
    runtime, helper = runtime_for(args, prefix, info, command)
    if command[0] in ('launch', 'resume'):
        import run_monitor
        run_monitor.register(runtime['project'], Path(runtime['project']) / option(command, '--run-dir'))
    name = 'science-nfcore-' + uuid.uuid4().hex[:16]
    if command[0]=='_smoke':
        import version_policy
        receipt_path=getattr(args,'version_receipt',None)
        if not receipt_path:fail('AWAITING_VERSION_DECISION_RUN_DOCKER_VERSIONS_FIRST')
        receipt=json.loads(Path(receipt_path).read_text());version_policy.verify_signature(receipt)
        if receipt.get('status')!='READY' or receipt.get('environment',{}).get('container')!=runtime:fail('VERSION_RECEIPT_ENVIRONMENT_MISMATCH')
    argv = container_command(prefix, runtime, name, command, helper)
    log_dir = Path(runtime['project']) / '.science-nfcore-runtime/dispatches'
    if not log_dir.resolve().is_relative_to(Path(runtime['project'])):
        fail('DISPATCH_DIRECTORY_OUTSIDE_PROJECT')
    log_dir.mkdir(parents=True, exist_ok=True)
    event = {'state': 'DISPATCHING', 'name': name, 'runtime': runtime, 'command': command,
             'started': datetime.now(timezone.utc).isoformat(), 'scientificValidation': 'NOT_RUN'}
    record = log_dir / (name + '.json')
    record.write_text(json.dumps(event, indent=2) + '\n')
    child = None
    interrupted = False
    handlers = {}

    def stop(signum, _frame):
        nonlocal interrupted
        interrupted = True
        try:
            query([*prefix, 'stop', '--time', '20', name], timeout=25)
        except (ValueError, subprocess.SubprocessError):
            pass
        if child is not None and child.poll() is None:
            child.terminate()

    for sig in [signal.SIGINT, signal.SIGTERM]:
        handlers[sig] = signal.signal(sig, stop)
    try:
        if interrupted:
            event.update(state='STOPPED_BEFORE_START', exitCode=130)
            return 130
        child = subprocess.Popen(argv, env=client_environment())
        if interrupted:
            stop(signal.SIGTERM, None)
        code = child.wait()
        if code:
            # Stop only this named owned controller. Task containers may still need independent verification.
            try:
                owned = query([*prefix, 'inspect', '--format', '{{index .Config.Labels "science.nfcore.dispatch"}}', name])
                if owned == name:
                    query([*prefix, 'stop', '--time', '20', name], timeout=25)
            except (ValueError, subprocess.SubprocessError):
                pass
        event.update(state='STOP_REQUESTED_TASK_STATE_UNKNOWN' if interrupted else 'CONTROLLER_EXITED', exitCode=code,
                     ended=datetime.now(timezone.utc).isoformat())
        return 130 if interrupted else code
    except BaseException as error:
        event.update(state='CONTROLLER_STATE_UNKNOWN', error=type(error).__name__, ended=datetime.now(timezone.utc).isoformat())
        if child is not None and child.poll() is None:
            stop(signal.SIGTERM, None)
        raise
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
        record.write_text(json.dumps(event, indent=2) + '\n')


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    sub = root.add_subparsers(dest='action', required=True)
    doctor = sub.add_parser('doctor'); doctor.add_argument('--image', default=DEFAULT_IMAGE)
    build = sub.add_parser('build'); build.add_argument('--image', default=DEFAULT_IMAGE)
    build.add_argument('--platform', choices=['linux/amd64', 'linux/arm64']); build.add_argument('--execute', action='store_true')
    for name in ['run', 'smoke']:
        run = sub.add_parser(name); run.add_argument('--project', required=True)
        run.add_argument('--image'); run.add_argument('--read-root', action='append', default=[])
        run.add_argument('--socket-source')
        if name == 'run':run.add_argument('helper_args', nargs=argparse.REMAINDER)
        else:run.add_argument('--execute', action='store_true');run.add_argument('--version-receipt',required=True)
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    prefix, info = daemon()
    if args.action == 'doctor':
        try:
            image = image_info(prefix, args.image); state = 'DOCKER_AND_IMAGE_PRESENT_RUNTIME_NOT_TESTED'
        except ValueError:
            image = None; state = 'RUNTIME_IMAGE_NOT_READY'
        print(json.dumps({'status': state, 'daemon': info, 'image': image, 'next': 'docker build --execute' if image is None else 'docker smoke --project PROJECT --execute', 'pipelineExecution': 'NOT_RUN'}, indent=2))
        return 0
    if args.action == 'build':
        if not args.execute:fail('BUILD_REQUIRES_EXECUTE_DOWNLOADS_RUNTIME_IMAGES')
        if not IMAGE.fullmatch(args.image) or args.image.startswith('sha256:') or '@' in args.image:fail('BUILD_TAG_REQUIRED')
        if not sys.stdin.isatty():fail('AWAITING_REAL_USER_BOOTSTRAP_VERSION_CHOICE_RUN_IN_USER_TERMINAL')
        try:existing=query([*prefix,'image','inspect','--format','{{.Id}}',args.image])
        except ValueError:existing=None
        if existing:fail('IMMUTABLE_EXISTING_IMAGE_TAG_USE_NEW_TAG')
        selected_base,bootstrap_receipt=bootstrap_choice(prefix,info,args)
        with tempfile.TemporaryDirectory(prefix='science-nfcore-build-') as directory:
            directory = Path(directory)
            for name in ['Dockerfile', 'entrypoint.py', 'smoke.nf']:
                shutil.copyfile(HERE.parent / 'docker' / name, directory / name)
            shutil.copyfile(HERE / 'nfcore.py', directory / 'nfcore.py')
            shutil.copyfile(HERE / 'version_policy.py', directory / 'version_policy.py')
            shutil.copyfile(HERE / 'run_monitor.py', directory / 'run_monitor.py')
            shutil.copyfile(HERE.parent / 'references/catalog.json', directory / 'catalog.json')
            argv = [*prefix, 'build', '--tag', args.image,'--build-arg','SCIENCE_NFCORE_BASE='+selected_base]
            if args.platform:argv += ['--platform', args.platform]
            result = subprocess.run([*argv, str(directory)], stdout=sys.stderr, stderr=sys.stderr, timeout=1800, env=client_environment())
            if result.returncode:return result.returncode
        print(json.dumps({'status': 'IMAGE_BUILT_RUNTIME_NOT_TESTED', 'image': image_info(prefix, args.image), 'tag': args.image,'bootstrapDecision':bootstrap_receipt,'actualSoftwarePreflight':'NOT_RUN; run versions in this actual image before science'}, indent=2))
        return 0
    if args.action == 'smoke':
        if not args.execute:fail('SMOKE_REQUIRES_EXECUTE')
        command = ['_smoke','--version-receipt',str(Path(args.version_receipt).resolve())]
    else:
        command = args.helper_args
        if command[:1] == ['--']:command = command[1:]
        if command[:1] == ['_smoke']:fail('USE_SMOKE_COMMAND_WITH_EXECUTE')
    return run_container(args, prefix, info, command)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({'status': 'ERROR', 'error': str(error)[:1000], 'pipelineSuccess': 'NOT_ESTABLISHED'}))
        sys.exit(1)
