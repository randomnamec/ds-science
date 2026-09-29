# DSH 扩展点验证

2026-09-26，Asia/Shanghai；证据获取时间以 EVIDENCE_MANIFEST.json 为准。

基线：官方 `477b4f420553e8a52c2fbccc464d7561b239c443`（root package 0.1.7-rc.2）。本机实际 CLI 0.1.1-rc.2。**本轮完成静态验证，未做编译、boot、install/uninstall 或运行兼容测试。** 下表严格区分 SOURCE_VERIFIED（类型/实现已见）、DOC_VERIFIED（官方文档已见）与 RUNTIME_NOT_RUN。

| 扩展点 | 固定提交证据 | 本项目映射 | 验证等级/必须补测 |
|---|---|---|---|
| Bundle/profile | [架构](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/docs/architecture.md#L15)；[profile](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/app-boot/README.md#L45) | 独立 npm bundle + 科研 profile/preset，`dsh.bundle.patch`、`dsh.profile.bundles` | DOC_VERIFIED；P1 从打包产物在临时 DSH_HOME 安装，不改主循环 |
| 版本声明与准入 | [manifest](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/util/package-manifest/README.md)；[peer gate](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/app-boot/README.md#L52) | 显式 `@deepseek-ai/dsh*` peer 范围，精确预发布版本 | DOC_VERIFIED；`engines.dsh`/manifestVersion 仅声明，真正准入用 peerDependencies；缺 peers 不证明兼容 |
| 工具注册 | [register()](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/tools/src/index.ts#L1063) | `ctx.tools.register()`；插件卸载撤销 effect | SOURCE_VERIFIED；P1 查工具出现/移除与泄漏 |
| defineTool 输入/输出 | [defineTool](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/tools/src/schema.ts#L554)；[ToolDefinition](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/tools/src/index.ts#L213) | 公共 canonical JSON 与 render 分开，模型字段二次约束 | SOURCE_VERIFIED；P1 非法输入/输出、抛错、空结果不伪装成功 |
| 执行策略与观察 | [events](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/tools/src/index.ts#L142)、[guard](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/tools/src/index.ts#L1126) | pre → guard → execute → post，最终 tools/result；科学策略不可被后续 allow 抵消 | SOURCE_VERIFIED；同步 guard 返回 reason 拒绝，异步授权用 pre；P1 负例确保 executor 没被调用 |
| 取消 | [execute contract](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/tools/src/index.ts#L226) | `exec.signal` 传递到 I/O/worker，取消后等清理 | SOURCE_VERIFIED；宿主不能硬杀同进程 JS，不能据此宣称资源隔离 |
| 模型/上下文 | [request/context flow](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/docs/architecture.md#L91) | `ctx.llm` 与 agent/request；`agent.inject` 供下一次获准请求 | DOC_VERIFIED；注入不自动唤醒，模型可见内容须可从日志还原 |
| 会话/科学状态 | [session log](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/docs/architecture.md#L120) | SessionEvent/session/event 为宿主日志，自有记录引用 session/tool_call | DOC_VERIFIED；另存业务记录。canonical value 默认不等于持久原始结果，不能指望从聊天恢复完整数据 |
| Job | [lifetime](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/jobs/jobs/README.md#L36) | `ctx.jobs.start`，owner/controller、任务信号与前台调用信号分离 | DOC_VERIFIED；进程内 job 随宿主消失，跨重启作业另做 durable receipt/对账 |
| Subagent | [providers](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/subagent/README.md) | 默认 fresh in-process DeepSeek reviewer/worker；不启用 Codex/Claude 外部 provider | DOC_VERIFIED；P3 实际创建后才称独立审查，记录预算/深度/并发 |
| FS/进程/沙盒 | [capability table](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/docs/architecture.md#L149)；[安全限制](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/SAFETY.md) | 科学 I/O 经 ctx.fs，执行经 ctx.subprocess/ctx.sandbox 或受控 worker | DOC_VERIFIED；本轮未验证具体 worker binding；不能用 node fs/spawn 绕过，也不能假定 plugin host 进程已沙盒化 |
| Web client | [Web Client presentation](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/docs/cookbook/adding-a-tool.md#L108)；[client modules](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/client/modules/README.md) | dsh.client、browser client export、`tool.call.toolview` keyed slot；读取 raw events/meta | DOC_VERIFIED；presentCall/presentResult 不是 Web renderer；P1 真浏览器渲染、重放和损坏 metadata fallback |
| 安装/卸载 | [manager](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/plugin-manager/README.md) | `dsh plugin --profile ... add/remove` 的原生管理面 | DOC_VERIFIED；安装会运行包管理器，移除可能部分失败；P1 验证 tarball 真安装、清理和恢复 |
| 数据出口 | [session-log](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/session/session-log-deepseek/README.md#L28)；[OTel](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/session/session-telemetry-otel/README.md)；[base composition](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/bundle/base/cordis.patch.yml) | 科研 profile 显式关闭 session-log contributor 与 OTel capture，并审计 feedback/模型/connector/其他出口 | DOC_VERIFIED；这是上游默认，不是用户当前配置；P1 用捕获请求/阻断外网验证，不能只看一个 telemetry 开关 |

## 已纠正的设计假设

1. `science_doctor`、`science_project_open`、`science_execute` 等全是本项目候选工具名；没有一个因此被标为 DSH 原生 API。
2. Jupyter、IRkernel、Python worker、SQLite、项目 scope 设计均尚未验证集成；不因 schema 合法而冻结实现。
3. 模型输出可结构化，但工具输出的 canonical value 与持久日志/UI metadata 是不同渠道；必须设计自己的持久 evidence/receipt。
4. 正式 DSH 源码与本地旧版不同，第一兼容目标建议选固定 0.1.7-rc.2 源码；不承诺向下兼容 0.1.1-rc.2。
5. 安装的 Host 插件以宿主权限运行。原生 tools guard 不能约束任意恶意同进程代码，因此发布可信插件与科学 worker 隔离都是必要条件。
6. 本次 client-modules 候选路径两次 404 已记录，通过目录查询确认实际 `packages/client/modules`；不能从设计候选路径直接下结论。

## Phase 1 最小验证实验（待授权）

固定源码 SHA、包锁与 Node/pnpm → 在隔离开发环境构建受审包 → 生成唯一 tarball 和 hash → 临时 DSH_HOME/profile 原生安装 → 真宿主 boot → 实际注册并调用 doctor/project_open/合成文件指纹工具 → 正常/失败/拒绝/取消输出与事件 → 浏览器卡片及重放 → 卸载与再次启动 → 对比原配置和进程清理。

免费离线可完成 host/tool/UI 验证；若工具请求由 fixture provider 发出，标记 MODEL_MOCK，真实宿主/执行器维度单独标记 HOST_INTEGRATION_PASS。DeepSeek 真实 tool calling、usage/流式/重试能力保持 NOT_RUN，留待有预算的 Phase 3。不能把这一模型替身测试写作 LIVE DeepSeek PASS。
