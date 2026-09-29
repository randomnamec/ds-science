"""Read-only ledger adjudication and append-only evidence closeout; never starts a model."""
import collections, datetime, hashlib, json, pathlib, re, shutil, socket, sqlite3, subprocess, tarfile

R = pathlib.Path(__file__).resolve().parents[2]
D = R / 'audit/phase3b/continuations/20260927T151458Z-repair/post-live'
C = D / 'clean-package16'
O = D.parent / 'official'
AT = datetime.datetime.now(datetime.timezone.utc).isoformat()
ID = 'P3B-OFFICIAL14-OFFLINE16-CLOSEOUT'

def load(p):
    return json.loads(pathlib.Path(p).read_text())

def save(p, value):
    p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()

def rel(p):
    return str(pathlib.Path(p).relative_to(R))

def ro(path):
    c = sqlite3.connect(pathlib.Path(path).as_uri() + '?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    return c

def prepend(path, block):
    p = R / path
    start, end = '<!-- POST_LIVE_CLOSEOUT_START -->', '<!-- POST_LIVE_CLOSEOUT_END -->'
    old = p.read_text()
    if start in old:
        old = old.split(end, 1)[1].lstrip('\n')
    p.write_text(start + '\n' + block.strip() + '\n' + end + '\n\n' + old)

changed = ['PROJECT_STATE.json', 'docs/PHASE3B_SUMMARY.md', 'docs/PHASE3_SUMMARY.md',
           'docs/PHASE3B_TEST_RESULTS.json', 'docs/PHASE3B_ACCEPTANCE_MAP.json',
           'docs/PHASE45_ACCEPTANCE_MAP.json', 'docs/DELIVERY_INDEX.md',
           'docs/PHASE4_SUMMARY.md', 'docs/PHASE5_SUMMARY.md',
           'docs/PHASE45_GETTING_STARTED.md', 'docs/PHASE45_COMPATIBILITY.md',
           'docs/DECISION_LOG.md', 'docs/IMPLEMENTATION_BACKLOG.md',
           'audit/phase3b/EVIDENCE_MANIFEST.json', 'audit/phase4/EVIDENCE_MANIFEST.json',
           'audit/phase5/EVIDENCE_MANIFEST.json', 'audit/EVIDENCE_MANIFEST.json']
for f in changed:
    dst = D / 'before-closeout' / f
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(R / f, dst)

frozen = load(D / 'baseline.json')['frozen']
assert all(sha(R / p) == h for p, h in frozen.items())
assert subprocess.check_output(['git', '-C', str(R / '.phase1/upstream'), 'rev-parse', 'HEAD'], text=True).strip() == '477b4f420553e8a52c2fbccc464d7561b239c443'
assert not subprocess.check_output(['git', '-C', str(R / '.phase1/upstream'), 'status', '--porcelain'], text=True).strip()

l = load(R / '.phase3b/layout.json')
ledger = load(R / 'audit/phase3b/MODEL_BUDGET_LEDGER.json')
db = ro(l['model_ledger'])
rows = [dict(x) for x in db.execute('SELECT * FROM requests ORDER BY created_at')]
events = [dict(x) for x in db.execute('SELECT * FROM events ORDER BY seq')]
by_id = {x['id']: x for x in rows}
assert len(rows) == 33 and len(events) == 137
assert all({k: by_id[x['id']][k] for k in x} == x for x in ledger['requests'])
assert events == ledger['events']; db.close()
event_counts = collections.Counter(x['event'] for x in events)
assert event_counts['TRANSPORT_DISPATCH'] == 32
release = [x for x in events if x['event'] == 'MANUAL_NON_SEND_RELEASE']
assert len(release) == 1 and release[0]['request_id'] == '600a000d-0837-4662-af3c-922a1bf25567'
released = json.loads(release[0]['detail'])['amount_nanoUSD']
assert released == 316972800
assert by_id[release[0]['request_id']]['status'] == 'U'
assert by_id[release[0]['request_id']]['usage'] is None
S = sum(x['estimated'] for x in rows if x['status'] == 'S')
U = sum(x['reserved'] for x in rows if x['status'] == 'U') - released
active = sum(x['reserved'] for x in rows if x['status'] == 'R')
assert (S, U, active) == (171392700, 0, 0)
official = load(O / 'results.json'); workflow = load(O / 'workflow-evidence.json')
new = [x for x in rows if x['created_at'] >= official['started_at']]
assert len(new) == 15 and all(x['status'] == 'S' and x['usage'] for x in new)
assert sum(x['estimated'] for x in new) == 126168600
usd = lambda n: f'{n / 1000000000:.9f}'
budget = {
    'approved_total_USD': '0.60', 'planned_ceiling_USD': '0.48',
    'actual_model_requests': 32, 'reservation_records': 33,
    'new_official_requests': 15, 'new_reservations': 15,
    'new_usage_estimated_USD': usd(sum(x['estimated'] for x in new)),
    'usage_estimated_USD': usd(S), 'unknown_reserved_USD': usd(U),
    'active_reserved_USD': usd(active), 'historical_unknown_reserved_USD': usd(released),
    'manually_released_USD': usd(released), 'remaining_approved_USD': usd(600000000-S-U-active),
    'remaining_planned_USD': usd(480000000-S-U-active), 'next_capacity_reservation_USD': usd(316972800),
    'next_normal_admission_total_USD': usd(S+U+active+316972800),
    'headroom_after_next_capacity_reservation_USD': usd(480000000-S-U-active-316972800),
    'remaining_request_slots': 80-len(rows), 'next_request_admissible': False,
    'stop_gate': 'NORMAL_PLAN_USD0.48', 'bill_reconciliation': 'NO; provider usage estimate; client-approved non-send release is not vendor billing confirmation',
    'export': 'audit/phase3b/MODEL_BUDGET_LEDGER.json',
    'provider_usage': {k: sum(json.loads(x['usage']).get(k, 0) for x in rows if x['usage']) for k in ['inputTokens', 'outputTokens']},
    'offline_followup_model_requests': 0, 'official_ledger_unchanged_during_offline_followup': True,
}
assert S + 316972800 > 480000000 and S + 316972800 < 600000000
pubdb = ro(l['public_ledger'])
pubrows = [dict(x) for x in pubdb.execute('SELECT id,operation,url,started,ended,reserved,bytes,status,sent FROM attempts ORDER BY started')]
pubdb.close()
assert len(pubrows) == 57 and sum(x['bytes'] for x in pubrows) == 5992435
assert sum(x['operation'] == 'pmc.fulltext' for x in pubrows) == 4
public = {
    'cumulative_attempts': 57, 'known_http_sent': sum(x['sent'] == 1 for x in pubrows),
    'send_state_unknown': sum(x['sent'] is None for x in pubrows),
    'phase3b_attempts': 7, 'this_official_run_attempts': 7,
    'cumulative_decompressed_bytes': 5992435, 'phase3b_decompressed_bytes': 912471,
    'cumulative_fulltext_attempts': 4,
    'limits': {'attempts': 200, 'decompressed_bytes': 62914560, 'fulltext_attempts': 5},
    'remaining': {'attempts': 143, 'decompressed_bytes': 56922125, 'fulltext_attempts': 1},
    'same_ledger': l['public_ledger'], 'reset': False, 'offline_followup_increment': 0,
    'evidence': rel(D / 'public-ledger-readonly.json'),
}
save(D / 'public-ledger-readonly.json', {'at': AT, 'mode': 'READ_ONLY_SQLITE', 'totals': public, 'attempts': pubrows})

candidate = load(C / 'candidate-package.json')
assert candidate['member_count'] == 74
assert candidate['sha256'] == sha(candidate['path']) == '832526b04c9b0778851cd3638fc60a7e896a7db49d61b78e83e2435456ddc22d'
with tarfile.open(candidate['path']) as t:
    assert len(t.getmembers()) == 74
    for m in t.getmembers():
        assert '__pycache__' not in m.name and not m.name.endswith(('.pyc', '.pyo'))
        key = m.name.removeprefix('package/')
        assert sha(R / 'packages/dsh-lab-science' / key) == candidate['members'][key]
        assert hashlib.sha256(t.extractfile(m).read()).hexdigest() == candidate['members'][key]
local = load(C / 'candidate-host-results.json')
assert local['status'] == 'PASS_LOCAL_ONLY' and local['version'] == '0.3.1-phase3b.16'
assert len(local['checks']) == 7
assert local['after']['runs'] - local['before']['runs'] == 4
assert all(x['run']['request_status'] == 'succeeded' and x['run']['kernel_process_exit_code'] is None and x['reproduce']['status'] == 'PASS' and x['reproduce']['clean_kernel'] for x in local['executions'])
assert load(C / 'candidate-replay-comparison.json')['status'] == 'PASS_READ_ONLY_RESTART'
assert load(C / 'candidate-uninstalled.json')['status'] == 'PASS_NATIVE_UNINSTALL_DATA_RETAINED'
assert load(D / 'candidate-host-results.json')['status'] == 'PASS_LOCAL_ONLY'

closed = {'at': AT, 'test_instances_stopped': True, 'model_access': 'DISABLED',
          'data_retained': True, 'production_dsh_changed': False, 'NEXT_PHASE_AUTHORIZED': 'NO',
          'profiles': [], 'credential_values_read': False}
for layout_file in ['.phase3b/layout.json', '.phase4/layout.json']:
    layout = load(R / layout_file); area = pathlib.Path(layout['area'])
    for port in layout['ports']:
        with socket.socket() as s:
            s.settimeout(.2); assert s.connect_ex(('127.0.0.1', port)) != 0
    assert not (area / 'model.sock').exists() and not (area / 'broker.sock').exists()
    process = load(area / 'processes.json')
    for key in ['host_pid', 'broker_pid']:
        assert subprocess.run(['/bin/ps', '-p', str(process[key]), '-o', 'pid='], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0
    profile = area / 'dsh-home/profiles/science'
    patch = (profile / 'cordis.patch.yml').read_text()
    assert '"id": "llm-deepseek", "disabled": true' in patch
    assert '"provider": "phase3-scripted", "model": "scripted-no-model"' in patch
    core = load(profile / 'node_modules/dsh-lab-science/package.json')
    assert core['version'] == '0.3.1-phase3b.14'
    if layout_file == '.phase4/layout.json':
        assert load(profile / 'node_modules/dsh-lab-science-domains/package.json')['version'] == '0.4.0-alpha.3'
        assert load(profile / 'node_modules/phase3-test-driver/package.json')['version'] == '0.4.0-test.2'
    closed['profiles'].append({'layout': layout_file, 'installed_core': core['version'], 'ports_closed': layout['ports'], 'owned_processes_stopped': True, 'model_plugins_disabled': True, 'auth_socket_absent': True})
automation = pathlib.Path('/Users/sam/.codex/automations/phase-3b/automation.toml').read_text()
assert re.search(r'^status\s*=\s*"PAUSED"', automation, re.M)
closed['heartbeat'] = 'PAUSED'
save(D / 'closedown.json', closed)
save(C / 'restored-profile.json', {'at': AT, 'status': 'PASS_RESTORED_INACTIVE_ORIGINAL_PROFILE', 'versions': {'core': '0.3.1-phase3b.14', 'addon': '0.4.0-alpha.3', 'test_driver': '0.4.0-test.2'}, 'candidate_installed_during_test': '0.3.1-phase3b.16', 'evidence': 'audit/phase4/20260927T231245.931388Z-post-live-restore-profile.log'})

browser = {'at': AT, 'status': 'PASS_OBSERVED_NATIVE_BROWSER_AND_RESTART_REPLAY',
           'method': 'CUA accessibility and screenshot observation, agent transcription of the visible UI',
           'url': 'http://127.0.0.1:19011/', 'session_id': local['session']['session'],
           'version': local['version'], 'MODEL_LIVE_TEST': 'NOT_RUN',
           'checks': ['New B session at 07:10 showed four turns / eight steps', 'Scripted fixture (NOT DeepSeek tested) label visible', 'Recipe-as-code stayed failed and exposed safe field and identity explanation', 'Stopped/restarted host and browser reload retained the same session and safe error', 'No new execution or budget row during replay, independently checked by protected-row comparison'],
           'visible_error': local['failures'][0]['text'],
           'screenshot': 'Emitted by CUA into the current Codex conversation; no local PNG export claimed',
           'scope': 'Browser proves visible persisted error; actual next-provider input is independently recorded in candidate-host-results.json',
           'record_comparison': rel(C / 'candidate-replay-comparison.json')}
save(C / 'browser-observations.json', browser)
save(D / 'gpt-consultation4.json', {
    'at': AT, 'url': 'https://chatgpt.com/c/6ab7a8ab-ef8c-83ea-99f0-cee65e718cee',
    'status': 'SENT_AND_RESPONSE_READ_DURING_THIS_CONTINUATION', 'authority': 'User explicitly requested consultation after repeated errors; reply is technical advice, not budget or phase authorization',
    'data_sent': 'Bounded project error diagnosis, public tool contract and cumulative budget totals; no credentials, private research data or unrelated conversation export',
    'response_summary': ['Separate catalog code_id from registered recipe_id; enum must derive from real catalog', 'Check existence, record type and project without auto-correcting identifiers', 'Deliver safe error code and actionable field details to the next provider input', 'Direct execute of a registered recipe requires no re-registration or separate kernel start', 'Use targeted negative tests plus true Python/R execution/reproduction; keep .14 evidence frozen and candidate offline', 'Correct public API totals and honor the USD0.48 normal admission stop'],
    'applied_in': ['packages/dsh-lab-science/src/scientific-tools.mjs', 'tests/phase3b/post-live-contract.mjs'],
    'limits': 'Technical advice summarized, not a verbatim full-conversation export; later packaging-cache discovery handled locally without new model calls',
})

task = official['tasks']['complete-workflow']
calls = [x['event']['data'] for x in task['events'] if x['event']['type'] == 'tool/call']
wrong = [x for x in calls if x['name'] == 'science_recipe_register' and json.loads(x['arguments']).get('code_id', '').startswith('AnalysisRecipe-')]
assert len(calls) == 29 and len(wrong) == 5
searches = [x for x in workflow['records'] if x['kind'] == 'SearchRun']
claims = [x for x in workflow['records'] if x['kind'] == 'ClaimRevision']
assert len(searches) == 6 and sum(x['status'] == 'OK' for x in searches) == 5
assert len(claims) == 4 and all(x['revision'] == 1 and x['previous_claim_id'] is None and x['verified'] is False for x in claims)
assert workflow['status'] == 'FAIL' and not workflow['new_executions'] and not workflow['new_reproductions'] and not workflow['reviews'] and not workflow['revisions'] and not workflow['reports']
assert 'SCIENCE_MODEL_BUDGET_EXHAUSTED' in (O / 'transport/rejected.jsonl').read_text()
semantic = {'planned_cases': 10, 'planned_repetitions': 2, 'denominator': 20, 'complete_final_observations': 0, 'missing_final_observations': 20, 'observed_model_abstentions': 0, 'precision': None, 'recall': None, 'abstention_rate': None, 'status': 'NOT_COMPUTABLE_NO_FINAL_OBSERVATIONS', 'acceptance': 'INCOMPLETE_REQUIRED_QUALITY_GATE', 'raw_scoring_artifact_retained': rel(O / 'results.json'), 'raw_scorer_caveat': '20 missing finals were assigned ABSTAIN by the frozen scorer; this is a completeness penalty, not 20 model observations. No historical failure rescored.'}
official_product = {'version': '0.3.1-phase3b.14', 'package': 'dist/dsh-lab-science-0.3.1-phase3b.14.tgz', 'sha256': sha(R / 'dist/dsh-lab-science-0.3.1-phase3b.14.tgz'), 'configuration_sha256': official['configuration_sha256'], 'MODEL_LIVE_TEST': 'RUN_WITH_RETAINED_OUTCOMES', 'workflow': 'FAIL'}
candidate_product = {'version': '0.3.1-phase3b.16', 'package': rel(pathlib.Path(candidate['path'])), 'sha256': candidate['sha256'], 'members': 74, 'MODEL_LIVE_TEST': 'NOT_RUN', 'status': 'PASS_TARGETED_LOCAL_ENGINEERING_ONLY', 'tool_contract_sha256': sha(R / 'packages/dsh-lab-science/src/scientific-tools.mjs'), 'test_plan': 'tests/phase3b/post-live-contract.mjs', 'test_plan_sha256': sha(R / 'tests/phase3b/post-live-contract.mjs'), 'schema': 'execution2.0 and research3.1 unchanged', 'official_profile_activated': False, 'addon_compatibility': 'NOT_RUN; addon alpha.3 remains pinned to .14; original local profile restored'}
cases = [
    {'id': 'P3B-01', 'current': 'PARTIAL', 'detail': 'Real autonomous tool calls and error returns; official active cancellation NOT_RUN, scheduled last and never admitted.'},
    {'id': 'P3B-02', 'current': 'FAILED', 'new_passed_assertions': ['Live PubMed/UniProt retrieval', 'Three locatable EvidenceSpans', 'Four initial unverified claims'], 'detail': 'Chinese complete brief absent; PMC not newly exercised; no full case promotion.'},
    {'id': 'P3B-03', 'current': 'PASS_PRIOR_LABELLED_FIXTURE_SCOPE_ONLY', 'detail': 'Six prior explicit fixtures retained, not resampled.'},
    {'id': 'P3B-04', 'current_attempt': 'NOT_RUN_PREREQUISITE_FAILED', 'historical': 'FAILED', 'detail': 'No current Reviewer context, ReviewRecord or new ClaimRevision; no revision success.'},
    {'id': 'P3B-05', 'current': 'FAILED', 'detail': 'Official workflow opened a kernel but never executed/reproduced. Candidate .16 true local Python/R checks do not satisfy this model workflow criterion.'},
    {'id': 'P3B-06', 'current_attempt': 'NOT_RUN_PREREQUISITE_FAILED', 'historical': 'FAILED_INCOMPLETE_REQUIRED_WORKFLOW', 'detail': 'Original10x2 identities retained; 0/20 complete revised observations, metrics not computed.'},
]
adjudication = {
    'id': ID, 'at': AT, 'status': 'PARTIAL', 'evidence_class': 'OFFICIAL_MODEL14_OBSERVED_FAILURE_AND_NATIVE_OFFLINE16_TARGETED_REPAIR',
    'official_run': rel(O), 'official_product': official_product, 'candidate_product': candidate_product,
    'workflow': {'status': 'FAIL', 'checks': workflow['checks'], 'native_tool_calls': 29, 'host_steps': 16, 'official_requests': 15, 'search_runs': 6, 'successful_search_runs': 5, 'failed_invalid_identifier_search_runs': 1, 'evidence_spans': 3, 'initial_claims': 4, 'semantic_support': 'NOT_ASSESSED', 'new_execute': 0, 'new_reproduce': 0, 'review_records': 0, 'new_claim_revisions': 0, 'complete_chinese_report': None, 'retained_progress_text_not_report': rel(O / 'complete-workflow.md'), 'terminal_host_error': task['terminal'], 'underlying_terminal_rejection': 'SCIENCE_MODEL_BUDGET_EXHAUSTED'},
    'root_cause': {'observed': 'Five calls passed AnalysisRecipe IDs as science_recipe_register.code_id; step9 also used SNAPSHOT_PLACEHOLDER', 'tool_steps': [x['step'] for x in wrong], 'contract_gap': 'code_id previously arbitrary string; existing registered recipe input not clearly separated', 'error_propagation_bug': 'Scientific tool catch passed HarnessError(code,message), but pinned constructor is (message,code,options). Generic SCIENCE_EXECUTOR_ERROR hid safe worker detail from the next model step.', 'source': ['.phase1/upstream/packages/llm/llm/src/error.ts', 'packages/dsh-lab-science/src/scientific-tools.mjs'], 'reproduced_on_installed14': rel(D / 'baseline-host-reproduction.json'), 'inference_limit': 'This explains the repeated unrecoverable argument path; fixing it does not prove a future DeepSeek scientific workflow will pass.'},
    'local_repair': {'status': 'PASS_TARGETED_LOCAL_ONLY', 'result': rel(C / 'candidate-host-results.json'), 'checks': local['checks'], 'real_kernel_languages': ['python','r'], 'new_actual_runs': 4, 'model_received_error': 'Observed in actual next SCRIPTED provider input', 'browser': rel(C / 'browser-observations.json'), 'uninstall': rel(C / 'candidate-uninstalled.json'), 'restore': rel(C / 'restored-profile.json'), 'old_candidate15_retained': rel(D / 'candidate-host-results.json'), 'packaging_fix': rel(D / 'package15-content-finding.json'), 'official_retest': 'NOT_RUN'},
    'cases': cases, 'semantic_adjudication': semantic, 'budget': budget, 'public_api': public,
    'original34_upgrades': [], 'SQLite_historical_root_cause': 'UNKNOWN', 'frozen_files_unchanged': len(frozen),
    'closedown': closed, 'NEXT_PHASE_AUTHORIZED': 'NO',
    'retained_local_failures': [
        {'scope': 'Test probe callback shape, not product behavior', 'failure': 'audit/phase4/20260927T230039.219150Z-post-live-safe-unknown-error.log', 'retest': 'audit/phase4/20260927T230108.963790Z-post-live-safe-unknown-error.log', 'result': 'PASS'},
        {'scope': 'Native uninstall with dependent addon left installed caused npm404', 'failure': 'audit/phase4/20260927T230401.288968Z-post-live-native-uninstall.log', 'fix': 'Remove all three owned dependent test packages together; restore original profile afterward', 'retest': 'audit/phase4/20260927T231241.735143Z-post-live-native-uninstall.log', 'result': 'PASS_DATA_RETAINED'},
        {'scope': 'Candidate15 archive contained generated Python cache files', 'failure': rel(D / 'package15-content-finding.json'), 'fix': 'Exclude caches; new immutable candidate16 archive with74 source members', 'result': 'PASS16; original15 retained'},
    ],
}
save(D / 'adjudication.json', adjudication)

state = load(R / 'PROJECT_STATE.json')
state['implementation_status'] = 'PARTIAL_PHASE3B_OFFICIAL14_WORKFLOW_FAILED_OFFLINE16_REPAIR_VERIFIED_NORMAL_MODEL_ADMISSION_STOPPED_PHASE45_LOCAL_DELIVERY_RETAINED'
state['next_action'] = 'Stopped at the existing USD0.48 normal admission boundary; no more live launch, credential request, new phase, publication or push. Review retained official failure and offline16 candidate evidence.'
state['missing_or_unknown'][:2] = [
    'Official .14 repaired workflow ran15 additional requests and failed: retrieval/evidence/initial claims observed, but no new execute/reproduce, independent Reviewer, actual revision or complete Chinese report. Candidate .16 has targeted local engineering PASS only; official retest NOT_RUN.',
    'Cumulative32 official sends /33 reservations; S=USD0.171392700, effectiveU=0,R=0; normal remainingUSD0.308607300 is below capacity reserveUSD0.316972800. Specified reservation18 remains historicalUNKNOWN/usage=null with exactly one approved release; no slots refunded.',
]
state['phase3']['public_api'] = public
state['phase3']['technical_readiness_scope'] = 'Official .14 workflow FAILED/PARTIAL; offline .16 candidate targeted engineering PASS only. Phase4/5 separately authorized local work retained, unrun scientific/model gates unchanged.'
state['phase3']['current_build'] = candidate_product['version']
state['phase3']['current_build_regression'] = 'PASS_TARGETED_NATIVE16_PYTHON_R_ERRORS_REPLAY_UNINSTALL; unmodified earlier capabilities retain their specifically versioned evidence, not re-certified wholesale'
p3b = state['phase3b']; p3b.update(status='PARTIAL', closed_at=AT, product=candidate_product, official_run_product=official_product, current_product_official_live='NOT_RUN', credential_state='CLEARED_AFTER_COMPLETED_OFFICIAL14_RUN; NORMAL_BUDGET_GATE_IS_CURRENT_BLOCKER', credential_ready=False, heartbeat='PAUSED', last_local_repair='OFFLINE16_SAFE_TOOL_IDENTITY_ERROR_AND_PACKAGING_REPAIR', last_local_repair_evidence=rel(C / 'candidate-host-results.json'), public_api=public, model_budget=budget, blockers=['NORMAL_ADMISSION_BUDGET_EXHAUSTED', 'COMPLETE_WORKFLOW_ASSERTIONS_FAILED', 'SCIENTIFIC_QUALITY_GATES_INCOMPLETE'], installed_inactive=True, test_instances_stopped=True, model_access_after_test='DISABLED')
p3b['post_live_adjudication'] = rel(D / 'adjudication.json')
p3b['current_repair']['post_run_adjudication'] = rel(D / 'adjudication.json')
p3b['continuations'] = [x for x in p3b['continuations'] if x.get('id') != ID] + [{'id': ID, 'at': AT, 'status': 'PARTIAL', 'official_product': official_product, 'candidate_product': candidate_product, 'evidence': rel(D / 'adjudication.json'), 'new_official_requests_before_offline_followup': 15, 'offline_followup_model_requests': 0, 'NEXT_PHASE_AUTHORIZED': 'NO'}]
state['overnight_continuation'].update(status='PAUSED', reason='New actual run consumed and adjudicated; existing normal admission gate rejects next request; all independent bounded repairs finished')
state['NEXT_PHASE_AUTHORIZED'] = False
save(R / 'PROJECT_STATE.json', state)

results = load(R / 'docs/PHASE3B_TEST_RESULTS.json')
results.update(updated_at=AT, product=candidate_product, official_run_product=official_product, CURRENT_PRODUCT_MODEL_LIVE_TEST='NOT_RUN', MODEL_WORKFLOW_ACCEPTANCE='FAILED', model_budget=budget, public_api_budget=public)
results['PHASE3A_CURRENT_BUILD'] = 'TARGETED_LOCAL16_REGRESSION_PASS_ONLY; historical full Phase3A evidence remains version-scoped, not a new complete Phase3A run'
results['engineering_checks_scope'] = 'Original engineering_checks retain their original recorded versions. Candidate16 checks are exclusively in post_live_adjudication.local_repair; no bulk promotion of old tests to16.'
results['preflight'].update(status='STOPPED_NORMAL_ADMISSION_GATE', blockers=p3b['blockers'], engineering='PASS_TARGETED_CURRENT16_NATIVE_ONLY', official_transport='32 actual dispatches total,15 on14; candidate16 NOT_RUN', credential_ready=False, credential_state='CLEARED_AFTER_OFFICIAL14_RUN; no key request because normal budget gate rejects the next reservation')
results['CURRENT_REPAIR_LLM_REVIEWER_LIVE'] = 'NOT_RUN_PREREQUISITE_FAILED; historical LLM_REVIEWER_LIVE=RUN retains the earlier failed reviewer attempt'
results['freeze']['scope_note'] = 'Original plan retained;14 repair configuration is explicitly versioned in repair_acceptance. Candidate16 tool contract changed and was only tested offline, never activated as a frozen live acceptance build.'
results['post_live_adjudication'] = adjudication
results['repair_acceptance']['post_run_adjudication'] = rel(D / 'adjudication.json')
for row in results['model_checks']:
    if 'historical_blockers_before_latest_adjudication' not in row:
        row['historical_blockers_before_latest_adjudication'] = row.get('blockers', [])
    row['blockers'] = [] if row['id'] == 'P3B-03' else p3b['blockers']
    row['request_limit_scope'] = 'Original case limits and attempts retained as history; explicit repair supplement permits reallocation within the same80-row/USD0.48 normal/USD0.60 total gates.'
    row['latest_repair_adjudication'] = next(x for x in cases if x['id'] == row['id'])
results['semantic_metrics']['current_repair'] = semantic
results['closedown']['heartbeat'] = 'PAUSED'
save(R / 'docs/PHASE3B_TEST_RESULTS.json', results)
am = load(R / 'docs/PHASE3B_ACCEPTANCE_MAP.json')
old_parents = load(D / 'before-closeout/docs/PHASE3B_ACCEPTANCE_MAP.json')['parents']
assert am['parents'] == old_parents and len(am['parents']) == 34
am.update(updated_at=AT, current_build=candidate_product, live_adjudication=rel(D / 'adjudication.json'), current_required_regression=rel(C / 'candidate-host-results.json'), parent_upgrades_from_this_run=[])
am['post_live_assertion_coverage'] = {'official_product': official_product, 'cases': cases, 'candidate_local_only': adjudication['local_repair'], 'scientific_parent_upgrades': []}
save(R / 'docs/PHASE3B_ACCEPTANCE_MAP.json', am)
am45 = load(R / 'docs/PHASE45_ACCEPTANCE_MAP.json')
am45['phase3b_current_official_retest'] = 'RUN .14 workflow FAILED/PARTIAL; latest .16 candidate official test NOT_RUN'
am45['post_live_evidence'] = rel(D / 'adjudication.json')
save(R / 'docs/PHASE45_ACCEPTANCE_MAP.json', am45)

latest = '''2026-09-28 当前结论：**Phase3B / Phase3 整体 PARTIAL，已停止模型请求。** `.14` 真实运行新增15次官方发送，检索、可定位证据和初始主张登记成功，但完整科研工作流失败。`.16` 为本轮离线修复候选，真实宿主定向工程测试通过，DeepSeek复测 **NOT_RUN**。下面旧段落是各时点历史，旧启动命令、费用与“待输入key”不再代表当前操作。'''
summary = latest + '''

1. **完整流程没有跑通，也没有合格的最终中文科研报告。** 实际完成29次工具调用、6项检索记录（5成功、1标识错误）、3个证据定位、4个初始ClaimRevision；本轮来源为实时PubMed和UniProt，未新增PMC调用。主张仍未完成语义审查、verified=false。官方模型只启动内核，没有本轮execute/reproduce、Reviewer或新revision。[实际工作流证据](../audit/phase3b/continuations/20260927T151458Z-repair/official/workflow-evidence.json)；[保留的英文进度文本，非最终报告](../audit/phase3b/continuations/20260927T151458Z-repair/official/complete-workflow.md)。
2. **具体故障已本地修复，但没有改写官方失败。** 模型5次把AnalysisRecipe ID误传为code_id，首次还用了快照占位符；旧工具契约不清楚，且HarnessError参数次序错误使真实worker错误被隐藏。现在code_id来自真实已审目录枚举，说明中分清快照、代码与recipe身份，错误安全地传到下一轮provider。没有自动猜ID、补答案或硬编码正确路线。[归因与逐例结果](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/adjudication.json)。
3. **Reviewer本轮未执行，未产生实际修订。** P3B02只有来源/证据/初始主张子断言通过，中文简报仍失败；P3B05官方计算仍失败；P3B04/06本轮未到达，其历史失败保留。P3B03六个明确fixture沿用原结果，不重抽样。原10例×2次的完整最终结果仍0/20；评分器将缺失映射为ABSTAIN是完整性惩罚，不能说模型实际弃答20次，也不能据此报告精确率/召回率。
4. **费用与停止依据：** 本次15笔估计USD0.126168600；累计32次官方发送、33条预留，估计S=USD0.171392700，有效未结U=0，在途R=0。原18笔的历史UNKNOWN和usage=null及唯一人工释放事件保留，没有再次释放、退款槽位或供应商零费用确认。正常准入余额USD0.308607300小于下一笔容量预留USD0.316972800，下一准入总额USD0.488365500超过USD0.48。总批准剩余USD0.428607300、47个槽位不表示能越过正常门继续。公共额度沿用原账本：57次、5,992,435字节、4次全文，剩143次/56,922,125字节/1次全文。[正式模型账本导出](../audit/phase3b/MODEL_BUDGET_LEDGER.json)。
5. **交付候选为[0.3.1-phase3b.16](../dist/dsh-lab-science-0.3.1-phase3b.16.tgz)**，SHA256 `832526b04c9b0778851cd3638fc60a7e896a7db49d61b78e83e2435456ddc22d`。74个声明源码成员与包/实际安装一致，无Python缓存；`.15`误收两份pyc的包和失败记录保留。七组定向检查、Python/R真实计算及干净复跑、浏览器重启回放、原生卸载保留数据均通过。[最终候选测试](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/clean-package16/candidate-host-results.json)、[浏览器观察](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/clean-package16/browser-observations.json)。这些使用SCRIPTED provider，不是模型科学质量证据。
6. **当前能力边界：** 已具备原生检索/证据登记与真实合成Python/R执行、核查、复跑工程；完整自主科研、独立Reviewer促成版本修订与原科学质量门槛仍未通过。Phase4/5已授权的本地工程交付保留，不代表领域科学审查、远程live或研究者试用通过。可选领域包alpha.3仍绑定`.14`；未验证它与`.16`组合，已把停用的测试profile恢复原`.14`组合。

已按用户要求向指定GPT咨询重复错误，采用技术建议，没有把回复当新增授权。原34项不升级，SQLite历史根因UNKNOWN。全部测试实例、模型入口关闭，夜间监控PAUSED；未修改生产DSH、未发布、未push。**不要重新执行旧live命令；当前停止原因是预算准入边界和未通过的科研门槛，不是缺key。**

`MODEL_LIVE_TEST: RUN (.14 FAILED/PARTIAL)`；`CURRENT_CANDIDATE_MODEL_LIVE_TEST: NOT_RUN (.16)`；`CURRENT_RUN_REVIEWER: NOT_RUN`；`NEXT_PHASE_AUTHORIZED: NO`。

---
以下保留原始历史总结，不覆盖失败、旧授权或旧时点记录。
'''
prepend('docs/PHASE3B_SUMMARY.md', summary)
prepend('docs/PHASE3_SUMMARY.md', latest + '\n\n详细结果、费用边界与交付版本见[Phase3B最新总结](PHASE3B_SUMMARY.md)。Phase3A原证据保留，不能将定向候选测试扩大成全部历史能力已重测。原34项和所有失败保持。NEXT_PHASE_AUTHORIZED: NO。\n\n以下为历史记录。')
index = '''# 当前交付入口（2026-09-28）

**整体PARTIAL，模型测试已在原正常预算门停止。** 官方`.14`实际运行后完整科研流程失败；已交付`.16`离线修复候选并完成针对故障的真实宿主测试，未进行新模型复测。

- [最新真实结果、费用与六项答复](PHASE3B_SUMMARY.md)。
- [最新核心候选`.16`（本地工程验证，模型NOT_RUN）](../dist/dsh-lab-science-0.3.1-phase3b.16.tgz)。
- [官方实际测试的`.14`（流程FAIL/PARTIAL）](../dist/dsh-lab-science-0.3.1-phase3b.14.tgz)、[只与`.14`组合验证的可选领域包alpha.3](../dist/dsh-lab-science-domains-0.4.0-alpha.3.tgz)。
- [Phase4本地工程范围](PHASE4_SUMMARY.md)、[Phase5本地交付与缺失评估](PHASE5_SUMMARY.md)、[真实合成图表与示例报告](PHASE45_SYNTHETIC_REPORT.md)。
- [本机使用说明](PHASE45_GETTING_STARTED.md)、[兼容矩阵](PHASE45_COMPATIBILITY.md)、[原34项映射](PHASE45_ACCEPTANCE_MAP.json)。
- [机器可读最终归因](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/adjudication.json)、[证据清单](../audit/phase3b/EVIDENCE_MANIFEST.json)、[账本导出](../audit/phase3b/MODEL_BUDGET_LEDGER.json)。

不需要再次输入密钥。当前正常余额不能容纳下一笔保守预留；没有自动挪用USD0.60总额中的安全余量。实例和模型访问关闭，心跳PAUSED。完整科研、Reviewer促成实际修订、三组比较及独立研究者试用仍缺验收证据。未宣称与完整Claude Science等效，未发布、未push。NEXT_PHASE_AUTHORIZED: NO。
'''
(R / 'docs/DELIVERY_INDEX.md').write_text(index)
for f in ['docs/PHASE4_SUMMARY.md', 'docs/PHASE5_SUMMARY.md']:
    prepend(f, latest + '\n\n本页下方费用、待key和核心版本是先前本地交付时的快照。现已观察到`.14`官方流程失败，最终离线核心候选是`.16`；可选领域包alpha.3仍仅与`.14`组合验证。原本地测试结果保留，未把模型失败改成成功。当前模型累计32发送/33预留，正常门拒绝下一笔，所有测试已停止。详见[Phase3B总结](PHASE3B_SUMMARY.md)。')
guide = R / 'docs/PHASE45_GETTING_STARTED.md'
text = guide.read_text(); a = text.index('## Phase3B 真实模型续行' if '## Phase3B 真实模型续行' in text else '## Phase3B 当前停止状态'); b = text.index('## 明确限制', a)
text = text[:a] + '''## Phase3B 当前停止状态

`.14`的真实运行已返回并留存全部结果；现有正常预算门拒绝下一请求。不要重新执行原live命令，不需要再次输入key。累计32次官方发送/33条预留，S=USD0.171392700；正常余额USD0.308607300不足下一笔USD0.316972800容量预留。USD0.60总上限不构成挪用安全余量的授权。

最新核心源码/候选包为`.16`，只在无模型模式完成针对工具身份、错误回传、Python/R执行复跑与生命周期的测试。官方profile和本机领域示例profile均恢复停用的`.14`；alpha.3与`.16`组合未验证。不要通过重写冻结配置将候选冒充已官方复测版本。

''' + text[b:]; guide.write_text(text)
prepend('docs/PHASE45_GETTING_STARTED.md', '当前状态更新：`.14`官方流程已实际运行但失败；`.16`候选完成定向本地工程验证，模型NOT_RUN。下列无模型示例仍使用已恢复的`.14`+alpha.3独立profile；停止所有收费续行。详见[当前交付入口](DELIVERY_INDEX.md)。')
compat = R / 'docs/PHASE45_COMPATIBILITY.md'
text = compat.read_text().replace('| 核心 | 0.3.1-phase3b.14，74成员保持冻结 | 本轮无官方模型复测 |', '| 官方测试核心 | 0.3.1-phase3b.14，74成员保持冻结；实际15次新增官方请求 | 完整工作流FAILED/PARTIAL |\n| 离线候选核心 | 0.3.1-phase3b.16，74成员一致，定向宿主/Python/R/生命周期通过 | 模型NOT_RUN；与alpha.3组合未验证 |')
compat.write_text(text)
for f, body in [
    ('docs/DECISION_LOG.md', '记录官方`.14`完整链路FAIL及USD0.48正常准入拒绝；保持USD0.60和容量上界不变，不重抽样。工具安全错误/ID契约修复为独立`.16`候选，`.15`缓存打包问题和所有原始记录保留。不会将本地SCRIPTED结果替代官方验收，原34项不升级；最终停用并恢复原profile。'),
    ('docs/IMPLEMENTATION_BACKLOG.md', '已完成：实际官方运行核账、5次recipe/code身份错误的归因、safe HarnessError回传、目录枚举、错误ID/跨项目负例、Python/R真实execute/reproduce、干净包`.16`、浏览器回放及原生卸载/恢复。待完成但当前不启动：修复版真实完整科研链、Reviewer原始证据与实际revision、P3B06原10×2完整结果、末尾官方活动取消；正常预算门不容纳新预留。Phase4/5领域专家、远程live、三组模型比较和独立研究者试用继续NOT_RUN；没有新增预算/主机。'),
]:
    prepend(f, '2026-09-28 '+body+'\n\n证据：[最终归因](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/adjudication.json)、[当前总结](PHASE3B_SUMMARY.md)。下方历史待办不自动复活旧启动条件。')

print(json.dumps({'status':'ADJUDICATION_AND_DOCS_WRITTEN', 'budget':budget, 'candidate':candidate_product, 'evidence':rel(D/'adjudication.json')}, ensure_ascii=False))
