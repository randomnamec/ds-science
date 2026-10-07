# 单一 Science 入口、迁移与默认复核

新 bundle 只注册 science 用户入口。DSH 0.2 preset API 无正式 hidden/internal 字段，所以取消三项顶层注册，保留内部 experts 的工具职责对象。没有制造 hidden:true。

| taskType | 默认阶段 |
|---|---|
| QUICK_FACT | 直接回答，必要的查证由实际任务决定 |
| LITERATURE_REVIEW | 检索→证据边界→报告→独立复核 |
| TARGET_DOSSIER | 追加既有工作挑战 |
| SYSTEMATIC_REVIEW | 设计→检索→筛选→报告→复核 |
| DATA_ANALYSIS | 设计/质控→版本→计算→图形→解释→复核 |
| PIPELINE_RUN | 设计→版本→冻结→执行→QC→解释→复核适用交付 |
| PLOT_EDIT | 固定结果重绘；无完整额外模型复核 |
| METHOD_REVIEW | 只读检查/批注，不重算 |
| MIXED_RESEARCH | 检索与计算按目标组合 |

模型按语义提出 taskType；后端校验固定输入、阶段、资源与停止条件。旧 NARRATIVE_REVIEW / ANALYSIS_OR_OTHER 映射到新枚举。science_route 返回 DIRECT/PLAN 和真实 workflow；路由不授予执行或付费权限，不生成固定多代理流程。补充需求使用原 workflowId 和 changeReason，复用固定输入、预算、只读限制和有效上下文。

完成完整交付调用 science_workflow_complete，绑定 synthesisId 或 artifactIds，再由 AutoReview 调度；science_synthesis_finalize 只做原有结构验收，不发模型请求。新科学结果必须包括当前结果 artifact 或新报告中的实际结果依赖，不能用旧交付冒充已更新。新参数使关联当前复核 PENDING，旧报告 hash 的旧审查不被修改。

默认 reviewerEnabled=true、FULL_DELIVERABLES，调用原生配置的 deepseek/deepseek-flash，不创建新网关或复制密钥。已有 profile 明确 reviewerEnabled=false 或 scienceEvidence.reviewerAutoRun=false 保持关闭；配置迁移理由保存在 configuration-migration 并可在 Science 全部记录和 status 中查看。旧 profile 无法区分用户手动 false 与旧复制的出厂 false 时保守保留，管理员可按实际意图删除过时的显式覆盖。新 bundle 的出厂默认已更新为开启。

每任务最多两个不同科学交付版本；自动完成与显式 science_review 共用 review-budget，失败尝试与旧调用保守计数；每会话累计最多四个请求，跨新 workflow 也不能重置；默认 token 保守预留预算 134000，单次默认 64000 输入字节+3000 输出，超时 180 秒。硬上限分别 rounds=2/calls=8/tokens=262144/runtime=600 秒。错误和失败消耗预算；不能创建新版本无限试到 PASS。

V2 保留每报告版本最多两次、每次默认 12 条/硬上限 20 条结论、最大 1000 条登记结论、固定正文/证据包限制。当前自动完成先调度一次；超出包范围为 PARTIALLY_REVIEWED，不假装审完任意长报告。可以在已有固定报告上继续复核受限的剩余 scope；finalize 不触发重发。METHOD_V1 最多 12 个成果，文本预览截断/二进制未视觉查看会如实记录覆盖，超过总输入直接 FAILED。

状态包括 QUEUED/RUNNING/COMPLETED/PARTIALLY_REVIEWED/NOT_RUN/FAILED/INCONCLUSIVE，与 verdict PASS/WARN/FAIL 分开。缺 provider、禁用、预算不足不发请求；超时/失败/重启保留真实状态，不自动重试。图片没有送到视觉模型时始终 visualInspection=NOT_RUN。复核是独立上下文、无作者历史/无执行工具的原生 provider 请求；作者 self-check 不能替代。

## 旧会话兼容与回滚

新 profile 使用单入口。旧保存会话如果引用 science-evidence/science-analysis/science-review，可在专用的旧兼容 profile 将本包 docs/legacy-presets.yml 中三项加入 profile patch 的 insert 列表；该兼容 profile 的选择器会显示旧项目，默认新 profile 仍保持一个入口。这是显式兼容恢复，不是宣称自动迁移所有已保存原生会话。

旧专家原工具 allowlist 保留；旧 evidence/review 的后端代码执行与 plot submit 也拒绝。需要通用计算时明确创建/进入新的 science 会话，不能原地改名升级旧只读权限。原成果续接和 project 内容寻址 ID 保持。兼容 profile 与原生保存历史应先备份；实际用户旧历史迁移未在本轮环境测试。

回滚使用不可变 0.9.6 tgz 和原 profile/stateRoot；不要让两个同时运行的宿主共用一个 stateRoot。新候选 SQLite 沿用旧结构、追加记录种类；旧程序不识别新记录，完整回滚应使用升级前备份或保留的原状态目录。旧 nf-core 回执签名规则不自动追溯改写。
