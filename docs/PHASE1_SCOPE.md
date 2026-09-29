# Phase 1 范围冻结（2026-09-26）

授权源：根目录 PHASE1_AUTHORIZATION.md（从用户提供的 Downloads 文件原样复制）。原设计和 Phase 0 历史保留。原生独立插件路线获本阶段批准；完整产品设计仍 PROPOSED。

交付三工具 science_doctor、science_project_open、science_file_fingerprint，原生 bundle、科研 preset、真实 DSH Web 最小展示及本地安装包。仅合成数据；单文件默认 16 MiB。模型、Python/R、连接器、Reviewer、远程计算均不实现/不调用。

宿主固定 deepseek-ai/deepseek-harness@477b4f420553e8a52c2fbccc464d7561b239c443，报告版本 0.1.7-rc.2 待源码/构建/CLI 三重核实。不切换基线。源码与依赖置 .phase1/；包源码置 packages/dsh-lab-science/；审计及测试证据置 audit/phase1/。现有生产 DSH 不修改。

隔离使用专属 HOME、DSH_HOME、profile、测试项目、回环端口和环境白名单。开发下载与测试分离，依赖安装默认禁用 lifecycle，逐项审核后才执行必需构建。运行时执行层阻断外部网络和无关子进程；无强 OS 隔离时明示合成数据开发限制。测试 provider 明确 SCRIPTED，不进入发行包；真实宿主执行和模型替身结果分列。

完成固定计划的 P1-01～12；失败日志追加留存。必须实际打包安装、注册、调度、持久化、取消、真浏览器回放及卸载。原 34 项验收不变，完整覆盖才更新，否则保持 NOT_RUN 并指向局部证据。

停止条件：完成 Phase 1 后停止；Phase 2 未授权。外部模型预算为 0；不发布、不 push、不改全局配置。
