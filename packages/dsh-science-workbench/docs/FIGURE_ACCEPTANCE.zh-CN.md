# Figure Intelligence 0.10.0-dev.5 验收

此表限定工程范围。科学配方自检查、真实计算、原生宿主协议、浏览器显示、视觉模型检验、独立科学审查与真实实验分别记账。最终机器证据位于仓库 `audit/figure-0.10.0-dev.5/`；安装包精确 hash/fileCount 使用包外发行清单，避免包内嵌入自身 hash 的循环。

| 范围 | 实际证据/命令 | 验收边界 |
|---|---|---|
| 修改前 Node 基线 | baseline.log；npm run test:workbench | 83 个旧回归用例 |
| 最终旧 Node 回归 | regression-release.log；npm run test:workbench | 83 用例，含原生 worker、schema、版本/权限/复核；MOCK provider 内容不是科学 PASS |
| Figure 合同 | figure-candidate-final.log；npm run test:figures | 闭合字段、不确定性、近似 lineage、stale sequence、20 类型映射、unsupported/exact method、repair limit、native backend、Science 卡片 |
| 既有原生 engines | engines-final/results.json；SCIENCE_PLOT_AUDIT=... npm run test:plot-engines | 20 类型×R/Python，固定结果/科学变化、ORA/PCA/KM/ROC 数值与四种文件签名；受控数据 |
| Figure 原生链 | native-final-candidate/report.json；npm run test:figure-native | 全 20×两语言 reference/recipe/contract/normalized input/PlotSpec/native code/revision/controls/STYLE/ANALYSIS/export，R/Python replay；最终状态用原生缓存数值和真实 render 另复核 40 条（final-state-native.json），明确标 cacheHit；固定 statistics/coordinates、失败、取消、实际 executor 漂移 |
| Shiny/浏览器 | browser/report.json；npm run test:figure-browser | 实际 Chromium/R Shiny/HTTP/WS，拥有的本地 auth harness，12 检查；不是视觉模型检查 |
| 原生 DSH 基线 | host/core-native/native-host.json、host/kdense-native/native-host.json | 真实隔离 DSH 0.2.0-rc.2，31 核心和 12 技能/标准 CSV 检查；provider 协议内容 MOCK |
| 新 DSH 工具 | host-figure/report.json；SCIENCE_WORKBENCH_TEST_LAYOUT=... node tests/workbench/figure-host.mjs | 真实 tool/skill/Store/workflow/job/版本门/原生 Python/导出/只读；官方 release 响应 MOCK，KEEP 为模拟认证用户事件 |
| Python helpers/controller | python-final.log；python3 -m unittest tests.workbench.nfcore_test tests.workbench.nfcore_docker_test tests.workbench.verify_install_test tests.workbench.native_host_test | 110 工程检查；发行包 hash 一项在打包后补验 |
| prompt/包装 | prompt-sync.log、包外 manifest | 当前统一 guidance 与 skill 发现；新候选及原始历史 hash 核验；不发布/生产部署 |

全类型名单：bar、line、scatter、box、violin、correlation、volcano、heatmap、pca、enrichment_dot、enrichment_bar、gsea、umap、tsne、cell_proportion、gene_expression、cluster、km、forest、roc。40 条类型/语言记录各自证明整条新 pipeline；总 PASS 计实际工程检查条数，不表示独立生物学实验次数。具体最终 PASS/FAIL/NOT_RUN 数量和完整改动清单见仓库包外 `docs/FIGURE_IMPLEMENTATION_REPORT.zh-CN.md` 与 audit 最终报告。

结构化黄金 fixture 来自实际 deterministic native execution，保存 source data、分析/样式参数、expected IR/contract/results/mapping 及图像。Composite 保留独立 panel 解释和布局；不存在冒充论文来源的“成功”截图。语义是已知 fixture 人工结构化输入，不是自动图像语义恢复的准确率验收。

## 重要 NOT_RUN / deferred

| 项目 | 结论 |
|---|---|
| 视觉模型同时看到 reference/output 并检验 | NOT_RUN；image bytes/browser 显示不替代它 |
| 真实收费模型科学独立复核及独立人类领域评审 | NOT_RUN；本任务新付费模型调用 0 |
| 任意真实论文/大型公开数据源完整端到端解析与科学复算 | NOT_RUN；exact/related 与缺失输入逻辑有工程覆盖 |
| 全自动 OCR/PDF crop/边界检测/曲线跟踪 | NOT_IMPLEMENTED；接受明确结构化解释、区域和选定像素 |
| 多 panel 合成导出及共享图例/复合轴实际验证 | DEFERRED；独立 PlotSpecs/顺序/比较已实现，整体结构保持 UNRESOLVED |
| additional geometry 实际 native 渲染 | DEFERRED；只有解释、数据契约和库推荐 |
| 外网 HTTPS/TLS/反向代理、其他 OS/物理浏览器 | NOT_RUN |
| 真实旧用户会话迁移、任意原生 Seurat/AnnData/DESeq2 方法等价 | NOT_RUN / DEFERRED；不放宽旧权限或宣称全流程支持 |
| 最新软件发布实况/任意环境升级 | 本次离线 native 采用实际 probe 和模拟 KEEP；MOCK 官方返回不算发布实况 PASS；没有共享环境/DSH 升级 |

中间失败保留日志：新 ROC 测试曾选择没有正类的列，后改为有效 scoreDirection；R fixed-statistics 分支的隐式 stdout 列表返回已修复并真实重跑；browser 测试改为等待具体新 revision，修复后的参数控件避免重复重新绑定；独立 host 初次离线依赖缓存/R 库不足和旧技能计数的配置问题已单独修正。候选验收仅以最终日志/报告为准，不把这些失败转换为成功，亦不覆盖既有历史审计。
