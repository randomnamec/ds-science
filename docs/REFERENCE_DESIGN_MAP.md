# 参考设计与能力地图

2026-09-26，Asia/Shanghai；证据获取时间以 EVIDENCE_MANIFEST.json 为准。

目标按“科研工作台的能力和边界”定义，不能把技能数、模型名或安装包数量当成对标达成。Claude Science 是围绕 Claude 的应用；GPT-Rosalind 是模型，Rosalind Workbench 是工作区；DSH 是宿主，本项目是其科研插件。公开规格可用于设计，但性能、内部实现、模型能力是否相当均 UNKNOWN，必须后续受控评估。[Claude Science 产品 FAQ](https://claude.com/product/claude-science)；[Rosalind 官方分层](https://openai.com/rosalind/)。

下表参考事实为 PUBLIC_DOC/PUBLIC_SOURCE；“本项目实现”一列是自主 PROPOSED 设计。全部产品功能目前未实现。

| 能力/设计思想 | 公开参考与边界 | 本项目实现、阶段与验证 |
|---|---|---|
| 自然语言科研入口 | [OpenAI README](https://github.com/openai/plugins/blob/1dc195897af4161d039b80d8471ec0a10c9bbc89/plugins/life-science-research/README.md) 与 [router](https://github.com/openai/plugins/blob/1dc195897af4161d039b80d8471ec0a10c9bbc89/plugins/life-science-research/skills/research-router-skill/SKILL.md)：先稳定实体、选最少来源、协调者综合 | 自主 router + 类型化 connector；小问题直接答，大任务再拆。Phase 3 测同名/物种/版本歧义与相反证据 |
| 可持续研究项目 | [Claude concepts](https://claude.com/docs/claude-science/core-concepts)：项目、session、项目权限与本地 memory 有区分 | 自有项目记录关联 DSH SessionEvent；恢复不依赖聊天摘要。Phase 1 建绑定，Phase 2 做事务与重启 |
| 计划、探索与检验 | [计划流程](https://claude.com/docs/claude-science/core-concepts)；Rosalind 页展示 NGS 输入检查→批准计划→运行→QC→下一问题 | 可修订任务图、探索/确认性标记、负结果和假说保留；批准计划不等于给任意代码/预算授权 |
| 持久 Python/R | [环境文档](https://claude.com/docs/claude-science/tools-and-environments)：持久内核有生命周期，包变更可能重启 | 每 project/agent/env 独立 kernel scope；正式产出导出全部代码/输入。Phase 2 两种真实语言分别验收 |
| 环境与算力 | 同上；[远程计算](https://claude.com/docs/claude-science/remote-compute-clusters) | 不把 R/Python 在 PATH 当作 kernel 就绪。Phase 2 锁环境；Phase 4 SSH/Slurm 作业身份、对账、取消 |
| 成果版本与代码链 | [Artifacts](https://claude.com/docs/claude-science/artifacts)：版本、代码、执行日志、环境、审查关联；日志是执行事实依据 | Executor 签发 receipt；不可变版本+来源链接，导出可复跑包。Phase 2 验证修改新版本不改变旧版本 |
| 独立 reviewer | [Reviewer](https://claude.com/docs/claude-science/the-reviewer)：检查引用/数字/计划与执行相符；不重跑，不保证方法选择正确 | 确定性校验+真正独立上下文审查。方法学审查单列；Phase 3 记录 reviewer 实际读取的证据 |
| 复现 | artifact 的“可复现代码”展示不等于本次执行重现；社区 [reproduce](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/artifact-registry.mjs#L533) 只给指引 | 独立 science_reproduce 在新 kernel 实跑，比较容差；Phase 2 C03/C04/C08，不能用 hash 代替重跑 |
| 权限分层 | [权限卡/沙盒](https://claude.com/docs/claude-science/core-concepts)：目录、代码、网络、connector、credential、远程动作有作用域 | 宿主单调 deny + OS/worker 边界；网络和 Python/R 路径都受限。Phase 1 验证最小闭环，Phase 2 扩展 E01/E02/E06 |
| 数据流与审计出口 | [数据文档](https://claude.com/docs/claude-science/how-claude-science-works-with-your-data)：本地数据仍可能经模型上下文外发 | DeepSeek 默认运行也须记录 prompt、工具结果、memory、telemetry、feedback、session-log 的出口。数据级策略另行强制 |
| 生物科研使用边界 | [overview](https://claude.com/docs/claude-science/overview) 的研究用途、非临床诊断；[Safeguards](https://claude.com/docs/claude-science/safeguards) 描述模型侧防护与组织访问范围 | 明确研究用途；不把换用 DeepSeek 等同继承 Claude 的防护/验证计划。危险操作/敏感数据边界需自有 policy，拒绝后不得自动换 provider |
| 连接器与技能分工 | [连接器文档](https://claude.com/docs/claude-science/connectors-and-skills)：数据访问和方法指引不同，数据许可仍独立 | 渐进加载自主技能；服务保证请求、限流、字段、来源及错误。Phase 3 先少量可靠垂直流程，后续扩大科学数据库覆盖 |
| 科学原生视图 | [Claude Science 产品页](https://claude.com/product/claude-science)：结构/序列/基因组/化学/PDF，图形迭代与写作 | 初版图/表/代码/报告；后续结构、序列、基因组、化学等可选 viewer。查看器必须对接成果版本与证据，不仅贴图片 |
| 分工与跨会话方法 | [Delegation/Memory](https://claude.com/docs/claude-science/core-concepts)；[DSH providers](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/subagent/README.md) | 仅需要时用同 provider 原生子代理；隔离上下文不是统计独立。方法库只收审查通过条目，用户能编辑/删除记忆 |
| 外部工具协作 | [Anthropic marketplace](https://github.com/anthropics/life-sciences/blob/e96556b637b56d6cc3a5ad33987009be9e60aa5c/README.md) 只编排 MCP/skills，不等于工作台 | API/MCP 可选、用户自行授权；不把商业绘图、OpenAI 或 Claude 登录变成 core 必需 |
| 可解释运行状态 | [OpenScience envelope](https://github.com/synthetic-sciences/openscience/blob/adf7cabfe8cebef3dcab20badb1cfa3c1dd2fd1b/backend/cli/src/science/provenance/envelope.ts#L5) 显式区分不可得原因；[run receipt](https://github.com/synthetic-sciences/openscience/blob/adf7cabfe8cebef3dcab20badb1cfa3c1dd2fd1b/backend/cli/src/runtime/runs.ts#L182) 处理中断 | doctor 与 UI 明示 NOT_RUN、AUTH_REQUIRED、UNKNOWN、失败和不可复現原因；严禁模型自报成功替代运行器 |

## 组件归属

DSH 负责模型接口、主循环、工具分派、SessionEvent、subagent/job、宿主权限与 UI 容器。本插件负责 Project/TaskGraph、Entity/Source/Evidence/Claim、Environment/Kernel、RunReceipt、ArtifactVersion、Review/Reproduce 与领域包。数据 API、科学软件、模型权重和远程算力各自作为可替换能力，不承担宿主职责。

这份能力地图保留“与 Claude Science 媲美”的完整方向。Phase 1 只证明插件底座；不能把它称作功能对等版本。组织 SSO/SCIM、跨设备治理、商业模型服务、全数据库覆盖是另需范围/服务授权的长期工作，不是将专有账号机制移植进 core。

## 社区组件拆解

- dsh-science：研究 manifest 与 artifact 注册便于起步；`research_review` 是记录写入，`artifact_reproduce` 是指导文本。远程 engine 直接使用 node child_process 和 fs，需重新接权限边界。其工具工厂已经声明 canonical output，不能错误描述成“全是旧 content blocks”。来源：[makeTool](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/core.mjs#L269)、[review](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/research-loop.mjs#L593)、[imports](https://github.com/biociao/dsh-science/blob/23767ab2f8d7bcf84a0820daa4c6ae79549da000/engines/remote-compute.mjs#L33)。
- OpenScience：artifact store、run 幂等/中断、kernel ownership 和 provenance availability 是可研究的实现。artifact store 用 Bun SQLite/自身 lease；kernel process 依赖 Bun FFI；permission 关联自己的项目/存储服务，直接搬入 Node/DSH 成本高。来源：[store](https://github.com/synthetic-sciences/openscience/blob/adf7cabfe8cebef3dcab20badb1cfa3c1dd2fd1b/backend/cli/src/artifact/store.ts#L1)、[process](https://github.com/synthetic-sciences/openscience/blob/adf7cabfe8cebef3dcab20badb1cfa3c1dd2fd1b/backend/cli/src/science/kernel/process.ts#L1)、[permission](https://github.com/synthetic-sciences/openscience/blob/adf7cabfe8cebef3dcab20badb1cfa3c1dd2fd1b/backend/cli/src/permission/next.ts#L1)。不把代码存在或注释宣称视为隔离实测通过。
- 公开宣传、社区 README 的测试数字、安装脚本内“等价于 Claude Science”等文字只代表作者描述，本审计没有采纳为功能对等证据。
