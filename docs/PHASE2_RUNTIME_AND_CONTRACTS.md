# Phase 2 运行、事实与边界

本阶段是原生独立 DSH 插件的合成开发版本。宿主/对话由 DSH 管理；科学执行由本插件本地 broker 与真实 Python/R 内核完成；scripted provider 仅驱动测试，不属于产品包，也不是 DeepSeek 模型验证。

| 层 | 实现与保证 | 限制 |
|---|---|---|
| 原生宿主 | 固定 0.1.7-rc.2；独立 HOME、DSH_HOME、profile、端口、安装闭包；13 个工具与 research preset | 生产 0.1.1-rc.2、其他平台未测 |
| 执行 broker | 独立可信进程；私有 0600 Unix socket；只接受允许项目和审核代码 ID；独占权威事实写入 | 同 UID 的恶意进程不是安全边界；无一般任意代码入口 |
| Python/R | jupyter_client 8.6.3、ipykernel 6.29.5、IRkernel 1.3.2；实际握手；项目/agent/环境/语言划分内核，串行队列，generation/msg_id 归属 | 只测试登记的合成代码；后台写文件不支持 |
| OS 隔离 | 每个内核独立 macOS sandbox-exec；只写自己的工作根，只读环境/必要系统文件，网络仅自身五个 Jupyter loopback 端口 | macOS 禁止嵌套 sandbox，broker 必须由显式 launcher 独立启动；不宣传完整强沙盒 |
| 数据与成果 | 单文件 descriptor-relative O_NOFOLLOW、单硬链接、普通文件、大小/身份复核；冻结字节；独立成果副本、hash 与版本；SQLite/WAL 事务 | 源必须停止写入；不保证任意并发多文件的原子快照；管理员可篡改，但新读取会查 hash |
| 恢复 | 未完成 run → unknown；文件阶段和 DB 分别对账；只按 PID+创建时间+拥有路径清理孤儿；从不自动重算 | 无远程作业或任意故障 exactly-once 承诺 |
| 展示 | 原生文本卡片 + 认证只读 `/science-view`；登记 PNG/文本；CSP、nosniff；HTML/SVG 富输出拒绝 | 通用卡片不是完整科学工作台；像素/字节相等未测 |

资源政策：单输入 16 MiB（当前单输入配方天然低于 64 MiB 总额），输出每文件 RLIMIT_FSIZE 64 MiB，登记总输出 64 MiB，日志 64 KiB、模型/卡片日志预览 4096 字符、富输出 256 KiB，执行和启动 120 秒，取消宽限 5 秒，两内核上限，数值库线程 1。取消/超时后 tainted 内核关闭。**硬内存配额未强制，OOM NOT_RUN**；R 自杀 SIGKILL 是崩溃测试，不是 OOM。

仅合成数据开发 `SYNTHETIC_DEV_ONLY`。真实数据、敏感数据、任意生成代码、连接器、远程作业、LLM Reviewer 和外部模型调用未开放。

## 原生工具契约

前三个工具保持 wire envelope 1.0，新增十个为 2.0；`status: ok` 只代表工具请求被处理，须读取内含 `request_status` / check status。结构化参数禁止多余字段、模型提供的 hash/成功状态/配额；路径权限由启动配置授予。

| 工具 | 关键输入 | 实际输出 |
|---|---|---|
| science_doctor | 空对象 | 本包/宿主版本、存储/权限策略、环境可用或 UNAVAILABLE；从不自动安装 |
| science_project_open | startup 授予的 project alias | 稳定 project_id、session 绑定；必须匹配宿主 workspace |
| science_file_fingerprint | project_id、relative_path | 实际 SHA-256、大小、元数据稳定检查；不是快照/复现 |
| science_snapshot_register | project_id、relative_path、可选 revision | 实际字节快照、hash、版本 |
| science_recipe_register | snapshot_id、language、审核 code_id、参数、可选 revision | 代码、环境、参数/种子、预期输出和检查规则冻结为 recipe |
| science_kernel | language、start/status/interrupt/shutdown | 真实内核身份或生命周期请求结果，限制在当前 scope |
| science_execute | recipe_id、request_key、可选 fresh/timeout_s | Executor RunReceipt 2.0；幂等键返回同一运行，不重复执行 |
| science_check | run_id | 独立确定性 CheckRecord，不能修改旧成功/失败事实 |
| science_reproduce | run_id、request_key | 空内核+新目录的新 run 与独立比较记录 |
| science_project_resume | project_id | 已存事实和运行摘要、revision、对账状态；不执行 |
| science_record | record_id | 同项目登记事实或回执 |
| science_environment | 空对象 | 真实解释器、R 库、包锁、资源限额及状态 |
| science_report | run_id | 无模型的中文 Markdown，引用实际事实和限制 |

可执行 schema 源是包内 `src/contracts.mjs`、`src/scientific-tools.mjs`；实际注册与 provider 出站 schema 的一致性见 `audit/phase2/contracts-privacy-current.json`。每个工具的参数/返回 JSON 都来自真实原生调度，不能把静态 schema 检查当作执行测试。

## 科学事实与 schema 迁移

事实链为 DatasetSnapshot → CodeSnapshot / EnvironmentRecord / AnalysisRecipe → AnalysisRun 的 RunReceipt → ArtifactVersion → CheckRecord / ReproductionRecord / ReportRecord。DSH 保留自己的持久事件；科学事实引用 host_session、tool_call_id，不另造聊天历史。

独立 `schemas/science-execution-v2.schema.json` 与包内同字节副本规定请求成功需要真实 matching execute_reply(ok)、idle、无 error 和预期成果提交。存活内核退出码为 null；实际退出才登记观察到的 returncode。旧 `science-record.schema.json`、`records.json` 不改写，compat 仅只读投影；旧记录不能无依据升级为 v2 executor success。详见 ADR-020 和 schema 兼容测试。

首次运行始终 `reproduction: NOT_RUN`。一次复跑生成新 run_id 和 ReproductionRecord；原 receipt 不追写为 reproduced。确定性检查比较固定样本/组/顺序/单位、n=6、100/70/-30、有限值与容差及绘图底表，再实际解码 PNG。它不判断科学设计或生物学因果。

环境规范 `environment_spec_id` 来自真实软件/锁与运行设置，环境实例 ID 另包含观察到的 prefix、解释器和 R 库路径。第二 prefix 保持相同规范、不同实例；运行记录保留实际环境与原 recipe 环境引用。锁 metadata 匹配不等于重新校验安装后每个二进制字节；下载归档 SHA-256 已逐包校验。

SQLite/WAL 位于本机已确认的 APFS 卷。参考：[SQLite WAL 限制](https://www.sqlite.org/wal.html)、[Jupyter 消息协议](https://jupyter-client.readthedocs.io/en/stable/messaging.html)、[IRkernel 安装规范](https://irkernel.github.io/installation/)。这些公开说明是设计依据，实际运行证据另列在 Phase 2 manifest。
