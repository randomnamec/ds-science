# P1：工具、SSH 作业与产物的运行链路

P1 在 [P0 运行记录](P0_RUNTIME.zh-CN.md) 上增加可查询、可导出的运行图。DSH 继续负责会话调度、选模、工具权限和执行；已有 ComputeService 负责 SSH 传输、授权、签名、资源预留、幂等提交和产物校验。默认策略为 `deepseek / deepseek-flash`，显式原生选模仍然优先。CSSwitch 不参与本项目。

## 实际路径

```text
DSH 原生 turn → runtime run
  → llm/stream → model request + Prompt manifest
  → 完整 tool-call block → 原生 callId / name / arguments hash
  → tools/pre-execute → 准备记录，权限仍由 DSH 判断
  → tools/execute → 异步上下文与嵌套工具父子关系
      → Store.create / update → 记录与链路在同一 SQLite 事务内提交
      → ComputeService.submit → 已有 compute-plan / compute-job / SSHBackend
  → tools/result → 原生最终结果，包含策略拒绝、错误和取消
  → 原生 turn/end → 结束本次会话轮次

后续监控 / 重启核对 → compute-job 更新 → 追加到持久化的原运行
后续 collect → withRecord(jobId) → 原运行 + 当前收集运行 → 已校验产物
  → 成果上下文 / 运行图查询 / 复现包 runtimeProvenance
```

运行 ID `request-*`、模型请求 ID、工具记录 ID `tool-call-*`、既有计算 `run-*` 和 `compute-job-*` 各有职责。界面与 API 使用有类型的节点，避免把会话完成误认为计算完成。

## 模块与接口

| 模块 | 接口 | 实现职责 |
| --- | --- | --- |
| `runtime/service.mjs` | `install(ctx)`、`stream()`、`withRecord()`、`close()` | 监听 DSH 官方事件与 waterfall，不替换工具注册器或 SSH 执行器 |
| `runtime/lineage.mjs` | `RunLineage.prepare / execute / result` | 捕获调度准备、实际进入调度、原生最终结果；Symbol token 关联嵌套调用 |
| `runtime/lineage.mjs` | `announce / origin` | 完整模型调用块的 ID、名称、规范参数哈希精确匹配；多个候选明确标记 `AMBIGUOUS` |
| `runtime/lineage.mjs` | `withRecord(scope,id,operation)` | 经过项目范围检查的内部 API；恢复记录原运行，携带到后续异步操作 |
| `runtime/lineage.mjs` | `chain / record / snapshot` | 分页运行图、记录反查、带哈希的有界导出 |
| `store.mjs` | `observeRecords(callback)` | 同步观察记录写入；观察器失败时回滚记录、旧事件与链路 |
| `compute/service.mjs` | `submit()`、`collect()` | 在现有实现外增加可信记录上下文；原有校验继续执行 |
| `reproduction.mjs` | `reproductionBundle()` | 保留复现包格式，增加 `runtimeProvenance` |
| `index.mjs / tools.mjs / ui.mjs` | `artifactContext()`、`science_artifact_context`、成果上下文 | 返回运行关联，并提供查询链接 |

原生 `tools/result` 在执行后策略和内容处理完成后观察最终结果，优先于工具函数自身的返回值。执行前拒绝记录为 `NOT_DISPATCHED`；进入调度后仍可能失败或被取消。`dispatchEntered` 仅证明进入了 DSH 调度 waterfall，不证明工具发生了外部副作用。

模型参数增量原样交回 DSH；留档层不解析半截 JSON 来执行工具，不重试或重放工具。模型 ID、名称和参数无法唯一匹配时，不用“最近一次模型请求”猜测归属。没有对应原生轮次的独立工具或模型调用建立自己的运行。

## 数据结构

数据库沿用 `science.sqlite`，`runtime_schema` 增量升级到 **2**，保留 P0 表和历史记录。高于支持版本的数据库拒绝打开。

| 新表 | 关键字段 | 用途 |
| --- | --- | --- |
| `runtime_tool_origins` | `request_id, call_id, name, args_hash` | 完整模型调用块的来源证据 |
| `runtime_tool_calls` | `id, run_id, request_id?, parent_id?, native_seq?, call_id, name, args_hash, status, dispatched, data` | 调用生命周期和父子关系 |
| `runtime_record_links` | `run_id, record_id, owner, created` | 持久化创建归属或引用关系；后台更新无需依赖内存中的当前会话 |
| `runtime_edges` | `seq, run_id, from_kind, from_id, to_kind, to_id, relation, data, at` | 有类型的溯源边 |

来源、成员关系、图边均由 SQL 触发器拒绝 UPDATE / DELETE。工具状态可以前进到终态；变化历史另存于不可改写的运行事件中。该约束是应用数据库的完整性规则，不是外部签名认证或防数据库管理员篡改机制。

常用边：`MODEL_REQUEST`、`TOOL_CALL`、`NESTED_TOOL`、`CREATED_RECORD`、`USED_RECORD`、`PRODUCED_RECORD`、`PLAN`、`CODE_ID`、`INPUT`、`OUTPUT`、`COMPUTE_JOB`、`REMOTE_ARTIFACT`。记录声明的引用带 `capture: DECLARED_RECORD_REFERENCE`；可信计算上下文产生的边带 `capture: TRUSTED_RECORD_CONTEXT`。两种依据分别保存。

工具状态：`ANNOUNCED → PREPARED → RUNNING → COMPLETED / FAILED / CANCELLED`。未进入调度可结束为 `NOT_DISPATCHED`，服务卸载或重启未结算调用为 `INTERRUPTED`。原生会话事件也可提供最终结果，`outcomeSource` 区分该依据与 `DSH_TOOLS_RESULT`。

## SSH 与后台任务

提交时以不可变 compute-plan 为锚点，创建的 compute-job 获得持久化运行归属。签名 JobSpec、permit、幂等键、远程协议和 SSH 参数都不添加 trace 字段。凭据继续由原执行器管理。

后台监控、状态核对和日志写入通过 Store 观察器找到原归属。原会话已结束时只追加事件，不重新打开运行，也不启动模型。`SUBMISSION_UNKNOWN` 仍沿用现有 reconcile 路径；重启不自动重复提交。

收集时显式进入 `withRecord(jobId)`，把经过既有退出状态、声明输出、大小和 SHA-256 校验的成果关联到原任务及当前收集工具。远端文件引用保存为原有 `compute-remote-artifact`，图中保留作业和哈希关系；不伪造本地下载或本地字节校验。

模型提供的 `source.job_id`、`runtimeRunId` 或其他 trace 字段不能设置持久化归属。跨项目引用不加入链路。已有记录的输入、输出、计算计划、代码审查、作业等白名单引用可以形成声明边；遍历最多 128 个记录，遇到上限追加 `lineage.capture_limited` 事件。

## 查询、界面和导出

全部 API 为宿主认证下的只读 GET，按 `project + session` 限定运行访问，返回 `Cache-Control: no-store`。以下接口补充 P0 的事件、SSE 和 Prompt manifest 接口：

| GET | 返回 |
| --- | --- |
| `/science/runtime/chain?session=S&run=R&afterSeq=0&limit=200` | `science-run-chain/1`：run、当前页涉及的 nodes、edges、hasMore、nextCursor、lastSeq |
| `/science/runtime/record?session=S&id=A&limit=50` | `science-record-lineage/1`：记录摘要、当前会话关联运行、创建/引用角色与 chain 链接 |

`chain.limit` 为 1–500，`record.limit` 为 1–100。图的 `seq` 是 `runtime_edges` 的数据库全局序号，筛选运行后允许有间隔；它与 `/events` 的单运行事件序号不同，两个游标不能混用。分页节点只覆盖当前页，客户端按类型与 ID 合并节点，按边 seq 去重。

记录反查可以读取同项目的记录摘要，但只列当前会话可访问的运行。无可见链路返回 `NOT_OBSERVED_IN_SESSION`，不推断其他会话是否存在记录。历史成果不进行猜测性回填。

成果详情的“运行链路”提供 JSON 查询链接；`science_artifact_context` 增加 `runtimeProvenance`。`science-reproduction-bundle/1` 增加可选 `runtimeProvenance`，包括记录反查、运行图和规范 SHA-256。导出最多 100 个记录、每记录 20 个运行、20 张图、每图 500 条边；超过上限标记 `truncated`，继续查询完整链路使用在线分页接口。旧包与旧记录继续可读。

链路摘要不包含原始工具参数、工具结果正文、代码正文、产物字节、环境变量、permit、密钥或 Prompt manifest。它保留哈希、状态和必要元数据。P0 的显式 manifest 查询仍有独立的清理与访问约定。图只能描述观察到的原生调用和声明引用，不能证明隐藏文件访问、分析方法正确、论文精准复现或独立科学验证通过。

## 验证

Node.js ≥24：

```sh
npm run test:runtime
npm run test:workbench
npm run check:science-prompts
SCIENCE_TEST_DSH_RUNTIME=/absolute/native-sdk/root npm run test:runtime-native
```

原生测试需要 DSH `0.2.1-rc.2` 的 `dsh-llm`、`dsh-tools`、`dsh-system-prompt` 及 Cordis 依赖。未提供 SDK 目录时明确跳过。原生测试注册内存模型和工具，验证真实 DSH 注册器、嵌套调用、执行前拒绝、执行后拦截和最终结果归属。

SSH 集成测试使用真实 SSHBackend 与可控传输夹具，验证未知提交、重启核对、无重复提交、延后收集、哈希拒绝和远端产物引用；不连接 PI、不调用付费模型。实际机器的 SSH 配置、远端隔离能力及真实模型服务仍需在相应环境验收。

本轮测试结果和日志见仓库 `output/p1-runtime-20261022/TEST_REPORT.md`。代码与文档在本地工作区，未安装到正在运行的 DSH，也未推送或发布。
