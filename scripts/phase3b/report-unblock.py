"""Increment the existing Phase 3B report from executed continuation evidence.

No model/network call, package rebuild, budget initialization, or parent upgrade.
Historical reports are retained under the already-created continuation baseline.
"""
import collections, copy, datetime, hashlib, json, pathlib, shutil

R = pathlib.Path(__file__).resolve().parents[2]
A = R / 'audit/phase3b'
D = R / json.loads((R / '.phase3b/continuation.json').read_text())['evidence']
now = datetime.datetime.now(datetime.timezone.utc).isoformat()
read = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
rel = lambda p: str(p.relative_to(R))
def write(p, value):
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

gate = read(R / '.phase3b/unblock-ready.json')
transport = read(R / gate['transport_results'])
assert transport['package'] == gate['version'] == '0.3.1-phase3b.9'
assert transport['status'] == 'PASS' and all(x['status'] == 'PASS' for x in transport['results'])
assert read(R / gate['auth_process_results'])['status'] == 'PASS'
credential = sorted(D.glob('credential-*/results.json'))[-1]
assert read(credential)['status'] == 'PASS'
proof = read(R / '.phase3b/capacity-proof.json')
product = read(A / 'latest-package.json')
assert sha(R / product['file']) == product['sha256']
inspection = read(D / 'final-inspection.json')
closed = read(D / 'closedown.json')
assert inspection['status'] == closed['status'] == 'PASS'
ledger = read(A / 'MODEL_BUDGET_LEDGER.json')
assert ledger['request_count'] == 0
assert all(ledger[k] == '0.000000000' for k in ['usage_estimated_USD', 'unknown_reserved_USD', 'active_reserved_USD'])
assert read(D / 'baseline/audit/phase3b/MODEL_BUDGET_LEDGER.json')['grant_sha256'] == ledger['grant_sha256']

commands = []
for p in sorted((A / 'logs').glob('*.json')):
    x = read(p)
    commands.append({'path': rel(p), **x})
write(A / 'COMMAND_INDEX.json', commands)
current = [x for x in commands if 'unblock-release9-' in x['path']]
assert current and all(x['exit_code'] == 0 for x in current if 'no-tty' not in x['path'])
no_tty = [x for x in current if 'no-tty' in x['path']][-1]
assert no_tty['exit_code'] == 1
assert 'CREDENTIAL_REQUIRES_LOCAL_TTY' in (R / no_tty['log']).read_text()
expected = ['cross-scope', 'host-suite', 'concurrency', 'integrity', 'contracts-privacy',
            'portability', 'examples', 'reports', 'protocol', 'budget', 'offline',
            'research-workflow', 'runtime-boundaries', 'browser', 'lifecycle-disable',
            'native-reinstall', 'lifecycle-reinstalled', 'replay', 'browser-replay',
            'credential-launcher', 'prepare', 'archive', 'final-inspection']
for suffix in expected:
    assert any(x['path'].endswith('-unblock-release9-' + suffix + '.json') for x in current), suffix

continuation = {
    'at': now, 'kind': 'EXISTING_PHASE3B_UNBLOCK_CONTINUATION', 'evidence': rel(D),
    'version': gate['version'], 'status': 'OFFLINE_STARTUP_ENGINEERING_PASS',
    'credential_ref': proof['credential_ref'], 'CREDENTIAL_READY': 'NO',
    'INPUT_BOUND_METHOD': 'VERIFIED_OFFICIAL_CAPACITY_CONSERVATIVE_DERIVATION',
    'NEXT_REQUEST_RESERVATION_USD': '0.316972800',
    'TRANSPORT_LEDGER_LOCAL': 'PASS', 'local_transport_assertions': len(transport['results']),
    'OFFICIAL_TRANSPORT_LEDGER': 'NOT_RUN', 'MODEL_REQUESTS': 0,
    'only_blocker': 'CREDENTIAL_NOT_CONFIGURED',
    'MODEL_LIVE_TEST': 'NOT_RUN', 'LLM_REVIEWER_LIVE': 'NOT_RUN',
    'PHASE3B_STATUS': 'BLOCKED', 'PHASE3_OVERALL': 'PARTIAL',
    'ONLY_USER_ACTION_REMAINING': '/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live',
    'test_instances_stopped': True, 'model_access': 'DISABLED', 'NEXT_PHASE_AUTHORIZED': 'NO',
}
write(D / 'continuation-result.json', continuation)
write(D / 'credential-state.json', {'at': now, 'method': 'installed runtime/deepseek_auth.py --status; exact approved reference only',
                                  'credential_ref': proof['credential_ref'], 'ready': False,
                                  'value_length_prefix_or_fingerprint_recorded': False})

t = read(D / 'baseline/docs/PHASE3B_TEST_RESULTS.json')
t['updated_at'] = now
t['product'] = product
t['model']['credential_reference'] = proof['credential_ref']
t['preflight'] = {'status': 'BLOCKED', 'blockers': ['CREDENTIAL_NOT_CONFIGURED'],
                  'engineering': 'PASS', 'local_transport': 'PASS', 'official_transport': 'NOT_RUN',
                  'evidence': 'docs/PHASE3B_PREFLIGHT.md'}
t.setdefault('continuations', []).append(continuation)
t['history'] = [{'path': rel(D / 'baseline/docs/PHASE3B_TEST_RESULTS.json'),
                 'sha256': sha(D / 'baseline/docs/PHASE3B_TEST_RESULTS.json'),
                 'meaning': 'Complete pre-addendum results, not replaced by new model evidence'}]
for c in t['model_checks']:
    assert c['result'] == 'NOT_RUN' and c['actual_requests'] == 0
    c['blockers'] = ['CREDENTIAL_NOT_CONFIGURED']
    for a in c['assertion_results']:
        a['reason'] = 'CREDENTIAL_NOT_CONFIGURED; local fixture coverage is not real-model coverage'
t['engineering_checks'].extend([
    {'id': 'P3B-UNBLOCK-CREDENTIAL', 'result': 'PASS', 'mode': 'ACTUAL_PTY_SYNTHETIC_KEY',
     'name': 'Exact resolver, no echo, no-TTY refusal, no fallback', 'evidence': [rel(credential), no_tty['log']],
     'limits': 'Real credential absent; no official authentication attempted.'},
    {'id': 'P3B-UNBLOCK-BOUND', 'result': 'PASS', 'mode': 'OFFICIAL_DOCUMENTS_AND_FIXED_POINT_ARITHMETIC',
     'name': 'Full context capacity bound, enforced complete output bound and original cumulative grant',
     'evidence': [rel(D / 'capacity-proof.json'), rel(D / 'pricing.html'), rel(D / 'messages.html')],
     'limits': 'Conservative derivation, not provider quote or account-side hard cap; usage not yet returned.'},
    {'id': 'P3B-UNBLOCK-TRANSPORT', 'result': 'PASS', 'mode': 'INSTALLED_NATIVE_PROVIDER_REAL_LOOPBACK_HTTP',
     'name': 'Persistent single-use reservation binds actual native wire body; failure gates send zero requests',
     'assertion_count': len(transport['results']), 'evidence': [gate['transport_results'], gate['auth_process_results']],
     'limits': 'Remote service replaced with explicit local fixture, never labelled DeepSeek live.'},
    {'id': 'P3B-UNBLOCK-REGRESSION', 'result': 'PASS', 'mode': 'REAL_DSH_KERNELS_BROWSER_SCRIPTED_PLANNER',
     'name': 'Final release installation, prior abilities, uninstall, reinstall, readonly replay, cleanup',
     'evidence': [x.get('log', x['path']) for x in current if x['exit_code'] == 0] + [rel(D / 'native-uninstalled.json'), rel(D / 'final-inspection.json')],
     'limits': 'No new parent acceptance PASS; Phase3A public live evidence historical, not repeated.'},
])
for check in t['engineering_checks']:
    if not check['id'].startswith('P3B-UNBLOCK-'):
        check['historical_build'] = '0.3.1-phase3b.2'
        check['current_build_retest'] = 'P3B-UNBLOCK-REGRESSION; see current commands for exact coverage'
mb = t['model_budget']
mb.update(portable_snapshot=rel(D / 'snapshots/model-budget.sqlite'),
          rate_verification=rel(D / 'capacity-proof.json'),
          next_request_reservation_USD='0.316972800',
          input_token_estimate=12000, input_token_upper_bound=1048576,
          upper_bound_method='OFFICIAL_MODEL_CAPACITY', output_billable_upper_bound=2000,
          input_bound_source='https://api-docs.deepseek.com/quick_start/pricing/',
          output_bound_source='https://api-docs.deepseek.com/guides/anthropic_api/',
          bound_activation='INSERT-only record on authenticated startup; original grant bytes retained, not yet activated in zero-request official ledger',
          grant_sha256=ledger['grant_sha256'])
mb['normal_and_retry_limits']['max_input_tokens_semantics'] = 'Historical 12000 planning estimate; addendum capacity method reserves 1048576 input tokens; no exact tokenizer claim'
t['public_api_budget']['evidence'] = rel(D / 'snapshots/public-ledger-records.json')
t['closedown'] = {**closed, 'installed_inactive': True, 'test_plugins_uninstalled': False,
                  'uninstall_and_reinstall_test': 'PASS', 'model_socket': 'ABSENT'}
t['limitations'][1] = 'Local native serializer/auth-IPC/ledger/HTTP binding verified; official endpoint transport and model quality remain NOT_RUN.'
failed = [x for x in commands if x.get('started_at', '') >= '20260927T041019' and x['exit_code'] != 0]
t['failures_and_retests'].append({
    'id': 'UNBLOCK-DEV-HISTORY', 'result': 'FAILURES_RETAINED_FINAL_RETEST_PASS',
    'original_commands': [{'record': x['path'], 'log': x['log'], 'exit_code': x['exit_code'],
                           'classification': 'EXPECTED_NO_TTY_REJECTION' if 'no-tty' in x['path'] else 'DEVELOPMENT_FAILURE'} for x in failed],
    'initial_failure': rel(D / 'initial-failure.txt'),
    'additional_helper_failure': rel(D / 'archive-system-sqlite-failure.json'),
    'fixes': ['Cordis explicit llm injection and valid native retry policy',
              'Handle native finish.error correctly in test driver; reject leaked host system path before send',
              'Resolve symlinked auth transport entry for installed native package',
              'Restore isolated scripted default after native selectModel; do not modify production config',
              'Use the already-locked science Python for jsonschema/SQLite helpers'],
    'retests': [x.get('log', x['path']) for x in current if x['exit_code'] == 0],
    'historical_sqlite_root_cause': 'UNKNOWN; present system3.43.2 helper errors are not equated with the original missing trace',
    'model_test_failures': 0, 'official_attempts': 0,
})
write(R / 'docs/PHASE3B_TEST_RESULTS.json', t)

am = read(D / 'baseline/docs/PHASE3B_ACCEPTANCE_MAP.json')
assert len(am['parents']) == 34
counts = dict(collections.Counter(p['result'] for p in am['parents']))
assert counts == {'PASS': 11, 'NOT_RUN': 22, 'LIVE_PASS': 1}
am['updated_at'] = now
am['continuation'] = continuation
for p in am['parents']:
    if p['result'] == 'PASS':
        p['phase3b_continuation_evidence'] = ['P3B-UNBLOCK-REGRESSION']
        p['current_build_version'] = gate['version']
am['partial_only_additional_coverage'] = {'A01/A02/A04': 'Final installed native regression; parent definitions unchanged',
    'D01/D02/D04/D05': 'Local engineering fixture only; all real model parent gates unawarded',
    'E01/E02/E05/E06/E07': 'Bounded auth/outbound/budget tests only; no stronger isolation or full-parent upgrade'}
write(R / 'docs/PHASE3B_ACCEPTANCE_MAP.json', am)
t['parent_acceptance'] = am['parents']
write(R / 'docs/PHASE3B_TEST_RESULTS.json', t)

s = read(D / 'baseline/PROJECT_STATE.json')
s['implementation_status'] = 'PHASE3B_LOCAL_STARTUP_GATES_VERIFIED_WAITING_LOCAL_CREDENTIAL'
s['authorized_phase'] = '3B_EXISTING_CUMULATIVE_USD_0_60_WITH_UNBLOCK_ADDENDUM'
s['next_action'] = 'User runs the tested local terminal launcher once and enters the approved key with echo disabled; continue frozen P3B01-06 under the same ledger. No Phase4/publish/push.'
s['missing_or_unknown'] = [
    'Only startup blocker: approved env:DSH_SCIENCE_DEEPSEEK_API_KEY is not configured. Local auth, capacity bound and real installed provider-to-local-HTTP ledger binding passed. Official model and Reviewer workflows NOT_RUN.',
    'Official first tool loop may start once local credential is provided and the same remaining budget can fit USD0.316972800; actual official mapping/usage/quality remain unverified until then.',
    *s['missing_or_unknown'][2:]]
b = s['phase3b']
b.update(closed_at=closed['at'], product=product, model=t['model'], blockers=['CREDENTIAL_NOT_CONFIGURED'],
         model_budget=mb, public_api=t['public_api_budget'], test_plugins_uninstalled=False,
         installed_inactive=True, local_startup_engineering='PASS', credential_ready=False,
         addendum='PHASE3B_UNBLOCK_ADDENDUM.md', addendum_sha256=proof['addendum_sha256'])
b.setdefault('continuations', []).append(continuation)
s['phase3'].update(current_build=gate['version'],
    technical_readiness_scope='Phase3B budget already authorized; local admission/transport verified, only local test key absent. Phase4 not authorized.',
    test_plugins_uninstalled=False)
write(R / 'PROJECT_STATE.json', s)

p3 = read(D / 'baseline/docs/PHASE3_TEST_RESULTS.json')
p3['PHASE3B_AUTHORIZATION_GATE'] = 'USD0.60 already approved; only local credential missing after verified capacity and local native binding'
p3['phase3b_unblock_continuation'] = continuation
p3['PHASE3A_CURRENT_BUILD'] = t['PHASE3A_CURRENT_BUILD']
write(R / 'docs/PHASE3_TEST_RESULTS.json', p3)
ul = read(R / 'docs/UPSTREAM_LOCK.json')
if not (D / 'baseline/docs/UPSTREAM_LOCK.json').exists(): shutil.copyfile(R / 'docs/UPSTREAM_LOCK.json', D / 'baseline/docs/UPSTREAM_LOCK.json')
ul['phase3b']['continuation_verification'] = {'version': inspection['cli_version'], 'commit': inspection['source_commit'],
    'cli_sha256': inspection['cli_sha256'], 'source_dirty': False, 'evidence': rel(D / 'final-inspection.json'),
    'instances_stopped': True, 'production_changed': False, 'model_access': 'DISABLED'}
write(R / 'docs/UPSTREAM_LOCK.json', ul)

def markdown(name, text): (R / name).write_text(text)
markdown('docs/PHASE3B_PREFLIGHT.md', f'''# Phase 3B 启动核对：仅待本地密钥

更新：{now}。原 USD0.60 累计授权、USD0.48 正常计划门、原任务集和次数上限继续有效，没有重开预算。原授权、方案、计划和补充指令的 SHA-256 见 [容量依据](../{rel(D / 'capacity-proof.json')})；原始核对保存在 [历史快照](../{rel(D / 'baseline/docs/PHASE3B_PREFLIGHT.md')})。

| 启动条件 | 当前结果 | 证据与边界 |
|---|---|---|
| 原正式授权及既有账本 | PASS | 原 grant SHA `{ledger['grant_sha256']}`；没有重建或重置 |
| 唯一官方路径 | 文档核对 PASS | deepseek / deepseek-flash → DeepSeek-V4.1-Flash；`https://api.deepseek.com/anthropic/v1/messages`；native Messages；thinking disabled；无 beta |
| 凭证引用与无回显启动器 | 实现/合成测试 PASS | `env:DSH_SCIENCE_DEEPSEEK_API_KEY`；仅认证组件解析；实际 PTY 关闭 ECHO，无控制终端则拒绝 |
| 真实凭证就绪 | NO | 唯一启动阻断；没有搜索其他密钥或读取生产 auth |
| 完整输入费用上界 | PASS，保守容量推导 | 官方 1M 取 C=1,048,576；输入输出共用容量仍分别高估，不相减 |
| 全部计费输出上界 | PASS，协议依据 | native `max_tokens=2000`，thinking disabled；拒绝图像、服务工具、beta 和未批准模式 |
| 安装后真实 provider→本地 HTTP→持久账本 | PASS | {len(transport['results'])}项；实际最终序列化、预留、单次许可、零发送拒绝与崩溃保留预留 |
| 同一路径→官方 DeepSeek | NOT_RUN | 没有真实 key；首次官方调用不要求先有官方调用证明 |

[官方价格/映射/容量](https://api-docs.deepseek.com/quick_start/pricing/) 与 [官方 Messages 兼容说明](https://api-docs.deepseek.com/guides/anthropic_api/) 已重新读取并保存 HTML 哈希。按峰时、缓存未命中输入 USD0.30/M、输出 USD1.20/M：

`reserve = 1,048,576 × 0.30 / 1,000,000 + 2,000 × 1.20 / 1,000,000 = USD0.316972800`。

这是公开容量/计费协议支持的保守推导，并非精确 token 计数、供应商报价或账户硬限额。原 12,000 输入数字保留为规划估计；不使用通用 tokenizer、字符比例或单次 usage 降低预留。原账本 grant 不改写；认证启动时追加容量激活记录。正常准入要求 S+U+R+本次预留 ≤0.48，且累计始终 ≤0.60。真实终态 usage 结算并释放多余预留；取消、断流、崩溃或缺 usage 保留全额未知预留。一次未知 USD0.316972800 即可能使后续请求无法准入，不保证六类测试都能完成。

本地接收端只替代远端服务，合成 token 不代表官方认证。实际宿主及其固定 native DeepSeek adapter、序列化、Unix IPC、预算门均运行。每笔请求绑定 endpoint/model/mode/body SHA/output/owner，消费许可和持久化先于发送；篡改、复用、预算不足和账本写入错误收到零次请求。SDK 重试关闭；Reviewer 共用同一账本；未注册摘要/标题/压缩路径拒绝。官方模式固定 HTTPS 并保留证书校验，不接受本地目标覆盖。

无密钥/无网络的准备检查已通过。用户执行下列唯一 live 命令后，启动器在真实本地终端隐藏输入，复核价格/映射，按原冻结任务自动继续；无需重新批准每个步骤：

```sh
/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live
```

密钥只进入专用认证进程的内存管道，DSH/worker/kernel/browser 使用显式环境白名单。退出时停止宿主与认证服务、恢复隔离 profile 的 scripted 默认并保留账本。不承诺抵御同 UID 或管理员恶意篡改；计算仍为 SYNTHETIC_DEV_ONLY。
''')

markdown('docs/PHASE3B_SUMMARY.md', f'''# Phase 3B 继续执行结果：离线启动阻断已解除，仅待本地凭证

**PHASE3B_STATUS: BLOCKED；PHASE3_OVERALL: PARTIAL。** 本轮已完成凭证 resolver、安全启动入口、费用容量上界与安装后真实 provider 出站绑定。唯一剩余启动条件是用户在本地终端输入测试 key。未发出任何官方模型请求，不能宣称 P3B-01—06 或完整科研能力通过。

当前包 [0.3.1-phase3b.9](../{product['file']})，SHA-256 `{product['sha256']}`。{inspection['package_members_match_source']}个发行成员与源码、实际安装文件一致；仅因实际代码修复重新打包，历史 .2—.8 包保留。仍锁定 DSH `0.1.7-rc.2` / `477b4f420553e8a52c2fbccc464d7561b239c443`，生产 DSH 未修改。

| 要求字段 | 实际结果 |
|---|---|
| CREDENTIAL_REF | env:DSH_SCIENCE_DEEPSEEK_API_KEY |
| CREDENTIAL_READY | NO；没有输出值、长度、前后缀或指纹 |
| INPUT_BOUND_METHOD | 已证实官方容量上界的保守推导；不是精确计数 |
| NEXT_REQUEST_RESERVATION_USD | 0.316972800 |
| TRANSPORT_LEDGER_LOCAL | PASS，安装后真实宿主/native provider→实际本地 HTTP，{len(transport['results'])}项通过 |
| OFFICIAL_TRANSPORT_LEDGER | NOT_RUN |
| MODEL_REQUESTS | 0 次官方请求 |
| BUDGET：累计估计 / 未结 / 在途 / 总上限 | USD0 / 0 / 0 / 0.60；正常计划上限仍0.48 |
| MODEL_LIVE_TEST / LLM_REVIEWER_LIVE | NOT_RUN / NOT_RUN |
| P3B-01—06 | 全部 NOT_RUN；20个预定语义观察未运行，质量指标不可计算 |
| ONLY_USER_ACTION_REMAINING | 执行下方一个本地命令并隐藏输入 key |
| NEXT_PHASE_AUTHORIZED | NO |

输入 C=1,048,576、输出 O=2,000，按原模型峰时/缓存未命中单价 0.30/1.20 USD每百万 token 预留。文档、推导、版本和限制见 [启动核对](PHASE3B_PREFLIGHT.md)。原授权、冻结计划及 grant 哈希均保持；不自动换模型或代理，不重置预算。容量激活为后续启动时追加元数据；当前原正式账本没有请求。若发生未知计费请求，保留预留后可能不足以继续，届时停止新调用。

实际新增实现及验证：

- 仅官方认证组件解析明确 env 引用；真实 PTY 无回显、恢复终端、失败拒绝与无 TTY 拒绝共4项通过。合成 key 经匿名管道传入认证进程；DSH、工具、内核和浏览器不接收它。官方401/403关闭认证路径，不换 key。
- 固定上游 native DeepSeek adapter 产生最终请求，持久账本绑定其实际 body/路由/模式/输出/调用归属；消费单次许可后才发送。无授权、预算不足、SQLite写入错误、请求篡改及许可盗用/复用均先拒绝；正常请求实际接收字节与预留摘要一致。429/503/401/403无 SDK 隐式重试。
- 作者、独立上下文只读 Reviewer、修订共用同一预算；Reviewer 本地测试实际读取代码、回执、表格和复跑信息。另做独立认证进程 SIGKILL 测试，重开原 fixture 账本仍保留 USD0.316972800 未结预留并拒绝下次发送。全部明确标记 LOCAL_HTTP_FIXTURE，不是 DeepSeek 语义验证。
- 最终 .9 构建重新完成8组已有能力回归、研究协议与运行时边界、真实 Python/R 合成计算、Chrome 图表/报告展示、卸载和重装。浏览器回放前后均为280运行、56研究记录、50公共 API 尝试、0模型预留，未触发额外执行或请求。
- 本地启动器复用原生 DSH 循环，保留 P3B-01—06 的自然语言任务、测试次数和评估侧答案隔离。该编排代码已准备；没有把未运行的官方流程、中文模型报告或模型修订写成成功。

原34项仍为11 PASS、B02历史 LIVE_PASS、22 NOT_RUN；新增局部工程证据未提升父项。科学公共 API 原累计50尝试、5,079,964字节、4次全文，额度没有重开。原34项定义、Phase0—2证据、schema2与ADR-020保持不变；Phase3A实时来源证据沿用历史，不声称本轮重新实测。

开发失败及修复完整保留：Cordis依赖/重试参数、宿主 system 路径被外发门拒绝、测试驱动错误分类、安装路径 symlink 入口、隔离 profile 默认模型残留、错误 Python 解释器，均有后续实际复测。系统SQLite3.43.2辅助归档只读错误也保留，项目锁定Python完成完整性检查和备份；此前缺原始轨迹的SQLite历史根因仍 UNKNOWN。见 [逐项结果](PHASE3B_TEST_RESULTS.json)、[失败记录](../audit/phase3b/FAILURES_AND_RETESTS.md) 和 [证据清单](../audit/phase3b/EVIDENCE_MANIFEST.json)。原本轮开始前状态见 [历史总结](../{rel(D / 'baseline/docs/PHASE3B_SUMMARY.md')})。

测试实例、认证 socket、内核连接和端口均已停止/关闭。独立 profile 保留已验证的 .9 安装供本地启动，默认模型访问关闭。没有读取真实科研数据或生产凭证，没有发布、push 或进入 Phase4。SYNTHETIC_DEV_ONLY、已审 recipe、有界参数、同 UID 强隔离/OOM/跨平台等原限制不变。

请仅在自己的本地终端执行这一条命令，密钥不要发送到对话：

```sh
/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live
```
''')

old3 = (D / 'baseline/docs/PHASE3_SUMMARY.md').read_text()
markdown('docs/PHASE3_SUMMARY.md', f'''# Phase 3 当前增量状态

2026-09-27：Phase3A历史限定范围PASS保留；Phase3B离线启动工程通过，仅缺本地测试密钥；Phase3B仍BLOCKED，整体PARTIAL。当前构建 `{gate['version']}` 已完成必要离线/真实内核/浏览器/安装回放回归，官方模型请求0、费用估计/未结/在途均0，累计预算仍USD0.60。详情见 [Phase3B当前总结](PHASE3B_SUMMARY.md)。MODEL_LIVE_TEST: NOT_RUN；LLM_REVIEWER_LIVE: NOT_RUN；NEXT_PHASE_AUTHORIZED: NO。

以下为原完成记录，原有“凭证引用缺失/费用上界未知”属于补充指令前状态，当前由上述明确引用、容量上界及本地传输实测更新；历史证据不作覆盖。

''' + old3)

fp = A / 'FAILURES_AND_RETESTS.md'
if not (D / 'baseline/audit/phase3b/FAILURES_AND_RETESTS.md').exists(): shutil.copyfile(fp, D / 'baseline/audit/phase3b/FAILURES_AND_RETESTS.md')
original = (D / 'baseline/audit/phase3b/FAILURES_AND_RETESTS.md').read_text()
fp.write_text(original + '\n\n## 2026-09-27 启动解除续轮\n\n' +
    '所有失败执行保留，最终 .9 实测通过；无官方模型尝试。无TTY exit1是预期安全拒绝。原SQLite根因保持UNKNOWN。\n\n' +
    '\n'.join(f"- `{x['path']}`：exit {x['exit_code']}；原始日志 `{x['log']}`。" for x in failed) +
    f"\n- 首次启动异常：`{rel(D / 'initial-failure.txt')}`。\n- 系统SQLite辅助读取失败：`{rel(D / 'archive-system-sqlite-failure.json')}`；锁定科学Python备份/完整性复测通过。\n\n修复与逐次复测见 `docs/PHASE3B_TEST_RESULTS.json` 的 UNBLOCK-DEV-HISTORY；本地负例拒绝记录不可当作官方失败或成功。\n")

print('PASS incremental reports/state written; original six model classes NOT_RUN and 34 parent results retained')
