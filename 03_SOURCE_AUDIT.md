# 来源审计与“拆包”方法

## 目标

拆解真实可获得的组件及设计，不以“找到全部闭源源码”为前置条件。每个来源只回答：拥有何种材料、可以研究到哪一层、能否合法复用、哪些机制值得独立实现。

## 来源层级

A：官方公开仓库与文档，记录 URL、commit、文件路径和具体实现证据。

B：用户合法安装目录中的 manifest、公开脚本、配置结构与插件。先检查许可附文和文件元数据，再在允许范围内只读检查；不要复制私有研究项目、会话、密钥和第三方资产。

C：常规用户操作能观察的输入输出、导出格式和工作流程。正常使用即可做行为比较；不绕过认证或访问内部接口。

D：未知来源反编译、泄露 prompt、抓取的私有代码。不得纳入代码基线或转述为官方设计事实。

## 当前可确认的起点

- `deepseek-ai/deepseek-harness`：原生插件主底座，MIT，开发预览。
- `openai/plugins` 的 `plugins/life-science-research`：README/router/manifest 可读；本次 manifest 标为 Proprietary，不能当作 MIT/Apache 代码包。
- `anthropics/life-sciences`：技能与 MCP marketplace，不等于完整 Claude Science；第三方服务需分别核查。
- `biociao/dsh-science`：社区 MIT 候选，已有状态/成果/远程计算；先兼容测试再决定复用。
- `synthetic-sciences/openscience`：独立开源科研工作区候选，顶层 Apache-2.0，不是 Claude Science 官方源码；组件、第三方 skills 与 prompt 来源单独审计。
- `openai/codex`：CLI 代码参考，不等于 GPT-Rosalind 模型或全部 Workbench 源码。

## 本机盘点限制

用户此前提到 ~/.claude-science、~/.codex 和 DSH 安装环境，这些只是搜索线索，不是当前机器的已验证事实。检查存在性、入口、版本、git remote、工作树状态后再给结论。

先列目录、文件类型和大小，采用 allowlist 内容阅读。默认单文件读取上限 1 MiB、最多 200 个文本文件、文本总量 25 MiB，达到上限给索引和原因，不静默遗漏。

排除 conda/pkgs、node_modules、.git/objects、模型权重、cache、日志、研究原始数据和备份。符号链接不默认跟随；二进制先仅盘点元数据。不要全目录递归加载或生成巨型上下文快照。

不读取 auth.json、Cookie、token、.env 的值。只记录配置键名与是否设置；DSH --dump-config 等输出也可能含敏感值，必须先确定安全的脱敏采集方案。

## 逐模块提取表

每项记录：SourceRef、commit/path/line、公开事实、推断、设计原则、适用需求、授权结论、重用方式、最小验证实验。

建议覆盖：agent 主循环、技能发现、tool schema、执行边界、内核、环境、任务恢复、来源、成果、reviewer、UI、错误、预算、测试。

不能把 README 自称能力写成已跑通；不能把代码中有函数写成当前版本兼容。

## 三条阅读轨

DSH 轨：AGENTS.md → architecture → tool-authoring → session/jobs/subagent → bundle/client 扩展。

科研行为轨：Claude Science 文档和合法可见 UI；OpenAI 插件说明和 router；重点提取用户体验与数据流，不复制表达性 prompt。

社区代码轨：dsh-science 的 research-loop/artifact-registry/remote-compute/core 与 tests；OpenScience 的架构、权限、kernel 与 provenance 实现，同时追溯依赖来源。

## 复用决策

对每个组件给出 REUSE_AS_DEPENDENCY / ADAPT_WITH_NOTICES / REIMPLEMENT_FROM_PUBLIC_SPEC / OPTIONAL_USER_INSTALLED / EXCLUDE。

复用必须满足适配当前锁定 DSH、可卸载、权限不被绕过、有测试、许可可确认。任一不满足时只阻断该组件，继续其他独立工作。

审计先做一轮公共检索与本机有界盘点。没有证据则标 UNKNOWN，不无期限搜索，也不要求用户证明公开 MIT 文档可以阅读。
