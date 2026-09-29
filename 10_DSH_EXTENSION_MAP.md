# DSH 扩展映射：已读文档与待验证实现分开

核验日期：2026-09-26。以下是官方公开文档当前展示的接口，尚未在用户本机运行，不等于锁定兼容契约。编码前必须记录实际 commit 并重核类型/测试。

## 已见于官方文档的扩展点

- 原生 bundle/profile：package.json 的 dsh.bundle / dsh.profile 与 cordis.patch.yml。
- 模型调用：ctx.llm；请求阶段有 agent/request 等扩展点。
- 模型工具：ctx.tools.register、defineTool；工具参数与 canonical output 分离。
- 工具策略：tools/pre-execute、tools/execute、tools/post-execute，以及 final deny guard。
- 宿主科学上下文：agent.inject，下一次被允许的 request 可见；不是自动唤醒机制。
- 会话：SessionEvent / session/event；持久状态与 live events 分开。
- 长任务：ctx.jobs；job lifetime 与一次 foreground tool call 分开。
- 子代理：ctx.subagents，多 provider；主产品不需要自行包装 shell 冒充子代理。
- 沙盒/进程/文件系统：ctx.sandbox、ctx.subprocess、ctx.fs 及其能力边界。
- UI：client plugin 根据会话工具事件和持久 meta 呈现；不能假设 host presenter 会自动变成 Web 卡片。

依据：S04、S05、S06、S07。

## 适配表

Project/Evidence 服务：插件自有领域服务与事务存储；关联宿主 session/tool call，不复制对话引擎。

Execution 工具：defineTool canonical result + 受控 worker；尊重 cancellation；参数二次校验路径、配额和跨字段约束。

Long run：使用真实 ctx.jobs 挂接；远程恢复状态另有 durable receipt。验证宿主重启后哪些状态仍可恢复。

Reviewer：通过真实 subagent provider，或显式声明串行隔离实现；不虚构 provider 安装和权限。

Science mode：agent preset 用于专属 persona；公共工具与项目设置放 bundle。验证 scope，不污染其他会话。

UI：至少在 Web 中做一次浏览器 E2E 和 session replay，验证 fallback/错误状态。

## 必须由 Phase 0/1 解决的事项

1. 当前机器 DSH version、node/pnpm、实际 profile、插件 API 是否与文档一致。
2. bundle 的 install/remove 行为、依赖和子路径 exports。
3. event hooks 的顺序、错误语义、取消、上下文日志要求。
4. 背景 job 与跨重启恢复边界，远程 job 对账责任。
5. 原始结构化 result 是否进入会话日志，哪些必须额外持久化；禁止假设全部可从聊天恢复。
6. 自定义 worker 不能绕过宿主权限；必要内部存储 I/O 与科学文件 I/O 分别明确 ADR。
7. 反馈、telemetry、session-log contributor 的配置与数据出口；科学 profile 的收紧方案。
8. 社区 dsh-science 对旧接口/本地 fs/版本硬链接的使用是否需要调整。

任何无法确认的接口记录 UNKNOWN 与最小测试计划。不能根据其他项目经验杜撰一个“很像”的 DSH 函数签名。
