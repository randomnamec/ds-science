# 算力监控与 nf-core 流程地铁图

Science 会话右上角新增「算力与流程」。启动当前会话的受管 Python / R 作业，或项目内通过受支持入口启动 nf-core 流程时，自动展开右侧面板。同一任务不会因轮询重复抢占面板；恢复为新 attempt 时可以再次展开。

## 资源监控

- 本机：CPU 全核心占用、物理内存占用、项目文件系统存储占用。CPU 来自两次系统累计时间采样之差。
- SSH nf-core：复用确切别名，读取服务器 `/proc/stat`、`/proc/meminfo` 与项目文件系统容量；不安装常驻代理。Linux 内存使用 `MemTotal - MemAvailable`。
- 受管远程 Python / R：随 runner 既有健康检查周期返回主机指标，并显示实际采样时间；现有 SSH runner 需更新部署。WSL 使用同一 Linux runner 通道。
- Slurm 缺少计算节点采集时明确标记不可用，不把登录节点占用当成计算节点占用。Colab 未提供指标时也标记不可用。

指标为主机总占用，包含其他程序。存储是容量占用，不是磁盘 I/O；不同系统的物理内存统计口径可能不同。缺失指标显示「不可用」，过期数据带标记。

可见时约每 4 秒更新，空闲面板约每 10 秒更新，同一会话标题栏与面板共享服务端缓存。隐藏页面停止轮询。SSH nf-core 按别名与项目批量读取，设连接、输出大小限制，保留既有会话访问策略。远程失败不隐藏本机指标。

## 流程地铁图

`nfcore launch/resume`、`nfcore docker run -- launch/resume`、`nfcore remote run -- launch/resume` 自动登记到启动项目的 `.science/monitor/runs/*.json`。远程入口记录别名、远端项目与 run directory。监控只读取 `current.json` 指向的本次 attempt，恢复时不会混入旧 attempt。

RNA-seq、scrnaseq、ATAC-seq、ChIP-seq、Sarek 有各自的阶段线路。其他流程以实际观测到的 process 展示，注明顺序不表示依赖。这是实际任务的阶段概览，包含可选分支，不声称是每个 release 的精确完整 DAG。

- 运行中：线路点亮，站点脉动，进入站点的线路流动；支持并行阶段。
- 完成 / 缓存命中：彩色站点、勾号。
- 未观测 / 未启用：灰色；不会根据其他步骤进展推断完成。
- 失败：红色；整体失败或状态未知时，残留的运行事件停止闪烁。

解析 `nextflow.log` 的提交、缓存、完成事件与 `trace.tsv` 记录，重试采用最新状态。计数只覆盖已观测任务，不显示推算的总体百分比；新样本可再次进入此前已完成的阶段。日志有界读取，截断时说明覆盖范围。

支持切换运行、横向滚动、键盘选择站点、查看任务、放大及宿主允许时全屏。首次展示与阶段变化时定位活动站点，常规刷新保留浏览位置；支持减少动态效果与深色主题。

任意外部终端绕开上述入口启动的 Nextflow 不会自动登记。功能不会主动恢复、重启或重放计算。更新远端 nf-core helper 后，按既有 setup 部署匹配的新 bundle；冻结的旧计划保持原样。

## 正在运行的代码

面板下方显示当前任务的代码正文，带行号、语言、所在主机、来源和复制按钮。可以切换并行任务；切换流程时同步切换该流程的 nf-core 任务。

- 受管 Python / R：从作业绑定的冻结 compute-plan 读取提交源码，验证计划与源码的 SHA-256。包含本机、SSH、WSL、Slurm 等使用该执行通道的作业；排队阶段不标成正在执行。
- nf-core：通过本次 attempt 日志中的任务哈希，定位唯一工作目录，读取参数替换后的 `.command.sh` 正文。显示实际内容；不会拿 Nextflow 启动器或 `.command.run` 包装器填充代码区。提交日志只能说明活动任务已交给执行器，因此界面标为「活动任务 · 已提交至执行器」。
- 多个样本或重试任务各自对应实际工作目录；缩写哈希有歧义、代码缺失、路径越界时明确显示正文暂不可用。任务结束后移出运行代码区。

显示的是任务源码范围，没有声称能够定位 CPU 当前执行到的源码行。连接中断时保留最后观测内容并标注状态待核实。每份正文最多 64 KiB；每次读取设总量和任务数上限，截断时提示。代码仅经当前会话的认证监控接口传递，并作为纯文本呈现。

## 验证

`npm run test:compute-monitor` 运行监控测试。`node tests/workbench/compute-monitor-preview.mjs` 创建本地浏览器夹具：流程和 SSH 数据为模拟，本机指标为真实采样，不启动分析或 SSH。使用 gstack `/browse` 检查其打印的 URL；`/__fixture?mode=running|complete|failed|offline` 可切换测试状态。

Nextflow trace、日志与 DAG 机制见[官方文档](https://docs.seqera.io/nextflow/reports)。
