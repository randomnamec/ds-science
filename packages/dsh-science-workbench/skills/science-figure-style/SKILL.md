---
name: science-figure-style
description: "科研作图风格：颜色、字体、误差线、单位与可读性。"
---

# 科研作图风格与 Plottie 顶刊模板系统 (Spec v2.0.0)

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `figure-style`.

## Runtime prerequisites

Matplotlib (`numpy`, `matplotlib`, `Pillow`) or R graphics (`ggplot2`, `ggrepel`, `ggtext`, `patchwork`, `ragg`, `jsonlite`). Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Use the target journal or researcher's conventions when supplied. Define a small style configuration for fonts, line weights, colorblind-readable colors and physical dimensions. Display raw biological replicates where feasible; explicitly define error bars and n. Use logarithmic axes only with interpretable zero handling. Keep statistical annotations linked to the recorded test and multiple-testing correction. Verify labels and accessibility in the rendered export.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Bundled Plottie.art 顶刊图表模板库 (`plottie/`)

本技能内置完整的 **Spec v2.0.0 双引擎顶刊绘图模板库**（位于本技能资源目录 `plottie/` 下），涵盖 `nf-core/rnaseq`、`nf-core/differentialabundance` 等下游最核心的 **7 大组学绘图技能（共 72 套经逐图视觉审计的 Nature / Cell / Science 级模板）**，以及覆盖 32 类组学图表的预设总表 `plottie/ds_science_template_presets.json`：

| 技能子目录 (`plottie/<skill>`) | 图表类型 | 顶刊模板数 | 自动列名映射 (`spec/column_aliases.json`) | 生物统计与样本量护栏 (`design_guardrail`) |
| :--- | :--- | :---: | :--- | :--- |
| `plot-volcano` | 火山图与差异表达变体 | **12** | `DESeq2`, `edgeR`, `limma`, `Seurat`, `Scanpy`, `DiffBind`, `PyDESeq2` | `1v1` 无重复阻断 P 值火山图并推荐 MA/Rank-GSEA；`2v2` 低统计效力警告 |
| `plot-pca` | 主成分与降维排序图 (PCA/PCoA/MDS) | **10** | **模式 A**：预计算坐标 (`PC1`, `PC2`, `Dim.1`)；**模式 B**：表达矩阵自动执行 SVD / `prcomp` | 总样本 `< 3` 阻断；单组 `< 3` 自动跳过 95% 置信椭圆并警告 |
| `plot-heatmap` | 聚类热图与点阵热图 | **10** | **格式 A**：宽矩阵 (`gene × samples`)；**格式 B**：长表 (`row_id, col_id, value, sig_label, size`) | 列数 `< 3` 时对 `scale="row"` 发出二值化退化警告；零方差行自动归零防 `NaN` |
| `plot-gsea` | GSEA 富集曲线与 NES 汇总图 | **10** | **格式 A**：Running ES 曲线 + Barcode 表；**格式 B**：`fgsea` / `clusterProfiler` 汇总表自动互转 | 排序基因 `< 100` 阻断；`FDR > 0.25` 显著性警告 |
| `plot-enrichment-dot` | 富集气泡图 / 点阵图 | **10** | `clusterProfiler` (`enrichGO`, `compareCluster`)、`gprofiler2`、`Metascape`、`Seurat::DotPlot`（支持 `"15/120"` 分数解析） | 原始未校正 `pvalue` 警告；输入基因数 `< 5` 警告 |
| `plot-enrichment-bar` | 富集条形图 / 双向蝶形图 | **10** | `clusterProfiler`、`Metascape`、`Enrichr`、`DAVID`、`fgsea`、`IPA`、`PROGENy`（自动计算 $-\log_{10}(P)$） | `1v1` 阻断；`2v2` 警告；原始未校正 `pvalue` 或条目 `< 3` 警告 |
| `plot-wgcna` | WGCNA 共表达模块图 | **10** | 模块-表型相关矩阵 (`module_trait`)、GS vs MM 散点 (`gs_mm`)、软阈值 (`soft_power`)、桑基网络 (`sankey_network`) | 总样本 `< 8` 阻断 WGCNA；`8 <= N < 15` 发出 Langfelder & Horvath 样本量警告 |

### CLI 与交互式工作台调用方式

通过 `science-workbench plottie`（或直接运行 `plottie/studio_hub.py`）调用：

```bash
# 1. 列出全部 7 大技能与 72 套顶刊模板
science-workbench plottie list

# 2. 校验全部 7 大技能的规范、契约与双引擎脚本完整性
science-workbench plottie verify

# 3. 使用指定顶刊模板与 Python 或 R 引擎绘图（同时导出 PDF/PNG/SVG 及独立 .R/.py 脚本）
#    渲染完成后会自动启动后台 Shiny Studio 服务并弹出窗口询问用户是否立即打开交互调参；
#    若选择「暂不打开」，会在输出目录保留 open_shiny_studio.command / open_shiny_studio.html 随时重开入口
science-workbench plottie render \
  --skill plot-volcano \
  --template volcano_104632 \
  --input path/to/deseq2_results.tsv \
  --engine r \
  --output-prefix out_volcano \
  --export-script out_volcano.R

# 4. 若此前选择了「暂不打开」，可随时重新打开预载了最近一次渲染数据与模板的 Shiny Studio
science-workbench plottie open-shiny

# 5. 启动统一 Web 模板画廊或 7 大技能双引擎交互调参工作台 (Shiny / Web Studio)
science-workbench plottie studio --port 8780
```

### 渲染后自动弹窗确认与永久保留重开入口机制 (`plottie/shiny_launcher.py`)

当通过 `plottie render`、`studio_hub.py render` 或任意 Python/R 绘图引擎完成图表渲染后，系统会自动执行以下三步：

1. **后台守护进程常驻**：自动确保 Unified Plottie Shiny Studio Hub 在后台运行（默认 `http://127.0.0.1:8780`，同时挂载 72 套模板总览与 `/studio/<skill_id>/` 下全部 7 大技能的实时双引擎交互调参工作台）。
2. **自动弹窗询问用户**：弹出确认窗口（桌面原生对话框与 DSH 工作台弹窗），询问用户是否需要立即打开 Shiny Studio：
   - 若用户点击 **「立即打开 Shiny 调参」**：自动打开浏览器或右侧 `Science · Shiny 调参` 面板，并**自动预加载刚才渲染所用的模板 ID、输入数据表 `<results.tsv>`、阈值参数与样本量设计**，无需手工重复上传。
   - 若用户点击 **「暂不打开（保留入口）」**：关闭弹窗，不打断当前工作流，同时继续保留后台服务与全部重开接口。
3. **永久保留随时重开接口**：即使当时选择不打开，用户后续仍可通过以下任一方式随时一键呼出该图表的 Shiny 调参界面：
   - **DSH 界面右上角按钮**：点击对话顶栏常驻的 **`Shiny 调参`** 按钮；
   - **输出目录快捷入口**：双击输出目录自动生成的 `open_shiny_studio.command`（终端一键启动脚本）或 `open_shiny_studio.html`（网页一键跳转入口）；
   - **命令行一键重开**：执行 `science-workbench plottie open-shiny`。

## Deliverable and interpretation

Reusable style settings, editable plot source (`.py` and `.R`), data table, rendered preview (`.pdf`, `.png`, `.svg`), and persistent Shiny Studio reopen artifacts (`open_shiny_studio.command`, `open_shiny_studio.html`, `shiny_studio_entry.json`). Styling must not hide outliers or alter the underlying analysis.

Read the [upstream documentation](https://matplotlib.org/stable/users/explain/customizing.html) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.

