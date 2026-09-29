"""Summarize completed evidence without rewriting earlier phases or unrun model results."""
import collections,datetime,hashlib,json,pathlib
from record import ROOT as R,AREA as A
def read(p):return json.loads((R/p).read_text())
def save(p,x):(R/p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def relative(p):return str(p.relative_to(R))
def latest(pattern):
 p=sorted(R.glob(pattern))[-1];x=json.loads(p.read_text())
 if 'exit_code' in x:assert x['exit_code']==0,(p,x['exit_code'])
 elif 'status' in x:assert x['status']=='PASS',(p,x['status'])
 return relative(p)
now=datetime.datetime.now(datetime.timezone.utc).isoformat();package=read('audit/phase3/latest-package.json');version=read('packages/dsh-lab-science/package.json')['version'];assert version=='0.3.0-phase3.13'
inspection=read('audit/phase3/final-inspection.json');assert inspection['status']=='PASS' and inspection['package']==package
budget=read('audit/phase3/delivery/public-api-budget.json');export=read('audit/phase3/delivery/export-index.json');assert export['status']=='PASS'
plan=read('docs/PHASE3_TEST_PLAN.json');baseline=read('audit/phase3/baseline/PROJECT_STATE.json');state=read('PROJECT_STATE.json')
for key in ['phase0','phase1','phase2']:assert state[key]==baseline[key],key
chosen={
 'final_host_suite':latest('audit/phase3/logs/*-final13-host-tests.json'),
 'regression':latest('audit/phase3/logs/*-final13-regression.json'),
 'offline':latest('audit/phase3/offline/*-results.json'),
 'http_and_semantic_boundaries':latest('audit/phase3/offline/*-boundaries.json'),
 'installed_quota':latest('audit/phase3/logs/*-final13-installed-evidence-quota.json'),
 'native_protocol':latest('audit/phase3/protocol/*.json'),
 'example_A':read('audit/phase3/delivery/example-A-records.json')['result_source'],
 'example_B':read('audit/phase3/delivery/example-B-records.json')['result_source'],
 'browser_initial':latest('audit/phase3/browser/*-initial/result.json'),
 'browser_replay':latest('audit/phase3/browser/*-replay/result.json'),
 'contracts':'audit/phase3/contracts-privacy-current.json',
 'model_gate':'audit/phase3/runtime-boundaries.json',
 'offline_model_gate':'audit/phase3/offline-model-gates.json',
 'disposal':'audit/phase3/lifecycle-disable.json',
 'reinstalled':'audit/phase3/lifecycle-reinstalled.json',
 'different_cwd':'audit/phase3/portability-final13-unrelated.json',
 'sqlite':'audit/phase3/sqlite/conclusion.json',
 'final_inspection':'audit/phase3/final-inspection.json'}
for key,path in chosen.items():
 x=read(path)
 if key!='sqlite' and 'status' in x:assert x['status']=='PASS',(key,path)
notes=[
 ('final_host_suite regression contracts different_cwd disposal reinstalled final_inspection','固定CLI与原生包；仓库外安装、开发/无关CWD；11项历史PASS的当前构建范围重新回归。'),
 ('sqlite offline final_inspection','真实磁盘事务/4×25写入/冲突/崩溃/恢复/完整性和外键通过；原辅助错误根因UNKNOWN，系统只读WAL条件仍为已知限制，不能称历史错误修复。'),
 ('contracts model_gate','doctor分别报告公共匿名访问、合成计算、模型预算0、凭证未读、强隔离/OOM未验证；调用doctor不启动检索/安装。'),
 ('offline http_and_semantic_boundaries','精确origin/path/参数、DNS公网IP/TLS和逐跳重定向验证；原假IP真实拒绝，测试transport不进入发行配置。'),
 ('offline http_and_semantic_boundaries example_A','持久账本、429/503/Retry-After、分页、取消、实际子进程deadline回收、流式解压大小；离线边界为受限fixture，真实API额度独立列示。'),
 ('offline','三个来源族七种操作离线成功/空值/漂移/无摘要/许可/权限/解析；401/403和网络错误不记空成功。'),
 ('example_A example_B','PubMed真实search与fetch，实际translation/ID/版本/摘要有限片段；B当前缓存命中如实标CACHE_REPLAY，早期B的真实fetch保留。'),
 ('example_A offline','PMC5210571经当前ID converter和/api/oai/v1/mh/逐篇CC-BY-4.0许可检查，再pmc全文；4次全文尝试针对同一方法论文，不是4项独立研究；不取PDF/原图/补充。'),
 ('example_A','UniProt真实TP53检索及P04637精确entry；reviewed/注释ECO/9606/entry、sequence、release版本按返回值保存，缓存和live区分。'),
 ('offline example_A','自编人/鼠、别名/isoform、多候选及同accession版本冲突负例；缺taxon/未选版本不选第一条，错误BRCA1对P04637返回NOT_FOUND。'),
 ('offline example_A example_B','固定SourceVersion快照、规范化locator/字节hash/parser/前后文；跨项目/越界/篡改拒绝；metadata-only不能支持机制。'),
 ('offline example_A','明确PMID/PMCID/DOI关系归组；题名相似不合并；撤稿/更正/UNKNOWN和来源更新保留，旧版本不覆盖。'),
 ('offline browser_replay reinstalled','项目/权限缓存键、TTL/刷新版本；离线历史回放前后API、研究记录、运行数完全相同；只能重放已合法保留的规范化内容。'),
 ('offline installed_quota example_A example_B','主张/假说有revision、支持/反驳/背景/局限关系；无证假说需待验证问题；verified始终false，失败候选不覆盖。'),
 ('http_and_semantic_boundaries example_B','10个冻结自编语义挑战只验证不误授语义PASS；真实表差值/单位/分母、物种和覆盖冲突有命名检查，普通论文因果/条件/方向保持NEEDS_REVIEW。'),
 ('offline installed_quota example_A example_B','五个明确scripted模板、依赖/停止/两轮有理由修订；20次API、30来源版本、20证据片段本地门；片段配额修复原失败保留；固定recipe及有界参数。'),
 ('http_and_semantic_boundaries example_A example_B','实际宿主llm服务的独立只读Reviewer adapter，提供原始片段及合成代码/receipt/table/reproduction；五种响应只是协议fixture，LLM_REVIEWER_LIVE NOT_RUN。'),
 ('native_protocol','锁定宿主实际DeepSeek Messages adapter，fetch double仅替代网络；SSE碎片/ID/参数/工具结果/多轮/重复/截断/错误/取消。冻结计划的候选OpenAI格式经源码纠正为原生Messages，见ADR-027。'),
 ('offline native_protocol model_gate offline_model_gate contracts browser_initial','产品模型发送前硬关闭，预算0；并发/重试/未知终态费用预留离线验证；注入/XXE/解压/活性富文本及canary边界；未来live还需授权绑定/token预检。'),
 ('example_A browser_initial','已安装包真实三来源→明确human实体→来源/证据/候选主张→中文模板简报；语义未评估、非新机制发现。'),
 ('example_B regression browser_initial','已安装包真实Python和R各新执行及干净复跑，100/70/−30 synthetic_units、每组n6；公共知识与合成数值分区，错误机制及错误单位负例被标冲突。'),
 ('browser_initial browser_replay disposal reinstalled different_cwd final_inspection','实际隔离Chrome；关闭公共权限并换CWD重启后只读回放；原生卸载/恢复事实不变；最终进程/内核/socket/连接文件清理、包/源码/历史/隐私有界检查。')]
checks=[]
for frozen,(keys,note) in zip(plan['checks'],notes):
 checks.append({**frozen,'result':'PASS','coverage_note':note,'evidence':[chosen[k] for k in keys.split()],'tested_product_version':version,'package_sha256':package['sha256'],'limit':'Engineering assertions only; no external model or general scientific semantic validation.'})
parents=dict(state['phase2']['original_parent_results']);parents['B02']='LIVE_PASS';assert len(parents)==34
parent_rows=[]
for ident,result in parents.items():
 coverage=[c['id'] for c in checks if ident in c['parent_checks']]
 parent_rows.append({'id':ident,'result':result,'historical_phase2_result':state['phase2']['original_parent_results'][ident],'current_subtest_coverage':coverage,'scope':'Current build regression of previous full criterion' if result=='PASS' else 'Bounded real smoke for all three first-release connector families; fixtures separately recorded' if ident=='B02' else 'Partial engineering coverage only; original complete parent criterion has not been awarded PASS'})
commands=[];failed=[]
for p in sorted((R/'audit/phase3/logs').glob('*.json')):
 x=json.loads(p.read_text());row={'metadata':relative(p),**x};commands.append(row)
 if x.get('exit_code') not in (None,0,-15,143):failed.append(row)
save('audit/phase3/COMMAND_INDEX.json',{'commands':commands,'failed_commands':failed,'expected_host_termination_codes':[-15,143],'note':'No earlier command result overwritten; failures include helper/fixture/setup/product regressions; see FAILURES_AND_RETESTS.md'})
unresolved=[
 'MODEL_LIVE_TEST and LLM_REVIEWER_LIVE NOT_RUN; approved runtime budget0. Real autonomous planning, semantic accuracy and DeepSeek-only end-to-end not established.',
 'Before any authorized live model window, bind approved grant hash, credential reference, per-request token preflight and persistent budget ledger to every native request. Offline components and hard disabled gate are implemented; live gate remains closed.',
 'Original transient SQLite helper command/stderr/time unavailable in bounded history; root cause UNKNOWN. System3.43.2 readonly WAL/no-sidecar condition reproduced, not asserted identical to historical failure.',
 'Only TP53/BRCA1/MAPK1 catalog and human/mouse first-release scope; actual live example TP53/human. Current PMC route supports selected licensed text, not all publisher/fulltext paths. NCBI contact registration needed before distribution.',
 'No general scientific/clinical semantic validation, domain methods packages, independent expert gold standard, or D06 same-model comparison. DOI/hash is not evidential support.',
 'SYNTHETIC_DEV_ONLY and reviewed fixed recipes only; real/patient/private data, arbitrary generated code, same-UID hostile-code security, remote/multiuser execution unsupported.',
 'Hard memory enforcement NOT_ENFORCED and OOM NOT_RUN; C05 and full E06 remain incomplete. Remote recovery part of C07 not implemented.',
 'Production0.1.1-rc.2 compatibility, other DSH/Node/OS versions, package equivalence to npm releases, independent new-user F01 evaluation and upgrades NOT_RUN.',
 'UI is a minimal report preview, folded structured history and real plot view; not a finished scientific workbench. Model review, narrative quality and task autonomy not measured.',
 'Claude Science restricted internals/licensing and complete installed plugin inventory remain UNKNOWN outside Phase0 bounded review; no proprietary third-party implementation copied.']
results={'schema_version':'3.0','created_at':now,'phase':'3A_ENGINEERING_PLUS_3B_OFFLINE','PHASE3A_STATUS':'PASS','PHASE3A_SCOPE':'PUBLIC_KNOWLEDGE + SYNTHETIC_COMPUTE','PHASE3B_STATUS':'NOT_RUN','PHASE3B_AUTHORIZATION_GATE':'BLOCKED_PENDING_APPROVAL','PHASE3_OVERALL':'PARTIAL','MODEL_LIVE_TEST':'NOT_RUN','LLM_REVIEWER_LIVE':'NOT_RUN','RUNTIME_MODEL_COST_USD':0,'NEXT_PHASE_AUTHORIZED':'NO','product':{**package,'version':version},'plan':'docs/PHASE3_TEST_PLAN.json','plan_changes':['docs/ADR-027-PHASE3-BOUNDARIES.md','audit/phase3/DNS_PLAN_ADDENDUM.json'],'category_count_policy':'22 required engineering categories passed; not the number of individual test cases. 6 live model categories remain NOT_RUN. Counts never conceal missing languages/reproduction/live checks.','checks':checks,'model_checks':plan['model_checks'],'selected_evidence':chosen,'current_regression_parents':[k for k,v in parents.items() if v=='PASS'],'parent_acceptance':parent_rows,'parent_counts':dict(collections.Counter(parents.values())),'numeric_tolerance':plan['numeric_tolerance'],'public_api_budget':budget,'test_modes':{'real':['fixed native DSH installed tarball','Python and R persistent kernels','SQLite disk transactions','public PubMed/PMC/UniProt APIs where cache_hit=false','isolated browser'], 'doubles':['scripted author/provider/reviewer responses','offline HTTP and DeepSeek wire fetch','bounded fault fixtures'], 'not_run':['external DeepSeek','LLM scientific reviewer','private data','OOM','remote compute','cross-platform']},'history':'audit/phase3/COMMAND_INDEX.json','failures_explained':'audit/phase3/FAILURES_AND_RETESTS.md','limitations':unresolved,'closedown':'audit/phase3/final-inspection.json'}
save('docs/PHASE3_TEST_RESULTS.json',results)
state.update(implementation_status='PHASE3A_COMPLETE_PHASE3B_NOT_RUN',completed_subphases=['3A'],next_action='STOPPED. User may review the model/provider/endpoint/data/budget proposal once; no external model, Phase4, publish or push authorized.',environment_verification_scope='BOUNDED_PARTIAL: Phase3 installed host + public knowledge + synthetic Python/R; production only selected non-secret metadata',missing_or_unknown=unresolved,MODEL_LIVE_TEST='NOT_RUN',LLM_REVIEWER_LIVE='NOT_RUN',NEXT_PHASE_AUTHORIZED=False)
state['phase3']={'phase3a_status':'PASS','phase3a_scope':'PUBLIC_KNOWLEDGE + SYNTHETIC_COMPUTE','phase3b_status':'NOT_RUN','phase3_overall':'PARTIAL','completed_at':now,'authorization':'PHASE3_AUTHORIZATION.md','upstream_commit':'477b4f420553e8a52c2fbccc464d7561b239c443','host_version':'0.1.7-rc.2','plugin_version':version,'package':package['file'],'package_sha256':package['sha256'],'summary':'docs/PHASE3_SUMMARY.md','test_results':'docs/PHASE3_TEST_RESULTS.json','evidence_manifest':'audit/phase3/EVIDENCE_MANIFEST.json','passed_engineering_categories':[x['id'] for x in checks],'model_categories':{x['id']:'NOT_RUN' for x in plan['model_checks']},'original_parent_results':parents,'parent_counts':dict(collections.Counter(parents.values())),'public_api':budget,'sqlite_original_root_cause':'UNKNOWN','sqlite_product_persistence':'PASS fixed disk matrix; auxiliary condition retained','MODEL_LIVE_TEST':'NOT_RUN','LLM_REVIEWER_LIVE':'NOT_RUN','model_budget':0,'model_budget_proposal':'docs/PHASE3_MODEL_BUDGET_PROPOSAL.md','proposed_budget_usd':0.60,'compute_policy':'SYNTHETIC_DEV_ONLY','production_dsh_changed':False,'private_data_used':False,'arbitrary_generated_code_enabled':False,'test_instances_stopped':True,'test_plugins_uninstalled':True,'NEXT_PHASE_TECHNICALLY_READY':False,'technical_readiness_scope':'3A delivered;3B live gate needs separate approval and request/credential/token/budget preflight binding; Phase4 not cleared','NEXT_PHASE_AUTHORIZED':False}
save('PROJECT_STATE.json',state)
lock=read('docs/UPSTREAM_LOCK.json');lock['phase3']={'status':'PASS_ENGINEERING_ONLY','scope':'PUBLIC_KNOWLEDGE + SYNTHETIC_COMPUTE; MODEL_LIVE_TEST NOT_RUN','actual_cli':str(A/'host/.packages/d5208b8b70885425/lib/bin.js'),'cli_sha256':inspection['cli_sha256'],'version':inspection['cli_version'],'commit':inspection['source_commit'],'dsh_home':str(A/'dsh-home'),'ports':[18991,18992],'compatibility_exemptions_used':False,'root_manifest_retained':True,'final_inspection':'audit/phase3/final-inspection.json','instances_stopped':True};save('docs/UPSTREAM_LOCK.json',lock)
fail_text='''# Phase 3 原始失败与复试

所有原始失败包、时间目录、stderr/退出码保留；当前通过只对应最终包，不追写早期状态。完整命令与失败索引见 [COMMAND_INDEX.json](COMMAND_INDEX.json)。

| 现象 | 定位/修正与复试 | 限制 |
|---|---|---|
| SQ-02/SQ-03 系统SQLite只读辅助检查失败 | 固定诊断：系统3.43.2只读WAL且无sidecar失败；产品3.53.4、真实磁盘矩阵/完整性/外键/应用登记链通过 | 原历史命令/stderr/时点缺失，原根因UNKNOWN；不是“历史问题已修复” |
| 准备阶段helper调用hashlib.file_digest及synthetic.csv路径错误 | 使用现有解释器兼容hash实现，核对实际examples/data.csv | setup-failures及prepare-host原日志保留 |
| 原生安装找不到pnpm | 显式复制已审11.7.0工具到专用area/bin；原生安装成功 | 未修改全局PATH/安装，不运行未知lifecycle脚本 |
| 原生研究工具缺output schema/render、缺execute | 按锁定宿主契约补全，并实际dispatcher复试 | .1/.2原失败保留，不能用静态工具数替代 |
| 真实源请求DNS解析到198.18/15被拒绝 | 不放宽私网规则；固定Google HTTPS DNS仅解析批准域、TLS与公网IP验证，DNS也计总预算 | DNS_PLAN_ADDENDUM保留；没有访问任意域 |
| UniProt精确条目超过50k JSON节点 | 保留字节证据；节点上限改200k，深度32和5MiB均保持；真实查询复试 | 原LIMIT_REACHED回执保留 |
| 协议fixture误把锁定adapter的max-tokens写为length | 按真实native接口纠正fixture断言；截断仍不当完整Reviewer结果 | 不改变宿主，不冒充live协议验证 |
| 语义fixture漏SearchRun.test_mode、首次回归早于ready | 修复自编fixture字段和显式ready等待，重新运行 | 未删用例或放宽产品权限 |
| .11声明20证据片段但第21项仍被接收 | 新独立测试在旧安装包真实复现；.12起同SQLite事务任务配额、幂等、不改失败revision；当前安装包复试通过 | 新fixture初版漏entryType也保留；旧事实不追写 |
| .12 doctor仍报告.11 | 当前.13修正VERSION，构建增加manifest/doctor一致性门；当前构建全回归通过 | .12原失败未覆盖；其runner旧final11标签另有final12-run-binding解释 |

后续的所有未授权模型测试仍NOT_RUN，不将拒绝调用本身解释为模型能力PASS。以上范围外未知项见最终总结。
'''
(R/'audit/phase3/FAILURES_AND_RETESTS.md').write_text(fail_text)
summary=f'''# Phase 3 交付总结

STATUS: PARTIAL — Phase 3A 已完成；Phase 3B 实时模型未授权、未运行。完成日期：{now}。

| 字段 | 实际状态 |
|---|---|
| PHASE | 3 — 公共检索、证据链、研究路由与审查 |
| PHASE3A_STATUS | PASS |
| PHASE3A_SCOPE | PUBLIC_KNOWLEDGE + SYNTHETIC_COMPUTE |
| PHASE3B_STATUS / PHASE3_OVERALL | NOT_RUN（授权门BLOCKED） / PARTIAL |
| UPSTREAM | 0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443 |
| 实际运行入口 | `{A}/host/.packages/d5208b8b70885425/lib/bin.js` |
| 源码与包 | 自主原生插件 {version}；原生安装，不绕过兼容检查 |
| MODEL_LIVE_TEST / LLM_REVIEWER_LIVE | NOT_RUN / NOT_RUN |
| COMPUTE_POLICY | SYNTHETIC_DEV_ONLY；真实Python/R、审核recipe和有界参数 |
| PUBLIC_KNOWLEDGE_USED | YES；公开TP53/human、UniProt方法论文PMC5210571/PubMed27899622 |
| PRIVATE_OR_PATIENT_DATA_USED | NO |
| ARBITRARY_GENERATED_CODE_ENABLED | NO |
| PRODUCTION_DSH_CHANGED | NO；仅有限非敏感元数据前后检查，不宣称全盘审计 |
| RUNTIME_MODEL_COST | USD 0 |
| NEXT_PHASE_AUTHORIZED | NO |

安装包：[dsh-lab-science {version}](../{package['file']})，SHA-256 `{package['sha256']}`。当前可复核源码在 [packages/dsh-lab-science](../packages/dsh-lab-science/README.md)；包不含scripted provider、浏览器/用户配置、公共原文、凭证、node_modules或测试审计。

## 实现与真实验证

新增9个工具，与原13个共同由宿主注册/调度/持久化。共用受控HTTP层实现PubMed、PMC、UniProt；查询回执、来源版本、实体消歧、证据定位、主张修订、确定性检查、只读历史与中文模板报告实际贯通。计划为明确scripted模板，Reviewer复用宿主llm服务的独立只读上下文；没有另建Agent主循环。

PUBMED_LIVE: LIVE_PASS。实际检索`TP53[Title] AND humans[MeSH Terms]`、size3及命中文献XML，保存querytranslation/ID/日期/版本/摘要片段；缺撤稿关系保持UNKNOWN。

PMC_LIVE: LIVE_PASS。当前官方OAI入口 `https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/`，先`pmc_fm`取得PMC5210571的CC-BY-4.0许可，再`pmc`取得结构化文本。实际记录article_version1、OAI datestamp2017-01-05；关联PMID27899622/DOI10.1093/nar/gkw1099。“UniProt: the universal protein knowledgebase”是公共方法来源，不被包装为TP53机制实验。未下载PDF、图片或补充附件，未使用迁移前FTP路径。

UNIPROT_LIVE: LIVE_PASS。真实TP53检索、P04637条目、taxon9606、gene/alias/protein/isoform/注释ECO及可得版本。多物种/多候选/同accession版本冲突由自编负例验证为AMBIGUOUS；不默选第一条。来源链接、官方许可与字段边界见[运行契约](PHASE3_RUNTIME_AND_CONTRACTS.md)。

PUBLIC_API_REQUESTS_AND_BYTES: **{budget['attempts']}次尝试，{budget['known_http_sent']}次确认发送，{budget['send_state_unknown']}次发送状态未知；{budget['decompressed_bytes_accounted']:,}字节（{budget['decompressed_bytes_accounted']/1048576:.3f} MiB）；{budget['fulltext_attempts']}次全文尝试**。其中DNS HTTPS也入账；一次本机假IP解析在源连接前被拒绝。4次全文均为同一公开方法论文的历次验证，不代表4篇独立证据。全部小于200次/60MiB/5篇上限，模型调用0；依赖与官方文档读取单独记录。详见[账本](../audit/phase3/delivery/public-api-budget.json)和[逐次记录](../audit/phase3/delivery/public-http-attempts.json)。

EVIDENCE_PROVENANCE: ResearchTask→SearchRun→SourceRecord/SourceVersion→EvidenceSpan→ClaimRevision→ReviewRecord→ReportVersion；增量schema3.0和真正外键，旧schema2.0、ADR-020及旧字节保留。快照按许可留存规范化内容、locator/hash/parser/覆盖与上下文；原响应hash不冒充保留完整原文。相同PMID/PMCID/DOI归同一论文；刷新不改旧报告，跨项目/篡改拒绝，当前片段配额在SQLite事务内强制20项。

REVIEW_IMPLEMENTATION / SEMANTIC_SUPPORT_EVALUATION: 引用完整性、结构数字、语义支持分别记录。真实合成表的差值/单位/n、物种与metadata机制误用有确定性冲突检查。10个自编挑战和5类Reviewer响应只测工程协议；普通文献因果/条件/方向不靠DOI或关键词授予支持。**真实主张保持NOT_ASSESSED/NEEDS_REVIEW、verified=false**。输入manifest包含原始片段；计算审查还包含实际代码、receipt、表和复跑记录。访问日志不证明模型理解。

## 两个实际安装后的示例与测试

- [示例A：三来源中文简报](../audit/phase3/delivery/example-A.md) · [结构化与查询定位](../audit/phase3/delivery/example-A-records.json)。已安装工具取得真实来源并保存实体、主张、候选关系和未评估边界。
- [示例B：公共文献与合成计算分区](../audit/phase3/delivery/example-B.md) · [结构化记录](../audit/phase3/delivery/example-B-records.json)。当前构建真实Python、R各执行及干净复跑；两组均值100/70、差−30 synthetic_units、每组n6，容差atol1e-10/rtol1e-8。错误机制/+30 mg/dL/分母20负例有明确冲突，修订和失败都保留。
- [Python实际图](../audit/phase3/delivery/compute/python/first/plot.png) · [R实际图](../audit/phase3/delivery/compute/r/first/plot.png) · [输入/代码/环境/receipt/复跑索引](../audit/phase3/delivery/export-index.json)。输入输出均为微型合成数据，不是机制验证。
- [真实浏览器初次验证](../{chosen['browser_initial']}) · [重启且关闭公共访问后的回放](../{chosen['browser_replay']})。实际Chrome看到原生工具卡、报告预览、折叠结构化历史和两种语言的真实PNG；回放前后API、运行和研究记录计数相同，外部请求和page error均0。界面是最小工程视图，不是完整工作台。

TESTED: [22类工程结果、6类待授权模型测试及原34项映射](PHASE3_TEST_RESULTS.json)。当前包的固定宿主安装、双CWD、11个历史已通过父项均重新回归。真实组件为宿主、SQLite、Python/R、公共API与浏览器；scripted provider和离线协议fetch不是模型实测。原始失败、修复、复试见[失败记录](../audit/phase3/FAILURES_AND_RETESTS.md)。

PARENT_ACCEPTANCE_UPDATES: 原34项定义和Phase0—2历史原样保留。当前**11 PASS + B02 LIVE_PASS + 22 NOT_RUN**；B02仅对应首版三来源有界smoke的完整原定义。D01一般语义支持、D05真实Reviewer、F03 DeepSeek-only及其他父项没有因局部通过而升级。

SQLITE_FOLLOWUP: 产品真实磁盘持久化矩阵、并发/事务/冲突/故障恢复/完整性/外键通过；系统SQLite3.43.2在只读WAL且无sidecar时失败的条件被重现。原历史辅助命令、stderr和时点未在有界历史中找到，**原根因UNKNOWN，未宣称已修复**。见[结论与诊断](../audit/phase3/sqlite/conclusion.json)。

## 交付位置、停止状态及未解决项

源码与[运行契约](PHASE3_RUNTIME_AND_CONTRACTS.md)、[ADR-027](ADR-027-PHASE3-BOUNDARIES.md)、[范围](PHASE3_SCOPE.md)、[冻结测试计划](PHASE3_TEST_PLAN.md)、[测试代码](../tests/phase3/offline.py)、[运行脚本](../scripts/phase3/host.py)、[依赖锁及许可盘点](../audit/phase3/dependencies/license-inventory.json)、[上游锁](UPSTREAM_LOCK.json)、[schema3.0](../schemas/science-research-v3.schema.json)、[原schema2.0](../schemas/science-execution-v2.schema.json)、[证据清单](../audit/phase3/EVIDENCE_MANIFEST.json)均已交付。Python/R沿用已核实193包锁和只读Phase2 prefix；本阶段没有重装/修改全局科学环境。Phase2第二prefix重建是保留的历史PASS，不冒充本阶段新重建。

[最终检查](../audit/phase3/final-inspection.json)：测试宿主/broker/归属明确内核均停止，端口18991/18992关闭，连接文件0、私有socket移除；原生移除产品和测试driver，base/web profile保留；项目事实和成果保留。Phase0—2受保护历史文件及原验收定义hash未改变。隐私检查限本阶段输出、明确canary与selected生产元数据，不宣称任意秘密扫描或强沙盒保证。

UNRESOLVED:
'''+''.join('- '+x+'\n' for x in unresolved)+'''
NEXT_ACTION: 用户一次性审阅 [Phase3B模型/外发数据/预算方案](PHASE3_MODEL_BUDGET_PROPOSAL.md) 后决定是否授权；当前拟申请USD0.60、80请求上限，批准额仍0。官方定价依据与逐任务token/重试/Reviewer分配在方案中。本次不请求即时确认、不启动该方案。

NEXT_PHASE_TECHNICALLY_READY: NO（3A工程已交付，但3B实时授权与最终请求预算绑定尚需独立落实；整个Phase3尚未过关，Phase4未获准）。

NEXT_PHASE_AUTHORIZED: NO。测试实例已停；未publish、未push、未进入Phase4。
'''
(R/'docs/PHASE3_SUMMARY.md').write_text(summary)
def append(path,heading,text):
 p=R/path;s=p.read_text();assert heading not in s,'refuse duplicate final append';p.write_text(s+'\n'+heading+'\n\n'+text+'\n')
append('docs/DECISION_LOG.md','## 2026-09-27 Phase 3A 完成追加',f'''Phase 3A 按明确授权完成，3B只含适配/离线测试/预算方案；原Phase0—2时点结论保留。

| ID | 决定 | 依据与边界 |
|---|---|---|
| ADR-027 | 公开知识权限、合成计算与模型预算分离；IMPLEMENTED | [ADR-027](ADR-027-PHASE3-BOUNDARIES.md)；匿名三来源受控HTTP、增量研究schema3.0；原请求级schema2.0不回退 |
| ADR-028 | 真实数据API实测，模型发送前硬关闭；VERIFIED_SCOPE | {budget['attempts']}尝试/{budget['decompressed_bytes_accounted']}字节/{budget['fulltext_attempts']}次全文；固定DoH也计入；两例及native/browser真实，scripted不是模型 |
| ADR-029 | 片段预算由服务事务执行、版本报告一致性进构建门；FIXED_AND_RETESTED | 旧.11接收第21片段，.12 doctor旧版本均真实失败；最终{version}通过，旧包/日志保留 |
| ADR-030 | SQLite原辅助根因UNKNOWN继续携带；LIMITATION | 产品真实磁盘矩阵通过；系统只读WAL条件复现不能替代缺失历史stderr |
| ADR-031 | 3A PASS、整体PARTIAL；停止测试资源 | [结果](PHASE3_TEST_RESULTS.json)、[总结](PHASE3_SUMMARY.md)；11 PASS+B02 LIVE_PASS，其余22父项未授通过。模型预算0、下一阶段未授权、不发布/push |''')
append('docs/IMPLEMENTATION_BACKLOG.md','## 2026-09-27 Phase 3A 完成与 Phase 3B 待授权',f'''P3-01首版PubMed/PMC/UniProt受控查询、版本/许可/定位/消歧和真实smoke完成；P3-02证据/主张/修订、确定性规则、可调用只读Reviewer adapter及两例报告工程完成；P3-03原生DeepSeek Messages离线协议、预算组件和六类待授权测试代码完成。最终包{version}，22工程类别PASS；整体Phase3 PARTIAL。

仍未完成：真实DeepSeek自主研究和独立上下文科学Reviewer；获得明确批准后才绑定授权hash/凭证引用/token预检/持久预算到每次请求并运行冻结3B测试。预算方案USD0.60只是提议，已批准USD0。

SQLite原历史根因UNKNOWN；普通科学语义、独立用户F01、D06对照、硬内存/OOM、远程任务、任意代码/真实数据/强隔离、其他OS/版本均保留未完成。本阶段现已停止，Phase4与发布/push没有授权。详见[总结](PHASE3_SUMMARY.md)和[原34项当前映射](PHASE3_TEST_RESULTS.json)。''')
append('docs/COMPATIBILITY.md',f'## Phase 3A 当前构建：{version}',f'''| 对象 | 实际结果 | 边界 |
|---|---|---|
| 固定DSH0.1.7-rc.2/477b4f4 + Node26.5.0/macOS arm64 | PASS | 仓库外原生安装、保留根manifest、不同CWD、22工具、事件/浏览器/卸载重装；上游未改 |
| Python/R与schema2.0 | PASS当前回归 | 真双语言持久/复跑；193包旧prefix只读沿用；本轮没有再次第二prefix重建 |
| PubMed/PMC/UniProt | LIVE_PASS限定范围 | 精确端点/许可/额度；PMC当前OAI合法文本；原文覆盖与语义分别标记 |
| 新研究schema3.0 | PASS增量迁移 | 旧执行记录不改写；新外键、版本、定位、任务配额，旧无task片段保留 |
| DeepSeek原生Messages与Reviewer | OFFLINE_PROTOCOL_PASS / LIVE NOT_RUN | 实际host adapter+网络double，产品外部模型硬关闭；不是实时DeepSeek完整验证 |
| SQLite辅助历史错误 | UNKNOWN | 系统3.43.2只读WAL/no-sidecar失败仍保留，产品3.53.4真实持久化通过 |
| 生产0.1.1、其他平台/版本、强隔离、真实数据、OOM、远程 | NOT_RUN或NOT_SUPPORTED | 未升级生产，不外推范围 |

当前[总结](PHASE3_SUMMARY.md)、[结果](PHASE3_TEST_RESULTS.json)和[原始失败](../audit/phase3/FAILURES_AND_RETESTS.md)。Phase0—2章节均为历史，不以旧“未授权”描述否定后续明确授权。''')
p=R/'README.md';old=p.read_text();intro=f'''# dsh-lab-science

当前 **Phase 3A PASS — PUBLIC_KNOWLEDGE + SYNTHETIC_COMPUTE**；Phase 3B实时模型未运行，**Phase 3整体PARTIAL**。原生DSH插件现有真实PubMed/PMC/UniProt查询、版本证据链、主张/确定性核查、受控Python/R合成计算、只读历史和最小界面。scripted provider只验证工程，不代表DeepSeek科研能力或Claude Science对标已通过。

- [Phase 3总结](docs/PHASE3_SUMMARY.md) · [22+6测试与原34项映射](docs/PHASE3_TEST_RESULTS.json) · [证据清单](audit/phase3/EVIDENCE_MANIFEST.json)
- [可安装包 {version}]({package['file']}) · [源码](packages/dsh-lab-science/README.md) · [端点/许可/契约](docs/PHASE3_RUNTIME_AND_CONTRACTS.md)
- [中文示例A](audit/phase3/delivery/example-A.md) · [中文示例B](audit/phase3/delivery/example-B.md) · [实际图表/receipt/复跑](audit/phase3/delivery/export-index.json)
- [Phase3B预算方案，尚未批准](docs/PHASE3_MODEL_BUDGET_PROPOSAL.md) · [兼容矩阵](docs/COMPATIBILITY.md)

上游仍锁定0.1.7-rc.2/477b4f420553e8a52c2fbccc464d7561b239c443；生产0.1.1未改。原34项当前11 PASS、B02 LIVE_PASS、22 NOT_RUN，局部不升级整个父项。SQLite原辅助根因UNKNOWN。外部模型预算0，MODEL_LIVE_TEST与LLM_REVIEWER_LIVE均NOT_RUN；测试实例已停止，NEXT_PHASE_AUTHORIZED: NO。未发布、未push。

## Phase 2 历史交付

''';p.write_text(intro+old.removeprefix('# dsh-lab-science\n\n'))
print('PASS generated final evidence-backed summary/results/state; previous phase objects unchanged')
