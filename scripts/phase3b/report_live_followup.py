#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Append live adjudication and separately qualified local repairs; never call a model."""
import datetime
import hashlib
import json
import pathlib
import shutil

from record import ROOT as R, AREA as A


def read(rel):
    return json.loads((R / rel).read_text())


def write(rel, data):
    (R / rel).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def sha(rel):
    return hashlib.sha256((R / rel).read_bytes()).hexdigest()


def back_up(rel):
    target = R / D / 'baseline' / rel
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(R / rel, target)


def prepend(rel, text):
    back_up(rel)
    p = R / rel
    p.write_text(text + '\n\n---\n\n以下为保留的历史记录，其中旧状态与旧操作提示不代表当前状态。以上方最新结论为准。\n\n' + p.read_text())


ref = read('.phase3b/live-remediation.json')
D = pathlib.Path(ref['evidence'])
LIVE = ref['official_run']
assert not (A / 'model.sock').exists()
assert sorted((R / 'audit/phase3b/live').iterdir())[-1].name == pathlib.Path(LIVE).name
a = read(D / 'adjudication.json')
assert a['official_requests'] == 17 and a['reservations'] == 18
assert a['workflow_acceptance'] == 'FAILED'
closed = read(D / 'final-inspection.json')
assert closed['status'] == 'PASS' and closed['test_instances_stopped']
ledger = read('audit/phase3b/MODEL_BUDGET_LEDGER.json')
assert ledger['request_count'] == 18 and ledger['usage_estimated_USD'] == '0.045224100'
assert ledger['unknown_reserved_USD'] == '0.316972800' and ledger['active_reserved_USD'] == '0.000000000'
assert ledger['grant_sha256'] == '394ab327b3b562b67da8090f65043f14c7ef04da5947a98a651fb946a77d4059'
product = read('audit/phase3b/latest-package.json')
assert product['file'] == 'dist/dsh-lab-science-0.3.1-phase3b.10.tgz'
assert product['sha256'] == sha(product['file'])
version = '0.3.1-phase3b.10'
stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
ident = 'P3B-LIVE-FOLLOWUP-20260927T131149Z'
t = read('docs/PHASE3B_TEST_RESULTS.json')
assert not any(x.get('id') == ident for x in t['continuations']), 'ALREADY_RECORDED'
mutable = ['PROJECT_STATE.json', 'docs/PHASE3B_TEST_RESULTS.json', 'docs/PHASE3B_ACCEPTANCE_MAP.json',
           'docs/DECISION_LOG.md', 'docs/IMPLEMENTATION_BACKLOG.md', 'audit/phase3b/FAILURES_AND_RETESTS.md',
           'audit/phase3b/OUTBOUND_MANIFEST.json', '.phase3b/unblock-ready.json',
           'audit/phase3b/EVIDENCE_MANIFEST.json', 'audit/EVIDENCE_MANIFEST.json']
for rel in mutable:
    back_up(rel)
transport = 'audit/phase3b/continuations/20260927T041019Z/transport-1790515366837/results.json'
auth = 'audit/phase3b/continuations/20260927T041019Z/auth-process-1790516204456/results.json'
rehearsal = str(D.parent / 'rehearsal-1790515317453/results.json')
for rel in [transport, auth, rehearsal]:
    assert read(rel)['status'] == 'PASS'
gate = read('.phase3b/unblock-ready.json')
gate.update(version=version, scope='LOCAL_ENGINEERING_ONLY', official_admission='BLOCKED_RETAINED_RESERVATION',
            transport_results=transport, transport_results_sha256=sha(transport),
            auth_process_results=auth, auth_process_results_sha256=sha(auth),
            workflow_rehearsal=rehearsal, workflow_rehearsal_sha256=sha(rehearsal))
gate['entrypoint_hashes'] = {rel: sha(rel) for rel in gate['entrypoint_hashes']}
write('.phase3b/unblock-ready.json', gate)

budget = t['model_budget']
budget.update(actual_model_requests=17, reservation_records=18,
              provider_usage=a['provider_usage_totals'], provider_usage_status='17_COMPLETE_RESPONSES_WITH_USAGE; 1_UNDISPATCHED_RESERVATION_NO_USAGE',
              usage_estimated_USD='0.045224100', unknown_reserved_USD='0.316972800', active_reserved_USD='0.000000000',
              remaining_approved_USD='0.237803100', remaining_planned_USD='0.117803100',
              portable_snapshot=str(D / 'snapshots/model-budget.sqlite'),
              next_admission_total_USD='0.679169700', shortfall_vs_approved_USD='0.079169700',
              case_limit='P3B-05 normal maximum 3 reached; no retry for completed successful HTTP attempts',
              frozen_limits_unchanged=True, model_ledger_reset=False)
delta = {'id': ident, 'at': stamp, 'kind': 'ACTUAL_OFFICIAL_RUN_AND_LOCAL_REPAIR_ADJUDICATION',
         'evidence': str(D), 'official_run': LIVE, 'official_run_product': '0.3.1-phase3b.9',
         'current_product': version, 'current_product_official_live': 'NOT_RUN',
         'status': 'PARTIAL', 'workflow_acceptance': 'FAILED', 'MODEL_LIVE_TEST': 'RUN',
         'LLM_REVIEWER_LIVE': 'RUN', 'official_requests': 17, 'reservations': 18,
         'budget': a['budget'], 'blockers': a['current_blockers'],
         'local_repairs': 'PASS_IN_REAL_INSTALLED_HOST_WITH_SYNTHETIC_REMOTE_RESPONSES',
         'test_instances_stopped': True, 'runtime_model_access': 'DISABLED',
         'heartbeat': 'PAUSED', 'NEXT_PHASE_AUTHORIZED': 'NO'}
write(D / 'continuation-result.json', delta)
t.update(updated_at=stamp, STATUS='PARTIAL', PHASE3B_STATUS='PARTIAL', PHASE3_OVERALL='PARTIAL',
         MODEL_LIVE_TEST='RUN', LLM_REVIEWER_LIVE='RUN', MODEL_WORKFLOW_ACCEPTANCE='FAILED',
         LLM_REVIEWER_WORKFLOW_ACCEPTANCE='FAILED_MISSING_ORIGINAL_EVIDENCE_AND_REVISION',
         CURRENT_PRODUCT_MODEL_LIVE_TEST='NOT_RUN', PHASE3A_CURRENT_BUILD='PASS_NECESSARY_OFFLINE_ENGINEERING_REGRESSION; historical Phase3A public live evidence retained without a new API run',
         product=product, official_run_product={'version': '0.3.1-phase3b.9', 'file': 'dist/dsh-lab-science-0.3.1-phase3b.9.tgz',
                                              'sha256': sha('dist/dsh-lab-science-0.3.1-phase3b.9.tgz')},
         closedown={**closed, 'evidence': str(D / 'final-inspection.json')})
t['continuations'].append(delta)
t['model'].update(returned_model='deepseek-flash', system_fingerprint='NOT_RETURNED', remote_weights_version='UNKNOWN')
t['preflight'].update(status='BLOCKED_RETAINED_RESERVATION_AND_FROZEN_CASE_LIMIT', blockers=a['current_blockers'],
                      engineering='PASS_CURRENT_BUILD_LOCAL_RETEST', official_transport=a['wire_ledger_integrity'],
                      credential_was_supplied=True, credential_ready=False,
                      credential_state='SUPPLIED_SUCCESSFULLY_TO_17_OFFICIAL_REQUESTS_THEN_CLEARED_ON_EXIT; not the current admission blocker')
for check, case in zip(t['model_checks'], a['cases']):
    assert check['id'] == case['id']
    check.update(result=case['result'], gate=case['result'], actual_requests=case['official_requests'],
                 assertion_results=case['assertions'], adjudication=case,
                 blockers=[] if case['result'] == 'PASS' else a['current_blockers'],
                 prior_automatic_interpretation=str(D / 'baseline/docs/PHASE3B_TEST_RESULTS.json'))
for row in t['challenge_results']:
    early = row['attempt'] == 1 and int(row['case_id'].split('-')[-1]) <= 5
    row.update(author='RUN_DRAFT_PROTOCOL_FAILED' if early else 'NOT_RUN',
               reviewer='FAILED_PRE_DISPATCH_BINDING' if early else 'NOT_RUN',
               revision='NOT_RUN', assessment=None, gate='FAILED_INCOMPLETE_REQUIRED_WORKFLOW',
               evidence=[LIVE + '/P3B-06-1-0-draft.json', LIVE + '/P3B-06-1-0-review.json'] if early else [],
               missing_observation_not_voluntary_abstention=True)
t['semantic_metrics'].update(actual_live_observations=0, observed_draft_cases=5, complete_final_observations=0,
                             incomplete_final_observations=20, status='FAILED_INCOMPLETE_WORKFLOW_NO_VALID_FINAL_SCORES',
                             observed_model_accuracy=None, observed_model_abstention=None,
                             fixed_scorer_evidence=str(D / 'semantic-results.json'),
                             scorer_missing_policy='Frozen scorer assigns missing finals ABSTAIN (20/20); this is a completeness penalty, not 20 observed abstentions',
                             complete_revision_fraction=0, retrospective_answer_correction=False)

eng = []
def add_engineering(suffix, mode, evidence, limits):
    for rel in evidence:
        assert (R / rel).is_file(), rel
    eng.append({'id': 'P3B-LIVE-FIX-' + suffix, 'result': 'PASS', 'build': version,
                'mode': mode, 'evidence': evidence, 'limits': limits})

add_engineering('UTF8', 'LOCAL_HTTP_FIXTURE_EXACT_BYTES', [str(D / 'utf8-1790515123952/results.json'), str(D / 'utf8-1790515303979/results.json')], 'Original .9 bug reproduced; .10 fixed locally; historical U reservation retained unchanged')
add_engineering('PROJECTION', 'ACTUAL_FAILED_RECORD_OFFLINE_PROJECTION', [str(D / 'projection-regression.json')], '6 assertions; canonical same-session tool results, bounded history index; no scientific records rewritten')
add_engineering('TRANSPORT', 'INSTALLED_NATIVE_DSH_LOCAL_HTTP', [transport, auth], '21 transport assertions and separate auth crash recovery; synthetic token, no official model retest')
add_engineering('WORKFLOW', 'REAL_DSH_LOCAL_REMOTE_FIXTURE', [rehearsal], '18 task rows, 24 local fixture HTTP attempts; real tools, synthetic computation, Reviewer evidence, revision and cancellation; not semantic model evidence')
add_engineering('BUDGET', 'OFFLINE_LEDGER_AND_OUTBOUND', ['audit/phase3b/offline/2026-09-27T13-23-26-152Z/result.json'], '12 checks; real official ledger read only and unchanged; frozen constraints not relaxed')
for name in ['cross-scope', 'host-suite', 'concurrency', 'integrity', 'contracts-privacy', 'portability', 'examples', 'reports',
             'research', 'boundaries', 'disable', 'native-uninstall', 'native-reinstall', 'reinstalled-recovery', 'history']:
    logs = sorted((R / 'audit/phase3b/logs').glob('*-live-fix10-' + name + '.json'))
    assert logs and read(str(logs[-1].relative_to(R)))['exit_code'] == 0, name
    add_engineering(name.upper(), 'INSTALLED_DSH_ENGINEERING_REGRESSION', [str(logs[-1].relative_to(R))], 'Frozen previous ability scope; scripted model and synthetic/public cached evidence, no fresh official/API inference')
add_engineering('BROWSER', 'REAL_CHROME_READ_ONLY', [str(D / 'browser-live-replay-1790515738819/result.json'), 'audit/phase3b/browser/2026-09-27T13-27-25-569Z-replay/result.json'], 'Plots/report and original official sessions replay; 0 new tools/models/public requests; no complete missing report inferred')
add_engineering('CLOSEDOWN', 'BOUNDED_READ_ONLY_AND_ARTIFACT_VERIFICATION', [str(D / 'closedown.json'), str(D / 'final-inspection.json'), str(D / 'native-uninstalled.json')], '72 source/archive/install members match, owned processes stopped, profile model access disabled; bounded production metadata only')
denied = sorted((R / 'audit/phase3b/logs').glob('*-live-fix10-prepare-budget-denied.json'))[-1]
denied_log = read(str(denied.relative_to(R)))
assert denied_log['exit_code'] == 1 and 'INSUFFICIENT_REMAINING_CUMULATIVE_BUDGET' in (R / denied_log['log']).read_text()
add_engineering('ADMISSION', 'EXPECTED_LOCAL_PREPARE_REFUSAL', [str(denied.relative_to(R)), denied_log['log']], 'Expected exit 1 before key input/network; not a new failed model call')
t['engineering_checks'].extend(eng)
write(D / 'engineering-results.json', {'build': version, 'status': 'PASS', 'official_model_calls_during_repair': 0, 'checks': eng})
new_failed_commands = []
for p in sorted((R / 'audit/phase3b/logs').glob('20260927T13*.json')):
    x = read(str(p.relative_to(R)))
    if x.get('exit_code', 0) != 0 and p != denied:
        new_failed_commands.append({'command_record': str(p.relative_to(R)), 'exit_code': x['exit_code'], 'log': x['log']})
t['failures_and_retests'].append({'id': ident, 'official_workflow_result': 'FAILED', 'official_attempts': 17,
                                'original': LIVE + '/results.json', 'adjudication': str(D / 'adjudication.json'),
                                'retained_failed_commands': new_failed_commands,
                                'utf8_attempts': [str(p.relative_to(R)) for p in sorted((R / D).glob('utf8-*/results.json'))],
                                'browser_attempts': [str(p.relative_to(R)) for p in sorted((R / D).glob('browser-live-replay-*/result.json'))],
                                'local_repair': str(D / 'engineering-results.json'),
                                'official_retest': 'NOT_RUN_BUDGET_AND_FROZEN_CASE_LIMIT',
                                'sqlite_historical_root_cause': 'UNKNOWN'})
for p in t['parent_acceptance']:
    p.update(current_build_version=version, phase3b_live_adjudication=str(D / 'adjudication.json'),
             phase3b_live_parent_promotion='NONE', phase3b_current_build_evidence=[x['id'] for x in eng])
t['live_reports'] = {'A_public_brief': {'result': 'FAILED_INCOMPLETE', 'raw': LIVE + '/P3B-02.md'},
                     'B_model_selected_compute': {'result': 'FAILED_INCOMPLETE', 'raw': LIVE + '/P3B-05.md'},
                     'actual_author_review_revisions': {'result': 'FAILED_NO_NEW_REVISION', 'reviewer': LIVE + '/P3B-04-review.md', 'author_attempt': LIVE + '/P3B-04-author-revision.json'},
                     'fault_case_report': {'result': 'PASS_SIX_DECLARED_FIXTURES_ONLY', 'raw': LIVE + '/P3B-03.md'},
                     'challenge_draft': LIVE + '/P3B-06-1-0-draft.md',
                     'substitution_for_live': 'FORBIDDEN', 'repair_fixture_reports': rehearsal,
                     'missing_complete_reports_explicit': True}
t['limitations'] = t['limitations'][2:] + [
    'Official workflows FAILED/PARTIAL on .9; final .10 repairs have local engineering evidence only and no official model retest.',
    'Reviewer live input was []; no original scientific evidence review or accepted author revision was completed.',
    'Five first-pass challenge drafts only; zero complete final revisions out of the frozen twenty. No model quality PASS.',
    'Retained reservation prevents next admission; P3B05 exhausted three normal calls. No further call or sampling was authorized by this report.',
    'Model live activity RUN is not scientific workflow acceptance; all original34 parent results unchanged.',
    'No provider billing reconciliation; remote weights UNKNOWN, SQLite historical root cause UNKNOWN; production, hard-memory/OOM, remote and cross-platform limits unchanged.']
write('docs/PHASE3B_TEST_RESULTS.json', t)

state = read('PROJECT_STATE.json')
state.update(implementation_status='PHASE3B_PARTIAL_LIVE_FAILED_REPAIRS_OFFLINE_VERIFIED',
             next_action='STOP under existing limits. Preserve one unresolved reservation and all failures. Further live tests require admissible cumulative budget and explicit resolution of the frozen case repetition limit; do not ask for the key again or enter Phase4.',
             MODEL_LIVE_TEST='RUN', LLM_REVIEWER_LIVE='RUN', NEXT_PHASE_AUTHORIZED=False)
state['missing_or_unknown'] = [
    'Current live blockers: retained USD0.316972800 plus spent USD0.045224100 prevents another USD0.316972800 reservation (USD0.679169700 > USD0.60); P3B05 three normal calls exhausted. Not a missing-key blocker.',
    'Official 17 HTTP200/usage responses verify transport activity, but P3B01 partial and P3B02/04/05/06 failed/incomplete. Current .10 fixes have no official model retest.',
] + state['missing_or_unknown'][2:]
state['missing_or_unknown'] = [x.replace('Model review, narrative quality and task autonomy not measured.', 'A bounded live attempt failed workflow/quality gates; broad scientific competence remains unvalidated.') for x in state['missing_or_unknown']]
state['phase3b'].update(status='PARTIAL', closed_at=stamp, product=product, model=t['model'], model_budget=budget,
                        blockers=a['current_blockers'], local_startup_engineering='PASS_CURRENT_BUILD_LOCAL_RETEST',
                        current_product_official_live='NOT_RUN', official_run_product='0.3.1-phase3b.9',
                        model_workflow_acceptance='FAILED', reviewer_workflow_acceptance='FAILED',
                        credential_ready=False, credential_was_supplied=True,
                        credential_state='CLEARED_AFTER_SUCCESSFUL_OFFICIAL_AUTHENTICATION; not current blocker',
                        test_instances_stopped=True, model_access_after_test='DISABLED',
                        installed_inactive=True, test_plugins_uninstalled=False, heartbeat='PAUSED')
state['phase3b']['continuations'].append(delta)
state['phase3'].update(phase3b_status='PARTIAL', phase3_overall='PARTIAL', current_build=version,
                       current_build_regression=t['PHASE3A_CURRENT_BUILD'],
                       model_categories={x['id']: x['result'] for x in a['cases']},
                       technical_readiness_scope='Official transport ran; required scientific workflows failed. Local .10 repairs validated; no new live admission or Phase4 authorization.',
                       model_budget_field_semantics='Historical Phase3A completion budget only; current Phase3B ledger is separately preserved in phase3b.model_budget')
write('PROJECT_STATE.json', state)
acceptance = read('docs/PHASE3B_ACCEPTANCE_MAP.json')
assert [(x['id'], x['result']) for x in acceptance['parents']] == [(x['id'], x['result']) for x in t['parent_acceptance']]
acceptance.update(updated_at=stamp, current_build=version, live_adjudication=str(D / 'adjudication.json'),
                  current_required_regression=str(D / 'engineering-results.json'),
                  parent_upgrades_from_this_run=0)
acceptance['continuations'].append(delta)
acceptance['partial_only_additional_coverage']['official_live_attempt'] = {
    'P3B01': 'PARTIAL native tool loop/error observed; official cancellation NOT_RUN',
    'P3B02': 'FAILED public chain/brief', 'P3B03': 'PASS six explicit input fixtures only',
    'P3B04': 'FAILED empty-evidence reviewer/no revision', 'P3B05': 'FAILED no execute/reproduce',
    'P3B06': 'FAILED no complete final observation; original parent criteria unchanged'}
write('docs/PHASE3B_ACCEPTANCE_MAP.json', acceptance)
outbound = read('audit/phase3b/OUTBOUND_MANIFEST.json')
outbound.update(status='ACTUAL_OFFICIAL_DISPATCHES_REVIEWED', model_requests=17,
                official_run=LIVE, wire_records=a['wire_records'],
                official_model='deepseek-flash', protocol='native Messages; thinking disabled',
                endpoint='https://api.deepseek.com/anthropic/v1/messages',
                evidence=str(D / 'adjudication.json'),
                privacy_scope=a['privacy_scope'], raw_auth_headers_exported=False,
                runtime_fixture='tests/phase3b/runtime-challenges.json; labelled separately from live public sources',
                no_new_public_queries=True, private_or_patient_data_used=False)
write('audit/phase3b/OUTBOUND_MANIFEST.json', outbound)

summary = f'''# Phase 3B 真实调用与修复收口（2026-09-27）

**PHASE3B_STATUS: PARTIAL；PHASE3_OVERALL: PARTIAL。** 用户本地输入密钥后，已安装 DSH 发出 **17 次官方 DeepSeek 请求**，全部返回 HTTP 200 与 usage。真实模型自主选择过工具；完整公共检索、合成计算、证据审查和修订链未通过，不能宣布科研插件整体可用。当前不再需要输入 key，也不应直接重跑。

实际调用使用 `.9` 包。随后修复了中文 UTF-8 跨 HTTP 分块解码导致请求绑定失配、历史工具展示被截断后误作完整 JSON、doctor 混淆历史计算状态与当前模型状态的问题。已生成并实际安装 [`.10` 包](../{product['file']})，SHA-256 `{product['sha256']}`；72 个发行文件与源码和安装内容一致。**`.10` 仅完成本地复测，官方模型复测 NOT_RUN**。DSH 仍为 `0.1.7-rc.2` / `477b4f420553e8a52c2fbccc464d7561b239c443`。

| 冻结测试 | 实际判定 | 关键依据 |
|---|---|---|
| P3B-01 | PARTIAL | 3 次请求，自主工具、多轮回传和缺文件错误通过；计划最后执行的真实取消未到达 |
| P3B-02 | FAILED | 2 次请求；历史展示截断触发出站拒绝，未形成 LIVE 公共证据链和中文简报 |
| P3B-03 | PASS，限定六例 | 3 次请求；歧义、全文缺失、零命中、冲突、检索失败及越权六类显式 fixture；不是六次实时 API 故障 |
| P3B-04 | FAILED | 独立只读 Reviewer 实际调用 1 次，但输入为 `[]`，无原始证据审查；作者修订未完成 |
| P3B-05 | FAILED | 3 次正常请求上限已达到；只有诊断/开内核/读旧记录，没有本轮 execute 或 reproduce |
| P3B-06 | FAILED | 5 次官方请求，仅收到首批 5 例初稿且输出协议不合格；首个 Reviewer 预留后发送前失败，无有效最终修订 |

逐断言及原文见 [真实判定](../{D}/adjudication.json)、[测试结果](PHASE3B_TEST_RESULTS.json) 和 [原始运行](../{LIVE}/results.json)。完整质量观察为 **0/20**；分母保留 10 例×2 次，不能把缺失视为模型主动弃权，也不能把 5 例初稿当成完整验收。[冻结评分输出及限制](../{D}/semantic-results.json) 保留。没有向被测模型提供评分答案、追加抽样或人工改正模型答案。

费用沿用原账本，未重置、未追加：

| 费用项 | USD |
|---|---:|
| 按 17 次 usage 保守推算 | 0.045224100 |
| 未结预留（1 笔） | 0.316972800 |
| 在途预留 | 0.000000000 |
| 原累计批准上限 / 正常计划上限 | 0.60 / 0.48 |
| 扣除已用与未结后的批准余额 | 0.237803100 |
| 下一次所需预留 | 0.316972800 |
| 加入下一次后的累计准入金额 | 0.679169700 |

并非花完 USD0.60；**现有预留使下一次请求超出累计上限 USD0.079169700**。第 18 笔有 RESERVED/BOUND、无 DISPATCH，记录发送前 `SCIENCE_MODEL_DISPATCH_BINDING_MISMATCH`，退出时保守保留 `UNKNOWN_AFTER_CRASH`。本地已复现并修复分块解码问题，但未清空、改写或手工结算原预留。`--prepare` 实际拒绝于预算检查，未输入密钥或联网。另有 P3B-05 冻结正常次数已用完；不能把成功 HTTP 请求当作 429/503 重试。

供应商返回输入 **123,979**、输出 **6,692** tokens，按冻结峰时/缓存未命中价格保守计算；`BILLING_RECONCILED: NO`，没有查询账户账单。请求/返回模型均为 `deepseek-flash`，官方文档映射 DeepSeek-V4.1-Flash；实际权重版本 UNKNOWN，未返回 fingerprint。路径保持 `deepseek` → `https://api.deepseek.com/anthropic/v1/messages`，native Messages，thinking disabled；容量上界 C=1,048,576，全部计费输出上界 O=2,000。价格与协议以[本次启动保存的官方页面](../{LIVE}/pricing.html)、[Messages 页面](../{LIVE}/messages.html)及[既有容量依据](../audit/phase3b/continuations/20260927T041019Z/capacity-proof.json)为证，不声称账户硬限额或精确 tokenizer。

修复后的实际工程复测：[UTF-8 字节绑定](../{D}/utf8-1790515303979/results.json)、6 项原始失败记录投影检查、21 项安装后 provider 到本地 HTTP 传输检查、独立认证进程崩溃恢复、18 任务/24 本地 fixture 请求的完整排练，以及既有能力的 8 组回归、真实 Python/R 合成计算、研究工具、卸载重装和重启回放均通过。全部见[工程证据](../{D}/engineering-results.json)，远端替身结果不证明 DeepSeek 的科学能力。真实 Chrome [回放官方失败会话](../{D}/browser-live-replay-1790515738819/result.json)前后均为 357 个运行、89 个研究记录、50 次公共 API、18 个模型预留与17 次官方发送，没有产生新调用。

两条要求的完整中文科研报告 **未完成**。保留[公共简报过程文本](../{LIVE}/P3B-02.md)、[计算过程文本](../{LIVE}/P3B-05.md)、[空证据 Reviewer 原文](../{LIVE}/P3B-04-review.md)、[作者修订失败记录](../{LIVE}/P3B-04-author-revision.json)及[六类受控情形中文报告](../{LIVE}/P3B-03.md)。旧计算成果和修复后 fixture 报告不能替代缺失的模型成果。

原 34 项仍为 **11 PASS、B02 历史 LIVE_PASS、22 NOT_RUN**，不因局部测试提高父项。Phase3A 必要当前构建工程回归通过；实时来源证据保留 Phase3A 历史，3B 公共 API 增量为 0，累计50次/5,079,964字节/4次全文。SQLite 历史辅助错误根因 UNKNOWN；当前三个自有 SQLite 库完整性通过，两个结论分开。计算仅 SYNTHETIC_DEV_ONLY，未读取真实科研数据、未开放任意生成代码；强隔离/OOM、远程、跨平台、生产版本兼容和独立专家金标准仍未验证。

[最终关闭检查](../{D}/final-inspection.json)：测试宿主、认证入口、内核与端口已关闭；隔离 profile 恢复 scripted 默认并禁用官方 provider。数据、原始失败、未结预留和安装包保留，夜间续行已暂停。生产 DSH 的已审计非秘密元数据未变；未发布、未 push、未进入 Phase4。

`MODEL_LIVE_TEST: RUN — workflow FAILED/PARTIAL`；`LLM_REVIEWER_LIVE: RUN — evidence review FAILED`；`CURRENT_PACKAGE_MODEL_LIVE_TEST: NOT_RUN`；`CREDENTIAL_REF: env:DSH_SCIENCE_DEEPSEEK_API_KEY`；`CREDENTIAL_READY: NO（运行结束按策略清除，非当前阻断）`；`TRANSPORT_LEDGER_LOCAL: PASS`；`OFFICIAL_TRANSPORT_LEDGER: PASS_17_DISPATCH_BINDINGS（另有1笔预发送失败）`；`ONLY_USER_ACTION_REMAINING: 不是单一密钥步骤，存在预算准入与冻结次数限制`；**`NEXT_PHASE_AUTHORIZED: NO`**。
'''
prepend('docs/PHASE3B_SUMMARY.md', summary)
prepend('docs/PHASE3_SUMMARY.md', '2026-09-27 Phase3B 最新收口：真实 DeepSeek 17次官方请求已发生，完整科研工作流 FAILED/PARTIAL；最终 `.10` 修复通过必要本地工程回归，尚未官方复测。Phase3A 历史 PASS 与当前必要工程回归保留，Phase3 整体保持 **PARTIAL**。未结预留使下一请求不可准入，P3B05 冻结正常次数已达上限；不要再要求输入 key。实例和模型访问关闭，NEXT_PHASE_AUTHORIZED: NO。完整证据与逐项结论见 [Phase3B 总结](PHASE3B_SUMMARY.md)。')
prepend('docs/PHASE3B_PREFLIGHT.md', f'''# 最新准入状态：预算与冻结次数阻断

2026-09-27 已实际发送17次官方请求，认证成功且返回usage。密钥已按内存策略清除，**当前不是缺密钥阻断，不应重跑 live 启动器**。

费用 S=0.045224100、U=0.316972800、R=0 USD；下一次容量预留0.316972800将使累计准入达到0.679169700，超过原0.60总上限，也超过0.48正常计划门。无网络、无凭证的 `--prepare` 已实际返回 `INSUFFICIENT_REMAINING_CUMULATIVE_BUDGET`。P3B05三个正常请求已全部使用，冻结重复上限未改。

`.10` 本地凭证隔离、21项传输绑定、独立认证进程崩溃/账本恢复与完整排练通过；原预留不清零。官方 `.9` 原始失败与 `.10` 本地修复分别记录在[收口总结](PHASE3B_SUMMARY.md)和[判定](../{D}/adjudication.json)。`MODEL_LIVE_TEST: RUN`，科学流程未通过；`NEXT_PHASE_AUTHORIZED: NO`。''')
for rel, heading, text in [
    ('docs/DECISION_LOG.md', 'Phase3B 真实调用后修复与保守收口', '保留17次官方成功HTTP与完整工作流失败的区别。中文IPC按完整有界字节解码，原生工具结果从同session的结构化value取得，研究历史投影为显式有界索引，保留权威记录。实际代码变更生成.10并经真实安装/本地fixture/浏览器验证，官方复测NOT_RUN。原第18笔U预留不修改；P3B05冻结次数不放宽；不以密钥缺失掩盖预算与次数限制。'),
    ('docs/IMPLEMENTATION_BACKLOG.md', 'Phase3B 当前停止点', '完成：UTF-8绑定、工具展示截断、doctor状态说明修复及.10本地回归。仍失败/缺失：LIVE公共查询简报、模型选择真实compute与reproduce、读取原始证据的Reviewer、作者新revision、20个完整语义观察、官方活动请求取消。下一请求当前不可准入；即使未结费用将来获证据核清，P3B05也不能未经明确决定追加冻结正常次数。不得自动重跑、重置预算、降门槛或进入Phase4。'),
    ('audit/phase3b/FAILURES_AND_RETESTS.md', '2026-09-27 官方运行失败与.10本地修复', '官方run 20260927T131149.154019Z发出17次HTTP200并返回usage，但工作流失败：历史截断出站拒绝、P3B05次数门、Reviewer证据为空、中文分块导致绑定失配。第18笔仅预留未发送，U保持。UTF-8负例复现、修复、六项投影与完整排练均保留。开发中socket路径过长、旧零请求断言、浏览器中文按钮定位失败均保留并已复测。预算prepare拒绝为预期负例；原SQLite UNKNOWN不改。')]:
    p = R / rel
    p.write_text(p.read_text() + '\n\n## ' + heading + '\n\n' + text + '\n\n证据：' + str(D / 'adjudication.json') + '；' + str(D / 'engineering-results.json') + '。\n')
print(json.dumps({'status': 'RECORDED', 'product': version, 'official_requests': 17,
                  'PHASE3B_STATUS': 'PARTIAL', 'new_official_calls': 0, 'NEXT_PHASE_AUTHORIZED': 'NO'}))
