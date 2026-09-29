# 架构提案

本文件是本项目设计，不声称描述闭源产品内部实现。上游事实的依据见 `SOURCES.md`；DSH 接口在锁定版本上再验证。

## 1. 原生插件优先，不另造主循环

采用独立 npm bundle + research agent preset；必要时为 DSH Web 加入 client plugin。保持现有模型、会话、工具、任务与权限机制可复用。

建议源码边界：

```text
dsh-lab-science/
  packages/core/           # 领域对象、状态转换、插件服务
  packages/dsh-adapter/    # 原生注册、事件、工具、权限、job 适配
  packages/connectors/     # 有类型的公共科学数据适配器
  packages/review/         # 确定性检查 + 可选独立 LLM 审查
  packages/ui/             # 原生 Web client 扩展
  runtime/python/         # 内核管理和受控执行 worker
  skills/                 # 自主编写、渐进加载的工作流
  domains/                # 可选领域包，不包含用户私有数据
  schemas/
  tests/{unit,contract,integration,e2e,adversarial}/
```

最终目录以 Phase 1 ADR 为准；禁止以这份目录为理由复制一套 DSH 已有服务。

## 2. 服务职责

Science Project 管理项目、问题、数据清单、候选假说、分析计划与下一步。

Science Evidence 管理文献和数据库来源、实体映射、主张、支持/反驳/限制关系。

Science Execution 管理 Python/R 内核、环境、分析运行、日志、输出文件和复跑。

Science Review 管理引用检查、输入输出一致性、数字与图表核查、审查意见。

Science Skills 只表达步骤与使用条件；脚本和服务实现实际能力；doctor 证明是否可用。

## 3. 证据与溯源

使用以下本项目领域链：

Source / Dataset → AnalysisRun → Artifact → Evidence → Claim → HypothesisDecision

外部文献可直接支持 Literature Evidence，不必伪造计算过程。用户提供的结果标记 USER_SUPPLIED，不得自动转为模型已核实的观察。

AnalysisRun 的状态、执行时间、退出码、输入/输出哈希、代码哈希、环境快照和日志由执行器写入；模型只能提出运行请求，不能自行签发成功记录。

对来源保存检索式、规范标识符、抓取时间、版本与许可范围；在许可允许时保存最小可核对内容及哈希。内容不能缓存时保存来源定位与限制，并将复核标为有限，不许宣称完整可复现。

对每个关键结论区分 OBSERVED / COMPUTED / LITERATURE / INFERENCE / HYPOTHESIS / USER_SUPPLIED。没有证据的科学假说允许保留，但不能升级为结果。

## 4. 状态与存储

DSH SessionEvent 是对话执行记录的宿主事实源；科学对象由独立项目服务管理，引用 session_id/tool_call_id，不另造第二套模型对话历史。

项目状态用本地事务型存储，例如 SQLite；成果存储用项目文件夹或对象存储。首版不引入图数据库集群。SQLite 放本地工作盘，NAS 用于数据/成果，不直接作为多人共享数据库文件。

同一科学对象写入须带 revision，冲突不能静默覆盖。成果用内容寻址或不可变版本目录、先临时写入再提交；不对仍可修改的文件做硬链接后假定版本不可变。

哈希只能证明相应字节一致，不能证明方法正确或结论真实。审查与复跑仍需独立执行。

## 5. 执行平面

TypeScript 宿主负责调度和契约；独立 Python worker 管理 Python 与 R 内核。Jupyter 协议、IRkernel 等候选组件在 Phase 0/2 验证版本与实现选择。

一个项目/agent/环境一个独立 kernel scope。单内核内排队执行，多 agent 不共享可写命名空间；共享仅通过经过登记的文件和数据对象。

持久内核提升交互速度，但长期科研成果不能依赖隐含内存状态。每次正式产出同时保存可重放代码、参数、输入和环境，并做空内核重跑。未经信任的 pickle/R 对象不能作为通用项目恢复机制。

内核有 CPU、内存、磁盘、时间与网络限额。取消、超时、崩溃、kernel 重启均有显式状态；发生异常后不得把残留输出标为成功。

远程计算优先采用 DSH 原有 job/subprocess/sandbox 能力。Slurm 等持久 job 另存 remote_job_id，启动后重新对账。不能假定进程内 job 在主机重启后自动恢复；提交后失联标记 UNKNOWN，先核查再重试，以免重复计费。

## 6. 任务图与多代理

项目支持可版本化任务图和显式回路，不用不可回退的线性阶段代替科研。探索与验证分开标记；确认性分析的计划冻结后，变更须保留修订记录，不能回写冒充预注册。

Coordinator 负责范围与最终整合；Evidence Worker 只查被分配的证据；Analysis Worker 在受控目录真实运行；Reviewer 读取原始证据、代码与日志，独立给意见。

优先 DSH 已有 subagent 服务，限制并发、深度与预算。不实际启动子代理就不能声称“独立多 agent 验证”。同模型不同上下文仅是流程隔离，不等于统计独立或正确性保证。

高风险/低证据的创新候选可以留在探索队列，配低成本可证伪测试；不能因为证据尚少就删除全部创新方向，也不能给未经验证假说盖章。

## 7. 模型与上下文适配

模型名、API 地址、凭证来源与能力均从真实配置读取。以契约测试核验 tool calling、流式组装、结构化参数、取消、usage 和重试；不把不同 provider 协议强行视为等价。

默认单一 DeepSeek provider。其他模型只有显式配置、预算和数据授权后可使用；不把复杂任务自动发送给收费或境外服务。

按问题加载最少技能和工具。数据库大结果通过文件/分页/摘要传递，模型得到有界证据，不整包塞入上下文。项目记忆保存已核实事实、决策和待办，不把每次聊天全部复制到全局 prompt。

## 8. UI

复用 DSH 会话界面，增加环境状态、待审批计划、任务进度、证据、成果与复跑按钮。UI 是持久结果的投影，不是成功状态的来源。

Web 专用卡片按真实 client 扩展点实现；不能以 host presentCall/presentResult 的存在代替浏览器实际验收。
