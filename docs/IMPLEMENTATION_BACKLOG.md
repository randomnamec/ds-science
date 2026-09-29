<!-- POST_LIVE_CLOSEOUT_START -->
2026-09-28 已完成：实际官方运行核账、5次recipe/code身份错误的归因、safe HarnessError回传、目录枚举、错误ID/跨项目负例、Python/R真实execute/reproduce、干净包`.16`、浏览器回放及原生卸载/恢复。待完成但当前不启动：修复版真实完整科研链、Reviewer原始证据与实际revision、P3B06原10×2完整结果、末尾官方活动取消；正常预算门不容纳新预留。Phase4/5领域专家、远程live、三组模型比较和独立研究者试用继续NOT_RUN；没有新增预算/主机。

证据：[最终归因](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/adjudication.json)、[当前总结](PHASE3B_SUMMARY.md)。下方历史待办不自动复活旧启动条件。
<!-- POST_LIVE_CLOSEOUT_END -->

# 实施待办与 Phase 1 验收范围

2026-09-26，Asia/Shanghai；证据获取时间以 EVIDENCE_MANIFEST.json 为准。

所有实施项为 PROPOSED / NOT_STARTED。当前只完成 Phase 0；不得自动开始下面的安装、编码、模型调用、远程任务或发布。

## Phase 1：证明原生插件闭环

交付物限于一个可打包的原生 bundle、科研 preset、最小 client card、doctor/project_open 和一个真实的有界本地工具。不做完整科研分析、不做 kernel、不接真实商业服务，不以漂亮 UI 替代集成。

| ID | 工作与依赖 | 可验收的结果 | 对应验收计划 |
|---|---|---|---|
| P1-01 | ADR：原生独立路线；固定 DSH `477b4f420553e8a52c2fbccc464d7561b239c443` / 0.1.7-rc.2；Node/pnpm/依赖锁定 | 可追踪的 source→build→tarball hash；首次构建脚本与 native 依赖审查记录 | A01、E07 |
| P1-02 | 独立开发 checkout/新源码目录，临时 DSH_HOME/profile，干净假 HOME/XDG 策略与 env allowlist | 不继承用户 credential/config；全局原文件前后 hash 相同；构建/安装仅限获准隔离环境 | A03、E05 |
| P1-03 | 先设计出口：关闭 session-log、OTel capture，核对 feedback、provider、web、MCP、worker | 带假标记的合成上下文测试；外网阻断和请求捕获证明未外发；关闭单个 telemetry 开关不算通过 | E01、E05 |
| P1-04 | 原生 bundle manifest、subpath export、preset scope、精确 DSH peer | 原生 `dsh plugin` 从打包 tarball 安装成功，ready 握手、实际注册工具；普通 session 无科研 persona | A01、A03 |
| P1-05 | `science_doctor`（拟定名称） | 本地真实版本/服务/策略探测；model/kernel/connector 未测时显式 NOT_RUN/UNKNOWN；不自动安装/联网 | F04 |
| P1-06 | `science_project_open`（拟定名称） | 绑定显式根目录、project_id/revision；项目 A/B 不混淆；拒绝越界和符号链接目标 | A03、E02 |
| P1-07 | 新候选 `science_file_fingerprint`：仅读取小型合成文本并计算实际 SHA-256/bytes | 工具必须经过真实 DSH dispatcher 与受控 FS，输出 canonical JSON；hash 仅作字节证据，不称科研复现 | A01、F04 |
| P1-08 | 工具契约与策略负例 | 非法参数、缺文件、错误输出、pre 拒绝、final deny、取消均可观察；拒绝时 executor 未运行，错误不返回“成功空值” | A01、E01、E02 |
| P1-09 | 最小 Web card + presentationMeta | 真浏览器显示正常/失败/拒绝结果；重启/重放后稳定；metadata 损坏回退；不使用 host presenter 当 Web 验收 | A04 |
| P1-10 | 卸载、重新安装与 dispose | 从 profile 移除后工具/监听/进程清理、原配置恢复；安装失败保留真实原因；重启确认未再加载 | A02 |
| P1-11 | 契约冻结与交付 | 冻结 P1 实际需要的最小 schema，保留完整领域 schema 为候选；ADR、兼容矩阵、NOTICE/最小依赖清单、中文说明与证据 | F01（局部）、F03（登录依赖结构检查）、F04 |

本地指纹工具是为验证真实 dispatcher/FS/结果/卡片链路提出的 P1 范围，不是设计包已有 API，不代表全部 Phase 2 计算能力。不得把样例中全零 hash 当作运行结果。

## Phase 1 通过标准

1. 从**同一个打包产物**完成安装→真实宿主启动→真实工具执行→事件/持久卡片→卸载，保存命令、版本、退出码、tarball hash、日志和 UI 证据。`--dump-config` 或日志没有错误均不足以单独通过。
2. 文件工具真实执行，不使用 mock FS/假 receipt 来替代集成。模型调度可使用上游已审的离线 fixture，报告分别记录 HOST_INTEGRATION_PASS、MODEL_MOCK_PASS；DeepSeek live 调用保持 NOT_RUN。
3. 不要求 Claude/Codex/Rosalind 的账号；不触碰现有生产 DSH/Claude/Codex。不能因 Codex CLI 当前损坏而把修复它加入 runtime 前置条件。
4. E01/E02/E05 中与 P1 相关的边界检查必须通过；完整 kernel/process E06 和科学 D/C 项尚未实现时保持 NOT_RUN。没有外部隔离保证时，只允许合成数据开发，不能称敏感科研可用。
5. 所有测试条件固定后不通过删用例或扩大权限得到 PASS。仅一个可选 UI 视图失败不能伪装底座全部成功，应明确 PARTIAL。

## Phase 1 风险及处理

| 风险 | 应对/停止条件 |
|---|---|
| DSH 预览版与本机旧版差异 | 在隔离环境使用固定源码/产物，先不升级用户安装；编译/运行失败记录，不擅自改目标版本 |
| 安装脚本与 native addon 权限 | 先审项目与传递依赖脚本；只运行所授权的隔离安装；不关闭供应链检查来绕过失败 |
| 科研插件 Host 代码不受 workspace sandbox 自动约束 | 实际文件访问绑定宿主受控通道；后续 worker 独立边界，不能依靠 prompt 禁止出网 |
| UI/client API 变化 | 以固定版本导出和 slot 实际编译及浏览器测试为准 |
| 模型测试需要费用 | P1 为 0 预算；真实 provider 能力不作为假通过项，留 P3 明确预算后测 |
| 专有/混合来源污染 | 自主实现；逐文件许可记录；不导入未知 prompt、资产或技能目录 |

## 后续阶段的明确待办

| 阶段/ID | 范围 | 验收与依赖 |
|---|---|---|
| P2-01 | 本地事务科学记录、revision/迁移、执行器 receipt | E03、C06、C07；模型不能自行签发成功 |
| P2-02 | 真 Python 与 R 持久内核、独立 agent/project scope、限额/取消/崩溃 | C01/C02/C05、E06；选择 Jupyter/IRkernel 等前先审锁定依赖 |
| P2-03 | 不可变成果版本与干净环境重跑 | C03/C04/C08、E04；缺输入/脏 kernel/新旧版本篡改负例 |
| P3-01 | 最少可靠 connector、实体消歧、HTTP/schema/license/分页边界 | B01–B05；先离线，再获准公开 API smoke；不追求数据库计数 |
| P3-02 | Claim 支持/反驳/限制、实际 reviewer、方法审查、报告 | D01–D05、F02；独立审查不等于复现或科学真理 |
| P3-03 | DeepSeek-only 模型契约与完整小数据流程 | F03；有预算后测 tool calling/stream/cancel/retry/usage；禁止自动跨 provider |
| P4-01 | 肿瘤/单细胞/转录组等可选领域包，探索/确认性分离 | D03/D04；不硬编码特定基因/机制 |
| P4-02 | SSH/Slurm、持久 job identity、断连对账和取消 | C07；主机/资源预算未授权前仅模拟，不提交真实作业 |
| P4-03（扩展提案） | 结构/序列/基因组/化学/PDF 等 viewer、图形评论→代码修订、可编辑论文与方法库 | 逐项新增验收编号并记录标准变更；保留每次图形修改对应的代码/成果版本 |
| P5-01 | 同 DeepSeek 模型的裸 DSH、DSH+skills、完整插件对照 | D06；同任务/数据/预算，报告错误/人工纠正/引用支持/复现/费用/耗时及未测项 |
| P5-02 | 全新用户安装、doctor、示例、复现、升级/卸载、依赖许可/隐私检查 | A–F 适用全项、NOTICE/SBOM、兼容矩阵、中文文档；push/release 另需明确授权 |
| Later | 组织治理、多用户协作、更多领域/模型能力、跨设备方法管理 | 新范围提案；不将 Claude 企业账号特性或模型等同性冒充本插件能力 |

下一步只能在用户另行授权 Phase 1 后进行。当前审计既不安装依赖，也不创建产品包骨架。

## 2026-09-26 Phase 1 执行结果追加

此前“Phase1待授权”属于Phase0时点历史；已由根PHASE1_AUTHORIZATION及本轮用户指令取代。本次有限范围已完成，详见PHASE1_SUMMARY与PHASE1_TEST_RESULTS。实际实现了固定宿主构建、原生tarball安装、doctor/project_open/file_fingerprint、科研preset、原生通用Web卡、真实负例/取消/回放/卸载和有限隐私检查。原计划编号与本轮授权P1-01～12并非一一同名，执行映射以PHASE1_TEST_PLAN为准。

仍不应视为完成：完整科学记录schema、专用数据库/内核、不可变artifact/receipt、Reviewer、远程计算；pre/guard/final-deny完整安全矩阵、任意损坏元数据注入恢复、全默认coding preset回归、跨OS/跨DSH/不同Node兼容、真实DeepSeek-only完整科研任务。原34项只有A01/A02/A04完整通过，其余保留NOT_RUN及局部证据。

下一阶段候选新增前置：

- P2-PRE-01：固定宿主与Node的可分发安装布局，复查祖先package.json解析限制；跨平台先不宣称支持。
- P2-PRE-02：descriptor-relative/worker隔离、强文件身份和事务元数据；恶意目录置换/并发写/崩溃恢复负例。
- P2-PRE-03：在另行授权的依赖与隔离方案下建设Python/R持久内核、执行器receipt和干净环境重跑。
- 模型预算仍0；F03及后续对照评估需独立明确授权，不能把scripted provider当模型实测。

当前操作：停止。Phase2及发布/push均未授权。

## 2026-09-27 Phase 2 完成与剩余待办

上文保留 Phase 0/1 时点计划；本次 Phase 2 已由用户单独授权并完成。最新范围以 [Phase 2 总结](PHASE2_SUMMARY.md) 和 [24 类结果及 34 项映射](PHASE2_TEST_RESULTS.json) 为准。当前停止，Phase 3 未授权。

| 工作 | 当前结果与证据 | 剩余边界 |
|---|---|---|
| P2-PRE-01 安装/根清单解析 | DONE；固定 591 包宿主闭包、原生插件仓库外双 profile 安装与双 CWD；ADR-021 | 其他平台、其他 Node/DSH/npm 包等同性未测 |
| P2-PRE-02 / P2-01 科学事实 | DONE；描述符校验、冻结输入/代码、SQLite revision/幂等、真实回执、分步提交/崩溃对账 | 单个合成输入；没有 NAS、多用户原子事务或任意同 UID 防篡改保证 |
| P2-PRE-03 / P2-02 两种内核 | DONE；真实 Python/R 持久状态、scope/队列/取消/错误/限额/恢复；schema 2.0 | 硬内存配额与 OOM NOT_RUN；任意生成代码未开放 |
| P2-03 成果与复现 | DONE；双语言表/图、不可覆盖版本、篡改发现、脏状态负例、干净内核、第二 prefix 重建 | 数值/图像结构检查，不作逐像素相等或科学方法正确性声明 |
| Phase 1 当前回归 | DONE；最终 .14 的 A01/A02/A04、原三工具及普通 preset 范围检查 | 原 Phase 1 历史不覆盖；其他 23 父项仍 NOT_RUN |

后续仅为未授权候选，不开始执行：

- P3-00：先决定受审代码目录的扩展流程、强进程/内存边界与资源限额；若开放任意模型代码或真实数据，必须另立威胁模型及验收，不能沿用本次开发 PASS。
- P3-01～03：最小连接器、证据/主张/审查链、真实 DeepSeek tool calling/取消/usage 与端到端科研任务。网络范围、许可、模型预算须另行明确；本次预算为 0。
- C05：安全硬内存限额后才做真实 OOM；C07：本地恢复已测，远程任务对账仍需未来授权。E01/E02/E05/E06 完整安全矩阵未覆盖。
- F01/F02：独立研究者干净安装评测、独立科学审查；D06：同模型/预算/任务对照。不得用 24 类合成测试或总计数代替这些验收。
- 跟踪系统 Python 的一次只读 SQLite 辅助检查瞬时失败，根因 UNKNOWN；固定产品 SQLite 和同一辅助命令复试通过，原失败保留。跨平台/升级时复查。

本阶段没有进入 Phase 3，没有 publish/push。生产 DSH 0.1.1-rc.2 不变且兼容性仍 NOT_RUN。

## 2026-09-27 Phase 3A 完成与 Phase 3B 待授权

P3-01首版PubMed/PMC/UniProt受控查询、版本/许可/定位/消歧和真实smoke完成；P3-02证据/主张/修订、确定性规则、可调用只读Reviewer adapter及两例报告工程完成；P3-03原生DeepSeek Messages离线协议、预算组件和六类待授权测试代码完成。最终包0.3.0-phase3.13，22工程类别PASS；整体Phase3 PARTIAL。

仍未完成：真实DeepSeek自主研究和独立上下文科学Reviewer；获得明确批准后才绑定授权hash/凭证引用/token预检/持久预算到每次请求并运行冻结3B测试。预算方案USD0.60只是提议，已批准USD0。

SQLite原历史根因UNKNOWN；普通科学语义、独立用户F01、D06对照、硬内存/OOM、远程任务、任意代码/真实数据/强隔离、其他OS/版本均保留未完成。本阶段现已停止，Phase4与发布/push没有授权。详见[总结](PHASE3_SUMMARY.md)和[原34项当前映射](PHASE3_TEST_RESULTS.json)。


## Phase3B 当前增量（2026-09-27）

完成：固定精度持久费用准入组件、并发/崩溃/重试/次数门、runtime/gold分离与私有评分器、外发类型投影、原生入口阻断诊断；最终包 .2 的真实安装/必要科学回归/浏览器回放/卸载重装与清理。证据在docs/PHASE3B_TEST_RESULTS.json。

仍阻断：用户明确测试凭证引用；建立覆盖完整Messages序列化的可信token/费用上界；随后把凭证隔离、出站投影与唯一持久账本原子准入绑定到每个真实请求。没有把未实现的绑定称为完成。继续时沿用现有USD0.60总额、最多80物理请求和原冻结重复次数。

未完成：P3B-01—06全部真实模型必需断言、两条中文端到端报告、独立真实Reviewer及模型修订、20个语义观察。不能由scripted fixture或离线计算替代。没有授权Phase4、发布或push。


## Phase 3B continuation (same authorization, no new budget)

Completed: explicit credential resolver and no-echo local launcher; official capacity-based bound; final-serialization binding at installed native provider; real loopback HTTP denial/roles/retry/cancellation/recovery checks; independent native Reviewer projection over actual synthetic execution evidence.
Remaining in Phase3B: local user inputs the approved test key; then the prepared entry point attempts the original frozen P3B-01 through 06 within cumulative ledger limits. First official tool loop, real Reviewer quality, official Chinese revisions and all required assertions remain NOT_RUN until actually performed. No parent criterion upgraded, no scope expansion.


## Phase3B 当前续行（2026-09-27）

已完成启动结构读取及归档修复，完整已安装宿主本地排练通过。剩余：用户本地启动器重新隐藏输入后，沿原预算执行官方工具闭环、P3B-01—06、逐断言核查与必要回归；不得以本地替身结果升级语义质量。Phase4 未授权。


## Phase3B 当前停止点

完成：UTF-8绑定、工具展示截断、doctor状态说明修复及.10本地回归。仍失败/缺失：LIVE公共查询简报、模型选择真实compute与reproduce、读取原始证据的Reviewer、作者新revision、20个完整语义观察、官方活动请求取消。下一请求当前不可准入；即使未结费用将来获证据核清，P3B05也不能未经明确决定追加冻结正常次数。不得自动重跑、重置预算、降门槛或进入Phase4。

证据：audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/adjudication.json；audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/engineering-results.json。


## Phase3B 空证据前置保护（2026-09-27）

已完成免费的空证据 Reviewer 前置保护，负例0预留/0发送与正常排练通过。剩余live验收仍受未结预留和冻结次数约束，待用户粘贴规划GPT的下一条明确指令；原USD0.60不追加或重置。

证据：audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/reviewer-guard-20260927T141538Z/result.json。


## Phase3B GPT交接收口（2026-09-27）

免费审查保护、17条SSE回放及发送前失败取证已完成。待用户决定：指定U人工核账、P3B02额外2/P3B05额外3正常槽的有界提案、公开输出格式澄清。之后才可实现并离线验证选择性续测入口。不能直接重跑当前完整启动器；不保证原USD0.60内完成所有质量门。

证据：audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/result.json。


## 当前修复续行（2026-09-27，替代上文旧启动阻断）

已完成：指定核账释放、补充授权的累计调用身份、公开格式契约、按状态续行、Reviewer与schema/定位修复、.14真实安装和本地工程回归。当前仅缺本地终端隐藏输入的有效测试凭证。启动命令已完成--prepare检查；不再等待预算追加、case次数或格式批准。

待实际运行：完整DeepSeek自主科研链路优先，然后原10×2修复版作者/Reviewer/修订和最后活动取消；按剩余原账本准入，失败与预算停止保留。只有同一最终配置的真实记录、科学质量逐断言和既有回归共同满足，才可能升级限定范围。不得用HTTP替身工程通过替代P3B02/04/05/06真实失败。Phase4、发布、push均未授权。

## 2026-09-28 当前待办与已完成增量

- 已完成：可选三领域合成元数据检查、不可变方法修订、默认拒绝的远程接口及本地状态测试；native install/call/uninstall/reinstall/restart/browser；Python/R真实计算复跑；源码/包校验、依赖清单、中文说明。
- 立即可续：用户本地隐藏输入后，运行现有Phase3B修复验收；原0.60/0.48/80门不变。完整真实工作流、Reviewer、ClaimRevision和20语义观察尚不能标PASS。
- 尚未完成：领域专家方法审查和完整领域分析；批准主机上的SSH/Slurm；同模型三组评估；独立新用户/跨平台/生产兼容；硬内存/OOM。原34项不删除、不降标准。
- 交付仍为本地开发版本，不发布、不push、不开放公网。详见DELIVERY_INDEX.md。
