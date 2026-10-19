# 0.10.0-dev.27 服务器 nf-core / Docker 与结果回传

- 服务器上游分析默认选择适合的官方 nf-core pipeline 和 Docker profile。
- 增加复用既有 OpenSSH 别名的前台 remote doctor/setup/run，以及内容寻址 helper 部署。
- remote collect 流式回传 published 结果与固定运行证据，逐文件校验 SHA-256，保留远端 work/cache。
- 保留版本、原生任务权限、固定计划与恢复检查；standalone Docker 不冒充 ComputeService 硬隔离。
- 新增远端传输测试与 CI；PI Docker 入口、合成结果回传已实测，真实测序 pipeline 未在本次启动。

# 0.10.0-dev.8 提交准入竞态修复候选

- 独立封包复核发现 dev.7 的 SUBMITTING/NOT_FOUND 可提前释放资源，保留 dev.7 包/缺陷证据并使用新版本修复。
- compute-runner/3 增加签名关闭准入与受保护每作业锁；只有持久关闭且确认从未准入才释放未知提交预留，迟到提交拒绝。
- 本进程提交期间不核实释放；取消请求持久化，接受后实际取消；owner缺失和普通NOT_FOUND保持UNKNOWN/HELD。
- 真实共享scratch锁与网络恢复仍NOT_RUN，候选独立AI复核不等于人类/第三方认证。

# 0.10.0-dev.7 独立复核候选

- compute-runner/2 增加签名持久撤销账本、排队/运行复核、确认与有限重试；未确认撤销阻止新增准入。
- 完整外发代码/固定文件/输入/依赖元数据需精确载荷分类与 upload 授权，所有远端环境 RPC 共用门。
- dispatch 重查固定文件、包/环境与解释器；图稿导出保留复用分析运行链及不可变计算/监控/有界日志证据。
- R 未中心化缩放改用样本 SD，与 Python 一致；代表例实际计算 mean。
- 两个独立 AI 上下文复核，计算验证不代替生物学/人类认证；真实 SSH/Slurm/Colab 仍 NOT_RUN，历史包保留。

# 0.10.0-dev.6 远程算力与权限候选

- 现有 Store/VersionPolicy/PlotManager/workflow 接入项目授权、不可变 JobSpec、HMAC permit、原子资源预留及持久作业。
- 固定 JSON SSH 运输、结构化 Slurm 提交、真实归属与终止查询；未知提交核实后恢复，禁止重复计算。
- 内部 Google 官方 Colab MCP pin 与已安装源码哈希、动态工具/schema 白名单和 notebook/runtime 绑定；缺失隔离/取消能力时拒绝运行。
- 本地 Bubblewrap + 用户级 systemd：只读输入、输出挂载、网络隔离、CPU/内存、进程树终止与独立心跳。
- 分离分析和固定结果渲染；绘图 300/3600 秒，分析无限模式需明示授权；Shiny Apply/Figure Intelligence 共用门。
- 认证授权与数据标签卡，分离代码安全审查和授权；退出 0、工件核验和科学 PASS 不混同。
- 兼容变化：旧宿主持久内核执行关闭，science_run 使用冷隔离作业；默认拒绝取代省略授权。历史包/历史审查不修改。
- 真实远端、费用/磁盘/GPU硬约束、Colab R、通用 checkpoint 和独立科学评审未验收或不支持；详见 REMOTE_COMPUTE 与仓库交付报告。

# 0.10.0-dev.5 Figure Intelligence 本地候选

- 复用 dev.4 PlotManager/20 原生适配器、软件门、认证 Shiny、workflow/review、Store 和数值 replay，增加参考图上游层。
- 闭合 FigureReference/Recipe/DataContract/Validation 与来源/近似取点合同；不确定性、确切/相关来源及缺失字段分别记录。
- 多 panel 独立 PlotSpecs、不可变配方与来源 lineage、3 次有界修复；视觉/科学/结构验证不合并，不接收作者 PASS。
- 原 volcano 增加已提供 differential statistics，UMAP/t-SNE 增加固定 coordinates；原上游计算始终 NOT_RUN，无假 R 转换。
- 现有 Shiny 增加 Reference/Compare/Interpretation/Data/Validation/Repair，保留 explicit Apply、sequence、取消、历史与 session 身份。
- 新原生 skill、FIGURE_RECONSTRUCTION workflow、统一 prompt 和 replay provenance。实际验收及限制见本目录 Figure 文档；历史 tgz/audit 不覆盖。

# 0.10.0-dev.4 本地候选

- Python stable 需要正式发行文件证据；Docker 首次构建真实终端选择、不可覆盖既有 tag；预算请求关闭/重启状态保留，当前只读任务禁止省略 workflow 绕过。
- R 包版本数值段与 PEP 440 等价修正；已取消任务不能启动新子进程，非零退出不作为成功。
- 自动调度和旧显式复核工具共用总调用/token/轮数预算；保留 dev.1 候选，不覆盖旧包。
- 实际执行器官方稳定版预检、真实用户选择、独立环境激活、dispatch 漂移与复跑锁。
- 认证 R Shiny 同源 HTTP/WebSocket；20 类原生 R/Python 科学 recipe、固定结果重绘与明确科学重算、完整导出。
- 单 Science 入口、语义 workflow、默认有界独立上下文复核、覆盖/失效/迁移状态。
- 不可变旧包保留；逐项验收和限制见本目录中文升级文档。

# 0.9.6

- 连续 UTF-16 文本读取、literal find、PubMed/Europe PMC 分页与真实计数。
- 版本化 source/span/claim/search-gap/synthesis 契约、权限内报告交付。
- Reviewer V2 的逐结论覆盖、固定版本绑定、真实请求预算与旧 METHOD_V1 兼容。
- 实际 persona/skill/K-Dense 适配和中文证据导航。
- 固定公开文献资料与离线盲评准备入口；不声称科学改进已确立。
