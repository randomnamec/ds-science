<!-- POST_LIVE_CLOSEOUT_START -->
2026-09-28 当前结论：**Phase3B / Phase3 整体 PARTIAL，已停止模型请求。** `.14` 真实运行新增15次官方发送，检索、可定位证据和初始主张登记成功，但完整科研工作流失败。`.16` 为本轮离线修复候选，真实宿主定向工程测试通过，DeepSeek复测 **NOT_RUN**。下面旧段落是各时点历史，旧启动命令、费用与“待输入key”不再代表当前操作。

详细结果、费用边界与交付版本见[Phase3B最新总结](PHASE3B_SUMMARY.md)。Phase3A原证据保留，不能将定向候选测试扩大成全部历史能力已重测。原34项和所有失败保持。NEXT_PHASE_AUTHORIZED: NO。

以下为历史记录。
<!-- POST_LIVE_CLOSEOUT_END -->

<!-- CURRENT_REPAIR_START -->
当前：0.3.1-phase3b.14，Phase3B PARTIAL。补充授权核账和本地修复已完成；当前构建真实模型测试 RUN_WITH_RETAINED_OUTCOMES。唯一当前启动条件/停止原因：COMPLETE_WORKFLOW_ASSERTIONS_FAILED_NO_RESAMPLING。累计S=0.171392700、U=0.000000000 USD；原记录不返还。完整最新记录见本文末尾。NEXT_PHASE_AUTHORIZED: NO。
<!-- CURRENT_REPAIR_END -->

2026-09-27 GPT交接后的免费收口：17笔历史响应回放、审查前置负例及账本发送边界补测通过；第18笔客户端未发送技术取证完成，未释放预留。Phase3保持PARTIAL，具体用户待决见[Phase3B总结](PHASE3B_SUMMARY.md)。

2026-09-27 免费续行：空原始证据的 Reviewer 请求已由测试调度器前置拒绝，真实安装后的本地负例和正常排练通过。官方累计17次与账本不变，Phase3整体仍PARTIAL；详见[Phase3B总结](PHASE3B_SUMMARY.md)。

2026-09-27 Phase3B 最新收口：真实 DeepSeek 17次官方请求已发生，完整科研工作流 FAILED/PARTIAL；最终 `.10` 修复通过必要本地工程回归，尚未官方复测。Phase3A 历史 PASS 与当前必要工程回归保留，Phase3 整体保持 **PARTIAL**。未结预留使下一请求不可准入，P3B05 冻结正常次数已达上限；不要再要求输入 key。实例和模型访问关闭，NEXT_PHASE_AUTHORIZED: NO。完整证据与逐项结论见 [Phase3B 总结](PHASE3B_SUMMARY.md)。

---

以下为保留的历史记录，其中旧状态与旧操作提示不代表当前状态。以上方最新结论为准。

本轮 Phase3B 更新：用户已隐藏输入，但启动器在官方发送前失败；现已修复并完成完整本地 fixture 排练，待本地重新输入。官方模型请求仍为 0，Phase3 整体仍 PARTIAL。详情见 [Phase3B 总结](PHASE3B_SUMMARY.md)。

# Phase 3 当前增量状态

2026-09-27：Phase3A历史限定范围PASS保留；Phase3B离线启动工程通过，仅缺本地测试密钥；Phase3B仍BLOCKED，整体PARTIAL。当前构建 `0.3.1-phase3b.9` 已完成必要离线/真实内核/浏览器/安装回放回归，官方模型请求0、费用估计/未结/在途均0，累计预算仍USD0.60。详情见 [Phase3B当前总结](PHASE3B_SUMMARY.md)。MODEL_LIVE_TEST: NOT_RUN；LLM_REVIEWER_LIVE: NOT_RUN；NEXT_PHASE_AUTHORIZED: NO。

以下为原完成记录，原有“凭证引用缺失/费用上界未知”属于补充指令前状态，当前由上述明确引用、容量上界及本地传输实测更新；历史证据不作覆盖。

# Phase 3 当前增量状态（2026-09-27 Phase3B）

Phase3B：**BLOCKED**。已批准累计USD0.60，但缺少指定测试凭证引用和完整请求输入token上界，模型请求0。原生包0.3.1-phase3b.2已交付预算/外发组件与必要真实宿主回归，真实模型六项均NOT_RUN。Phase3整体仍**PARTIAL**，不进入Phase4。详见 [Phase3B总结](PHASE3B_SUMMARY.md)、[当前结果](PHASE3B_TEST_RESULTS.json)、[原34项增量映射](PHASE3B_ACCEPTANCE_MAP.json)。

下面保留Phase3A完成时原文，里面的“未批准/预算0”只表示当时状态；本轮授权以Phase3B文件为准，历史LIVE证据不冒充本轮调用。

---

# Phase 3 交付总结

STATUS: PARTIAL — Phase 3A 已完成；Phase 3B 实时模型未授权、未运行。完成日期：2026-09-27T01:01:03.566700+00:00。

| 字段 | 实际状态 |
|---|---|
| PHASE | 3 — 公共检索、证据链、研究路由与审查 |
| PHASE3A_STATUS | PASS |
| PHASE3A_SCOPE | PUBLIC_KNOWLEDGE + SYNTHETIC_COMPUTE |
| PHASE3B_STATUS / PHASE3_OVERALL | NOT_RUN（授权门BLOCKED） / PARTIAL |
| UPSTREAM | 0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443 |
| 实际运行入口 | `/Volumes/d/dsh-science-phase3-vhyxufjp/host/.packages/d5208b8b70885425/lib/bin.js` |
| 源码与包 | 自主原生插件 0.3.0-phase3.13；原生安装，不绕过兼容检查 |
| MODEL_LIVE_TEST / LLM_REVIEWER_LIVE | NOT_RUN / NOT_RUN |
| COMPUTE_POLICY | SYNTHETIC_DEV_ONLY；真实Python/R、审核recipe和有界参数 |
| PUBLIC_KNOWLEDGE_USED | YES；公开TP53/human、UniProt方法论文PMC5210571/PubMed27899622 |
| PRIVATE_OR_PATIENT_DATA_USED | NO |
| ARBITRARY_GENERATED_CODE_ENABLED | NO |
| PRODUCTION_DSH_CHANGED | NO；仅有限非敏感元数据前后检查，不宣称全盘审计 |
| RUNTIME_MODEL_COST | USD 0 |
| NEXT_PHASE_AUTHORIZED | NO |

安装包：[dsh-lab-science 0.3.0-phase3.13](../dist/dsh-lab-science-0.3.0-phase3.13.tgz)，SHA-256 `0dafbb954d84f6486611ac70d32c9baa0a6b89f0133f4fad80c2b6f91a7007e0`。当前可复核源码在 [packages/dsh-lab-science](../packages/dsh-lab-science/README.md)；包不含scripted provider、浏览器/用户配置、公共原文、凭证、node_modules或测试审计。

## 实现与真实验证

新增9个工具，与原13个共同由宿主注册/调度/持久化。共用受控HTTP层实现PubMed、PMC、UniProt；查询回执、来源版本、实体消歧、证据定位、主张修订、确定性检查、只读历史与中文模板报告实际贯通。计划为明确scripted模板，Reviewer复用宿主llm服务的独立只读上下文；没有另建Agent主循环。

PUBMED_LIVE: LIVE_PASS。实际检索`TP53[Title] AND humans[MeSH Terms]`、size3及命中文献XML，保存querytranslation/ID/日期/版本/摘要片段；缺撤稿关系保持UNKNOWN。

PMC_LIVE: LIVE_PASS。当前官方OAI入口 `https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/`，先`pmc_fm`取得PMC5210571的CC-BY-4.0许可，再`pmc`取得结构化文本。实际记录article_version1、OAI datestamp2017-01-05；关联PMID27899622/DOI10.1093/nar/gkw1099。“UniProt: the universal protein knowledgebase”是公共方法来源，不被包装为TP53机制实验。未下载PDF、图片或补充附件，未使用迁移前FTP路径。

UNIPROT_LIVE: LIVE_PASS。真实TP53检索、P04637条目、taxon9606、gene/alias/protein/isoform/注释ECO及可得版本。多物种/多候选/同accession版本冲突由自编负例验证为AMBIGUOUS；不默选第一条。来源链接、官方许可与字段边界见[运行契约](PHASE3_RUNTIME_AND_CONTRACTS.md)。

PUBLIC_API_REQUESTS_AND_BYTES: **50次尝试，49次确认发送，0次发送状态未知；5,079,964字节（4.845 MiB）；4次全文尝试**。其中DNS HTTPS也入账；一次本机假IP解析在源连接前被拒绝。4次全文均为同一公开方法论文的历次验证，不代表4篇独立证据。全部小于200次/60MiB/5篇上限，模型调用0；依赖与官方文档读取单独记录。详见[账本](../audit/phase3/delivery/public-api-budget.json)和[逐次记录](../audit/phase3/delivery/public-http-attempts.json)。

EVIDENCE_PROVENANCE: ResearchTask→SearchRun→SourceRecord/SourceVersion→EvidenceSpan→ClaimRevision→ReviewRecord→ReportVersion；增量schema3.0和真正外键，旧schema2.0、ADR-020及旧字节保留。快照按许可留存规范化内容、locator/hash/parser/覆盖与上下文；原响应hash不冒充保留完整原文。相同PMID/PMCID/DOI归同一论文；刷新不改旧报告，跨项目/篡改拒绝，当前片段配额在SQLite事务内强制20项。

REVIEW_IMPLEMENTATION / SEMANTIC_SUPPORT_EVALUATION: 引用完整性、结构数字、语义支持分别记录。真实合成表的差值/单位/n、物种与metadata机制误用有确定性冲突检查。10个自编挑战和5类Reviewer响应只测工程协议；普通文献因果/条件/方向不靠DOI或关键词授予支持。**真实主张保持NOT_ASSESSED/NEEDS_REVIEW、verified=false**。输入manifest包含原始片段；计算审查还包含实际代码、receipt、表和复跑记录。访问日志不证明模型理解。

## 两个实际安装后的示例与测试

- [示例A：三来源中文简报](../audit/phase3/delivery/example-A.md) · [结构化与查询定位](../audit/phase3/delivery/example-A-records.json)。已安装工具取得真实来源并保存实体、主张、候选关系和未评估边界。
- [示例B：公共文献与合成计算分区](../audit/phase3/delivery/example-B.md) · [结构化记录](../audit/phase3/delivery/example-B-records.json)。当前构建真实Python、R各执行及干净复跑；两组均值100/70、差−30 synthetic_units、每组n6，容差atol1e-10/rtol1e-8。错误机制/+30 mg/dL/分母20负例有明确冲突，修订和失败都保留。
- [Python实际图](../audit/phase3/delivery/compute/python/first/plot.png) · [R实际图](../audit/phase3/delivery/compute/r/first/plot.png) · [输入/代码/环境/receipt/复跑索引](../audit/phase3/delivery/export-index.json)。输入输出均为微型合成数据，不是机制验证。
- [真实浏览器初次验证](../audit/phase3/browser/2026-09-27T00-50-19-864Z-initial/result.json) · [重启且关闭公共访问后的回放](../audit/phase3/browser/2026-09-27T00-54-37-149Z-replay/result.json)。实际Chrome看到原生工具卡、报告预览、折叠结构化历史和两种语言的真实PNG；回放前后API、运行和研究记录计数相同，外部请求和page error均0。界面是最小工程视图，不是完整工作台。

TESTED: [22类工程结果、6类待授权模型测试及原34项映射](PHASE3_TEST_RESULTS.json)。当前包的固定宿主安装、双CWD、11个历史已通过父项均重新回归。真实组件为宿主、SQLite、Python/R、公共API与浏览器；scripted provider和离线协议fetch不是模型实测。原始失败、修复、复试见[失败记录](../audit/phase3/FAILURES_AND_RETESTS.md)。

PARENT_ACCEPTANCE_UPDATES: 原34项定义和Phase0—2历史原样保留。当前**11 PASS + B02 LIVE_PASS + 22 NOT_RUN**；B02仅对应首版三来源有界smoke的完整原定义。D01一般语义支持、D05真实Reviewer、F03 DeepSeek-only及其他父项没有因局部通过而升级。

SQLITE_FOLLOWUP: 产品真实磁盘持久化矩阵、并发/事务/冲突/故障恢复/完整性/外键通过；系统SQLite3.43.2在只读WAL且无sidecar时失败的条件被重现。原历史辅助命令、stderr和时点未在有界历史中找到，**原根因UNKNOWN，未宣称已修复**。见[结论与诊断](../audit/phase3/sqlite/conclusion.json)。

## 交付位置、停止状态及未解决项

源码与[运行契约](PHASE3_RUNTIME_AND_CONTRACTS.md)、[ADR-027](ADR-027-PHASE3-BOUNDARIES.md)、[范围](PHASE3_SCOPE.md)、[冻结测试计划](PHASE3_TEST_PLAN.md)、[测试代码](../tests/phase3/offline.py)、[运行脚本](../scripts/phase3/host.py)、[依赖锁及许可盘点](../audit/phase3/dependencies/license-inventory.json)、[上游锁](UPSTREAM_LOCK.json)、[schema3.0](../schemas/science-research-v3.schema.json)、[原schema2.0](../schemas/science-execution-v2.schema.json)、[证据清单](../audit/phase3/EVIDENCE_MANIFEST.json)均已交付。Python/R沿用已核实193包锁和只读Phase2 prefix；本阶段没有重装/修改全局科学环境。Phase2第二prefix重建是保留的历史PASS，不冒充本阶段新重建。

[最终检查](../audit/phase3/final-inspection.json)：测试宿主/broker/归属明确内核均停止，端口18991/18992关闭，连接文件0、私有socket移除；原生移除产品和测试driver，base/web profile保留；项目事实和成果保留。Phase0—2受保护历史文件及原验收定义hash未改变。隐私检查限本阶段输出、明确canary与selected生产元数据，不宣称任意秘密扫描或强沙盒保证。

UNRESOLVED:
- MODEL_LIVE_TEST and LLM_REVIEWER_LIVE NOT_RUN; approved runtime budget0. Real autonomous planning, semantic accuracy and DeepSeek-only end-to-end not established.
- Before any authorized live model window, bind approved grant hash, credential reference, per-request token preflight and persistent budget ledger to every native request. Offline components and hard disabled gate are implemented; live gate remains closed.
- Original transient SQLite helper command/stderr/time unavailable in bounded history; root cause UNKNOWN. System3.43.2 readonly WAL/no-sidecar condition reproduced, not asserted identical to historical failure.
- Only TP53/BRCA1/MAPK1 catalog and human/mouse first-release scope; actual live example TP53/human. Current PMC route supports selected licensed text, not all publisher/fulltext paths. NCBI contact registration needed before distribution.
- No general scientific/clinical semantic validation, domain methods packages, independent expert gold standard, or D06 same-model comparison. DOI/hash is not evidential support.
- SYNTHETIC_DEV_ONLY and reviewed fixed recipes only; real/patient/private data, arbitrary generated code, same-UID hostile-code security, remote/multiuser execution unsupported.
- Hard memory enforcement NOT_ENFORCED and OOM NOT_RUN; C05 and full E06 remain incomplete. Remote recovery part of C07 not implemented.
- Production0.1.1-rc.2 compatibility, other DSH/Node/OS versions, package equivalence to npm releases, independent new-user F01 evaluation and upgrades NOT_RUN.
- UI is a minimal report preview, folded structured history and real plot view; not a finished scientific workbench. Model review, narrative quality and task autonomy not measured.
- Claude Science restricted internals/licensing and complete installed plugin inventory remain UNKNOWN outside Phase0 bounded review; no proprietary third-party implementation copied.

NEXT_ACTION: 用户一次性审阅 [Phase3B模型/外发数据/预算方案](PHASE3_MODEL_BUDGET_PROPOSAL.md) 后决定是否授权；当前拟申请USD0.60、80请求上限，批准额仍0。官方定价依据与逐任务token/重试/Reviewer分配在方案中。本次不请求即时确认、不启动该方案。

NEXT_PHASE_TECHNICALLY_READY: NO（3A工程已交付，但3B实时授权与最终请求预算绑定尚需独立落实；整个Phase3尚未过关，Phase4未获准）。

NEXT_PHASE_AUTHORIZED: NO。测试实例已停；未publish、未push、未进入Phase4。


## Local terminal invocation 2026-09-27T12:43:22.283923+00:00

Official attempts (cumulative): 0; MODEL_LIVE_TEST: NOT_RUN; LLM_REVIEWER_LIVE: NOT_RUN. Phase 3 remains PARTIAL. S=0.000000000, U=0.000000000, R=0.000000000 USD, cumulative ceiling USD 0.60. Raw failures, revisions and missing assertions: `audit/phase3b/live/20260927T124136.996775Z/results.json`. No complete Phase 3B or parent PASS inferred. Model access closed; test processes stopped. NEXT_PHASE_AUTHORIZED: NO.


## Local terminal invocation 2026-09-27T13:12:48.790486+00:00

Workflow execution: FAILED. Official attempts (cumulative): 17; MODEL_LIVE_TEST: RUN; LLM_REVIEWER_LIVE: RUN. Phase 3 remains PARTIAL. S=0.045224100, U=0.316972800, R=0.000000000 USD, cumulative ceiling USD 0.60. Raw failures, revisions and missing assertions: `audit/phase3b/live/20260927T131149.154019Z/results.json`. No complete Phase 3B or parent PASS inferred. Local key was supplied, then cleared from memory on exit; this does not prove official authentication. Model access closed; test processes stopped. NEXT_PHASE_AUTHORIZED: NO.


## Phase3B 补充授权修复续行（2026-09-27T15:37:37.496456+00:00）

当前产品 0.3.1-phase3b.14；配置 8bbd5b36dd91de74622cc08fdaa08c147561b3a6b2f5038c0f71a91ef059aad2。Phase3B / Phase3：PARTIAL；NEXT_PHASE_AUTHORIZED: NO。

第18笔指定预留经用户明确批准核账释放一次：USD0.316972800。原 UNKNOWN 行、usage=null、18个历史请求槽位及旧事件保留；追加批准、核账和释放事件。未声称供应商账单确认。当前累计官方发送 17；预留记录 18；本轮新增官方发送 0。S=0.045224100，U=0.000000000，R=0.000000000 USD；正常门剩余 0.434775900，下一次完整预留后余量 0.117803100；剩余槽位 62，不保证均可使用。

本次修改：持久账本追加式核账；补充授权的修复调用身份与全局上限；按状态续行和防重发；公开五个assessment枚举及JSON字段；空证据/缺复跑拒绝Reviewer；保留原文JSON指针定位；研究schema3.1可登记有证据的真实审查状态；报告按实际来源显示模型参与，仍不自动verified。原10例×2次和科学阈值未降，原失败不重新评分。

本地工程结果：PASS。真实宿主上的HTTP替身排练、真正Python/R执行/复跑、原始证据、ReviewRecord、新ClaimRevision和中文报告，均按证据范围列在 `audit/phase3b/continuations/20260927T151458Z-repair/local-results.json`。这些不构成官方DeepSeek质量通过。历史官方 P3B02/04/05/06 失败保留；P3B03原六个fixture的限定PASS未重复采样。修复版官方工作流：NOT_RUN；修复版MODEL_LIVE_TEST：NOT_RUN。

当前阻断/待办：LOCAL_CREDENTIAL_REQUIRED_FOR_REPAIRED_RUN。SQLite历史根因UNKNOWN；原34项未升级；不支持真实科研数据、任意生成代码、生产部署、强恶意代码隔离、远程计算或未验证的科学结论。测试模型访问：DISABLED。

本地续行入口（只在实际需要时隐藏输入测试密钥，原账本/已完成状态继续）：`/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live`。


## Phase3B 补充授权修复续行（2026-09-27T15:38:04.460093+00:00）

当前产品 0.3.1-phase3b.14；配置 8bbd5b36dd91de74622cc08fdaa08c147561b3a6b2f5038c0f71a91ef059aad2。Phase3B / Phase3：PARTIAL；NEXT_PHASE_AUTHORIZED: NO。

第18笔指定预留经用户明确批准核账释放一次：USD0.316972800。原 UNKNOWN 行、usage=null、18个历史请求槽位及旧事件保留；追加批准、核账和释放事件。未声称供应商账单确认。当前累计官方发送 17；预留记录 18；本轮新增官方发送 0。S=0.045224100，U=0.000000000，R=0.000000000 USD；正常门剩余 0.434775900，下一次完整预留后余量 0.117803100；剩余槽位 62，不保证均可使用。

本次修改：持久账本追加式核账；补充授权的修复调用身份与全局上限；按状态续行和防重发；公开五个assessment枚举及JSON字段；空证据/缺复跑拒绝Reviewer；保留原文JSON指针定位；研究schema3.1可登记有证据的真实审查状态；报告按实际来源显示模型参与，仍不自动verified。原10例×2次和科学阈值未降，原失败不重新评分。

本地工程结果：PASS。真实宿主上的HTTP替身排练、真正Python/R执行/复跑、原始证据、ReviewRecord、新ClaimRevision和中文报告，均按证据范围列在 `audit/phase3b/continuations/20260927T151458Z-repair/local-results.json`。这些不构成官方DeepSeek质量通过。历史官方 P3B02/04/05/06 失败保留；P3B03原六个fixture的限定PASS未重复采样。修复版官方工作流：NOT_RUN；修复版MODEL_LIVE_TEST：NOT_RUN。

当前阻断/待办：LOCAL_CREDENTIAL_REQUIRED_FOR_REPAIRED_RUN。SQLite历史根因UNKNOWN；原34项未升级；不支持真实科研数据、任意生成代码、生产部署、强恶意代码隔离、远程计算或未验证的科学结论。测试模型访问：DISABLED。

本地续行入口（只在实际需要时隐藏输入测试密钥，原账本/已完成状态继续）：`/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live`。


## Phase3B 补充授权修复续行（2026-09-27T15:41:23.628182+00:00）

当前产品 0.3.1-phase3b.14；配置 8bbd5b36dd91de74622cc08fdaa08c147561b3a6b2f5038c0f71a91ef059aad2。Phase3B / Phase3：PARTIAL；NEXT_PHASE_AUTHORIZED: NO。

第18笔指定预留经用户明确批准核账释放一次：USD0.316972800。原 UNKNOWN 行、usage=null、18个历史请求槽位及旧事件保留；追加批准、核账和释放事件。未声称供应商账单确认。当前累计官方发送 17；预留记录 18；本轮新增官方发送 0。S=0.045224100，U=0.000000000，R=0.000000000 USD；正常门剩余 0.434775900，下一次完整预留后余量 0.117803100；剩余槽位 62，不保证均可使用。

本次修改：持久账本追加式核账；补充授权的修复调用身份与全局上限；按状态续行和防重发；公开五个assessment枚举及JSON字段；空证据/缺复跑拒绝Reviewer；保留原文JSON指针定位；研究schema3.1可登记有证据的真实审查状态；报告按实际来源显示模型参与，仍不自动verified。原10例×2次和科学阈值未降，原失败不重新评分。

本地工程结果：PASS。真实宿主上的HTTP替身排练、真正Python/R执行/复跑、原始证据、ReviewRecord、新ClaimRevision和中文报告，均按证据范围列在 `audit/phase3b/continuations/20260927T151458Z-repair/local-results.json`。这些不构成官方DeepSeek质量通过。历史官方 P3B02/04/05/06 失败保留；P3B03原六个fixture的限定PASS未重复采样。修复版官方工作流：NOT_RUN；修复版MODEL_LIVE_TEST：NOT_RUN。

当前阻断/待办：LOCAL_CREDENTIAL_REQUIRED_FOR_REPAIRED_RUN。SQLite历史根因UNKNOWN；原34项未升级；不支持真实科研数据、任意生成代码、生产部署、强恶意代码隔离、远程计算或未验证的科学结论。测试模型访问：DISABLED。

本地续行入口（只在实际需要时隐藏输入测试密钥，原账本/已完成状态继续）：`/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live`。


## Phase3B 补充授权修复续行（2026-09-27T22:50:15.459698+00:00）

当前产品 0.3.1-phase3b.14；配置 8bbd5b36dd91de74622cc08fdaa08c147561b3a6b2f5038c0f71a91ef059aad2。Phase3B / Phase3：PARTIAL；NEXT_PHASE_AUTHORIZED: NO。

第18笔指定预留经用户明确批准核账释放一次：USD0.316972800。原 UNKNOWN 行、usage=null、18个历史请求槽位及旧事件保留；追加批准、核账和释放事件。未声称供应商账单确认。当前累计官方发送 32；预留记录 33；本轮新增官方发送 15。S=0.171392700，U=0.000000000，R=0.000000000 USD；正常门剩余 0.308607300，下一次完整预留后余量 -0.008365500；剩余槽位 47，不保证均可使用。

本次修改：持久账本追加式核账；补充授权的修复调用身份与全局上限；按状态续行和防重发；公开五个assessment枚举及JSON字段；空证据/缺复跑拒绝Reviewer；保留原文JSON指针定位；研究schema3.1可登记有证据的真实审查状态；报告按实际来源显示模型参与，仍不自动verified。原10例×2次和科学阈值未降，原失败不重新评分。

本地工程结果：PASS。真实宿主上的HTTP替身排练、真正Python/R执行/复跑、原始证据、ReviewRecord、新ClaimRevision和中文报告，均按证据范围列在 `audit/phase3b/continuations/20260927T151458Z-repair/local-results.json`。这些不构成官方DeepSeek质量通过。历史官方 P3B02/04/05/06 失败保留；P3B03原六个fixture的限定PASS未重复采样。修复版官方工作流：FAIL；修复版MODEL_LIVE_TEST：RUN_WITH_RETAINED_OUTCOMES。

当前阻断/待办：COMPLETE_WORKFLOW_ASSERTIONS_FAILED_NO_RESAMPLING。SQLite历史根因UNKNOWN；原34项未升级；不支持真实科研数据、任意生成代码、生产部署、强恶意代码隔离、远程计算或未验证的科学结论。测试模型访问：DISABLED。

本地续行入口（只在实际需要时隐藏输入测试密钥，原账本/已完成状态继续）：`/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live`。
