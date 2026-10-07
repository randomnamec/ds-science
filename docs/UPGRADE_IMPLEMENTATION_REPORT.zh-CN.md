# DS Science 0.10.0-dev.4 实施与交付报告

最终候选已实现实际执行器的软件版本门、20 类 R/Python 原生科学绘图及认证 R Shiny、单一 Science 入口与语义工作流、默认有界独立复核。样式编辑复用固定计算结果；科学参数保持待应用，显式应用后产生新的计算、图形、代码与参数版本，并使关联的当前复核失效。

38 个附件合同 ID 中，**34 个在逐项声明的工程范围内 PASS，4 个 NOT_RUN，0 个 FAIL**。本轮交付是本地可检查候选，不是全部科学场景或生产部署认证。真实模型复核未调用；原生 provider 调度内容使用明确标记的 MOCK，不能据此声明科学质量通过。

工作区：`/home/crafy/media/sdb/dsh/ds-science`。基线为 `09a0fc1a4525901f60323be60595b7c9708d4df0`，原版本 0.9.6。附件已完整读取；按用户授权实施其中的产品合同，未把附件中的内部 prompt 当作本次执行环境的上级指令。未创建提交、push、发布、升级 DSH、修改生产 profile、复制旧密钥或使用旧实验预算。

## 交付入口和安装包

| 内容 | 实际文件 |
|---|---|
| 产品安装包 | [dsh-science-workbench-0.10.0-dev.4.tgz](/home/crafy/media/sdb/dsh/ds-science/dist/dsh-science-workbench-0.10.0-dev.4.tgz) |
| 仓库根组合包 | [dsh-science-workbench-0.10.0-dev.4-root.tgz](/home/crafy/media/sdb/dsh/ds-science/dist/dsh-science-workbench-0.10.0-dev.4-root.tgz) |
| SHA-256 | [SHA256SUMS](/home/crafy/media/sdb/dsh/ds-science/dist/dsh-science-workbench-0.10.0-dev.4.SHA256SUMS) |
| 完整代码改动补丁，基于上述 commit | [source-changes.patch](/home/crafy/media/sdb/dsh/ds-science/dist/ds-science-0.10.0-dev.4-source-changes.patch) |
| 产品 2,010 个文件清单 | [package.json](/home/crafy/media/sdb/dsh/ds-science/audit/workbench-history/0.10.0-dev.4/package.json) |
| 根组合包 2,012 个文件清单 | [root-package.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.4/root-package.json) |
| 最终机器证据与交付路径 | [release-final.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/release-final.json) |

产品 SHA-256：`092c33d4282622c94b5f3cf2d4eceda01a3885ef5dc100c1b0e71443c54c8a77`。

根组合包 SHA-256：`7d56d4a453a6803b512cc74e8607f6d73238b273451e1939f94e8bdc6393006c`。

产品包 7,423,809 字节；根组合包 7,497,480 字节。根组合包内 2,010 个产品文件直接取自核验后的产品包，另外两个文件是根 README/package.json。每个安装包都不可覆盖；中间 dev.1/dev.2/dev.3 候选留在本机。dev.4 包含最终发现的版本缓存过期、稳定版 FTP 目录、R 版本段、只读 workflow、复核公共预算、取消和退出码边界修复。

旧 0.9.6 产品包 SHA-256 仍为 `314d04f8d4b2adcf0fc2c87a35785f0f9d2cbabb504fb79fe9105a5c586b1832`；旧产品/root 包均与基线 Git 字节一致。旧报告、原有科研状态和历史安装包未覆盖。任务审计目录沿用开始时的 `upgrade-0.10.0-dev.1` 名称，最终安装与清单证明的版本是 dev.4。

在已有配套环境、自己的 web profile 安装一个包即可；先在 dist 目录运行 `sha256sum -c dsh-science-workbench-0.10.0-dev.4.SHA256SUMS`，再执行：

```sh
dsh plugin --profile web add /home/crafy/media/sdb/dsh/ds-science/dist/dsh-science-workbench-0.10.0-dev.4.tgz
```

安装要求 Node ≥24、DSH 0.2.0-rc.2 及真实 webServer/connection；纯 CLI 不提供 Shiny 工作区。R/Python、科学库和模型不随包分发。先运行安装目录 `node bin/science.mjs doctor`，UI 环境需要 R/jsonlite/shiny/httpuv/curl；计算依赖按实际任务声明。不要绕过宿主的 peer 兼容检查。

## 源代码和内部 prompt

所有改动已写入本工作区；产品 tgz 包含运行源码、schemas、Shiny、两种 renderer、科学 recipes、文档与已有技能资源。代码补丁另外包含测试、仓库脚本和本报告，可在基线 checkout 上用 `git apply` 应用。原生宿主 API 对接采用官方 DSH 0.2.0-rc.2；没有虚构 tool、隐藏 preset 标志或追加新模型分类流程。

- [统一/绘图/独立复核内部 prompt](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/prompts/unified-workbench.mjs)：附件 8.1、8.2、8.3 对应的单一文本源，另含完成操作指导；root/product Science prompt 经同步检查。
- [科学证据约束](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/prompts/scientific-contract.mjs)：保留 V2 证据层、结论范围和 finding 验证约束。
- [软件门](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/version-check.mjs)：真实解释器/库/容器指纹、官方稳定查询、缓存有效期、可信用户选择和 dispatch 前复探；Python/R workers 实测环境。
- [绘图状态与执行](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/plots.mjs)：固定输入、参数、结果、运行和成果关联，旧版本保留；schemas 与参数声明位于同包 schemas 和 src/plot-parameters.mjs。
- [R Shiny](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/shiny/app.R)：真实 R 页面、分组/搜索/条件控件、缩略图库、显式应用、下载和待应用的历史恢复；Node 代理接入原生认证与 WebSocket，SQLite 仅 Node 写入。
- [Python renderer](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/renderers/python/recipe.py) / [R renderer](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/renderers/r/recipe.R)：直接使用各自的科学与图形库计算，未将 Python 图转换为 R 示意图。
- [语义 workflow](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/auto-workflow.mjs) / [自动复核](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/auto-review.mjs) / [公共复核预算](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/src/review-budget.mjs)：九种 taskType，简单问题直接执行；完整交付冻结后调度，自动和显式入口共用预算。旧只读权限不会因省略 workflowId 被扩权。

版本选择只能来自适用的真实用户操作：保留当前、使用已解析的新版本、指定版本。等待时不启动计算或安装；未知/查询失败不是 UP_TO_DATE。选用已有绝对解释器或 R library 后重新观测，不热更新共享环境。nf-core helpers 冻结 receipt、执行器、镜像和自身代码，resume 使用原锁定环境；Docker 引导构建还要求终端选择并拒绝覆盖既有 tag。本轮未构建或拉取新镜像。

## 图形、参数和计算范围

20 类 × R/Python 两种语言均有真实计算/绘图链路：bar、line、scatter、box、violin、correlation、volcano、heatmap、PCA、enrichment dot/bar、GSEA、UMAP、t-SNE、cell proportion、gene expression、cluster、KM、forest、ROC。使用受控的 24 样本 × 8 特征固定 JSON 输入，不宣称替代任意原始计数 GLM、Seurat/AnnData 工作流或复杂 Cox 公式。

参数表共 **960 行 type-language-key：938 可编辑、22 固定**；每种语言为 469 可编辑与 11 固定。这不是 938 个全局不同参数，也不是科学库所有参数。表中逐项声明库版本、控件、适用条件、STYLE/VIEW/ANALYSIS/EXPORT 语义、重算范围和证据。代表浏览器交互已测，没有逐个点击全部 938 行。

PCA 使用真实 SVD；ORA 使用超几何检验和固定背景；GSEA 是加权 preranked 基因标签置换加 plus-one p；UMAP/t-SNE、kNN/Louvain、KM、Cox Breslow 和 ROC 均返回实际结果。scientific 参数变化目前明确回退完整 recipe 重算，未实现最小依赖节点执行器。失败/取消保留最后成功版本，不擅自 reset 用户内核。

PNG/PDF/SVG/TIFF 均有真实文件签名验证；非 PNG 有 PNG 预览。导出带实际执行代码、固定输入/结果、schema、参数、环境和 README。R/Python 在新目录非交互复跑均达到 rtol=1e-7、atol=1e-9 数值等价；本次示例图片字节也相同，但跨字体/设备不据此保证图片字节恒定。

## 验收结果与证据

| 检查 | 结果 | 实际证据 |
|---|---|---|
| 修改前 Node 基线 | 57/57 PASS | [baseline.log](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/baseline.log) |
| 最终 Node 行为回归 | 83/83 PASS | [regression-final.log](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/regression-final.log) |
| Python helpers/安装 verifier/宿主 controller | 110/110 PASS：18+11+54+27 | [python-tests-complete.log](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/python-tests-complete.log) |
| Prompt 同步 | PASS | [prompt-sync.log](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/prompt-sync.log) |
| 实际原生核心 | 31/31 PASS | [native-host.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/native/core-native/native-host.json) |
| K-Dense 原生注册、162项按需加载及合成 CSV | 12/12 PASS | [native-host.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/native/kdense-native/native-host.json) |
| 产品包版本门/绘图/原生独立请求协议 | 13/13 PASS；模型内容 MOCK | [report.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/native-upgrade/report.json) |
| 根组合包同组原生升级检查 | 13/13 PASS | [report.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/root-native/report.json) |
| 实际 Chromium + Shiny HTTP/WS | 11/11 PASS，浏览器错误0 | [report.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/browser/report.json) |
| R/Python 原生图形与数值/格式案例 | 64/64 PASS | [results.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/engines/results.json) |
| 产品隔离安装 | 2,010 文件精确匹配，直接宿主入口验证 | [release-install.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/release-install.json) |
| 根组合包隔离安装 | 2,012 文件匹配，无额外嵌套产品文件 | [root-release-install.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/root-release-install.json) |
| 真实 Docker/Nextflow 微型流程与 resume | PASS；非 FASTQ/生物学分析 | [report.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/docker/report.json) |

64 条 engine 记录使用与最终 dev.4 包**完全相同 SHA-256** 的 Python renderer、R renderer 和参数合同，证明链写入 release-final.json；没有把修改过的实现冒充旧测试。40条默认图形加24条实际样式、重算、格式和数值案例；另核对两语言 Cox HR 差约4.8e-12。独立可核对基准含 ORA p=2/7、ROC AUC=0.75、KM S=0.75，以及 PCA/UMAP/GSEA 参数变化。

环境为 Linux x86_64、Node 24.13.0、官方 DSH 0.2.0-rc.2 tag commit `639ed015397290b3745d163aafe02ffee4aa3f84`、Cordis 4.0.4、Python 3.12.10、R 4.5.1、Playwright 1.57.0/Chromium1208。UPDATE/SPECIFY 还在系统 Python 3.10.12 与既有 3.12.10 间实际执行固定代码。Docker 使用原有 immutable image `sha256:01eafcd24ef54aa18abd764d86fd101a9303bc6723259fab892d5eb9e704c5a5`，内含 Python3.14.6、Java21.0.11、Nextflow26.04.6、nf-core4.1.0；未用宿主版本替代容器观测。

两个安装使用独立、无模型凭据的官方 DSH workbench profile，分别位于 `/home/crafy/media/sdb/dsh/runtime/science-upgrade-0.10.0-dev.1` 与 `/home/crafy/media/sdb/dsh/runtime/science-upgrade-root-0.10.0-dev.1`。真实服务启动、模块加载和测试后，两个专用宿主均已停止。安装完整性覆盖本包与已选择的直接入口，**没有证明全部传递依赖闭包**。

## 必需文档与可检查演示

| 附件交付项 | 实际文件 |
|---|---|
| 确认需求与合理默认 | [UPGRADE_REQUIREMENTS.zh-CN.md](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/UPGRADE_REQUIREMENTS.zh-CN.md) |
| 架构与实施顺序 | [IMPLEMENTATION_PLAN.zh-CN.md](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/IMPLEMENTATION_PLAN.zh-CN.md) |
| 版本来源、等待、兼容与复跑 | [SOFTWARE_VERSION_POLICY.zh-CN.md](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/SOFTWARE_VERSION_POLICY.zh-CN.md) |
| 图形编辑、本机/服务器与导出 | [PLOT_EDITOR.zh-CN.md](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/PLOT_EDITOR.zh-CN.md) |
| 单入口、旧 preset 与默认复核 | [UNIFIED_WORKFLOW.zh-CN.md](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/UNIFIED_WORKFLOW.zh-CN.md) |
| 960行参数覆盖 | [PARAMETER_COVERAGE.csv](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/PARAMETER_COVERAGE.csv) |
| 38 ID逐项结论、命令和证据 | [ACCEPTANCE_REPORT.zh-CN.md](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/ACCEPTANCE_REPORT.zh-CN.md) |
| 未支持和未测边界 | [KNOWN_LIMITATIONS.zh-CN.md](/home/crafy/media/sdb/dsh/ds-science/packages/dsh-science-workbench/docs/KNOWN_LIMITATIONS.zh-CN.md) |

版本门演示先留下等待状态且执行计数0，再由测试拥有的认证 UI 模拟 KEEP，最后真实原生 dispatch；记录见 native-upgrade/report.json。这是 SIMULATED_USER，不冒充真实用户决定。官方查询实况见 [official-live-check.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/native-upgrade/official-live-check.json)，Bioc config 返回403时标 UNKNOWN。

完整 R/Python 调参与重算导出分别是 [r-reproduction.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/native-upgrade/r-reproduction.json) 与 [python-reproduction.json](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/native-upgrade/python-reproduction.json)，复跑结果分别见同目录 r-replay.log/python-replay.log。浏览器画面见 [Shiny截图](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/browser/shiny.png) 与 [另一语言及历史恢复](/home/crafy/media/sdb/dsh/ds-science/audit/upgrade-0.10.0-dev.1/browser/shiny-second-language.png)。

完整 TARGET_DOSSIER 及25结论部分覆盖示例在 [auto-review.test.mjs](/home/crafy/media/sdb/dsh/ds-science/tests/workbench/auto-review.test.mjs)，实际 native 独立上下文、tool-less 请求和固定结果绑定在 native-upgrade/report.json。内容是 MOCK；只审12/25则明确 PARTIALLY_REVIEWED。自动与显式工具默认每任务最多2个交付版本、每会话4次尝试、134000保守预留 token、单次180秒；失败计预算，不自动修订或重试到 PASS。科学变化后的报告和结论需由作者依据新结果登记，当前交付约束阻止继续引用旧结果。

## 尚未实测的范围

- **V11**：任意 Bioconductor release 切换执行与 API/ABI 兼容；换解释器和 R 库观测的已测部分不能替代这一项。
- **P14**：跨电脑外网 HTTPS/TLS、真实反向代理和物理浏览器设备；本机同源服务器 HTTP/WS、认证、匿名/跨范围拒绝已测。部署路径使用 DSH 原生同源入口，不向用户暴露私有 R loopback 地址。
- **U04**：真实用户保存的旧 preset 会话迁移/续接。保留旧只读限制，提供专用 legacy profile 恢复方案，未自动改写用户历史。
- **R01**：真实已配置模型的科学独立复核。本轮未获得新的付费 live-test 授权，不索取旧密钥；新付费调用0。协议工程测试不能替代模型或独立人类科学验证。

新 Docker 基础镜像构建及兼容、大矩阵分块绘图、所有参数逐项浏览器操作、其他操作系统、独立人类评审也未验收。上述项目有代码与测试入口，不留伪代码，不宣称未测范围通过。此候选的适用范围和进一步验证条件以逐项验收及已知限制为准。
