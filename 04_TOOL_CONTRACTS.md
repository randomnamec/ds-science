# 本项目候选契约

版本：0.1-design，全部工具名和数据结构是本项目建议，不是 DSH、Claude Science 或 OpenAI 已有 API。实现前由 Phase 1 绑定真实 DSH 扩展点。

## 公共调用原则

模型调用使用可验证输入和 canonical JSON 输出，UI prose 与结构化结果分离。公共结果可采用：

```json
{
  "schema_version": "1.0",
  "status": "ok",
  "data": {},
  "warnings": [],
  "provenance_refs": []
}
```

status 取 ok / partial / blocked。基础设施异常按宿主工具契约抛出可识别错误，不用正常的空结果掩盖失败。没有命中的正常搜索可以 ok + 空 records，但必须带成功检索记录。

输出包含 record_id、source_id 或 artifact_id 等机器字段，消费者不解析自然语言获取 ID。

## 拟定入口

`science_doctor`：输入 profile/project，返回真实探测的 runtime、model capability、network、kernel、connector 状态和检查时间。不得自动安装、上传或调用付费模型。

`science_project_open`：绑定明确项目目录和数据策略；不可默认为最近使用的其他项目。返回 project_id、revision、可用能力。

`science_plan`：根据研究问题登记任务图、输入假设、执行预算与 approval requirements；结果只是 proposed plan，不自动代表已批准。

`science_entity_resolve`：输入原始实体、物种与可选 namespace；返回 canonical 候选、来源、歧义与版本。歧义未解决时不得任意选择后静默继续。

`science_search`：指定来源族、检索条件、数量/时间/字节上限；返回紧凑 records、source refs、pagination、truncated 标识和失败原因。

`science_fetch`：只接受已验证标识或允许的 endpoint spec，不允许任意 URL 绕过代理。返回来源记录及许可允许的内容窗口，不保证全文必可取。

`science_kernel_start`：输入项目、language=python|r、environment_id、resource_policy；返回 kernel_id、backend、scope、健康状态。环境不存在时进入 blocked，不擅自更改用户 base 环境。

`science_execute`：输入 kernel_id、已登记代码或允许的代码内容、输入数据 refs、输出相对路径、资源上限。正式结果由运行器生成 run_id；失败保持 failed/timeout/cancelled，并登记残留输出为 incomplete。

`science_artifact_register`：接受 run_id 与运行器已检查的输出路径，产生不可变 artifact version。外部导入允许无 run_id，但必须 origin=imported，并不能声称计算复现。

`science_claim_register`：创建带 epistemic_type、支持/反驳/限制证据关系的主张；保存与验证是两个动作。模型没有权限自行将 validated 标志设为真。

`science_review`：先做确定性核查，再按需要发起独立 reviewer。返回 checks、问题严重度、证据与 unresolved。审查者不能修改作者产出或验收标准。

`science_reproduce`：在新 kernel/独立环境按已冻结输入重跑，比较声明的数值容差或文件哈希，返回差异。只验证文件哈希不算执行复现。

`science_report`：基于已登记证据和结果生成报告与方法；未运行内容、探索假说、失败和限制显著展示。

`science_resume`：读取持久状态与宿主记录，对未完成运行和远程任务重新对账，不盲目重做不可逆动作。

## 连接器契约

每个连接器至少声明 provider_id、operation、host_allowlist、method、request_schema、response_schema、identifier_namespaces、auth_mode、rate_limit_policy、timeout、max_response_bytes、cache/license_policy。

证据返回至少包含 fetched_at、source_version/unknown、canonical identifier、query、truncation、source reference、license/terms reference。HTTP 200 不等于有效证据，必须验证内容和实体吻合。

区分 NOT_FOUND、AUTH_REQUIRED、RATE_LIMITED、SCHEMA_CHANGED、NETWORK_ERROR、CONTENT_RESTRICTED、POLICY_DENIED。重试次数与 Retry-After 遵循已验证的 provider 策略，不无限重试。

原始结果的保存遵循许可、隐私与用户策略。禁止把 token/header 写入证据、报告或模型上下文。

## 领域记录

基础 schema 在 `schemas/science-record.schema.json`。它检查记录格式，不取代以下关系约束：

- 所有引用必须在同一项目的记录注册表可解析；跨项目引用须明确授权。
- succeeded run 必须有退出码 0 与完整 run receipt；数据运算结果不能由模型口述签发。
- Artifact 与真实存在文件、哈希、所属 run 的输出一致。
- COMPUTED/OBSERVED 主张需要相应来源；HYPOTHESIS 允许尚无支持证据。
- 数量、方向、单位与分母需与 evidence 支持范围匹配；不允许从标识符命中推导功能结论。
- 记录只允许服务写入；更正保留旧版本与理由。

## 环境与内核契约

EnvironmentSpec 记录语言、锁文件、解释器、包版本、平台、镜像摘要或可重建步骤。使用受控 micromamba/uv/renv/容器等方案前先检查本机工具，不能假设全部存在。

KernelSpec 记录 project_id、agent_scope、language、environment_id、resource_policy、created_at、health、restart_count。

RunReceipt 记录代码/输入/参数/环境/输出、时间、退出状态、日志、随机种子、限制与 backend。不要把 token、研究者身份和完整原始数据默认发给 provider。

## 状态机

任务：planned → approved（需要时）→ queued → running → succeeded|failed|timeout|cancelled|unknown。

假说：proposed → testing → supported|refuted|inconclusive；允许新证据触发新 revision，旧结论仍可查看。

证据审查：pending → checked|limited|rejected。checked 只表示通过列明检查，不表示科学真理。
