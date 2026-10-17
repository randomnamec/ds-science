> 当前远程算力候选为 0.10.0-dev.8。[项目授权与受管作业](docs/REMOTE_COMPUTE.zh-CN.md)说明真实执行门、CPU/内存/隔离、绘图 300/3600 秒、无限分析与自动监控。SSH/Slurm/Colab 真实验收 NOT_RUN；science_run 的持久变量语义改为冷隔离作业，不能沿用旧内核教程的跨单元变量假设。

# Science Workbench for DeepSeek Harness

面向科研人员的原生 DSH 插件：在同一研究工作区中检索证据、运行 Python/R、保存成果版本、批注、复核和复跑。

## 安装

当前源码版为 **0.10.0-dev.17**，集成 Plottie Spec v2.0.0 顶刊双引擎可复现绘图系统（7 大核心技能 · 72 套 1:1 模板 + 32 类组学 477 套预设）、新图自动视觉分析复刻入库接口（`plottie analyze/ingest`）、以及**渲染后自动弹窗确认打开 Shiny Studio 与永久保留一键重开入口 (`plottie open-shiny` / `open_shiny_studio.command`)**，并包含 分析教程（pipeline-v2，共 78 步）。首次安装源码版后重启 DSH，后续可在界面检查更新。详见[插件更新指南](docs/PLUGIN_UPDATES.zh-CN.md)。下面的 dev.8 包属于保留的历史发行记录。

当前源码版需要 Node.js ≥24 和 DeepSeek Harness **0.2.1-rc.2**，包含七门教程与使用指南风格统一的页面。构建安装包后，在自己的 DSH profile 安装：

```sh
dsh plugin --profile web add /absolute/path/dsh-science-workbench-0.10.0-dev.17.tgz
```

版本必须与宿主配套；不要使用风险豁免绕过 DSH 的兼容性预检：

| Workbench | DSH | 状态 |
|---|---|---|
| 0.10.0-dev.17 | 0.2.1-rc.2 | 当前源码版与安装包 |
| 0.10.0-dev.16 | 0.2.0-rc.2 | 旧宿主版本 |
| 0.10.0-dev.8 | 0.2.0-rc.2 | 独立 AI 复核候选，计算基准不等于生物学验证 |
| 0.9.6 | 0.2.0-rc.2 | 不可变历史安装包与审计保留 |
| 0.9.3 | 0.1.7-rc.2 | 不可变历史版本 |

选择 **Science · 科研工作区** agent preset。在会话里提出研究问题，助手通过 `science_status` 返回成果工作区链接。模型使用 DSH 已配置的原生 provider；插件不收集或保存模型密钥。

先运行安装目录中的 `node bin/science.mjs doctor`。Python 默认 `python3`；R 默认 `Rscript` 且需要 `jsonlite`。可在 profile 的 `science-workbench-service` 配置项设置 `python`、`r` 为现有环境中的可执行文件绝对路径。Python/R 环境和模型权重不随包分发。

## 用法

在左侧导航底部点击 **User guide / 使用指南** 书本入口，右侧打开七格使用画廊；侧栏收起时保留图标，尚未打开对话时也能浏览。对话框上方的 **How to use** 链接也可进入同一份指南。默认英文，左上角 **EN / 中文** 可切换语言，并记住浏览器中的选择。每格配有与分析对应的简笔画封面；点击转录组、单细胞、空间转录组、表观遗传、绘图调整、参考图复现或解读报告，查看提示词、数据与材料、工具与方法以及预期产物。点击 **Copy prompt / 复制提示词**，粘贴到对话框并替换 `<…>` 中的路径与研究信息后发送；浏览或复制示例不会提交分析任务。剪贴板不可用时，文本框会选中提示词以便手动复制。详见 [使用帮助](docs/USAGE_HELP.zh-CN.md)。此功能随当前源码安装提供。

源码新增 **服务器文件与终端**：在 DSH 会话标题旁点击 **服务器**，在原生右侧栏浏览本地/SSH/Colab 目录与文件，下方使用交互终端。独立 Science 工作区也提供右侧文件预览和底部终端。支持图片、PDF、文本、CSV/TSV、JSON、Notebook；Colab 配套连接 Notebook 可从面板下载。使用与验证边界见[文件与终端指南](docs/WORKSPACE_TERMINAL.zh-CN.md)。此改动未写入历史安装包。

帮助卡片中的 **Open tutorial / 进入教程** 提供面向初学者的分步教程：逐步解释原理、理解题、保存进度及使用当前会话模型的 AI 问答。课程关联公开论文与原始 FASTQ；用户点击后才检查、下载或请求运行，并在原生对话核对实际输出。四项研究的全量计算本轮未运行，案例与使用方法见 [分析教程](docs/CLASSROOM.zh-CN.md)。

1. 提出具体交付，例如“检索某靶点的干预证据，输出带来源的证据表”或“分析工作区的 CSV，输出图表、脚本和方法说明”。
2. 助手发现并加载有关技能。小任务直接完成，多阶段工作登记计划；远程或付费操作使用绑定对象和次数的范围授权。
3. 输入与输出作为不可变成果版本保存。Python/R 在每个会话中保留变量；长任务出现在 DSH 原生任务服务中。
4. 从成果卡查看研究关系，建立基于固定版本的下一步问题与会话分支。在「计算状态与用户接管」中查看变量、接管内核并执行自己的代码。作者声明修复后，发现仍保持待复核状态。
5. 下载复跑包后，用 `node bin/science.mjs replay bundle.json NEW_DIRECTORY --execute` 在新目录复跑，比较输出字节。它运行包中实际代码，请使用自己确认过的研究包。

新会话只显示 **Science · 科研工作区**，按任务自动组合证据、计算、图形和审查；旧 preset 可在专用兼容 profile 恢复，旧只读范围保留。恢复工作时打开「任务账本」，核对未完成事项；重启后的内核明确显示 COLD。

六项原则的具体行为、状态和边界见 [设计合同](docs/SIX_PRINCIPLES.zh-CN.md)。

## 内容

- 195 个可发现技能：33 项工作台方法与 nf-core 技能，加上固定版本的 162 项 K-Dense 科研技能；正文按需加载。
- 24 类公开科研数据适配器；`science_connector_catalog` 返回每项操作与参数。它们不是原应用全部私有 MCP 工具的逐函数复制。
- 标准 stdio MCP 服务：`node mcp/server.mjs`。`node bin/science.mjs mcp-config` 输出 DSH 原生 MCP client 配置。
- SQLite 研究记录和内容寻址成果库；版本、声明的依赖、运行、计划、批注、研究分支、记忆与审查通过 ID 关联。
- Python/R 持久内核、原生任务取消、重启中断标记、精确代码导出与复跑比较。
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

## Plottie 顶刊可复现绘图与 Shiny 调参（Spec v2.0.0）

工作台内置 7 大核心双引擎绘图技能（`plot-volcano`、`plot-pca`、`plot-heatmap`、`plot-gsea`、`plot-enrichment-dot`、`plot-enrichment-bar`、`plot-wgcna`，共 **72 套顶刊 1:1 模板** + **32 类组学 477 套预设**），每个技能均具备语义化列名映射（`DataContract`）、样本量统计护栏（`design_guardrail`）、Python (`matplotlib`) 与 R (`ggplot2`) 1:1 双引擎渲染、零外部依赖独立脚本导出及**渲染后自动弹窗确认打开 Shiny Studio + 永久保留一键重开入口**。

```sh
# 1) 浏览模板与完整性校验
science-workbench plottie list plot-volcano
science-workbench plottie verify

# 2) 使用上游结果表一键渲染 PDF/PNG/SVG 并导出独立 R 脚本（渲染后自动弹窗确认是否打开 Shiny 调参）
science-workbench plottie render \
  --skill plot-volcano --template volcano_104632 \
  --input ./deseq2_results.tsv --engine python \
  --output-prefix ./output/volcano_104632 \
  --export-script ./output/volcano_104632_standalone.R \
  --params '{"x_cutoff":1.0,"p_cutoff":0.05,"top_n_labels":8}' \
  --design '{"n_group1":3,"n_group2":3}'

# 3) 若此前选择「暂不打开」，后续随时一键重新打开预载了上次渲染数据与模板的 Shiny Studio
science-workbench plottie open-shiny
# 或双击 ./output/open_shiny_studio.command / open_shiny_studio.html，或点击 DSH 顶栏「Shiny 调参」按钮

# 4) 传入新图片，自动分析色板与版式、Python+R 双引擎 1:1 复刻并加入模板库
science-workbench plottie analyze --image ./my_new_figure.png
science-workbench plottie ingest \
  --image ./my_new_figure.png --skill plot-volcano \
  --template-id volcano_my_custom_2026 --name "Custom Volcano" \
  --input ./deseq2_results.tsv

# 5) 运行完整 RNA-seq 下游端到端示例或启动 Web Studio 门户
node examples/plottie-rnaseq-downstream/run_example.mjs
science-workbench plottie studio --port 8780
```

详细教程与代码示例见 [使用帮助画廊](docs/USAGE_HELP.zh-CN.md#plottie-顶刊可复现绘图系统spec-v200教程与例子) 与 [RNA-seq 下游示例](examples/plottie-rnaseq-downstream/README.md)。

## 独立复核与外部模型

默认 `reviewerEnabled: true`、`reviewPolicy.mode: FULL_DELIVERABLES`；完整交付通过 `science_workflow_complete` 调度复核。已有 profile 的显式关闭保留。配置 `reviewerProvider` 和 `reviewerModel` 使用已有原生 provider。独立复核通过 `ctx.llm.stream` 调用已配置 provider，使用独立上下文且不提供工具；这会产生该 provider 的正常调用费用。每任务最多两个不同交付版本、每会话最多四次尝试和保守 token 总预算；长报告按真实覆盖显示部分复核。

大型科研模型通过自备环境、SSH/Modal，或用户配置的原生 MCP 服务运行。`endpoints` 可将一个名称映射至已注册的 `mcp__server__tool`；`science_endpoint` 记录响应。它不替用户部署模型或自动下载权重。远程任务登记仅保存提交与状态证据；任务控制由原生终端、调度器或 MCP 服务负责。

## 边界

权限来自 DSH 会话的原生文件策略。默认只读策略下，代码写文件会被系统限制；需要保存研究结果时，由用户在 DSH 设置所需工作区权限。插件不会由模型参数提升权限。操作系统文件沙箱不等于网络或敌意代码隔离。

输入依赖仅覆盖显式登记部分，环境记录不是完整锁文件。哈希相同只证明字节相同。计算完成、传输成功、模型审查与科学有效性分别记录。GPU 模型、第三方公开服务、远程账号和真实 DeepSeek 研究质量需要在使用环境单独验证。

详细说明见 [架构与对应关系](docs/DESIGN.md)、[配置](docs/CONFIGURATION.md) 和 [覆盖矩阵](docs/COVERAGE.md)。

本插件依据用户提供的 Claude Science 0.1.53 静态分析借鉴设计，独立实现。参考 [DSH bundle](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/bundle)、[原生 skills](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/skill) 和 [原生 MCP](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/mcp) 接口。


0.9.6 增加连续文本读取、来源索引、固定结论与报告、可选逐结论 Reviewer V2；finalize 不调用模型。见 [科学证据使用说明](docs/SCIENCE_EVIDENCE.zh-CN.md)。工程回归不等于科学输出已经得到盲评证明。

## 0.10.0-dev.4 升级交付

实际版本门、20 类 R/Python 原生图形、认证 Shiny 与默认独立复核见 [需求](docs/UPGRADE_REQUIREMENTS.zh-CN.md)、[架构](docs/IMPLEMENTATION_PLAN.zh-CN.md)、[版本政策](docs/SOFTWARE_VERSION_POLICY.zh-CN.md)、[图形编辑](docs/PLOT_EDITOR.zh-CN.md)、[工作流/兼容](docs/UNIFIED_WORKFLOW.zh-CN.md)、[参数覆盖 CSV](docs/PARAMETER_COVERAGE.csv)、[验收](docs/ACCEPTANCE_REPORT.zh-CN.md)、[限制](docs/KNOWN_LIMITATIONS.zh-CN.md)。真实模型科学内容和跨电脑 HTTPS 浏览器验收未运行，不能视为已通过。

## 参考图复现（0.10.0-dev.5）

参考图的上游结构化解释、数据契约、确切来源解析、原生映射、分层验证、有界修复与 Shiny 比较见 [用户指南](docs/FIGURE_RECONSTRUCTION.zh-CN.md)、[IR/工具合同](docs/FIGURE_IR.zh-CN.md) 与 [验收](docs/FIGURE_ACCEPTANCE.zh-CN.md)。图像/文本解释不认证科学含义；视觉检查与独立评审保持实际状态。新增 science-figure-reconstruction 自动进入现有技能发现，共 34 原生方法 + 162 固定 K-Dense 技能。旧包、记录及原生 renderer/版本/复核语义保留。
