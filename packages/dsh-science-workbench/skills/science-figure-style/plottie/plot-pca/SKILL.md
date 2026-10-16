---
name: plot-pca
description: Publication-grade 1:1 PCA / PCoA / MDS / Harmony Ordination dual-engine (Python matplotlib + R ggplot2/ggrepel/ggtext/patchwork) and Shiny interactive adjustment studio powered by 10 top-liked Plottie.art journal templates (Nature Genetics, Science Advances, Nature, Nature Methods, Cell, Cell Reports, Cell Stem Cell). Supports both pre-computed ordination coordinates (prcomp, DESeq2::plotPCA, Seurat, FactoMineR, vegan/QIIME2 PCoA, limma::plotMDS, PLINK, Harmony) and raw Features x Samples / Samples x Features expression matrices via deterministic SVD with sample-size and 95% confidence ellipse guardrails.
---

# `plot-pca`: 顶刊 PCA / PCoA / MDS 降维排序图 1:1 双引擎复刻与 Shiny 交互调参技能 (Spec v2.0.0)

## 1. 架构概览与单一事实来源 (`spec/`)

- **共享规范与模板定义**：[templates.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/spec/templates.json)（定义全部 10 套顶刊 PCA/MDS 排序图模板的物理尺寸、配色、字体、置信椭圆参数、连续色标、双序图载荷向量、轨迹曲线、动态方差占比占位符 `{pc1_var}`/`{pc2_var}` 及数据/代码来源标注）。
- **跨流程列名同义词注册表**：[column_aliases.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/spec/column_aliases.json) 与 [pca_data_contract.json](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/schemas/pca_data_contract.json)（Python 与 R 共享同一套列名识别规则与表达矩阵自动 SVD 降维规则，绝不按列位置盲猜）。
- **Python 引擎**：[pca_engine.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/python/pca_engine.py)（基于 `matplotlib` + `numpy`，内置二维协方差矩阵特征分解 95% 置信椭圆计算、1D 高斯核密度边际分布、双序图载荷向量与完整 SVG/PDF/PNG 矢量导出）。
- **R 引擎**：[pca_engine.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/R/pca_engine.R)（基于 `ggplot2` + `ggrepel` + `ggtext` + `patchwork` + `ragg` + `stats::prcomp`，与 Python 引擎 1:1 共享 `spec/templates.json` 参数与 SVD 主轴符号对齐规则）。
- **交互调参工作台**：
  - Python 浏览器工作台（支持切换 Python / R 实时渲染引擎）：[shiny_studio.py](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/python/shiny_studio.py)
  - 原生 R Shiny 应用：[app.R](file:///Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/R/app.R)

---

## 2. 双模式标准输入数据结构 (`DataContract`) 与样本量防呆守卫

### 2.1 模式 A：已计算的降维坐标表 (`coordinates_table`)

自动识别 7 类主流上游降维输出表（`R prcomp` / `DESeq2::plotPCA`、`Seurat` `Embeddings(obj, "pca")`、`FactoMineR` / `factoextra`、`vegan` / `QIIME2` PCoA、`limma::plotMDS`、`PLINK --pca`、`Harmony` 批次整合坐标），支持手动覆盖列映射：

| 标准字段名 | 类型 | 含义 | 自动识别的上游列名（详见 `spec/column_aliases.json`） |
| :--- | :--- | :--- | :--- |
| `sample_id` | `string` | 样本 / 细胞 / 样方唯一标识 | `sample`, `sample_id`, `SampleID`, `cell`, `cell_id`, `barcode`, `cell_barcode`, `id`, `name`, `IID`, `FID` 及 `write.csv` 未命名首列 (`""`, `Unnamed: 0`, `X`, `V1`) |
| `pc1` | `float` | 第一主轴（横轴）坐标 | `PC1`, `PC_1` (Seurat), `Dim.1`/`Dim1` (FactoMineR), `Axis.1`/`Axis1` (ape/phyloseq), `PCoA1` (vegan/QIIME2), `MDS1` (limma), `HARMONY_1`, `Comp.1` |
| `pc2` | `float` | 第二主轴（纵轴）坐标（兼容 PC1 vs PC3 双序图） | **优先匹配第二轴**：`PC2`, `PC_2`, `Dim.2`, `Axis.2`, `PCoA2`, `MDS2`, `HARMONY_2`；**回退匹配第三轴**：`PC3`, `PC_3`, `Dim.3`, `Axis.3` |

### 2.2 模式 B：数值表达 / 丰度矩阵自动 SVD 降维 (`matrix_features_x_samples` / `matrix_samples_x_features`)

当用户直接传入标准化后的数值表达矩阵（如 VST / rlog / $\log_2(\text{TPM}+1)$ / 代谢物峰面积矩阵，未包含预计算的 `PC1`/`PC2` 列）时，Python (`numpy.linalg.svd`) 与 R (`stats::prcomp`) 引擎会自动识别矩阵方向：
- **特征 × 样本矩阵 (`Features × Samples`)**：首列为特征名（`gene`, `gene_id`, `feature_id`, `protein` 或 `""`），其余 $\ge 3$ 列全为数值样本列（且行数 $\ge 3$）。自动转置为样本 × 特征矩阵后居中（可选 `scale_features=True` 标准化）并执行 SVD，自动从样本名剥离 `_rep1`/`-1` 后缀推断 `group`。
- **样本 × 特征矩阵 (`Samples × Features`)**：首列为 `sample_id`（可选第二列为 `group`），其余 $\ge 3$ 列全为数值特征列。
- **跨语言符号一致性保证**：Python 与 R 均将每个主成分载荷绝对值最大的特征方向固定为正，确保同一矩阵在 Python 与 R 中输出的 `PC1`/`PC2` 坐标及解释方差占比 `{pc1_var}%`、`{pc2_var}%` 完全一致。

> [!IMPORTANT]
> - **绝不盲猜列位置**：若上传表格既无主成分坐标列，也不是有效的数值表达矩阵（例如误传了 `gene, log2FoldChange, padj` 差异表达表），Python 与 R 引擎均会抛出明确的 `DataContractError` 并列出当前可用表头，引导用户在 CLI 或 Shiny 侧边栏手动指定列映射。
> - **实验设计样本量与置信椭圆防呆 (`design_guardrail`)**：
>   - **总样本数 $N < 3$**：触发 `level="block"` 红色警示，提示 1–2 个样本在主成分空间退化为单点或一维线段，无法进行有意义的降维排序。
>   - **任一分组样本数 $n_g < 3$ 且开启置信椭圆**：触发 `level="caution"` 黄色提示，指出二维协方差 95% 置信椭圆要求每组至少 $n \ge 3$ 个生物学重复；引擎会自动跳过 $n_g < 3$ 分组的椭圆绘制而仅绘制散点，防止奇异协方差矩阵崩溃或产生误导性椭圆。
>   - **每组 $n_g \ge 3$**：通过检验（`level="ok"`）。

### 2.3 可选增强列（按模板 `requires` 声明自动激活或优雅降级）

| 可选字段名 | 类型 | 适用模板与缺失时的优雅降级行为 |
| :--- | :--- | :--- |
| `group` | `string` | 生物学分组 / 细胞亚群 / 批次列（`group`, `condition`, `cell_type`, `cluster`, `cohort`, `subtype`）。用于离散着色、图例与分组置信椭圆。 |
| `ellipse_group` | `string` | 用于 `pca_42459`（散点按 5 个精细亚群着色，而置信椭圆按 3 个大类 `GLS`/`WM`/`GM` 绘制）。若缺失则默认与 `group` 相同。 |
| `score` | `float` | 连续数值着色列（`score`, `expression`, `norm_exp`, `ec50`, `pixel_count`, `pseudotime`）。用于 `pca_105838`、`pca_17028`、`pca_5153`。若缺失则自动退回为通用分组散点/置信椭圆图并给出提示。 |
| `facet` | `string` | 分面网格列（`facet`, `panel`, `marker`, `feature`）。用于 `pca_105838` (3×2 标志基因网格) 与 `pca_55309` (3×2 PCA vs Harmony 整合网格)。若缺失则自动退回为单面板图。 |
| `pc1_var` / `pc2_var` | `float` | 第一/第二主轴解释方差百分比（如 `47.4`、`16.9`）或 $R^2$（如 `0.73`、`0.07`），动态填入 `{pc1_var}` 与 `{pc2_var}` 占位符。若坐标表未提供，则按样本在两轴上的方差占比自动估算。 |
| `layer` | `string` | 图层类型（`sample` vs `grid`），用于 `pca_5153` 背景 2D 像素密度网格与前景样方散点的分层渲染。 |

---

## 3. 10 套 Plottie 顶刊高赞 PCA / MDS 模板（按 Likes & Views 降序）

> **关于原归档图片甄别与诚实来源标注**：
> 经逐一核验 `/plottie_archive/pca/` 下的全部 20 张图片，其中 **`#8633`**（*Nature Communications* 2023 Fig. 6a，实为多维临床指标**雷达图 / Spider chart**，★2）与 **`#89656`**（*Genome Medicine* 2023 Fig. 3b，实为 **t-SNE** 图，★0）属于原网站标签误分类，已严格从 PCA 模板库中剔除。以下精选点赞与浏览量最高的 **10 套真正 PCA / MDS / Harmony 降维排序图模板**，每套模板在 `spec/templates.json` 中均诚实标注 `provenance.data` 与 `provenance.style`：

| 排名 | 模板 ID (`id`) | 兼容旧 ID | Plottie ID & 期刊出处 | 布局 (`layout`) | 演示数据来源 (`provenance.data`) | 核心视觉特征 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **#01** | `pca_105838` | `rank01_plot105838` | `#105838` (*Nature Genetics* 2025 Fig. 4d, ★13, 867 views) | `facet_continuous` | `synthetic` | 3×2 多基因分面 (`GATA6`/`GATA4`/`LEFTY1`/`SOX17`/`CER1`/`LHX1`) + 面板独立上限蓝白红 (`RdBu_r`) 连续表达色标 |
| **#02** | `pca_17028` | `rank02_plot17028` | `#17028` (*Science Advances* 2024 Fig. 1a, ★2, 18 views) | `continuous` | `synthetic` | 经典 L 型坐标轴 + 新月形连续轨迹 (`Fish EC50` 对数色标 `<10⁻⁴`–`10²` mg/liter，深红-粉紫-深蓝渐变) |
| **#03** | `pca_5153` | `rank03_plot5153` | `#5153` (*Nature* 2025 Fig. 1c, ★1, 618 views) | `biplot_density` | `synthetic` | PC1 vs PC3 双序图 (`Biplot`)：底层 Viridis 像素密度热图 + 3 类样方空心/实心散点 + 9 条青色环境变量载荷箭头与红字标注 |
| **#04** | `pca_102203` | `rank04_plot102203` | `#102203` (*Nature Methods* 2023 Fig. 4d, ★1, 111 views) | `reference_query` | `synthetic` | 参考图谱投射：底层浅灰 Reference 散点 + 顶层 4 级疾病严重度着色 (`Healthy`/`Mild`/`Moderate`/`Severe`) + 左下角极简 L 轴 |
| **#05** | `pca_37080` | `rank05_plot37080` | `#37080` (*Cell* 2024 Fig. 6e, ★1, 52 views) | `trajectory` | `synthetic` | 细胞命运转换轨迹 PCA (`-4OHT` 钢蓝 vs `+4OHT` 亮橙) + 3 段弧形分化箭头 + 亚群原位粗体标注 (`Oct4⁺`/`DP`/`Pdgfra⁺`) |
| **#06** | `pca_102206` | `rank06_plot102206` | `#102206` (*Nature Methods* 2023 Fig. 5d, ★1, 49 views) | `marginal_kde` | `synthetic` | 主散点面板 + 顶部 PC1 与右侧 PC2 半透明核密度曲线 (`Marginal KDE`) + 右上角动态 $R^2_{\text{PC1}} / R^2_{\text{PC2}}$ 统计标注 |
| **#07** | `pca_55309` | `rank07_plot55309` | `#55309` (*Cell* 2025 Fig. 3e, ★1, 18 views) | `integration_grid` | `synthetic` | 3×2 批次整合对比网格：左列未整合 `PCA` (`PC1`/`PC2`) vs 右列 `Harmony` (`HARMONY_1`/`HARMONY_2`)，按平台/重复特异性/聚类着色 |
| **#08** | `pca_11267` | `rank08_plot11267` | `#11267` (*Cell* 2024 Fig. 2i, ★1, 18 views) | `ellipse` | `synthetic` | 类器官转录组 PCA：L 型经典轴 + 3 组 (`dorsal FeBO`/`ventral FeBO`/`maturation`) 半透明填充带描边置信椭圆 + 左上堆叠大圆点图例 |
| **#09** | `pca_42459` | `rank09_plot42459` | `#42459` (*Cell Reports* 2025 Fig. 1h, ★1, 16 views) | `ellipse` | `synthetic` | 星形胶质细胞亚型 MDS 排序：5 亚型着色 + 3 大类无描边柔光椭圆背景 + 浅灰主网格 + 组旁斜体标志基因注释 |
| **#10** | `pca_1858` | `rank10_plot1858` | `#1858` (*Cell Stem Cell* 2024 Fig. 2d, ★1, 15 views) | `ellipse` | `synthetic` | 经典 Bulk RNA-seq 样本 PCA：四周闭合黑框 + 3 组 (`iAECs`/`iVECs-RA`/`iVECs`) 95% 置信椭圆 + 椭圆旁同色文字直接标注（无外部图例） |

---

## 4. 快速使用指南

### 方式一：命令行一键出图（Python 或 R 双引擎）

```bash
# 1. 使用 Python 引擎渲染坐标表或表达矩阵（自动识别 Mode A 坐标表 / Mode B 矩阵，带样本量与置信椭圆防呆检查）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/python/pca_engine.py \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/datasets/pca_11267.tsv \
  --template pca_11267 \
  --n-samples 33 --min-group-n 9 \
  --output pca_11267_custom.pdf \
  --export-py pca_11267_repro.py \
  --export-r pca_11267_repro.R

# 2. 使用 R 引擎直接渲染同一模板
/Users/aya/miniconda3/bin/Rscript /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/R/pca_engine.R \
  --input /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/datasets/pca_11267.tsv \
  --template pca_11267 \
  --n-samples 33 --min-group-n 9 \
  --output pca_11267_R.pdf

# 3. 一键生成全部 10 套模板的「原图 | Python 引擎 | R 引擎」三联对比验证图
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/python/pca_engine.py --verify-all --with-r
```

### 方式二：启动交互式调参工作台（支持 Python / R 双引擎实时切换）

```bash
# 启动 Web 交互工作台（零额外前端依赖，自动检测本地 Rscript 支持双引擎实时切换）
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
/opt/homebrew/bin/python3 /Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/python/shiny_studio.py --port 8767
```

或使用原生 R Shiny（`bslib` Bootstrap 5 界面）：

```bash
/Users/aya/miniconda3/bin/Rscript -e 'shiny::runApp("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills/plot-pca/R/app.R", port=8768)'
```
