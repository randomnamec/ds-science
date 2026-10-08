# 独立科学证据审查：0.10.0-dev.6 初审

结论：**REQUEST_CHANGES**。受控 PCA、少量统计基准与本地复现有真实数值证据；复现包仍缺少可离线核验的计算链快照，并有一个已存在的 R 缩放语义问题。本结论针对初始候选 `0.10.0-dev.6`，不代表后续工作区修复或新候选的复核。

这是独立 AI 上下文审查。审查者与实现者上下文分离，独立读取源码和工件、重新计算数值，并未接受实现者的 PASS 标签作为科学证明；不是人类领域专家、实验设计委员会或实验认证。未声明生物学、临床或全部科学结论通过。

## 固定范围与执行边界

- 仓库起点/HEAD：`65d40823d697e32f50caf2e98327a0cf962d95a4`，分支 `codex/remote-compute-dev.6`，初始候选 `0.10.0-dev.6`。
- 依据：用户附件 `DS_Science_Remote_Compute_Implementation_Prompt.md` 的分析/绘图分离、证据与复现、长期作业监控、科学审查状态要求。
- 检查对象：原生 Python/R adapter 的 analysisOnly/fixedResults，PlotManager/ComputeService，`engines/results.json`、`managed-plots-final/report.json`、两份 reproduction bundle、候选 Python/R examples。
- 仅重跑既有小型模拟数据：24×8 cohort 与 3×2 PCA 基准；独立读取已归档的 ROC/KM 基准。没有扫描科研数据、上传源码、调用 provider、真实远端或账户算力，没有修改产品源码、版本、包或 push。
- 原始候选证据保留。实现者获知发现后正在准备新候选；初审问题不因尚未复核的修改自动关闭。

## 有证据的发现

### SCI-01 — P2：复现包丢失计算链的可核验快照

初审位置：`packages/dsh-science-workbench/src/plots.mjs:81-85`，相关普通运行导出 `src/index.mjs:119-125`。`src/compute/service.mjs:237,255,258` 只把 computeJobIds 连接到 run/result。

两份实际 `managed-plots-final/{python,r}-reproduction.json` 各有四个可验证 blob，包含输入、结果、图、代码；run 仅保留 computeJobIds，不内嵌 compute-job、compute-plan、真实退出/终止、资源、执行版本、日志、监控摘要或远端引用。结果工件 source 变为 workspace 路径，而不是生成它的 managed-compute source。离开原 Store 后，ID 不能证明对应作业确实完成、输入/固定结果被什么规范消费，或资源与监控范围是什么。

影响：这些包能重跑小型 PCA，但不足以履行本轮“保存后端/执行版本/资源/日志/真实退出/结果来源，明确远端输入依赖”的复现交付；也不能独立核验缓存/重绘的分析来源。`managed-plots-final/report.json` 另有每语言五个 job 但仅两个首轮 spec，不能填补完整链的遗漏。

建议：在既有复现格式中导出归属核验后的 compute-job/plan 快照、代码与输入哈希、结果来源链、有限日志、真实退出/终止、backend/version/resources/monitoring，以及远端 artifact 的存在性与继续访问要求。包括 style/cache 的原始 analysis run，避免只导出当前 render run；不要导出 permit/key/凭证。增加对真实导出包的链覆盖检查。

### SCI-02 — P2：R “单位方差缩放”在未中心化时使用 RMS

初审位置：`renderers/r/recipe.R:8-14`，尤其第 11 行；参数声明 `src/plot-parameters.mjs:17,24`；Python 对照 `renderers/python/recipe.py:20-31`。

合法 `center=false, scale=true` 在 R 中使用 `scale(x,center=FALSE,scale=TRUE)`，分母为 `sqrt(sum(x²)/(n-1))`；Python 分母为 sample SD。界面声明“单位方差缩放”，R 该分支不满足此声明。此问题**在起点 commit 已存在**，不是本轮 analysisOnly 增量引入的新回归，但新受管分析继续暴露该语义。

独立重跑同一 24×8 模拟输入：Python PC1 fraction 为 `0.9684579992385153`，R 为 `0.9681516649135589`；完整方差分量最大差 `0.0024049529815458985`。R 相对单位方差参考的 score 投影最大误差 `8.943666224769688`；对默认已中心化数据则不存在该问题。分母语义依据 [R 官方 scale 文档](https://stat.ethz.ch/R-manual/R-devel/library/base/html/scale.html)。

影响：相同界面参数在不同引擎下代表不同预处理方法，影响 PCA、随后 embedding/cluster 的输入；默认 PCA 的正确结果不能外推到所有参数组合。

建议：独立执行 center 和除 sample SD，或明确限制/重新命名该组合。用非零均值数据验证所有 center/scale 组合的预处理与 Gram 不变量；修复后需新候选证据，不能覆盖旧 dev.6 工件。

### SCI-03 — P3：候选 R 代表例写死均值，只证明执行/工件链

初审位置：`examples/remote-compute/local-demo.mjs:21`。候选 R evidence 的登记代码是 `writeLines('{"synthetic_mean":2.5,"seed":42}',"result.json")`；Python 代码实际计算 `sum([1,2,3,4])/4`。

两例 code_hash 和 result.json 工件哈希均与 evidence 一致，真实退出 0、termination_confirmed=true、collection_status=VERIFIED。因此 R 例确实执行并归档了所声明字符串；它不验证 R 能正确计算均值、输入变化能改变结果，或 seed 参与任何随机过程。`seed=42` 在两例中只是元数据。文档保持 scientific_review=NOT_RUN，没有伪造 SCIENTIFIC_PASS。

影响：作为执行 smoke 证据成立；作为“真实 R 科学分析”的单独代表例不足。不能据此推翻另有真实计算和数值验证的 managed PCA。

建议：用实际 `mean(c(1,2,3,4))` 或更有意义的小型模拟分析，并保留输入/代码/独立预期数值；明确 deterministic 例无需随机种子。

## 独立核验通过的有限证据

1. **输出真实性基础检查**：引擎 inventory 的 64 项结果均存在、可解析；64 个 figure 的 PNG/PDF/SVG/TIFF 签名合法，记录了独立 SHA-256 与大小。这只证明真实输出工件，不能把 64 项都计成独立统计方法通过。
2. **bundle 哈希**：两份 managed bundle 的八个 blob 全部匹配声明 SHA-256 和字节数；代码 blob 与初审 native adapter 一致。候选 Python/R 两例的实际 result.json 与登记代码的哈希也匹配。
3. **PCA 独立数值验证**：对 Python/R 默认 centered+scaled、centered+unscaled、3×2 benchmark，以及两份 managed 最终 bundle，共八项，独立计算 `XᵀX` 特征分解、方差分量、`scores=X·loadings`、载荷正交性和特征残差。最大方差误差 `1.1796119636642288e-16`，最大投影误差 `4.884981308350689e-15`；全部低于审查阈值 `1e-8`。24×8 默认 PC1 fraction `0.6539973660424772`；去缩放后为 `0.7746620596620519`，证明该 ANALYSIS 改动确实改变了结果。3×2 共线基准 PC1 fraction 为 1。
4. **analysisOnly 原生重跑**：直接执行 bundle 捕获的 Python/R adapter，只读取该模拟 cohort；两者退出 0，不产生 figure，结果与原 bundle 在语义和字节哈希上完全一致。
5. **现有 CLI 实际复跑**：两份 bundle 在新目录运行 plot-replay，均返回 PASS_NUMERICAL_EQUIVALENCE，图像字节亦一致，scientificValidation 仍为 NOT_IMPLIED。只验证本机小型 PCA 在现有观测环境的复跑，不证明完整环境重建或远端复跑。
6. **少量独立统计基准**：ROC 用正负样本逐对比较，AUC=0.75，与两引擎一致；Kaplan–Meier 手算事件/风险集乘积得到 `[1,0.75,0.375,0]`，与两引擎一致。CI、Cox/GSEA/ORA/UMAP/聚类等完整方法没有逐项独立验证。
7. **分析与渲染分离**：源码路径 `ComputeService.executePlot:227-258` 先发 analysisOnly 作业，再把固定结果放入签名 wire 的 fixed_files，发 bounded render 作业；STYLE/VIEW/EXPORT 路径复用 previous/cached 结果。原生 pca-style 结果与原分析语义完全相同；managed 记录每语言 first=2 jobs、style=1、recompute=2。
8. **完成与科学结论分离**：managed 的十个 job 均记录退出 0、停止确认和 VERIFIED collection；scientific_review 始终 NOT_RUN。源码 collect 在退出/停止/输出集合/字节/哈希未通过时拒绝收集。初审没有发现其把退出 0 自动升级为科学通过。

PCA 证据支持的结论：指定模拟数据、指定 native 代码、指定观测环境与所测 centered 参数下，PCA 数值符合声明的 SVD 方法；style 固定结果复用、分析变化、短任务监控和本机复跑有证据。它不支持“所有科学方法/全部参数/真实远端/长时间连续健康/生物学结论已通过”。

## 已知限制和 NOT_RUN（不混入缺陷计数）

- 真实 SSH、Slurm、个人 Colab/账户资源、远端传输、远端重启与长期实运行：NOT_RUN。官方动态工具 MOCK 或本地受控作业不能替代 LIVE_REMOTE。
- 本轮独立审查不重跑安全隔离、CPU/OOM、权限与取消压力测试；那些工程证据由安全/代码审查单独定级。这里仅检查与科学证据状态相关的实际记录。
- 监控 heartbeat 明确 scientific_progress=NOT_OBSERVED；资源/进程活动不是科学阶段进度。短 PCA 的 unbounded plan 只证明无 DS Science 分析墙钟字段，不能证明持续数小时/数天运行的健康。
- 环境证据包含解释器、顶层包版本/文件摘要/路径和 fingerprint；不是可移植的完整 transitive/native dependency lock。CLI replay 原有 120 秒限制没有用于长分析验收。
- 生物实验设计、样本独立性、批次/协变量、模型适用性、因果解释、真实数据质量、临床价值以及人类领域认证均 NOT_RUN。
- PCA 无随机步骤，seed=null 合理；其他随机 recipe 的 revision/run 参数与 ANALYSIS cache key 保存 seed，但本审查未完整验证所有随机算法跨语言或跨版本的一致性。

## 审查工件

- `scientific-review.json`：机器可读初审结论/发现/边界。
- `scientific-verification-results.json`：64 项独立文件摘要、bundle/code 哈希、八项 PCA 数值、ROC/KM基准、四次 analysisOnly 重跑证据。
- `verify-scientific-evidence.py`：独立验证逻辑，避免复用 adapter 的 SVD 作为预期值。
- `python-cli-replay/replay-report.json`、`r-cli-replay/replay-report.json`：实际复跑结果。
- `python-analysis-only-rerun/`、`r-analysis-only-rerun/`：捕获代码/模拟输入/请求/真实结果；uncentered 子目录保留 SCI-02 反例。

初审可确认 P0=0、P1=0、P2=2、P3=1；这不等于无未知问题。关闭 SCI-01/SCI-02 必须在新候选、固定源码与真实新工件上独立复核。独立数值通过可单独引用，整体初审仍为 REQUEST_CHANGES。
