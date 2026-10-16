---
name: plot-volcano
description: Publication-grade 1:1 Volcano Plot dual-engine (Python matplotlib + R ggplot2/ggrepel/ggtext) and Shiny interactive adjustment studio powered by 12 top-liked Plottie.art journal templates (Immunity, Nature Medicine, Cell Metabolism, Molecular Cell, Nature, Microbiome, Cancer Cell, Cell Reports, Nature Genetics, Nature Communications, BMC Medicine). Supports DESeq2, nf-core/differentialabundance, edgeR, limma, Seurat, TOBIAS, Perseus/DEP, and Cox HR tables with experimental design guardrails.
---

# `plot-volcano`: 顶刊火山图 1:1 双引擎复刻与 Shiny 交互调参技能 (Spec v2.0.0)

## 1. 架构概览与单一事实来源 (`spec/`)

- **共享规范与模板定义**：[templates.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/spec/templates.json)（定义全部 12 套顶刊火山图模板的物理尺寸、配色、字体、阈值、动态计数占位符及数据/代码来源标注）。
- **跨流程列名同义词注册表**：[column_aliases.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/spec/column_aliases.json) 与 [volcano_data_contract.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/schemas/volcano_data_contract.json)（Python 与 R 共享同一套列名识别规则，绝不按列位置盲猜）。
- **Python 引擎**：[volcano_engine.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/python/volcano_engine.py)（基于 `matplotlib` + `numpy`，内置像素级标签防重叠力导向排布器与完整 SVG/PDF/PNG 矢量导出）。
- **R 引擎**：[volcano_engine.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/R/volcano_engine.R)（基于 `ggplot2` + `ggrepel` + `ggtext` + `patchwork` + `ragg`，与 Python 引擎 1:1 共享 `spec/templates.json` 参数）。
- **交互调参工作台**：
  - Python 浏览器工作台（支持切换 Python / R 实时渲染引擎）：[shiny_studio.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/python/shiny_studio.py)
  - 原生 R Shiny 应用：[app.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/R/app.R)

---

## 2. 标准输入数据结构 (`DataContract`) 与样本量防呆守卫

### 2.1 核心必填列（自动识别 8 类主流上游结果表，支持手动覆盖）

| 标准字段名 | 类型 | 含义 | 自动识别的上游列名（详见 `spec/column_aliases.json`） |
| :--- | :--- | :--- | :--- |
| `feature_id` | `string` | 基因 / 蛋白 / 代谢物 / TF Motif 唯一标识 | `gene`, `genes`, `gene_name`, `gene_symbol`, `symbol`, `ID`, `Gene.Names`, `Protein.Names`, `biomarker`, `name`, `motif` 及 `write.csv` 未命名首列 (`""`, `Unnamed: 0`, `X`, `V1`) |
| `x_val` | `float` | 效应量（$\log_2\text{FC}$、$\text{diff\_binding\_score}$、$\log_{10}\text{HR}$ 等） | `log2FoldChange` (DESeq2), `logFC` (edgeR/limma/nf-core), `avg_log2FC` (Seurat), `log2_ratio`/`Difference` (Perseus/DEP), `*_change` (TOBIAS), `log10_HR`/`Estimate` (Cox) |
| `y_val` | `float` | 校正后 $P$ 值（优先）、原始 $P$ 值或 $-\log_{10}(P)$ | **优先匹配校正列**：`padj`, `FDR`, `adj.P.Val`, `p_val_adj`, `q_value`；**回退匹配原始列（带警告）**：`pvalue`, `PValue`, `P.Value`, `p_val`, `logrank_p`；**已转换列**：`neg_log10_p`, `Log10(Adj. P-value)` |

> [!IMPORTANT]
> - **绝不盲猜列位置**：若上传表格中无法识别 `x_val` 或 `y_val`，Python 与 R 引擎均会抛出明确的 `DataContractError` 并列出当前可用表头，引导用户在 CLI 或 Shiny 侧边栏手动指定列映射。
> - **实验设计样本量防呆 (`design_guardrail`)**：
>   - `1 vs 1`（无生物学重复）：触发 `level="block"` 红色警示，提示组内方差无法估计，建议改绘 MA 图或 $\log_2\text{FC}$ 排序图。
>   - `2 vs 2`（每组仅 2 重复）：触发 `level="caution"` 黄色提示，提醒统计功效较低。
>   - `≥3 vs ≥3`：通过检验（`level="ok"`），配对设计提示确认上游模型已纳入配对协变量。

### 2.2 可选增强列（按模板 `requires` 声明自动激活或优雅降级）

| 可选字段名 | 类型 | 适用模板与缺失时的优雅降级行为 |
| :--- | :--- | :--- |
| `contrast` | `string` | 用于 `volcano_37292` (*Immunity* 2×2 多对比网格)。若用户表无此列，自动降级为单面板火山图并给出提示。 |
| `exclusive_side` | `string` | 用于 `volcano_37292` 左右两侧 `Detected only in this group` 纵向散点带（取值 `left_only` / `right_only`）。 |
| `group` | `string` | 用于 `volcano_104632`（蛋白复合物分类着色与形状编码）及 `volcano_102499`（`Cox+logR` / `logR` 分组）。若缺失则按阈值自动分为 Up / Down / NS。 |
| `size` | `float` | 用于 `volcano_4246`（散点面积映射突变患者数 `n_patients` 或丰度 `baseMean`）。若缺失则使用统一散点半径。 |
| `highlight` / `shape` | `string`/`bool` | 用于 `volcano_102499`（Cox $P<0.05$ 三角形）、`volcano_65267`（关键标志物菱形高亮）与 `volcano_20695`（IEG 绿色高亮）。 |
| `label` | `string` | 显式指定需引线标注的特征文本；若不提供，引擎自动标注最显著的 `top_n_labels` 个特征及用户指定的 `label_genes`。 |

---

## 3. 12 套 Plottie 顶刊高赞火山图模板（按 Likes 降序）

> **关于原图分类清理与诚实来源标注**：
> 原归档中 `#105798`（ChIP-seq MA 图）、`#52553`（GO 富集气泡图）与 `#28968`（*Nature Methods* 2024 Fig. 2g PRO-seq MA 图）经核实不属于火山图，已从火山图模板列表中剔除（原 `#28968` 移至 `_legacy/`），并替补纳入真正的火山图 `#65487`（*BMC Medicine* 2023 Fig. 5a，360 浏览）。每套模板在 `spec/templates.json` 中均诚实标注 `provenance.data`（`author` 原作者真实数据 vs `synthetic` 合成演示数据）与 `provenance.style`（`reconstructed_from_figure`）。

| 排名 | 模板 ID (`id`) | 兼容旧 ID | Plottie ID & 期刊出处 | 布局 (`layout`) | 演示数据来源 (`provenance.data`) | 核心视觉特征 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **#01** | `volcano_37292` | `rank01_plot37292` | `#37292` (*Immunity* 2024 Fig. 1I, ★5) | `grid` | `synthetic` | 2×2 多组织对比网格 + 左右两侧纵向单组特异检出条带 + 橙色高亮标注 |
| **#02** | `volcano_102499` | `rank02_plot102499` | `#102499` (*Nature Medicine* 2023 Fig. 4a, ★2) | `clinical` | `synthetic` | 临床 MFS $\log_{10}(\text{Cox HR})$ + 圆点/三角形双检验编码 (`Cox+logR` 洋红 vs `logR` 橙色) |
| **#03** | `volcano_667` | `rank03_plot667` | `#667` (*Cell Metabolism* 2025 Fig. 6C, ★2) | `single` | `synthetic` | 双色富文本标题 + 黑圈靶环高亮 + 白底黑框引线标签 + 动态上下调计数 |
| **#04** | `volcano_104632` | `rank04_plot104632` | `#104632` (*Molecular Cell* 2025 Fig. 3C, ★2) | `complex` | `synthetic` | 粉/紫显著区背景色块填充 + 多蛋白复合物（CHCHD4/MICOS/ATP synthase）多形状着色 |
| **#05** | `volcano_128` | `rank05_plot128` | `#128` (*Nature* 2025 Fig. 3e, ★1) | `single` | `synthetic` | 单细胞 $T_{\text{pex}}$ vs $T_{\text{mpc}}$ 蓝橙高对比散点 + 斜体圆角白底框标注 + 动态基因计数 |
| **#06** | `volcano_65267` | `rank06_plot65267` | `#65267` (*Microbiome* 2023 Fig. 6b, ★1) | `single` | `synthetic` | 黑色 NS 基线散点 + 红/蓝菱形 (`diamond`) 关键标志物高亮 + 主副刻度线 |
| **#07** | `volcano_821` | `rank07_plot821` | `#821` (*Cancer Cell* 2025 Fig. 2A, ★1) | `single` | `synthetic` | EnhancedVolcano 风格网格 + 顶部水平四分类图例 + 右下角动态 `total = {n_total} variables` |
| **#08** | `volcano_20695` | `rank08_plot20695` | `#20695` (*Cell Reports* 2024 Fig. 3C, ★1) | `single` | **`author`** (`Griffiths_Yoo_et_al`) | 原论文真实 18,968 基因回肠 RNA-seq 表 + 四周内向镜像刻度 + IEG 绿色高亮 |
| **#09** | `volcano_4246` | `rank09_plot4246` | `#4246` (*Nature Genetics* 2025 Fig. 5a, ★1) | `bubble` | **`author`** (`ImmuneLENS`) | 原论文真实体细胞突变免疫浸润数据 + 散点面积映射突变患者数 + 双图例 |
| **#10** | `volcano_102937` | `rank11_plot102937` | `#102937` (*Nature Communications* 2025 Fig. 3b, ★0, 622 views) | `single` | **`author`** (`AgingHSC-Multiome`) | 原论文真实造血干细胞亚群 q-HSC vs MLin-HSC 差异表 + 粗黑框 + 粗斜体基因标注 |
| **#11** | `volcano_91558` | `rank10_plot91558` | `#91558` (*Nature Genetics* 2023 Fig. 4f, ★0, 412 views) | `single` | **`author`** (`csbg/tfcf`) | 原论文真实 TOBIAS 染色质足迹数据 + `Gained` 紫色 / `Lost` 棕色 + 引线标注 |
| **#12** | `volcano_65487` | `rank12_plot65487` | `#65487` (*BMC Medicine* 2023 Fig. 5a, ★0, 360 views) | `single` | `synthetic` | 经典红蓝高密度转录组火山图 (`edgeR` 格式) + 右侧 `Up {n_up} / Not {n_ns} / Down {n_down}` 计数图例 |

---

## 4. 快速使用指南

### 方式一：命令行一键出图（Python 或 R 双引擎）

```bash
# 1. 使用 Python 引擎渲染自定义差异分析表（自动识别列名，带样本量防呆检查）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/python/volcano_engine.py \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/datasets/rank08_plot20695.tsv \
  --template volcano_20695 \
  --n1 4 --n2 4 \
  --output volcano_20695_custom.pdf \
  --export-py volcano_20695_repro.py \
  --export-r volcano_20695_repro.R

# 2. 使用 R 引擎直接渲染同一模板
/Users/aya/miniconda3/bin/Rscript /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/R/volcano_engine.R \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/datasets/rank08_plot20695.tsv \
  --template volcano_20695 \
  --n1 4 --n2 4 \
  --output volcano_20695_R.pdf

# 3. 一键生成全部 12 套模板的「原图 | Python 引擎 | R 引擎」三联对比验证图
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/python/volcano_engine.py --verify-all --with-r
```

### 方式二：启动交互式调参工作台（支持 Python / R 双引擎实时切换）

```bash
# 启动 Web 交互工作台（零额外前端依赖，自动检测本地 Rscript 支持双引擎实时切换）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/python/shiny_studio.py --port 8765
```

或使用原生 R Shiny（`bslib` Bootstrap 5 界面）：

```bash
/Users/aya/miniconda3/bin/Rscript -e 'shiny::runApp("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-volcano/R/app.R", port=8766)'
```
