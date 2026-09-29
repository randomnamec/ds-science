#!/usr/bin/env python3
"""Refresh the current index, retaining prior manifest and all failed evidence."""
import datetime
import hashlib
import json
import pathlib

from record import ROOT as R


def read(rel):
    return json.loads((R / rel).read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(rel, value):
    (R / rel).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


ref = read('.phase3b/live-remediation.json')
D = pathlib.Path(ref['evidence'])
LIVE = ref['official_run']
t = read('docs/PHASE3B_TEST_RESULTS.json')
a = read(D / 'adjudication.json')
g = read('.phase3b/unblock-ready.json')
current = read('audit/phase3b/EVIDENCE_MANIFEST.json')
baseline = D / 'baseline/audit/phase3b/EVIDENCE_MANIFEST.json'
assert (R / baseline).is_file()
if current.get('live_followup_indexed'):
    historical = current['historical_findings']
else:
    historical = current.get('historical_findings', []) + [
        {**x, 'historical_state': 'PRE_LIVE_ADJUDICATION', 'original_manifest': str(baseline)}
        for x in current['findings']]
findings = []
commit = '477b4f420553e8a52c2fbccc464d7561b239c443'


def add(ident, conclusion, category, locations, limits, urls=(), source_commit=None):
    for rel in locations:
        assert (R / rel).is_file(), rel
    findings.append({'id': ident, 'conclusion': conclusion, 'evidence_category': category,
                     'locations': locations, 'urls': list(urls), 'commit': source_commit,
                     'limitations': limits})


add('P3B-LIVE-01', '17 actual official DeepSeek dispatches returned HTTP200 and usage through installed .9; exact-body ledger bindings reviewed.',
    'ACTUAL_INSTALLED_DSH_OFFICIAL_MODEL_AND_PERSISTENT_LEDGER',
    [LIVE + '/results.json', LIVE + '/transport/ledger.json', str(D / 'adjudication.json'), 'audit/phase3b/OUTBOUND_MANIFEST.json'],
    'HTTP success is not workflow success. Returned deepseek-flash alias observed; remote weights UNKNOWN and no fingerprint returned. No .10 official retest.',
    ['https://api.deepseek.com/anthropic/v1/messages', 'https://api-docs.deepseek.com/guides/anthropic_api/'], commit)
add('P3B-LIVE-02', 'USD0.045224100 usage estimate + USD0.316972800 unknown reservation; no reset. Next USD0.316972800 reservation cannot fit the original USD0.60 cap.',
    'PRESERVED_ORIGINAL_BUDGET_AND_DOCUMENTED_CAPACITY_BOUND',
    ['audit/phase3b/MODEL_BUDGET_LEDGER.json', str(D / 'snapshots/model-budget.sqlite'), str(D / 'adjudication.json'),
     LIVE + '/pricing.html', LIVE + '/messages.html', 'docs/PHASE3B_PREFLIGHT.md'],
    '18 reservations,17 sends,one retained pre-dispatch U record. No provider bill reconciliation or account hard-cap claim; no automatic release. Frozen P3B05 normal requests also exhausted.',
    ['https://api-docs.deepseek.com/quick_start/pricing/', 'https://api-docs.deepseek.com/guides/anthropic_api/'])
add('P3B-LIVE-03', 'UTF-8 split-chunk corruption reproduced and fixed with bounded complete-byte decoding; original undispatched reservation unchanged.',
    'OBSERVED_OFFICIAL_FAILURE_AND_CONTROLLED_LOCAL_CAUSAL_REPRODUCTION',
    [LIVE + '/transport/rejected.jsonl', str(D / 'utf8-1790515123952/results.json'), str(D / 'utf8-1790515303979/results.json'),
     'packages/dsh-lab-science/src/model-transport.mjs', 'tests/phase3b/utf8-binding.mjs'],
    'Fix validated against real IPC/local HTTP only; no new official charge and no rewrite of original outcome.')
add('P3B-LIVE-04', 'Native structured tool values and explicit bounded history index prevent truncated display text being serialized as authoritative evidence.',
    'ACTUAL_FAILED_NATIVE_HISTORY_AND_LOCAL_INSTALLED_REGRESSION',
    ['packages/dsh-lab-science/src/model-native.mjs', 'packages/dsh-lab-science/src/tools.mjs',
     str(D / 'projection-regression.json'), g['workflow_rehearsal']],
    'Same-session tool value cache and explicit omission markers do not guarantee future model choices or comprehension. Canonical scientific records remain unchanged.',
    ['https://github.com/deepseek-ai/deepseek-harness/tree/' + commit], commit)
add('P3B-LIVE-05', 'P3B01 partial; P3B03 six declared fixture inputs pass; P3B02/04/05/06 fail or incomplete. Reviewer context was independent but evidence was empty.',
    'RAW_LIVE_MODEL_OUTPUT_AND_OFFLINE_ASSERTION_ADJUDICATION',
    [str(D / 'adjudication.json'), str(D / 'semantic-results.json'), 'docs/PHASE3B_TEST_RESULTS.json',
     LIVE + '/P3B-04-review.json', LIVE + '/P3B-04-author-revision.json', LIVE + '/P3B-06-1-0-draft.json'],
    'Zero of20 required final revisions. Offline developer review is not independent expert gold or a second product model. No complete public brief/computation report delivered.')
add('P3B-LIVE-06', 'Final .10 package passes necessary installed engineering regression, real Python/R, 21 transport assertions, auth crash, full fixture rehearsal and browser replay.',
    'REAL_INSTALLED_DSH_WITH_DECLARED_REMOTE_FIXTURES_AND_REAL_BROWSER',
    [t['product']['file'], str(D / 'engineering-results.json'), g['transport_results'], g['auth_process_results'],
     g['workflow_rehearsal'], str(D / 'browser-live-replay-1790515738819/result.json'), str(D / 'native-uninstalled.json')],
    'Repair providers are local fixtures, not real DeepSeek. Rehearsal completion describes scheduler/data flow, not all scientific end-to-end assertions: P3B02 fixture lacks a source chain and P3B04 revision text alone is not ClaimRevision. Scientific API cumulative50 attempts unchanged; Phase3A live evidence remains historical.', source_commit=commit)
add('P3B-LIVE-07', 'Owned processes/ports/sockets stopped; profile model access disabled; archive retained and final package/source/install 72 files match.',
    'BOUNDED_CLOSEOUT_AND_FILE_INTEGRITY',
    [str(D / 'closedown.json'), str(D / 'final-inspection.json'), 'PROJECT_STATE.json', 'docs/PHASE3B_SUMMARY.md'],
    'Production check limited to prior selected non-secret metadata. Declared outbound/body/canary and output checks are not exhaustive DLP or hostile-same-UID isolation. Night continuation paused.')
add('P3B-LIVE-08', 'Original34 definitions/statuses and prior phases retained. SQLite historical root cause UNKNOWN; Phase3 remains PARTIAL; no next phase.',
    'HISTORICAL_HASH_AND_COVERAGE_VERIFICATION',
    ['docs/PHASE3B_ACCEPTANCE_MAP.json', 'docs/DECISION_LOG.md', 'docs/IMPLEMENTATION_BACKLOG.md',
     'audit/phase3b/FAILURES_AND_RETESTS.md', str(D / 'final-inspection.json')],
    '11 PASS + B02 historical LIVE_PASS +22 NOT_RUN unchanged. Local child coverage cannot promote scientific acceptance; memory/OOM, production compatibility, remote and cross-platform remain open.')

guard = None
if ref.get('reviewer_guard') and (R / ref['reviewer_guard'] / 'result.json').is_file():
    guard_path = pathlib.Path(ref['reviewer_guard'])
    guard = read(guard_path / 'result.json')
    add('P3B-LIVE-09', 'Empty original evidence now fails the Reviewer prerequisite with zero reservations and zero actual local receiver requests; normal evidence workflow also passes locally.',
        'REAL_INSTALLED_HOST_LOCAL_HTTP_ZERO_DISPATCH_NEGATIVE_AND_POSITIVE_REHEARSAL',
        [str(guard_path / 'result.json'), str(guard_path / 'closedown.json'), guard['negative'], guard['positive'],
         'tests/phase3b/live-workflow.mjs', 'tests/phase3b/workflow-rehearsal.mjs'],
        'Scheduler-only change, no plugin repack or official request. Existing live failures, cumulative USD0.60, retained U reservation and frozen case limits unchanged. Failed-review/empty-text revision guard has no separate fault injection in this run.', source_commit=commit)

relay = None
if ref.get('relay_continuation') and (R / ref['relay_continuation'] / 'result.json').is_file():
    relay_path = pathlib.Path(ref['relay_continuation'])
    relay = read(relay_path / 'result.json')
    add('P3B-LIVE-10', 'Request18 is conditionally established as pre-dispatch non-send in the archived .9 client; original USD0.316972800 U and request slot remain unchanged.',
        'READ_ONLY_HISTORICAL_CODE_IDENTITY_EVENT_AND_CONTROL_FLOW_CORRELATION',
        [str(relay_path / 'request18-reconciliation.json'), str(relay_path / 'request-plan.json'), str(relay_path / 'gpt-relay.md')],
        'No vendor bill or historical packet capture. Rejection lacks direct request_id; correlation and same-UID threat assumptions disclosed. Manual release and extra case slots NOT approved. GPT advice is not user authorization.', source_commit=commit)
    add('P3B-LIVE-11', 'Installed native adapter replays all17 original SSE texts/tool IDs exactly. P3B06 raw JSON errors remain; public enum output contract was underspecified, so enum mismatch is not solely model failure.',
        'ORIGINAL_OFFICIAL_BYTES_AND_OFFLINE_INSTALLED_ADAPTER_REPLAY',
        [str(relay_path / 'response-attribution.json'), relay['tests']['response_replay'], 'tests/phase3b/response-replay.mjs'],
        'No new official request, model answer repair or changed score.0/20 final revisions remains; proposed public output clarification not enabled.')
    add('P3B-LIVE-12', 'Test scheduler denies claim-only evidence and dependent revision after empty/failed review; installed worker integrity checks and byte/dispatch-write fault cases pass locally.',
        'INSTALLED_HOST_LOCAL_HTTP_NEGATIVES_AND_INSTALLED_COMPONENT_REGRESSIONS',
        [str(relay_path / 'result.json'), str(relay_path / 'closedown.json'), *relay['tests'].values()],
        'Scheduler fix is not new product code. Component positives are not complete P3B02/04 workflow proof; .10 product unchanged/no repack, official retest NOT_RUN. All original failures and frozen parent statuses remain.', source_commit=commit)

files = {R / x['path'] for x in current['files']}
for root in [R / 'audit/phase3b', R / 'packages/dsh-lab-science', R / 'scripts/phase3b', R / 'tests/phase3b']:
    files.update(p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
for rel in ['PROJECT_STATE.json', 'package.json', '.phase3b/live-remediation.json', '.phase3b/unblock-ready.json',
            'docs/PHASE3B_SUMMARY.md', 'docs/PHASE3B_TEST_RESULTS.json', 'docs/PHASE3B_ACCEPTANCE_MAP.json',
            'docs/PHASE3B_PREFLIGHT.md', 'docs/PHASE3_SUMMARY.md', 'docs/DECISION_LOG.md', 'docs/IMPLEMENTATION_BACKLOG.md',
            t['product']['file'], t['product']['file'] + '.sha256']:
    files.add(R / rel)
files.discard(R / 'audit/phase3b/EVIDENCE_MANIFEST.json')
files.discard(R / 'audit/EVIDENCE_MANIFEST.json')
for p in files:
    assert p.is_file() and not p.is_symlink(), str(p)
current.update(updated_at=datetime.datetime.now(datetime.timezone.utc).isoformat(), STATUS='PARTIAL', PHASE3_OVERALL='PARTIAL',
               MODEL_LIVE_TEST='RUN', LLM_REVIEWER_LIVE='RUN', NEXT_PHASE_AUTHORIZED='NO',
               live_followup_indexed=True, product=t['product'], official_run_product=t['official_run_product'],
               model_budget=t['model_budget'], public_api_budget=t['public_api_budget'], closedown=t['closedown'],
               findings=findings, historical_findings=historical,
               prior_phase3b_manifest={'path': str(baseline), 'sha256': sha(R / baseline)},
               current_followup=str(D / 'continuation-result.json'),
               files=[{'path': str(p.relative_to(R)), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in sorted(files)])
delta = read(D / 'continuation-result.json')
if not any(x.get('id') == delta['id'] for x in current['continuations']):
    current['continuations'].append(delta)
if guard:
    if not any(x.get('id') == guard['id'] for x in current['continuations']):
        current['continuations'].append(guard)
    current['latest_local_repair'] = str(guard_path / 'result.json')
if relay:
    if not any(x.get('id') == relay['id'] for x in current['continuations']):
        current['continuations'].append(relay)
    current['latest_local_repair'] = str(relay_path / 'result.json')
    current['current_followup'] = str(relay_path / 'result.json')
write('audit/phase3b/EVIDENCE_MANIFEST.json', current)
root = read('audit/EVIDENCE_MANIFEST.json')
root['phase3b'].pop('only_blocker', None)
root['phase3b'].update(status='PARTIAL', overall_phase3='PARTIAL',
                       manifest_sha256=sha(R / 'audit/phase3b/EVIDENCE_MANIFEST.json'),
                       project_state_sha256=sha(R / 'PROJECT_STATE.json'), actual_model_requests=17,
                       reservation_records=18, MODEL_LIVE_TEST='RUN', LLM_REVIEWER_LIVE='RUN',
                       local_startup_engineering='PASS_CURRENT_BUILD_LOCAL_RETEST',
                       blockers=a['current_blockers'], continuation=str(D / 'continuation-result.json'),
                       version='0.3.1-phase3b.10', NEXT_PHASE_AUTHORIZED='NO')
if guard:
    root['phase3b']['latest_local_repair'] = str(guard_path / 'result.json')
if relay:
    root['phase3b']['latest_local_repair'] = str(relay_path / 'result.json')
    root['phase3b']['continuation'] = str(relay_path / 'result.json')
write('audit/EVIDENCE_MANIFEST.json', root)
print(json.dumps({'status': 'PASS', 'current_manifest_files': len(files), 'findings': len(findings),
                  'historical_manifests_preserved': True, 'official_calls_added': 0}))
