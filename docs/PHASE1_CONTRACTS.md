# Phase 1 实际契约与上游映射

版本：插件 0.1.0-phase1.2；wire schema 1.0；仅 DSH 0.1.7-rc.2 / commit `477b4f420553e8a52c2fbccc464d7561b239c443`。机器可读契约在 `contracts/phase1-v1.json`，由实际 `src/contracts.mjs` 生成；原 `science-record.schema.json` 仍是后续设计，未冻结为运行记录。

|工具|输入|成功输出 data|失败和限制|
|---|---|---|---|
|science_doctor|`{}`|实际宿主/插件版本、检查时间、当前会话项目 ID、access(W_OK)、FS 服务存在性、启动策略标签、未实现能力|不探测网络或模型；可写性是 access 检查，不保证未来写成功；服务存在不代表完整健康；策略标签不是独立隔离证明|
|science_project_open|`{project: "A"}`，仅启动配置 alias|持久 project_id、alias、revision=1、bound_to_session=true|宿主会话 `header.cwd` 必须匹配授权 root；不接受模型传入新 root；不同会话无“最近项目”回退；重复/重启 ID 一致|
|science_file_fingerprint|`{project_id, relative_path}`|项目、相对路径、真实 bytes、SHA-256、起止时间、duration_ms、stability|默认≤16 MiB；测试配置64 KiB；仅普通文件；不返回内容、不扫描目录；不接受 sha256 输入；拒绝所有 symlink|

成功 envelope 是 `{schema_version:"1.0",status:"ok",data,warnings}`。三个工具均有 `additionalProperties:false`，字符串必须非空、≤1024；模型传入额外摘要不能成为执行结果。失败使用原生 HarnessError/ToolResult（`message.isError:true`），不造 `status:ok` 空值。测试 PASS/FAIL 与产品 envelope 分层。

主要错误码：SCIENCE_INVALID_ARGUMENT、SCIENCE_PROJECT_DENIED、SCIENCE_WORKSPACE_MISMATCH、SCIENCE_PROJECT_NOT_BOUND、SCIENCE_PROJECT_MISMATCH、SCIENCE_PATH_DENIED、SCIENCE_SYMLINK_DENIED、SCIENCE_NOT_REGULAR、SCIENCE_NOT_FOUND、SCIENCE_PERMISSION_DENIED、SCIENCE_TOO_LARGE、SCIENCE_FILE_CHANGED、SCIENCE_CANCELLED、SCIENCE_TIMEOUT。宿主可在调度前以 ABORTED_BEFORE_DISPATCH 拒绝，或以其 TIMEOUT/ABORTED 规范结束；原始执行结果和事件留在测试证据中。文件错误不输出底层绝对路径或异常栈。

## 已验证接口

以下链接全部固定 commit，不把 master 或候选接口作为已验证依据。

|本项目绑定|上游文件与实际证据|
|---|---|
|原生 bundle 清单与补丁|[profile.ts](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/app-boot/src/profile.ts)，产品 package.json 的 `dsh.bundle.patch`；干净 profile 的 tarball add 和实际启动|
|工具注册、schema、输出、timeout、effect 清理|[tools/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/tools/src/index.ts)，`ctx.tools.register` / `output.schema,render,presentationMeta`；真实发往 scripted adapter 的 tools 数组与契约逐项相等|
|科研作用域|[agent-preset](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/preset/agent-preset/src/index.ts)，research preset 下 persona+tools；standard 对照无 science 工具|
|会话归属|[session](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/core/session/src/index.ts)，实际服务名为 `sessions`，通过 `get(id).header.cwd` 校验|
|文件能力|[fs](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/fs/fs/src/index.ts)，ctx.fs.lstat/resolve/contains/stat/readBytes；原生真实文件字节；Node crypto SHA-256|
|真实取消|[session-controller](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/api/session-controller/src/index.ts)，controller.cancel 与浏览器 Stop generating；原生 AbortSignal 传到 readBytes，ReadStream close 被观测|
|UI 与历史|[GenericToolCard](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/client/ui-tool/src/client/tool/toolviews/GenericToolCard.tsx)，通用卡消费持久 `tool/result.data.message` 与 meta；无需项目客户端包或 host presenter 冒充 Web|
|停用/卸载|[plugin-manager](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/plugin-manager/src/index.ts)，setBundleEnabled 与真实 CLI remove；停用后 service 消失、已活跃科研 agent 工具清零|

元数据是可选显示增强；通用卡不解析本插件的专用 schema，使用持久结果文本。因此插件卸载后仍能显示旧记录；没有为未来未知 schema 编造语义解释。已验证缺失插件的通用降级，未专门注入损坏的 DSH journal（不声称覆盖任意上游日志损坏）。

## 文件稳定性与存储边界

逐个 lstat 路径分段并拒绝 symlink，校验 backend containment、类型、大小；读取后再次检查文件/父目录版本、目标身份及字节数。实际变化测试返回 SCIENCE_FILE_CHANGED。读取成功只声明 METADATA_CHECKED_NOT_SNAPSHOT。不能把它当作不可变快照，不能证明抵御同一用户权限攻击者在检查间隙的持续路径置换；强 descriptor-relative/worker 隔离是后续安全工作。

项目元数据与 session 绑定只写专属 stateRoot；文件名采用 root/session hash，内容没有原始科研数据。新建使用 exclusive + O_NOFOLLOW，读取仅普通单链接小文件（≤4096字节）；写入后 fsync。此最小存储没有完整数据库事务、迁移、跨进程并发恢复保证；部分写入失效时拒绝，不静默重建身份。卸载保留元数据和历史。
