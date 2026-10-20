"""Read-only, bounded nf-core telemetry; no shell commands or task execution."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket
import time

REGISTRY = '.science/monitor/runs'
LIMIT = 4 * 1024 * 1024
CODE_LIMIT = 64 * 1024
CODE_BUDGET = 256 * 1024


def small_json(path):
    path = Path(path)
    if path.is_symlink() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError('MONITOR_METADATA_LIMIT')
    return json.loads(path.read_text(encoding='utf-8'))


def register(project, run_dir, alias=None, remote_project=None):
    """A failed telemetry registration must never abort an authorized analysis."""
    try:
        project = Path(project).resolve()
        directory = project / REGISTRY
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not directory.resolve().is_relative_to(project):
            return
        target = str(run_dir) if alias else str(Path(run_dir).resolve())
        entry = {'format': 'science-run-monitor/1', 'runDirectory': target,
                 'source': 'ssh' if alias else 'local', 'registeredAt': time.time()}
        if alias:
            entry.update(alias=alias, remoteProject=remote_project)
        # Stable identity across resume; each snapshot uses current.json's exact attempt.
        identity = hashlib.sha256((str(alias) + '\0' + str(remote_project) + '\0' + target).encode()).hexdigest()[:24]
        temporary = directory / (identity + '.' + str(os.getpid()) + '.tmp')
        temporary.write_text(json.dumps(entry) + '\n', encoding='utf-8')
        temporary.chmod(0o600)
        temporary.replace(directory / (identity + '.json'))
    except (OSError, ValueError):
        pass


def tail(path, limit=LIMIT):
    with Path(path).open('rb') as stream:
        size = stream.seek(0, 2)
        stream.seek(max(0, size - limit))
        data = stream.read(limit)
    if size > limit:
        data = data.partition(b'\n')[2]
    # An incomplete last line is a concurrently written event, not evidence yet.
    if data and not data.endswith(b'\n'):
        data = data.rpartition(b'\n')[0]
    return data.decode('utf-8-sig', errors='replace'), size > limit


def tasks(directory, sources=None):
    """Merge launch/finish log events with terminal trace rows, including retries."""
    observations = {}
    truncated = False
    for name in ('nextflow.log', 'trace.tsv'):
        if not (directory / name).resolve().is_relative_to(directory.resolve()):
            raise ValueError('MONITOR_LOG_OUTSIDE_ATTEMPT')
    log = directory / 'nextflow.log'
    if log.is_file():
        text, clipped = tail(log)
        truncated |= clipped
        for line in text.splitlines():
            event = re.search(r'(Submitted process|Cached process|Task completed) > (.+)', line)
            if event:
                name = event[2].strip()
                observations[name] = {'name': name[:512], 'status': 'RUNNING' if event[1] == 'Submitted process' else 'CACHED' if event[1] == 'Cached process' else 'COMPLETED'}
                if sources is not None and event[1] == 'Submitted process':
                    task_hash = re.search(r'\[([a-f0-9]{2}/[a-f0-9]{6,64})\]\s+Submitted process', line)
                    # Clear the old retry's location even when the new event has no hash.
                    sources[name[:512]] = task_hash[1] if task_hash else None
            # Nextflow's task monitor logs completion before/alongside its trace row.
            event = re.search(r'Task completed > TaskHandler\[.*?name: (.*?); status: COMPLETED; exit: (-?\d+);', line)
            if event:
                name = event[1].strip()
                observations[name] = {'name': name[:512], 'status': 'COMPLETED' if event[2] == '0' else 'FAILED'}
    trace = directory / 'trace.tsv'
    if trace.is_file():
        # Read a bounded tail, retaining the header even for very large runs.
        with trace.open('rb') as stream:
            header = stream.readline(8192).decode('utf-8-sig', errors='replace')
        text, clipped = tail(trace)
        truncated |= clipped
        if clipped:
            text = header + text
        rows = csv.DictReader(io.StringIO(text), delimiter='\t')
        if rows.fieldnames and {'name', 'status'}.issubset(rows.fieldnames):
            latest = {}
            for row in rows:
                name = (row.get('name') or '')[:512]
                if not name:
                    continue
                status = row.get('status', 'UNKNOWN')
                # Names identify sample tasks; the last retry wins, including CACHED.
                attempt = int(row['attempt']) if (row.get('attempt') or '').isdigit() else 0
                if name not in latest or attempt >= latest[name][0]:
                    latest[name] = (attempt, {'name': name, 'status': status if status in ('COMPLETED', 'CACHED', 'FAILED', 'ABORTED', 'RUNNING', 'SUBMITTED') else 'UNKNOWN'}, row.get('hash'))
            for name, (_, value, task_hash) in latest.items():
                # A new submission after a failed trace row is a running retry.
                if observations.get(name, {}).get('status') in ('RUNNING', 'CACHED', 'COMPLETED') and value['status'] in ('FAILED', 'ABORTED'):
                    continue
                observations[name] = value
                if sources is not None and name not in sources:
                    sources[name] = task_hash
    result = list(observations.values())
    return result[-4000:], truncated or len(result) > 4000


def executing_code(directory, observations, sources, budget):
    """Read the exact generated task body, never the Nextflow launcher/wrapper."""
    result = []
    work = directory / 'work'
    for task in [t for t in observations if t['status'] == 'RUNNING'][:8]:
        item = {'name': task['name'], 'language': 'shell', 'code': None, 'reason': 'TASK_CODE_NOT_AVAILABLE'}
        result.append(item)
        task_hash = sources.get(task['name']) or ''
        if not re.fullmatch(r'[a-f0-9]{2}/[a-f0-9]{6,64}', task_hash) or budget[0] <= 0:
            continue
        try:
            if not work.resolve().is_relative_to(directory):
                continue
            prefix, suffix = task_hash.split('/')
            bucket = work / prefix
            if not bucket.resolve().is_relative_to(work.resolve()):
                continue
            matches = []
            with os.scandir(bucket) as entries:
                for index, entry in enumerate(entries):
                    if index >= 4096:
                        matches = []
                        break
                    if entry.name.startswith(suffix) and re.fullmatch(r'[a-f0-9]{6,64}', entry.name) and entry.is_dir(follow_symlinks=False):
                        matches.append(Path(entry.path))
            if len(matches) != 1:
                continue  # A shortened hash must resolve unambiguously.
            path = matches[0] / '.command.sh'
            if path.is_symlink() or not path.resolve().is_relative_to(work.resolve()) or not path.is_file():
                continue
            limit = min(CODE_LIMIT, budget[0])
            with path.open('rb') as stream:
                data = stream.read(limit + 1)
            clipped = len(data) > limit
            data = data[:limit]
            budget[0] -= len(data)
            code = data.decode('utf-8', errors='replace')
            language = 'python' if re.match(r'#![^\n]*python', code) else 'r' if re.match(r'#![^\n]*Rscript', code) else 'shell'
            item.update(code=code, language=language, path=str(path), truncated=clipped, reason=None)
        except (OSError, ValueError):
            pass
    return result


def observe_run(root, value, code_budget=None):
    root = Path(root).resolve()
    directory = Path(value)
    if not directory.is_absolute():
        directory = root / directory
    directory = directory.resolve()
    if not directory.is_relative_to(root):
        raise ValueError('MONITOR_RUN_OUTSIDE_PROJECT')
    plan = small_json(directory / 'plan.json')
    if plan.get('format') != 'science-nfcore-plan/1' or not re.fullmatch(r'nf-core/[a-z][a-z0-9-]{1,63}', plan.get('pipeline', '')):
        raise ValueError('MONITOR_INVALID_PLAN')
    result = {'id': hashlib.sha256(str(directory).encode()).hexdigest()[:24], 'pipeline': plan['pipeline'],
              'revision': str(plan.get('requestedRevision', plan.get('revision', '')))[:100],
              'runDirectory': str(directory), 'state': 'PREPARED_NOT_RUN', 'tasks': [], 'executingCode': [], 'truncated': False}
    if (directory / 'current.json').is_file():
        current = small_json(directory / 'current.json')
        attempt = (directory / current['attempt']).resolve()
        if not attempt.is_relative_to(directory / 'attempts'):
            raise ValueError('MONITOR_ATTEMPT_OUTSIDE_RUN')
        state = small_json(attempt / 'result.json')
        result.update(state=str(state.get('state', 'UNKNOWN'))[:100], runName=str(current.get('runName', ''))[:100],
                      started=state.get('started'), ended=state.get('ended'), attempt=current['attempt'])
        sources = {}
        result['tasks'], result['truncated'] = tasks(attempt, sources)
        if result['state'] == 'RUNNING':
            result['executingCode'] = executing_code(directory, result['tasks'], sources, code_budget if code_budget is not None else [CODE_BUDGET])
            result['codeTasksOmitted'] = max(0, sum(t['status'] == 'RUNNING' for t in result['tasks']) - 8)
    params = small_json(directory / 'params.json') if (directory / 'params.json').is_file() else {}
    result['parameters'] = {key: params[key] for key in ('aligner', 'pseudo_aligner', 'skip_alignment', 'skip_pseudo_alignment', 'tools', 'genome', 'protocol') if key in params and isinstance(params[key], (str, bool))}
    return result


def cpu_ticks():
    values = [int(n) for n in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
    return sum(values), values[3] + (values[4] if len(values) > 4 else 0)


def host_metrics(root):
    result = {'sampledAt': time.time() * 1000, 'hostname': socket.gethostname(), 'scope': 'HOST',
              'cpuPercent': None, 'memoryUsed': None, 'memoryTotal': None, 'diskUsed': None, 'diskTotal': None}
    try:
        before = cpu_ticks()
        time.sleep(0.12)
        after = cpu_ticks()
        total = after[0] - before[0]
        result['cpuPercent'] = max(0, min(100, 100 * (1 - (after[1] - before[1]) / total))) if total > 0 else None
    except (OSError, ValueError, IndexError):
        pass
    try:
        memory = {k: int(v.split()[0]) * 1024 for k, v in (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())}
        if 'MemAvailable' in memory:
            result.update(memoryTotal=memory['MemTotal'], memoryUsed=memory['MemTotal'] - memory['MemAvailable'])
    except (OSError, ValueError, KeyError):
        pass
    try:
        disk = shutil.disk_usage(root)
        result.update(diskUsed=disk.used, diskTotal=disk.total, diskPath=str(root))
    except OSError:
        pass
    return result


def snapshot(request):
    root = Path(request['root']).resolve(strict=True)
    runs = []
    code_budget = [CODE_BUDGET]
    for value in request.get('runs', [])[:24]:
        try:
            runs.append(observe_run(root, value, code_budget))
        except (OSError, ValueError, KeyError, TypeError):
            runs.append({'runDirectory': str(value)[:4096], 'state': 'MONITORING_UNAVAILABLE', 'tasks': []})
    return {'metrics': host_metrics(root), 'runs': runs}


if __name__ == '__main__':
    import sys
    try:
        print(json.dumps(snapshot(json.loads(sys.stdin.buffer.readline(65536)))))
    except Exception as error:
        print(json.dumps({'error': str(error)[:200]}))
        sys.exit(1)
