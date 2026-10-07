# 共用状态、执行与复核架构

所有产品状态沿用 Node Store / SQLite / 内容寻址 artifact。R Shiny 不直接写 SQLite，不持有模型密钥。workflowId 将目标、固定输入、软件检查、run、analysis-result、plot-revision、交付与 review-schedule 关联。

```mermaid
flowchart LR
  U[真实用户需求] --> W[语义 workflow]
  W --> V[实际执行器和官方稳定版]
  V --> D[待真实用户版本选择]
  D --> E[冻结环境和依赖]
  E --> J[原生 sandbox 与 jobs]
  J --> A[不可变科学结果和实际代码]
  A --> P[原生 R / Python renderer]
  P --> S[认证同源 Shiny 图形库]
  S -->|样式与展示| P
  S -->|明确应用分析变化| V
  A --> R[固定交付版本]
  R --> Q[有界独立上下文复核]
```

`software-registry.mjs` 与 `version-check.mjs`：懒检查；实际解释器/库路径和依赖哈希；官方来源/时间/核验状态；真实用户端点决策；dispatch 前复探；更新到新执行上下文。持久计算内核按环境区分并保留旧世代，不为编辑器偷偷 reset。

`plots.mjs` 与两种 recipe：保存输入→分析→结果→绘图→结论→报告→复核依赖。STYLE/VIEW/EXPORT 重用固定结果；ANALYSIS 等待 Apply。当前科学变化采用准确声明的 FULL_RECIPE_RECOMPUTATION；不宣称最小 DAG 节点调度。缓存包含输入、代码、分析参数、实际环境与内含的 seed/基因集版本。

`shiny-service.mjs`：DSH 原生 webServer prefix HTTP 与精确 WebSocket 注册，认证由 connection.requestRejection 执行；R 服务只绑定 loopback。随机共享凭据仅在进程内存/环境中使用，内部控制通道绑定会话；不输出到导出包和日志。服务生命周期、失败/停止、计算 job 状态独立记录。

`auto-workflow.mjs`：由语义 taskType 组合阶段，不使用关键词分类器，也不额外发分类模型请求。登记路由不授予权限。METHOD_REVIEW 保持只读；旧 review/evidence 会话由后端继续拒绝计算。

`auto-review.mjs` 和 `review-budget.mjs`：显式旧复核工具与自动完成共用请求/token/交付轮数/超时预算，旧失败调用保守计入，不能通过手动入口或新 workflow 绕过。上层 science_workflow_complete 才调度独立 provider；science_synthesis_finalize 仍是本地结构操作。去重键包含 workflow、固定交付 hash、模式、覆盖。新科学结果使当前交付需要更新并回到待审；旧报告与旧 PASS 保留原 hash。失败和预留仍计预算，重启不自动重试。

nf-core 独立 CLI/Docker 路径复用同一版本原则，用实际容器 identity 和 Ed25519 签名回执阻止篡改/伪造选择；私钥不进入分析容器或复跑包。原有成果、证据 V2、技能与 MCP 保持原生接口。
