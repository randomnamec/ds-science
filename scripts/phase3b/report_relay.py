#!/usr/bin/env python3
"""Append the relay continuation and verify shutdown without modifying budgets."""
import datetime,hashlib,json,pathlib,shutil,socket,sqlite3,tarfile
import psutil
from record import ROOT as R,AREA as A
def read(rel):return json.loads((R/rel).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(rel,x):(R/rel).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
ref=read('.phase3b/live-remediation.json');D=pathlib.Path(ref['relay_continuation']);F=pathlib.Path(ref['evidence']);G=pathlib.Path(ref['reviewer_guard'])
assert not (R/D/'result.json').exists(),'PRESERVE_PREVIOUS_RESULT'
paths={
 'claim_only':'audit/phase3b/continuations/20260927T124908Z-recovery/rehearsal-1790519712740/results.json',
 'empty_review':'audit/phase3b/continuations/20260927T124908Z-recovery/rehearsal-1790519741563/results.json',
 'failed_review':'audit/phase3b/continuations/20260927T124908Z-recovery/rehearsal-1790519876235/results.json',
 'positive':'audit/phase3b/continuations/20260927T124908Z-recovery/rehearsal-1790519928903/results.json',
 'response_replay':str(D/'response-replay-1790520044225.json'),
 'reviewer_integrity':str(D/'reviewer-integrity/result.json')}
boundary=list((R/D).glob('transport-boundaries-*/result.json'));assert len(boundary)==1
paths['byte_boundaries']=str(boundary[0].relative_to(R))
assert all(read(p)['status']=='PASS' for p in paths.values())
assert read(paths['claim_only'])['missing_evidence_guard']['local_receiver_requests']==0
assert read(paths['empty_review'])['review_completion_guard']['revision_requests']==0
assert read(paths['failed_review'])['review_completion_guard']['unknown_retained']
assert len(read(paths['positive'])['workflow']['rows'])==18
assert len(read(str(pathlib.Path(paths['positive']).parent/'receiver.json')))==24
assert len(read(paths['response_replay'])['rows'])==17
assert len(read(paths['reviewer_integrity'])['rows'])==7
L=read('.phase3b/layout.json')
def snapshot(path):
 db=sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True)
 assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
 return db
db=snapshot(L['model_ledger']);old=snapshot(R/F/'snapshots/model-budget.sqlite')
for table in ['meta','requests','events']:assert db.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall()==old.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall()
assert db.execute('SELECT status,count(*) FROM requests GROUP BY status').fetchall()==[('S',17),('U',1)]
db.close();old.close()
db=snapshot(L['public_ledger']);old=snapshot(R/F/'snapshots/public-budget.sqlite')
assert db.execute('SELECT * FROM attempts ORDER BY rowid').fetchall()==old.execute('SELECT * FROM attempts ORDER BY rowid').fetchall()
assert db.execute('SELECT count(*) FROM attempts').fetchone()[0]==50
db.close();old.close()
for name in ['model.sock','broker.sock']:assert not (A/name).exists()
for port in L['ports']:
 with socket.socket() as sock:sock.settimeout(.2);assert sock.connect_ex(('127.0.0.1',port))!=0
processes=read(pathlib.Path(L['area'])/'processes.json');stopped=[]
for name in ['host_pid','broker_pid']:
 assert not psutil.pid_exists(processes[name]);stopped.append({'kind':name,'pid':processes[name],'stopped':True})
kernel_count=0
for p in (A/'dsh-home/science-execution/kernels').glob('*/identity.json'):
 x=json.loads(p.read_text());kernel_count+=1
 try:assert psutil.Process(x['pid']).create_time()!=x['create_time']
 except psutil.NoSuchProcess:pass
assert not list((A/'dsh-home/science-execution/kernels').glob('*/connection-*.json'))
patch={x.get('id'):x for x in json.loads((A/'dsh-home/profiles/science/cordis.patch.yml').read_text())}
assert patch['agent-default-model']['config']['provider']=='phase3-scripted'
assert patch['llm-deepseek']['disabled'] and patch['llm-deepseek-account']['disabled']
product=read('audit/phase3b/latest-package.json');assert sha(R/product['file'])==product['sha256'];members=0
with tarfile.open(R/product['file']) as tf:
 for m in tf:
  assert m.isfile() and m.name.startswith('package/');rel=m.name[len('package/'):];raw=tf.extractfile(m).read()
  assert raw==(R/'packages/dsh-lab-science'/rel).read_bytes()==(A/'dsh-home/profiles/science/node_modules/dsh-lab-science'/rel).read_bytes();members+=1
assert members==72
authority=A/'dsh-home/science-execution/authority';db=snapshot(authority/'facts.sqlite')
counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ['facts','runs','research_records']}
snap=R/D/'snapshots';snap.mkdir();copy=sqlite3.connect(snap/'authority.sqlite');db.backup(copy);copy.close();db.close();(snap/'authority.sqlite').chmod(0o600)
objects=[];unchanged=0
for subdir in ['objects','sealed']:
 for p in (authority/subdir).rglob('*'):
  assert not p.is_symlink()
  if not p.is_file():continue
  rel=p.relative_to(authority);base=next((R/q/'snapshots'/rel for q in [G,F] if (R/q/'snapshots'/rel).exists()),None)
  if base:assert sha(p)==sha(base);unchanged+=1
  else:
   target=snap/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target);objects.append({'path':str(rel),'sha256':sha(target),'bytes':target.stat().st_size})
write(D/'snapshots/object-delta.json',{'bases':[str(G/'snapshots'),str(F/'snapshots')],'new_objects':objects,'unchanged_base_objects':unchanged})
at=datetime.datetime.now(datetime.timezone.utc).isoformat()
closed={**read(G/'closedown.json'),'at':at,'processes':stopped,'authority_counts':counts,'kernel_identities_checked':kernel_count,'artifact_snapshot':str(D/'snapshots/authority.sqlite'),'artifact_object_delta':str(D/'snapshots/object-delta.json'),'current_check_scope':'This continuation: model/public ledger unchanged;72 archive/source/install members;owned processes,sockets,ports,kernels and model-disable configuration verified'}
write(D/'closedown.json',closed)
delta={'id':'P3B-GPT-RELAY-CLOSEOUT','at':at,'status':'PASS_LOCAL_ENGINEERING_ONLY','mode':'OFFLINE_ENGINEERING_AND_RECONCILIATION_PROPOSAL','evidence':str(D),'tests':paths,'request18_finding':'PRE_DISPATCH_NON_SEND_ESTABLISHED_WITH_STATED_CLIENT_ASSUMPTIONS','reconciliation':str(D/'request18-reconciliation.json'),'request_plan':str(D/'request-plan.json'),'release_applied':False,'case_slots_changed':False,'official_requests_added':0,'public_api_increment':0,'official_ledger_unchanged':True,'plugin_repacked':False,'product_version':'0.3.1-phase3b.10','CURRENT_BUILD_OFFICIAL_RETEST':'NOT_RUN','PHASE3B_STATUS':'PARTIAL','PHASE3_OVERALL':'PARTIAL','NEXT_PHASE_AUTHORIZED':'NO',
 'limits':['All new responses are local fixtures or memory-only historical replay, not new DeepSeek capability evidence.','P3B02 fixture does not complete a real-source chain; P3B04 revision text is not proof of a model-chosen ClaimRevision.','Original scientific quality failures,20 final-observation denominator,34 parent statuses and SQLite UNKNOWN remain.','No vendor bill or packet capture; request18 finding is conditional client-side evidence. No automatic release or count refund.']}
write(D/'result.json',delta)
gate=read('.phase3b/unblock-ready.json');gate.update(workflow_rehearsal=paths['positive'],workflow_rehearsal_sha256=sha(R/paths['positive']),reviewer_claim_only_negative=paths['claim_only'],reviewer_empty_output_negative=paths['empty_review'],reviewer_failure_negative=paths['failed_review'])
gate['entrypoint_hashes']={rel:sha(R/rel) for rel in gate['entrypoint_hashes']};write('.phase3b/unblock-ready.json',gate)
t=read('docs/PHASE3B_TEST_RESULTS.json');prior=read(D/'baseline/docs/PHASE3B_TEST_RESULTS.json')
assert [(x['id'],x['result'],x['actual_requests']) for x in t['model_checks']]==[(x['id'],x['result'],x['actual_requests']) for x in prior['model_checks']]
t['updated_at']=at;t['continuations'].append(delta);t['closedown']={**closed,'evidence':str(D/'closedown.json')}
t['engineering_checks'].append({'id':delta['id'],'result':'PASS','mode':delta['mode'],'build':'0.3.1-phase3b.10','evidence':[str(D/'result.json'),*paths.values()],'limits':delta['limits']})
t['diagnostic_corrections']=t.get('diagnostic_corrections',[])+[{'at':at,'case_id':'P3B-06','evidence':str(D/'response-attribution.json'),'correction':'Five official requests yielded one first-batch draft covering5 cases, not five independently sampled drafts. Final raw JSON has missing opening quotes in case03/04; native adapter text matches exactly. Label enum was omitted from public prompt, so enum mismatch cannot solely be attributed to the model.','verdict_changed':False}]
write('docs/PHASE3B_TEST_RESULTS.json',t)
s=read('PROJECT_STATE.json');s['phase3b']['continuations'].append(delta)
s['phase3b'].update(closed_at=at,test_instances_stopped=True,model_access_after_test='DISABLED',last_local_repair='REVIEW_EVIDENCE_AND_COMPLETION_GUARDS',last_local_repair_evidence=str(D/'result.json'),request18_technical_finding=delta['request18_finding'],request18_release_applied=False,request_plan=str(D/'request-plan.json'))
s['next_action']='Phase3B stopped after user-authorized GPT relay and offline closeout. Requires explicit user decision on request18 manual reconciliation, bounded extra P3B02/P3B05 repair slots and public output-contract clarification. No new key request or live restart; USD0.60 cumulative unchanged; no Phase4.'
write('PROJECT_STATE.json',s)
a=read('docs/PHASE3B_ACCEPTANCE_MAP.json');a['updated_at']=at;a['continuations'].append(delta);a['partial_only_additional_coverage']['gpt_relay_closeout']=str(D/'result.json');write('docs/PHASE3B_ACCEPTANCE_MAP.json',a)
summary=f'''# 2026-09-27 GPT 交接后的离线收口

**Phase3B / Phase3 仍为 PARTIAL。** 已按用户委托将实际结果发到指定 GPT 对话、读取回复并执行本轮可独立工作。没有新增官方模型或公共科学 API 调用，未追加预算、未发布、未 push、未进入 Phase4。[交接记录](../{D}/gpt-relay.md)。

第18笔已形成 **PRE_DISPATCH_NON_SEND_ESTABLISHED** 的客户端技术结论：原 `.9` 安装记录、预留身份、事件时序和代码调用链表明，绑定校验异常位于唯一带凭证 HTTP 发送入口之前；异常、关闭与恢复分支不重发。该结论以已核验代码/账本未被同UID外部篡改等假设为范围；没有历史抓包或供应商账单，原拒绝日志缺独立请求ID的限制明确保留。**正式账本未改，USD0.316972800 仍保留，未执行释放或返还次数。** [核账附件](../{D}/request18-reconciliation.json)。

本轮实际修复与验证：

- 测试调度器现在拒绝“非空主张包但原始证据为0”的审查；真实宿主负例为0 Reviewer预留/HTTP。另补验空审查输出、Reviewer503后0作者修订，未知fixture费用保留；正常18任务/24次本地HTTP排练通过。
- 已安装worker的空定位、版本摘要不符、不存在主张、陈旧manifest、未知引用、支持声明缺定位六个拒绝，以及原始证据、审查、不可变修订、只读回放正例通过。它们不是DeepSeek语义质量证据。
- 17笔历史原始SSE经固定已安装原生adapter离线回放，文本与持久消息、工具ID均相同；缺结束帧被拒绝。中文、四字节字符、转义、逐字节与固定种子分块保持请求摘要一致；非法UTF8、BOUND后DISPATCH事务写入失败均0新增HTTP。

需更正原归因：P3B06五次请求只形成**一份首批5例初稿**。原始最终输出含case03/04缺引号的JSON错误，非适配器损坏，也未触及max_tokens；但初稿提示没有列出评分器接受的五个标签，所以标签不符不能全部归因模型。原失败、0/20完整最终修订和原始文本保持；格式澄清仅为提案，未启用。[逐笔归因](../{D}/response-attribution.json)、[工程结果](../{D}/result.json)。

原累计官方发送17、预留18；保守费用估计 **USD0.045224100**，未结 **USD0.316972800**，在途0。下一笔准入将达USD0.679169700，仍超过USD0.60。正常请求剩余依次为 **1 / 3 / 1 / 3 / 0 / 14**（合计22）；不能按17次发送把06算成剩15，也不能用80次总门覆盖case上限。

[逐请求复测提案](../{D}/request-plan.json)已把24条fixture映射到角色、样本与重复身份，并明确它不等于24次live授权。一个保留原首批初稿的后续方案为23个正常请求：01取消1、02新任务的来源链5、03不重测、04含实际ClaimRevision的审查修订3、05一次执行复跑回归3、06继续原批次11。其中02拟需额外2槽、05额外3槽；输出契约澄清也需明确决定，均未启用。该方案是有依赖关系的计划，不保证模型在这些次数或USD0.60内完成；继续逐笔保守预留，额度不足即停。现有启动器仍从头运行，不能直接把提案当作resume命令。

剩余事项是指定预留的人工核账、有限修复复测次数和输出格式澄清的明确用户决定，**不是再次输入key即可完成**。官方失败状态不变；原34项仍11 PASS、B02历史LIVE_PASS、22 NOT_RUN，SQLite历史根因UNKNOWN。发行源码没变，继续交付[`.10`安装包](../{product['file']})，SHA256 `{product['sha256']}`；72个源码/包/安装成员一致，未重复打包。[关闭核验](../{D}/closedown.json)确认测试实例与模型访问关闭。

`MODEL_LIVE_TEST: RUN — historical workflow FAILED/PARTIAL`；`LLM_REVIEWER_LIVE: RUN — evidence workflow FAILED`；`CURRENT_BUILD_OFFICIAL_RETEST: NOT_RUN`；`AUTHORITATIVE_BUDGET_CHANGED: NO`；`REQUEST18_RELEASE_APPLIED: NO`；**`NEXT_PHASE_AUTHORIZED: NO`**。

---

以下保留之前的总结和当时操作提示，以本节最新状态为准。

'''
p=R/'docs/PHASE3B_SUMMARY.md';p.write_text(summary+p.read_text())
for rel,text in [
 ('docs/PHASE3_SUMMARY.md','2026-09-27 GPT交接后的免费收口：17笔历史响应回放、审查前置负例及账本发送边界补测通过；第18笔客户端未发送技术取证完成，未释放预留。Phase3保持PARTIAL，具体用户待决见[Phase3B总结](PHASE3B_SUMMARY.md)。'),
 ('docs/PHASE3B_PREFLIGHT.md','2026-09-27 本轮仅离线工程与核账提案；正式预算、请求计数不变。当前启动器不能直接用于未批准的选择性复测，不请求key；先处理指定预留人工核账与冻结规则的具体待决。')]:
 p=R/rel;p.write_text(text+'\n\n'+p.read_text())
for rel,text in [
 ('docs/DECISION_LOG.md','已按用户明确委托代发/读取指定GPT对话。其回复作为技术建议，不替代用户授权。第18笔形成附假设的客户端未发送判定，仅提案不释放；正常次数按预留计数，06余14。补修无原始证据与无有效Review不得发送依赖请求。纠正标签契约不明确的归因，原JSON错误和失败保留。'),
 ('docs/IMPLEMENTATION_BACKLOG.md','免费审查保护、17条SSE回放及发送前失败取证已完成。待用户决定：指定U人工核账、P3B02额外2/P3B05额外3正常槽的有界提案、公开输出格式澄清。之后才可实现并离线验证选择性续测入口。不能直接重跑当前完整启动器；不保证原USD0.60内完成所有质量门。'),
 ('audit/phase3b/FAILURES_AND_RETESTS.md','本轮取证脚本首次误按13:11文件名前缀找宿主记录，实际启动13:12:00；第二次错误假设宿主会输出内部绑定异常，实际为通用TRANSPORT错误。两个失败日志保留，修正为完整时间窗/owner/事件关联后通过。响应回放首次retryableCodes空数组被固定SDK拒绝，改为原配置且maxRetries=0后17条通过；首次结果保留。所有新增故障均是本地诊断脚本问题，官方调用增量0。')]:
 p=R/rel;p.write_text(p.read_text()+'\n\n## Phase3B GPT交接收口（2026-09-27）\n\n'+text+'\n\n证据：'+str(D/'result.json')+'。\n')
print(json.dumps({'status':delta['status'],'official_requests_added':0,'ledger_unchanged':True,'release_applied':False,'archive_source_installed_members':members,'counts':counts,'test_instances_stopped':True,'NEXT_PHASE_AUTHORIZED':'NO'}))
