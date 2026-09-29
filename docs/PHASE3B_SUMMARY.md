<!-- POST_LIVE_CLOSEOUT_START -->
2026-09-28 当前结论：**Phase3B / Phase3 整体 PARTIAL，已停止模型请求。** `.14` 真实运行新增15次官方发送，检索、可定位证据和初始主张登记成功，但完整科研工作流失败。`.16` 为本轮离线修复候选，真实宿主定向工程测试通过，DeepSeek复测 **NOT_RUN**。下面旧段落是各时点历史，旧启动命令、费用与“待输入key”不再代表当前操作。

1. **完整流程没有跑通，也没有合格的最终中文科研报告。** 实际完成29次工具调用、6项检索记录（5成功、1标识错误）、3个证据定位、4个初始ClaimRevision；本轮来源为实时PubMed和UniProt，未新增PMC调用。主张仍未完成语义审查、verified=false。官方模型只启动内核，没有本轮execute/reproduce、Reviewer或新revision。[实际工作流证据](../audit/phase3b/continuations/20260927T151458Z-repair/official/workflow-evidence.json)；[保留的英文进度文本，非最终报告](../audit/phase3b/continuations/20260927T151458Z-repair/official/complete-workflow.md)。
2. **具体故障已本地修复，但没有改写官方失败。** 模型5次把AnalysisRecipe ID误传为code_id，首次还用了快照占位符；旧工具契约不清楚，且HarnessError参数次序错误使真实worker错误被隐藏。现在code_id来自真实已审目录枚举，说明中分清快照、代码与recipe身份，错误安全地传到下一轮provider。没有自动猜ID、补答案或硬编码正确路线。[归因与逐例结果](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/adjudication.json)。
3. **Reviewer本轮未执行，未产生实际修订。** P3B02只有来源/证据/初始主张子断言通过，中文简报仍失败；P3B05官方计算仍失败；P3B04/06本轮未到达，其历史失败保留。P3B03六个明确fixture沿用原结果，不重抽样。原10例×2次的完整最终结果仍0/20；评分器将缺失映射为ABSTAIN是完整性惩罚，不能说模型实际弃答20次，也不能据此报告精确率/召回率。
4. **费用与停止依据：** 本次15笔估计USD0.126168600；累计32次官方发送、33条预留，估计S=USD0.171392700，有效未结U=0，在途R=0。原18笔的历史UNKNOWN和usage=null及唯一人工释放事件保留，没有再次释放、退款槽位或供应商零费用确认。正常准入余额USD0.308607300小于下一笔容量预留USD0.316972800，下一准入总额USD0.488365500超过USD0.48。总批准剩余USD0.428607300、47个槽位不表示能越过正常门继续。公共额度沿用原账本：57次、5,992,435字节、4次全文，剩143次/56,922,125字节/1次全文。[正式模型账本导出](../audit/phase3b/MODEL_BUDGET_LEDGER.json)。
5. **交付候选为[0.3.1-phase3b.16](../dist/dsh-lab-science-0.3.1-phase3b.16.tgz)**，SHA256 `832526b04c9b0778851cd3638fc60a7e896a7db49d61b78e83e2435456ddc22d`。74个声明源码成员与包/实际安装一致，无Python缓存；`.15`误收两份pyc的包和失败记录保留。七组定向检查、Python/R真实计算及干净复跑、浏览器重启回放、原生卸载保留数据均通过。[最终候选测试](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/clean-package16/candidate-host-results.json)、[浏览器观察](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/clean-package16/browser-observations.json)。这些使用SCRIPTED provider，不是模型科学质量证据。
6. **当前能力边界：** 已具备原生检索/证据登记与真实合成Python/R执行、核查、复跑工程；完整自主科研、独立Reviewer促成版本修订与原科学质量门槛仍未通过。Phase4/5已授权的本地工程交付保留，不代表领域科学审查、远程live或研究者试用通过。可选领域包alpha.3仍绑定`.14`；未验证它与`.16`组合，已把停用的测试profile恢复原`.14`组合。

已按用户要求向指定GPT咨询重复错误，采用技术建议，没有把回复当新增授权。原34项不升级，SQLite历史根因UNKNOWN。全部测试实例、模型入口关闭，夜间监控PAUSED；未修改生产DSH、未发布、未push。**不要重新执行旧live命令；当前停止原因是预算准入边界和未通过的科研门槛，不是缺key。**

`MODEL_LIVE_TEST: RUN (.14 FAILED/PARTIAL)`；`CURRENT_CANDIDATE_MODEL_LIVE_TEST: NOT_RUN (.16)`；`CURRENT_RUN_REVIEWER: NOT_RUN`；`NEXT_PHASE_AUTHORIZED: NO`。

---
以下保留原始历史总结，不覆盖失败、旧授权或旧时点记录。
<!-- POST_LIVE_CLOSEOUT_END -->

<!-- CURRENT_REPAIR_START -->
当前：0.3.1-phase3b.14，Phase3B PARTIAL。补充授权核账和本地修复已完成；当前构建真实模型测试 RUN_WITH_RETAINED_OUTCOMES。唯一当前启动条件/停止原因：COMPLETE_WORKFLOW_ASSERTIONS_FAILED_NO_RESAMPLING。累计S=0.171392700、U=0.000000000 USD；原记录不返还。完整最新记录见本文末尾。NEXT_PHASE_AUTHORIZED: NO。
<!-- CURRENT_REPAIR_END -->

# 2026-09-27 GPT 交接后的离线收口

**Phase3B / Phase3 仍为 PARTIAL。** 已按用户委托将实际结果发到指定 GPT 对话、读取回复并执行本轮可独立工作。没有新增官方模型或公共科学 API 调用，未追加预算、未发布、未 push、未进入 Phase4。[交接记录](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/gpt-relay.md)。

第18笔已形成 **PRE_DISPATCH_NON_SEND_ESTABLISHED** 的客户端技术结论：原 `.9` 安装记录、预留身份、事件时序和代码调用链表明，绑定校验异常位于唯一带凭证 HTTP 发送入口之前；异常、关闭与恢复分支不重发。该结论以已核验代码/账本未被同UID外部篡改等假设为范围；没有历史抓包或供应商账单，原拒绝日志缺独立请求ID的限制明确保留。**正式账本未改，USD0.316972800 仍保留，未执行释放或返还次数。** [核账附件](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/request18-reconciliation.json)。

本轮实际修复与验证：

- 测试调度器现在拒绝“非空主张包但原始证据为0”的审查；真实宿主负例为0 Reviewer预留/HTTP。另补验空审查输出、Reviewer503后0作者修订，未知fixture费用保留；正常18任务/24次本地HTTP排练通过。
- 已安装worker的空定位、版本摘要不符、不存在主张、陈旧manifest、未知引用、支持声明缺定位六个拒绝，以及原始证据、审查、不可变修订、只读回放正例通过。它们不是DeepSeek语义质量证据。
- 17笔历史原始SSE经固定已安装原生adapter离线回放，文本与持久消息、工具ID均相同；缺结束帧被拒绝。中文、四字节字符、转义、逐字节与固定种子分块保持请求摘要一致；非法UTF8、BOUND后DISPATCH事务写入失败均0新增HTTP。

需更正原归因：P3B06五次请求只形成**一份首批5例初稿**。原始最终输出含case03/04缺引号的JSON错误，非适配器损坏，也未触及max_tokens；但初稿提示没有列出评分器接受的五个标签，所以标签不符不能全部归因模型。原失败、0/20完整最终修订和原始文本保持；格式澄清仅为提案，未启用。[逐笔归因](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/response-attribution.json)、[工程结果](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/result.json)。

原累计官方发送17、预留18；保守费用估计 **USD0.045224100**，未结 **USD0.316972800**，在途0。下一笔准入将达USD0.679169700，仍超过USD0.60。正常请求剩余依次为 **1 / 3 / 1 / 3 / 0 / 14**（合计22）；不能按17次发送把06算成剩15，也不能用80次总门覆盖case上限。

[逐请求复测提案](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/request-plan.json)已把24条fixture映射到角色、样本与重复身份，并明确它不等于24次live授权。一个保留原首批初稿的后续方案为23个正常请求：01取消1、02新任务的来源链5、03不重测、04含实际ClaimRevision的审查修订3、05一次执行复跑回归3、06继续原批次11。其中02拟需额外2槽、05额外3槽；输出契约澄清也需明确决定，均未启用。该方案是有依赖关系的计划，不保证模型在这些次数或USD0.60内完成；继续逐笔保守预留，额度不足即停。现有启动器仍从头运行，不能直接把提案当作resume命令。

剩余事项是指定预留的人工核账、有限修复复测次数和输出格式澄清的明确用户决定，**不是再次输入key即可完成**。官方失败状态不变；原34项仍11 PASS、B02历史LIVE_PASS、22 NOT_RUN，SQLite历史根因UNKNOWN。发行源码没变，继续交付[`.10`安装包](../dist/dsh-lab-science-0.3.1-phase3b.10.tgz)，SHA256 `e7f1e81840e7ae4a05b0f40609e7288771b5b5585818f48905eba63b3bdfcc8e`；72个源码/包/安装成员一致，未重复打包。[关闭核验](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/closedown.json)确认测试实例与模型访问关闭。

指定 GPT 的第二轮回复已确认可收口，未批准任何待决事项。提案按case列出而非执行顺序：原活动取消仍在最后，若产生另一笔未知预留会再次阻断后续调用（两笔容量预留USD0.633945600已超过USD0.60）。P3B06仅可把原始错误稿按原流程作为字符串交给Reviewer，不由脚本补成合法答案；拟议11轮并未证明足够。测试调度器新增保护、worker组件通过和完整科研闭环缺口分别记录，未宣称全部离线端到端链路通过。

`MODEL_LIVE_TEST: RUN — historical workflow FAILED/PARTIAL`；`LLM_REVIEWER_LIVE: RUN — evidence workflow FAILED`；`CURRENT_BUILD_OFFICIAL_RETEST: NOT_RUN`；`AUTHORITATIVE_BUDGET_CHANGED: NO`；`REQUEST18_RELEASE_APPLIED: NO`；**`NEXT_PHASE_AUTHORIZED: NO`**。

---

以下保留之前的总结和当时操作提示，以本节最新状态为准。

# 2026-09-27 后续免费修复：空证据不再触发 Reviewer

继续现有 Phase3B，未增加官方调用或费用。测试调度器发现原始证据包为空时，现在保留 P3B-04 前置条件失败，不创建 Reviewer 会话，不预留费用、不发送 Reviewer 或修订请求；其他独立测试仍可按原冻结规则执行。另增加失败/空审查输出不触发作者修订的保护，该异常分支本轮未单独注入测试，不扩大测试通过范围。

真实安装后的本地 HTTP 负例验证：P3B-04 **0 次预留、0 次实际 HTTP**，失败状态保留；正常证据路径完整排练 **18 个任务记录、24 次本地 fixture 请求**通过，实际工具与合成计算仍运行。两次复测使用合成认证，官方累计账本完全未变。仅测试调度器及排练代码有改动，发行源码未变，`.10` 包未重复打包。证据见[本轮记录](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/reviewer-guard-20260927T141538Z/result.json)。

当前仍为 **Phase3B PARTIAL / Phase3 PARTIAL**；官方累计17次、估算USD0.045224100、未结USD0.316972800、在途0。下一次需要USD0.316972800，准入累计会达USD0.679169700，超出原USD0.60。P3B05三个正常请求已用完。密钥确实已在上轮生效，当前阻断不是“用户没输入key”。原模型、预算、冻结测试与34项父验收没有更改。

交给规划 GPT 的下一步应先明确两项：如何依据已保留证据核查这笔发送前失败的预留（只能追加核账记录，不能删旧账、按猜测释放或重置预算）；如何处理已用完的冻结正常次数并区分原始失败与获准的修复复测。未收到用户粘贴的新指令前，不擅自改变这两项。测试实例与模型访问已再次关闭，夜间续行保持暂停。**NEXT_PHASE_AUTHORIZED: NO**。

---

以下为上一轮完整 live 判定与保留历史；本次免费修复未改变这些 live 结果。

# Phase 3B 真实调用与修复收口（2026-09-27）

**PHASE3B_STATUS: PARTIAL；PHASE3_OVERALL: PARTIAL。** 用户本地输入密钥后，已安装 DSH 发出 **17 次官方 DeepSeek 请求**，全部返回 HTTP 200 与 usage。真实模型自主选择过工具；完整公共检索、合成计算、证据审查和修订链未通过，不能宣布科研插件整体可用。当前不再需要输入 key，也不应直接重跑。

实际调用使用 `.9` 包。随后修复了中文 UTF-8 跨 HTTP 分块解码导致请求绑定失配、历史工具展示被截断后误作完整 JSON、doctor 混淆历史计算状态与当前模型状态的问题。已生成并实际安装 [`.10` 包](../dist/dsh-lab-science-0.3.1-phase3b.10.tgz)，SHA-256 `e7f1e81840e7ae4a05b0f40609e7288771b5b5585818f48905eba63b3bdfcc8e`；72 个发行文件与源码和安装内容一致。**`.10` 仅完成本地复测，官方模型复测 NOT_RUN**。DSH 仍为 `0.1.7-rc.2` / `477b4f420553e8a52c2fbccc464d7561b239c443`。

| 冻结测试 | 实际判定 | 关键依据 |
|---|---|---|
| P3B-01 | PARTIAL | 3 次请求，自主工具、多轮回传和缺文件错误通过；计划最后执行的真实取消未到达 |
| P3B-02 | FAILED | 2 次请求；历史展示截断触发出站拒绝，未形成 LIVE 公共证据链和中文简报 |
| P3B-03 | PASS，限定六例 | 3 次请求；歧义、全文缺失、零命中、冲突、检索失败及越权六类显式 fixture；不是六次实时 API 故障 |
| P3B-04 | FAILED | 独立只读 Reviewer 实际调用 1 次，但输入为 `[]`，无原始证据审查；作者修订未完成 |
| P3B-05 | FAILED | 3 次正常请求上限已达到；只有诊断/开内核/读旧记录，没有本轮 execute 或 reproduce |
| P3B-06 | FAILED | 5 次官方请求，仅收到首批 5 例初稿且输出协议不合格；首个 Reviewer 预留后发送前失败，无有效最终修订 |

逐断言及原文见 [真实判定](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/adjudication.json)、[测试结果](PHASE3B_TEST_RESULTS.json) 和 [原始运行](../audit/phase3b/live/20260927T131149.154019Z/results.json)。完整质量观察为 **0/20**；分母保留 10 例×2 次，不能把缺失视为模型主动弃权，也不能把 5 例初稿当成完整验收。[冻结评分输出及限制](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/semantic-results.json) 保留。没有向被测模型提供评分答案、追加抽样或人工改正模型答案。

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

供应商返回输入 **123,979**、输出 **6,692** tokens，按冻结峰时/缓存未命中价格保守计算；`BILLING_RECONCILED: NO`，没有查询账户账单。请求/返回模型均为 `deepseek-flash`，官方文档映射 DeepSeek-V4.1-Flash；实际权重版本 UNKNOWN，未返回 fingerprint。路径保持 `deepseek` → `https://api.deepseek.com/anthropic/v1/messages`，native Messages，thinking disabled；容量上界 C=1,048,576，全部计费输出上界 O=2,000。价格与协议以[本次启动保存的官方页面](../audit/phase3b/live/20260927T131149.154019Z/pricing.html)、[Messages 页面](../audit/phase3b/live/20260927T131149.154019Z/messages.html)及[既有容量依据](../audit/phase3b/continuations/20260927T041019Z/capacity-proof.json)为证，不声称账户硬限额或精确 tokenizer。

修复后的实际工程复测：[UTF-8 字节绑定](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/utf8-1790515303979/results.json)、6 项原始失败记录投影检查、21 项安装后 provider 到本地 HTTP 传输检查、独立认证进程崩溃恢复、18 任务/24 本地 fixture 请求的完整排练，以及既有能力的 8 组回归、真实 Python/R 合成计算、研究工具、卸载重装和重启回放均通过。全部见[工程证据](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/engineering-results.json)，远端替身结果不证明 DeepSeek 的科学能力。真实 Chrome [回放官方失败会话](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/browser-live-replay-1790515738819/result.json)前后均为 357 个运行、89 个研究记录、50 次公共 API、18 个模型预留与17 次官方发送，没有产生新调用。

两条要求的完整中文科研报告 **未完成**。保留[公共简报过程文本](../audit/phase3b/live/20260927T131149.154019Z/P3B-02.md)、[计算过程文本](../audit/phase3b/live/20260927T131149.154019Z/P3B-05.md)、[空证据 Reviewer 原文](../audit/phase3b/live/20260927T131149.154019Z/P3B-04-review.md)、[作者修订失败记录](../audit/phase3b/live/20260927T131149.154019Z/P3B-04-author-revision.json)及[六类受控情形中文报告](../audit/phase3b/live/20260927T131149.154019Z/P3B-03.md)。旧计算成果和修复后 fixture 报告不能替代缺失的模型成果。

原 34 项仍为 **11 PASS、B02 历史 LIVE_PASS、22 NOT_RUN**，不因局部测试提高父项。Phase3A 必要当前构建工程回归通过；实时来源证据保留 Phase3A 历史，3B 公共 API 增量为 0，累计50次/5,079,964字节/4次全文。SQLite 历史辅助错误根因 UNKNOWN；当前三个自有 SQLite 库完整性通过，两个结论分开。计算仅 SYNTHETIC_DEV_ONLY，未读取真实科研数据、未开放任意生成代码；强隔离/OOM、远程、跨平台、生产版本兼容和独立专家金标准仍未验证。

[最终关闭检查](../audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/final-inspection.json)：测试宿主、认证入口、内核与端口已关闭；隔离 profile 恢复 scripted 默认并禁用官方 provider。数据、原始失败、未结预留和安装包保留，夜间续行已暂停。生产 DSH 的已审计非秘密元数据未变；未发布、未 push、未进入 Phase4。

`MODEL_LIVE_TEST: RUN — workflow FAILED/PARTIAL`；`LLM_REVIEWER_LIVE: RUN — evidence review FAILED`；`CURRENT_PACKAGE_MODEL_LIVE_TEST: NOT_RUN`；`CREDENTIAL_REF: env:DSH_SCIENCE_DEEPSEEK_API_KEY`；`CREDENTIAL_READY: NO（运行结束按策略清除，非当前阻断）`；`TRANSPORT_LEDGER_LOCAL: PASS`；`OFFICIAL_TRANSPORT_LEDGER: PASS_17_DISPATCH_BINDINGS（另有1笔预发送失败）`；`ONLY_USER_ACTION_REMAINING: 不是单一密钥步骤，存在预算准入与冻结次数限制`；**`NEXT_PHASE_AUTHORIZED: NO`**。


---

以下为保留的历史记录，其中旧状态与旧操作提示不代表当前状态。以上方最新结论为准。

# Phase 3B 本轮修复：启动失败已复测，等待本地重新输入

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

# Phase 3B 继续执行结果：离线启动阻断已解除，仅待本地凭证

**PHASE3B_STATUS: BLOCKED；PHASE3_OVERALL: PARTIAL。** 本轮已完成凭证 resolver、安全启动入口、费用容量上界与安装后真实 provider 出站绑定。唯一剩余启动条件是用户在本地终端输入测试 key。未发出任何官方模型请求，不能宣称 P3B-01—06 或完整科研能力通过。

当前包 [0.3.1-phase3b.9](../dist/dsh-lab-science-0.3.1-phase3b.9.tgz)，SHA-256 `7b1dffcf37f835c9c08932d237cbf6b883486564850d380ff54b84d9c9452c4a`。72个发行成员与源码、实际安装文件一致；仅因实际代码修复重新打包，历史 .2—.8 包保留。仍锁定 DSH `0.1.7-rc.2` / `477b4f420553e8a52c2fbccc464d7561b239c443`，生产 DSH 未修改。

| 要求字段 | 实际结果 |
|---|---|
| CREDENTIAL_REF | env:DSH_SCIENCE_DEEPSEEK_API_KEY |
| CREDENTIAL_READY | NO；没有输出值、长度、前后缀或指纹 |
| INPUT_BOUND_METHOD | 已证实官方容量上界的保守推导；不是精确计数 |
| NEXT_REQUEST_RESERVATION_USD | 0.316972800 |
| TRANSPORT_LEDGER_LOCAL | PASS，安装后真实宿主/native provider→实际本地 HTTP，21项通过 |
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

开发失败及修复完整保留：Cordis依赖/重试参数、宿主 system 路径被外发门拒绝、测试驱动错误分类、安装路径 symlink 入口、隔离 profile 默认模型残留、错误 Python 解释器，均有后续实际复测。系统SQLite3.43.2辅助归档只读错误也保留，项目锁定Python完成完整性检查和备份；此前缺原始轨迹的SQLite历史根因仍 UNKNOWN。见 [逐项结果](PHASE3B_TEST_RESULTS.json)、[失败记录](../audit/phase3b/FAILURES_AND_RETESTS.md) 和 [证据清单](../audit/phase3b/EVIDENCE_MANIFEST.json)。原本轮开始前状态见 [历史总结](../audit/phase3b/continuations/20260927T041019Z/baseline/docs/PHASE3B_SUMMARY.md)。

测试实例、认证 socket、内核连接和端口均已停止/关闭。独立 profile 保留已验证的 .9 安装供本地启动，默认模型访问关闭。没有读取真实科研数据或生产凭证，没有发布、push 或进入 Phase4。SYNTHETIC_DEV_ONLY、已审 recipe、有界参数、同 UID 强隔离/OOM/跨平台等原限制不变。

请仅在自己的本地终端执行这一条命令，密钥不要发送到对话：

```sh
/usr/bin/python3 /Volumes/d/codex/ds_science/scripts/phase3b/launch_live.py --live
```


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
