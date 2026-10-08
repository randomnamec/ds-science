# 0.10.0-dev.6 远程算力实施与交付

依据用户明确采用的附件规范开发。起点是干净的 main，commit `65d40823d697e32f50caf2e98327a0cf962d95a4`，真实版本 `0.10.0-dev.5`。开发分支 `codex/remote-compute-dev.6`，候选版本 `0.10.0-dev.6`。本轮没有 push、发布、远端安装、真实数据传输或账户算力调用。历史 tgz/审计保留。

## 真实实现映射

| 文件 / 函数 | 开发前行为 | 本轮修改 | 验证路径 |
| --- | --- | --- | --- |
| `src/store.mjs`: authorize/checkPlan/update/recovery | 缺少 plan 可跳过授权；已有单宿主 SQLite、不可变 artifacts、版本和审查 | 复用 Store 保存不可变 compute 合同，durable job 不在重启时自动当作已停止，恢复不重跑 | baseline 与 compute/node、runner/Python、重启/资源测试 |
| `src/index.mjs`: constructor/startRun/status | 120 秒默认、最多 1 小时；持久 kernel、原生任务；remote 只是 ledger | 构造 ComputeService，所有 science_run 交由受管执行；scope/用户接管和版本门保留 | native host/UI 及 local job 测试 |
| `src/kernel.mjs`: execute | 原子通信超时后停止宿主 kernel，但无项目资源隔离 | 禁止旧 unmanaged execute；inspect/reset/历史记录保留 | 入口审查；兼容变化明确记录 |
| `src/executor.mjs`: processJSON | 版本探测和绘图共用进程等待 | 有限只读探测仍使用原函数；科学绘图不再由此绕过 compute | 原 executor/version 回归与调用点扫描 |
| `src/compute/policy.mjs`: runtime/checkGrant/observeHealth | 无统一后端项目策略 | 类型、授权、数据、资源、可执行能力、监控与时限分离 | 300/3600/null、错误字段、scope、健康信号测试 |
| `src/compute/service.mjs`: plan/submit/tick/cancel/collect | 无真实提交、permit 或原子资源预留 | 原子跨项目准入，HMAC 绑定，重连幂等，后台监控，可信取消/工件验证/远端引用 | 多任务竞争、未知提交、撤销、丢失工件、真实取消/OOM/隔离 |
| `workers/compute/runner.py` | 无远端受信执行层 | 固定 JSON；代码/输入/环境/permit 启动复核；systemd、Bubblewrap、CPU seccomp、MemoryMax+禁用 swap；远端心跳 | 真实本机 Python/R、进程树、CPU affinity、OOM；签名负例 |
| `src/compute/transport.mjs`: rpcJSON/sshArgv/validateSSHConfig | 无受管 SSH | 无本地 shell；固定远端入口 quote；配置快照 SHA/白名单、host trust/agent 不转发 | 模拟运输参数、配置变更/注入边界负例；真实 SSH NOT_RUN |
| `src/compute/slurm.mjs` + runner Slurm 分支 | 无调度器提交 | account/partition/QoS 结构化，真实 JobID，nonce/用户/时间核验，批量查询、最小频率、MaxTime、watchdog | 状态/模板/资源模拟；真实 Slurm NOT_RUN |
| `src/compute/colab.mjs` | 无官方 Colab 客户端 | 本机内部 stdio 客户端、source pin、动态工具/schema 用途清单、binding/generation、能力拒绝 | MOCK 动态工具/会话/schema 故障；官方源核验，真实运行时 NOT_RUN |
| `src/contracts.mjs` + `schemas/compute-*.json` | 原图稿/证据合同 | closed backend/grant/code/resource/plan 合同；未知字段拒绝 | schema、伪造批准/安全审查字段负例 |
| `src/tools.mjs` | 普通 run、plot、remote ledger、MCP endpoint | 新稳定 compute 工具；不暴露原始 Colab；原 endpoint 只允许声明 model-inference，用项目数据外传范围 | 原生注册/全入口审查，MCP raw proxy 阻断 |
| `src/plots.mjs`: submit/executePlot/export | 默认 120 秒，科学分析与渲染同进程 | 分开 analysis/render，300/3600 绘图授权门，固定结果重用，run 链接 durable compute jobs | R/Python PCA scientific/style/recompute、64 个渲染/数值/格式回归 |
| `renderers/python/recipe.py` 与 `renderers/r/recipe.R` | analyze 后一定 render | 内部 analysisOnly 输出固定结果，后续 render 使用 fixedResults | 真实两语言分离流程，原 20 类 renderer 回归 |
| `src/shiny-service.mjs`: start/control `/submit` | 认证 loopback、原 plot submit | 打开 UI 需 port_forward；Apply 仍经过 PlotManager 与 ComputeService | 保留 Origin/secret/session；核心路径回归，实际原生 UI 验证另记 |
| `src/figures.mjs` | build 注册 recipe，重算通过 PlotManager | 复用原链，无第二套 renderer；其科学作业自然进入同一授权门 | Figure unit/合同回归与调用点审查 |
| `src/auto-workflow.mjs` | 路由、计划、review 调度，不直接提交远端 | 保留单入口；compute 调用现有 assertWritable 与 workflow 绑定 | readOnly/workflow/review 回归；新 prompt 合同 |
| `src/ui.mjs` | 现有连接认证、CSRF、版本/旧 plan 卡 | 后端配置、项目授权/撤销、可信数据标签、独立代码审查卡、作业/能力面板、官方浏览器连接 | authenticated native protocol、escaped UI 单元测试 |
| `src/index.mjs`: review；`reviewer.mjs`/`review-v2.mjs`；`service.mjs`: authorizeModelPayload | 外发 artifacts、run code、claims 与问题，输入列表不能覆盖完整上下文 | 真实完整请求哈希工件，用户分类、限定 upload/network 目标；预算前预检，provider 前复查；endpoint 同门 | V1/V2 零 provider 调用、精确请求变化/目标/撤销、原生 Reviewer 阻断 |
| `skills/science-nfcore-run/SKILL.md` | 指导模型通过一般 native shell/SSH/Docker 启动旧 CLI | 保留显式用户 standalone 路线；新受管 Nextflow adapter 未实现，模型回退禁止 | 调用点审查；managed execution UNSUPPORTED/NOT_RUN |
| unified prompt + `cordis.patch.yml` | 版本/图稿/review 规则 | 受管后端、无限分析、定期监控、缺项/未知/外部数据/禁止重跑与云数据规则 | prompt sync 检查 |
| packaging / examples / docs | 不可变产品与 root tgz | 新候选、manifest/摘要、隔离安装验证、实际 Python/R 例子 | 构建和安装证据单独记录，不改历史包 |

上述 `src/` 均指 `packages/dsh-science-workbench/src/`，没有重建另一套授权/图稿数据库。初始副作用/300/3600/timeout/HTTP/MCP/子进程扫描保存在 `audit/remote-compute-0.10.0-dev.6/side-effects-and-timeouts.txt`。有限 version/RPC/连接等待没有被机械改成无限。旧 kernel 方法现在明确拒绝执行；显式用户 CLI/replay 与宿主通用 shell 属于已公开的插件外边界。

## 能力矩阵

| 后端 | 可申请 | 实现 | 已实际使用 | 可以硬执行 | 未验证/限制 |
| --- | --- | --- | --- | --- | --- |
| 本地 Linux | 是，认证项目卡 | persistent systemd + Bubblewrap | 小型模拟 Python/R、图稿、超时/取消/隔离/资源故障 | 文件/网络/PID 命名空间、CPU 核集合 seccomp、MemoryMax/禁用 swap、watchdog/进程树 | 磁盘/费用/GPU/任意 hostile 包闭包；完整多用户宿主不可绕过 |
| Linux/SSH | 是，配置别名快照和独立权限 | fixed JSON runner、受管持久任务、日志/结果/重连 | NOT_RUN | 仅运行器能力经过真实验证时；缺项拒绝 | 无服务器/具体连接与安装授权；不扫描私钥，不首信指纹 |
| Slurm | 是，account/partition/QoS/scratch | 固定模板/真实 JobID/nonce/批量 sacct-squeue/取消/节点 watchdog | NOT_RUN | 依赖实际节点隔离/cgroup/libseccomp 和归属会计字段 | 实际排队/MaxTime/共享 scratch/节点失败未验收；PBS/LSF UNSUPPORTED |
| Google 个人 Colab | 是，本机用户浏览器 | 官方 pin 的内部 MCP、动态/schema/binding 受控适配 | NOT_RUN | 默认没有 verified enforcement，因此计算阻断 | 当前上游浏览器工具审查清单、GPU/取消/长运行/结果/重启/R/跨设备桥接缺失 |

默认并发 2 为后端总额，项目额度另外计算。`disk_mb` 不冒充文件系统配额；没有费用计量时不允许正费用预算/付费后端；没有 GPU 隔离时 GPU 请求拒绝。生命周期/partition 期限是外部限制，明确的 DS Science 无限分析不覆盖它们。

## 证据位置与验收定义

`audit/remote-compute-0.10.0-dev.6/` 保存基线、首次失败、修复后回归、原生 R/Python、受控隔离/资源故障、官方源锁、代表例、打包/安装、代码审查与机器可读最终结果。首次失败不改写成 PASS；最终结果只依据指定的最新运行。

- `baseline-node.log`：起点 102 个 Node 测试通过。
- `compute-resource-fix.log`：针对 CPU/内存探测修正后的有意义故障验证。此前 `compute-fault-tests.log` 的 OOM 断言失败暴露 swap 范围差异，保留原证据；未把接受 CPUQuota 当作生效。
- `runner-contract.log`：Python 运行器签名、spec/输入篡改、假批准、过期、撤销、绘图/监控负例。
- `engines/results.json`：64 个真实 native R/Python renderer/数值/导出检查；不是新授权门的全部检查。
- `managed-plots/report.json` 与最终日志：新受管链真实两语言 analysis/render/style/recompute，独立 code/permit/环境/结果与 seed/参数。
- `examples/python`、`examples/r`：从原型计划到真实结果及哈希证据；科学审查 NOT_RUN。
- `native-host/compute/report.json`：真实隔离 DSH/认证页面/稳定工具协议；版本源和用户点击为明确模拟，账户调用 0。
- `final-results.json` 与 `REVIEW.zh-CN.md`：本轮最终 PASS/FAIL/NOT_RUN、修复记录与尚未完成项目。
- `audit/workbench-history/0.10.0-dev.6/package.json`、`audit/upgrade-0.10.0-dev.6/root-package.json`：候选安装包真实文件/摘要。

合同/模拟 PASS 不等同于 LIVE_REMOTE_PASS；工程/退出/工件通过不等同于 SCIENTIFIC_PASS。单人实现后的分离代码审查与自动测试不冒充独立第三方审计。真实独立科学/人类安全审计为 NOT_RUN。

## 候选和剩余事项

实际构建与核验已完成：

| 候选 | 字节数 | SHA-256 | 验证 |
| --- | --- | --- | --- |
| [产品包](../dist/dsh-science-workbench-0.10.0-dev.6.tgz) | 8,045,182 | `aec4f45f3d5a48489726287a66739f87df294405ed928b53de37bb1655f6f2e7` | 隔离 DSH 离线安装、2,113 文件与直接入口核验、候选原生三项链路检查 |
| [根组合包](../dist/dsh-science-workbench-0.10.0-dev.6-root.tgz) | 8,118,842 | `d37eb22ae5fe05853e40cbe5c289f912a6a7b337669853283789337cfcd3d24f` | 解压后的 2,115 文件/模式/嵌套身份核验；没有把解压核验写成 root 原生安装 |

[摘要文件](../dist/dsh-science-workbench-0.10.0-dev.6.SHA256SUMS)。最终 Node 126/126、Python 116/116、真实 renderer 64 条、受管绘图两语言、候选 Python/R 代表例及原生宿主检查通过。模型/版本决策点击使用受控测试模拟，科学模型调用 0。依赖准备初次在独立测试目录使用 npm 网络，候选安装使用缓存离线执行。测试宿主已停止，生产 profile 未修改。

机器证据入口是 [final-results.json](../audit/remote-compute-0.10.0-dev.6/final-results.json)，审查范围与修复是 [REVIEW](../audit/remote-compute-0.10.0-dev.6/REVIEW.zh-CN.md)。产品全部 2,113 源文件在打包后再次核对，未发生源码漂移；历史 32 个 dist 文件分别保存前后哈希。

真实 SSH/Slurm/Colab、远端安装/传输、个人账户 GPU、跨设备桥接、磁盘/GPU/费用硬限制、Colab R、算法 checkpoint/resume、受管 Nextflow、完整依赖/敌意代码供应链、旧持久内核变量语义与整个宿主不可绕过仍有明确缺项。Colab 当前完成官方私有连接/工具发现与策略适配，实际作业执行/可信监控与结果回收尚未完成，代码明确拒绝提交；配置布尔值不能开启。项目要求缺失硬能力时返回错误；没有实现静默回退。详细使用、可信设置、工具字段和安全边界见产品 [REMOTE_COMPUTE](../packages/dsh-science-workbench/docs/REMOTE_COMPUTE.zh-CN.md)。
