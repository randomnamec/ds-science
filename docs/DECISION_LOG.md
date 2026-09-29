<!-- POST_LIVE_CLOSEOUT_START -->
2026-09-28 记录官方`.14`完整链路FAIL及USD0.48正常准入拒绝；保持USD0.60和容量上界不变，不重抽样。工具安全错误/ID契约修复为独立`.16`候选，`.15`缓存打包问题和所有原始记录保留。不会将本地SCRIPTED结果替代官方验收，原34项不升级；最终停用并恢复原profile。

证据：[最终归因](../audit/phase3b/continuations/20260927T151458Z-repair/post-live/adjudication.json)、[当前总结](PHASE3B_SUMMARY.md)。下方历史待办不自动复活旧启动条件。
<!-- POST_LIVE_CLOSEOUT_END -->

# 决策记录

本文件于 2026-09-26 Phase 0 首次创建，未伪造既有记录。结论身份为审计建议；用户只批准本次 Phase 0 范围。后续变更应追加或版本化。

| ID | 决策/状态 | 依据 | 后果与复核触发 |
|---|---|---|---|
| ADR-000 | Phase 0 审计完成后停止；CONFIRMED_SCOPE | 用户本轮指令、06/08 设计文档 | PROJECT_STATE 仅授权 0；不得自动开始 1 |
| ADR-001 | 推荐 DSH 原生独立插件；PROPOSED | [扩展验证](DSH_EXTENSION_VERIFICATION.md)、[差距分析](GAP_ANALYSIS.md) | core 不依赖 Claude/Codex/Rosalind 登录；P1 真实集成后再冻结 |
| ADR-002 | 固定 DSH `477b4f420553e8a52c2fbccc464d7561b239c443`，建议 P1 用 0.1.7-rc.2；AUDIT_PINNED / RUNTIME_NOT_RUN | upstream-pins、local-versions、npm metadata | 不升级本机 0.1.1-rc.2；无 gitHead 不假设 npm=源码精确对应 |
| ADR-003 | dsh-science 不作整体依赖；REFERENCE_ONLY；局部复用候选 | artifact/review 代码、旧 bundle test、direct fs/spawn、model-tier；见 G02–G09 | 原作者代码仍可按 MIT 条件复用；本项目边界与测试需重建 |
| ADR-004 | OpenScience 核心作参考/候选，混合来源严格排除；PROPOSED | [许可矩阵](../audit/LICENSE_REUSE_MATRIX.md)、NOTICE/ATTRIBUTION | 不导入文档专有技能和第三方 Claude Science prompts；逐文件通过才可进入发行物 |
| ADR-005 | OpenAI Proprietary 材料只作可读设计参考；CONFIRMED_POLICY | 固定 manifest 1.0.3 | 自主 router/connector，不复制原 prompt/实现/资产 |
| ADR-006 | Claude Science DMG 保持元数据层；LIMITED | hdiutil 挂载权限拒绝、官方使用条款 | 未逆向受限组件，内部实现 UNKNOWN；公开文档足以推进其余审计 |
| ADR-007 | 审查、方法学判断、执行复现分离；PROPOSED | 官方 reviewer 文档与 artifact 执行日志边界 | reviewer 不自动授予 reproduced；P2/P3 分别验收 |
| ADR-008 | 科学 profile 出口逐项验证；PROPOSED | DSH session-log-deepseek、OTel/base 文档 | 默认关闭额外日志上传不代表无 prompt 外发；模型路径与 worker 网络另测 |
| ADR-009 | 保留设计包命名差异、不重排原文件；COMPLETED | 18 项初始 hash 全匹配 | 只新增审计/设计报告及更新状态；P1 若迁移目录需单独说明 |
| ADR-010 | 相当能力必须以对照评估界定；PROPOSED | 用户对标目标、D06、Claude/Workbench 公开分层 | 保留完整能力地图，P1 最小插件不是完整对标成果；模型能力/科学效果 UNKNOWN |
| ADR-011 | Phase 1 用真实本地指纹工具贯通；PROPOSED | 08 阶段定义与真实执行要求 | 零模型预算可验证 host/tool/UI；不把 hash 验证冒充科研复跑 |

决策所用文件级 URL、commit、hash、证据类别与限制在 [EVIDENCE_MANIFEST.json](../audit/EVIDENCE_MANIFEST.json)。本轮没有批准任何代码复用进入发行源码，也没有宣布任何 runtime 测试通过。

## 2026-09-26 Phase 1 追加（不回写 Phase 0 历史）

|ID|决定与状态|证据/后果|
|---|---|---|
|ADR-012|用户明确授权Phase1，原生独立插件；COMPLETED_SCOPE|根PHASE1_AUTHORIZATION为用户附件原样副本；Phase2仍未授权；完整设计仍PROPOSED|
|ADR-013|在固定477b4f4源码构建0.1.7-rc.2；RUNTIME_VERIFIED|UPSTREAM_LOCK、CLI和构建hash、clean install；未将npm同名版本当相同构建，生产0.1.1不动|
|ADR-014|只冻结3工具wire1.0，复用原生通用卡；IMPLEMENTED|packages/dsh-lab-science、PHASE1_CONTRACTS、真浏览器/回放/卸载；无专用客户端实现的虚假声明|
|ADR-015|scripted provider仅测试用；CONFIRMED_BOUNDARY|发行包排除adapter；真实工具/事件/UI已测，MODEL_LIVE_TEST NOT_RUN|
|ADR-016|合成数据、专属home与macOS进程策略；LIMITED_VERIFIED|隐私探针和环境白名单；没有敏感数据/不可变快照/完整IPC安全声明|
|ADR-017|保留所有失败与复测；COMPLETED|FAILURES_AND_RETESTS、日期目录；不改34项定义，仅A01/A02/A04完整通过|
|ADR-018|本源码构建布局不用根package.json；WORKAROUND_WITH_LIMIT|新增根开发清单导致上游139项import失败，移走后恢复；原上游未修改；移植时需重测|
|ADR-019|完成后真实卸载测试插件和provider、停止两实例；COMPLETED|final-inspection；保留合成ID、历史、锁定宿主、日志与包；不进入Phase2、不push/publish|

## 2026-09-27 Phase 2 完成追加（Asia/Shanghai）

前述阶段的“未授权”是当时的历史状态；本次根 PHASE2_AUTHORIZATION.md 与用户请求明确授权 Phase 2。Phase 0/1 原结论、失败和产物保留。当前结果为 PASS — SYNTHETIC_DEV_ONLY；不代表完整科研 agent 或 Claude Science 对标完成。

| ID | 决定与状态 | 实际依据与限制 |
|---|---|---|
| ADR-020 | 持久内核请求与 OS 退出码分开；IMPLEMENTED / VERIFIED | [ADR-020](ADR-020-PERSISTENT-RECEIPTS.md)、schema 2.0 与真实双语言/旧记录兼容；v1 不改写，存活内核 exit=null，不伪造 0 |
| ADR-021 | 根清单保留，修正声明读取权限；IMPLEMENTED / VERIFIED | [ADR-021](ADR-021-MODULE-RESOLUTION.md)；同宿主旧策略 139 导入失败、新策略 0；仓库外两 profile、两种 CWD 通过。替代 ADR-018 临时规避，不改上游/兼容检查 |
| ADR-022 | 显式 launcher + 私有 broker + 真 Python/R Jupyter 内核；IMPLEMENTED / VERIFIED | macOS 不支持嵌套 sandbox，可信 broker 独立启动，各内核单独 OS 策略；scope 含项目/agent/环境/语言；拒绝任意代码；不是完整同 UID 恶意代码沙盒 |
| ADR-023 | 冻结字节与 SQLite/WAL 事实链、staging/seal/DB 分步提交；IMPLEMENTED / VERIFIED | 本地 APFS；descriptor-relative 校验、单写事务/revision、独立成果副本与 hash；故障点对账与篡改检测；不保证任意并发多文件原子快照 |
| ADR-024 | 真实环境规范与安装实例分离；IMPLEMENTED / VERIFIED | 193 个锁定包；env2 由已安装包 bootstrap 重建；同项目切换实际 prefix，新环境/配方/运行身份，旧记录不变；两语言均空内核复跑；像素/字节相等未声明 |
| ADR-025 | 只接受 SYNTHETIC_DEV_ONLY 的 Phase 2 PASS；CONFIRMED_BOUNDARY | 24 类必需断言通过；硬内存不强制，OOM NOT_RUN；scripted provider 不等于 DeepSeek；原 34 项仅 11 项 PASS，其余独立保留未测与局部覆盖 |
| ADR-026 | 完成并停止本阶段资源；COMPLETED_SCOPE | 最终 .14 原生卸载/重装/回放、两实例停机，239 个拥有身份无存活内核，端口关闭、连接文件清零；保留数据/失败；Phase 3、push、发布均未授权 |

实施、源码、测试和局限见 [Phase 2 总结](PHASE2_SUMMARY.md)、[结果](PHASE2_TEST_RESULTS.json)、[失败与复测](../audit/phase2/FAILURES_AND_RETESTS.md) 和 [证据清单](../audit/phase2/EVIDENCE_MANIFEST.json)。NEXT_PHASE_AUTHORIZED: NO。

## 2026-09-27 Phase 3A 完成追加

Phase 3A 按明确授权完成，3B只含适配/离线测试/预算方案；原Phase0—2时点结论保留。

| ID | 决定 | 依据与边界 |
|---|---|---|
| ADR-027 | 公开知识权限、合成计算与模型预算分离；IMPLEMENTED | [ADR-027](ADR-027-PHASE3-BOUNDARIES.md)；匿名三来源受控HTTP、增量研究schema3.0；原请求级schema2.0不回退 |
| ADR-028 | 真实数据API实测，模型发送前硬关闭；VERIFIED_SCOPE | 50尝试/5079964字节/4次全文；固定DoH也计入；两例及native/browser真实，scripted不是模型 |
| ADR-029 | 片段预算由服务事务执行、版本报告一致性进构建门；FIXED_AND_RETESTED | 旧.11接收第21片段，.12 doctor旧版本均真实失败；最终0.3.0-phase3.13通过，旧包/日志保留 |
| ADR-030 | SQLite原辅助根因UNKNOWN继续携带；LIMITATION | 产品真实磁盘矩阵通过；系统只读WAL条件复现不能替代缺失历史stderr |
| ADR-031 | 3A PASS、整体PARTIAL；停止测试资源 | [结果](PHASE3_TEST_RESULTS.json)、[总结](PHASE3_SUMMARY.md)；11 PASS+B02 LIVE_PASS，其余22父项未授通过。模型预算0、下一阶段未授权、不发布/push |


## Phase3B（2026-09-27）：预算获准，条件不足时关闭 live

用户已批准USD0.60累计，不是零授权。核对唯一deepseek-flash/官方Messages路径与当前价格一致；方案缺具体测试凭证引用，完整V4.1 Messages输入计费上界UNKNOWN。按授权完成独立离线实现和真实宿主回归，未查全局秘密或发模型请求。ADR-028记录定点SQLite账本、S/U/R恢复、评分答案隔离与外发投影；授权账本拒绝dispatch，不把组件单测称作真实出站绑定。原34项及Phase0—3A历史保留。Phase3B BLOCKED，整体PARTIAL，NEXT_PHASE_AUTHORIZED:NO。


## Phase 3B continuation: unblock addendum (2026-09-27)

ADR-028 amended: same USD0.60 grant and USD0.48 normal ceiling; official capacity bound C=1,048,576, original O=2,000, USD0.3169728 per request. Native installed adapter serializes, separate auth component reserves and binds actual HTTP. One explicit env reference, hidden local TTY entry, whitelisted children. No official model call without configured credential. Local HTTP and crash evidence are separate from official model quality. Earlier failures, all 34 parent criteria and SQLite UNKNOWN retained. No Phase4/push/publication.


## Phase3B 启动故障修复（2026-09-27）

保留用户已输入密钥但尚未发送的真实失败。原生 tools.execute 使用 value.data，事件回放使用 meta.result.data，不从可能截断的展示文本反序列化。测试驱动仍复用宿主原生循环；完整本地 fixture 排练通过不能替代官方模型验收。原批准模型、冻结计划、原账本与预算保持。产品源码未改，不重新打包。证据：audit/phase3b/continuations/20260927T124908Z-recovery/repair-evidence.json。


## Phase3B 真实调用后修复与保守收口

保留17次官方成功HTTP与完整工作流失败的区别。中文IPC按完整有界字节解码，原生工具结果从同session的结构化value取得，研究历史投影为显式有界索引，保留权威记录。实际代码变更生成.10并经真实安装/本地fixture/浏览器验证，官方复测NOT_RUN。原第18笔U预留不修改；P3B05冻结次数不放宽；不以密钥缺失掩盖预算与次数限制。

证据：audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/adjudication.json；audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/engineering-results.json。


## Phase3B 空证据前置保护（2026-09-27）

Reviewer没有原始证据时保留失败并阻止空请求，而不是花费预算得到“没有材料”的响应；独立后续测试继续受原次数/预算门控制。仅调度器变更，不重打插件包、不用fixture提升科学质量结果。

证据：audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/reviewer-guard-20260927T141538Z/result.json。


## Phase3B GPT交接收口（2026-09-27）

已按用户明确委托代发/读取指定GPT对话。其回复作为技术建议，不替代用户授权。第18笔形成附假设的客户端未发送判定，仅提案不释放；正常次数按预留计数，06余14。补修无原始证据与无有效Review不得发送依赖请求。纠正标签契约不明确的归因，原JSON错误和失败保留。

证据：audit/phase3b/continuations/20260927T124908Z-recovery/live-followup/relay-20260927T143300Z/result.json。


## Phase3B 补充授权下的修复续行（2026-09-27）

用户在当前对话明确批准指定第18笔人工核账、修复调用重新分配及公开输出格式。对照旧.9包、身份、金额、原账本和附件后，追加批准/核账/释放三事件，一次性释放USD0.316972800。原UNKNOWN行、usage=null、历史事件和18个请求槽位完整保留。不是供应商账单确认，不扩展为其他U的自动释放规则。

原USD0.60、正常USD0.48、80条记录和完整容量预留不变；补充授权激活作为独立事件。新请求绑定case/role/task/sample/repetition/config；旧case限额仅对带有效补充身份的新修复调用放宽。修复配置公开五个assessment枚举和必需JSON字段，金标准与评分器仍不外发。

产品从.10修至.14：Reviewer空证据与缺复跑拒绝；原始JSON指针定位保留；工具参数和结果说明补全；新增research schema3.1支持真实审查记录，schema2.0和历史3.0不改；报告和界面不再固定宣称模型未运行。首次.11的schema连接错误、.12的定位拒绝及浏览器选择器失败均保留；修复后当前包真实安装、工具/内核、ReviewRecord、新ClaimRevision、重启浏览器、卸载重装通过。模型响应是明确标记HTTP替身，这些是工程证据。

新启动器按冻结配置和持久任务状态续行；完成/失败/不确定任务不自动重发，取消最后执行。官方修复验收尚未开始：当前准备检查PASS，获批认证组件在非交互环境返回CREDENTIAL_REQUIRES_LOCAL_TTY；未新增预留或官方请求。仅需用户在本地终端隐藏输入。SQLite历史问题仍UNKNOWN，原34项不升级，Phase3整体PARTIAL。

证据：audit/phase3b/continuations/20260927T151458Z-repair/reconciliation-applied.json、configuration.json、local-results.json、credential-boundary.json。

## Phase4/5 续行决定（2026-09-28）

最新直接用户指令授权后续阶段；保留已有预算、数据和发布边界。将可选领域能力放到独立原生addon，冻结的核心.14、提示、测试身份与Phase3B profile不变。addon的4.0记录命名空间不替换核心执行schema2.0/科研schema3.x。远程transport保持禁用；纯Slurm参数和模拟调度状态不算live。先做可独立的工程交付，模型、领域专家、远程和独立用户缺口不掩盖。具体实现与证据见PHASE4_SUMMARY/PHASE5_SUMMARY。GPT三次技术咨询只用于诊断，未授予预算/主机或改变验收标准。
