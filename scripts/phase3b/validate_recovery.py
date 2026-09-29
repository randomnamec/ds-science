#!/usr/bin/env python3
"""Bounded final verification of the repaired, inactive Phase3B installation."""
import datetime
import hashlib
import json
import pathlib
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


def write(p, x):
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2) + '\n')


D = R / read(R / '.phase3b/recovery.json')['evidence']
assert not (A / 'model.sock').exists()
latest = sorted((R / 'audit/phase3b/live').iterdir())[-1]
assert latest.name == '20260927T124136.996775Z', 'NEW_RUN_REQUIRES_LIVE_ADJUDICATION'
for port in [19001, 19002]:
    with socket.socket() as s:
        s.settimeout(.2)
        assert s.connect_ex(('127.0.0.1', port)) != 0
processes = read(A / 'processes.json')
states = []
for key in ['host_pid', 'broker_pid']:
    pid = processes[key]
    assert not psutil.pid_exists(pid), (key, 'still alive')
    states.append({'kind': key, 'pid': pid, 'stopped': True})
identities = 0
for p in (A / 'dsh-home/science-execution/kernels').glob('*/identity.json'):
    x = read(p)
    identities += 1
    try:
        assert psutil.Process(x['pid']).create_time() != x['create_time'], 'KERNEL_STILL_ALIVE'
    except psutil.NoSuchProcess:
        pass
assert not list((A / 'dsh-home/science-execution/kernels').glob('*/connection-*.json'))
assert not (A / 'broker.sock').exists()

layout = read(R / '.phase3b/layout.json')
head = subprocess.check_output(['/usr/bin/git', '-C', str(R / '.phase1/upstream'), 'rev-parse', 'HEAD'], env=environment(), text=True).strip()
dirty = subprocess.check_output(['/usr/bin/git', '-C', str(R / '.phase1/upstream'), 'status', '--porcelain'], env=environment(), text=True).strip()
assert head == '477b4f420553e8a52c2fbccc464d7561b239c443' and not dirty
lock = read(R / 'docs/UPSTREAM_LOCK.json')
assert sha(A / 'host/cli/lib/bin.js') == lock['cli_sha256']
package = read(R / 'audit/phase3b/latest-package.json')
assert sha(R / package['file']) == package['sha256']
members = 0
with tarfile.open(R / package['file']) as tf:
    for m in tf:
        assert m.isfile() and m.name.startswith('package/')
        rel = m.name[len('package/'):]
        body = tf.extractfile(m).read()
        assert body == (R / 'packages/dsh-lab-science' / rel).read_bytes()
        assert body == (A / 'dsh-home/profiles/science/node_modules/dsh-lab-science' / rel).read_bytes()
        members += 1

authority = A / 'dsh-home/science-execution/authority/facts.sqlite'
db = sqlite3.connect('file:' + str(authority) + '?mode=ro', uri=True)
assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
counts = {table: db.execute('SELECT count(*) FROM ' + table).fetchone()[0]
          for table in ['facts', 'runs', 'research_records']}
db.close()
db = sqlite3.connect('file:' + layout['public_ledger'] + '?mode=ro', uri=True)
assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
public_attempts = db.execute('SELECT count(*) FROM attempts').fetchone()[0]
db.close()
assert public_attempts == 50
db = sqlite3.connect('file:' + layout['model_ledger'] + '?mode=ro', uri=True)
assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
assert db.execute('SELECT count(*) FROM requests').fetchone()[0] == 0
db.close()

original = read(R / 'audit/phase3/EVIDENCE_MANIFEST.json')
unchanged = []
for x in original['files']:
    rel = x['path']
    if rel.startswith(('audit/phase1/', 'audit/phase2/', 'docs/PHASE1_', 'docs/PHASE2_', 'locks/')) or rel in ['docs/ADR-020-PERSISTENT-RECEIPTS.md', 'schemas/science-execution-v2.schema.json', 'ACCEPTANCE_POLICY (1).json', '05_ACCEPTANCE_PLAN.md']:
        assert (R / rel).is_file() and sha(R / rel) == x['sha256'], rel
        unchanged.append(rel)
gate = read(R / '.phase3b/unblock-ready.json')
for rel, expected in gate['entrypoint_hashes'].items():
    assert sha(R / rel) == expected
assert sha(R / gate['workflow_rehearsal']) == gate['workflow_rehearsal_sha256']

manifest = read(R / 'audit/phase3b/EVIDENCE_MANIFEST.json')
for x in manifest['files']:
    assert (R / x['path']).is_file() and sha(R / x['path']) == x['sha256'], x['path']
assert len(read(R / 'docs/PHASE3B_ACCEPTANCE_MAP.json')['parents']) == 34
assert not (A / 'model.sock').exists()
assert sorted((R / 'audit/phase3b/live').iterdir())[-1] == latest

outcome = {'status': 'PASS', 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'scope': 'POST_REPAIR_BOUNDED_OFFLINE_INSPECTION',
           'processes': states, 'ports_closed': [19001, 19002], 'model_socket': 'ABSENT',
           'runtime_model_access': 'DISABLED', 'kernel_connection_files': 0,
           'kernel_identities_checked': identities, 'authority_counts': counts,
           'public_api_attempts': public_attempts, 'public_api_increment': 0,
           'official_model_requests': 0, 'grant_reset': False,
           'package_members_match_source_and_install': members,
           'product_repacked': False, 'source_commit': head, 'upstream_dirty': False,
           'unchanged_historical_files': unchanged,
           'sqlite_current_owned_integrity': 'PASS', 'sqlite_historical_root_cause': 'UNKNOWN',
           'MODEL_LIVE_TEST': 'NOT_RUN', 'LLM_REVIEWER_LIVE': 'NOT_RUN',
           'NEXT_PHASE_AUTHORIZED': 'NO'}
write(D / 'final-inspection.json', outcome)
tests = read(R / 'docs/PHASE3B_TEST_RESULTS.json')
tests['closedown'].update(at=outcome['at'], authority_counts=counts, processes=states,
                          source=str((D / 'final-inspection.json').relative_to(R)),
                          kernel_identities_checked=identities)
write(R / 'docs/PHASE3B_TEST_RESULTS.json', tests)
manifest['closedown'] = tests['closedown']
files = {x['path']: x for x in manifest['files']}
for p in [D / 'final-inspection.json', R / 'docs/PHASE3B_TEST_RESULTS.json', pathlib.Path(__file__).resolve()]:
    rel = str(p.relative_to(R))
    files[rel] = {'path': rel, 'bytes': p.stat().st_size, 'sha256': sha(p),
                  'category': 'BOUNDED_POST_RECOVERY_VERIFICATION'}
manifest['files'] = list(files.values())
write(R / 'audit/phase3b/EVIDENCE_MANIFEST.json', manifest)
root = read(R / 'audit/EVIDENCE_MANIFEST.json')
root['phase3b']['manifest_sha256'] = sha(R / 'audit/phase3b/EVIDENCE_MANIFEST.json')
write(R / 'audit/EVIDENCE_MANIFEST.json', root)
print(json.dumps({k: outcome[k] for k in ['status', 'authority_counts', 'public_api_attempts', 'official_model_requests', 'package_members_match_source_and_install', 'model_socket', 'NEXT_PHASE_AUTHORIZED']}))
