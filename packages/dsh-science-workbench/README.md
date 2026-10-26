# Science Workbench for DeepSeek Harness

在同一研究工作区中检索证据、运行 Python/R、绘图、学习分析流程、保存成果版本、复核和复跑。

源码新增运行与模型请求记录、Prompt 分块留档及只读事件续读，默认策略使用 DeepSeek；配置、接口和验证范围见 [P0 运行记录](docs/P0_RUNTIME.zh-CN.md)。

P1 已增加原生工具、SSH 作业与产物的运行链路、成果反查和复现包溯源导出；见 [P1 接口与验证范围](docs/P1_RUN_CHAIN.zh-CN.md)。

右上角「算力与流程」支持本地/SSH CPU、内存、磁盘监控，以及随 nf-core 任务事件更新的流程地铁图；启动计算时自动展开。[使用范围与验证说明](docs/COMPUTE_MONITOR.zh-CN.md)。

## 安装

当前源码版为 **0.10.0-dev.39**，要求 Node.js ≥24 和 DSH **0.2.1-rc.3**。安装到自己的 DSH profile：

```sh
dsh plugin --profile web add "git+https://github.com/randomnamec/ds-science.git#main"
dsh --profile web
```

也可安装已构建的产品包：

```sh
dsh plugin --profile web add /absolute/path/dsh-science-workbench-0.10.0-dev.23.tgz
```

重启后选择 **Science · 科研工作区**。模型使用 DSH 已配置的原生 provider；运行目录中的 `node bin/science.mjs doctor` 可检查环境。

支持 Windows 10/11 x64、Linux 和 macOS。Windows 默认使用 `python.exe`（建议 Python 3.12），Linux/macOS 默认 `python3`；R 默认 `Rscript` 且需要 `jsonlite`；选择 WSL2 时使用 Ubuntu 内的 R。可在 profile 的 `science-workbench-service` 中配置 `python` 和 `r` 的绝对路径。具体分析包、模型权重和远程账号按任务准备。版本更新与兼容问题见[插件更新](docs/PLUGIN_UPDATES.zh-CN.md)，详细设置见[配置](docs/CONFIGURATION.md)。

Windows 可下载并解压仓库，双击 `scripts/windows/install-workbench.cmd`，在向导中选择原生或 WSL2 Ubuntu 24.04 LTS。向导检测依赖并提供安装入口，检查通过后保存启动设置。发布包在 `bin/windows/` 提供同一套脚本。详细步骤见 [Windows 安装与使用](docs/WINDOWS.zh-CN.md)及 [WSL2 指南](docs/WSL2.zh-CN.md)。

## 用法

在左侧导航底部点击 **User guide / 使用指南** 书本入口，右侧打开七格使用画廊；侧栏收起时保留图标，尚未打开对话时也能浏览。对话框上方的 **How to use** 链接也可进入同一份指南。默认英文，左上角 **EN / 中文** 可切换语言，并记住浏览器中的选择。每格配有与分析对应的简笔画封面；点击转录组、单细胞、空间转录组、表观遗传、绘图调整、参考图复现或解读报告，查看提示词、数据与材料、工具与方法以及预期产物。点击 **Copy prompt / 复制提示词**，粘贴到对话框并替换 `<…>` 中的路径与研究信息后发送；浏览或复制示例不会提交分析任务。剪贴板不可用时，文本框会选中提示词以便手动复制。详见 [使用帮助](docs/USAGE_HELP.zh-CN.md)。此功能随当前源码安装提供。

源码新增 **服务器文件与终端**：在 DSH 会话标题旁点击 **服务器**，在原生右侧栏浏览本地/SSH/Colab 目录与文件，下方使用交互终端。独立 Science 工作区也提供右侧文件预览和底部终端。支持图片、PDF、文本、CSV/TSV、JSON、Notebook；Colab 配套连接 Notebook 可从面板下载。使用与验证边界见[文件与终端指南](docs/WORKSPACE_TERMINAL.zh-CN.md)。此改动未写入历史安装包。

帮助卡片中的 **Open tutorial / 进入教程** 提供面向初学者的分步教程：逐步解释原理、理解题、保存进度及使用当前会话模型的 AI 问答。课程关联公开论文与原始 FASTQ；用户点击后才检查、下载或请求运行，并在原生对话核对实际输出。四项研究的全量计算本轮未运行，案例与使用方法见 [分析教程](docs/CLASSROOM.zh-CN.md)。

1. 提出具体交付，例如“检索某靶点的干预证据，输出带来源的证据表”或“分析工作区的 CSV，输出图表、脚本和方法说明”。
2. 助手发现并加载有关技能。小任务直接完成，多阶段工作登记计划；远程或付费操作使用绑定对象和次数的范围授权。
3. 输入与输出作为不可变成果版本保存。`science_run` 以隔离作业运行 Python/R；跨作业的数据通过成果文件传递，长任务可查看状态并取消。
4. 从成果卡查看研究关系，建立基于固定版本的下一步问题与会话分支。在「计算状态与用户接管」中查看变量、接管内核并执行自己的代码。作者声明修复后，发现仍保持待复核状态。
5. 下载复跑包后，用 `node bin/science.mjs replay bundle.json NEW_DIRECTORY --execute` 在新目录复跑，比较输出字节。它运行包中实际代码，请使用自己确认过的研究包。

新会话只显示 **Science · 科研工作区**，按任务自动组合证据、计算、图形和审查；旧 preset 可在专用兼容 profile 恢复，旧只读范围保留。恢复工作时打开「任务账本」，核对未完成事项；重启后的内核明确显示 COLD。

成果续接、计算控制和复核操作见[工作区操作](docs/SIX_PRINCIPLES.zh-CN.md)。

源码支持 VCF、BED、GTF、GFF/GFF3、FA/FASTA 和 YAML/YML 文本成果，独立复核可读取其有界文本预览。`science_artifact` 对超过 32 MiB 的文件流式计算 SHA-256，保存路径、大小和哈希的外部引用，不复制到 blobs；原文件必须保留，使用前重新核验。受管理本地计算流式复制到隔离作业并再次校验；SSH、Slurm、WSL、Colab 的外部引用传输尚不支持。大文本只预览首 1 MiB，复核最多读取 16000 字符；全文分析请生成有界的派生产物。外部引用的下载和复跑包包含引用清单，复跑时通过 `--external-root /original/or/relocated/workspace` 明确提供原文件根目录，CLI 流式复制并校验输入。

成果卡和 `science_status` 会显示 `STALE_INPUT`，指出声明的直接或间接上游已有同名新版本；历史成果、批注与复核仍绑定原版本。成果卡的「提交独立复核」使用现有模型配置、共享预算和数据上传授权，未启用或未授权时返回具体原因。Python 默认使用 Agg、固定 `svg.hashsalt` 和 `SOURCE_DATE_EPOCH=0`，消除 Matplotlib SVG 的随机 ID 与默认时间差异；显式设置日期、随机数据、字体或环境变化仍可能导致字节不同。受管理 runner 更新时须同步分发 `workers/python_defaults.py`；默认值版本写入新作业规格，旧作业仍按其原规格执行。

## 内容

- 196 个可发现技能：34 项工作台方法与 nf-core 技能，加上固定版本的 162 项 K-Dense 科研技能；正文按需加载。
- 24 类公开科研数据适配器；`science_connector_catalog` 返回每项操作与参数。
- 标准 stdio MCP 服务：`node mcp/server.mjs`。`node bin/science.mjs mcp-config` 输出 DSH 原生 MCP client 配置。
- SQLite 研究记录和内容寻址成果库；版本、声明的依赖、运行、计划、批注、研究分支、记忆与审查通过 ID 关联。
- Python/R 隔离作业、任务取消、状态记录、精确代码导出与复跑比较。
- 经过 DSH 登录认证的 `/science` 工作区。公开 API 原始响应、模型响应都作为资料处理。

## K-Dense 科研技能

自 0.9.3 起集成 [Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills)，使用 `kdense-*` 命名空间保留来源，避免覆盖原有方法。可直接说“用 kdense-scanpy 检查单细胞数据的质控条件”或“用 kdense-statistical-analysis 检查这个统计设计”。`science_discover` 同时支持中文检索和 `source: kdense` 筛选，选定后由原生 `skill` 工具加载正文与资源位置。

```sh
science-workbench skills search '单细胞 质控 聚类'
science-workbench skills info kdense-scanpy
science-workbench skills verify
```

技能安装包括脚本、参考资料和许可证；Python 包、模型权重、账号及外部 MCP 服务在具体任务中另行检查。上游四项 `docx/pdf/pptx/xlsx` 因单独许可限制未纳入，使用宿主已有文档工具。见 [集成、依赖与来源说明](docs/KDENSE.zh-CN.md)。

## nf-core 生物信息学流程

告诉 Science：“用 nf-core 处理这些 RNA-seq 数据，先检查样本设计与运行条件。”它会按需加载新增的 4 个 skills，并可通过 Nextflow 调用选定 pipeline。入口包括 rnaseq、scrnaseq、atacseq、chipseq、sarek；完整目录由 nf-core/tools 动态发现，不限于这些例子。

```sh
science-workbench nfcore doctor
science-workbench nfcore catalog
science-workbench nfcore list
```

辅助脚本提供固定 commit 的元数据检查、样本表校验、运行包准备、显式执行、状态收集和精确 resume。每次尝试保存命令、参数、配置、日志、trace、report 与 timeline。Nextflow、nf-core/tools 和 Java 可由下面的 Docker 镜像提供；Docker 引擎、参考数据和资源配置仍需在实际执行环境准备。详见 [nf-core 使用说明](docs/NFCORE.zh-CN.md)。

0.8.0 提供 [Docker 简化运行方式](docs/NFCORE_DOCKER.zh-CN.md)：一次构建把 Java、Nextflow 和 nf-core/tools 封装到运行镜像，宿主机使用 Docker 与 Python 3.9+。`science-workbench nfcore docker build --execute` 构建后，可用 `docker smoke` 检查真实容器任务与缓存，再用 `docker run --project PROJECT -- prepare/launch/resume ...` 处理研究。这里的 `docker ...` 子命令均接在 `science-workbench nfcore` 后面。项目、缓存和日志留在磁盘；流程各步骤使用自己的镜像。

## 绘图教程与实战例子

工作台内置 7 大核心双引擎绘图技能（`plot-volcano`、`plot-pca`、`plot-heatmap`、`plot-gsea`、`plot-enrichment-dot`、`plot-enrichment-bar`、`plot-wgcna`，共 **72 套顶刊 1:1 模板** + **32 类组学 477 套预设**），每个技能均具备语义化列名映射（`DataContract`）、样本量统计护栏（`design_guardrail`）、Python (`matplotlib`) 与 R (`ggplot2`) 1:1 双引擎渲染、零外部依赖独立脚本导出及**渲染后自动弹窗确认打开 Shiny Studio + 永久保留一键重开入口**。

「图形调参」会优先检查工作区当前打开的 CSV / TSV；未选择表格时，检查工作区根目录及 `data`、`results`、`output`、`tables` 等常用目录（最多 8 个目录、6 个候选表）。也可以在图形总览或调参页选择本地表格。系统按列名及前 500 行数据匹配七类图形，显示推荐依据和缺少的输入；点击推荐卡片后直接载入同一份完整数据，并选择匹配的模板。表达矩阵可推荐 PCA 与热图，差异表达结果可推荐火山图，已有富集或模块结果可推荐相应展示；推荐不代替上游统计分析。输入限 UTF-8 CSV / TSV、8 MiB、256 列。数据临时保存在本机服务内存中，1 小时后过期，重启服务后需重新选择。点击「运行并预览」生成图片，也可启用自动更新。

```sh
# 1) 浏览模板与完整性校验
science-workbench figure list plot-volcano
science-workbench figure verify

# 2) 使用上游结果表一键渲染 PDF/PNG/SVG 并导出独立 R 脚本（渲染后自动弹窗确认是否打开 Shiny 调参）
science-workbench figure render \
  --skill plot-volcano --template volcano_104632 \
  --input ./deseq2_results.tsv --engine python \
  --output-prefix ./output/volcano_104632 \
  --export-script ./output/volcano_104632_standalone.R \
  --params '{"x_cutoff":1.0,"p_cutoff":0.05,"top_n_labels":8}' \
  --design '{"n_group1":3,"n_group2":3}'

# 3) 若此前选择「暂不打开」，后续随时一键重新打开预载了上次渲染数据与模板的 Shiny Studio
science-workbench figure open-shiny
# 或双击 ./output/open_shiny_studio.command / open_shiny_studio.html，或点击 DSH 顶栏「Shiny 调参」按钮

# 4) 传入新图片，自动分析色板与版式、Python+R 双引擎 1:1 复刻并加入模板库
science-workbench figure analyze --image ./my_new_figure.png
science-workbench figure ingest \
  --image ./my_new_figure.png --skill plot-volcano \
  --template-id volcano_my_custom_2026 --name "Custom Volcano" \
  --input ./deseq2_results.tsv

# 5) 运行完整 RNA-seq 下游端到端示例或启动 Web Studio 门户
node examples/figure-rnaseq-downstream/run_example.mjs
science-workbench figure studio --port 8780
```

详细教程与代码示例见 [使用帮助画廊](docs/USAGE_HELP.zh-CN.md#绘图教程与实战例子) 与 [RNA-seq 下游示例](examples/figure-rnaseq-downstream/README.md)。

## 独立复核与外部模型

默认 `reviewerEnabled: true`、`reviewPolicy.mode: FULL_DELIVERABLES`；完整交付通过 `science_workflow_complete` 调度复核。已有 profile 的显式关闭保留。配置 `reviewerProvider` 和 `reviewerModel` 使用已有原生 provider。独立复核通过 `ctx.llm.stream` 调用已配置 provider，使用独立上下文且不提供工具；这会产生该 provider 的正常调用费用。每任务最多两个不同交付版本、每会话最多四次尝试和保守 token 总预算；长报告按真实覆盖显示部分复核。

大型科研模型通过自备环境、SSH/Modal，或用户配置的原生 MCP 服务运行。`endpoints` 可将一个名称映射至已注册的 `mcp__server__tool`；`science_endpoint` 记录响应。它不替用户部署模型或自动下载权重。远程任务登记仅保存提交与状态证据；任务控制由原生终端、调度器或 MCP 服务负责。

## 边界

权限来自 DSH 会话的原生文件策略。默认只读策略下，代码写文件会被系统限制；需要保存研究结果时，由用户在 DSH 设置所需工作区权限。插件不会由模型参数提升权限。操作系统文件沙箱不等于网络或敌意代码隔离。

输入依赖仅覆盖显式登记部分，环境记录不是完整锁文件。哈希相同只证明字节相同。计算完成、传输成功、模型审查与科学有效性分别记录。GPU 模型、第三方公开服务、远程账号和真实 DeepSeek 研究质量需要在使用环境单独验证。

详细说明见 [工作区说明](docs/DESIGN.md)、[配置](docs/CONFIGURATION.md) 和 [功能清单](docs/COVERAGE.md)。

## 证据与报告

记录连续文本、来源片段、结论和固定报告；可按结论调用独立复核。`finalize` 固定当前报告及其依赖，不调用模型。操作方法见[科学证据](docs/SCIENCE_EVIDENCE.zh-CN.md)。

## 参考图复现

按参考图建立结构化绘图任务，核对数据契约、参数和输出。支持原生图形、分层检查、有界修复与 Shiny 调参。使用方法见[参考图复现](docs/FIGURE_RECONSTRUCTION.zh-CN.md)、[图形编辑](docs/PLOT_EDITOR.zh-CN.md)和[版本设置](docs/SOFTWARE_VERSION_POLICY.zh-CN.md)。

Windows 保留 PowerShell 与原生 Python/R 运行，也可按项目选择 WSL2 Ubuntu 24.04 LTS，用 Bash、Linux Python/R 和绘图环境。安装与启动见 [Windows 使用指南](docs/WINDOWS.zh-CN.md)，WSL2 准备、路径和测试范围见 [WSL2 使用指南](docs/WSL2.zh-CN.md)。

## 复用本地 SSH 服务器

Science 页的「计算后端与能力证据」可直接输入本地 `~/.ssh/config` 中的别名，例如 `PI`。点击「接入 SSH 服务器」后，插件创建只包含所需主机及跳板引用的固定配置快照，调用本机 OpenSSH，在远端用户的 `~/.local/share/ds-science/backends/` 中部署自带运行器并记录能力探测。已有的 SSH 注册请求也有同样的配置按钮；可把误写的 `pi-ssh` 改为实际别名 `PI`。私钥由 OpenSSH 使用，插件不读取私钥正文，也不自动接受主机指纹。带 `Match`、`ProxyCommand` 或其他可执行指令的配置需手动提供已审核快照。

此操作只授予当前项目 1 小时的连接与探测权限。分析任务继续使用项目执行授权、固定代码审查、精确上传范围和软件版本选择，并通过作业 ID 监控与回收结果。SSH 主机需普通 Linux 用户、Python >=3.9、Bubblewrap、用户级 systemd、linger 及资源控制；缺少能力时不能宣称已可执行。运行器部署不安装系统或科研软件包。

独立 CLI（同一 state-root 不能被运行中的桌面宿主占用）：

```sh
science-workbench compute-ssh-setup --alias PI --state-root /absolute/private/science-state --project-root /absolute/project --connect-and-install
```

使用 Node >=24 运行 `examples/remote-compute/ssh-demo.mjs --execute --keep-current --alias PI --output /absolute/new/python-demo`，可在指定服务器上验证 1 CPU、512 MB、最长 60 秒的模拟分析及结果哈希。加 `--r` 验证 R。只发送例子生成的代码和数值，不读取科研数据；`--keep-current` 仅作用于此测试。输出 `result.json`、`evidence.json` 与持久作业记录。
