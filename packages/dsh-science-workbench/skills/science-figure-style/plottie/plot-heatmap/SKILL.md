---
name: plot-heatmap
description: Publication-grade 1:1 Heatmap & Dot-Heatmap dual-engine (Python matplotlib/numpy + R ggplot2/ggtext/patchwork/ragg) and Shiny interactive adjustment studio powered by 10 genuine top-liked Plottie.art biological heatmap templates (Nature Genetics, Microbiome, Cell, BMC Bioinformatics, Science Advances, Nature Communications). Supports both Wide Matrix (genes x samples) and Tidy Long Table (Seurat DotPlot, Scanpy, correlation matrices, ggplot2 melt) inputs with statistical scaling guardrails, hierarchical clustering, and standalone reproducible script export.
---

# `plot-heatmap`: 顶刊热图与点阵热图 1:1 双引擎复刻与 Shiny 交互调参技能 (Spec v2.0.0)

## 1. 架构概览与单一事实来源 (`spec/`)

- **共享规范与模板定义**：[templates.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/spec/templates.json)（定义全部 10 套顶刊热图/点阵热图模板的物理尺寸、配色色板、版式、分组注释框、色标及数据来源标注）。
- **跨流程列名同义词注册表**：[column_aliases.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/spec/column_aliases.json) 与 [heatmap_data_contract.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/schemas/heatmap_data_contract.json)（Python 与 R 共享同一套宽表/长表识别规则，绝不按列位置盲猜）。
- **Python 引擎**：[heatmap_engine.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/python/heatmap_engine.py)（基于纯 `matplotlib` + `numpy` + 标准库，内置纯 NumPy 欧氏距离 UPGMA 层次聚类、行/列 Z-score 零方差保护及完整 PDF/PNG/SVG 矢量导出）。
- **R 引擎**：[heatmap_engine.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/R/heatmap_engine.R)（基于 `ggplot2` + `ggtext` + `patchwork` + `ragg` + `scales` + `stats::hclust`，无需 `ComplexHeatmap` 或 `pheatmap` 即可 1:1 渲染全部 10 套版式）。
- **交互调参工作台**：
  - Python 浏览器工作台（支持切换 Python / R 实时渲染引擎）：[shiny_studio.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/python/shiny_studio.py)
  - 原生 R Shiny 应用：[app.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/R/app.R)

---

## 2. 标准输入数据结构 (`DataContract`) 与统计防呆守卫

### 2.1 双格式自动识别：Format A（宽矩阵）与 Format B（长表）

| 模式 | 适用上游输入 | 自动识别规则（详见 `spec/column_aliases.json`） |
| :--- | :--- | :--- |
| **Format A：宽表矩阵** (`Wide Matrix`) | 基因×样本表达矩阵（DESeq2 VST/rlog、TPM/FPKM、Z-score 矩阵）、CNV 矩阵、通路环形热图矩阵 | 精确匹配 `row_id` 列（`gene`, `gene_symbol`, `feature`, `region`, `accession` 或 `write.csv` 未命名首列 `""`），可选识别 `row_group` 列（`group`, `cluster`, `pathway`, `cell_type`, `ploidy`）及顶部 `#col_group` / `#col_callout` 元数据行；其余所有数值列（$\ge 2$ 列）自动作为矩阵列并保留原表顺序。 |
| **Format B：整洁长表** (`Tidy Long Table`) | Seurat `DotPlot()$data`、Scanpy 点阵表、`reshape2::melt` / `tidyr::pivot_longer`、相关性与显著性矩阵 (`cor` + `padj`) | 自动匹配 `row_id`（`features.plot`, `gene`, `Var1`, `row_var`, `ko_id`）、`col_id`（`id`, `sample`, `cluster`, `Var2`, `col_var`）与 `value`（`avg.exp.scaled`, `zscore`, `value`, `cor`, `r`, `beta`），并可选匹配 `size`（`pct.exp`, `pct_exp`）、`sig_label`（`sig`, `stars` 或自动将 `padj`/`pvalue` 转为 `*`/`**`/`***`）、`row_group`、`col_group`。 |

> [!IMPORTANT]
> - **绝不盲猜列位置**：若上传表格既不满足长表必填三元组（`row_id`, `col_id`, `value`），也不包含 $\ge 2$ 个数值样本列，Python 与 R 引擎均会立即抛出 `DataContractError` 并列出当前表头。
> - **统计与实验设计防呆 (`design_guardrail` & `apply_scaling`)**：
>   - `scale="row"` 且矩阵列数 $< 3$：触发 `level="caution"` 黄色预警，提示按行 Z-score 在 2 列下仅退化为 $\pm 1$ 符号对比。
>   - 恒定值行（行标准差 $\text{SD} = 0$）执行行 Z-score 时：自动将该行 Z-score 设为 `0.0` 并输出明确警告，严防产生 `NaN` 空白条纹。
>   - `1 vs 1` 样本量触发 `level="block"` 警示，`2 vs 2` 触发 `level="caution"` 提示。

### 2.2 可选增强列与缺失时的优雅降级

| 可选字段名 | 类型 | 适用模板与缺失时的优雅降级行为 |
| :--- | :--- | :--- |
| `size` | `float` | 用于 `heatmap_105832` (`dot_matrix`) 与 `heatmap_6379` (`dot_grouped`) 映射气泡面积（如表达细胞百分比 `pct_exp`）。若用户上传普通矩阵不含 `size` 列，自动优雅降级为标准色块热图 (`tile`) 并给出提示。 |
| `row_group` | `string` | 用于 `heatmap_102348`（四分组时序轨迹）、`heatmap_20907`（环形通路扇区）、`heatmap_103429`（二倍体/非整倍体分组）与 `heatmap_103354`（多细胞类型纵向分块）。若缺失则自动降级为单块标准热图 (`tile`)。 |
| `col_group` | `string` | 用于 `heatmap_103372` / `heatmap_103354`（顶部 `Primary/Recall`、`Naive/IAV d10` 分组色带）、`heatmap_103429`（染色体交替黑白条带）与 `heatmap_105832`（底部谱系分组括号）。 |
| `sig_label` | `string`/`float` | 用于 `heatmap_80024` (`cor_stars`) 与 `heatmap_79631` (`composite_cor`) 格内显著性星号；若传入数值型 $P$ 值列（`padj`/`pvalue`），自动按 $<0.001 \to \text{***}, <0.01 \to \text{**}, <0.05 \to \text{*}$ 转换。 |

---

## 3. 归档审查与 10 套真正热图顶刊模板（按 Likes 降序）

> **关于 `plottie_archive/heatmap/` 全部 20 张原图的严格审查说明**：
> 经逐一使用视觉工具审查 `/plottie_archive/heatmap/` 下全部 20 个归档目录，我们剔除了 **10 张被原网站错误打上 `heatmap` 标签的非热图图表**：
> - `#21089`（机器学习特征筛选流程图）、`#28928`（GLUE/MOFA 多组学架构示意图）、`#4189`（pQTL 分析流程图 + 曼哈顿图）、`#105950`（太赫兹连续物理光谱图）、`#24291`（环形系统发育树进化分支图）、`#103575`（小鼠实验示意图 + 钙信号轨迹图）、`#103474`（等离激元连续光谱图）、`#103414`（H&E 组织病理切片拼图）、`#103135`（二维荧光等高线图）、`#103151`（材料实物摄影拼图）。
>
> 保留全部 **10 张真正的生物医学矩阵热图与点阵热图**，按 `like_count` 降序（同赞按 `views` 降序）排列如下：

| 排名 | 模板 ID (`id`) | 兼容别名 | Plottie ID & 期刊出处 | 版式 (`layout`) | 核心视觉特征 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **#01** | `heatmap_105832` | `rank01_plot105832` | `#105832` (*Nature Genetics* 2025 Fig. 2c, ♥18, 1025 views) | `dot_matrix` | 31×31 单细胞谱系标志基因点阵热图 + 蓝白暗红渐变 + CM/EC/FB 虚线框与底部亚群括号 |
| **#02** | `heatmap_102348` | `rank02_plot102348` | `#102348` (*Nature Genetics* 2023 Fig. 2d, ♥5, 276 views) | `faceted_time_profile` | 四分组时序表达谱（上方均值折线+峰值箭头，下方 5 阶离散红色热图） |
| **#03** | `heatmap_79631` | `rank03_plot79631` | `#79631` (*Microbiome* 2023 Fig. 1d, ♥5, 110 views) | `composite_cor` | 复合热图：左侧 KO 下三角相关性气泡矩阵 + 中间菌种相关矩阵 + 右侧临床斑块 $\beta$ 色块与星号 |
| **#04** | `heatmap_6379` | `rank04_plot6379` | `#6379` (*Cell* 2025 Fig. 4m, ♥4, 741 views) | `dot_grouped` | 分组单细胞带黑边气泡点阵热图 (`Day 21` 4 供体分组 × 12 基因，底部双图例) |
| **#05** | `heatmap_80024` | `rank05_plot80024` | `#80024` (*BMC Bioinformatics* 2023 Fig. 2a, ♥4, 191 views) | `cor_stars` | 22×22 CIBERSORT 免疫浸润相关性方格热图 + 顶部 45° 斜标签 + 格内 `*`/`**` 显著性星号 |
| **#06** | `heatmap_20907` | `rank06_plot20907` | `#20907` (*Science Advances* 2024 Fig. 6a, ♥4, 176 views) | `circular_pathway` | 极坐标环形多通路热图（3 圈实验条件 `Met-EV/EV/PBS` × 4 大代谢/衰老扇区 + 中心色标） |
| **#07** | `heatmap_6423` | `rank07_plot6423` | `#6423` (*Cell* 2025 Fig. 3, ♥2, 727 views) | `tile` | 经典高对比蓝-白-暗红表达密度 Z-score 矩形色块热图（白细网格线 + 右侧紧凑色标） |
| **#08** | `heatmap_103429` | `rank08_plot103429` | `#103429` (*Nature Communications* 2025 Fig. 2, ♥1, 42 views) | `cnv_chrom` | 全基因组拷贝数变异 (CNV) 热图 + 顶部染色体交替黑白条带 + 左侧倍性分组条 + 底部 Consensus 与癌基因引线 |
| **#09** | `heatmap_103372` | `rank09_plot103372` | `#103372` (*Nature Communications* 2025 Fig. 4, ♥0, 63 views) | `annotated_tile` | 紫-黑-黄高对比免疫基因热图 + 顶部天蓝/珊瑚红分组注释条 (`Primary`/`Recall`) + 斜体基因名 |
| **#10** | `heatmap_103354` | `rank10_plot103354` | `#103354` (*Nature Communications* 2025 Fig. 1, ♥0, 28 views) | `split_blocks` | 纵向三细胞类型分块热图 (`Epithelial cells` / `Fibroblasts` / `Endothelial cells`) + 顶部实验条件色条 + 底部水平色标 |

---

## 4. 快速使用指南

### 方式一：命令行一键出图（Python 或 R 双引擎）

```bash
# 1. 使用 Python 引擎渲染宽表或长表（自动识别格式，支持聚类与导出独立脚本）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/python/heatmap_engine.py \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/datasets/heatmap_6423.tsv \
  --template heatmap_6423 \
  --output heatmap_6423_custom.pdf \
  --export-py heatmap_6423_repro.py \
  --export-r heatmap_6423_repro.R

# 2. 使用 R 引擎直接渲染同一模板
/Users/aya/miniconda3/bin/Rscript /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/R/heatmap_engine.R \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/datasets/heatmap_6423.tsv \
  --template heatmap_6423 \
  --output heatmap_6423_R.pdf

# 3. 一键生成全部 10 套模板的「原图 | Python 引擎 | R 引擎」三联对比验证图
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/python/heatmap_engine.py --verify-all --with-r
```

### 方式二：启动交互式调参工作台（支持 Python / R 双引擎实时切换）

```bash
# 启动 Web 交互工作台（零额外前端依赖，自动检测本地 Rscript 支持双引擎实时切换）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/python/shiny_studio.py --port 8765
```

或使用原生 R Shiny（`bslib` Bootstrap 5 界面）：

```bash
/Users/aya/miniconda3/bin/Rscript -e 'shiny::runApp("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-heatmap/R/app.R", port=8766)'
```
