"""Container entrypoint: private project cache and the unchanged supervised helper."""
import csv
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid


def initialize():
    runtime = json.loads(os.environ['SCIENCE_NFCORE_CONTAINER'])
    project = Path(runtime['project'])
    cache = Path(runtime['cacheRoot'])
    if not cache.resolve().is_relative_to(project.resolve()):
        raise ValueError('CACHE_OUTSIDE_PROJECT')
    cache.mkdir(parents=True, exist_ok=True)
    for name in ['home', 'nextflow', 'assets']:
        if not (cache / name).resolve().is_relative_to(project.resolve()):
            raise ValueError('CACHE_SYMLINK_OUTSIDE_PROJECT')
        (cache / name).mkdir(exist_ok=True)
    with (cache / 'seed.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (cache / 'seed-complete').exists():
            shutil.copytree('/opt/science/nextflow-seed', cache / 'nextflow', dirs_exist_ok=True)
            (cache / 'seed-complete').write_text(runtime['imageId'])
    os.environ.update(HOME=str(cache / 'home'), NXF_HOME=str(cache / 'nextflow'),
                      NXF_ASSETS=str(cache / 'assets'), XDG_CACHE_HOME=str(cache / 'home/cache'))
    return runtime


def smoke(runtime):
    """Tiny real Nextflow/Docker mount and cache test, not an nf-core biological workflow."""
    work = Path(runtime['project']) / ('smoke-' + uuid.uuid4().hex[:12])
    work.mkdir()
    source = work / 'input.txt'
    source.write_text('synthetic\nmount\ncache\n')
    schema = {'$schema': 'https://json-schema.org/draft/2020-12/schema', 'title': 'Engineering smoke only',
              'type': 'object', 'properties': {'input': {'type': 'string'}, 'outdir': {'type': 'string'}},
              'required': ['input', 'outdir']}
    (work / 'schema.json').write_text(json.dumps(schema))
    (work / 'nextflow.config').write_text("params { input = null; outdir = null }\ndocker.runOptions = '-u " + str(runtime['uid']) + ':' + str(runtime['gid']) + "'\n")
    (work / 'params.json').write_text(json.dumps({'input': str(source), 'outdir': str(work / 'results')}))
    shutil.copyfile('/opt/science/smoke.nf', work / 'smoke.nf')
    results = []
    commands = [['nf-core', 'pipelines', 'schema', 'validate', str(work / 'schema.json'), str(work / 'params.json')]]
    name = 'science_docker_' + uuid.uuid4().hex[:10]
    for attempt in ['first', 'resume']:
        argv = ['nextflow', '-log', str(work / (attempt + '.log')), 'run', str(work / 'smoke.nf'),
                '-params-file', str(work / 'params.json'), '-work-dir', str(work / 'work'),
                '-with-docker', runtime['imageId'], '-with-trace', str(work / (attempt + '-trace.tsv')),
                '-with-report', str(work / (attempt + '-report.html')), '-with-timeline', str(work / (attempt + '-timeline.html')),
                '-ansi-log', 'false', '-name', name if attempt == 'first' else name + '_resume']
        if attempt == 'resume':
            argv.extend(['-resume', name])
        commands.append(argv)
    for index, argv in enumerate(commands):
        with (work / (str(index) + '-console.log')).open('w') as log:
            completed = subprocess.run(argv, cwd=work, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, timeout=180)
        results.append({'argv': argv, 'exitCode': completed.returncode})
        if completed.returncode:
            break
    output = work / 'results/verified.json'
    matches = output.exists() and json.loads(output.read_text()) == {'sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'lines': 3}
    cache_hit = False
    if (work / 'resume-trace.tsv').exists():
        with (work / 'resume-trace.tsv').open() as stream:
            cache_hit = any(row.get('status') == 'CACHED' for row in csv.DictReader(stream, delimiter='\t'))
    passed = len(results) == 3 and all(item['exitCode'] == 0 for item in results) and matches and cache_hit
    report = {'status': 'REAL_DOCKER_SMOKE_PASS' if passed else 'SMOKE_FAILED', 'directory': str(work),
              'runtime': runtime, 'commands': results, 'outputBytesVerified': matches, 'resumeCacheHit': cache_hit,
              'fullNfcorePipeline': 'NOT_RUN', 'scientificValidation': 'NOT_RUN'}
    (work / 'smoke-result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if passed else 2


if __name__ == '__main__':
    runtime = initialize()
    args = sys.argv[1:]
    if args[:1] == ['_smoke']:
        sys.path.insert(0,'/opt/science/current-helpers')
        import version_policy
        if args[1:2]!=['--version-receipt'] or len(args)!=3:raise ValueError('AWAITING_VERSION_DECISION')
        receipt=json.loads(Path(args[2]).read_text());version_policy.verify(receipt,'science/engineering-smoke',receipt['revision'])
        sys.exit(smoke(runtime))
    helper = '/opt/science/scripts/nfcore.py'
    if args[:1] == ['--plan-helper']:
        helper, args = args[1], args[2:]
    os.execv(sys.executable, [sys.executable, helper, *args])
