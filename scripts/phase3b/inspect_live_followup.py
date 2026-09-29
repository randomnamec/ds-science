#!/usr/bin/env python3
"""Read-only final checks of this owned stage; no credential or model access."""
import ast
import datetime
import hashlib
import json
import os
import pathlib
import re
import socket
import sqlite3
import subprocess
import tarfile

import psutil
from record import ROOT as R, AREA as A, environment


def read(p):
    return json.loads(p.read_text())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


D = R / read(R / '.phase3b/live-remediation.json')['evidence']
L = read(R / '.phase3b/layout.json')
closed = read(D / 'closedown.json')
assert not (D / 'final-inspection.json').exists(), 'PRESERVE_PRIOR_INSPECTION'
for name in ['model.sock', 'broker.sock']:
    assert not (A / name).exists(), name
for port in L['ports']:
    with socket.socket() as s:
        s.settimeout(.2)
        assert s.connect_ex(('127.0.0.1', port)) != 0
proc = read(A / 'processes.json')
states = []
for key in ['host_pid', 'broker_pid']:
    assert not psutil.pid_exists(proc[key]), key
    states.append({'kind': key, 'pid': proc[key], 'stopped': True})
identities = 0
for p in (A / 'dsh-home/science-execution/kernels').glob('*/identity.json'):
    x = read(p)
    identities += 1
    try:
        assert psutil.Process(x['pid']).create_time() != x['create_time']
    except psutil.NoSuchProcess:
        pass
assert not list((A / 'dsh-home/science-execution/kernels').glob('*/connection-*.json'))
patch = read(A / 'dsh-home/profiles/science/cordis.patch.yml')
patches = {x.get('id'): x for x in patch}
assert patches['agent-default-model']['config']['provider'] == 'phase3-scripted'
assert patches['llm-deepseek']['disabled']
assert patches['llm-deepseek-account']['disabled']
head = subprocess.check_output(['/usr/bin/git', '-C', str(R / '.phase1/upstream'), 'rev-parse', 'HEAD'], env=environment(), text=True).strip()
dirty = subprocess.check_output(['/usr/bin/git', '-C', str(R / '.phase1/upstream'), 'status', '--porcelain'], env=environment(), text=True).strip()
assert head == '477b4f420553e8a52c2fbccc464d7561b239c443' and not dirty
assert sha(A / 'host/cli/lib/bin.js') == read(R / 'docs/UPSTREAM_LOCK.json')['cli_sha256']
version = subprocess.check_output([L['node'], str(A / 'host/cli/lib/bin.js'), '--version'], env=environment(), text=True).strip()
assert version == '0.1.7-rc.2'
package = read(R / 'audit/phase3b/latest-package.json')
assert sha(R / package['file']) == package['sha256']
members = 0
with tarfile.open(R / package['file']) as tf:
    for m in tf:
        assert m.isfile() and m.name.startswith('package/')
        rel = m.name[len('package/'):]
        assert not any(x in rel.lower() for x in ['connection-', 'node_modules', 'test-driver', '.env', 'cookie', 'audit/'])
        body = tf.extractfile(m).read()
        assert body == (R / 'packages/dsh-lab-science' / rel).read_bytes()
        assert body == (A / 'dsh-home/profiles/science/node_modules/dsh-lab-science' / rel).read_bytes()
        members += 1
driver = A / 'dsh-home/profiles/science/node_modules/phase3-test-driver'
for name in ['index.mjs', 'privacy-probes.mjs']:
    assert (driver / name).read_bytes() == (R / 'tests/phase3b/driver' / name).read_bytes()

def database(p):
    db = sqlite3.connect('file:' + str(p) + '?mode=ro', uri=True)
    assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
    return db

db = database(A / 'dsh-home/science-execution/authority/facts.sqlite')
counts = {t: db.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in ['facts', 'runs', 'research_records']}
db.close()
assert counts == closed['authority_counts']
db = database(pathlib.Path(L['public_ledger']))
assert db.execute('SELECT count(*) FROM attempts').fetchone()[0] == 50
db.close()
db = database(pathlib.Path(L['model_ledger']))
assert db.execute('SELECT count(*) FROM requests').fetchone()[0] == 18
assert db.execute("SELECT count(*) FROM events WHERE event='TRANSPORT_DISPATCH'").fetchone()[0] == 17
assert db.execute('SELECT status, count(*) FROM requests GROUP BY status').fetchall() == [('S', 17), ('U', 1)]
model_rows = db.execute('SELECT * FROM requests ORDER BY id').fetchall()
model_events = db.execute('SELECT * FROM events ORDER BY rowid').fetchall()
db.close()
archived = database(D / 'snapshots/model-budget.sqlite')
assert model_rows == archived.execute('SELECT * FROM requests ORDER BY id').fetchall()
assert model_events == archived.execute('SELECT * FROM events ORDER BY rowid').fetchall()
archived.close()

production = []
for old in read(R / 'audit/phase1/production-metadata-midrun.json')['files']:
    p = pathlib.Path(old['path'])
    try:
        s = p.lstat()
        now = {'path': str(p), 'size': s.st_size, 'mtime_ns': s.st_mtime_ns, 'ctime_ns': s.st_ctime_ns, 'mode': s.st_mode, 'symlink_target': os.readlink(p) if p.is_symlink() else None}
    except FileNotFoundError:
        now = {'path': str(p), 'exists': False}
    assert now == old, 'SELECTED_PRODUCTION_METADATA_CHANGED'
    production.append({'path': str(p), 'unchanged': True, 'method': 'lstat/readlink only; no contents read'})
unchanged = []
for x in read(R / 'audit/phase3/EVIDENCE_MANIFEST.json')['files']:
    rel = x['path']
    if rel.startswith(('audit/phase0/', 'audit/phase1/', 'audit/phase2/', 'audit/phase3/', 'docs/PHASE1_', 'docs/PHASE2_', 'locks/')) or rel in ['docs/ADR-020-PERSISTENT-RECEIPTS.md', 'schemas/science-execution-v2.schema.json', 'ACCEPTANCE_POLICY (1).json', '05_ACCEPTANCE_PLAN.md', 'science-record.schema.json', 'records.json', 'PHASE1_AUTHORIZATION.md', 'PHASE2_AUTHORIZATION.md'] or rel.startswith('dist/'):
        assert (R / rel).is_file() and sha(R / rel) == x['sha256'], rel
        unchanged.append(rel)
proof = read(R / '.phase3b/capacity-proof.json')
for key, rel in [('authorization_sha256', 'PHASE3B_AUTHORIZATION.md'), ('proposal_sha256', 'docs/PHASE3_MODEL_BUDGET_PROPOSAL.md'), ('plan_sha256', 'docs/PHASE3B_TEST_PLAN.json'), ('addendum_sha256', 'PHASE3B_UNBLOCK_ADDENDUM.md')]:
    assert sha(R / rel) == proof[key]

scanned = 0
hits = []
for base in [D, R / 'audit/phase3b/live/20260927T131149.154019Z', R / 'audit/phase3b/logs']:
    for p in base.rglob('*'):
        if not p.is_file() or p.suffix not in ['.json', '.jsonl', '.log', '.md', '.txt'] or p.stat().st_size > 32 * 1024 * 1024:
            continue
        text = p.read_text(errors='replace')
        scanned += 1
        if re.search(r'[?&](?:token|auth|key)=[A-Za-z0-9_-]{20,}', text, re.I):
            hits.append(str(p.relative_to(R)))
assert not hits, 'URL_CREDENTIAL_PATTERN_HIT'
for p in (R / 'scripts/phase3b').glob('*.py'):
    ast.parse(p.read_text(), filename=str(p))
result = {**closed, 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'processes': states, 'kernel_identities_checked': identities,
          'source_commit': head, 'source_dirty': False, 'cli_version': version,
          'package_members_match_source_and_install': members,
          'profile_default': 'phase3-scripted', 'official_provider_disabled': True,
          'model_ledger_rows_and_events_unchanged_since_archive': True,
          'production_metadata': production, 'historical_files_unchanged': unchanged,
          'frozen_authorization_and_plan_hashes': 'UNCHANGED',
          'privacy_scan': {'owned_text_files': scanned, 'url_credential_pattern_hits': hits,
                           'scope': 'Declared owned stage output only; request body/canary checks in adjudication.json; not exhaustive secret detection'},
          'MODEL_LIVE_TEST': 'RUN', 'LLM_REVIEWER_LIVE': 'RUN',
          'current_package_live_retest': 'NOT_RUN', 'NEXT_PHASE_AUTHORIZED': 'NO'}
(D / 'final-inspection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'status': 'PASS', 'official_dispatches': 17, 'reservation_records': 18,
                  'source_package_install_members': members, 'history_files_unchanged': len(unchanged),
                  'model_access': 'DISABLED', 'test_instances_stopped': True}))
