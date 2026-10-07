# 0.10.0-dev.4 逐项验收（2026-10-07）

38 个合同 ID：34 PASS（下表限定的工程范围），4 NOT_RUN；不宣称 38 项全范围通过。真正付费模型科学质量、Bioc release 切换、用户旧历史迁移与外网 HTTPS 服务器浏览器没有被模拟测试替代。状态以外部最终证据 `audit/upgrade-0.10.0-dev.1/release-final.json` 及各报告实况为准。

环境：Linux x86_64，Node 24.13.0，官方 DSH 0.2.0-rc.2（tag commit 639ed015397290b3745d163aafe02ffee4aa3f84）；R 4.5.1；原生科学 Python 3.12.10，解释器切换测试从系统 3.10.12；Chromium 1208 / Playwright 1.57.0；Docker 实际 immutable image `sha256:01eafcd24ef54aa18abd764d86fd101a9303bc6723259fab892d5eb9e704c5a5`。库版本见 CSV；不将它们写死为未来最新版。

证据层次：LIVE = 真正本地进程/浏览器/官方只读查询；MOCK = 控制 release 响应或独立 provider 内容；SIMULATED_USER = 测试拥有的认证浏览器/PTY 操作，不冒充真实人类使用记录；NOT_RUN = 未实测。工程成功、模型语义覆盖、图片视觉审查与实验验证分别报告。

以下证据路径默认相对仓库 `audit/upgrade-0.10.0-dev.1/`；*.json 为实际输出。CSV/同目录中文文件相对 docs。

| ID | 结果 | 已验证行为与限制 | 证据 |
|---|---|---|---|
| V01 | PASS | 未触发不扫描技能依赖、不调用 release 源；version-policy 懒检查断言 | regression-final.log |
| V02 | PASS | 实际 host 解释器/库 identity 与 LIVE 官方检查留存；不能把 UNKNOWN 当核验成功 | native-upgrade/official-live-check.json |
| V03 | PASS | 未选时没有 run/job；真实 native dispatch 等待门。新版官方响应为 MOCK，用户动作是模拟认证 UI | native-upgrade/report.json |
| V04 | PASS | KEEP 真实原生执行；UPDATE 从系统 Python 3.10.12 切到 3.12.10；SPECIFY 观测匹配并实际执行固定代码，旧环境配置保留 | regression-final.log; version-tests-final.log |
| V05 | PASS | 可信用户 exact 请求复用；tool/source 伪造拒绝；同范围选择不重复要求 | regression-final.log |
| V06 | PASS | R 包 hyphen 数值段、PEP 440 等价/非字典序/post/rc/dev、最新 requires_python 不兼容与候选分开；模拟官方边界，不宣称网络发布数据实测 | regression-final.log |
| V07 | PASS | 429/查询失败不 certifies latest，等待实际选择；LIVE Bioc config 403 如实 UNKNOWN | regression-final.log; native-upgrade/official-live-check.json |
| V08 | PASS | 真实 Docker 内 Python 3.14.6、nf-core/Java/Nextflow 与 image ID，不以 host 3.12 替代 | docker/report.json |
| V09 | PASS | 新增依赖/check 指纹漂移和 dispatch 复探；磁盘 executor/import/library 元信息绑定 | regression-final.log; native-upgrade/report.json |
| V10 | PASS | 真实 Nextflow resume cache hit；R/Python 图形在原锁定环境新目录重算数值等价，改变版本走新上下文 | docker/report.json; native-upgrade/r-replay.log; native-upgrade/python-replay.log |
| V11 | NOT_RUN | Python import→distribution、换解释器及 R .libPaths 真实观测通过；任意 Bioconductor release 切换兼容执行未测，官方 config 403。元数据规则不冒充执行验收 | regression-final.log; SOFTWARE_VERSION_POLICY.zh-CN.md |
| V12 | PASS | 主工具/用户代码/plot/Shiny/nf-core 受管理入口版本门，Docker 引导构建真实终端选择且既有 tag 不可覆盖；普通 bash、动态依赖和未登记远程程序边界公开 | regression-final.log; native-upgrade/report.json; docker/report.json |
| P01 | PASS | 真实 R ggplot2 与 Python matplotlib 原生计算/重绘；真实认证 Shiny 页面与 WS | engines/results.json; browser/report.json |
| P02 | PASS | 标题/PC 轴/配色/字号/宽度原生图像变化，固定结果复用；不新增完整模型复核 | engines/results.json; browser/report.json; native-upgrade/report.json |
| P03 | PASS | 编辑 scale 保持 PENDING_ANALYSIS，不 dispatch；历史分析参数恢复也保持待应用 | browser/report.json; native-upgrade/report.json |
| P04 | PASS | 应用 scale 真正重算，生成一致关联的结果/run/代码/图形/参数版本 | native-upgrade/report.json; native-upgrade/*-reproduction.json |
| P05 | PASS | 高亮是 VIEW；统计过滤为 ANALYSIS；PC 轴固定 scores、scale 产生新 variance | regression-final.log; engines/results.json |
| P06 | PASS | 真实 PCA SVD 基准、ORA p=2/7/背景变化、GSEA ES=1/方向变化；两种语言 | engines/results.json |
| P07 | PASS | UMAP 改配色复用固定 embedding，改 neighbors 真正重算；cluster 原生 kNN/Louvain；整体 recipe fallback 公开 | engines/results.json |
| P08 | PASS | KM 指定样例 S=0.75、ROC AUC=0.75；两语言 Cox HR/事件/n 数值核对 | engines/results.json |
| P09 | PASS | 20 类型×2 原生语言共40 默认图形，额外计算/导出案例；960行参数覆盖 CSV | engines/results.json; parameter-coverage.json |
| P10 | PASS | 所有声明项有显式控件和验证器；数值、范围、unknown、对照/PC/背景合法性。浏览器代表操作，未逐个点击938项 | regression-final.log; PARAMETER_COVERAGE.csv; browser/report.json |
| P11 | PASS | optimistic sequence、每图 busy、固定结果缓存键、旧版本保留，陈旧修改后端拒绝；不宣称已压力测试所有并发 | regression-final.log; native-upgrade/report.json |
| P12 | PASS | 真实内核接管/软中断/取消回归、专用绘图进程不 reset；刷新恢复和历史参数待应用，重启 Store 标记中断 | native/core-native/native-host.json; browser/report.json; regression-final.log |
| P13 | PASS | R/Python 多图 gallery、独立控件值、旧 PNG 科学参数0的原有成果卡 | browser/report.json; regression-final.log |
| P14 | NOT_RUN | 同源认证 HTTP/资源/WebSocket/预览/重算/下载、匿名拒绝和项目范围已实测；跨电脑外网 HTTPS/TLS 服务器浏览器未测 | browser/report.json; native-upgrade/report.json; native/core-native/native-host.json |
| P15 | PASS | 真实 PNG/PDF/SVG/TIFF 签名；空目录 R/Python 代码复跑与固定结果容差验证，图像字节另列 | engines/results.json; native-upgrade/*-replay.log |
| U01 | PASS | bundle 只注册 science；root/product prompt 同步测试；真实 native Science 具备计算/证据能力 | regression-final.log; native/kdense-native/native-host.json |
| U02 | PASS | QUICK_FACT/PLOT_EDIT 不要求全 review；route 只组织，不发分类模型请求 | regression-final.log |
| U03 | PASS | 九种 taskType/兼容枚举/能力阶段组合；METHOD_REVIEW workflow 与旧专家 allowlist 不扩权 | regression-final.log |
| U04 | NOT_RUN | 同 workflow 补充需求、保留输入/预算/只读和旧报告链有工程测试；专用 legacy profile 恢复方案已提供，真实用户保存历史续接未测 | regression-final.log; UNIFIED_WORKFLOW.zh-CN.md |
| R01 | NOT_RUN | 默认自动调度与去重、固定版本、原生独立 llm 协议通过；仅 MOCK provider，真实模型科学复核未调用 | native-upgrade/report.json; regression-final.log |
| R02 | PASS | 缺 provider/显式关闭/预算不足 NOT_RUN，失败不冒充 PASS；无重试到成功 | regression-final.log |
| R03 | PASS | 25结论包只审12，标 PARTIALLY_REVIEWED；METHOD 预览截断/二进制未视觉审查有明确覆盖 | regression-final.log |
| R04 | PASS | 旧 finding 修复独立验证链保留，新科学结果失效 current review，complete 必须包含新固定结果 | regression-final.log; native-upgrade/report.json |
| R05 | PASS | 固定 workflow/hash/mode/coverage 幂等；失败计预算、每任务2版本、每会话跨自动/显式入口累计调用和token预算、运行时限，换版本不无限调用 | regression-final.log; native-upgrade/report.json |
| C01 | PASS | 0.9.6 工程基线57与最终83回归、83 Python检查、31原生核心、12 K-Dense原生检查；证据V2限制保留 | baseline.log; regression-final.log; python-tests-final.log; native/core-native/native-host.json; native/kdense-native/native-host.json |
| C02 | PASS | root/product资源入包及同步、真实隔离 native快照安装可运行；最终不可变产品/root包和精确安装证明见最终交付证据，不覆盖旧包 | prompt-sync.log; native-install-final.log; release-final.json |

## 可复查命令和交付演示

```sh
npm run test:workbench
npm run check:science-prompts
npm run test:plot-engines
python3 -m unittest tests.workbench.nfcore_test tests.workbench.nfcore_docker_test tests.workbench.verify_install_test
# 使用自有隔离 layout，不使用生产 profile
SCIENCE_WORKBENCH_TEST_LAYOUT=/absolute/layout.json node tests/workbench/native.mjs
SCIENCE_WORKBENCH_TEST_LAYOUT=/absolute/layout.json node tests/workbench/kdense-native.mjs
SCIENCE_WORKBENCH_TEST_LAYOUT=/absolute/layout.json node tests/workbench/native-upgrade.mjs
node tests/workbench/upgrade-browser.mjs
python3 tests/workbench/docker-upgrade-smoke.py
```

受控图形 fixture 为 `examples/upgrade/plot-data.json`（24样本×8特征、非真实实验）；测试源码在仓库 tests/workbench。40个默认图形加24个实际重绘/重算/格式/数值基准案例，共64条 native engine记录。Cox两语言数值核对另是同一组结果断言，不额外计次数。

版本等待→模拟认证用户 KEEP→真实原生执行的完整示例在 native-upgrade/report.json。UPDATE/SPECIFY 用既有两个真实解释器执行小代码，在 version-policy.test.mjs 与最终回归日志；没有安装或热更新共享环境。Docker 示例是真实 Nextflow mount/hash 小流程和缓存 resume，未重跑历史 FASTQ/rnaseq。

R/Python 调参、科学重算、实际代码/输入/结果/环境导出和空目录复跑在 native-upgrade/{r,python}-reproduction.json 与 *-replay.log；浏览器缩略图、两语言切换、历史参数待应用和导出在 browser/report.json 与 shiny*.png。

完整报告的默认独立复核工程示例见 tests/workbench/auto-review.test.mjs：固定 TARGET_DOSSIER 报告和25结论部分覆盖；分析独立请求见 native-upgrade/report.json。它们均为 MOCK 独立内容/协议，不是 LIVE 科学评审，R01 保持 NOT_RUN。原报告 finalize 只做结构检查的限制有回归证明。

最终安装包 hash、完整文件列表、隔离安装目录、实际宿主结果在 release-final.json 和 workbench-history/0.10.0-dev.4/package.json。候选内报告避免嵌入自身 hash 导致循环；包外 manifest/SHA-256 是最终字节依据。旧0.9.6字节保留，未push/发布/生产升级。

