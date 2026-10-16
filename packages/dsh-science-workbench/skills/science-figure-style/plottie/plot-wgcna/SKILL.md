---
name: plot-wgcna
description: Publication-grade 1:1 WGCNA (Weighted Gene Co-expression Network Analysis) dual-engine (Python matplotlib + R ggplot2/ggrepel/ggtext/patchwork) and Shiny interactive adjustment studio powered by 10 curated Plottie.art journal templates (Nature Communications, Cell, Nature Genetics, Neuron, Cell Reports, Genome Medicine, Cell Reports Medicine, Cell Metabolism). Supports WGCNA moduleTraitCor/moduleTraitPvalue matrices, hdWGCNA/CEMiTool module-trait tables, GS vs MM (kME) hub gene scatter tables, module eigengene bar/boxplot profiles, cluster dendrograms, and pickSoftThreshold scale-free topology diagnostic tables with sample-size guardrails.
---

# `plot-wgcna`: 顶刊 WGCNA 共表达网络 1:1 双引擎复刻与 Shiny 交互调参技能 (Spec v2.0.0)

## 1. 架构概览与单一事实来源 (`spec/`)

- **共享规范与模板定义**：[templates.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/spec/templates.json)（定义全部 10 套顶刊 WGCNA 模板的物理尺寸、配色、字体、阈值、动态统计占位符及数据/代码来源标注）。
- **跨流程列名同义词注册表**：[column_aliases.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/spec/column_aliases.json) 与 [wgcna_data_contract.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/schemas/wgcna_data_contract.json)（Python 与 R 共享同一套列名识别规则，绝不按列位置盲猜）。
- **Python 引擎**：[wgcna_engine.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/python/wgcna_engine.py)（基于 `matplotlib` + `numpy`，内置 WGCNA 颜色名自动映射器、树状图/网络排布器与完整 SVG/PDF/PNG 矢量导出）。
- **R 引擎**：[wgcna_engine.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/R/wgcna_engine.R)（基于 `ggplot2` + `ggrepel` + `ggtext` + `patchwork` + `ragg`，与 Python 引擎 1:1 共享 `spec/templates.json` 参数）。
- **交互调参工作台**：
  - Python 浏览器工作台（支持切换 Python / R 实时渲染引擎）：[shiny_studio.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/python/shiny_studio.py)
  - 原生 R Shiny 应用：[app.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/R/app.R)

---

## 2. 标准输入数据结构 (`DataContract`) 与 WGCNA 样本量防呆守卫

### 2.1 四大核心 WGCNA 输入表结构（自动识别长表与宽表，支持手动指定列映射）

| 输入表类型 (`data_kind`) | 对应核心版式 (`layout`) | 自动识别的上游列名（详见 `spec/column_aliases.json`） |
| :--- | :--- | :--- |
| **1. 模块–表型关联表 (`module_trait` / 宽表矩阵)** | `module_trait`, `module_trait_box`, `module_heatmap_composite`, `module_pathway_heatmap`, `module_condition_heatmap` | **长表**：`module` (`ME`, `module_color`, `Module_ID`) + `trait` (`phenotype`, `condition`, `cell_type`) + `cor` (`r`, `bicor`, `zscore`, `NES`) + `pval` (`p.value`, `padj`, `FDR`)；**宽表**：首列为 `MEturquoise`/`Module 1` 等模块标识、其余数值列为表型的 `moduleTraitCor` 矩阵（自动展开为长表） |
| **2. 基因显著性 vs 模块成员度表 (`gs_mm`)** | `gs_mm` / `module_scatter` | `gene` (`gene_symbol`, `feature_id`) + `mm` (`module_membership`, `kME`, `MM.turquoise`) + `gs` (`gene_significance`, `GS.trait`) + 可选 `module` / `pval` |
| **3. 模块特征基因表达表 (`eigengene_bar`)** | `eigengene_bar` | `module` + `trait` (`sample`, `condition`, `stage`) + `eigengene` (`ME_value`, `eigengeneExp`) + 可选 `sd` / `replicates` |
| **4. 软阈值无标度拓扑诊断表 (`soft_power`)** | `soft_power` | `power` (`Power`, `softPower`) + `sft_r2` (`SFT.R.sq`, `scaleFreeRsquared`) + `mean_k` (`mean.k.`, `mean_connectivity`) |

> [!IMPORTANT]
> - **绝不盲猜列位置**：若上传表格中无法识别上述 WGCNA 结构（例如普通样本表达矩阵 `sample_a,sample_b,sample_c`），Python 与 R 引擎均会抛出明确的 `DataContractError` 并列出当前可用表头，引导用户在 CLI 或 Shiny 侧边栏手动指定列映射。
> - **WGCNA 样本量统计防呆 (`design_guardrail`)**：依据 WGCNA 官方作者 (Langfelder & Horvath) 指南：
>   - `n_samples < 8`：触发 `level="block"`（`⛔`）红色阻断警示，指出少于 8 个样本时基因共表达相关性充满随机假阳性噪声、无标度拓扑无法收敛，建议改用 `DESeq2`/`limma` 差异表达分析配合常规层次聚类 (`hclust`)。
>   - `8 <= n_samples < 15`：触发 `level="caution"`（`⚠️`）黄色警告，提示低于 WGCNA 官方推荐最低样本量 ($N \ge 15$，推荐 $N \ge 20$)，需在图注中说明样本量限制。
>   - `n_samples >= 15`：通过检验（`level="ok"`），若存在多批次/配对设计则提示确认上游已用 `limma::removeBatchEffect` 或 `ComBat` 校正批次效应。

---

## 3. 10 套 Plottie 顶刊 WGCNA 模板（按 Likes 与浏览量降序）

> **关于原归档 18 张图的审计清理与诚实来源标注**：
> 原归档 `/wgcna/` 共包含 18 个条目，经逐一视觉核验原图 (`figure.webp`) 与 `metadata.json`：
> - **剔除 4 张非数据示意图/实验流程图**：`#40969`（实验设计工作流示意图）、`#105161`（小鼠模型与多组学采样示意图）、`#21994`（空间多组学分析流程框图）、`#21985`（WGCNA 概念示意图）。
> - **剔除 3 张重复或非 WGCNA 通用图**：`#79930`（与 `#78510` 同属多队列树状图且浏览量更低）、`#25751`（常规聚类热图，同论文 `#25763` 已收录真正 WGCNA 模块-通路热图）、`#105162`（通用气泡图）。
> - **保留 10 套真正顶刊 WGCNA 数据可视化模板**（全部模板在 `code_availability_audit.json` 中均无公开真实数据仓库，故在 `spec/templates.json` 中诚实标注 `provenance.data="synthetic"` 与 `provenance.style="reconstructed_from_figure"`）。

| 排名 | 模板 ID (`id`) | 兼容旧 ID | Plottie ID & 期刊出处 | 布局 (`layout`) | 演示数据来源 (`provenance.data`) | 核心视觉特征 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **#01** | `wgcna_49027` | `rank01_plot49027` | `#49027` (*Nature Communications* 2025 Fig. 2b, ★1, 11 views) | `module_enrichment_dot` | `synthetic` | 10 个 WGCNA 颜色模块 × 21 条通路富集气泡图 + 左下角 $-\log_{10}(q\text{-value})$ 三级面积图例 |
| **#02** | `wgcna_2759` | `rank02_plot2759` | `#2759` (*Cell* 2024 Fig. 1a, ★0, 612 views) | `dendrogram` | `synthetic` | 高密度基因共表达层次聚类树状图 (`Dissimilarity`) + 19 色 WGCNA 模块色带 + 左下角 `100 genes` 比例尺 |
| **#03** | `wgcna_5247` | `rank03_plot5247` | `#5247` (*Nature Communications* 2025 Fig. 6a, ★0, 324 views) | `module_heatmap_composite` | `synthetic` | `NEO`/`AD` 顶部组别色条 + 8 模块均值表达热图 + 模块色带 + 紫色 `padj` 显著性列 + 右侧模块基因数水平柱状图 |
| **#04** | `wgcna_23589` | `rank04_plot23589` | `#23589` (*Nature Genetics* 2024 Fig. 3a, ★0, 54 views) | `hub_network` | `synthetic` | 16 个 WGCNA 共表达模块力导向网络 + 10 大亚细胞器半透明椭圆背景光晕 + GO 生物过程引线标注 |
| **#05** | `wgcna_56156` | `rank05_plot56156` | `#56156` (*Neuron* 2025 Fig. 1b, ★0, 32 views) | `dendro_trait` | `synthetic` | 上部基因聚类树状图 + 18 模块色带 + 中左水平相关色阶条 + 底部 MDD 诊断相关性显著性星号条带 |
| **#06** | `wgcna_25763` | `rank06_plot25763` | `#25763` (*Cell Reports* 2024 Fig. 4d, ★0, 27 views) | `module_pathway_heatmap` | `synthetic` | 16 个 `gNMG` 模块 × 12 细胞群双聚类表达热图 + 38 条 KEGG 通路 $-\log_{10}P$ 矩阵 + 右侧基因数柱状图 |
| **#07** | `wgcna_100665` | `rank07_plot100665` | `#100665` (*Genome Medicine* 2023 Fig. 1f, ★0, 16 views) | `module_condition_heatmap` | `synthetic` | 27 个共表达模块 × 14 条件 (`C1`–`C14`) 双聚类 `pheatmap` 风格活性热图 + 左侧/顶部聚类树 + 外框线 |
| **#08** | `wgcna_78510` | `rank08_plot78510` | `#78510` (*Cell Reports Medicine* 2023 Fig. 2a, ★0, 15 views) | `consensus_dendrogram` | `synthetic` | 多队列共识 WGCNA 聚类树状图 + 底部 4 条独立验证队列 (`SBC Training` / `Testing` / `FCC Validation` / `Subthreshold`) 模块色带对比 |
| **#09** | `wgcna_72180` | `rank09_plot72180` | `#72180` (*Cell Metabolism* 2023 Fig. 2a, ★0, 5 views) | `module_trait_box` | `synthetic` | 经典 WGCNA 模块色块列 (`ME`) + 三表型 (`-/LA`, `MitoOr`, `OCR`) 相关星号热图 + 底部 3 个核心模块 (`ME blue`/`brown`/`turquoise`) 箱线图 |
| **#10** | `wgcna_92584` | `rank10_plot92584` | `#92584` (*Cell* 2023 Fig. 3g, ★0, 5 views) | `eigengene_bar` | `synthetic` | `Module 2` 跨 20 组条件的特征基因表达 (`eigengeneExp`) 浅蓝柱状图 + 灰黑生物学重复散点 + 暗红均值±SD 误差线 |

---

## 4. 快速使用指南

### 方式一：命令行一键出图（Python 或 R 双引擎）

```bash
# 1. 使用 Python 引擎渲染 WGCNA 模块-表型关联表（带样本量检查与独立复现脚本导出）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/python/wgcna_engine.py \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/datasets/wgcna_72180.tsv \
  --template wgcna_72180 \
  --n-samples 24 \
  --out wgcna_72180_custom.pdf \
  --export-py wgcna_72180_repro.py \
  --export-r wgcna_72180_repro.R

# 2. 使用 R 引擎直接渲染同一模板
/Users/aya/miniconda3/bin/Rscript /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/R/wgcna_engine.R \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/datasets/wgcna_72180.tsv \
  --template wgcna_72180 \
  --n-samples 24 \
  --out wgcna_72180_R.pdf

# 3. 一键生成全部 10 套模板的「原图 | Python 引擎 | R 引擎」三联对比验证图
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/python/wgcna_engine.py --verify-all --with-r
```

### 方式二：启动交互式调参工作台（支持 Python / R 双引擎实时切换）

```bash
# 启动 Web 交互工作台（零额外前端依赖，自动检测本地 Rscript 支持双引擎实时切换）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/python/shiny_studio.py --port 8766
```

或使用原生 R Shiny（`bslib` Bootstrap 5 界面）：

```bash
/Users/aya/miniconda3/bin/Rscript -e 'shiny::runApp("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-wgcna/R/app.R", port=8767)'
```
