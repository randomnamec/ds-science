# Phase 1 完成报告

**STATUS: PASS — 仅 Phase 1 最小原生插件与真实集成验证。完整科研产品、DeepSeek 模型能力、Claude Science 对标能力均未宣告通过。**

本轮采用原生独立 DSH 插件路线，完成原创源码、可安装 tarball、research preset、三个真实工具及通用 Web 工具卡。研发由 Codex 完成；产品代码不依赖 Claude、Codex、OpenAI 或 Rosalind 登录。未来默认 DSH + 用户配置的 DeepSeek 路径仍须实际模型验证。

## 实际宿主与产物

|项目|事实与证据|
|---|---|
|上游|[deepseek-ai/deepseek-harness 固定 commit](https://github.com/deepseek-ai/deepseek-harness/tree/477b4f420553e8a52c2fbccc464d7561b239c443)，源码 package、CLI package、构建 `--version` 均为0.1.7-rc.2；未猜tag、未切master/latest|
|实际CLI|`/Volumes/d/codex/ds_science/.phase1/upstream/apps/cli/lib/bin.js`；来自该干净源码的本地完整构建；hash、原依赖锁和构建文件清单见 [UPSTREAM_LOCK](UPSTREAM_LOCK.json)|
|隔离|`.phase1/dsh-home` / profile science / 127.0.0.1:18971；另一个全新 `.phase1/clean-dsh-home` / 18972 验证同一发行包；专属HOME、环境白名单、进程策略|
|生产DSH|Phase0确认的0.1.1-rc.2保持未升级；本轮未声明兼容。只检查允许的非敏感元数据，覆盖限制见 [隐私报告](../audit/phase1/PRIVACY_AND_EGRESS.md)|
|源码|[packages/dsh-lab-science](../packages/dsh-lab-science/README.md)，原生bundle、project service、scoped tools、persona；无专有第三方表达性代码复制|
|发行包|[dsh-lab-science-0.1.0-phase1.2.tgz](../dist/dsh-lab-science-0.1.0-phase1.2.tgz)，SHA-256 `1d9deaa7c0df258ec5d6caa7af2ba8a30b9ac1437de477d546de493974e29d2a`；8个文件，包与已安装副本逐字节一致；[检查记录](../audit/phase1/release-inspection.json)|

## 实现与验证

- `science_doctor`：实际版本、会话绑定、存储access检查、服务存在性；策略配置与独立探测明确区分；模型NOT_RUN，Python/R等UNSUPPORTED。
- `science_project_open`：只接受启动允许的alias，匹配真实会话workspace，持久ID重复及重启一致，拒绝跨会话/跨项目扩大权限。
- `science_file_fingerprint`：通过原生FS读取实际普通文件字节，SHA-256与标准abc向量及独立shasum一致；路径、symlink、类型、大小、读取变化、权限、取消/超时均有真实负例。
- Web：真Chrome提交调用、点击停止；持久通用卡显示项目、成功/错误/取消。修改fixture并重启后旧摘要保留，刷新无新执行/读取，显式重算才有新摘要；卸载插件后旧卡仍能显示。
- 生命周期：原生setBundleEnabled真实销毁服务和当前会话工具注册；CLI remove真实移除包；普通preset可创建会话；最后两实例端口/进程/锁已清理，测试provider也已卸载。合成项目元数据、历史和失败证据保留。

[12类子测试结果](PHASE1_TEST_RESULTS.json)全部PASS；最终真实宿主套件19/19，保存三轮共57项工具尝试及全部浏览器/命令记录。测试模式为REAL_HOST_SCRIPTED_PROVIDER等明确分层，只有模型输出和取消窗口节流使用test doubles；工具、字节、宿主调度、持久事件和浏览器均为真实执行。原34项验收定义及结果枚举未改，只有完整覆盖的A01/A02/A04更新为PASS，其余31项NOT_RUN（有局部证据也不推导父项通过）。

源码/契约与原生接口映射见 [PHASE1_CONTRACTS](PHASE1_CONTRACTS.md)；重跑命令见 [中文上手说明](PHASE1_GETTING_STARTED.md)。浏览器日期目录、原始事件、失败原因与修复见 [证据清单](../audit/phase1/EVIDENCE_MANIFEST.json) 和 [失败记录](../audit/phase1/FAILURES_AND_RETESTS.md)。关键事实均链接固定commit或本地运行证据；未运行能力仍UNKNOWN/NOT_RUN/UNSUPPORTED。

## 风险与阶段边界

1. 只验证0.1.7-rc.2固定源码构建、Node26.5.0、macOS arm64；本机0.1.1-rc.2及其他发布包未测。当前源码布局出现过祖先根package.json导致上游模块解析失败；移走本次新增开发清单后恢复，未修改上游；见 [兼容矩阵](COMPATIBILITY.md)。
2. 文件前后元数据检查不是不可变快照，不能声称抵御同权限攻击者的任意目录置换；最小JSON存储不是完整事务数据库。当前仅合成数据，敏感科研数据不支持。
3. 宿主已知模型/日志上传/遥测/反馈出口关闭；JS与OS拒绝探针真实通过，但不是全系统外发形式化证明。生产元数据首次样本在中途，未读取配置内容或真实秘密；不夸大前后比较范围。
4. 普通preset对照是本次明确配置的空工具standard；没有宣称完整默认coding preset回归。通用卡验证包括插件缺失降级，没有宣称任意损坏DSH journal都可恢复。
5. 没有Python/R内核、连接器、任务/证据图谱、Reviewer、科学复跑、远程计算或模型比较；未拆解许可UNKNOWN的闭源组件。

**MODEL_LIVE_TEST: NOT_RUN — 本阶段外部模型预算为0，scripted provider结果不是DeepSeek模型验证。**

**PRODUCTION_DSH_CHANGED: NO — 本项目没有升级或写入生产DSH；证据和元数据覆盖范围如上。**

**NEXT_PHASE_TECHNICALLY_READY: YES，仅表示Phase1有限集成门槛满足，可在另行授权后规划Phase2。** 下一阶段应先解决强文件/worker隔离、事务记录、真正Python/R内核和干净环境复跑；不能以此报告代替这些验收。

**NEXT_PHASE_AUTHORIZED: NO。** 已停止；未进入Phase2，未发布、未push。
