# `ds-science` × Plottie 顶刊图表模板系统使用示例 (Spec v2.0.0)

本目录演示如何在 `ds-science` 中使用新增的 **Plottie.art 顶刊双引擎绘图模板系统**（涵盖 `nf-core/rnaseq` 与通用多组学下游的 **7 大核心图表技能、72 套经逐图视觉审计的 Nature/Cell/Science 级模板**，以及 32 类组学图表预设目录）。

## 1. 命令行 (CLI) 快速使用

### 1.1 查看全部 7 大技能与 72 套顶刊模板
```bash
node packages/dsh-science-workbench/bin/science.mjs plottie list
```

### 1.2 校验全部 7 大技能规范、数据契约与双引擎脚本完整性
```bash
node packages/dsh-science-workbench/bin/science.mjs plottie verify
```

### 1.3 使用指定顶刊模板绘图（支持 `python` 或 `r` 双引擎 + 导出独立 `.R` / `.py` 脚本）
```bash
# 示例 A：用 Nature Genetics (2025) Fig 2c 模板绘制 DESeq2 火山图（Python 引擎 + 导出独立 R 脚本）
node packages/dsh-science-workbench/bin/science.mjs plottie render \
  --skill plot-volcano \
  --template volcano_104632 \
  --engine python \
  --output-prefix /tmp/demo_volcano_py \
  --export-script /tmp/demo_volcano.R

# 示例 B：用同一套模板调用 R (ggplot2 + ggrepel + ggtext + ragg) 引擎 1:1 渲染
node packages/dsh-science-workbench/bin/science.mjs plottie render \
  --skill plot-volcano \
  --template volcano_104632 \
  --engine r \
  --output-prefix /tmp/demo_volcano_r

# 示例 C：用 Nature Genetics (2025) Fig 5g 三簇色带模板绘制 GO 富集条形图
node packages/dsh-science-workbench/bin/science.mjs plottie render \
  --skill plot-enrichment-bar \
  --template enrichment_bar_105687 \
  --engine python \
  --output-prefix /tmp/demo_enrich_bar
```

### 1.4 启动交互式 Web / R Shiny 调参工作台
```bash
# 启动包含全部 7 大技能、72 套模板三向对比图的总画廊
node packages/dsh-science-workbench/bin/science.mjs plottie studio --port 8780

# 启动单个图类（如火山图、PCA、热图、GSEA、WGCNA）的双引擎实时调参 Studio
node packages/dsh-science-workbench/bin/science.mjs plottie studio --skill plot-volcano --port 8765
```

### 1.5 将新的好看图片交给 `ds-science` 自动分析、1:1 双引擎复刻并注册入库
```bash
# 1) 分析新图片的宽高比、边框、网格与主色板
node packages/dsh-science-workbench/bin/science.mjs plottie analyze \
  --image /path/to/new_figure.png

# 2) 自动生成 Spec v2.0.0 模板、Python+R 双引擎 1:1 渲染、生成三联对比图并永久加入模板库
node packages/dsh-science-workbench/bin/science.mjs plottie ingest \
  --image /path/to/new_figure.png \
  --skill plot-volcano \
  --template-id volcano_custom_2026 \
  --name "Custom High-Impact Volcano"
```

---

## 2. Node.js / ESM 编程接口示例 (`dsh-science-workbench/plottie`)

直接运行本目录下的 [`run_example.mjs`](./run_example.mjs) 即可完整体验：
1. 读取 7 大技能 (`72` 套 Spec v2.0.0 模板) 与 32 类组学预设总表 (`477` 套模板)；
2. 自动映射自定义上游 `DESeq2` 表格并用 **Python 引擎 + R 引擎**双端生成 PDF/PNG/SVG 及独立 `.R` 脚本；
3. 触发非法列名拦截 (`DataContractError`)；
4. 调用 `analyzePlottieFigure` 与 `ingestPlottieFigure` 自动分析新图片、1:1 双引擎复刻、合成三联对比图并注册入库，随后立即使用新模板 ID 渲染数据。

```bash
node packages/dsh-science-workbench/examples/plottie-rnaseq-downstream/run_example.mjs
```

