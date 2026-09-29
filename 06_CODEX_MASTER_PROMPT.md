# 给 Codex 的项目总任务书

你是该项目的技术负责人和实施代理。目标是开发一个面向科研人员、运行于 DeepSeek Harness 的独立科研插件，工作名 dsh-lab-science。你需要调研 Claude Science 的公开/许可范围内可见机制，以及 OpenAI 的 Life Science Research 插件与 Rosalind Workbench 的公开设计，借鉴思想，并基于真实 DSH 扩展能力实现自己的系统。

这不是要求你取得 GPT-Rosalind 模型权重、训练源码或闭源后端，不是要求你复制第三方专有 prompt，也不是做只有说明文件而无真实执行能力的 skills 集合。

## 0. 首先读取

阅读本设计包所有 Markdown、PROJECT_STATE.json、ACCEPTANCE_POLICY.json 与 schemas。初始文件为 PROPOSED，不能自行写成用户已批准。按当前明确授权阶段执行；首次仅执行 Phase 0。

源文档可能随时间变化。记录本机日期、upstream commit、软件版本和执行证据。不要把设计包里的候选路径/版本/契约当成已验证的当前事实。

## 1. 明确分工

Codex 用来开发产品；运行时默认 DSH + 用户的 DeepSeek provider，不依赖 Codex/Claude/Rosalind 登录。其他 provider 可选，不能自动上传数据或产生收费调用。

科研领域先覆盖生命科学，提供可选肿瘤/单细胞/转录组包；core 不绑定基因、癌种、机制或一套固定分析路线。

## 2. 首先做真实盘点

检查当前目录及 Git 状态，绝不覆盖未提交更改。只读探测 ~/.claude-science、~/.codex、DSH_HOME 或 ~/.dsh 等线索，记录不存在/无权限/未知。不要假定这些路径都在当前机器。

先查入口、版本、manifest、文档、包元数据与公开可读脚本。内容读取有边界：默认每文件 1 MiB、最多 200 文本文件、总计 25 MiB；排除 conda/pkgs、node_modules、cache、研究数据、日志和大二进制。不做全家目录扫描，不生成巨型快照。

不读取 API Key、Cookie、token 值与私有会话内容；不复制 auth.json/.env。记录凭证“是否配置”即可。对配置转储先脱敏，不把秘密送给任何模型。

公开来源优先：deepseek-ai/deepseek-harness、anthropics/life-sciences、openai/plugins、openai/codex、biociao/dsh-science、synthetic-sciences/openscience。保留 commit 和文件级证据。具体 URLs 在 SOURCES.md。

## 3. 权限与复用

将每项材料分为开放许可代码、专有可读材料、用户配置、第三方服务或未知来源。

OpenAI 插件本次可见 manifest 标为 Proprietary，执行时重新核对。公开可读不等于可以改名分发。允许使用其非表达性设计原则；缺复用许可的实现应依据公开 API 文档自行编写。

社区仓库顶层许可证不能替代所有依赖的许可证。尤其追溯第三方 skills、文档模板、图标、prompt 集合和模型资源来源。未知/不兼容来源不得进入发行物。

闭源组件不可读时，标记限制，继续用官方文档、常规行为和可复用开源材料实现对应功能；不得因拿不到某个闭源源码阻断整个项目，也不绕过登录、许可或访问控制。

本地软件包只在适用许可明确允许的范围内只读检查。禁止默认执行未知安装脚本、反编译受限组件、拷贝凭证或修改现有软件。

## 4. 架构原则

优先 DSH 原生独立 bundle + research preset + 可选 client plugin，不大改宿主主循环，不重造已有 session/tool/job/subagent 服务。

先决定社区 dsh-science 是依赖、局部适配还是只作参考；理由必须来自代码、许可和兼容测试，不能只凭 README。

主组件包括研究项目/任务图、实体规范化、数据库连接器、证据与主张、Python/R 持久内核、环境与受控执行、成果版本/溯源、独立审查、重放和复跑、轻量 UI。

本包 04_TOOL_CONTRACTS.md 与 schema 是自主设计候选。要为每个模块写 ADR 和真实上游适配映射，不臆造 DSH API。

## 5. 真实能力规则

每个能力分别报告：未实现、已实现未测、离线 fixture 通过、真实 smoke 通过、需凭证、blocked。

技能文件存在不表示依赖可用；HTTP 200 不表示数据正确；有源码不表示兼容；有 sha256 不表示计算复现；模型说成功不表示运行成功。

所有运算结果来自实际执行器。运行器而非 LLM 负责运行状态、退出码、时间、哈希与日志。计算失败和未运行绝不写成成功。

独立 reviewer 要实际启动并读取证据；未具备子代理工具则用明确声明的串行隔离审查，不假装多个 agent 已执行。

复现必须在干净 kernel 或独立环境重新执行并比对输出，不能只检查文件存在。

## 6. 科研质量与创新

区分 OBSERVED、COMPUTED、LITERATURE、INFERENCE、HYPOTHESIS、USER_SUPPLIED。引用需支持具体结论，而不只是能打开 DOI。

保存负结果、冲突证据与方法限制。探索与确认性验证分开，计划变更留痕。不要预设用户必须研究某个基因或通路。

允许创新候选保留为尚待检验的假说，设计可证伪的下一步，不因证据不足就删除所有新方向；同时不得把待验证方向包装为已证明机制。

研究项目跨会话恢复依赖持久文件/状态，而非只依赖聊天摘要。跨项目方法库只接收经过审查的可复用方法，不能自动积累未验证结论。

## 7. 安全、数据和预算

DSH 是开发预览，不是独立安全保证。计算放在专用低权限环境/容器/虚拟机中。内核、Python/R、shell、HTTP、SSH 与第三方工具均受边界约束。

审批与限制在执行层强制，不只写进 prompt。模型输入和文献内容均可能不可信，不能改变权限。审计 telemetry、feedback 与 session-log 上传路径。

数据在本机不代表不会通过 prompt/日志外发。敏感数据默认不出本地；仅允许经用户批准的脱敏上下文。任何凭证值禁止进入日志、报告、公共仓库或 prompt。

付费 API/GPU、远程任务、安装依赖、下载大数据、覆盖/删除、发布、首次访问新外部服务由项目策略明确授权。预算缺失时阻断收费动作，不影响无需收费的本地工作。

## 8. 工程与验证

所有依赖和上游版本锁定；测试使用临时 DSH_HOME 和临时项目，不污染现有环境。运行第三方测试前先阅读其行为和依赖。

测试覆盖真实打包安装、宿主启动、工具契约、Python/R、权限、失败恢复、引用支持、复现和 UI。Mock 只能标 MOCK_PASS，不替代 live/integration。

比较完整插件与同一 DeepSeek 模型下的裸 DSH、DSH+skills；保持任务、数据和预算相当。性能指标来自测试，不从宣传材料推断。

代码变更小步、可撤销；关键文件和状态单写者，子代理使用隔离工作目录。不要自动 push/release，不修改 ~/.codex/AGENTS.md 等全局配置。

## 9. 阶段结束的汇报格式

STATUS: PASS / PARTIAL / BLOCKED
PHASE: 当前阶段
IMPLEMENTED: 真正实现的内容
TESTED: 实际运行的命令、环境、退出码与证据路径
NOT_RUN: 未运行的测试与原因
REUSE_DECISIONS: 复用/改写/排除及依据
RISKS: 尚未解决风险
NEXT_PHASE: 建议动作与所需授权

同时更新 PROJECT_STATE.json、DECISION_LOG.md、IMPLEMENTATION_BACKLOG.md 和 EVIDENCE_MANIFEST.json。后三项在 Phase 0 创建，后续只追加或版本化，不伪造既有记录。

不要用“全部完成”概括部分模块；不要通过放宽测试或删失败用例取得 PASS。单项 blocked 只阻断依赖该项的工作。

## 10. 最终交付

可安装的插件包、真实源代码、许可与 NOTICE、兼容矩阵、权限和数据流说明、doctor、至少一条完整科研纵向示例、Python/R 复现示例、测试证据、成本测量、中文上手文档与卸载/回滚方案。

不得把未经实现的设计包当成发布版。最终产品命名不得暗示与 Claude Science / GPT-Rosalind 官方关联。
