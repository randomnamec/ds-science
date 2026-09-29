"""Index the bounded post-live evidence; preserve historical manifest snapshots."""
import collections, datetime, hashlib, json, pathlib

R = pathlib.Path(__file__).resolve().parents[2]
D = R / 'audit/phase3b/continuations/20260927T151458Z-repair/post-live'
AT = datetime.datetime.now(datetime.timezone.utc).isoformat()

def load(p): return json.loads(pathlib.Path(p).read_text())
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def rel(p): return str(pathlib.Path(p).relative_to(R))
def write(p, v): pathlib.Path(p).write_text(json.dumps(v, ensure_ascii=False, indent=2) + '\n')
def entry(p): return {'path': rel(p), 'bytes': p.stat().st_size, 'sha256': sha(p)}

a = load(D / 'adjudication.json')
validation = D / 'delivery-validation.json'
phase3b_path = R / 'audit/phase3b/EVIDENCE_MANIFEST.json'
phase4_path = R / 'audit/phase4/EVIDENCE_MANIFEST.json'
phase5_path = R / 'audit/phase5/EVIDENCE_MANIFEST.json'
root_path = R / 'audit/EVIDENCE_MANIFEST.json'
excluded = {validation, phase3b_path, phase4_path, phase5_path, root_path}

for manifest in [phase4_path, phase5_path]:
    m = load(manifest)
    prior = {x['path']: x for x in load(D / 'before-closeout' / manifest.relative_to(R))['files']}
    changes = []
    for x in m['files']:
        p = R / x['path']; current = entry(p)
        if current['sha256'] != prior[x['path']]['sha256']:
            changes.append({'path': x['path'], 'previous_sha256': prior[x['path']]['sha256'], 'current_sha256': current['sha256']})
        x.update(current)
    m['updated_at'] = AT
    m['post_live_followup'] = {
        'evidence': rel(D / 'adjudication.json'), 'current_shared_file_hashes_refreshed': changes,
        'prior_manifest': rel(D / 'before-closeout' / manifest.relative_to(R)),
        'original_tests_and_versions_preserved': True,
        'official14_workflow': 'FAIL', 'offline16_candidate': 'PASS_TARGETED_LOCAL_ONLY',
        'addon16_combination': 'NOT_RUN; original14 profile restored inactive',
        'scope': 'Existing Phase4/5 local test evidence is unchanged. Shared current documentation/script hashes are refreshed, not a new Phase4/5 full run.',
    }
    write(manifest, m)

m = load(phase3b_path)
old = {x['path']: x for x in load(D / 'before-closeout/audit/phase3b/EVIDENCE_MANIFEST.json')['files']}
paths = {R / x for x in old}
paths.update(p for p in D.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
paths.update(p for p in (R / 'audit/phase4').glob('*post-live*') if p.is_file())
paths.update(R / f for f in [
    'scripts/phase3b/adjudicate-post-live.py', 'scripts/phase3b/index-post-live.py',
    'scripts/phase3b/post-live-candidate.py', 'scripts/phase3b/post-live-lifecycle.py',
    'tests/phase3b/post-live-contract.mjs', 'tests/phase4/driver/index.mjs',
    'tests/phase4/driver/package.json', 'scripts/phase4/pack-install.py',
    'dist/dsh-lab-science-0.3.1-phase3b.15.tgz', 'dist/dsh-lab-science-0.3.1-phase3b.16.tgz',
    'docs/DELIVERY_INDEX.md', 'docs/PHASE45_ACCEPTANCE_MAP.json', 'docs/PHASE45_COMPATIBILITY.md',
    'docs/PHASE45_GETTING_STARTED.md', 'docs/PHASE4_SUMMARY.md', 'docs/PHASE5_SUMMARY.md',
])
paths -= excluded
assert all(p.is_file() for p in paths)
entries = [entry(p) for p in sorted(paths)]
changes = [{'path': x['path'], 'previous_sha256': old[x['path']]['sha256'], 'current_sha256': x['sha256']} for x in entries if x['path'] in old and x['sha256'] != old[x['path']]['sha256']]
m.update(updated_at=AT, product=a['candidate_product'], official_run_product=a['official_product'],
         public_api_budget=a['public_api'], model_budget=a['budget'], closedown=a['closedown'],
         current_followup=rel(D / 'adjudication.json'), latest_local_repair=a['local_repair'],
         delivery_validation=rel(validation), files=entries,
         CURRENT_CANDIDATE_MODEL_LIVE_TEST='NOT_RUN')
m['post_live_followup'] = {'id': a['id'], 'evidence': rel(D / 'adjudication.json'), 'prior_manifest': rel(D / 'before-closeout/audit/phase3b/EVIDENCE_MANIFEST.json'), 'current_mutable_files_refreshed': changes, 'all_original34_preserved': True, 'frozen_official14_files_unchanged': a['frozen_files_unchanged']}
m['self_reference_policy'] = 'Exclude current manifest, aggregate and current sibling phase manifests, and post-live delivery validation to avoid hash cycles. Prior immutable snapshots included. Delivery validation independently verifies these manifests and is referenced by path.'
write(phase3b_path, m)

root = load(root_path)
root['phase3b'].update(status='PARTIAL', manifest_sha256=sha(phase3b_path), project_state_sha256=sha(R / 'PROJECT_STATE.json'),
    actual_model_requests=32, reservation_records=33, version=a['candidate_product']['version'],
    official_run_product=a['official_product'], current_candidate_model_live_test='NOT_RUN',
    blockers=['NORMAL_ADMISSION_BUDGET_EXHAUSTED','COMPLETE_WORKFLOW_ASSERTIONS_FAILED','SCIENTIFIC_QUALITY_GATES_INCOMPLETE'],
    continuation=rel(D / 'adjudication.json'), latest_local_repair=rel(D / 'clean-package16/candidate-host-results.json'),
    delivery_validation=rel(validation))
for key, path in [('phase4', phase4_path), ('phase5', phase5_path)]:
    root[key]['manifest_sha256'] = sha(path)
root['latest_project_state_sha256'] = sha(R / 'PROJECT_STATE.json')
root['latest_snapshot_at'] = AT
root['latest_implementation_status'] = load(R / 'PROJECT_STATE.json')['implementation_status']
root['latest_snapshot_scope'] = 'Incremental actual official14 run plus offline16 directed repair; original Phase0 audit and historical result fields retained as snapshots'
write(root_path, root)

assert all(sha(R / p) == h for p, h in load(D / 'baseline.json')['frozen'].items())
counts = {}
for path in [phase3b_path, phase4_path, phase5_path]:
    obj = load(path)
    assert len({x['path'] for x in obj['files']}) == len(obj['files'])
    for x in obj['files']:
        assert sha(R / x['path']) == x['sha256']
        assert (R / x['path']).stat().st_size == x['bytes']
    counts[rel(path)] = len(obj['files'])
parents = load(R / 'docs/PHASE3B_ACCEPTANCE_MAP.json')['parents']
assert parents == load(D / 'before-closeout/docs/PHASE3B_ACCEPTANCE_MAP.json')['parents']
assert len(parents) == 34
assert load(R / 'PROJECT_STATE.json')['phase3b']['model_budget'] == a['budget']
assert load(R / 'PROJECT_STATE.json')['phase3b']['public_api'] == a['public_api']
assert load(R / 'PROJECT_STATE.json')['overnight_continuation']['status'] == 'PAUSED'
v = {'at': AT, 'status': 'PASS_EVIDENCE_INDEX_AND_STATE_CONSISTENCY',
     'scientific_acceptance': 'PARTIAL', 'candidate_model_live_test': 'NOT_RUN',
     'manifests_verified': counts, 'manifest_hashes': {rel(p): sha(p) for p in [phase3b_path, phase4_path, phase5_path, root_path]},
     'project_state_sha256': sha(R / 'PROJECT_STATE.json'),
     'original_parent_counts': dict(collections.Counter(x['result'] for x in parents)),
     'original_parents_unchanged': True, 'frozen_official_files_unchanged': len(load(D / 'baseline.json')['frozen']),
     'formal_model_ledger_export_sha256': sha(R / 'audit/phase3b/MODEL_BUDGET_LEDGER.json'),
     'no_new_model_or_public_requests_in_offline_followup': True,
     'test_instances_stopped': True, 'model_access': 'DISABLED', 'heartbeat': 'PAUSED', 'NEXT_PHASE_AUTHORIZED': 'NO',
     'scope': 'Hashes/state/evidence consistency only, not an upgrade of scientific acceptance or a new model test'}
write(validation, v)
print(json.dumps(v, ensure_ascii=False))
