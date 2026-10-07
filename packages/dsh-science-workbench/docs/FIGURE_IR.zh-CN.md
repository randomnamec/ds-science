# Figure IR 与控制面

新增 FigureManager 是上游编排层。没有第二绘图库、成果库、工作流引擎或科学内核。

```text
固定 Reference artifact/hash
  → 结构化 panel/来源/不确定性解释
  → 不可变 FigureRecipe
  → 不可变 DataContract（AVAILABLE/DERIVABLE/MISSING/AMBIGUOUS）
  → 确切来源及固定输入
  → normalized artifact
  → 当前 PlotManager.register / analysis-recipe / PlotSpec
  → 当前 VersionPolicy / native job / R 或 Python renderer
  → analysis-result / PlotRevision / code / figure
  → 分层 FigureValidation → 有界 FigureRepair
  → 当前认证 Shiny、workflow review、export / numerical replay
```

## Schemas 与身份

figure-reference / recipe / data-contract / validation / source-resolution / digitization schemas 是闭合的客户端输入合同，沿用 contracts.mjs 的验证器。服务端生成 hash、ID、sequence、readiness、backend、状态和检查结果，拒绝客户端未知字段。Recipe 内语义 descriptor 与参数 hint 均有 basis/confidence/evidenceIds/uncertainty；hint value 只有映射到原有声明参数且通过 validateParameters 后才可执行。任意代码字段、统计值覆盖 hook 不会进入 renderer。

Store 的 figure-reference、figure-recipe、figure-data-contract、figure-build、figure-source-attempt/resolution、figure-validation、figure-repair、figure-digitization 不可变；修改创建新记录和 JSON artifact。figure-state 是 sequence 管理的当前指针。重复 build 返回已登记的关联图；已开始重建后不能用重新 interpret/reset 重置修复次数。recipe 的 workflowId 连接现有语义工作流，scientific recompute 继续失效报告/复核。引用必须项目内且 Figure/Plot/session 对应；历史记录不作静默迁移。

normalized 输入保留 source input、recipe、contract 的 artifact 依赖。PlotSpec 增加服务端 figureId/referenceId/figureRecipeId/figureContractId/figurePanelId；run 和 revision 保存 exact recipe/contract，revision 同时冻结 provenance。导出向旧 `science-plot-reproduction/1` 增加字段，旧解析器可以忽略它们。当前 CLI 额外保留 figure provenance/audit JSON；数值重跑仍由原 native adapter 完成。完整 figure 记录读取不受 Science 首页最近记录预览上限截断。

## 工具表

| 工具 / schema | 用途 | 读写 | 执行副作用 |
|---|---|---|---|
| science_figure_reference_register / figure-reference | 固定来源/元信息/区域 | 写不可变 reference | 本地 Store/blob；不抓 URL、不看图 |
| science_figure_interpret / figure-recipe | panel/语义/不确定性/布局 | 写 recipe/state | 无模型或科研计算 |
| science_figure_context | 当前及历史关联上下文 | 读 | 无 |
| science_figure_data_contract / figure-data-contract | 检查输入和推导就绪度 | 写 contract/state | 读取固定 JSON/CSV/TSV，不科研计算 |
| science_figure_source_resolve / figure-source-resolution | 有界既有公开 connector 查询及 exact/related/unresolved 记录 | 读来源、写解析/search-log | 明确公开元数据请求；无大下载/额外模型 |
| science_figure_build | 映射/固定输入/关联现有 PlotSpec | 写 build/PlotSpec/recipe | 无 render/job；已有图只进入必要 pending |
| science_figure_validate / figure-validation | 实际固定版本、声明语义和数值检查 | 读 revision，写 validation | 本地比较；视觉模型 NOT_RUN |
| science_figure_repair | 绑定当前验证、次数和参数 | 写新 recipe/repair/pending | 不 dispatch；科学仍需 RECOMPUTE |
| science_figure_digitize / figure-digitization | 已选择像素点的标定和误差传播 | 写独立近似 artifact | 本地数值换算；不推导测量/患者 |
| 已有 science_plot_* | 原生执行、版本、参数、Shiny、导出 | 原合同 | 原软件/权限/环境/隔离门仍为执行权威 |

## 支持和验证范围

20 个 adapter 两语言保持既有科学合同；precomputed volcano 与 fixed UMAP/t-SNE 是固定输入分支，原科学算法 NOT_RUN。EXACT 使用明确支持的算法名称，并且不保证整个 Seurat/Scanpy 工作流等价。additional geometry（grouped/stacked bar、dot matrix、ridge、sankey/alluvial、chord/circos、genomic track、trajectory/pseudotime、cell communication、upset、venn、waterfall、oncoplot、manhattan、phylogenetic/dendrogram）可以登记解释、数据需求及候选库，统一保持 deferred，不能标重建成功。mechanism_illustration 路由 illustration workflow。

科学、结构和视觉没有加权总分。scientific PASS 需要 LIVE 实际完成 run、非近似数据、非视觉模式、明确实验单位/统计/归一化/方法/分组、科学参数非推断且明确声明、实际基准数值相符。它是声明配方和数值自检查，不是来源语义的独立鉴定。未匹配科学参数、缺失基准、MOCK/INFERRED/APPROXIMATE/NOT_RUN 按各自状态报告。视觉状态不由文字或像素字节建立；本实现不新增视觉模型调用通道。

整体组合、共享图例、source parser 的语义判断和独立领域评审是额外验收维度。详见 [已知限制](KNOWN_LIMITATIONS.zh-CN.md)。
