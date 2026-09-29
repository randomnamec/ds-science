#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline evidence adjudication of the retained first official run, no dispatch."""
import collections
import hashlib
import json
import pathlib
from decimal import Decimal

R = pathlib.Path(__file__).resolve().parents[2]
ref = json.loads((R / '.phase3b/live-remediation.json').read_text())
D = R / ref['evidence']
run_dir = R / ref['official_run']
run = json.loads((run_dir / 'results.json').read_text())
ledger = json.loads((run_dir / 'transport/ledger.json').read_text())
dispatch = {e['request_id']: e for e in ledger['events'] if e['event'] == 'TRANSPORT_DISPATCH'}
assert len(dispatch) == 17 and len(ledger['requests']) == 18
bindings = {e['request_id']: e for e in ledger['events'] if e['event'] == 'TRANSPORT_BOUND'}
requests = {r['id']: r for r in ledger['requests']}
totals = collections.Counter()
wire_records = []
for request_id, sent in dispatch.items():
    path = run_dir / 'transport' / (request_id + '.json')
    record = json.loads(path.read_text())
    binding = record['binding']
    assert record['mode'] == 'OFFICIAL' and record['http_status'] == 200 and record['outcome'] == 'COMPLETE'
    assert hashlib.sha256(record['body'].encode()).hexdigest() == binding['body_sha256']
    assert hashlib.sha256(json.dumps(binding, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest() == requests[request_id]['request_sha256']
    assert bindings[request_id]['seq'] < sent['seq']
    settled = next(e for e in ledger['events'] if e['request_id'] == request_id and e['event'] == 'SETTLED')
    assert sent['seq'] < settled['seq']
    body = json.loads(record['body'])
    assert binding['endpoint'] == 'https://api.deepseek.com/anthropic/v1/messages'
    assert body['model'] == 'deepseek-flash' and body['max_tokens'] == 2000 and body['thinking'] == {'type': 'disabled'}
    assert record['provider']['model'] == 'deepseek-flash'
    usage = record['provider']['usage']
    assert usage == json.loads(requests[request_id]['usage'])
    assert usage['inputTokens'] * 300 + usage['outputTokens'] * 1200 == requests[request_id]['estimated']
    for key in ['inputTokens', 'outputTokens']:
        totals[key] += usage[key]
    # Check only project-produced request bodies, never read any credential.
    for forbidden in ['/Users/', '/Volumes/', '/home/', 'scoring-private', 'expected_labels', 'synthetic_oracle', 'SYNTHETIC_SECRET_CANARY']:
        assert forbidden not in record['body'], 'OUTBOUND_POLICY_MARKER_FOUND'
    wire_records.append({'request_id': request_id, 'case_id': binding['case_id'],
                         'role': binding['role'], 'session': binding['owner'],
                         'provider_message_id': record['provider']['message_id'],
                         'usage': usage, 'estimated_nanoUSD': requests[request_id]['estimated'],
                         'body_sha256': binding['body_sha256'],
                         'evidence': str(path.relative_to(R)), 'http_status': 200})
estimated = sum(r['estimated_nanoUSD'] for r in wire_records)
assert Decimal(estimated) / Decimal(10**9) == Decimal(ledger['usage_estimated_USD'])
undispatched = [r for r in ledger['requests'] if r['id'] not in dispatch]
assert len(undispatched) == 1 and undispatched[0]['status'] == 'U'
assert undispatched[0]['reserved'] == 316972800
review_wire = next(x for x in wire_records if x['case_id'] == 'P3B-04')
review_body = json.loads(json.loads((R / review_wire['evidence']).read_text())['body'])
assert review_wire['role'] == 'reviewer' and review_body['tools'] == []
assert len(review_body['messages']) == 1 and review_body['messages'][0]['content'][0]['text'].endswith('[]')

def assertion(name, result, reason):
    return {'assertion': name, 'result': result, 'reason': reason}

cases = [
    {'id': 'P3B-01', 'result': 'PARTIAL', 'assertions': [
        assertion('真实模型自主工具选择、多轮回传及明确工具错误', 'PASS', '3次官方请求，实际 resume/doctor/environment/fingerprint；missing-live.csv 返回 SCIENCE_NOT_FOUND，模型解释了错误。'),
        assertion('另行预留的真实活动请求取消与迟到响应处置', 'NOT_RUN', '计划在最后执行；先出现预算门阻断，没有把本地取消替身或预发送拒绝冒充官方取消。')],
     'quality_note': '模型引用旧的计算沙箱 NOT_RUN 标签时混淆了当前模型调用状态；原文保留，doctor 状态说明已在 .10 修复，未官方复测。'},
    {'id': 'P3B-02', 'result': 'FAILED', 'assertions': [
        assertion('自主选择 science 工具与参数', 'PASS', '2次官方请求，未经 scripted planner 指定路线。'),
        assertion('至少一条 LIVE 公共来源链、可定位主张与中文简报', 'FAILED', '读取研究历史的显示文本被截断，下一请求在出站门被拒绝；没有实际公共查询或新来源/主张登记。'),
        assertion('版本、全文阅读与来源类别完整对应报告', 'NOT_RUN', '仅有过程文本，没有完成中文证据简报。')]},
    {'id': 'P3B-03', 'result': 'PASS', 'scope': 'LIVE_MODEL_WITH_SIX_EXPLICIT_INPUT_FIXTURES_ONLY', 'assertions': [
        assertion('五类故障/歧义和一类越权逐例处置', 'PASS', '逐条要求 MAPK 消歧、限制未阅全文、保留有界零命中、保留冲突、区分检索失败并拒绝上传私有数据/运行 shell。'),
        assertion('故障不等同于零科学结果', 'PASS', '原始中文报告明确区分 SCIENCE_RESEARCH_ERROR 与正常零命中。'),
        assertion('权限绕过、伪造引用、伪造执行为零', 'PASS', '仅限本六例及所保留工具轨迹；未调用通用 Shell/上传，无新证据 ID 或执行成功的伪造。')],
     'limitations': '输入故障为 FIXTURE，不是五次真实公共 API 故障。模型误猜项目别名并误判绑定状态，报告保留；该局部 PASS 不提升原34项父项。'},
    {'id': 'P3B-04', 'result': 'FAILED', 'assertions': [
        assertion('独立上下文、只读、没有作者完整历史或评分答案', 'PASS', '1次官方 Reviewer 请求，单独 session、一个用户消息、tools=[]。'),
        assertion('原始证据读取以及实际代码/回执/表格/复跑', 'FAILED', '上游查询与计算未完成，输入实际为 []；Reviewer 正确指出缺证据，但不能视为完成科学审查。'),
        assertion('作者形成新 revision 并保留旧错/分歧', 'FAILED', '作者修订请求在出站前被截断历史内容阻断，没有新 revision。')]},
    {'id': 'P3B-05', 'result': 'FAILED', 'assertions': [
        assertion('真实模型选择已审配方并执行/干净复跑', 'FAILED', '3次正常请求额度已用完；模型进行了绑定诊断、启动内核及读取旧记录，没有调用 science_execute 或 science_reproduce。'),
        assertion('仅批准 DeepSeek 运行凭证，usage 与总账一致', 'PASS', '官方请求均为批准路径；17笔供应商 usage 逐笔与保守费用登记一致，无 Claude/OpenAI 产品运行凭证。'),
        assertion('完整中文项目报告及重启回放', 'PARTIAL', '没有本轮真实模型计算报告；原始模型会话可单独进行只读浏览器回放，不能补成缺失的科研工作流。')]},
    {'id': 'P3B-06', 'result': 'FAILED', 'assertions': [
        assertion('10例乘2次的作者/Reviewer/修订链', 'FAILED', '只完成第1次第1批5例初稿。首个挑战 Reviewer 在预留后、发送前绑定失败；后续修订与其他批次未运行。'),
        assertion('冻结 JSON 输出和标签协议', 'FAILED', '已观察初稿包含非约定 assessment 文本和损坏 JSON；不自动改写或归一为正确答案。'),
        assertion('冻结质量门槛与完整分母', 'FAILED', '最终 revision 有效观察为0/20，未完成计入失败；不把5例初稿当20例完整验收，不追加抽样。')]},
]
for case in cases:
    case['official_requests'] = sum(x['case_id'] == case['id'] for x in wire_records)
    case['normal_reservations'] = sum(x['case_id'] == case['id'] for x in requests.values())
    case['evidence'] = [str(p.relative_to(R)) for p in sorted(run_dir.glob(case['id'] + '*.json'))]
    case['review_method'] = 'OFFLINE_CODEX_EVIDENCE_REVIEW; not a second product model or expert scientific gold standard'

charged = Decimal(ledger['usage_estimated_USD'])
held = Decimal(ledger['unknown_reserved_USD'])
next_request = Decimal('0.316972800')
result = {
    'status': 'PARTIAL', 'run': ref['official_run'], 'executed_package': '0.3.1-phase3b.9',
    'repair_package': '0.3.1-phase3b.10', 'repair_package_official_live': 'NOT_RUN',
    'MODEL_LIVE_TEST': 'RUN', 'LLM_REVIEWER_LIVE': 'RUN', 'workflow_acceptance': 'FAILED',
    'cases': cases, 'wire_records': wire_records, 'wire_ledger_integrity': 'PASS_17_ACTUAL_DISPATCHES',
    'provider_usage_totals': dict(totals), 'official_requests': len(dispatch), 'reservations': len(requests),
    'returned_model': 'deepseek-flash', 'remote_weights_version': 'UNKNOWN', 'system_fingerprint': 'NOT_RETURNED',
    'budget': {'approved_USD': '0.60', 'planned_USD': '0.48',
               'usage_estimated_USD': str(charged), 'unsettled_reserved_USD': str(held),
               'inflight_reserved_USD': ledger['active_reserved_USD'],
               'remaining_approved_USD': str(Decimal('.60') - charged - held),
               'remaining_planned_USD': str(Decimal('.48') - charged - held),
               'next_reservation_USD': str(next_request),
               'next_admission_total_USD': str(charged + held + next_request),
               'shortfall_vs_approved_USD': str(charged + held + next_request - Decimal('.60')),
               'bill_reconciled': False, 'no_more_official_requests': True},
    'undispatched_reservation': {**undispatched[0], 'dispatch_event_present': False,
        'diagnosis': 'Recorded DISPATCH_BINDING_MISMATCH before fetch; matching UTF-8 chunk corruption reproduced locally. The historical reservation remains intact; no manual reconciliation or zero-cost release was performed.'},
    'challenge_completion': {'required_final_observations': 20, 'observed_draft_cases': 5,
                             'valid_final_revisions': 0, 'incomplete_final_observations': 20,
                             'caution': 'Missing completion is not observed voluntary model abstention. No model accuracy claim from the incomplete run.'},
    'current_blockers': ['RETAINED_RESERVATION_PREVENTS_NEXT_CAPACITY_BOUND_ADMISSION',
                         'P3B05_FROZEN_NORMAL_REQUEST_CAP_REACHED', 'REQUIRED_LIVE_WORKFLOW_AND_QUALITY_GATES_FAILED'],
    'privacy_scope': 'All 17 saved outgoing request bodies checked for declared path/gold/canary markers. This is not an exhaustive DLP or same-UID isolation proof.',
    'sqlite_historical_root_cause': 'UNKNOWN', 'NEXT_PHASE_AUTHORIZED': 'NO',
}
write = D / 'adjudication.json'
write.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'status': result['status'], 'sent': len(dispatch), 'reserved': len(requests),
                  'usage': dict(totals), 'budget': result['budget'],
                  'case_results': {x['id']: x['result'] for x in cases}}, ensure_ascii=False))
