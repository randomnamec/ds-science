# 统一图形库与科学重算

在 Science 会话登记固定 JSON artifact，然后用 science_plot_register 指定语言和 type。完成首次明确重算后，成果卡“打开 Shiny 图形调参”或 science_plot_open 返回同源相对 URL `/science/plots/SESSION/`。首次 R UI 版本未决时，先在认证 Science 页面选择对应软件；打开编辑器不启动分析。

本机与服务器均使用浏览器正在访问的 DSH origin；不返回远端用户电脑无法连接的服务器 loopback URL。HTTP、静态资源和 WebSocket 经过原生认证代理；R 仅在服务器内部 loopback 可达且需要共享凭据。外部反向代理必须保留 WebSocket Upgrade 和宿主认证。此次实测为服务器运行 DSH、服务器 headless Chromium 同源路径；跨电脑 HTTPS/外网部署未验收。

图形库同时管理 R/Python 多图，支持搜索、缩略图、旧版预览、历史参数恢复、基础/进阶和参数搜索，参数分为外观/展示/分析/导出。历史参数恢复先进入待应用；不会直接替换不可变旧结果。固定物种、映射系统、基因集版本和算法约束作为元信息展示，换这些输入需登记新 artifact。

| type | 原生计算和关键定义 |
|---|---|
| bar | mean/median，SD/SE/95% CI/无误差条；组与分面 |
| line/scatter | 固定行列、分组、排序、log1p、抖动和分面 |
| box/violin | 两组 Welch/Wilcoxon；配对按输入顺序且两组长度相同；多组只画组汇总 |
| correlation | Pearson/Spearman 真实矩阵 |
| volcano | 预处理矩阵两组 Welch/配对 t，BH/Bonferroni；高亮阈值是展示而非统计过滤 |
| heatmap | 标准化、特征选择、Euclidean/correlation、average/complete/single 行列聚类 |
| pca | 中心化/缩放/方差过滤/特征/主成分；scores/loadings/解释方差；PC 轴只换图 |
| enrichment_dot/bar | 固定用户基因集、输入/背景、hypergeometric ORA、集合大小、多重检验 |
| gsea | 固定 preranked 列表、方向、maxabs/error 重复策略、加权 ES、基因标签置换、符号分开 NES/null、plus-one p 与校正 |
| umap/tsne | 固定矩阵→PCA→原生 uwot/Rtsne 或 umap-learn/sklearn；seed/邻居/距离/perplexity/iterations |
| cluster | 固定特征/标准化/PCA、kNN、Louvain resolution 与 UMAP；颜色重用 embedding |
| cell_proportion | 分组×细胞类别计数或归一化比例 |
| gene_expression | 固定基因表达 none/log1p；violin、均值/阳性数 dot、固定 embedding feature |
| km | 固定事件编码、分组、输入时间单位标签（不自动换算数值）、Kaplan–Meier、Greenwood plain CI |
| forest | 数值协变量 Cox PH、Breslow ties、HR/CI/p；reference 为数值协变量 +1 单位 |
| roc | 固定队列真实标签、正类和方向、ROC/AUC；提供队列验证范围，不自动训练/切分模型 |

R 原生使用 stats/ggplot2/survival/uwot/Rtsne/igraph；Python 原生使用 numpy/scipy/matplotlib/sklearn/umap/networkx。两者独立分析与重绘，不转写对方对象。UMAP/t-SNE/Louvain 可因实现差异不同；不承诺跨语言逐坐标相同。

STYLE/VIEW/EXPORT 使用固定科学结果并防抖重绘；ANALYSIS 只改变 pending 状态，明确点击“应用并重新计算”才提交原生 job。界面显示差异、失效节点、缓存和当前 run；一次一图一个任务，sequence 防迟到覆盖，取消保留最后成功版本。科学变化准确回退重跑整个 recipe；不会声称只重跑最小节点。图形专用进程不触碰用户接管的持久内核。

已声明控件覆盖率为 938/938 个 type-language-key；22 项固定元信息不计入可编辑分母。条件参数有说明：椭圆水平/线宽仅 ellipse=true 生效，box 点大小/seed 仅抖动启用生效，gene_expression palette 仅 feature 生效。详细默认、类型、范围、语义、库版本和证据见 PARAMETER_COVERAGE.csv。不是所有 ggplot2/matplotlib 的 `...` 100% 覆盖，也未逐个点击 938 个控件。

真实支持 PNG/PDF/SVG/TIFF，宽高 inch、DPI、背景和通用字体；非 PNG 另生成 PNG 预览。矢量格式不因 DPI 变成栅格。导出 JSON 包含 ParameterSchema、参数、实际执行代码、固定输入/结果、环境与 README；用 plot-replay 解包到不存在的空目录并执行。数值容差 rtol=1e-7/atol=1e-9 与图像字节比较分开记录。

```sh
node bin/science.mjs plot-replay reproduction.json /absolute/NEW_DIRECTORY --execute --python /absolute/original/python
node bin/science.mjs plot-replay reproduction-r.json /absolute/OTHER_NEW_DIRECTORY --execute --r /absolute/original/Rscript
```

成果上限 32 MiB，inline 图形输入 8 MiB，导出像素预算约 31 MiB；大数据不放进 PlotSpec 或模型上下文。只有旧 PNG/PDF 等而没有数据/代码时卡片明确科学可编辑参数为 0，不从像素推导科学参数。


参考图可通过上游 FigureRecipe/DataContract 链接本编辑器；新增 Reference/Compare/Interpretation/Data/Validation/Repair 页沿用原 native 控制面，详见 [参考图复现](FIGURE_RECONSTRUCTION.zh-CN.md)。不从图片创造科学可编辑参数；提供差异统计值及固定 embedding 的分支保留其原计算 NOT_RUN。
