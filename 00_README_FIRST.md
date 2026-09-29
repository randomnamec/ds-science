# DSH Lab Science：科研 Harness 插件设计包

版本：0.1-design · 编制日期：2026-09-26 · 状态：PROPOSED

这是项目设计、候选契约和 Codex 执行任务书，不是已开发完成的插件，也不是 Claude Science 或 GPT-Rosalind 的源码发行包。

## 使用方法

把本目录放在 Codex 可以访问的新项目目录中。先发送 `07_CODEX_PHASE0_PROMPT.md` 的完整内容，并指定本目录。Codex 应先阅读 `06_CODEX_MASTER_PROMPT.md`，按 Phase 0 进行公开来源与本机只读盘点，完成后停止，提交原生插件与复用路线建议。后续逐阶段指令在 `08_EXECUTION_PHASES.md`。

不要先全量复制 ~/.claude-science、~/.codex 或 ~/.dsh，不要覆盖全局配置，不要把用户的 API Key、Cookie、聊天历史或研究数据打进源码。

## 文件导航

- `01_PRODUCT_BRIEF.md`：产品目标、用户体验、首版边界。
- `02_ARCHITECTURE.md`：插件、计算、证据、科研状态与审查架构。
- `03_SOURCE_AUDIT.md`：源码阅读、安装包盘点和设计提取方法。
- `04_TOOL_CONTRACTS.md`：本项目拟定工具及内部领域契约。
- `05_ACCEPTANCE_PLAN.md`：可运行验收与科学可靠性检查。
- `06_CODEX_MASTER_PROMPT.md`：总任务书。
- `07_CODEX_PHASE0_PROMPT.md`：首次可直接发送的启动指令。
- `08_EXECUTION_PHASES.md`：阶段交付与后续授权指令。
- `09_SECURITY_AND_REUSE.md`：隔离、隐私、授权、第三方来源策略。
- `10_DSH_EXTENSION_MAP.md`：已核实的上游扩展点及本机待验证映射。
- `SOURCES.md`、`SOURCE_INVENTORY.json`：此次核验的资料与限制。
- `ACCEPTANCE_POLICY.json`：拟议验收策略，不是自动生效的权限配置。
- `PROJECT_STATE.json`：初始状态，不代表任何阶段已完成。
- `schemas/science-record.schema.json`：本项目记录格式候选稿。
- `examples/records.json`：明确标注为合成样例的结构验证数据。
- `DESIGN_PACK_VALIDATION.md`：设计包自身的格式检查，不是插件测试。

## 目前已经核实与尚未核实

已经核实：公开产品资料、DSH 架构与工具文档、OpenAI 科研插件 README/manifest/router，以及社区 dsh-science 部分源码。

尚未核实：用户当前电脑上的版本、安装路径、许可附文、DeepSeek 模型配置、连接器权限、DSH 与社区插件的实际兼容性、端到端科研效果。

所有设计指标都是拟议验收目标，不是已实现性能。不要把 PROPOSED 自动改成 APPROVED。首次任务中用户发送 Phase 0 指令，只授权该阶段；正常实施阶段的审批按 `08_EXECUTION_PHASES.md` 执行。
