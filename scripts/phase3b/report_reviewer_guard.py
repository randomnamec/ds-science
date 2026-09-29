#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record the zero-cost reviewer prerequisite fix without changing live results."""
import datetime
import hashlib
import json
import pathlib
import shutil
import socket
import sqlite3
import tarfile

import psutil
from record import ROOT as R, AREA as A


def read(rel):
    return json.loads((R / rel).read_text())


def write(rel, data):
    (R / rel).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


ref = read('.phase3b/live-remediation.json')
D, previous = pathlib.Path(ref['reviewer_guard']), pathlib.Path(ref['evidence'])
assert not (R / D / 'result.json').exists(), 'PRESERVE_PREVIOUS_RESULT'
negative = 'audit/phase3b/continuations/20260927T124908Z-recovery/rehearsal-1790518556431/results.json'
positive = 'audit/phase3b/continuations/20260927T124908Z-recovery/rehearsal-1790518580276/results.json'
n, p = read(negative), read(positive)
assert n['status'] == p['status'] == 'PASS'
assert n['scenario'] == 'MISSING_REVIEW_EVIDENCE' and p['scenario'] == 'COMPLETE_REVIEW_EVIDENCE'
assert n['missing_evidence_guard']['local_receiver_requests'] == 0
assert n['missing_evidence_guard']['local_reservations'] == 0
assert n['official_ledger_unchanged'] and p['official_ledger_unchanged']
assert len(n['workflow']['rows']) == len(p['workflow']['rows']) == 18
assert len(read(str(pathlib.Path(negative).parent / 'receiver.json'))) == 18
assert len(read(str(pathlib.Path(positive).parent / 'receiver.json'))) == 24
L = read('.phase3b/layout.json')
for name in ['model.sock', 'broker.sock']:
    assert not (A / name).exists()
for port in L['ports']:
    with socket.socket() as s:
        s.settimeout(.2)
        assert s.connect_ex(('127.0.0.1', port)) != 0
processes = json.loads((A / 'processes.json').read_text())
states = []
for name in ['host_pid', 'broker_pid']:
    assert not psutil.pid_exists(processes[name])
    states.append({'kind': name, 'pid': processes[name], 'stopped': True})
identities = 0
for path in (A / 'dsh-home/science-execution/kernels').glob('*/identity.json'):
    x = json.loads(path.read_text())
    identities += 1
    try:
        assert psutil.Process(x['pid']).create_time() != x['create_time']
    except psutil.NoSuchProcess:
        pass
assert not list((A / 'dsh-home/science-execution/kernels').glob('*/connection-*.json'))
patch = {x.get('id'): x for x in json.loads((A / 'dsh-home/profiles/science/cordis.patch.yml').read_text())}
assert patch['agent-default-model']['config']['provider'] == 'phase3-scripted'
assert patch['llm-deepseek']['disabled'] and patch['llm-deepseek-account']['disabled']
db = sqlite3.connect('file:' + L['model_ledger'] + '?mode=ro', uri=True)
old = sqlite3.connect('file:' + str(R / previous / 'snapshots/model-budget.sqlite') + '?mode=ro', uri=True)
for query in ['SELECT * FROM requests ORDER BY id', 'SELECT * FROM events ORDER BY rowid']:
    assert db.execute(query).fetchall() == old.execute(query).fetchall()
assert db.execute('SELECT status,count(*) FROM requests GROUP BY status').fetchall() == [('S', 17), ('U', 1)]
db.close()
old.close()
public = sqlite3.connect('file:' + L['public_ledger'] + '?mode=ro', uri=True)
assert public.execute('SELECT count(*) FROM attempts').fetchone()[0] == 50
public.close()
authority = A / 'dsh-home/science-execution/authority'
db = sqlite3.connect('file:' + str(authority / 'facts.sqlite') + '?mode=ro', uri=True)
assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
counts = {t: db.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in ['facts', 'runs', 'research_records']}
snapshot = R / D / 'snapshots'
snapshot.mkdir()
backup = sqlite3.connect(snapshot / 'authority.sqlite')
db.backup(backup)
backup.close()
db.close()
(snapshot / 'authority.sqlite').chmod(0o600)
# Store only new immutable objects; the preceding full archive is retained.
objects = []
unchanged = 0
for subdir in ['objects', 'sealed']:
    for path in (authority / subdir).rglob('*'):
        assert not path.is_symlink()
        if not path.is_file():
            continue
        rel = path.relative_to(authority)
        old_path = R / previous / 'snapshots' / rel
        if old_path.exists():
            assert sha(path) == sha(old_path), str(rel)
            unchanged += 1
        else:
            target = snapshot / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            objects.append({'path': str(rel), 'sha256': sha(target), 'bytes': target.stat().st_size})
write(D / 'snapshots/object-delta.json', {'base': str(previous / 'snapshots'), 'new_objects': objects, 'unchanged_base_objects': unchanged})
product = read('audit/phase3b/latest-package.json')
assert sha(R / product['file']) == product['sha256']
members = 0
with tarfile.open(R / product['file']) as archive:
    for m in archive:
        assert m.isfile() and m.name.startswith('package/')
        rel = m.name[len('package/'):]
        body = archive.extractfile(m).read()
        assert body == (R / 'packages/dsh-lab-science' / rel).read_bytes()
        assert body == (A / 'dsh-home/profiles/science/node_modules/dsh-lab-science' / rel).read_bytes()
        members += 1
assert members == 72
gate = read('.phase3b/unblock-ready.json')
gate.update(workflow_rehearsal=positive, workflow_rehearsal_sha256=sha(R / positive),
            reviewer_empty_evidence_negative=negative, reviewer_empty_evidence_negative_sha256=sha(R / negative))
gate['entrypoint_hashes'] = {rel: sha(R / rel) for rel in gate['entrypoint_hashes']}
write('.phase3b/unblock-ready.json', gate)
at = datetime.datetime.now(datetime.timezone.utc).isoformat()
delta = {'id': 'P3B-REVIEWER-PREREQUISITE-GUARD', 'at': at, 'status': 'PASS_LOCAL_ENGINEERING_ONLY',
         'scope': 'EXISTING_PHASE3B_TEST_SCHEDULER', 'evidence': str(D), 'negative': negative, 'positive': positive,
         'empty_evidence_receiver_requests': 0, 'empty_evidence_reservations': 0,
         'empty_evidence_case_result': 'FAILED_PREREQUISITE', 'normal_fixture_requests': 24,
         'official_requests_added': 0, 'official_requests_cumulative': 17,
         'official_ledger_unchanged': True, 'public_api_increment': 0,
         'plugin_repacked': False, 'plugin_version': '0.3.1-phase3b.10',
         'freeze_and_original34_unchanged': True, 'MODEL_LIVE_TEST': 'NOT_RUN_FOR_THIS_LOCAL_REPAIR',
         'PHASE3B_STATUS': 'PARTIAL', 'PHASE3_OVERALL': 'PARTIAL', 'NEXT_PHASE_AUTHORIZED': 'NO',
         'limits': 'Remote responses are explicit HTTP fixtures. Empty-evidence guard and normal path tested; the separate failed-review/empty-text revision guard is not independently fault-injected in this run.'}
write(D / 'result.json', delta)
closed = {**read(previous / 'final-inspection.json'), 'at': at, 'processes': states,
          'authority_counts': counts, 'kernel_identities_checked': identities,
          'current_check_scope': 'Owned process/kernel shutdown, sockets, ports, disabled profile, source/archive/install match, unchanged model ledger and public quota',
          'historical_production_and_upstream_check': str(previous / 'final-inspection.json'),
          'artifact_snapshot': str(D / 'snapshots/authority.sqlite'),
          'artifact_object_delta': str(D / 'snapshots/object-delta.json')}
write(D / 'closedown.json', closed)
t = read('docs/PHASE3B_TEST_RESULTS.json')
prior = read(D / 'baseline/docs/PHASE3B_TEST_RESULTS.json')
assert [(x['id'], x['result'], x['actual_requests']) for x in t['model_checks']] == [(x['id'], x['result'], x['actual_requests']) for x in prior['model_checks']]
t['updated_at'] = at
t['engineering_checks'].append({'id': delta['id'], 'result': 'PASS', 'mode': 'INSTALLED_DSH_HTTP_FIXTURE_WITH_ZERO_DISPATCH_NEGATIVE',
                                'build': '0.3.1-phase3b.10', 'evidence': [str(D / 'result.json'), negative, positive],
                                'limits': delta['limits']})
t['continuations'].append(delta)
t['closedown'] = {**closed, 'evidence': str(D / 'closedown.json')}
write('docs/PHASE3B_TEST_RESULTS.json', t)
s = read('PROJECT_STATE.json')
s['phase3b']['continuations'].append(delta)
s['phase3b'].update(closed_at=at, test_instances_stopped=True, model_access_after_test='DISABLED',
                    last_local_repair='REVIEW_ORIGINAL_EVIDENCE_REQUIRED_GUARD',
                    last_local_repair_evidence=str(D / 'result.json'))
s['next_action'] = 'Await pasted follow-up instruction resolving retained reservation accounting and frozen case limits. Existing USD0.60 cumulative cap remains; no automatic live rerun, key search, budget reset or Phase4.'
write('PROJECT_STATE.json', s)
acceptance = read('docs/PHASE3B_ACCEPTANCE_MAP.json')
acceptance['updated_at'] = at
acceptance['continuations'].append(delta)
acceptance['partial_only_additional_coverage']['reviewer_prerequisite_guard'] = str(D / 'result.json')
write('docs/PHASE3B_ACCEPTANCE_MAP.json', acceptance)
summary = f'''# 2026-09-27 后续免费修复：空证据不再触发 Reviewer

继续现有 Phase3B，未增加官方调用或费用。测试调度器发现原始证据包为空时，现在保留 P3B-04 前置条件失败，不创建 Reviewer 会话，不预留费用、不发送 Reviewer 或修订请求；其他独立测试仍可按原冻结规则执行。另增加失败/空审查输出不触发作者修订的保护，该异常分支本轮未单独注入测试，不扩大测试通过范围。

真实安装后的本地 HTTP 负例验证：P3B-04 **0 次预留、0 次实际 HTTP**，失败状态保留；正常证据路径完整排练 **18 个任务记录、24 次本地 fixture 请求**通过，实际工具与合成计算仍运行。两次复测使用合成认证，官方累计账本完全未变。仅测试调度器及排练代码有改动，发行源码未变，`.10` 包未重复打包。证据见[本轮记录](../{D}/result.json)。

当前仍为 **Phase3B PARTIAL / Phase3 PARTIAL**；官方累计17次、估算USD0.045224100、未结USD0.316972800、在途0。下一次需要USD0.316972800，准入累计会达USD0.679169700，超出原USD0.60。P3B05三个正常请求已用完。密钥确实已在上轮生效，当前阻断不是“用户没输入key”。原模型、预算、冻结测试与34项父验收没有更改。

交给规划 GPT 的下一步应先明确两项：如何依据已保留证据核查这笔发送前失败的预留（只能追加核账记录，不能删旧账、按猜测释放或重置预算）；如何处理已用完的冻结正常次数并区分原始失败与获准的修复复测。未收到用户粘贴的新指令前，不擅自改变这两项。测试实例与模型访问已再次关闭，夜间续行保持暂停。**NEXT_PHASE_AUTHORIZED: NO**。

---

以下为上一轮完整 live 判定与保留历史；本次免费修复未改变这些 live 结果。

'''
path = R / 'docs/PHASE3B_SUMMARY.md'
path.write_text(summary + path.read_text())
for rel, text in [
    ('docs/PHASE3_SUMMARY.md', '2026-09-27 免费续行：空原始证据的 Reviewer 请求已由测试调度器前置拒绝，真实安装后的本地负例和正常排练通过。官方累计17次与账本不变，Phase3整体仍PARTIAL；详见[Phase3B总结](PHASE3B_SUMMARY.md)。'),
    ('docs/PHASE3B_PREFLIGHT.md', '2026-09-27 免费续行：调度器新增空证据零预留/零发送保护，本地真实宿主复测通过，入口哈希已更新。官方预算阻断与P3B05冻结次数限制未解除，不再次要求用户输入key。'),
]:
    path = R / rel
    path.write_text(text + '\n\n' + path.read_text())
for rel, text in [
    ('docs/IMPLEMENTATION_BACKLOG.md', '已完成免费的空证据 Reviewer 前置保护，负例0预留/0发送与正常排练通过。剩余live验收仍受未结预留和冻结次数约束，待用户粘贴规划GPT的下一条明确指令；原USD0.60不追加或重置。'),
    ('docs/DECISION_LOG.md', 'Reviewer没有原始证据时保留失败并阻止空请求，而不是花费预算得到“没有材料”的响应；独立后续测试继续受原次数/预算门控制。仅调度器变更，不重打插件包、不用fixture提升科学质量结果。'),
]:
    path = R / rel
    path.write_text(path.read_text() + '\n\n## Phase3B 空证据前置保护（2026-09-27）\n\n' + text + '\n\n证据：' + str(D / 'result.json') + '。\n')
print(json.dumps({'status': delta['status'], 'negative_http_requests': 0, 'positive_fixture_requests': 24,
                  'official_requests_added': 0, 'authority_counts': counts, 'plugin_repacked': False,
                  'test_instances_stopped': True, 'NEXT_PHASE_AUTHORIZED': 'NO'}))
