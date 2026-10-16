# 使用帮助画廊

在 DSH 左侧导航底部点击书本图标旁的 **User guide / 使用指南**，打开右侧的七类使用示例。侧栏收起时保留书本图标，可用鼠标或键盘打开。当前页面有对话时，指南显示在该对话的原生右侧栏；没有当前对话的页面（如插件管理）也可弹出右侧指南，浏览和复制提示词，关闭按钮或 Esc 返回原界面，不会创建新对话。AI 课堂需要先打开一个对话。对话框上方的 **How to use / 如何使用** 也可打开同一份指南。

页面默认英文；左上角 **EN / 中文** 切换整个帮助栏、左侧入口和标签标题。语言偏好保存在当前浏览器的 `science-workbench:help-language`，刷新后继续使用；存储不可用时仍可在本次页面中切换。

画廊参考 [Vivace](https://vivace-inc.co.jp/) 的留白、细线分隔与作品网格，每种技术一个格子。通常为两列，窄屏为一列，宽面板为三列。封面是使用内置生图模型生成的七张原创简笔画，以浅底、深色线条和少量鼠尾草绿对应各自的分析内容。

| 卡片 | 英文标题 | 封面内容 |
|---|---|---|
| 转录组分析 | Transcriptomics | RNA、表达矩阵与表达比较 |
| 单细胞测序分析 | Single-cell sequencing | 单个细胞与聚类 |
| 空间转录组 | Spatial transcriptomics | 组织、空间测量点与细胞 |
| 各类表观遗传分析 | Epigenetic analysis | 染色质、核小体与信号轨迹 |
| 各类生物信息学图像绘图与调整 | Plotting & refinement | 图形面板与编辑铅笔（含 Plottie 72 套顶刊模板、R/Python 双引擎与 Shiny 调参） |
| 复现好图 | Figure reconstruction | 参考图与复现布局（含 Plottie 顶刊归档 1:1 复刻与三联对比） |
| 生成解读报告 | Interpretation reports | 报告、图表与证据检查 |

点击卡片后可查看中英文示例提示词、所需数据与材料、可用工具与方法、预期产物，以及底部的 **Plottie 顶刊模板教程与实战例子**。点击 **Copy prompt / 复制提示词** 后，粘贴到对话框，替换 `<…>` 中的数据路径、模板编号、实验设计和目标，再发送。剪贴板访问失败时，文本框会自动选中全文，可按 Ctrl+C 或 ⌘C 复制。**All workflows / 全部分析场景** 返回画廊并恢复浏览位置。

每张卡片新增 **Learn with AI · real-data lesson / AI 教学 · 真实数据课程**。课程提供原始数据案例、基础解释、理解题和 AI 问答；用户操作后才检查、下载或请求运行，详见 [AI 生物信息学课堂](CLASSROOM.zh-CN.md)。

工具清单列出工作台相关技能、方法与流程辅助工具；实际分析需核对对应软件依赖。提示词包含样本与重复检查、实验适配、统计校正、真实数据及证据关联要求。封面仅用于识别场景，不代表测量结果。

---

## Plottie 顶刊可复现绘图系统（Spec v2.0.0）教程与例子

在 **「如何使用 / How to use」** 画廊中，点击 **「各类生物信息学图像绘图与调整」** 或 **「复现好图」**，即可直接调用内置的 **Plottie Spec v2.0.0 顶刊可复现模板系统**（涵盖 7 大核心双引擎技能、72 套 1:1 顶刊模板，以及 32 类组学 477 套扩展预设）。

### 1. 内置 7 大核心双引擎技能与代表顶刊模板速查表

| 技能 ID | 绘图类型 | 模板数 | 代表顶刊模板示例（期刊 · 图号） | 自动识别上游表头（DataContract） | 样本量与统计护栏（`design_guardrail`） |
|---|---|---:|---|---|---|
| `plot-volcano` | 火山图 (Volcano Plot) | 12 | `volcano_104632` (*Molecular Cell* 2025 Fig 5f)<br>`volcano_37292` (*Immunity* 2024 Fig 3e)<br>`volcano_102499` (*Nature Medicine* 2023 Fig 4m) | `gene_symbol`/`gene`, `log2FoldChange`/`logFC`, `padj`/`FDR`/`pvalue` | 1v1 无重复阻断普通 P 值火山图；$N=2$ 提示功效极低；$N\ge 3$/组放行 |
| `plot-pca` | 主成分降维图 (PCA/PCoA/MDS) | 10 | `pca_17028` (*Cell* 2023 Fig 1c)<br>`pca_105838` (*Nature Genetics* 2025 Fig 1b) | 坐标表 (`PC1`, `PC2`, `group`) 或表达矩阵（自动 SVD / `prcomp`） | 总样本 $<3$ 阻断；单组样本 $<3$ 自动跳过 95% 置信椭圆并告警 |
| `plot-heatmap` | 聚类与块状热图 (Heatmap) | 10 | `heatmap_79631` (*Nature* 2024 Fig 2d)<br>`heatmap_105832` (*Nature Genetics* 2025 Fig 2a) | 宽矩阵 (`gene` × 样本列) 或长表 (`row_id`, `col_id`, `value`, `stars`) | 列数 $<3$ 时对按行 Z-score 发出退化警告；零方差行自动置 0 |
| `plot-gsea` | GSEA 富集曲线与 NES 图 | 10 | `gsea_126` (*Nature* 2025 Fig 3f)<br>`gsea_44807` (*Nature Communications* 2025 Fig 4b) | 排序基因曲线表或 `clusterProfiler`/`fgsea` 汇总表 (`Description`, `NES`, `FDR`) | 排序基因数 $<100$ 阻断；`FDR > 0.25` 发出非显著提示 |
| `plot-enrichment-dot` | 富集气泡/点阵图 (Dot Plot) | 10 | `enrichment_dot_52553` (*Nature Communications* 2023)<br>`enrichment_dot_105832` (*Nature Genetics* 2025) | `Description`/`Term`, `GeneRatio`（自动解析 `"15/120"` 分数）, `p.adjust`, `Count` | 基因集 $<5$ 或使用未校正原始 `pvalue` 时发出统计警告 |
| `plot-enrichment-bar` | 富集条形/双向蝶形图 (Bar Plot) | 10 | `enrichment_bar_93929` (*Nature Immunology* 2023)<br>`enrichment_bar_105687` (*Nature Genetics* 2025) | `Description`/`Term`, `p.adjust`/`NES`/`Count`, `ONTOLOGY`/`direction` | 自动由 `padj` 计算 $-\log_{10}(\text{padj})$；未校正 P 值告警 |
| `plot-wgcna` | WGCNA 共表达模块图 | 10 | `wgcna_25763` (*Nature Communications* 2024)<br>`wgcna_49027` (*Advanced Science* 2024) | 模块-表型矩阵 (`module`, `trait`, `cor`, `pval`) 或 `MM` vs `GS` 表 | 总样本 $N<8$ 阻断（假阳性极高）；$8\le N<15$ 警告；推荐 $N\ge 15$ |

---

### 2. 四步使用教程

#### 第一步：在「如何使用」中复制提示词并发送给工作区助手
打开 **「如何使用 / How to use」** $\rightarrow$ 点击 **「各类生物信息学图像绘图与调整」** $\rightarrow$ 点击 **「复制提示词」**，将 `<…>` 替换为你的真实数据路径与模板编号，例如：

```text
请根据 ./deseq2_dex_vs_untreated.tsv 使用 Plottie 顶刊模板 volcano_104632 绘制火山图。
列名与含义：自动识别 gene_symbol、log2FoldChange、padj；样本量设计：n_group1=4 vs n_group2=4。
请先通过 DataContract 与样本量统计护栏检查数据是否适合该图形，再调用 R 与 Python 双引擎 1:1 渲染。
尺寸：3.6 × 3.4 inch；字体：Arial；配色：模板原刊配色；导出：PDF / SVG / PNG + 零依赖独立 .R 脚本。
```

#### 第二步：通过 CLI 命令行查询模板与一键渲染
在终端中可使用 `science-workbench plottie`（或 `node packages/dsh-science-workbench/bin/science.mjs plottie`）完成模板浏览、完整性校验、双引擎渲染与独立脚本导出：

```sh
# 1) 列出火山图技能下的 12 套顶刊模板（或省略参数列出全部 7 大技能 72 套模板）
node packages/dsh-science-workbench/bin/science.mjs plottie list plot-volcano

# 2) 校验 7 大核心技能与 72 套顶刊模板完整性
node packages/dsh-science-workbench/bin/science.mjs plottie verify

# 3) 使用上游 DESeq2 结果表渲染顶刊火山图（支持 --engine python 或 --engine r）并导出独立 R 脚本
node packages/dsh-science-workbench/bin/science.mjs plottie render \
  --skill plot-volcano \
  --template volcano_104632 \
  --input ./deseq2_results.tsv \
  --engine python \
  --output-prefix ./output/volcano_104632 \
  --export-script ./output/volcano_104632_standalone.R \
  --params '{"title":"Dexamethasone vs Untreated","x_cutoff":1.0,"p_cutoff":0.05,"top_n_labels":8}' \
  --design '{"n_group1":4,"n_group2":4}'
```

#### 第三步：在 Node.js / ESM 中编程调用（完整可运行例子）
仓库内置了开箱即用的 `nf-core/rnaseq` 下游全套绘图示例脚本 [run_example.mjs](../examples/plottie-rnaseq-downstream/run_example.mjs)，可直接运行：

```sh
node packages/dsh-science-workbench/examples/plottie-rnaseq-downstream/run_example.mjs
```

你也可以在自己的脚本中直接导入 `dsh-science-workbench/plottie`：

```js
import {
  listPlottieSkills,
  renderPlottieTemplate,
} from 'dsh-science-workbench/plottie';

// 1. 查看 7 大核心双引擎技能
console.log(listPlottieSkills());

// 2. 传入上游 DESeq2 差异表达表，分别用 Python 与 R 引擎 1:1 渲染 PDF/PNG/SVG 并导出独立 R 脚本
const pyRes = renderPlottieTemplate({
  skill: 'plot-volcano',
  template: 'volcano_104632',
  inputPath: './custom_deseq2_results.tsv',
  engine: 'python',
  outputPrefix: './output/volcano_104632_py',
  exportScript: './output/volcano_104632_standalone.R',
  params: {
    title: 'Treatment vs Control (DESeq2)',
    x_cutoff: 1.0,
    p_cutoff: 0.05,
    top_n_labels: 8,
  },
  design: { n_group1: 3, n_group2: 3 },
});
console.log('生成文件:', pyRes.files);
```

#### 第四步：启动交互式 Shiny Studio 微调样式并导出独立代码
生成的图稿如需进一步微调配色、字号、坐标轴范围、显著性阈值或高亮特定靶基因，可一键启动 Web Studio 门户或单技能 Shiny 应用：

```sh
# 启动 7 大技能统一 Web Studio 门户（浏览 72 套三联对比图、在线切换 Python/R 引擎并导出代码）
node packages/dsh-science-workbench/bin/science.mjs plottie studio --port 8780

# 或直接启动单个技能的交互式 Studio（如火山图 Studio）
node packages/dsh-science-workbench/bin/science.mjs plottie studio plot-volcano --port 8781
```

#### 第五步：将新的好看图片交给 `ds-science` 自动分析、1:1 双引擎复刻并注册入库
如果你从最新顶刊或其它渠道获得了一张好看的科研图（`.png` / `.jpg` / `.webp`），可以直接交给 `ds-science` 的 **自动图谱入库引擎（`figure_ingestor.py`）**。它会自动完成：
1. **视觉特征提取 (`analyze`)**：解析图片物理宽高比、背景色、坐标边框形态（四边闭合 `box` vs 经典 L 型 `classic`）、网格线开关、高饱和度科研主色板（`palette_hex`、`col_up`、`col_down`、`col_ns`、`col_highlight`），并自动推断所属技能（如 `plot-volcano`、`plot-pca`、`plot-heatmap` 等）与最匹配的基准模板。
2. **1:1 双引擎复刻与入库 (`ingest`)**：生成 Spec v2.0.0 标准模板配置，调用 **Python (`matplotlib`) + R (`ggplot2`) 双引擎** 同时渲染 `.pdf` / `.png` / `.svg`，导出零依赖独立 `.py` 与 `.R` 脚本，合成 **`Original Reference Figure | Python 1:1 Engine | R ggplot2 1:1 Engine` 三联对比审计图（含提取色板色卡）**，并自动写入对应技能的 `spec/templates.json` 与全局 `catalog_v2.json`——入库后即可像内置模板一样随时调用！

**方式 A：命令行（CLI）一键分析与入库**
```sh
# 1) 仅分析新图的视觉特征与推荐色板（JSON 输出）
node packages/dsh-science-workbench/bin/science.mjs plottie analyze \
  --image ./my_favorite_figure.png

# 2) 自动分析 + Python/R 双引擎 1:1 复刻 + 注册加入模板库
node packages/dsh-science-workbench/bin/science.mjs plottie ingest \
  --image ./my_favorite_figure.png \
  --skill plot-volcano \
  --template-id volcano_my_cell_2026 \
  --name "Cell 2026 Custom Volcano Style" \
  --journal "Cell" --year 2026 --figure-panel "Fig 3b" \
  --input ./custom_deseq2_results.tsv

# 3) 入库后，直接使用新模板 ID 渲染任意新数据
node packages/dsh-science-workbench/bin/science.mjs plottie render \
  --skill plot-volcano \
  --template volcano_my_cell_2026 \
  --input ./another_cohort_deseq2.tsv \
  --engine r \
  --output-prefix ./output/new_cohort_volcano

# 4) 如需从模板库移除自定义入库模板
node packages/dsh-science-workbench/bin/science.mjs plottie remove \
  --skill plot-volcano \
  --template-id volcano_my_cell_2026
```

**方式 B：在 Node.js / ESM 中编程调用 (`analyzePlottieFigure` / `ingestPlottieFigure`)**
```js
import {
  analyzePlottieFigure,
  ingestPlottieFigure,
  renderPlottieTemplate,
  removePlottieTemplate,
} from 'dsh-science-workbench/plottie';

// 1. 分析新图色板、边框、网格与推荐模板
const analysis = analyzePlottieFigure({
  imagePath: './my_favorite_figure.png',
  skill: 'plot-volcano', // 可选，省略时自动推断图类
});
console.log('提取主色板:', analysis.palette_hex, '边框:', analysis.frame);

// 2. 自动 1:1 双引擎复刻并注册到 ds-science 模板库
const ingested = ingestPlottieFigure({
  imagePath: './my_favorite_figure.png',
  skill: 'plot-volcano',
  templateId: 'volcano_my_cell_2026',
  name: 'Cell 2026 Custom Volcano Style',
  dataPath: './custom_deseq2_results.tsv',
  sourceRef: 'Cell 2026 Fig 3b',
  overwrite: true,
});
console.log('三联对比审计图:', ingested.compare_preview);

// 3. 立即使用新入库的模板渲染数据
renderPlottieTemplate({
  skill: 'plot-volcano',
  template: 'volcano_my_cell_2026',
  inputPath: './custom_deseq2_results.tsv',
  outputPrefix: './output/rendered_with_new_style',
  engine: 'python',
});
```

**方式 C：在 Web Studio 门户可视化一键入库**
启动 `science-workbench plottie studio --port 8780` 后，在左侧面板顶部「**➕ 导入新图自动分析复刻入库**」卡片中填入图片路径、自定义模板 ID 与名称，点击「**🔍 仅分析视觉参数**」或「**✨ 一键复刻并加入模板库**」，即可实时生成并预览三联对比图。

---

## 资产与验证

封面 PNG 和完整生成提示词位于 [help-covers](../src/workspace/help-covers/prompts.json)，随根组合包及工作台包分发。样式位于 [help.css](../src/workspace/help.css)。静态资源通过现有 DSH 登录认证提供，不使用外部图片服务。

`npm run test:usage-help-browser` 在隔离的 DSH 0.2.0-rc.2 宿主中验证：常驻左侧入口、无对话浏览、收起/展开导航、键盘开关、英文默认、左上角语言切换与持久化、七张不同封面的认证和打包、中英文提示词与材料/工具、复制及手动复制、深色主题、窄屏、已有服务器标签和重复打开帮助。该测试使用离线协议夹具，并核对浏览帮助没有新增模型调用或更改研究记录。

本功能属于当前源码变更，历史 `dist/` 安装包保持原样；安装含此改动的源码包后可用。
