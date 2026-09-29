"""Refresh the current evidence index without changing historical phase manifests."""
import datetime, hashlib, json, pathlib, shutil

R = pathlib.Path(__file__).resolve().parents[2]
A = R / 'audit/phase3b'
D = R / json.loads((R / '.phase3b/continuation.json').read_text())['evidence']
read = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
rel = lambda p: str(p.relative_to(R))
def write(p, value): p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
t = read(R / 'docs/PHASE3B_TEST_RESULTS.json')
c = read(D / 'continuation-result.json')
g = read(R / '.phase3b/unblock-ready.json')
baseline = D / 'baseline/audit/phase3b/EVIDENCE_MANIFEST.json'
m = read(baseline)
historical = [{**x, 'historical_state': 'PRE_ADDENDUM_PHASE3B_0.3.1-phase3b.2',
               'original_manifest': rel(baseline)} for x in m['findings']]
findings = []
def add(ident, conclusion, category, files, limits, urls=(), commit=None):
    for file in files: assert (R / file).is_file(), file
    findings.append({'id': ident, 'conclusion': conclusion, 'evidence_category': category,
                     'locations': files, 'urls': list(urls), 'commit': commit, 'limitations': limits})

add('P3B-U01', 'Explicit env credential reference and existing USD0.60 formal grant verified; no reset and no credential search.',
    'USER_AUTHORIZATION_AND_EXISTING_SQLITE_GRANT',
    ['PHASE3B_AUTHORIZATION.md', 'PHASE3B_UNBLOCK_ADDENDUM.md', rel(D / 'capacity-proof.json'),
     'audit/phase3b/MODEL_BUDGET_LEDGER.json', rel(D / 'credential-state.json')],
    'Key absent. Reading/downloading documents did not create monetary authorization; original user approval retained.')
add('P3B-U02', 'Original deepseek-flash / V4.1-Flash / native Messages route retained; capacity method reserves USD0.316972800.',
    'OFFICIAL_DOCUMENTS_AND_EXPLICIT_CONSERVATIVE_DERIVATION',
    [rel(D / 'pricing.html'), rel(D / 'messages.html'), rel(D / 'capacity-proof.json'), 'docs/PHASE3B_PREFLIGHT.md'],
    'C=1048576, O=2000; peak/cache-miss USD0.30/1.20 per million. Capacity bound is not exact tokenizer, provider quote or account hard cap. Official returned model/usage unknown.',
    ['https://api-docs.deepseek.com/quick_start/pricing/', 'https://api-docs.deepseek.com/guides/anthropic_api/'])
add('P3B-U03', 'Installed native provider final serializer -> persistent atomic ledger -> actual local HTTP passed all 21 assertions.',
    'REAL_INSTALLED_NATIVE_HOST_AND_LOOPBACK_HTTP_REMOTE_FIXTURE',
    [g['transport_results'], 'packages/dsh-lab-science/src/model-native.mjs',
     'packages/dsh-lab-science/src/model-transport.mjs', 'packages/dsh-lab-science/src/model-budget.mjs'],
    'Synthetic token and local service replace only remote endpoint/response; no official authentication or model intelligence tested. No same-UID malicious-code isolation claim.',
    ['https://github.com/deepseek-ai/deepseek-harness/tree/477b4f420553e8a52c2fbccc464d7561b239c443'],
    '477b4f420553e8a52c2fbccc464d7561b239c443')
add('P3B-U04', 'Separate auth process pipe and real PTY no-echo resolver verified; crash preserves unpaid/unknown reservation and blocks next send.',
    'SYNTHETIC_CREDENTIAL_REAL_PTY_AND_PROCESS_CRASH',
    [g['auth_process_results'], rel(sorted(D.glob('credential-*/results.json'))[-1]),
     'packages/dsh-lab-science/runtime/deepseek_auth.py', 'scripts/phase3b/launch_live.py'],
    'Only synthetic key used. Whitelisted host/kernel/tool/browser environment; no memory erasure or administrator boundary claimed.')
add('P3B-U05', 'Independent native Reviewer read actual reviewed code, receipts, table and rerun records; author/reviewer/revision share a ledger.',
    'REAL_EVIDENCE_WITH_NATIVE_HTTP_FIXTURE_RESPONSE',
    [g['transport_results'], 'packages/dsh-lab-science/src/reviewer.mjs', 'packages/dsh-lab-science/src/model-outbound.mjs'],
    'Reviewer output explicitly NATIVE_HTTP_FIXTURE_REVIEW / NOT_ASSESSED; semantic quality and real revisions NOT_RUN.')
add('P3B-U06', 'Final .9 package/source/install match, prior abilities, real kernels, Chrome, uninstall/reinstall/replay and shutdown passed.',
    'REAL_NATIVE_DSH_SYNTHETIC_EXECUTION_REAL_BROWSER',
    ['docs/PHASE3B_TEST_RESULTS.json', rel(D / 'native-uninstalled.json'), rel(D / 'final-inspection.json'),
     'audit/phase3b/lifecycle-reinstalled.json', rel(sorted((A / 'browser').glob('*replay/result.json'))[-1])],
    'Scripted planner for regression; public API live evidence historical. No six model-test or parent upgrade.',
    commit='477b4f420553e8a52c2fbccc464d7561b239c443')
add('P3B-U07', 'Official request count/S/U/R remain zero; public cumulative quota remains 50 attempts/5079964 bytes/4 fulltexts.',
    'EXISTING_PERSISTENT_LEDGERS_AND_READONLY_SNAPSHOTS',
    ['audit/phase3b/MODEL_BUDGET_LEDGER.json', rel(D / 'snapshots/model-budget.sqlite'),
     rel(D / 'snapshots/public-ledger-records.json'), rel(D / 'closedown.json')],
    'Local fixture ledgers are not official billed requests. No provider bill queried. Original grant bytes preserved.')
add('P3B-U08', 'Only startup blocker is the missing local test key; one tested local entry continues frozen tasks under original limits.',
    'PREPARATION_AND_NO_TTY_REFUSAL_TESTED_OFFICIAL_NOT_RUN',
    ['scripts/phase3b/launch_live.py', 'tests/phase3b/live-workflow.mjs', rel(D / 'unblock-ready.json'),
     'docs/PHASE3B_SUMMARY.md', 'docs/PHASE3B_TEST_RESULTS.json'],
    'Official transport, P3B01-06 and all20 semantic observations NOT_RUN; Phase3B BLOCKED, Phase3 PARTIAL. No assurance budget suffices after unknown requests.')
add('P3B-U09', 'Historical failures, original34 results, schema2/ADR020 and prior phases preserved; SQLite helper root cause remains UNKNOWN.',
    'HISTORICAL_HASH_CHECKS_AND_RAW_FAILURES_WITH_RETESTS',
    [rel(D / 'final-inspection.json'), rel(D / 'archive-system-sqlite-failure.json'),
     'audit/phase3b/FAILURES_AND_RETESTS.md', 'docs/PHASE3B_ACCEPTANCE_MAP.json'],
    'System SQLite3.43.2 helper failure reproduced; locked environment backups pass. Does not identify original historical failure without its missing trace.')

files = set()
for base in [A, R / 'packages/dsh-lab-science', R / 'scripts/phase3b', R / 'tests/phase3b']:
    for p in base.rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc' and p != A / 'EVIDENCE_MANIFEST.json': files.add(p)
for pattern in ['PHASE3B*', 'docs/PHASE3B*']:
    files.update(p for p in R.glob(pattern) if p.is_file())
for item in m['files']:
    p = R / item['path']
    assert p.exists(), item['path']
    files.add(p)
for name in ['PROJECT_STATE.json', 'README.md', 'package.json', 'docs/PHASE3_SUMMARY.md', 'docs/PHASE3_TEST_RESULTS.json',
             'docs/UPSTREAM_LOCK.json', 'docs/DECISION_LOG.md', 'docs/IMPLEMENTATION_BACKLOG.md', 'docs/COMPATIBILITY.md',
             'docs/ADR-028-PHASE3B-MODEL-ADMISSION.md', '.phase3b/capacity-proof.json', '.phase3b/unblock-ready.json',
             '.phase3b/continuation.json', t['product']['file'], t['product']['file'] + '.sha256']:
    p = R / name; assert p.is_file(), name; files.add(p)
files.discard(A / 'EVIDENCE_MANIFEST.json')
files.discard(R / 'audit/EVIDENCE_MANIFEST.json')
m.update(updated_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
         product=t['product'], findings=findings, historical_findings=historical,
         prior_phase3b_manifest={'path': rel(baseline), 'sha256': sha(baseline)},
         continuations=[c], public_api_budget=t['public_api_budget'], model_budget=t['model_budget'],
         closedown=rel(D / 'closedown.json'),
         files=[{'path': rel(p), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in sorted(files)])
write(A / 'EVIDENCE_MANIFEST.json', m)

rp = R / 'audit/EVIDENCE_MANIFEST.json'
bp = D / 'baseline/audit/EVIDENCE_MANIFEST.json'
if not bp.exists(): shutil.copyfile(rp, bp)
root = read(rp)
root['phase3b'].update(manifest_sha256=sha(A / 'EVIDENCE_MANIFEST.json'), project_state_sha256=sha(R / 'PROJECT_STATE.json'),
                      local_startup_engineering='PASS', only_blocker='CREDENTIAL_NOT_CONFIGURED',
                      continuation=rel(D / 'continuation-result.json'), version=g['version'])
write(rp, root)
print('PASS continuation manifest', len(files), 'files; previous manifest preserved; root aggregate incremented')
