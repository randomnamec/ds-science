"""Windows implementation of the signed compute-runner/3 protocol."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import threading
import uuid

import runner as core
import win32_job as win


def environment(extra=None):
    result = {k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA')}
    result.update({'PYTHONUTF8':'1','PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONPATH':'',
                   'R_ENVIRON_SITE':'NUL','R_PROFILE_SITE':'NUL','R_ENVIRON_USER':'NUL','R_PROFILE_USER':'NUL'})
    result.update(extra or {})
    return result


def command(argv, timeout=30, env_extra=None):
    return subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', timeout=timeout,
                          env=environment(env_extra), creationflags=subprocess.CREATE_NO_WINDOW)


# The signature, immutable payload, dispatch drift, revocation and collection
# contracts are shared with Linux. Only OS operations have Windows implementations.
core.command = command


def runtime_roots(policy, executable):
    roots = [Path(p).resolve(strict=True) for p in policy.get('runtime_roots', [])]
    core.require(roots and any(Path(executable).is_relative_to(p) for p in roots), 'WINDOWS_RUNTIME_ROOTS_REQUIRED')
    for path in roots:
        core.require(path != Path(path.anchor) and not Path(policy['state_root']).is_relative_to(path)
                     and not Path(policy['key_path']).is_relative_to(path), 'UNSAFE_WINDOWS_RUNTIME_ROOT')
    return roots


def target_env(spec, work, temporary=None):
    temporary = str(temporary or work/'outputs'/'tmp')
    env = environment({'PATH':str(Path(spec['environment']['executable']).parent)+';'+os.environ.get('SystemRoot','C:\\Windows')+'\\System32',
                       'TEMP':temporary,'TMP':temporary,'TMPDIR':temporary,
                       'USERPROFILE':str(work/'outputs'),'HOME':str(work/'outputs'),
                       'LOCALAPPDATA':str(work/'outputs'/'tmp'),'APPDATA':str(work/'outputs'/'tmp'),
                       'MPLBACKEND':'Agg','MPLCONFIGDIR':str(work/'outputs'/'tmp'/'matplotlib'),
                       'SCIENCE_INPUTS':str(work/'inputs'),'SCIENCE_OUTPUTS':str(work/'outputs'),
                       'OPENBLAS_NUM_THREADS':str(spec['resources']['cpus']),'OMP_NUM_THREADS':str(spec['resources']['cpus'])})
    for key,value in spec['environment'].get('env', {}).items():
        core.require(key in ('R_LIBS_USER','R_LIBS','PYTHONPATH','CONDA_PREFIX'), 'UNSAFE_COMPUTE_ENV')
        env[key] = value
    return env


def native_run(policy, spec, work, name, out, err, callback):
    container = win.Container(name)
    job, process, scratch = None, None, None
    readers, failure, result = [], None, None
    confirmed = False
    try:
        roots = runtime_roots(policy, spec['environment']['executable'])
        for root in roots:
            container.path_metadata(root)
            container.grant(root, 'RX')
        if spec['language']=='r':
            for library in spec['environment'].get('locked',{}).get('libraryPaths',[]):
                path = Path(library).resolve(strict=True)
                core.require(any(path.is_relative_to(root) for root in roots), 'WINDOWS_R_LIBRARY_OUTSIDE_RUNTIME_ROOTS')
                # R installations can protect the library ACL from inheritance.
                container.grant(path,'RX')
        container.path_metadata(work)
        container.grant(work, 'RX')
        container.grant(work/'outputs', 'M')
        temporary = str(work/'outputs'/'tmp')
        if spec['language']=='r' and ' ' in temporary:
            # R rejects spaces in TEMP. A dedicated owned folder also works on
            # NTFS volumes where 8.3 aliases are disabled.
            scratch = Path(tempfile.mkdtemp(prefix='dsscience-',dir=Path(os.environ['SystemRoot'])/'Temp'))
            win.private_directory(scratch)
            container.path_metadata(scratch)
            container.grant(scratch,'M')
            temporary = str(scratch)
            core.require(' ' not in temporary, 'WINDOWS_R_TEMP_PATH_CONTAINS_SPACES')
        job = win.Job('Local\\'+name, spec['resources']['cpus'], spec['resources']['memory_mb'])
        argv = [spec['environment']['executable']] + (['-B','-s'] + ([str(work/'inputs'/'python-entry.py')] if spec.get('python_defaults')=='matplotlib-svg/1' else []) if spec['language']=='python' else ['--vanilla']) + [str(work/'inputs'/('code.py' if spec['language']=='python' else 'code.R'))]
        for arg in spec.get('argv', []):
            argv.append(str(work/arg.removeprefix('/')) if arg.startswith(('/inputs/','/outputs/')) else arg)
        streams = []
        def drain(fd, target, limit):
            tail = b""
            with os.fdopen(fd, 'rb', buffering=0) as source:
                while chunk := source.read(4096):
                    tail = (tail+chunk)[-limit:]
                    target.seek(0); target.write(tail); target.truncate(); target.flush()
        for target,limit in ((out,16000),(err,4000)):
            read_fd,write_fd = os.pipe()
            streams.append(os.fdopen(write_fd,'wb',buffering=0))
            reader = threading.Thread(target=drain,args=(read_fd,target,limit),daemon=True)
            reader.start(); readers.append(reader)
        try:
            process = win.spawn(argv, work/'outputs', target_env(spec, work, temporary), job, container, *streams)
            job.child_pid = win.bind(win.K,'GetProcessId',[win.W.HANDLE],win.W.DWORD)(process)
        finally:
            for stream in streams: stream.close()
        started = time.monotonic()
        while True:
            result = win.process_result(process)
            reason = callback(job, started)
            if reason or result is not None:
                # A successful parent does not leave detached descendants running.
                job.stop()
                result = result if result is not None else 1
                break
            time.sleep(.1)
    except Exception as error:
        failure = error
    finally:
        try:
            if job: job.stop()
            confirmed = True
        except Exception as error:
            failure = failure or error
        finally:
            if job: job.close()
        if process:
            win.close(process)
        for reader in readers: reader.join(timeout=5)
        if failure or result not in (None,0):
            for warning in container.permission_warnings:
                err.write(('\nRuntime read permission could not be added: '+warning+'\n').encode('utf-8')[-2000:])
        try:
            container.close()
        except Exception as error:
            failure = failure or error
        finally:
            try:
                if scratch: shutil.rmtree(scratch)
            except Exception as error:
                failure = failure or error
    if failure:
        failure.termination_confirmed = confirmed and getattr(failure, 'termination_confirmed', True)
        raise failure
    return result,reason


def prepare_work(path, spec):
    (path/'inputs').mkdir()
    (path/'outputs').mkdir()
    (path/'outputs'/'tmp').mkdir()
    # The signed hash is over UTF-8 bytes. Windows text mode must not add CRs.
    (path/'inputs'/('code.py' if spec['language']=='python' else 'code.R')).write_bytes(spec['code'].encode('utf-8'))
    if spec['language']=='python' and spec.get('python_defaults')=='matplotlib-svg/1':
        (path/'inputs'/'python-entry.py').write_bytes(core.python_entry())
    for item in spec['inputs']:
        core.require(core.safe_name(item['id']) and '/' not in item['id'], 'INVALID_INPUT_ID')
        core.stage_input({'type':'local'}, item, path/'inputs'/item['id'])
    for name,contents in spec.get('fixed_files', {}).items():
        core.require(core.safe_name(name) and '/' not in name and name not in ('code.py','code.R','python-entry.py'), 'INVALID_FIXED_INPUT')
        (path/'inputs'/name).write_bytes(contents.encode('utf-8'))


def probe(policy):
    # Verify a real AppContainer+Job launch, not just DLL availability.
    root = Path(policy['state_root'])
    test = root/('probe-'+uuid.uuid4().hex)
    test.mkdir()
    hidden = test/'private.txt'
    hidden.write_text('not for compute', encoding='utf-8')
    work = test/'work'; work.mkdir()
    # Probe a live listener, not an unused port. Windows may reject an isolated
    # connection with WSAEACCES or WSAECONNREFUSED, depending on its WFP rules.
    listener = socket.socket()
    listener.bind(('0.0.0.0',0)); listener.listen(8)
    hosts = {'127.0.0.1'}
    hosts.update(row[4][0] for row in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET))
    addresses = [(host,listener.getsockname()[1]) for host in sorted(hosts)]
    for address in addresses:
        with socket.create_connection(address,timeout=3): pass
    code = 'import pathlib,socket,os\nfor private in '+repr([str(hidden),policy['key_path']])+':\n try:\n  pathlib.Path(private).read_bytes()\n  raise AssertionError("private file readable")\n except PermissionError: pass\nfor address in '+repr(addresses)+':\n s=socket.socket(); s.settimeout(3)\n try:\n  s.connect(address)\n  raise AssertionError("network allowed")\n except OSError as e:\n  assert isinstance(e,TimeoutError) or e.winerror in (10013,10061),repr(e)\n finally: s.close()\npathlib.Path("ok.txt").write_text("isolated")\nprint("WINDOWS_ISOLATION_OK")\n'
    spec = {'code':code,'language':'python','inputs':[], 'environment':{'executable':sys.executable},'resources':{'cpus':1,'memory_mb':512}}
    try:
        prepare_work(work, spec)
        with (test/'stdout').open('wb') as out, (test/'stderr').open('wb') as err:
            result,reason = native_run(policy, spec, work, 'dsscience.probe.'+uuid.uuid4().hex, out, err,
                                      lambda job,started: 'TIMEOUT' if time.monotonic()-started>30 else None)
        core.require(result==0 and reason is None and (work/'outputs'/'ok.txt').read_text()=='isolated', 'WINDOWS_ISOLATION_PROBE_FAILED:'+ (test/'stderr').read_text(encoding='utf-8',errors='replace')[-2000:])
        return {'runner_version':'compute-runner/3','scheduler':'none','capabilities':{
            'enforcement':dict.fromkeys(('filesystem','network','process_tree','wall_time','cpu','memory','monitoring','cost'),True)|{'disk':False,'gpu':False},
            'available_resources':{'cpus':min(os.cpu_count() or 1,64),'gpus':0},
            'persistent_supervisor':True,'cpu_method':'WINDOWS_JOB_AFFINITY_AND_HARD_CAP','memory_method':'WINDOWS_JOB_MEMORY_LIMIT',
            'isolation':'APPCONTAINER_NO_NETWORK_CAPABILITIES','resume':False,'disk':'ADMISSION_AND_COLLECTION_LIMIT_ONLY',
            'self_test':'PRIVATE_FILE_DENIED_NETWORK_DENIED_OUTPUT_WRITTEN'}}
    finally:
        listener.close()
        shutil.rmtree(test, ignore_errors=True)


def execute_task(policy, path):
    request = json.loads((path/'request.json').read_text(encoding='utf-8'))
    spec,permit = request['spec'],request['permit']
    # Inputs remain in the protected control root until validation finishes.
    core.verify_dispatch(policy, path, request)
    work = path/'work'
    work.mkdir()
    prepare_work(work, spec)
    last_health = 0

    def health(job, started):
        nonlocal last_health
        if (path/'cancel-requested').exists(): return 'CANCELLED'
        if core.grant_revoked(policy, permit['grant_id'], permit['project']): return 'CANCELLED'
        if spec['wall_time_seconds'] is not None and time.monotonic()-started >= spec['wall_time_seconds']: return 'TIMEOUT'
        if time.monotonic()-last_health >= min(spec['health_interval_seconds'],1):
            last_health = time.monotonic()
            core.atomic_json(path/'health.json', {'heartbeat_at':time.time(),'runner_pid':os.getpid(),'child_pid':job.child_pid,'signals':{},'scientific_progress':'NOT_OBSERVED'})

    with (path/'stdout.log').open('wb') as out, (path/'stderr.log').open('wb') as err:
        result,reason = native_run(policy, spec, work, 'dsscience.'+path.name, out, err, health)
    # Results are copied only after the entire Job Object is empty. Reject all
    # reparse points, including junctions (which are not ordinary symlinks).
    for name in spec['output_paths']:
        source = work/'outputs'/name
        if not source.exists(): continue
        for parent in [source,*source.parents]:
            if parent == work/'outputs': break
            core.require(not parent.is_symlink() and not parent.is_junction(), 'OUTPUT_REPARSE_POINT')
        core.require(source.resolve().is_relative_to(work/'outputs') and source.is_file(), 'OUTPUT_OUTSIDE_SCOPE')
        target = path/'outputs'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source, target)
    core.atomic_json(path/'result.json', {'exit_code':result,'status':reason or ('COMPLETED' if result==0 else 'FAILED'),
                                       'termination_confirmed':True,'ended':time.time()})


def execute(policy, path):
    # Validation failures occur before launch; native_run attaches proof of Job
    # termination to later failures. Never release a reservation on stale state.
    core.require(path == core.job_path(policy, path.name), 'INVALID_WINDOWS_EXECUTE_PATH')
    try:
        execute_task(policy, path)
    except Exception as error:
        core.atomic_json(path/'result.json', {'exit_code':1, 'status':'FAILED',
            'termination_confirmed':getattr(error, 'termination_confirmed', True), 'ended':time.time()})
        with (path/'stderr.log').open('ab') as log:
            log.write(('\nSupervisor: '+str(error)+'\n').encode('utf-8')[-4000:])
        raise


def submit(policy, request, policy_path):
    core.verify_request(policy, request)
    with core.admission_lock(policy, request['permit']['job_id']) as closed:
        core.require(not closed.exists(), 'ADMISSION_CLOSED')
        core.verify_request(policy, request)
        path = core.job_path(policy, request['permit']['job_id'])
        if path.exists():
            return core.reconcile_locked(policy, {'id':path.name,'spec_hash':request['permit']['spec_hash']},None,None)
        path.mkdir()
        core.atomic_json(path/'request.json',request)
        prepare_work(path,request['spec'])
        remote = 'Local\\dsscience.'+path.name
        core.atomic_json(path/'owner.json', {'remote_id':remote,'project':request['spec']['project'],'spec_hash':request['permit']['spec_hash'],'submitted':time.time()})
        with (path/'supervisor.log').open('ab') as log:
            child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--policy',str(policy_path),'--execute',str(path)],
                        stdin=subprocess.DEVNULL,stdout=log,stderr=log,env=environment(),
                        creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW,close_fds=True)
        core.atomic_json(path/'supervisor.json',{'pid':child.pid})
        return {'remote_id':remote,'status':'SUBMITTED','supervised':True}


def status(policy, request, scheduler_rows=None):
    path,owner = core.owned(policy,request)
    if (path/'result.json').exists():
        result = json.loads((path/'result.json').read_text())
        return {'supervised':True,**{k:v for k,v in result.items() if k!='ended'}}
    # A missing/stale heartbeat never proves success or releases a reservation.
    heartbeat = json.loads((path/'health.json').read_text()) if (path/'health.json').exists() else None
    if heartbeat and time.time()-heartbeat['heartbeat_at']>10:
        return {'status':'UNKNOWN','supervised':False,'termination_confirmed':False,'heartbeat':heartbeat}
    return {'status':'RUNNING' if heartbeat else 'SUBMITTED','supervised':True,'termination_confirmed':False,'heartbeat':heartbeat}


core.status_one = status


def handle(policy, request, policy_path):
    action = request.get('action')
    if action=='probe': return probe(policy)
    if action=='submit': return submit(policy,request,policy_path)
    if action=='cancel':
        path,_ = core.owned(policy,request)
        observation = status(policy,request)
        if observation.get('termination_confirmed'): return observation
        (path/'cancel-requested').write_text('requested')
        deadline = time.monotonic()+20
        while time.monotonic()<deadline:
            observation = status(policy,request)
            if observation.get('termination_confirmed'): return observation
            time.sleep(.1)
        raise ValueError('WINDOWS_CANCEL_NOT_CONFIRMED; reservation retained')
    return core.handle(policy,request,policy_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--policy', required=True)
    parser.add_argument('--execute')
    args = parser.parse_args()
    path = Path(args.execute) if args.execute else None
    try:
        policy = core.load_policy(args.policy)
        if path:
            execute(policy,path)
            return 0
        print(json.dumps(handle(policy,json.loads(sys.stdin.buffer.readline(48*1048576)),args.policy)))
        return 0
    except Exception as error:
        # If dispatch failed before target creation, there is no scientific
        # process. If cleanup failed, leave termination explicitly unconfirmed.
        import traceback
        traceback.print_exc(file=sys.stderr)
        print(json.dumps({'error':str(error)}))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
