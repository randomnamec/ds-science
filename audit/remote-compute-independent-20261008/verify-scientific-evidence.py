"""Independent, local-only verification of pinned synthetic audit evidence.

This script does not use provider clients, remote backends, or research datasets.
It verifies numbers by covariance eigendecomposition, independent of recipe SVD.
"""
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path('/home/crafy/media/sdb/dsh/ds-science')
BASE = ROOT / 'audit/remote-compute-0.10.0-dev.6'
OUT = ROOT / 'audit/remote-compute-independent-20261008'
OUT.mkdir(parents=True, exist_ok=True)


def read(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def matrix(d, p):
    x = np.asarray(d['matrix'], dtype=float)
    x = x[:, [d['features'].index(f) for f in p['features']]]
    x = x[:, x.var(axis=0, ddof=1) > p['minVariance']]
    if p['center']:
        x = x - x.mean(axis=0)
    if p['scale']:
        x = x / x.std(axis=0, ddof=1)
    return x


def pca_evidence(d, p, r):
    x = matrix(d, p)
    gram = x.T @ x
    eig, v = np.linalg.eigh(gram)
    eig = eig[::-1]
    variance = eig / eig.sum()
    scores, loadings = np.asarray(r['scores']), np.asarray(r['loadings'])
    k = loadings.shape[1]
    checks = {
        'variance_max_abs_error': float(np.max(np.abs(variance - r['variance']))),
        'score_projection_max_abs_error': float(np.max(np.abs(x @ loadings - scores))),
        'loadings_orthogonality_max_abs_error': float(np.max(np.abs(loadings.T @ loadings - np.eye(k)))),
        'eigen_residual_relative': float(np.linalg.norm(gram @ loadings - loadings * eig[:k]) / np.linalg.norm(gram)),
        'n': int(x.shape[0]), 'features': int(x.shape[1]),
        'expected_PC1_fraction': float(variance[0]),
        'actual_PC1_fraction': float(r['variance'][0]),
        'method': 'Independent eigendecomposition of X^T X; score projection, eigen residual and orthogonality',
    }
    checks['verified'] = all(checks[k] < 1e-8 for k in [
        'variance_max_abs_error', 'score_projection_max_abs_error',
        'loadings_orthogonality_max_abs_error', 'eigen_residual_relative'])
    return checks


report = {'review_kind': 'INDEPENDENT_AI_CONTEXT_REVIEW', 'base_candidate': '0.10.0-dev.6',
          'external_operations': [], 'provider_calls': 0, 'live_remote': 'NOT_RUN',
          'engine_inventory': [], 'bundles': [], 'candidate_examples': [], 'pca': [], 'benchmarks': [], 'local_reruns': []}

for row in read(BASE / 'engines/results.json')['records']:
    result, figure = Path(row['result']), Path(row['figure'])
    figbytes = figure.read_bytes()
    signature = (figbytes.startswith(b'\x89PNG\r\n\x1a\n') or figbytes.startswith(b'%PDF') or
                 figbytes[:4] in [b'II*\x00', b'MM\x00*'] or b'<svg' in figbytes[:2000])
    report['engine_inventory'].append({'language': row['language'], 'label': row['label'],
        'result_path': str(result), 'result_sha256': sha(result), 'figure_sha256': sha(figure),
        'result_parseable': isinstance(read(result), dict), 'figure_signature_valid': signature,
        'result_bytes': result.stat().st_size, 'figure_bytes': figure.stat().st_size})

for lang in ['python', 'r']:
    for label in ['pca', 'pca-recompute', 'pca-benchmark']:
        req = read(BASE / 'engines' / lang / label / 'request.json')
        r = read(BASE / 'engines' / lang / label / 'results.json')
        check = pca_evidence(read(req['input']), req['parameters'], r)
        report['pca'].append({'source': f'engines/{lang}/{label}', **check})
    report['benchmarks'].append({'language': lang, 'style_result_semantic_equal':
        read(BASE/'engines'/lang/'pca/results.json') == read(BASE/'engines'/lang/'pca-style/results.json')})
    req = read(BASE / 'engines' / lang / 'roc-benchmark/request.json')
    d, r, p = read(req['input']), read(BASE/'engines'/lang/'roc-benchmark/results.json'), req['parameters']
    pos = [x[p['score']] for x in d['rows'] if x[p['label']] == p['positive']]
    neg = [x[p['score']] for x in d['rows'] if x[p['label']] != p['positive']]
    auc = sum((a>b) + 0.5*(a==b) for a in pos for b in neg)/(len(pos)*len(neg))
    report['benchmarks'].append({'language': lang, 'benchmark': 'ROC', 'independent_pairwise_auc': auc,
        'actual_auc': r['AUC'], 'verified': abs(auc-r['AUC']) < 1e-12})
    req = read(BASE / 'engines' / lang / 'km-benchmark/request.json')
    d, r, p = read(req['input']), read(BASE/'engines'/lang/'km-benchmark/results.json'), req['parameters']
    expected = {}
    for group in dict.fromkeys(x[p['group']] for x in d['rows']):
        rows = [x for x in d['rows'] if x[p['group']] == group]
        survival = 1.0; points = [1.0]
        for time in sorted({x[p['time']] for x in rows if x[p['event']] == p['eventValue']}):
            at_risk = sum(x[p['time']] >= time for x in rows)
            deaths = sum(x[p['time']] == time and x[p['event']] == p['eventValue'] for x in rows)
            survival *= 1 - deaths/at_risk; points.append(survival)
        expected[str(group)] = points
    actual = {s['group'].split('=')[-1]: [x['survival'] for x in s['curve']] for s in r['strata']}
    report['benchmarks'].append({'language': lang, 'benchmark': 'Kaplan-Meier point estimates',
        'expected': expected, 'actual': actual, 'verified': expected == actual,
        'confidence_interval_validation': 'NOT_RUN'})
    bundle = read(BASE/'managed-plots-final'/f'{lang}-reproduction.json')
    blobs = {x['sha256']: base64.b64decode(x['base64']) for x in bundle['blobs']}
    hashes = [{'id': a['id'], 'sha256': a['sha256'],
               'hash_verified': hashlib.sha256(blobs[a['sha256']]).hexdigest() == a['sha256'],
               'size_verified': len(blobs[a['sha256']]) == a['bytes']} for a in bundle['artifacts']]
    artifact = lambda i: next(a for a in bundle['artifacts'] if a['id'] == i)
    data = json.loads(blobs[artifact(bundle['spec']['inputId'])['sha256']])
    r = json.loads(blobs[artifact(bundle['revision']['resultArtifactId'])['sha256']])
    report['pca'].append({'source': f'managed-plots-final/{lang}-reproduction.json',
                         **pca_evidence(data, bundle['revision']['parameters'], r)})
    report['bundles'].append({'language': lang, 'bundle_sha256': sha(BASE/'managed-plots-final'/f'{lang}-reproduction.json'),
        'artifact_hash_checks': hashes, 'run_compute_job_ids': bundle['run'].get('computeJobIds'),
        'embedded_compute_jobs': 'computeJobs' in bundle,
        'embedded_compute_plans': 'computePlans' in bundle,
        'embedded_exit_status': 'exit_code' in bundle['run'],
        'scientific_validation': bundle.get('scientificValidation')})
    ev = read(BASE/'candidate-examples'/lang/'evidence.json')
    result_path = BASE/'candidate-examples'/lang/'result.json'
    report['candidate_examples'].append({'language': lang, 'result_sha256': sha(result_path),
        'artifact_hash_verified': sha(result_path) == ev['artifact']['sha256'],
        'code_hash_verified': hashlib.sha256(ev['plan']['spec']['code'].encode()).hexdigest() == ev['plan']['spec']['code_hash'],
        'actual': read(result_path), 'registered_code': ev['plan']['spec']['code'],
        'exit_code': ev['job']['observation']['exit_code'],
        'termination_confirmed': ev['job']['termination_confirmed'],
        'collection_status': ev['job']['collection_status'], 'scientific_review': ev['job']['scientific_review']})
    # Re-run the actual captured adapter on only the controlled cohort.
    work = OUT / f'{lang}-analysis-only-rerun'; work.mkdir(exist_ok=True)
    script = work / ('recipe.py' if lang == 'python' else 'recipe.R')
    script.write_bytes(blobs[artifact(bundle['revision']['codeArtifactId'])['sha256']])
    (work/'input.json').write_text(json.dumps(data))
    request = {'input': str(work/'input.json'), 'directory': str(work), 'type':'pca',
               'parameters': bundle['revision']['parameters'], 'analysisOnly': True}
    (work/'request.json').write_text(json.dumps(request))
    exe = '/home/crafy/miniforge3/bin/python3' if lang == 'python' else '/usr/bin/Rscript'
    argv = [exe, '-B' if lang == 'python' else '--vanilla', str(script), str(work/'request.json')]
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=40)
    actual = read(work/'results.json') if proc.returncode == 0 else None
    report['local_reruns'].append({'language': lang, 'mode':'analysisOnly', 'argv': argv,
        'exit_code': proc.returncode, 'stdout': proc.stdout[-2000:], 'stderr': proc.stderr[-2000:],
        'figure_generated': any(work.glob('figure.*')), 'results_semantic_equal_to_bundle': actual == r,
        'result_sha256': sha(work/'results.json') if actual else None})
    # Existing exposed center=false, scale=true branch: test exact unit-variance claim.
    special = work/'uncentered'; special.mkdir(exist_ok=True)
    request.update(directory=str(special), parameters={**request['parameters'], 'center':False, 'scale':True})
    (special/'request.json').write_text(json.dumps(request))
    proc = subprocess.run([exe, '-B' if lang == 'python' else '--vanilla', str(script), str(special/'request.json')],
                          capture_output=True, text=True, timeout=40)
    actual = read(special/'results.json') if proc.returncode == 0 else None
    report['local_reruns'].append({'language':lang, 'mode':'analysisOnly center=false scale=true',
        'exit_code':proc.returncode, 'PC1_fraction':actual['variance'][0] if actual else None,
        'variance':actual['variance'] if actual else None,
        'unit_variance_reference':pca_evidence(data, request['parameters'], actual) if actual else None})

(OUT/'scientific-verification-results.json').write_text(json.dumps(report, indent=2))
print(json.dumps({'engine_outputs_verified':len(report['engine_inventory']), 'bundles':len(report['bundles']),
 'pca_checks':report['pca'], 'benchmarks':report['benchmarks'], 'local_reruns':report['local_reruns']}, indent=2))
