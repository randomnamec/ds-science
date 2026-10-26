# Science Workbench for DeepSeek Harness

Science Workbench 是面向科研人员的 DeepSeek Harness（DSH）原生工作台，提供公开数据检索、Python/R 分析、绘图、成果管理、独立复核和 nf-core 生物信息学流程。

当前源码版为 **0.10.0-dev.39**，配套 DSH **0.2.1-rc.3**。

## 功能

- **分析教程**：七门课程、78 个步骤，覆盖转录组、单细胞、空间转录组、表观遗传、绘图、参考图复现和报告解读。
- **美图复现与绘图**：7 类核心绘图技能、72 套模板、32 类组学 477 套预设；支持 Python/R、参数调整和脚本导出。
- **科研方法与数据**：34 项工作台方法、162 项 K-Dense 技能，以及 24 类公开数据连接器。
- **计算与文件**：本地或已配置的远程计算、文件预览、SSH/Bridge 终端、资源授权和任务状态管理。
- **研究成果**：保存输入、代码、运行、图表、成果版本和复核记录，支持导出实际代码并在新目录复跑。

源码新增运行与模型请求记录、Prompt 分块留档及只读事件续读，默认策略使用 DeepSeek；见 [P0 实现与验证说明](packages/dsh-science-workbench/docs/P0_RUNTIME.zh-CN.md)。

P1 将原生工具调用、受管 SSH 作业和产物归入运行链路，支持成果反查及复现包溯源导出；见 [P1 运行链路](packages/dsh-science-workbench/docs/P1_RUN_CHAIN.zh-CN.md)。

## 安装

### 环境要求

- Windows 10/11 x64、Linux 或 macOS
- Node.js ≥24
- pnpm 11，用于 DSH 插件依赖安装
- DeepSeek Harness **0.2.1-rc.3**
- Python：Windows 默认 `python.exe`，建议 Python 3.12；Linux/macOS 默认 `python3`
- R：默认 `Rscript`，需要 `jsonlite`；选择 WSL2 时安装 Ubuntu 内的 R 即可，具体绘图和分析依赖按任务准备
- nf-core Docker 运行方式需要 Docker，并按流程准备参考数据和计算资源

### 从 GitHub 安装

在已配置仓库访问权限的环境中，安装到自己的 DSH profile：

```sh
dsh plugin --profile web add "git+https://github.com/randomnamec/ds-science.git#main"
dsh --profile web
```

安装后重启 DSH，选择 **Science · 科研工作区**。模型使用 DSH 已配置的原生 provider，配置方法见[环境与模型设置](packages/dsh-science-workbench/docs/CONFIGURATION.md)。

### Windows 安装与启动

下载仓库 ZIP 并解压后，双击 **`scripts/windows/install-workbench.cmd`**，或在 PowerShell 中运行：

```powershell
.\scripts\windows\install-workbench.cmd -Profile web
```

向导先让你选择 **Windows 原生** 或 **WSL2 · Ubuntu 24.04 LTS**，再检测宿主工具、Python/R、绘图包和所选 Ubuntu。缺少的项目提供安装入口：Windows 使用 winget、npm、pip 和 R 包安装；Ubuntu 使用准备脚本安装依赖、配置 systemd 和普通用户服务。没有 winget 时会打开官方安装页面。按提示完成安装后可直接重新检测，无需手改 PATH；遇到系统重启或 Ubuntu 首次创建账号时，完成后重新打开向导即可继续。

检查通过且插件安装成功后，双击 `scripts/windows/start-workbench.cmd` 启动。向导会保存所选环境和检测到的解释器目录；新项目采用该默认环境，已有项目仍保留自己的选择。发布安装包也包含 `bin/windows/` 下的同一套向导和启动脚本。

只检查、不安装或保存设置：

```powershell
.\scripts\windows\install-workbench.ps1 -Runtime Native -CheckOnly -Json
.\scripts\windows\install-workbench.ps1 -Runtime WSL2 -LinuxUser yourname -CheckOnly -Json
```

需要 Linux 工具链时可选择 WSL2；普通 Python/R 统计与绘图可使用原生环境。终端、计算和绘图随所选环境运行。各步骤、自动安装范围和问题处理见 [Windows 使用指南](packages/dsh-science-workbench/docs/WINDOWS.zh-CN.md)与 [WSL2 使用指南](packages/dsh-science-workbench/docs/WSL2.zh-CN.md)。

### 从源码构建安装包

```sh
git clone https://github.com/randomnamec/ds-science.git
cd ds-science
python3 scripts/workbench/package.py
dsh plugin --profile web add "$(pwd)/dist/dsh-science-workbench-0.10.0-dev.23.tgz"
```

Windows 构建安装包使用 `python scripts/workbench/package.py`，再执行 `dsh plugin --profile web add (Resolve-Path .\dist\dsh-science-workbench-0.10.0-dev.23.tgz).Path`。

构建产物按版本保存；同一版本的包已存在时，打包脚本会停止以避免覆盖。当前版本要求 DSH `0.2.1-rc.3`；遇到版本不兼容提示时，按[更新指南](packages/dsh-science-workbench/docs/PLUGIN_UPDATES.zh-CN.md)更换配套版本。

在插件安装目录检查运行环境：

```sh
node bin/science.mjs doctor
```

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

### 绘图教程与实战例子

工作台在 `science-figure-style` 下内置了 **美图复现模板库**（涵盖 `plot-volcano`、`plot-pca`、`plot-heatmap`、`plot-gsea`、`plot-enrichment-dot`、`plot-enrichment-bar`、`plot-wgcna` 7 大核心双引擎技能 · **72 套顶刊 1:1 模板** + **32 类组学 477 套预设**）。你既可以在界面左上/左侧的 **「如何使用 / How to use」** 画廊中选择「各类生物信息学图像绘图与调整」或「美图复现」复制提示词，也可以通过 CLI 或 ESM 编程接口直接调用：

#### 1. CLI 命令行教程与例子

```sh
# 1) 查看所有 7 大核心技能与 72 套顶刊模板（或按技能过滤，如 plot-volcano）
node packages/dsh-science-workbench/bin/science.mjs figure list plot-volcano

# 2) 校验 7 大核心技能与 72 套模板架构、数据集完整性
node packages/dsh-science-workbench/bin/science.mjs figure verify

# 3) 传入上游 nf-core/rnaseq (DESeq2) 结果表，使用 Molecular Cell 2025 模板渲染 PDF/PNG/SVG 并导出独立 R 脚本
#    渲染完成后会自动启动后台 Shiny Studio 守护进程并弹出确认框询问是否立即打开 Shiny 调参；
#    若选择「暂不打开」，会在输出目录保留 open_shiny_studio.command（Windows 为 .cmd / .ps1）/ open_shiny_studio.html 随时重开入口
node packages/dsh-science-workbench/bin/science.mjs figure render \
  --skill plot-volcano \
  --template volcano_104632 \
  --input ./deseq2_results.tsv \
  --engine python \
  --output-prefix ./output/volcano_104632 \
  --export-script ./output/volcano_104632_standalone.R \
  --params '{"title":"Treatment vs Control (DESeq2)","x_cutoff":1.0,"p_cutoff":0.05,"top_n_labels":8}' \
  --design '{"n_group1":3,"n_group2":3}'

# 4) 若此前在弹窗中选择了「暂不打开」，可随时一键重新打开预载了上次渲染数据与模板的 Shiny Studio
node packages/dsh-science-workbench/bin/science.mjs figure open-shiny
# 或直接双击 ./output/open_shiny_studio.command（Windows 为 .cmd / .ps1）/ open_shiny_studio.html，或点击 DSH 界面顶栏「Shiny 调参」按钮

# 5) 给你喜欢的新图片（.png/.jpg/.webp），自动分析色板与版式、Python+R 1:1 复刻并注册到模板库
node packages/dsh-science-workbench/bin/science.mjs figure analyze --image ./my_new_figure.png
node packages/dsh-science-workbench/bin/science.mjs figure ingest \
  --image ./my_new_figure.png \
  --skill plot-volcano \
  --template-id volcano_my_custom_2026 \
  --name "Custom High-Impact Volcano" \
  --input ./deseq2_results.tsv

# 6) 启动交互式 Web Studio 门户（在线切换模板、导入新图入库、微调参数并导出零依赖 .R/.py 脚本）
node packages/dsh-science-workbench/bin/science.mjs figure studio --port 8780
```

#### 2. 端到端可运行示例脚本（Node.js / ESM）

仓库提供完整的 `nf-core/rnaseq` 下游绘图与新图入库实战示例 [run_example.mjs](packages/dsh-science-workbench/examples/figure-rnaseq-downstream/run_example.mjs)（说明文档见 [示例 README](packages/dsh-science-workbench/examples/figure-rnaseq-downstream/README.md)），一键演示 **Python + R 双引擎 1:1 渲染**、**自动列名映射 (`DataContract`)**、**零依赖独立脚本导出**、**非法表头拦截 (`DataContractError`)** 以及 **新图自动分析 → 1:1 复刻 → 注册入库 (`analyzeReferenceFigure` / `ingestReferenceFigure`)**：

```sh
node packages/dsh-science-workbench/examples/figure-rnaseq-downstream/run_example.mjs
```

编程调用示例：

```js
import {
  listFigureSkills,
  renderFigureTemplate,
  analyzeReferenceFigure,
  ingestReferenceFigure,
} from 'dsh-science-workbench/figure';

console.log(listFigureSkills());

// 1) 使用现有模板渲染数据
const res = renderFigureTemplate({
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
const analysis = analyzeReferenceFigure({ imagePath: './my_new_figure.png', skill: 'plot-volcano' });
const ingested = ingestReferenceFigure({
  imagePath: './my_new_figure.png',
  skill: 'plot-volcano',
  templateId: 'volcano_my_custom_2026',
  name: 'Custom High-Impact Volcano',
  dataPath: './custom_deseq2_results.tsv',
  overwrite: true,
});
console.log('新入库模板 ID:', ingested.template_id, '三联对比图:', ingested.compare_preview);
```

更多界面操作步骤与 7 大技能速查表见 [使用帮助画廊教程](packages/dsh-science-workbench/docs/USAGE_HELP.zh-CN.md#绘图教程与实战例子)。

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

## 使用指南

| 任务 | 文档 |
| --- | --- |
| 浏览七张手绘卡片和复制提示词 | [使用指南](packages/dsh-science-workbench/docs/USAGE_HELP.zh-CN.md) |
| 学习分析流程 | [分析教程](packages/dsh-science-workbench/docs/CLASSROOM.zh-CN.md) |
| 配置 Python/R、模型和权限 | [配置](packages/dsh-science-workbench/docs/CONFIGURATION.md) |
| 更新插件或处理版本不兼容 | [插件更新](packages/dsh-science-workbench/docs/PLUGIN_UPDATES.zh-CN.md) |
| 查看文件并使用终端 | [文件与终端](packages/dsh-science-workbench/docs/WORKSPACE_TERMINAL.zh-CN.md) |
| 运行生物信息学流程 | [nf-core](packages/dsh-science-workbench/docs/NFCORE.zh-CN.md) · [Docker 方式](packages/dsh-science-workbench/docs/NFCORE_DOCKER.zh-CN.md) |
| 配置计算资源 | [本地与远程计算](packages/dsh-science-workbench/docs/REMOTE_COMPUTE.zh-CN.md) |
| 从参考图建立绘图任务 | [参考图复现](packages/dsh-science-workbench/docs/FIGURE_RECONSTRUCTION.zh-CN.md) |
| 管理来源、结论和报告 | [科学证据](packages/dsh-science-workbench/docs/SCIENCE_EVIDENCE.zh-CN.md) |
| 查看功能与工作区操作 | [功能清单](packages/dsh-science-workbench/docs/COVERAGE.md) · [工作区说明](packages/dsh-science-workbench/docs/DESIGN.md) |

## 使用注意

计算环境、模型权重、远程账号和参考数据按任务配置。`science_run` 使用隔离作业，跨作业的数据通过成果文件传递。运行前确认样本分组、输入语义、方法和输出目录；复核记录和运行成功状态分别保存。
