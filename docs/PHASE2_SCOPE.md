# Phase 2 冻结范围

采用原生独立插件；固定 DSH 0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443。源码、源码构建版本与安装闭包分别记录，不改生产 0.1.1-rc.2。根授权附件已原样复制，哈希见 audit/phase2/authorization.json。

仅实现合成数据下的真实 Python/R 持久内核、事务记录、快照/配方/回执/成果版本、确定性核查、两种干净复跑、第二 prefix 重建及宿主/浏览器生命周期。执行面只接收已登记、审查清单允许的代码；不开放任意模型代码。scripted provider 只驱动真实宿主，MODEL_LIVE_TEST 始终 NOT_RUN。

24 类断言、限额、数值及图比较标准在 PHASE2_TEST_PLAN.json，实施前冻结。所有失败保留；OOM 无可靠硬限额时明确 NOT_RUN；系统为 SYNTHETIC_DEV_ONLY，不声称可处理敏感数据或任意恶意同用户进程。C07 仅本机；F02 仅确定性合成报告；原 34 项按完整标准独立评定，B/D/F03 不升级。

SQLite 位于本机 APFS（实际 diskutil 检查，非网络盘；该外部卷未启用全局所有权）。broker 持有数据库和封存目录，内核工作目录不含权威存储。项目同时采用严格路径身份、只读版本/hash 验证和内核沙盒；不会把 chmod 当同用户强安全证明。

发行包包含 worker、审核示例、schema、原生 manifest/preset，解释器通过显式本地 bootstrap 从锁重建；加载/doctor 不自动安装。最终停止测试进程，不发布、不 push，不进入 Phase 3。
