#!/usr/bin/env python3
"""Validate current reports/index and immutable anchors without executing tools/models."""
import ast
import datetime
import hashlib
import json
import pathlib
import re
import sqlite3
from decimal import Decimal
from urllib.parse import unquote

import jsonschema
from record import ROOT as R, AREA as A


def read(rel):
    return json.loads((R / rel).read_text())


def sha(rel):
    return hashlib.sha256((R / rel).read_bytes()).hexdigest()


def write(rel, value):
    (R / rel).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


ref = read('.phase3b/live-remediation.json')
D = pathlib.Path(ref['evidence'])
assert not (A / 'model.sock').exists()
t = read('docs/PHASE3B_TEST_RESULTS.json')
s = read('PROJECT_STATE.json')
m = read('audit/phase3b/EVIDENCE_MANIFEST.json')
root = read('audit/EVIDENCE_MANIFEST.json')
assert root['phase3b']['manifest_sha256'] == sha('audit/phase3b/EVIDENCE_MANIFEST.json')
assert root['phase3b']['project_state_sha256'] == sha('PROJECT_STATE.json')
for entry in m['files']:
    assert (R / entry['path']).stat().st_size == entry['bytes'], entry['path']
    assert sha(entry['path']) == entry['sha256'], entry['path']
for finding in m['findings']:
    assert all(x in finding for x in ['evidence_category', 'locations', 'urls', 'commit', 'limitations'])
    assert all((R / rel).is_file() for rel in finding['locations'])
for rel in ['docs/PHASE3B_TEST_RESULTS.json', 'docs/PHASE3B_ACCEPTANCE_MAP.json', 'PROJECT_STATE.json',
            'audit/phase3b/OUTBOUND_MANIFEST.json', 'audit/phase3b/MODEL_BUDGET_LEDGER.json',
            str(D / 'adjudication.json'), str(D / 'semantic-results.json'), str(D / 'engineering-results.json')]:
    read(rel)
schema_count = 0
for p in (R / 'schemas').glob('*.json'):
    schema = json.loads(p.read_text())
    jsonschema.validators.validator_for(schema).check_schema(schema)
    schema_count += 1
for p in (R / 'scripts/phase3b').glob('*.py'):
    ast.parse(p.read_text(), filename=str(p))
links = []
for rel in ['docs/PHASE3B_SUMMARY.md', 'docs/PHASE3_SUMMARY.md', 'docs/PHASE3B_PREFLIGHT.md']:
    p = R / rel
    for dest in re.findall(r'\]\(([^)]+)\)', p.read_text()):
        dest = unquote(dest.strip('<>').split('#')[0])
        if not dest or '://' in dest:
            continue
        assert (p.parent / dest).resolve().exists(), (rel, dest)
        links.append({'document': rel, 'target': dest})
plan = read('docs/PHASE3B_TEST_PLAN.json')
assert sha('docs/PHASE3B_TEST_PLAN.json') == t['freeze']['sha256']
assert sha('docs/PHASE3_MODEL_BUDGET_PROPOSAL.md') == t['freeze']['proposal_sha256']
assert sha('PHASE3B_AUTHORIZATION.md') == t['freeze']['authorization_sha256']
assert sha('tests/phase3b/runtime-challenges.json') == plan['runtime_fixture_sha256']
assert sha('tests/phase3b/scoring-private.json') == plan['scoring_private_sha256']
for case, frozen in zip(t['model_checks'], plan['tests']):
    assert case['id'] == frozen['id'] and case['assertions'] == frozen['assertions']
    assert case['normal_requests_max'] == frozen['normal_requests_max']
    assert case['all_attempts_max'] == frozen['all_attempts_max']
parents = read('docs/PHASE3B_ACCEPTANCE_MAP.json')['parents']
baseline = read(str(D / 'baseline/docs/PHASE3B_ACCEPTANCE_MAP.json'))['parents']
assert len(parents) == len(baseline) == 34
assert [(x['id'], x['result']) for x in parents] == [(x['id'], x['result']) for x in baseline]
assert t['parent_counts'] == {'PASS': 11, 'NOT_RUN': 22, 'LIVE_PASS': 1}
expected = ['PARTIAL', 'FAILED', 'PASS', 'FAILED', 'FAILED', 'FAILED']
assert [x['result'] for x in t['model_checks']] == expected
assert t['PHASE3B_STATUS'] == s['phase3b']['status'] == m['STATUS'] == 'PARTIAL'
assert t['MODEL_LIVE_TEST'] == s['MODEL_LIVE_TEST'] == m['MODEL_LIVE_TEST'] == 'RUN'
assert t['LLM_REVIEWER_LIVE'] == s['LLM_REVIEWER_LIVE'] == 'RUN'
assert t['CURRENT_PRODUCT_MODEL_LIVE_TEST'] == 'NOT_RUN'
assert not s['NEXT_PHASE_AUTHORIZED'] and t['NEXT_PHASE_AUTHORIZED'] == 'NO'
assert t['model_budget']['actual_model_requests'] == 17
assert sum(x['actual_requests'] for x in t['model_checks']) == 17
assert t['public_api_budget']['cumulative_attempts'] == 50 and t['public_api_budget']['phase3b_attempts'] == 0
assert t['semantic_metrics']['complete_final_observations'] == 0
assert t['semantic_metrics']['incomplete_final_observations'] == len(t['challenge_results']) == 20
assert t['semantic_metrics']['observed_draft_cases'] == 5
budget = t['model_budget']
assert sum(Decimal(budget[x]) for x in ['usage_estimated_USD', 'unknown_reserved_USD', 'active_reserved_USD', 'next_request_reservation_USD']) == Decimal('0.679169700')
assert Decimal(budget['remaining_approved_USD']) < Decimal(budget['next_request_reservation_USD'])
ledger = read('audit/phase3b/MODEL_BUDGET_LEDGER.json')
assert ledger['request_count'] == 18 and ledger['grant_sha256'] == budget['grant_sha256']
L = read('.phase3b/layout.json')
db = sqlite3.connect('file:' + L['model_ledger'] + '?mode=ro', uri=True)
assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
requests = db.execute('SELECT * FROM requests ORDER BY id').fetchall()
events = db.execute('SELECT * FROM events ORDER BY rowid').fetchall()
assert db.execute("SELECT count(*) FROM events WHERE event='TRANSPORT_DISPATCH'").fetchone()[0] == 17
assert db.execute('SELECT status,count(*) FROM requests GROUP BY status').fetchall() == [('S', 17), ('U', 1)]
db.close()
archive = sqlite3.connect('file:' + str(R / D / 'snapshots/model-budget.sqlite') + '?mode=ro', uri=True)
assert requests == archive.execute('SELECT * FROM requests ORDER BY id').fetchall()
assert events == archive.execute('SELECT * FROM events ORDER BY rowid').fetchall()
archive.close()
gate = read('.phase3b/unblock-ready.json')
assert gate['version'] == '0.3.1-phase3b.10' and gate['scope'] == 'LOCAL_ENGINEERING_ONLY'
for rel, digest in gate['entrypoint_hashes'].items():
    assert sha(rel) == digest, rel
for key in ['transport_results', 'auth_process_results', 'workflow_rehearsal']:
    assert sha(gate[key]) == gate[key + '_sha256']
if 'reviewer_empty_evidence_negative' in gate:
    key = 'reviewer_empty_evidence_negative'
    assert sha(gate[key]) == gate[key + '_sha256']
    negative = read(gate[key])
    assert negative['missing_evidence_guard']['local_receiver_requests'] == 0
    assert negative['missing_evidence_guard']['local_reservations'] == 0
    assert read(gate['workflow_rehearsal'])['scenario'] == 'COMPLETE_REVIEW_EVIDENCE'
assert (R / t['product']['file']).is_file() and sha(t['product']['file']) == t['product']['sha256']
outcome = {'status': 'PASS', 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'indexed_files_verified': len(m['files']), 'local_markdown_links_verified': len(links),
           'json_schema_definitions_checked': schema_count, 'frozen_case_assertions_and_limits': 'UNCHANGED',
           'original_parent_results': 'UNCHANGED_34', 'case_verdicts': expected,
           'model_ledger_rows_and_events': 'UNCHANGED_17_SETTLED_1_UNKNOWN_17_DISPATCHES',
           'current_package': '0.3.1-phase3b.10', 'current_package_model_live': 'NOT_RUN',
           'new_model_requests': 0, 'PHASE3_OVERALL': 'PARTIAL', 'NEXT_PHASE_AUTHORIZED': 'NO'}
if ref.get('relay_continuation'):
    relay=read(pathlib.Path(ref['relay_continuation'])/'result.json')
    assert relay['release_applied'] is False and relay['official_requests_added']==0
    proposal=read(pathlib.Path(ref['relay_continuation'])/'request-plan.json')
    assert proposal['remaining_normal_slots_total']==22
    assert proposal['case_slot_table'][-1]['remaining_normal_slots']==14
    assert proposal['closeout_feedback']['approval_granted'] is False
    assert proposal['status']=='PROPOSAL_ONLY_NOT_ENABLED'
target = str(pathlib.Path(ref.get('relay_continuation', ref.get('reviewer_guard', str(D)))) / 'delivery-validation.json')
assert not (R / target).exists(), 'PRESERVE_PRIOR_VALIDATION'
write(target, outcome)
# The validator output is linked after checking all input hashes; no self-hash cycle.
m['files'].append({'path': target, 'bytes': (R / target).stat().st_size, 'sha256': sha(target)})
m['delivery_validation'] = target
write('audit/phase3b/EVIDENCE_MANIFEST.json', m)
root['phase3b']['manifest_sha256'] = sha('audit/phase3b/EVIDENCE_MANIFEST.json')
write('audit/EVIDENCE_MANIFEST.json', root)
print(json.dumps(outcome))
