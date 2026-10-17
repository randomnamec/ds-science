# Science Workbench for DeepSeek Harness

Science Workbench 是面向科研人员的 DeepSeek Harness（DSH）原生工作台。它把科研技能发现、公开数据检索、Python/R 计算、成果版本、独立复核、复跑和 nf-core 生物信息学流程接入同一个可追溯工作区。

当前独立复核候选版本为 **0.10.0-dev.8**，包含 **196 项技能**：34 项工作台与 nf-core 方法，以及固定版本的 162 项 K-Dense 科研技能。当前入口是 `packages/dsh-science-workbench/`，不是旧的 `dsh-lab-science` Phase3B 启动器。

> 0.10.0-dev.8 在独立安全与科学复核后修复远端撤销同步、完整代码/固定数据/依赖元数据上传授权、排队后的软件与文件漂移、图稿导出证据链及 R 未中心化缩放；独立 AI 复核范围与剩余 NOT_RUN 见 [复核交付报告](docs/REMOTE_COMPUTE_AUDITED.zh-CN.md)。它包含 dev.6 增加的项目限额授权、统一受管作业、Linux/SSH 与 Slurm 适配及官方 Colab MCP 内部桥接。绘图默认 300 秒、最高 3600 秒；明确授权的分析可无限时长并自动监控。真实 SSH/Slurm/Colab 验收为 NOT_RUN。`science_run` 改为隔离作业，变量不跨作业保留；本地数据与中间结果通过不可变 artifact 连接。详见 [远程算力与权限说明](packages/dsh-science-workbench/docs/REMOTE_COMPUTE.zh-CN.md) 和 [本轮交付报告](docs/REMOTE_COMPUTE_IMPLEMENTATION.zh-CN.md)。

> dev.8 候选安装入口是 `dist/dsh-science-workbench-0.10.0-dev.8.tgz`，根组合包另见交付索引。GitHub 审查分支为 `codex/remote-compute-audited-dev.8`；PR 合并前，下面历史安装示例的 `#main` 不包含此候选。

> 0.9.6 可以开展有人协助的内测，但不是“科研人员无需协助即可稳定用于实际课题”的正式结论。0.9.6 已在 DSH 0.2.0-rc.2 完成安装与原生回归；真实 Docker、本地 FASTQ 的完整 nf-core/rnaseq 和科学复核证据来自不可变的 0.9.3 验收，未冒充本轮重跑。真实 DeepSeek 科研流程和独立研究者试用仍未完成。当前样本缺少主实验设计表，因此现有生物学解释不能作为确认性结论。

> 0.10.0-dev.5 新增参考图 → FigureRecipe → DataContract → 原生 PlotSpec → 分层验证/有界修复 → 认证 Shiny。详见 [参考图复现指南](packages/dsh-science-workbench/docs/FIGURE_RECONSTRUCTION.zh-CN.md) 和 [实施报告](docs/FIGURE_IMPLEMENTATION_REPORT.zh-CN.md)。视觉模型检查/独立科学评审保持实际 NOT_RUN；历史候选保留。

> 前轮 0.10.0-dev.4 实现实际执行器版本门、20 类 R/Python 原生图形与认证 Shiny、单入口语义工作流和默认有界独立复核。工程实测和 NOT_RUN 边界见 [实施报告](docs/UPGRADE_IMPLEMENTATION_REPORT.zh-CN.md) 与 [逐项验收](packages/dsh-science-workbench/docs/ACCEPTANCE_REPORT.zh-CN.md)。0.9.6 安装包、历史审计和既有状态保留；以下 0.9.6 段落是旧发行记录，不代表新候选部署到生产。

## 快速导航

- 源码版 **0.10.0-dev.17**：集成 **Plottie Spec v2.0.0 顶刊双引擎可复现绘图系统**（7 大核心技能 · 72 套顶刊 1:1 模板 + 32 类组学 477 套预设）、**新图自动视觉解析与 1:1 复刻入库接口 (`plottie analyze/ingest`)**、**渲染后自动弹窗确认打开 Shiny Studio 与永久保留一键重开入口 (`plottie open-shiny` / `open_shiny_studio.command`)** 及完整教程示例；保留 dev.14 自动更新修复与 分析教程（pipeline-v2，共 78 步）。首次使用及私有仓库访问见[插件更新](packages/dsh-science-workbench/docs/PLUGIN_UPDATES.zh-CN.md)。下列 dev.8 审计与历史安装包记录保持原样。

- 新增：左侧导航常驻 **User guide / 使用指南** 书本入口，打开右侧七格使用画廊；对话框上方的 **How to use** 也可进入。每类分析配有简笔画封面、提示词、数据材料和工具方法；默认英文，左上角可切换中文。详见 [使用帮助](packages/dsh-science-workbench/docs/USAGE_HELP.zh-CN.md)，入口随当前源码安装提供。

- [分析教程（源码）](packages/dsh-science-workbench/docs/CLASSROOM.zh-CN.md)：七类公开原始数据课程，逐步解释原理、理解题与 AI 问答；由用户启动下载和分析，学习进度与实际执行状态分别记录。

- [新增：服务器文件浏览、预览与 SSH/Colab 交互终端（源码）](packages/dsh-science-workbench/docs/WORKSPACE_TERMINAL.zh-CN.md)

- [产品说明与完整用法](packages/dsh-science-workbench/README.md)
- [配置、权限、MCP、复核与复跑](packages/dsh-science-workbench/docs/CONFIGURATION.md)
- [nf-core 分析指南](packages/dsh-science-workbench/docs/NFCORE.zh-CN.md)
- [nf-core Docker 指南](packages/dsh-science-workbench/docs/NFCORE_DOCKER.zh-CN.md)
- [当前交付、证据和历史版本索引](docs/DELIVERY_INDEX.md)
- [服务器迁移与续接记录](docs/SERVER_HANDOFF.zh-CN.md)

## 安装

### 环境要求

- Linux 或 macOS
- Node.js 24 或更高版本
- DeepSeek Harness `0.2.1-rc.2`（当前源码版 0.10.0-dev.17）
- Python：默认使用 `python3`
- R：默认使用 `Rscript`，并需要 `jsonlite`
- nf-core Docker 分析还需要 Docker；参考数据、磁盘、内存和 CPU 需按流程配置

版本配套关系：当前源码版 0.10.0-dev.17 对应 DSH `0.2.1-rc.2`；0.10.0-dev.16 及更早源码版对应 `0.2.0-rc.2`。历史 0.9.6 对应 DSH `0.2.0-rc.2`；不可变的 0.9.3 对应 DSH `0.1.7-rc.2`。遇到兼容性拒绝时应换用配套版本，不要用 `allow-version` 绕过预检。

克隆私有仓库并进入项目：

```sh
git clone https://github.com/randomnamec/ds-science.git
cd ds-science
```

仓库根目录本身声明为 `dsh-science-workbench` 组合包，可通过已配置私有仓库认证的 Git spec 交给 DSH 插件管理器；安装后会出现在 profile 的 bundle 列表中：

```sh
dsh plugin --profile web add "git+https://github.com/randomnamec/ds-science.git#main"
dsh --profile web
```

如果此前曾从仓库根安装过旧名称的普通依赖，先移除它再重新安装：

```sh
dsh plugin --profile web remove dsh-lab-science-development
dsh plugin --profile web add "git+https://github.com/randomnamec/ds-science.git#main"
```

需要固定、不可变的发行内容时，使用仓库中的 0.9.6 tgz。先核对安装包：

```sh
sha256sum dist/dsh-science-workbench-0.9.6.tgz
```

期望 SHA-256：

```text
314d04f8d4b2adcf0fc2c87a35785f0f9d2cbabb504fb79fe9105a5c586b1832
```

再安装到已有 DSH profile：

```sh
dsh plugin --profile web add "$(pwd)/dist/dsh-science-workbench-0.9.6.tgz"
dsh --profile web
```

随后选择 **Science · 科研工作区**。如需隔离 profile，可先创建再安装：

```sh
dsh science --from-default-profile web --no-open
dsh plugin --profile science add "$(pwd)/dist/dsh-science-workbench-0.9.6.tgz"
dsh --profile science
```

安装后，在插件安装目录运行环境检查：

```sh
node bin/science.mjs doctor
```

Python、R、状态目录和独立复核模型的配置方法见[配置说明](packages/dsh-science-workbench/docs/CONFIGURATION.md)。插件不收集或保存模型密钥，模型调用使用 DSH 中已配置的原生 provider。

## 使用方法

在 **Science · 科研工作区** 中直接描述研究目标，例如：

```text
检索某靶点的干预证据，输出带来源的证据表，并登记原始响应和结论。

分析工作区中的 CSV，输出图表、统计结果、实际执行脚本和方法说明。

检查这批双端 bulk RNA-seq 的样本设计，冻结 nf-core/rnaseq 运行方案；先不要执行。

复核指定成果的统计设计、关键数值和结论，列出需要修订的问题。
```

工作台会按任务加载技能，并把输入、代码、运行、输出、批注和复核状态关联到不可变成果版本。复杂、付费或远程操作仍需按对象和次数授权。

### 技能与 MCP

```sh
science-workbench skills search '单细胞 质控 聚类'
science-workbench skills info kdense-scanpy
science-workbench skills verify
science-workbench mcp-config
```

标准 stdio MCP 服务入口为：

```sh
node mcp/server.mjs
```

### nf-core

先做只读环境检查和流程发现：

```sh
science-workbench nfcore doctor
science-workbench nfcore catalog
science-workbench nfcore list
```

使用 Docker 路径时：

```sh
science-workbench nfcore docker doctor
science-workbench nfcore docker build --execute
science-workbench nfcore docker smoke --project /absolute/project --execute
```

正式运行前必须明确物种、测序类型、单/双端、样本关系、分组、批次、参考资源、流程 release、计算资源和输出验收项。完整准备、执行、恢复及结果解读流程见 [nf-core 指南](packages/dsh-science-workbench/docs/NFCORE.zh-CN.md)。

### Plottie 顶刊可复现绘图与 Shiny 调参（Spec v2.0.0）

工作台在 `science-figure-style` 下内置了 **Plottie Spec v2.0.0 顶刊可复现模板系统**（涵盖 `plot-volcano`、`plot-pca`、`plot-heatmap`、`plot-gsea`、`plot-enrichment-dot`、`plot-enrichment-bar`、`plot-wgcna` 7 大核心双引擎技能 · **72 套顶刊 1:1 模板** + **32 类组学 477 套预设**）。你既可以在界面左上/左侧的 **「如何使用 / How to use」** 画廊中选择「各类生物信息学图像绘图与调整」或「复现好图」复制提示词，也可以通过 CLI 或 ESM 编程接口直接调用：

#### 1. CLI 命令行教程与例子

```sh
# 1) 查看所有 7 大核心技能与 72 套顶刊模板（或按技能过滤，如 plot-volcano）
node packages/dsh-science-workbench/bin/science.mjs plottie list plot-volcano

# 2) 校验 7 大核心技能与 72 套模板架构、数据集完整性
node packages/dsh-science-workbench/bin/science.mjs plottie verify

# 3) 传入上游 nf-core/rnaseq (DESeq2) 结果表，使用 Molecular Cell 2025 模板渲染 PDF/PNG/SVG 并导出独立 R 脚本
#    渲染完成后会自动启动后台 Shiny Studio 守护进程并弹出确认框询问是否立即打开 Shiny 调参；
#    若选择「暂不打开」，会在输出目录保留 open_shiny_studio.command / open_shiny_studio.html 随时重开入口
node packages/dsh-science-workbench/bin/science.mjs plottie render \
  --skill plot-volcano \
  --template volcano_104632 \
  --input ./deseq2_results.tsv \
  --engine python \
  --output-prefix ./output/volcano_104632 \
  --export-script ./output/volcano_104632_standalone.R \
  --params '{"title":"Treatment vs Control (DESeq2)","x_cutoff":1.0,"p_cutoff":0.05,"top_n_labels":8}' \
  --design '{"n_group1":3,"n_group2":3}'

# 4) 若此前在弹窗中选择了「暂不打开」，可随时一键重新打开预载了上次渲染数据与模板的 Shiny Studio
node packages/dsh-science-workbench/bin/science.mjs plottie open-shiny
# 或直接双击 ./output/open_shiny_studio.command / open_shiny_studio.html，或点击 DSH 界面顶栏「Shiny 调参」按钮

# 5) 给你喜欢的新图片（.png/.jpg/.webp），自动分析色板与版式、Python+R 1:1 复刻并注册到模板库
node packages/dsh-science-workbench/bin/science.mjs plottie analyze --image ./my_new_figure.png
node packages/dsh-science-workbench/bin/science.mjs plottie ingest \
  --image ./my_new_figure.png \
  --skill plot-volcano \
  --template-id volcano_my_custom_2026 \
  --name "Custom High-Impact Volcano" \
  --input ./deseq2_results.tsv

# 6) 启动交互式 Web Studio 门户（在线切换模板、导入新图入库、微调参数并导出零依赖 .R/.py 脚本）
node packages/dsh-science-workbench/bin/science.mjs plottie studio --port 8780
```

#### 2. 端到端可运行示例脚本（Node.js / ESM）

仓库提供完整的 `nf-core/rnaseq` 下游绘图与新图入库实战示例 [run_example.mjs](packages/dsh-science-workbench/examples/plottie-rnaseq-downstream/run_example.mjs)（说明文档见 [示例 README](packages/dsh-science-workbench/examples/plottie-rnaseq-downstream/README.md)），一键演示 **Python + R 双引擎 1:1 渲染**、**自动列名映射 (`DataContract`)**、**零依赖独立脚本导出**、**非法表头拦截 (`DataContractError`)** 以及 **新图自动分析 → 1:1 复刻 → 注册入库 (`analyzePlottieFigure` / `ingestPlottieFigure`)**：

```sh
node packages/dsh-science-workbench/examples/plottie-rnaseq-downstream/run_example.mjs
```

编程调用示例：

```js
import {
  listPlottieSkills,
  renderPlottieTemplate,
  analyzePlottieFigure,
  ingestPlottieFigure,
} from 'dsh-science-workbench/plottie';

console.log(listPlottieSkills());

// 1) 使用现有模板渲染数据
const res = renderPlottieTemplate({
  skill: 'plot-volcano',
  template: 'volcano_104632',
  inputPath: './custom_deseq2_results.tsv',
  engine: 'python', // 可选 'python' 或 'r'
  outputPrefix: './output/volcano_104632',
  exportScript: './output/volcano_104632_standalone.R',
  params: { x_cutoff: 1.0, p_cutoff: 0.05, top_n_labels: 8 },
  design: { n_group1: 3, n_group2: 3 },
});
console.log('生成文件:', res.files);

// 2) 传入任意新的好看图片，自动提取主色板/边框/网格、1:1 双引擎复刻并永久加入模板库
const analysis = analyzePlottieFigure({ imagePath: './my_new_figure.png', skill: 'plot-volcano' });
const ingested = ingestPlottieFigure({
  imagePath: './my_new_figure.png',
  skill: 'plot-volcano',
  templateId: 'volcano_my_custom_2026',
  name: 'Custom High-Impact Volcano',
  dataPath: './custom_deseq2_results.tsv',
  overwrite: true,
});
console.log('新入库模板 ID:', ingested.template_id, '三联对比图:', ingested.compare_preview);
```

更多界面操作步骤与 7 大技能速查表见 [使用帮助画廊教程](packages/dsh-science-workbench/docs/USAGE_HELP.zh-CN.md#plottie-顶刊可复现绘图系统spec-v200教程与例子)。

### 成果复跑

从工作区下载复跑包后，可在新的空目录中执行实际代码并比较产物：

```sh
node /installed/package/bin/science.mjs replay \
  science-reproduction.json \
  ./new-review-directory \
  --execute \
  --python /path/to/python
```

复跑包可能包含研究资料和可执行代码，请只运行自己确认过的包。字节一致只证明产物文件一致，不自动证明统计设计或生物学结论正确。

## 当前验证状态

| 范围 | 当前结论 |
|---|---|
| 安装包与隔离安装 | 0.9.6 安装包、清单和 1,962 个安装文件已在 DSH 0.2.0-rc.2 核对 |
| DSH、技能、MCP、Python/R、成果追溯与复跑 | 0.9.6 原生宿主回归 31/31，技能回归 17/17 |
| Docker 与 nf-core/rnaseq | 0.9.3 使用真实本地 FASTQ 的完整计算和脚本化下游复跑已完成；0.9.6 未重新计算 |
| 科学结果 | 技术 QC 与条件性计算基准通过；因缺少主实验设计表，确认性生物学结论保持阻断 |
| 独立复核 | 已完成独立上下文 AI 科学复核；它不替代独立人类领域验证 |
| 真实 DeepSeek 流程 | 未运行：模型尚未上线，模型调用、数据外发和费用均为 0 |
| 独立研究者试用 | 尚未完成 |

详细证据见[当前交付入口](docs/DELIVERY_INDEX.md)。不要将旧机器的 PASS、模拟模型协议通过或合成数据检查换算成服务器科研验收。

## 仓库结构

```text
packages/dsh-science-workbench/   当前 Science Workbench 源码与产品文档
dist/                             可安装包；历史版本保持不可变
tests/workbench/                  工程与原生宿主验证
scripts/workbench/                打包和服务器验证脚本
audit/workbench-history/0.9.6/    当前 DSH 0.2 兼容性与发布证据
audit/workbench-history/0.9.3/    前版服务器科研验收与追加记录
docs/DELIVERY_INDEX.md            当前交付与历史证据索引
packages/dsh-lab-science/         旧 Phase3B 实现，仅供历史追溯
audit/phase3b/                    旧失败、预算和证据；不得覆盖
```

旧 Phase3B 的失败、预算和运行证据全部保留，见 [Phase3B 总结](docs/PHASE3B_SUMMARY.md) 和[交付索引中的历史说明](docs/DELIVERY_INDEX.md#历史-phase-3b-验收结果)。

## 能力边界

- 每份工作台成果当前上限为 32 MiB；大型原始数据通过路径、清单和校验和管理。
- 输入依赖只覆盖显式登记部分，环境记录还不是完整锁定环境。
- Docker 降低 Java、Nextflow 和 nf-core/tools 的宿主安装负担，但流程步骤仍使用各自镜像，并依赖参考数据、架构、内存、磁盘和下载环境。
- 公开数据响应、模型回复和自动复核都属于待验证资料；计算完成、传输成功、模型审查和科学有效性分别记录。
- 多人集中部署还需要用户隔离、资源配额、备份恢复和持续升级验收。

更细的架构、覆盖与限制见[设计说明](packages/dsh-science-workbench/docs/DESIGN.md)和[覆盖矩阵](packages/dsh-science-workbench/docs/COVERAGE.md)。


0.9.6 科学证据改造：见 [使用说明](packages/dsh-science-workbench/docs/SCIENCE_EVIDENCE.zh-CN.md)、[实施报告](IMPLEMENTATION_REPORT.md)。`npm run test:workbench` 包含新证据/报告/V2/文献资料回归；`npm run benchmark:literature` 默认离线不收费。
