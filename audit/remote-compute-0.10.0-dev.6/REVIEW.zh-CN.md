# 0.10.0-dev.6 代码与权限审查

审查对象：从 main `65d40823d697e32f50caf2e98327a0cf962d95a4` 到当前 `codex/remote-compute-dev.6` 工作区的实际修改，以及 SHA-256 为 `aec4f45f3d5a48489726287a66739f87df294405ed928b53de37bb1655f6f2e7` 的产品候选。

本报告是实现者在实施后进行的静态调用链审查、反例测试与真实本地故障验证；没有另一个独立人类/模型审查者，也没有使用账户模型预算。独立第三方安全审计与科学结论审查均为 NOT_RUN。工程范围内的问题已修复，不能据此声明全部后端或整个 Agent 已通过安全认证。

## 审查结果与修复

| 问题 | 风险与修复 | 实际证据 |
| --- | --- | --- |
| 旧 run/plot/持久 kernel 缺少统一资源授权 | science_run、PlotManager、Shiny Apply、Figure 重算共同进入 ComputeService；旧 kernel execute 立即拒绝。版本与安全审查不能代替项目 grant | compute/default deny；原生候选认证 UI→作业；调用点扫描 |
| 接受 CPUQuota 不证明硬限额 | 实测本机用户 cgroup 未委派 CPU controller。改用继承核集合，libseccomp 拒绝扩大 affinity，探测进行固定有界内核自检；明确报告方法 | compute-local 实际 Python/R affinity=1，sched_setaffinity EPERM；早期失败日志保留 |
| MemoryMax 与 swap 的差异 | 加 MemorySwapMax=0，启动前检查实际 memory.max/swap.max；64 MiB 故障测试真实 OOM，资源停止且释放，结果不升级 PASS | node-final-frozen.log 的 OOM 故障与 compute-resource-fix.log |
| kill/stop 成功不等于全进程停止 | systemd control-group；验证 cgroup Tasks/populated/gone。脱离普通进程组的子进程仍被超时/取消清理；保存停止确认而非相信 API 返回 | 真实本地 timeout/cancel/unbounded surviving 测试；Slurm 归属合同模拟 |
| 多项目超额与重复提交 | BEGIN IMMEDIATE 内跨项目后端资源/并发预留，幂等键绑定 plan hash；UNKNOWN 持有额度、核实后恢复，禁止自动重复 | 并发同键、不同项目 GPU/CPU、重启未知接受测试 |
| await 期间撤销或更改代码审查 | preflight 后与原子提交前再次验证 grant、代码、分类、版本、输入标签；HMAC 绑定真实 code/spec/environment/input；准入 TTL 与分析时长分离 | aborted/reclassified 反例；Python 签名、spec/input 篡改、过期/撤销测试 |
| 自定义本地后端撤销未同步策略 | 按 backend ID 更新该后端受保护 policy；取消仍限于登记归属作业，已撤销后禁止新的下载/读取 | configured-local-policy revoke 测试；候选 UI 撤销后 collect 拒绝 |
| 日志/下载范围过宽或伪造运行响应 | requireOperation 同时限定作业输入和输出；观察/日志使用 closed schema。未确认停止、非零退出、缺路径、超限、哈希错误全部拒绝工件验证 | scoped read/download、额外 access_token 字段、missing/hash/termination 负例 |
| R 系统目录含站点环境与用户凭证风险 | 不整挂 /etc/R/alternatives；只挂公共 R 文件/链接，虚拟公共 Renviron，禁止 site/user profile；受保护 key/policy 不入挂载，网络 namespace 隔离 | 实际 R/Python 私有路径/环境/网络隔离，以及两语言受管 PCA |
| 科学 Reviewer/endpoint 能外发输入列表之外的内容 | 保存完整 system/user 或 endpoint 参数为精确哈希工件；真实用户标注 PUBLIC/SYNTHETIC，匹配 upload/network、目标、工件范围。ReviewBudget 之前预检；实际调用前再核验。变化/撤销阻断 | V1/V2 provider 调用 0 的负例；exact-context 哈希/目标/撤销；原生 Reviewer 拒绝测试 |
| Colab 配置可冒充硬能力证据 | probe 的硬能力全部 false；validatePlan/submit 明确拒绝。动态工具名称/schema/generation 变化使 binding 失效；原始工具未注册给模型 | 配置 verified_enforcement=true 仍拒绝测试；动态列表/schema/session MOCK |
| SSH 配置可执行未审核命令 | 固定已审核配置快照和 SHA、闭合 key、StrictHostKeyChecking/禁止转发/本地命令、远端逐参数 quote。要求实际 Linger=yes 持久用户 supervisor | 配置/参数反例；真实 SSH NOT_RUN |
| Slurm JobID 复用/越权取消、频繁查询 | account/partition/QoS 闭合参数；JobID+用户+submit time+完整 nonce/comment；批量 sacct/squeue、至少 120 秒查询；缺身份会计证据拒绝 | 结构化模板/状态/MaxTime 测试；真实节点行为 NOT_RUN |
| 原生安装目录被沙箱 /tmp 覆盖 | 固定软件探测 worker 使用 native read-only 约束；其他 processJSON 操作不改变宿主策略；没有放宽科学作业隔离 | 新 executor 反例；候选原生真实 VersionPolicy/用户选择协议 |
| 成功 JSON 工件无法预览 | 按闭合扩展名设置媒体类型，并继续全量哈希/字节校验 | 候选 science_artifact_read 返回真实均值 2.5 |

## 验证结论的范围

- 最终 Node 回归 126/126，Python 回归 116/116；分别有原始输出日志。包含实际本地 OS 隔离、CPU/内存与生命周期故障测试；MOCK 后端结果仍标为 MOCK。
- 原生 R/Python renderer 64 条检查通过。两语言的受管 analysis/render/style/recompute 与候选包内 Python/R 代表例另有真实作业与哈希证据。模拟数据的计算通过不证明生物学结论。
- 产品候选 2,113 文件与直接宿主入口核验，root 候选 2,115 文件核验；候选在隔离 DSH profile 离线安装并重复认证工具测试。未验证传递依赖/整个系统闭包。
- 原始失败日志保留：swap/CPU 探测、R 公共运行时布局、原生 /tmp 目录、结果 MIME、重复测试同幂等键、离线依赖元数据缺失，以及打包前缺少当前 tgz 的 Python 检查。最终证据使用 final-results.json 指定运行。

## 未完成项与限制

1. 真实 SSH、Slurm、Colab、远端安装/传输和账户算力验收 NOT_RUN：没有已配置目标、账户与对应项目授权，未尝试连接或自动安装。
2. Colab 目前完成官方源码锁定、私有 MCP 连接/发现/策略适配；实际作业提交、可信监控/取消/结果回收及硬资源约束尚未实现并通过真实验证。代码明确阻断；不可把这个状态写成 Colab 已支持执行。
3. GPU 设备隔离、磁盘硬配额、提供商费用计量、跨设备 Colab 桥接、R Colab 与算法 checkpoint/resume 尚未实现；要求缺失硬能力时拒绝，无静默回退。
4. nf-core standalone CLI 保留，但没有新受管 Nextflow controller adapter；技能明确不允许模型通过旧普通 shell/SSH/Docker 路线回退。其 managed execution 为 UNSUPPORTED/NOT_RUN。
5. 持久内核跨作业变量语义不保留，改为 cold managed context 与显式 artifacts。对真实用户旧会话、物理设备及跨机器 TLS/代理的兼容验收 NOT_RUN。
6. 宿主通用 shell、独立 SSH、原始 MCP、用户显式 standalone/replay 仍在插件边界之外；不能声明整个 Agent 不可绕过。任意 hostile 依赖、同用户其他进程、管理员与系统供应链也不在已验证闭包内。
7. SSH Linger、Slurm shared scratch、AccountingStoreFlags job_comment、计算节点实际隔离/控制器、真实队列/故障状态需要部署环境验收；模板正确不等于 LIVE_REMOTE_PASS。

工程候选可供本地审阅和隔离安装；远端启用前按上述缺项逐项验收。无 push、发布或历史安装包覆盖。
