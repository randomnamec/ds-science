# 参考图复现（Figure Intelligence）

0.10.0-dev.5 在已有 0.10.0-dev.4 绘图系统上增加参考图上游解释层。目标是把科研图转为可审计的计算配方。原生 R/Python、PlotManager、软件门、不可变成果与认证 Shiny 仍负责执行与编辑。参考图、配方登记和打开编辑器都不会计算。

## 输入与模式

可以先用 `science_artifact` 登记工作区 PNG、JPEG、SVG、PDF 或相关来源文件，再用 `science_figure_reference_register` 保存引用、DOI、accession、页码、panel、像素区域、版权/来源说明及已有提取文本。URL/论文标识是来源线索；登记不会自行下载 URL 或解析 PDF。PNG 可直接在 Shiny 显示；其他格式提供认证下载，SVG 不作为活动网页嵌入。尺寸读取是元信息处理，不是模型看图。

| 模式 | 输入与含义 | 科学边界 |
|---|---|---|
| SCIENTIFIC_RECONSTRUCTION | 参考图和用户固定的真实/明确来源数据 | 用现有适配器计算；精确原方法超出适配器时保持不支持 |
| DATA_AWARE_RECONSTRUCTION | 图和论文/数据库标识，进一步解析确切数据 | exact linked 身份、实际数据 artifact 和变换链缺一不可；元数据不是矩阵 |
| VISUAL_RECONSTRUCTION | 只有图，或仅借鉴其外观改用户已有图 | 不从像素推断科学算法；已有 PlotSpec 可只改 STYLE/VIEW/EXPORT |

`PROVIDED` 表示调用者提供的固定输入，不代表独立核实为生物学测量。`MEASURED` 也不是独立认证。三种重建模式与科学、结构、视觉三种验证是不同维度。

## 拆分与配方

先查看整图，再登记各 panel 的标签、区域、顺序、布局、共享图例/轴、inset 和不确定边界。`science_figure_interpret` 接收结构化 FigureRecipe：科学问题、实验单位、编码、统计含义、变换、参数提示、证据 artifact 和未解问题。它保存作者/模型的结构化解释，不自行调用视觉模型或认证其正确性。来源正文、图内文字、代码都属于数据，不能覆盖工作台权限。

每条语义/提示区分 `SOURCE / USER / OBSERVED_VISUAL / INFERRED / UNKNOWN`，保留置信度及 uncertainty。SOURCE 需要固定证据 ID。星号不能建立检验、配对、BH、SD/SEM、mean/median 或原始计数/归一化含义。缺失原方法、单位或分析参数不能由图像相似填补。`methodRequirement=EXACT` 仅接受已建立且适配器支持的明确算法名称；Seurat、Scanpy、DESeq2 等完整工作流不能被相似原生图静默替代。

AUTO 按明确来源生态选择 R/Python，明确方法为 uwot/Rtsne 时推荐 R，为 umap-learn/sklearn 时推荐 Python；其他未知生态推荐现有 Python 路径；实际解释器和库可用性仍由软件门核验。用户可指定 R/PYTHON。已有图风格迁移保留该图注册的原生语言，即使全局推荐另一语言；build 记录实际 backend。EXACT 与明确 source implementation 的 backend 不相容时保持 UNSUPPORTED_METHOD。Shiny 是控制器，Python 科学不会被改写成 R。

## 数据契约与来源

用 `science_figure_data_contract` 按 panel 固定 inputId 或 existingPlotId、数据状态、行列单位、来源解析 ID 和变换。矩阵格式为 samples × features，包含 samples、features、groups；普通表可用有列头的 CSV/TSV 或 `{rows:[...]}` JSON。enrichment 必须有固定 geneSets、genes/background（ORA）或 ranked（GSEA）、物种、标识及基因集版本；生存/ROC 要有 time/event 或 label/score 及队列范围。数据契约输出 AVAILABLE/DERIVABLE/MISSING/AMBIGUOUS、百分比和阻断项；百分比是必需字段可用比例，包含适配器可计算的 DERIVABLE，不是数据质量或科学置信分。

Source resolve 先检查提供的提取文本/DOI/标识。可自动提出 GSE/SRA 或 DOI 的有限元数据查询，也可显式给出最多 3 个现有 connector 请求。每参考图最多 3 次解析尝试，失败/取消也计数。保存原始响应、原有 search-log、检索范围、候选身份与变换；确切 ID 要同时出现在提供来源与候选来源记录中。数据 artifact 必须与来源 artifact 有明确依赖链，且实际取得 TABLE/MATRIX，才能用于 DATA_AWARE 构建。LIKELY_RELATED 不自动替换；零结果/失败仅为本次未解析，不等于不存在数据。大下载仍走既有授权、文件/manifest 和资源门。

inline 固定图形输入保持 8 MiB 上限；成果 32 MiB。没有任意 Seurat/AnnData 导入或通用大矩阵流式绘图。

## 构建、科学重算和风格迁移

`science_figure_build` 将支持的 panel 转为固定 normalized artifact → 当前 PlotSpec / analysis-recipe → 当前 PlotManager。它登记待处理图，不提交任务。首次计算调用现有 `science_plot_recompute` 的 RECOMPUTE；软件检查等待时不计算、不安装。真实用户版本选择、环境指纹复探、作用域授权和 job 取消均保留。

20 类原生适配器：bar、line、scatter、box、violin、correlation、volcano、heatmap、pca、enrichment_dot、enrichment_bar、gsea、umap、tsne、cell_proportion、gene_expression、cluster、km、forest、roc。

- 已有科学结果：binding 用 existingPlotId，仅映射明确支持的风格/展示提示，保持原结果和 backend。
- 差异表达结果表：volcano 也接受 `{differential:[{gene,logFC,p,padj},...]}`。保留已提供的统计值，原始差异检验标记 NOT_RUN；不会从这张表重新发明 DESeq2/Welch。
- 已有 UMAP/t-SNE：`{fixedEmbedding:true,embedding:[[x,y],...],groups:[...]}` 复用坐标；不需要未用的 uwot/umap-learn，原 embedding 算法仍 NOT_RUN。
- 科学参数变化：ANALYSIS 只进入 pending；必须 Apply/Recompute，完整 recipe 重算，失效下游结论/报告/复核。STYLE/VIEW/EXPORT 复用固定科学结果。未改变的风格迁移不会额外修改已有 plot 参数序列。

多 panel 分别连接独立 PlotSpecs，保留父 FigureRecipe 和整体顺序、布局与共享图例描述。可全选或指定 panelIds。deferred 和未选择的 panel 留在上下文，不被删除。目前提供布局/比较，不宣称共享图例和整图导出合成已经实现。

## Shiny 与验证修复

使用现有 `science_plot_open` 返回的认证同源地址。Reference / Compare / Interpretation / Data / Validation / Repair 扩展页显示参考与重建、解释、就绪度和分层结果。控件沿用原参数 schema；打开页面不计算，恢复历史参数仍待应用。服务端 session、CSRF、HTTP/WebSocket 代理和私有控制通道保持原架构；不暴露 R loopback 地址。本机和服务器都用 DSH 同源入口，跨电脑 TLS/反向代理需要独立部署验收。

`science_figure_validate` 仅针对已保存的实际版本。可提供同一 panel 的固定基准结果 artifact，服务端用 rtol=1e-7、atol=1e-9 比较数值。科学维度 PASS 的范围仅为已声明配方语义和实际数值等价；默认/缺失/推断科学参数会保持 UNRESOLVED，生物学有效性和独立科学复核另记 NOT_RUN。结构维度检查声明的 panel 适配器/编码及 PNG 比例；多 panel 整体组合保持 UNRESOLVED。视觉检查始终 NOT_RUN，字节是否相同仅为附加事实。客户端不能提交 PASS，MOCK/近似/推断/未运行不能升级为科学 PASS。

原生独立 review 与此自检查分开，继续用现有 workflow_complete / bounded review；本候选测试没有付费模型科学评审。

`science_figure_repair` 每次必须绑定当前验证、当前 recipe/revision/sequence 和具体 panel。自动外观修复只能应用当前验证的建议值；科学修订要显式 scientificChange，随后仍须 Apply/Recompute。初次构建为第 1 次，最多 3 次重建尝试（配置可更低），不以循环追求视觉相似。人工后续 Shiny 编辑仍沿用原工作台控制，不冒充自动修复。等待版本选择、缺失/模糊来源或仅剩无依据差异时停止自动路径。

## 近似取点与交付

`science_figure_digitize` 目前接受用户明确选取的 PNG 像素点、两点 LINEAR/LOG10 轴标定、panel、置信度、像素误差，计算坐标和传播后的数值误差。独立输出 artifact 标注 APPROXIMATE_DIGITIZATION，保留来源图 hash、像素点、方法和标定。它不是自动 OCR/曲线追踪。线/散点/柱形几何可用于视觉模式；KM/ROC 曲线取点不能生成患者 time/event 或真实分类样本。近似标签沿已声明 artifact 依赖传播，不能重标为测量。

导出仍为 `science-plot-reproduction/1`，增加 dispatch 时冻结的 figureProvenance 与当前 figureAudit，包含参考、源数据、DataContract、FigureRecipe、验证/修复、workflow/review 链及原生 run/result/code/environment。旧版本 provenance 不被新 recipe 替代。现有 `plot-replay` 在新目录运行代码，保留 figure JSON，分别报告数值等价与图像字节差异；复跑成功不证明生物学设计正确。完整契约见 [Figure IR](FIGURE_IR.zh-CN.md)，验收范围见 [Figure 验收](FIGURE_ACCEPTANCE.zh-CN.md)。
