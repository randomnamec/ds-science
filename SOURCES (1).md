# 已核验来源与使用边界

日期：2026-09-26。只整理自己的核验摘要与源地址，不重分发第三方源码。

所有浮动分支的 commit 目前未固定；由 Codex Phase 0 解析后记录。不能把下列资料当成本机安装现状。

## S01 · Claude Science 产品页

来源：Anthropic 官方产品文档

URL：https://claude.com/product/claude-science

核验：核对应用与模型区别、持久 Python/R、成果溯源、审查与本地计算。

限制：产品功能声明，不是本次实测；未取得完整应用源码。

## S02 · Claude Science 文档

来源：Anthropic 官方文档

URL：https://claude.com/docs/claude-science/overview

核验：核对产品入口及研究工作区定位。

限制：不能由使用文档推断闭源具体实现。

## S03 · GPT-Rosalind 官方介绍

来源：OpenAI 官方说明

URL：https://openai.com/index/introducing-gpt-rosalind/

核验：区分专用模型与公开科研插件。

限制：介绍页最初发布于 2026-04-16；访问条件以当前页面为准。

## S04 · DeepSeek Harness Architecture

来源：DeepSeek 官方仓库

URL：https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/master/docs/architecture.md

核验：核对 Cordis、bundle/profile、会话、工具、事件与扩展点。

限制：本次读取浮动 master 文本；commit 待 Codex 固定。

## S05 · DSH Tool authoring reference

来源：DeepSeek 官方仓库

URL：https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/master/docs/cookbook/adding-a-tool.md

核验：核对 defineTool、canonical output、cancellation、jobs 与 Web/host 展示分离。

限制：已静态阅读，未执行工具兼容测试。

## S06 · DSH base bundle

来源：DeepSeek 官方仓库

URL：https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/master/packages/bundle/base/README.md

核验：核对基础能力、插件分层、feedback/telemetry/session-log 说明。

限制：实际配置须按锁定版本验证，不能只根据默认声明推断用户环境。

## S07 · DSH subagent family

来源：DeepSeek 官方仓库

URL：https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/master/packages/subagent/README.md

核验：核对原生子代理 service 与 providers。

限制：可配置 provider 不等于用户已安装或已授权。

## S08 · DSH Safety

来源：DeepSeek 官方仓库

URL：https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/master/SAFETY.md

核验：核对开发预览与不能作为唯一隔离控制的说明。

限制：这是上游安全声明，不代表本项目已经完成安全审计。

## S09 · Life Science Research README

来源：OpenAI 官方仓库

URL：https://raw.githubusercontent.com/openai/plugins/main/plugins/life-science-research/README.md

核验：核对最少必要技能、实体规范化、可选并行、路由与综合。

限制：源码可读不等于开放许可；不要与完整 Rosalind 后端混淆。

## S10 · Life Science Research manifest

来源：OpenAI 官方仓库

URL：https://raw.githubusercontent.com/openai/plugins/main/plugins/life-science-research/.codex-plugin/plugin.json

核验：本次可见 version 1.0.3，license 字段为 Proprietary。

限制：是可见 manifest 字段，不构成所有材料的法律结论；执行时再核对许可附文。

## S11 · Life Science Research router

来源：OpenAI 官方仓库

URL：https://raw.githubusercontent.com/openai/plugins/main/plugins/life-science-research/skills/research-router-skill/SKILL.md

核验：核对分流、规范化、bounded subagent 与协调者职责。

限制：本设计包不包含该 skill 全文或代码拷贝。

## S12 · Anthropic life-sciences

来源：Anthropic 官方仓库

URL：https://github.com/anthropics/life-sciences

核验：核对其为 marketplace/skills 而非 Claude Science 整体代码。

限制：各 MCP 服务器由各提供者授权，须逐项审计。

## S13 · Anthropic marketplace manifest

来源：Anthropic 官方仓库

URL：https://raw.githubusercontent.com/anthropics/life-sciences/main/.claude-plugin/marketplace.json

核验：核对插件、技能与服务的组织方式。

限制：列出插件不表示其远端服务代码都在仓库中。

## S14 · Community dsh-science

来源：社区仓库

URL：https://github.com/biociao/dsh-science

核验：README 声明 MIT，已有状态、成果溯源、远程计算等候选实现。

限制：非官方；README 测试数字未由本次实际复跑；兼容性待测。

## S15 · dsh-science artifact registry

来源：社区源码

URL：https://raw.githubusercontent.com/biociao/dsh-science/main/engines/artifact-registry.mjs

核验：静态检查了版本归档、SHA-256、硬链接及输入缺失处理。

限制：静态检查不等于已复现漏洞；需要不可变性、缺输入与复跑测试。

## S16 · OpenScience README

来源：社区仓库

URL：https://raw.githubusercontent.com/synthetic-sciences/openscience/main/README.md

核验：顶层 Apache-2.0；科研工作区、kernel、权限、技能与第三方来源声明。

限制：组件授权各不相同；不能整包默认可复制。不是 Claude Science 官方项目。

## S17 · OpenScience architecture

来源：社区仓库

URL：https://raw.githubusercontent.com/synthetic-sciences/openscience/main/ARCHITECTURE.md

核验：科研工作区的公开架构参考。

限制：只静态阅读，未安装运行。

## S18 · Codex LICENSE

来源：OpenAI 官方仓库

URL：https://raw.githubusercontent.com/openai/codex/main/LICENSE

核验：Codex CLI 仓库许可参考，Apache-2.0。

限制：CLI 许可不覆盖 GPT-Rosalind 模型或完整 Workbench。

## S19 · Rosalind 当前产品页

来源：OpenAI 官方产品页

URL：https://openai.com/rosalind/

核验：区分 Rosalind 品牌、GPT-Rosalind 模型和 Rosalind Workbench。

限制：产品功能/访问条件会变化，实施时重新核对。

## S20 · DeepSeek Harness 仓库

来源：DeepSeek 官方仓库

URL：https://github.com/deepseek-ai/deepseek-harness

核验：MIT、Everything is a Plugin、开发预览与破坏性变化提示。

限制：锁定实际 commit 与 package lock 后再安装或编码。

## 本机与源码获取限制

本次没有进入用户电脑，没有对 Claude Science 安装包或本机 Codex 插件进行拆包，没有取得闭源模型/后端源码，没有执行任何 harness 集成测试。部分 GitHub HTML 路径抓取失败，使用同一官方仓库的 raw 文本核验 README/manifest/router。没有把 URL 抓取失败解读为文件一定不存在。
