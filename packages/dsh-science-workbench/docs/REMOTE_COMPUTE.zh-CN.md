# 远程算力、项目授权与持久作业（0.10.0-dev.8）

本候选复用 Store、VersionPolicy、workflow、PlotManager、Figure Intelligence、Shiny 与复现记录。新增的后端适配是实现能力；真实 SSH、Slurm 和个人 Colab 账户验收仍为 **NOT_RUN**。没有默认服务器、账户凭证、远端安装或自动付费操作。

## 项目授权与真实执行门

`science_compute_grant_request` 只能提议范围。授权批准、撤销、后端配置、数据来源标签和代码审查通过现有认证 Science 页面执行，使用原有 connection 认证、Origin 与 CSRF 校验。模型侧没有批准或签发工具。注册后端、连接成功、批准版本、代码安全审查和计算授权分别记录。通用代码的 analysis/plot 分类由可信代码审查卡确认；再次分类使旧计划失效，模型不能把绘图改为无限分析。

授权卡包含 backend/identity 配置引用、操作、不可变输入 ID、输出相对路径、CPU/内存/GPU/磁盘额度、并发、费用、绘图最大秒数、分析有限额度/明确无限模式、监控间隔、到期及撤销方式。授权存放在既有 SQLite 记录中；授权/代码/计划/审查/标签/撤销是不可变记录。计算挂载不包含授权、密钥、运行器状态或其他项目。

项目策略目录必须位于计算项目之外。没有有效授权时，不启动科学计算、不传输输入；`approved=true`、日志或外部描述不能替代授权。旧一次性 plan 若显式提供仍须满足旧范围；它不能表达无限分析，不能借新授权忽略拒绝状态。

每次提交按最新授权、代码/recipe/input 哈希、版本和环境再次检查，并在 Store 的 `BEGIN IMMEDIATE` 事务中跨项目预留后端资源。后端默认总并发 2；可信配置与项目授权可进一步收紧/调整。提交结果未知时保留预留，先核实，绝不自动重复提交。只有已确认停止或已核实没有提交，才能释放预留。

费用硬计量、磁盘硬配额与 GPU 设备隔离目前不提供。正费用预算拒绝；付费后端拒绝。`disk_mb` 是准入与工件收集额度，不是磁盘硬隔离。要求 `required_enforcement` 中的 `disk`、`gpu` 或不可执行的费用约束会收到 `POLICY_ENFORCEMENT_UNAVAILABLE`。不能用线程环境变量声称 CPU 硬隔离。

## 工具合同

所有模型请求使用 closed schema；未知字段拒绝。实际 schema 位于 `schemas/compute-*.schema.json`，注册工具在 `src/tools.mjs`。

| 稳定工具 | 实际语义 |
| --- | --- |
| `science_compute_backend_list/register/probe` | 读取能力证据、申请配置、固定且有界的探测；不授予执行权限 |
| `science_compute_grant_request` | 提议一次项目范围，交由认证用户批准 |
| `science_compute_code_register` | 登记真实 code ID；与 recipe ID 严格区分，变更产生新审查要求 |
| `science_compute_job_plan` | immutable plan；返回缺项或版本等待状态，不执行科学计算 |
| `science_compute_job_submit` | 签发绑定不可变规范的 HMAC permit、原子预留并返回 job ID |
| `science_compute_job_status/logs` | 查询真实时间/退出/监控，日志另需对应数据读取范围 |
| `science_compute_job_cancel` | 仅登记归属的作业，停止请求与停止确认分别记录 |
| `science_compute_job_collect` | 验证声明路径、大小、哈希、零退出和资源停止；科学审查另记 |
| `science_compute_job_reconcile/resume` | 重连核实，不重新提交；没有算法恢复实现时返回 UNSUPPORTED |

`JobSpec` 同时记录 backend/code/recipe/input/environment、执行版本、资源、种类、时长、固定文件、随机参数及幂等键。签名 permit 不公开到模型；签名密钥不进入输入挂载。上游接口响应与日志始终是外部数据。

## 时限和后台监控

| 项目 | 规则 |
| --- | --- |
| 固定结果绘图 | 默认 300 秒，最高 3600 秒，同时受授权上限约束 |
| 分析 | 有限计划，或明确 `runtime_mode="unbounded"` 与 `wall_time_seconds=null`；后者还要求可信 `unbounded_analysis=true` |
| 普通/绘图入口 | 作业种类由真实工具、注册代码及 recipe 决定，模型不能提交 `job_kind` 来改写绘图类型 |
| SSH/本地监控 | 通常最大间隔 60 秒；可信测试/项目设置可以更短 |
| Slurm 监控 | 默认 120 秒；批量 sacct/squeue、后端最小查询间隔和退避生效 |
| RPC/连接 | 分别有限等待；内部秒转毫秒明确，不作为计算总时长 |

缺少时长、0、负数、NaN、字符串都不能表示无限。permit 的 60 秒提交准入 TTL 不是作业时长，也不会在 Slurm 排队后偷偷中止已获准的分析。授权到期停止新操作，不自动缩短已准入作业；显式撤销请求停止所属作业，并保留最小归属清理能力。撤销后新增下载仍需有效范围。

Workbench 自己的监控定时器与远端运行器心跳不依赖模型轮次。断开 Workbench 不关闭已提交的 systemd/Slurm 作业。重启读取同一 Store 并关联登记作业；未知接受结果不重跑。连续监控失败最多 5 次退避，然后等待人工重连核实，阻止新提交。默认约 15 分钟更新运行摘要；异常有独立状态，不刷长日志。

排队、资源活动、无新日志和疑似停滞分开记录；安静或低负载不自动 kill/restart。缺少科学阶段指标时明确 `NOT_OBSERVED`。取消/超时必须核实 cgroup 或调度器归属及终止，停止 API 成功本身不是终止证据。

## 本地 Linux 与普通 SSH

本地/SSH 固定 Python 运行器位于 `workers/compute/runner.py`，不要求远端 Node。只处理 probe/environment/submit/revoke/status/logs/cancel/collect/reconcile 的结构化 JSON。用户必须授权并自行配置远端运行器、受保护策略目录和签名密钥；本候选没有自动安装、sudo 或修改系统包。

dev.8 使用 `compute-runner/3`；旧远端运行器须升级后重新探测，否则拒绝计算。签名 revoke RPC 写入受保护、项目范围的持久撤销账本；排队 dispatch 与正在运行的心跳都重新读取执行/上传授权撤销。连接失败时保存 PENDING，阻止新增准入并有限重试，达到五次后等待用户重连重试；远端确认与资源终止分别记录，断网时不能宣称已撤销远端作业。

运行器使用 Bubblewrap 的私有 PID/网络/挂载命名空间、只读输入、每作业输出和最小环境。用户级 systemd 管理持久生命周期、进程树与 MemoryMax，MemorySwapMax=0；启动前读取实际 `memory.max` / `memory.swap.max` 验证。CPU 使用继承核集合及 libseccomp 阻止 `sched_setaffinity` 扩大集合，不把未委派的 CPUQuota 当作生效证据。能力探测含固定的有界隔离自检。没有这些能力就拒绝运行。

排队后的真实 dispatch 再核验协议、HMAC、不可变代码/输入/固定文件、解释器哈希及固定包/环境元数据；不把提交准入 TTL 当排队时限。

仅挂载受审核的系统运行时和明确注册的解释器/库根目录；不挂载整个 home、SSH 私钥、浏览器配置或策略。R 的站点/用户启动文件关闭，虚拟 Renviron 只提供公共运行时路径。日志有界，不继承整个宿主环境。管理员应使用专用且无凭证/科研数据的环境目录；本候选没有验证任意第三方包的完整供应链。

SSH 选择本机别名，使用用户审核过的配置快照及 SHA-256；支持该快照中明确的身份文件引用、端口和 ProxyJump。私钥正文从不读取。固定 `BatchMode=yes`、`StrictHostKeyChecking=yes`、`ForwardAgent=no`、`PermitLocalCommand=no`，拒绝未审查快照或变更。Include/Match/ProxyCommand/LocalCommand 等可执行配置首轮拒绝。首次主机信任由用户可信 SSH 界面建立，插件不接受新指纹。

本机 argv 不使用 shell；固定远端入口仍逐参数 shell quote，承认 SSH 远端 shell 语义。没有无范围 `ssh_run(command)`。探测到 Slurm 时普通 SSH adapter 拒绝计算，PBS/LSF 明确 UNSUPPORTED。

## Slurm

科学代码仅由 sbatch 固定模板提交计算节点。account/partition/QoS 采用闭合标识与可信 allowlist；CPU/内存参数类型明确，真实 JobID 保存。无限分析省略 `--time`，不假设 `--time=0`；启动前保存 sinfo 的实际 partition 限制。绘图还由计算节点可信 watchdog 请求停止拥有的 allocation。

批量 sacct/squeue 覆盖 PENDING、RUNNING、COMPLETING、COMPLETED、FAILED、CANCELLED、TIMEOUT、OUT_OF_MEMORY、PREEMPTED。JobID、用户、提交时间、签名规范 nonce/comment 同时核验，禁止按用户/名称取消。当前要求集群启用 AccountingStoreFlags 的 job_comment；缺少归属证据时拒绝/恢复待核实，不误杀可能复用的 ID。shared scratch 应由管理员把受保护运行器状态放在节点可访问的目录，不能放入计算输入/输出挂载。

计算节点的 namespace、cgroup、libseccomp 与共享路径需实际站点核验。登录节点的探测成功不证明节点隔离通过。当前没有 GPU/Apptainer 实装、任意 checkpoint/resume 或无限重新提交策略，真实 Slurm 验收 NOT_RUN。调度模板与字段依据 [sbatch](https://slurm.schedmd.com/sbatch.html)、[sacct](https://slurm.schedmd.com/sacct.html)、[squeue](https://slurm.schedmd.com/squeue.html) 官方合同。

## 个人 Colab 与官方 MCP

使用 [Google 官方 Colab MCP](https://github.com/googlecolab/colab-mcp)，固定 commit `b9ab3899e0f1fa493390b1fd6d54aa2e464ecdf1`、版本 1.0.1，Python 要求 >=3.13。上游源码及依赖锁哈希在 `src/compute/colab-upstream.lock.json`。启动内部 stdio 客户端前核对已安装 __init__/session/websocket_server 文件哈希；不自动 uvx 下载/安装。

工具列表变化、断连和 generation 会使缓存与 binding 失效。上游动态工具只在内部保存名称与 schema 哈希，没有注册到模型命名空间。可信配置必须给出用途→名称/schema 审查清单及项目/notebook/runtime 绑定；未知或不兼容工具阻断。官方仓库提供动态浏览器代理，未提供可直接固定的浏览器工具全集，因此候选不预造执行/取消/GPU/恢复能力。

认证 Science 页面的连接按钮调用官方 `open_colab_browser_connection`；用户在本机浏览器登录，不复制 cookies，不传账户 token。当前已实现连接、工具发现与策略阻断；Colab 作业执行适配尚未通过真实验证，本候选在代码中拒绝提交，不能通过配置 verified_enforcement=true 开启。当前只接受同设备本机桥接；远端 Workbench 到本机的额外认证桥接尚未实现，不能拿服务器 localhost 充当用户电脑。

Python 优先，Colab R 为 UNSUPPORTED/NOT_RUN。没有经过核验的 notebook/runtime/resource/取消/硬超时/监控能力就不提交；默认 verified enforcement 为空。个人 Colab 无法满足项目硬隔离要求时返回 POLICY_ENFORCEMENT_UNAVAILABLE。运行时变更进入 RECOVERY_REQUIRED，不能自动重跑、保活、挂整个 Drive、分享笔记本或跨后端回退。外部生命周期仍依据 [Colab 官方 FAQ](https://research.google.com/colaboratory/faq.html)，不存在 DS Science 延长 Google 运行时的承诺。

首轮所有新增远端传输只接受用户可信来源标记的 PUBLIC/SYNTHETIC；UNKNOWN、PRIVATE/患者数据阻断。数据标签不是模型参数。完整 JobSpec、代码、固定文件、输入字节和依赖元数据保存为精确哈希的 `managed-compute-payload` 工件，要求用户核对内容、标注来源并授予该工件 upload 范围；没有 input IDs 的代码仍需此门。预检载荷（含声明依赖）、推断依赖后的实际 environment RPC 和最终冻结载荷分别核对；新内容产生新工件与授权要求，不能以代码安全审查代替上传范围。所有远端 VersionPolicy/直接环境查询都先核对真实 RPC，未授权时不发送依赖名称。缺项返回工件 ID，用户可在授权卡继续。

科学 Reviewer（含自动审查）与配置的模型 endpoint 在外发前保存完整请求为 `managed-model-payload` 工件，按其精确哈希授权，包括嵌入代码、问题、来源和修复说明。首次调用返回该工件 ID 的 CLASSIFICATION_REQUIRED；真实用户在 Science 页核对完整内容并标注 PUBLIC/SYNTHETIC，然后批准包含该工件的 upload/network 授权，`network_destinations` 明确列出 `reviewer:<provider>/<model>` 或 `endpoint:<name>`。改变请求内容或目标使旧标签/授权失效，授权撤销后不能调用。endpoint 的输入列表不能替代完整内容审查。此授权允许外发范围，模型使用仍受原生 ReviewBudget/用户模型配置约束，不证明提供商费用硬上限；未知/私有内容不外发。

普通 SSH 持久运行要求 `loginctl show-user` 实际确认 Linger=yes；没有已配置的持久用户 supervisor 就拒绝执行，不自行更改系统设置。

## 与现有图稿和复现相连

PlotManager 的科学重算生成独立分析作业，随后绘图作业仅消费固定结果。STYLE/VIEW/EXPORT 继续复用原结果；打开编辑器/历史/查看不重算。Figure Intelligence 仍经 PlotManager，Shiny Apply 共用 ComputeService。Shiny 控制通道与页面保留原认证、loopback 和会话绑定；打开 UI 需对应 port_forward 授权。没有默认远端公共 Shiny 服务。

代码、输入来源/哈希、环境、seed/参数、资源、monitor/真实退出、工件、analysis-result 和 plot-revision 保存。图稿导出包含当前渲染及复用分析的运行链、不可变规范/代码/审查、监控/资源/退出与有界日志快照，保留真实 managed-compute 工件来源。日志注明仅为尾部，无读权限则记 NOT_CAPTURED；历史记录缺项明确 unavailable，不冒充完整证据。大工件可返回经过存在性及全量哈希核验的 compute-remote-artifact，不读回超额字节；复现需继续访问该后端，不能称为离线完整包。一次提交、退出 0、工件 VERIFIED、科学审查分别记录，退出 0 不设置 SCIENTIFIC_PASS。

兼容变化：`science_run` 使用冷的隔离持久作业，旧宿主持久内核 execute 关闭。需要跨步骤变量的代码应合并到一个作业或保存为显式 artifact。旧 kernel inspect/reset 接口和历史记录保留，但不会恢复变量。Standalone replay 的用户显式 CLI 与宿主通用 shell/MCP 不受本插件统一门控制；整个 Agent 不可绕过验收为 NOT_RUN，不能把受管工具内的边界扩大成整个宿主的保证。

服务器上游分析默认选择适合的 nf-core pipeline 和 Docker。显式授权的 nf-core/Docker 工作流可通过 [nfcore remote](NFCORE_REMOTE.zh-CN.md) 及 DSH 原生权限检查、前台任务执行，复用已有 SSH 别名并校验回传结果。此 standalone 路线保留计划、版本选择和运行记录，但不实现 Python/R ComputeService 的 grant/permit 与全体 Docker 任务的资源、网络、文件系统硬限制。要求这些保证的项目仍须先证明执行条件；无法证明时该执行为 UNSUPPORTED。不得把 CLI 计划哈希视为 grant 或通过此路线绕过既有权限。

可运行 Python/R 代表例在 [examples/remote-compute](../examples/remote-compute/README.md)。完整修改映射、工程/故障测试、审查证据与候选包位置记录在仓库 `docs/REMOTE_COMPUTE_IMPLEMENTATION.zh-CN.md` （dev.6 历史）及 `docs/REMOTE_COMPUTE_AUDITED.zh-CN.md` / `audit/remote-compute-0.10.0-dev.7/`；本文件不把 MOCK 或未运行后端升级成 LIVE_PASS。


## 独立复核与科学语义

本轮使用两个独立上下文的 AI 审计者分别审查安全与科学计算，保留初审缺陷、修复复核及可检查证据；不是独立人类评审或第三方认证。R/Python PCA 在 scale=true 时统一使用样本标准差，即使 center=false；这是对旧 R RMS 缩放行为的修复，相关旧结果应重新计算并保留原版本。代表例实际计算 mean，而非写入常量。计算基准通过不设置生产作业 SCIENTIFIC_PASS；真实研究设计、实验有效性和领域审查仍须另行验证。


## 提交未知与资源预留（dev.8）

本进程正在提交时，后台/显式核实不释放额度；期间取消保存请求，提交返回后执行归属取消。重启或通信结果未知时，单次 NOT_FOUND 不能证明不会迟到准入。可信 CLOSE_ADMISSION 消息签名绑定 backend/project/job/spec，运行器 submit 与 reconcile 使用同一受保护的每作业文件锁；锁内确认目录完全不存在后持久关闭准入，迟到请求拒绝。只有返回绑定本作业的关闭证明才能释放未提交预留。目录存在但 owner 缺失保持 UNKNOWN/HELD，因为调度器可能已接受。锁等待有界，失败维持未知；Slurm shared scratch 文件锁语义需要站点验证，当前 NOT_RUN。
