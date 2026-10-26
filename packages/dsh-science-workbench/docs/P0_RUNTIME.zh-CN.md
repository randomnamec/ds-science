# P0：运行记录、原生模型选择与 Prompt 留档

本轮将 Claude Science 的流程审计用于改进 ds-science。借鉴的内容是任务与模型请求分层、分块 Prompt、可恢复事件、调用依据留档和明确的完成状态。ds-science 继续使用 DeepSeek Harness 原生会话、模型服务、工具调度和计算执行器。

CSSwitch 只属于被观察的 Claude Science 环境。本实现不接入 CSSwitch，不修改其配置，也不为 ds-science 新建代理或模型协议客户端。

## 已实现的路径

```text
用户研究请求
  → DSH 原生会话与调度
  → session/event → RunJournal：请求、轮次、工具调用关联
  → DSH 组装当前 system / messages / tools
  → llm/stream 原生 waterfall
      → ModelRoutes：实际原生选模与配置版本
      → compilePrompt：输入边界、分块哈希、预算、清理后的快照
      → SQLite model.prepared 与内容寻址 blob
      → DSH 原生模型服务（默认策略为 DeepSeek）
      → 原样返回文本和工具增量
  → DSH 原生工具调度 → 既有本地 / SSH 计算与成果记录
  → 模型请求结束、会话轮次结束分别记录
  → 经过宿主认证的 JSON / SSE 查询
```

`RuntimeTrace` 在调用模型前写入请求依据；写入或预算检查失败时，当前调用失败。它不消费或执行不完整的工具 JSON，也不增加重试、第二套对话调度或隐式模型降级。

研究计划、数据来源、SSH 授权与作业、图形配方、成果版本和独立复核仍由项目已有模块管理。P0 新增它们上方的会话与模型运行记录；后续的 [P1 运行链路](P1_RUN_CHAIN.zh-CN.md) 已补齐原生工具、计算作业和成果的关联。

## 模块与接口

| 文件 | 接口 | 职责 |
| --- | --- | --- |
| `src/store.mjs` | `transaction(fn)` | 同步事务、嵌套 savepoint；记录与旧事件原子提交 |
| `src/runtime/journal.mjs` | `RunJournal` | 幂等受理、状态迁移、原生事件去重、顺序事件、模型请求 |
| `src/runtime/models.mjs` | `ModelRoutes`、`defaultSelection` | 原生选模优先级、DeepSeek 默认策略、模型预算与配置哈希 |
| `src/runtime/prompt.mjs` | `assemblePrompt()`、`compilePrompt()` | 有序指令组装、实际输入边界留档、大小限制 |
| `src/runtime/service.mjs` | `RuntimeTrace.install(ctx)`、`close()` | 接入 DSH 事件与 `llm/stream`，处理终态和服务卸载 |
| `src/runtime/http.mjs` | `runtimeHandler(ctx, service)` | 宿主认证、项目和会话隔离、只读 JSON / SSE |

对外导出为 `dsh-science-workbench/runtime`。服务通过 `science_status.runtime` 返回查询入口、默认策略和最近运行。

## 模型默认值与配置

Workbench 自身发起的调用默认使用 `provider: deepseek`、`model: deepseek-flash`；独立复核从同一默认策略取值。显式的 `reviewerProvider` / `reviewerModel` 继续优先。随包配置保留了显式 DeepSeek 复核设置。

主会话使用 DSH 已选的模型。已有会话选模、原生 prepared call 和宿主默认配置拥有实际选择权，留档层不会在流式中途替换模型。`modelRouting.default` 不修改 DSH profile 的全局默认，也不替用户保存模型设置；需要更改主会话模型时，使用 DSH 原生选模入口。原生 DeepSeek provider 的凭据与协议继续由宿主管理。

在现有 `science-workbench-service` 配置中可加入以下设置：

```yaml
modelRouting:
  default:
    provider: deepseek
    model: deepseek-flash
  routes: []
  prompt:
    maxInputBytes: 2097152
    maxSnapshotBytes: 8388608
```

`routes` 为已有原生 provider/model 增加预算和说明，不注册新 provider。例如下面的预算是配置示例，需要按实际模型能力确定后再采用：

```yaml
routes:
  - id: research-default
    provider: deepseek
    model: deepseek-flash
    displayName: DeepSeek
    logicalRole: research
    contextWindow: 32768
    maxOutputTokens: 1024
```

每次调用记录 `provider`、`model`、`nativeModelId`、`selectionSource`、`metadataSource`、预算和 `revision`。`nativeModelId` 是传给 DSH 的 ID；它不宣称已观察到服务端真实模型。原生接口没有独立提供的事实保持 `responseReportedModel: null`、`upstreamIdentity: NOT_OBSERVED`。本模块不接受 endpoint、代理、API key 等路由字段。

## Prompt 的实际组装与留档

主对话继续由 DSH 组装，Science 的科学约束、任务指导、工作区指导、绘图与完成规则来自现有 `src/prompts/` 和 Science persona。`scripts/workbench/sync-science-prompts.mjs --check` 验证 persona 与源模板一致。

独立复核 V1 / V2 已改用 `assemblePrompt({systemBlocks, messages, tools, ...parameters})`；它按顺序以换行拼接指令，保留传入的消息和工具对象。改动保持现有授权预览与实际请求文本一致。

`compilePrompt(options, route, limits)` 在实际 `llm/stream` 边界生成 manifest：

| 字段 | 含义 |
| --- | --- |
| `schemaVersion` / `compilerVersion` | `science-prompt-manifest/1` / `native-boundary/1` |
| `blocks[]` | 原生 system、每条消息、工具 schema 的有序内容、来源、信任标签、字节数和 SHA-256 |
| `parameters` | 实际传入的输出上限、温度、topP、推理强度、停止词 |
| `routeRevision` | 本次路由快照的哈希 |
| `canonicalInputHash` / `hashScope` | 清理后的规范输入哈希；作用域为 `REDACTED_CANONICAL_INPUT` |
| `input` | 序列化大小、字节预算、估算 token 及其计算来源 |
| `capture` | 清理位置、未捕获选项，以及未捕获 provider wire body / replay 的声明 |
| `templateInventory` | 随包指令哈希与精确子串匹配；匹配不证明执行过技能 |

默认输入限制为 2 MiB，快照限制为 8 MiB。超限在请求发送前报错；不在这里截断工具配对、当前消息或隐藏地摘要上下文。可选 token 预算采用 `ceil(serializedBytes / 2)`，标记为 `BYTE_HEURISTIC_UNVERIFIED`，不是模型 tokenizer 的精确计数。只有配置上下文上限并已知输出预算时，才执行该估算限制；最终上下文能力仍由原生模型服务决定。

清理后的快照仍可能含研究材料与可见会话文本，保存于既有私有 stateRoot；不应作为公开日志发布。专用 thinking / reasoning 块、opaque replay、toolHistory 和已知凭据字段不留存。字符串中任意格式的秘密不保证被自动识别。快照不等同于 HTTP 请求体，不能据此承诺字节级重放上游请求。

## 数据与状态约定

新增表位于原有 `science.sqlite`，通过 `runtime_schema` 管理增量版本，不改写旧 records 的 ID。数据库模式高于代码支持版本时拒绝打开运行层。

| 表 | 主要字段与约束 |
| --- | --- |
| `runtime_runs` | `id, project, session, request_key, body_hash, status, revision, last_seq, data, created`；幂等键为 `(project, session, request_key)` |
| `runtime_events` | `id, run_id, seq, type, data, at`；`(run_id, seq)` 唯一；SQL 触发器拒绝 UPDATE / DELETE |
| `runtime_native_receipts` | `(project, session, native_seq)` 唯一；重复原生事件不重复入账 |
| `runtime_model_requests` | `id, run_id, manifest_hash, manifest_blob, route_json, status, result_json, created, ended` |

`accept(scope, {requestKey, input})`：同键同内容返回原记录，同键不同内容报 `SCIENCE_IDEMPOTENCY_CONFLICT`。这只约束账本受理；原生任务提交幂等性仍由 DSH 入口保证。

`transition(scope, runId, status, patch, expectedRevision?)`：状态更新、revision 与事件在同一事务内提交；版本冲突报 `SCIENCE_RUNTIME_REVISION_CONFLICT`。终态不能重新进入运行状态。

```text
ACCEPTED → RUNNING → WAITING → RUNNING
ACCEPTED / RUNNING / WAITING → FAILED / CANCELLED / INTERRUPTED
RUNNING → COMPLETED
```

每次运行的事件 `seq` 从 1 递增，与旧 events 表和 DSH 原生日志序号分别命名。追加指令归入当前原生轮次，原生 turn/end 只结算匹配的 turn。模型返回 `tool-calls` 表示该模型请求完成，原生轮次仍可继续。`completionScope` 明确区分单次模型完成与原生会话轮次完成；两者均不证明论文复现、结果验证或独立复核通过。

重启将未结算运行和模型请求记录为 `INTERRUPTED`，保存事件游标，不自动重试。DSH 原生会话恢复和既有计算作业核对保持原有职责。原生工具执行、SSH 提交、远程进程终止和产物校验不由该状态替代。

## 只读查询接口

接口复用 DSH 宿主登录认证与请求来源检查，并按当前 `project + session` 隔离。响应为 `no-store`；模型请求 ID 或 run ID 本身不构成授权。

| GET 路径 | 返回 |
| --- | --- |
| `/science/runtime?session=S` | 默认策略、路由与最近 10 个运行 |
| `/science/runtime/events?session=S&run=R&afterSeq=N` | `{events, nextCursor, lastSeq}`，每页最多 200 项 |
| `/science/runtime/events?session=S&run=R&stream=1` | SSE；`id` 为该运行的 seq，`event` 为 runtime |
| `/science/runtime/request?session=S&id=M` | 模型请求状态、路由和结果元数据 |
| `/science/runtime/request?session=S&id=M&manifest=1` | 显式附带 Prompt manifest |

SSE 支持 `Last-Event-ID`；显式 `afterSeq` 优先。重连从 SQLite 重放已提交事件；客户端按 `(runId, seq)` 去重。读取与重连均不执行任务。SSE 初次建立时检查宿主认证，后续检查服务、会话与来源状态；未增加独立的实时凭据撤销服务。

## 测试与验证

使用 Node.js ≥24：

```sh
npm run test:runtime
npm run test:workbench
node scripts/workbench/sync-science-prompts.mjs --check
```

可选的原生兼容测试读取已有 DSH SDK 目录，不安装或下载 SDK：

```sh
SCIENCE_TEST_DSH_RUNTIME=/absolute/runtime/root npm run test:runtime-native
```

该目录需要含 `node_modules/@deepseek-ai/dsh-llm` 与 `@deepseek-ai/cordis`，目标 DSH 为 `0.2.1-rc.2`。未指定目录时原生测试显式跳过，不能将其报告为通过。测试注册无凭据的内存模型 fixture，验证真实 DSH waterfall 和 prepared call；不调用真实 DeepSeek，也不访问 CSSwitch。

新增测试覆盖事务故障回滚、幂等冲突、项目与会话隔离、事件不可改写、长历史下的活动运行、原生事件去重、追加指令、重启恢复、默认模型与显式选择、Prompt 顺序与哈希、私有块清理、请求前超限、模型错误、半截工具 JSON、消费端提前关闭、服务卸载及 SSE 续读。HTTP 测试需要临时监听本机回环地址。

本轮结果以仓库 `output/p0-runtime-20261022/TEST_REPORT.md` 为准。未修改用户正在使用的 DSH profile、代理配置或 SSH 运行环境，也未发布安装包。
