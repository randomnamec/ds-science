# Figure Intelligence 0.10.0-dev.5 实施报告

2026-10-07。基线是当前同步的 0.10.0-dev.4，修改前工作区干净；未按历史 Phase3B/0.9.6 重建。suffix 从 package/dist/history 最大 dev.4 推导为 dev.5。先读取附件列出的实际文件，包内没有 UPGRADE_IMPLEMENTATION_REPORT 时读取仓库根同名报告。Phase A 记录见 `audit/figure-0.10.0-dev.5/repository-audit.md`。实施与本地验收阶段没有 commit、push、发布、生产部署、DSH 升级或收费模型调用；后续 GitHub 提交按用户追加授权执行。

## 实现与架构

已复用：PlotManager、20 类 R/Python adapter、plot-spec / analysis-recipe / result / revision、STYLE/VIEW/ANALYSIS/EXPORT 参数、认证 Shiny HTTP/WS、VersionPolicy 和 dispatch 指纹、AutoWorkflow/AutoReview、Store/artifacts 与 replay。新 FigureManager 是上游层，不是第二绘图库、状态库或工作流引擎。

`Reference artifact/hash → 带来源与不确定性的 panel decomposition → immutable FigureRecipe → DataContract/确切 source resolution → normalized fixed input → 现有 PlotSpec/native renderer → immutable PlotRevision → 分层 validation → validation-linked repair → 现有 Shiny/editor/export/replay/review`。

新增 6 闭合 schemas、9 个显式工具、不可变 reference/recipe/contract/build/source/validation/repair/digitization 记录和 sequence 当前指针。来源解析只用原 connector/public-query/search-log，不默认大下载；exact/related/unresolved 不混淆，ID 全 token 匹配，source/data 依赖必须明确。数据就绪由实际固定输入计算，作者不能把缺失字段“推导”为就绪。不确定科学语义及低置信/未声明参数不能得科学 PASS。

多 panel 各自复用现有 PlotSpec，保留整体顺序、区域、layout/shared legend 和不支持 panel。AUTO 优先明确源生态/实现；明确 Rtsne/uwot 与 Python backend 等 EXACT 不相容时 defer；已有图保留原 native backend。volcano 增加 supplied differential statistics、UMAP/t-SNE 增加 fixed embedding；上游原检验/embedding 标 NOT_RUN，不把 Python 改写为假 R，也不影响其他 native 类型。

验证不接收客户端 PASS。科学仅为声明配方与真实数值自检查；生物学/独立科学复核另记 NOT_RUN。结构只检查已声明 panel/编码/比例，多 panel 整体组合 UNRESOLVED。视觉模型路径未执行，始终 NOT_RUN，字节比较只为 supplemental。3 次最大自动重建尝试，修复必须绑定当前 validation/revision/sequence，自动外观值与建议相符；科学修订仍需 explicit RECOMPUTE。近似取点保留 PNG/source hash、校准/像素/误差/置信；已知近似 lineage 无法重标测量。

Shiny 原 app 增加 Reference/Compare/Interpretation/Data/Validation/Repair，沿用 schema 控件、认证同源代理与私有控制通道；打开无计算，风格复用固定结果，科学 pending，history pending。export 仍 science-plot-reproduction/1，添加冻结 figureProvenance/current figureAudit、actual run/analysis recipe/result、不可截断的父记录/数据/验证/修复/workflow review 链；旧包格式与当前 numerical replay 保留。

## 文件与工具

完整新增/修改清单：[changed-files.md](../audit/figure-0.10.0-dev.5/changed-files.md)，机器版同目录 changed-files.json。主要新增 figures.mjs、figure-interpretation.mjs、figure-data.mjs、figure-validation.mjs、6 schemas、新 native skill、7 个 Figure 单元测试文件、原生/浏览器/DSH 与最终 state harness、69 个生成 fixture 文件和中文文档；主要修改 plots/tools/contracts/store/index、现有 Shiny/UI、workflow/prompts、两 renderer 的受限固定输入分支、CLI replay、候选 metadata、回归中的新版本/技能计数和可指定 audit 输出路径。

工具/schema 的 purpose/read-write/execution 副作用表完整见 [Figure IR](../packages/dsh-science-workbench/docs/FIGURE_IR.zh-CN.md)。9 工具为 reference_register、interpret、context、data_contract、source_resolve、build、validate、repair、digitize，前缀 science_figure_。build/repair 只登记或 pending，不直接 dispatch；科研计算仍走 science_plot_recompute/version/authorization。正常动态 skill 机制发现 science-figure-reconstruction，34 native +162 pinned K-Dense；统一 guidance 与 persona 同步。

## 支持矩阵

| 类别 | 原生 R | 原生 Python | IR/契约/参数/执行/版本/导出 | 验证边界 |
|---|---|---|---|---|
| bar | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| line | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| scatter | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| box | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| violin | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| correlation | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| volcano | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| heatmap | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| pca | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| enrichment_dot | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| enrichment_bar | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| gsea | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| umap | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| tsne | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| cell_proportion | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| gene_expression | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| cluster | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| km | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| forest | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |
| roc | PASS | PASS | 真实全 pipeline，STYLE/ANALYSIS 与 replay/export 兼容 | 已知 fixture 数值；视觉 NOT_RUN |

| Additional family | 实现状态 | 需要的数据与候选库 |
|---|---|---|
| grouped/stacked bar、dot matrix、ridge | INTERPRET_ONLY / DEFERRED | category/group/value 或 feature/category/value；ggplot2/matplotlib、ComplexHeatmap、ggridges/joypy |
| sankey/alluvial、chord/circos | INTERPRET_ONLY / DEFERRED | source/target/weight；circos 还需 assembly；ggalluvial/plotly/circlize |
| genomic track、Manhattan | INTERPRET_ONLY / DEFERRED | chromosome/coordinates/value 或 p、assembly；Gviz/pyGenomeTracks/qqman |
| trajectory/pseudotime、cell communication | INTERPRET_ONLY / DEFERRED | embedding/branch/pseudotime/root，或 source/target/ligand/receptor/score；monocle3/scvelo/CellChat/networkx |
| upset/venn、waterfall、oncoplot | INTERPRET_ONLY / DEFERRED | set membership、id/value、sample/gene/alteration；ComplexUpset/ggVennDiagram/GenVisR/maftools |
| phylogenetic/dendrogram | INTERPRET_ONLY / DEFERRED | Newick/tip IDs 或 linkage/labels；ggtree/Bio.Phylo/stats/scipy |
| multi-panel composite | 多个独立 native PlotSpecs + layout/compare | 整图/共享 legend 的 raster/export reconstruction 未实现，不标结构 PASS |
| mechanism illustration | 路由原 illustration/composer | 不合并至 data-driven reconstruction |

## 测试与证据

下列 PASS 是该命令限定的工程检查数，不是独立生物学实验或源论文复现次数；若多个命令检查同一行为，不视作独立科学证据。MOCK provider/官方 metadata 仅支持协议断言，不支持科学内容或最新发布结论。

| 命令 | PASS | FAIL | NOT_RUN/限制 | 证据（audit/figure-0.10.0-dev.5/） |
|---|---:|---:|---|---|
| 修改前 npm run test:workbench | 83 | 0 | 按旧 baseline | baseline.log |
| 最终 npm run test:workbench | 83 | 0 | provider 内容含 MOCK | regression-release.log |
| npm run test:figures | 19 | 0 | 元信息 unit fixtures 不冒充图像检验 | figure-candidate-final.log |
| SCIENCE_PLOT_AUDIT=... npm run test:plot-engines | 64 | 0 | R/Python LIVE；受控输入 | engines-final/results.json |
| npm run test:figure-native | 50 | 0 | 40 native 全 pipeline；R/Python replay、fixed statistics/coords、failure/cancel/真实 drift；release 查询 NOT_RUN /模拟 KEEP | native-final-candidate/report.json |
| node tests/workbench/figure-final-validation.mjs | 40 | 0 | 最终验证与真实 managed render；记录原 LIVE 数值缓存命中，不伪装新的统计计算 | final-state-native.json |
| npm run test:figure-browser | 12 | 0 | LIVE Chromium/Shiny/HTTP/WS，拥有的 auth harness；不是视觉模型 | browser/report.json |
| SCIENCE_WORKBENCH_TEST_LAYOUT=... node tests/workbench/native.mjs | 31 | 0 | 实际 DSH/workers；review 内容 MOCK | host/core-native/native-host.json |
| 同 layout node tests/workbench/kdense-native.mjs | 12 | 0 | 实际 skills 与标准 CSV；受控数据 | host/kdense-native/native-host.json |
| 同 layout node tests/workbench/figure-host.mjs | 7 | 0 | 实际新 tools/job/Python/export/只读；version metadata MOCK、选择模拟认证 user | host-figure/report.json |
| python3 -m unittest tests.workbench.nfcore_test tests.workbench.nfcore_docker_test tests.workbench.verify_install_test tests.workbench.native_host_test | 110 | 0 | 包 hash/controller 一项在打包后验证 | python-final.log |
| 原生已安装候选 native-upgrade.mjs | 13 | 0 | DSH actual jobs/versions/plots/replay；review 内容 MOCK | release-upgrade/report.json |
| 已安装候选 upgrade-browser.mjs | 11 | 0 | LIVE Chromium + native DSH 认证/Shiny/HTTP/WS/双语言/历史/导出；非视觉模型 | release-browser/report.json |
| npm run check:science-prompts；包扫描/历史核验/隔离安装 | 单独报告 | 0 | 本包/direct peers，不保证全依赖供应链 | prompt-sync.log、release-final.json |

真实 R 4.5.1/Python 3.12.10、Node 24.13.0 和 Chromium/Playwright 实况见各 run/environment/report。两 native renderer 的 hash、parameters 源和黄金 fixture manifest 单独冻结；40 类型/语言各有 actual code/results/revision/bundle 和 validation，新的代码在原 executor/环境锁下 numerical replay（图像字节单独报告）。独立新 DSH 0.2.0-rc.2 test profile 不复制旧凭据；测试库仅链接已存在的 R 库，宿主 peer 依赖在独立目录准备，没有修改共享科学环境或升级 DSH。

中间失败原日志保留，最终重新执行通过。具体发现：ROC 测试的 label 列选择造成无正类，改为合法方向变化；R fixed-statistics 路径曾在 render 中返回 list 污染 stdout，已修复且实际执行；Shiny 修复控件取消重复重绑定，browser 等待具体 new revision；新 profile 离线 peer metadata 和 R library 不足、旧技能/version 测试计数已修正。不会把失败/未运行或 MOCK 内容冒充 PASS。

## PASS/FAIL/NOT_RUN 交付矩阵与限制

| 范围 | 状态 | 原因 |
|---|---|---|
| 闭合合同/不确定性/近似真值/immutable hash/sequence/repair bounds | PASS | 服务端拒绝 server fields、missing→DERIVABLE、confidence/known non-LIVE 科学升级；17+安全/兼容 unit 覆盖 |
| 20×R/Python 接入现有系统、原生实际文件、STYLE/ANALYSIS、取消/失败/漂移、数值 replay | PASS | 真实受控 native 执行；缓存再验明确记录 |
| 认证 Shiny、比较/契约/验证/修复、参数/历史和原生 DSH tools | PASS | 本机浏览器/harness与实际 native host分别限定范围 |
| 本地软件门、workflow/review 保留、旧 scope、不覆盖历史包/证据 | PASS | 原回归、实际 version waiting、不可变旧文件 hash |
| 视觉模型同时看 reference/result | NOT_RUN | 没有可信已执行视觉 path；浏览器与 bytes 不替代 |
| 真实收费模型/独立人类领域科学评审 | NOT_RUN | 新付费调用 0；protocol MOCK 不转科学 PASS |
| 任意真实论文/大型数据源 end-to-end 科学复现 | NOT_RUN | anonymous source machinery/identity guards 已实现和工程测，未外推到任意研究 |
| 外网 HTTPS/TLS/反向代理、其他 OS/设备 | NOT_RUN | 仅本机同源与拥有的 headless browser |
| 真实旧用户 session 迁移 | NOT_RUN | 旧专家 allowlists/只读不扩权；本 bundle 不注册旧 preset |
| 最新 release 实况/任意 Bioconductor/native 环境升级兼容 | NOT_RUN | 实际 executor probe +有界 gates 已测，不安装/升级；版本 metadata MOCK/离线限定 |
| multi-panel 合成导出、共享 legend/复合轴，以及 additional geometry native render | DEFERRED | 保留解释/契约/layout/库候选，整体结构不能 PASS |
| 全自动 OCR/PDF crop/边界/曲线 digitizer、任意 raw Seurat/AnnData/DESeq2 | NOT_IMPLEMENTED / DEFERRED | 用结构化作者输入、明确 PNG 像素标定和已有 normalized native adapters |

源 ID 相符不是生物学队列已核实；SOURCE 标签及自检查不是独立语义认证。数值 baseline 可以证明声明配方等价，不能证明设计正确。近似 lineage 只覆盖声明依赖，不能识别外部有意完全剥离标签的数据。所有模块遵守现有 input/artifact 大小、权限、版本和 kernel 设计。详见 [用户指南](../packages/dsh-science-workbench/docs/FIGURE_RECONSTRUCTION.zh-CN.md)、[IR/tool table](../packages/dsh-science-workbench/docs/FIGURE_IR.zh-CN.md)、[限制](../packages/dsh-science-workbench/docs/KNOWN_LIMITATIONS.zh-CN.md)。

## 候选包

最终产品/根组合包 filename、SHA-256、fileCount 和独立安装证据由下方最终发行块及包外 manifest 给出；不把包内自身 hash 写回导致循环。历史 dev.1–4/0.9.x tarballs 与审计保持不变。

| 文件 | SHA-256 | 文件数 | 字节 |
|---|---|---:|---:|
| [dsh-science-workbench-0.10.0-dev.5.tgz](../dist/dsh-science-workbench-0.10.0-dev.5.tgz) | `76f6400544e9489086495ba15c95444dac9243cae210c60d760725f7c8e6c6b0` | 2093 | 8002119 |
| [dsh-science-workbench-0.10.0-dev.5-root.tgz](../dist/dsh-science-workbench-0.10.0-dev.5-root.tgz) | `ec6ead58fdb9369202f259a8e91b8b02bd73450668049824a5eae6c111ab28ef` | 2095 | 8074969 |

[SHA256SUMS](../dist/dsh-science-workbench-0.10.0-dev.5.SHA256SUMS)、[产品完整文件 manifest](../audit/workbench-history/0.10.0-dev.5/package.json)、[根 manifest](../audit/upgrade-0.10.0-dev.5/root-package.json)、[安装逐字节核验](../audit/figure-0.10.0-dev.5/installed-byte-verification.json) 与 [最终证据](../audit/figure-0.10.0-dev.5/release-final.json)。

产品 tgz 已安装到全新的隔离测试 profile，2,093 个文件和 selected direct peers 精确一致，无多余 payload 文件。根 tgz 的 2,095 members 均与 manifest/hash 一致；根 wrapper 未另启动第二宿主，不宣称第二次原生安装。105 个原有 immutable 包/历史清单文件逐 hash 保持不变。候选源码与产品 manifest 全部一致；真实模型调用/新付费费用 0。


最终共 452 个命令限定的检查执行 PASS，0 最终 FAIL；7 类重要 NOT_RUN、4 类 deferred 另列。数量含重复/协议断言，不是独立科学证据总数。全部隔离测试宿主已停止。本地验收完成时源码尚未 commit/push/发布；后续 GitHub 提交包含候选包、manifest 与精选验收证据，按用户追加授权执行。
