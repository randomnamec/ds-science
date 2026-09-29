#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record the observed startup repair without promoting fixture runs to live tests."""
import datetime
import hashlib
import json
import pathlib
import shutil
import socket
import subprocess

from record import ROOT as R, AREA as A, environment


def read(rel):
    return json.loads((R / rel).read_text(encoding='utf-8'))


def write(rel, value):
    (R / rel).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


D = pathlib.Path(read('.phase3b/recovery.json')['evidence'])
assert not (A / 'model.sock').exists(), 'DO_NOT_UPDATE_DURING_LIVE_RUN'
for port in [19001, 19002]:
    with socket.socket() as sock:
        sock.settimeout(.2)
        assert sock.connect_ex(('127.0.0.1', port)) != 0, 'HOST_STILL_RUNNING'

layout = read('.phase3b/layout.json')
module = (A / 'dsh-home/profiles/science/node_modules/dsh-lab-science/src/model-budget.mjs').as_uri()
command = ('import {PersistentModelBudget as B} from ' + json.dumps(module) + ';'
           'const b=new B(process.argv[1]);console.log(JSON.stringify(b.snapshot()));b.close();')
result = subprocess.run([layout['node'], '--input-type=module', '-e', command, layout['model_ledger']],
                        env=environment(), capture_output=True, text=True, check=True)
ledger = json.loads(result.stdout)
assert ledger['request_count'] == 0, 'NEW_MODEL_RECORDS_REQUIRE_LIVE_ADJUDICATION'
assert ledger['capacity_activation'], 'EXPECTED_USER_LAUNCH_ACTIVATION_MISSING'
assert ledger['grant_sha256'] == '394ab327b3b562b67da8090f65043f14c7ef04da5947a98a651fb946a77d4059'
assert not (A / 'model.sock').exists(), 'NEW_LIVE_RUN_STARTED'

proof = read(str(D / 'repair-evidence.json'))
rehearsal = read(proof['rehearsal'])
assert rehearsal['status'] == 'PASS' and rehearsal['official_ledger_unchanged']
failed_path = 'audit/phase3b/live/20260927T124136.996775Z/results.json'
failed = read(failed_path)
assert failed['stop_reason'] == '\"undefined\" is not valid JSON'
at = datetime.datetime.now(datetime.timezone.utc).isoformat()
blocker = 'LOCAL_CREDENTIAL_CLEARED_AFTER_STARTUP_FAILURE'
delta = {
    'id': 'P3B-RECOVERY-20260927T124908Z', 'at': at,
    'kind': 'EXISTING_PHASE3B_STARTUP_REPAIR', 'evidence': str(D),
    'prior_local_launch': failed_path, 'prior_workflow_execution': 'FAILED',
    'credential_was_supplied': True, 'credential_ready': False,
    'engineering': 'PASS_FULL_SCHEDULER_REHEARSAL',
    'rehearsal': proof['rehearsal'], 'rehearsal_task_rows': 18,
    'local_fixture_http_requests': 24, 'official_ledger_unchanged': True,
    'MODEL_LIVE_TEST': 'NOT_RUN', 'LLM_REVIEWER_LIVE': 'NOT_RUN',
    'actual_official_requests': 0, 'PHASE3B_STATUS': 'BLOCKED',
    'PHASE3_OVERALL': 'PARTIAL', 'product_code_changed': False,
    'package': '0.3.1-phase3b.9', 'only_blocker': blocker,
    'NEXT_PHASE_AUTHORIZED': 'NO',
}

tests = read('docs/PHASE3B_TEST_RESULTS.json')
assert not any(x.get('id') == delta['id'] for x in tests.get('continuations', [])), 'ALREADY_RECORDED'
tests['continuations'].append(delta)
tests['updated_at'] = at
tests['preflight'].update(status='BLOCKED_WAITING_LOCAL_REENTRY', blockers=[blocker],
                         credential_was_supplied=True, credential_ready=False,
                         engineering='PASS_FULL_SCHEDULER_REHEARSAL', local_transport='PASS',
                         official_transport='NOT_RUN')
tests['engineering_checks'].append({
    'id': 'P3B-RECOVERY-WORKFLOW', 'result': 'PASS',
    'mode': 'REAL_INSTALLED_DSH_LOCAL_HTTP_FIXTURE',
    'evidence': [proof['rehearsal'], str(D / 'repair-evidence.json'),
                 'audit/phase3b/logs/20260927T125602.166298Z-recovery-local-prepare.json'],
    'task_rows': 18, 'local_fixture_http_requests': 24,
    'limits': 'Remote replies are fixtures; no real-model quality or official authentication is inferred.',
})
tests['failures_and_retests'].append({
    'id': delta['id'], 'mode': 'AUTHORIZED_OFFICIAL_LAUNCH_PRE_DISPATCH_FAILURE',
    'original_result': 'FAIL', 'original_error': failed['stop_reason'],
    'original_evidence': failed_path, 'official_attempts': 0,
    'repair_result': 'PASS_LOCAL_FULL_WORKFLOW_REHEARSAL',
    'retained_attempts': [str(p.relative_to(R)) for p in sorted((R / D).glob('rehearsal-*/results.json'))],
    'limits': 'Official rerun still pending; key cleared from memory when failed launcher exited.',
})
for check in tests['model_checks']:
    check.update(result='NOT_RUN', gate='NOT_RUN', blockers=[blocker])
    for assertion in check.get('assertion_results', []):
        assertion.update(result='NOT_RUN', reason='Observed launcher failure preceded all official dispatch; repaired locally, awaiting terminal reentry.')
tests['model_budget']['bound_activation'] = 'ACTIVATED_APPEND_ONLY_ORIGINAL_GRANT_RETAINED'
tests['model_budget']['portable_snapshot'] = str(D / 'snapshots/model-budget.sqlite')
tests['closedown'].update(at=at, model_socket='ABSENT', runtime_model_access='DISABLED',
                         credentials_read='USER_HIDDEN_TERMINAL_INPUT_BY_APPROVED_AUTH_COMPONENT_ONLY',
                         source=str(pathlib.Path(failed_path).parent / 'closedown.json'))
write('docs/PHASE3B_TEST_RESULTS.json', tests)
write('audit/phase3b/MODEL_BUDGET_LEDGER.json', ledger)
write(str(D / 'official-ledger-current.json'), ledger)

state = read('PROJECT_STATE.json')
state['NEXT_PHASE_AUTHORIZED'] = False
state['implementation_status'] = 'PHASE3B_STARTUP_REPAIRED_WAITING_LOCAL_REENTRY'
state['next_action'] = 'Rerun the tested local terminal launcher and enter key privately; the prior user launch failed before dispatch and cleared its memory-only key. Continue the existing frozen plan and cumulative ledger.'
state['phase3b'].update(credential_ready=False, credential_was_supplied=True,
                       blockers=[blocker], model_budget=tests['model_budget'],
                       local_startup_engineering='PASS_FULL_SCHEDULER_REHEARSAL',
                       test_instances_stopped=True, model_access_after_test='DISABLED')
state['phase3b']['continuations'].append(delta)
state['phase3']['technical_readiness_scope'] = 'Existing Phase3B startup failure repaired and fully rehearsed locally; only private terminal reentry remains. This is not model quality evidence or Phase4 authorization.'
write('PROJECT_STATE.json', state)

summary = '''# Phase 3B 本轮修复：启动失败已复测，等待本地重新输入

**PHASE3B_STATUS: BLOCKED；PHASE3_OVERALL: PARTIAL。** 用户已于 2026-09-27 12:41 UTC 在安全启动器输入测试密钥。随后本项目测试调度器错误读取原生工具返回结构，出现 `"undefined" is not valid JSON`，尚未发出官方模型请求便退出。密钥按内存限定策略清除；这不是用户未完成输入，也不是官方认证失败。

已修复原生结构化返回读取、配方 ID、被截断的展示文本误作 JSON、审查材料大小限制及失败记录。经过两次保留的失败与修复，完整本地排练通过：18 个任务记录、24 次本地 HTTP fixture 请求，实际工具、真实合成计算、独立审查上下文、修订与取消均经过已安装 DSH。远端回复为测试替身，不计作真实 DeepSeek 或语义质量通过。

费用容量上界和 21 项真实传输绑定检查仍有效。原正式账本的容量激活记录已追加，原 grant 未改、预算未重置。官方请求 **0**；累计费用估计 / 未结预留 / 在途预留为 **USD 0 / 0 / 0**，总上限 **USD 0.60**，正常计划上限 **USD 0.48**；下一次保守预留 **USD 0.316972800**。产品仍为 `0.3.1-phase3b.9`，产品源码未变，未重复打包；变更为测试调度器、启动器、测试驱动和结果归档。

本轮证据：[启动原始失败](../audit/phase3b/live/20260927T124136.996775Z/results.json)、[修复记录](../audit/phase3b/continuations/20260927T124908Z-recovery/repair-evidence.json)、[完整本地排练](../audit/phase3b/continuations/20260927T124908Z-recovery/rehearsal-1790513714536/results.json)。原 34 项验收没有提升，SQLite 历史根因继续 UNKNOWN。测试实例与模型访问已关闭，数据和所有失败保留。

当前仅需在自己的本地终端重新执行以下一个命令并隐藏输入 key；无需再次批准同一预算，密钥不要发到对话：

```sh
/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live
```

`CREDENTIAL_REF: env:DSH_SCIENCE_DEEPSEEK_API_KEY`；`CREDENTIAL_READY: NO`（失败退出后已清除）；`TRANSPORT_LEDGER_LOCAL: PASS`；`OFFICIAL_TRANSPORT_LEDGER: NOT_RUN`；`MODEL_LIVE_TEST: NOT_RUN`；`LLM_REVIEWER_LIVE: NOT_RUN`；`P3B-01—06: NOT_RUN`；`NEXT_PHASE_AUTHORIZED: NO`。

---

以下保留此前总结与当时状态，最新结果以上方本轮记录为准。

'''
p = R / 'docs/PHASE3B_SUMMARY.md'
p.write_text(summary + p.read_text(encoding='utf-8'), encoding='utf-8')
p = R / 'docs/PHASE3_SUMMARY.md'
p.write_text('本轮 Phase3B 更新：用户已隐藏输入，但启动器在官方发送前失败；现已修复并完成完整本地 fixture 排练，待本地重新输入。官方模型请求仍为 0，Phase3 整体仍 PARTIAL。详情见 [Phase3B 总结](PHASE3B_SUMMARY.md)。\n\n' + p.read_text(encoding='utf-8'), encoding='utf-8')
p = R / 'docs/PHASE3B_PREFLIGHT.md'
p.write_text('2026-09-27 继续执行更新：用户已输入密钥并激活原账本容量方法，调度器启动失败后密钥清除。启动失败现已修复并完整排练；当前仅待本地重新输入，不能再表述为用户从未配置。官方请求仍为 0，费用上界与传输绑定核查不变。[证据](../audit/phase3b/continuations/20260927T124908Z-recovery/repair-evidence.json)。\n\n' + p.read_text(encoding='utf-8'), encoding='utf-8')
for rel, text in [
    ('docs/DECISION_LOG.md', '\n\n## Phase3B 启动故障修复（2026-09-27）\n\n保留用户已输入密钥但尚未发送的真实失败。原生 tools.execute 使用 value.data，事件回放使用 meta.result.data，不从可能截断的展示文本反序列化。测试驱动仍复用宿主原生循环；完整本地 fixture 排练通过不能替代官方模型验收。原批准模型、冻结计划、原账本与预算保持。产品源码未改，不重新打包。证据：audit/phase3b/continuations/20260927T124908Z-recovery/repair-evidence.json。\n'),
    ('docs/IMPLEMENTATION_BACKLOG.md', '\n\n## Phase3B 当前续行（2026-09-27）\n\n已完成启动结构读取及归档修复，完整已安装宿主本地排练通过。剩余：用户本地启动器重新隐藏输入后，沿原预算执行官方工具闭环、P3B-01—06、逐断言核查与必要回归；不得以本地替身结果升级语义质量。Phase4 未授权。\n'),
    ('audit/phase3b/FAILURES_AND_RETESTS.md', '\n\n## 2026-09-27 用户本地输入后的启动故障\n\n原始失败：live/20260927T124136.996775Z/results.json，调度器将不存在的展示字段解析为 JSON；官方发送 0。修复中另保留配方 ID 重复前缀和截断展示文本解析两个失败。最终 continuations/20260927T124908Z-recovery/rehearsal-1790513714536/results.json 完整本地排练 PASS（18 任务、24 fixture HTTP）。官方模型重跑仍待本地重新输入；没有掩盖失败或计作 DeepSeek 通过。\n'),
]:
    p = R / rel
    backup = R / D / 'baseline' / rel
    if not backup.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, backup)
    p.write_text(p.read_text(encoding='utf-8') + text, encoding='utf-8')

acceptance = read('docs/PHASE3B_ACCEPTANCE_MAP.json')
acceptance.setdefault('continuations', []).append(delta)
acceptance['updated_at'] = at
write('docs/PHASE3B_ACCEPTANCE_MAP.json', acceptance)
write(str(D / 'continuation-result.json'), delta)

# Back up only the approved stage ledger with its locked SQLite runtime.
backup = R / D / 'snapshots/model-budget.sqlite'
backup.parent.mkdir(exist_ok=True)
assert not backup.exists()
code = 'import sqlite3,sys; s=sqlite3.connect("file:"+sys.argv[1]+"?mode=ro",uri=True); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.close(); s.close()'
subprocess.run([str(pathlib.Path(layout['prefix']) / 'bin/python'), '-c', code,
                layout['model_ledger'], str(backup)], env=environment(), check=True)
backup.chmod(0o600)

manifest = read('audit/phase3b/EVIDENCE_MANIFEST.json')
manifest.setdefault('continuations', []).append(delta)
manifest['updated_at'] = at
manifest['model_budget'] = tests['model_budget']
manifest['closedown'] = tests['closedown']
manifest['findings'].append({
    'id': 'P3B-RECOVERY-01', 'conclusion': 'User supplied a memory-only key; startup failed before official dispatch. Repaired full scheduler passes local fixture rehearsal; official rerun remains pending.',
    'evidence_category': 'ACTUAL_FAILED_LOCAL_LAUNCH_AND_INSTALLED_HOST_HTTP_FIXTURE_RETEST',
    'locations': [failed_path, str(D / 'repair-evidence.json'), proof['rehearsal']],
    'urls': [], 'commit': '477b4f420553e8a52c2fbccc464d7561b239c443',
    'limitations': 'No official authentication/model quality inference; historical SQLite root cause UNKNOWN; no Phase4 authority.',
})
files = {x['path']: x for x in manifest['files']}
changed = ['PROJECT_STATE.json', 'docs/PHASE3B_SUMMARY.md', 'docs/PHASE3_SUMMARY.md',
           'docs/PHASE3B_PREFLIGHT.md', 'docs/PHASE3B_TEST_RESULTS.json', 'docs/PHASE3B_ACCEPTANCE_MAP.json',
           'docs/DECISION_LOG.md', 'docs/IMPLEMENTATION_BACKLOG.md', 'audit/phase3b/FAILURES_AND_RETESTS.md',
           'audit/phase3b/MODEL_BUDGET_LEDGER.json', '.phase3b/recovery.json', '.phase3b/unblock-ready.json',
           'scripts/phase3b/launch_live.py', 'scripts/phase3b/finish_live.py', 'scripts/phase3b/report_recovery.py',
           'tests/phase3b/live-workflow.mjs', 'tests/phase3b/workflow-rehearsal.mjs', 'tests/phase3b/driver/index.mjs']
paths = [R / rel for rel in changed] + list((R / D).rglob('*'))
paths += list((R / 'audit/phase3b/logs').glob('*recovery*'))
paths += list((R / 'audit/phase3b').glob('*driver.0a2d5d25a2b0.tgz'))
for p in paths:
    if p.is_file() and '__pycache__' not in p.parts:
        rel = str(p.relative_to(R))
        files[rel] = {'path': rel, 'bytes': p.stat().st_size, 'sha256': digest(p),
                      'category': 'PHASE3B_RECOVERY_REAL_LOCAL_REHEARSAL_NOT_MODEL_LIVE'}
manifest['files'] = list(files.values())
write('audit/phase3b/EVIDENCE_MANIFEST.json', manifest)
root = read('audit/EVIDENCE_MANIFEST.json')
root['phase3b'].update(manifest_sha256=digest(R / 'audit/phase3b/EVIDENCE_MANIFEST.json'),
                       project_state_sha256=digest(R / 'PROJECT_STATE.json'),
                       local_startup_engineering='PASS_FULL_SCHEDULER_REHEARSAL',
                       only_blocker=blocker, continuation=str(D / 'continuation-result.json'))
write('audit/EVIDENCE_MANIFEST.json', root)
print(json.dumps({'status': 'RECORDED', 'official_requests': 0, 'rehearsal_rows': 18,
                  'capacity_activation': 'RETAINED', 'next_phase_authorized': False}))
