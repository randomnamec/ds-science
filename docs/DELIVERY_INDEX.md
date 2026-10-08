# 独立复核候选 0.10.0-dev.8（2026-10-08）

- [GitHub PR与提交记录](REMOTE_COMPUTE_GITHUB_DELIVERY.zh-CN.md)
- [独立复核、修复与交付](REMOTE_COMPUTE_AUDITED.zh-CN.md) · [实际实现映射（dev.6 历史）](REMOTE_COMPUTE_IMPLEMENTATION.zh-CN.md)
- [产品候选](../dist/dsh-science-workbench-0.10.0-dev.8.tgz) · [根组合候选](../dist/dsh-science-workbench-0.10.0-dev.8-root.tgz) · [摘要](../dist/dsh-science-workbench-0.10.0-dev.8.SHA256SUMS)
- [最终工程结果](../audit/remote-compute-0.10.0-dev.8/final-results.json) · [独立安全复核](../audit/remote-compute-independent-20261008/security-dev8-review.md) · [独立科学复核](../audit/remote-compute-independent-20261008/scientific-dev8-review.md)

按照用户后续指令，完成独立 AI 上下文审计、必要修复与新候选构建后提交 GitHub。真实远端与独立人类认证仍为 NOT_RUN；没有 GitHub Release、部署或历史安装包覆盖。下文 dev.6 是首次本地交付时的记录，其无 push/独立审查 NOT_RUN 不代表本轮最终状态。

# 远程算力候选 0.10.0-dev.6（2026-10-08）

- [本轮实际修改与验收](REMOTE_COMPUTE_IMPLEMENTATION.zh-CN.md) · [权限/工具合同/能力矩阵](../packages/dsh-science-workbench/docs/REMOTE_COMPUTE.zh-CN.md)
- [产品候选](../dist/dsh-science-workbench-0.10.0-dev.6.tgz) · [根组合候选](../dist/dsh-science-workbench-0.10.0-dev.6-root.tgz) · [SHA-256](../dist/dsh-science-workbench-0.10.0-dev.6.SHA256SUMS)
- [最终测试证据](../audit/remote-compute-0.10.0-dev.6/final-results.json) · [代码与权限审查](../audit/remote-compute-0.10.0-dev.6/REVIEW.zh-CN.md) · [候选原生宿主](../audit/remote-compute-0.10.0-dev.6/native-host/candidate-compute-report.json)

Node 126/126、Python 116/116，64 条真实 R/Python renderer 检查与两语言受管绘图通过。产品候选隔离安装 2,113 文件核验、root 解压 2,115 文件核验，候选原生权限/监控/收集与代表例通过。真实 SSH/Slurm/Colab 为 NOT_RUN；Colab 实际执行与受管 Nextflow 尚未完成，缺失硬能力在代码中拒绝。旧跨作业变量不再保留。整个宿主不可绕过与独立科学审查 NOT_RUN；测试宿主已停止。本轮无 push、发布、生产 profile 修改或历史安装包覆盖。

下面保留历史交付记录，不能作为本轮重跑证据。

# 本地升级候选 0.10.0-dev.4（2026-10-07）

- [实施报告和完整路径](UPGRADE_IMPLEMENTATION_REPORT.zh-CN.md)
- [逐项验收](../packages/dsh-science-workbench/docs/ACCEPTANCE_REPORT.zh-CN.md) · [已知限制](../packages/dsh-science-workbench/docs/KNOWN_LIMITATIONS.zh-CN.md)
- [产品安装包](../dist/dsh-science-workbench-0.10.0-dev.4.tgz) · [仓库根组合包](../dist/dsh-science-workbench-0.10.0-dev.4-root.tgz) · [SHA-256](../dist/dsh-science-workbench-0.10.0-dev.4.SHA256SUMS)
- [最终机器证据](../audit/upgrade-0.10.0-dev.1/release-final.json) · [内部 prompt](../packages/dsh-science-workbench/src/prompts/unified-workbench.mjs) · [参数覆盖 CSV](../packages/dsh-science-workbench/docs/PARAMETER_COVERAGE.csv)

最终验收为 34 个合同 ID 在明确的工程范围内 PASS、4 个 NOT_RUN。83 项 Node、110 项 Python、31 项原生核心、12 项 K-Dense、两种安装包各 13 项升级检查、11 项 Shiny 浏览器检查通过；64 条真实 R/Python 图形记录的 renderer 字节与最终包完全相同。生产 profile 未修改，升级实施阶段未 push/发布；测试专用宿主已停止。审计目录沿用任务开始时的 dev.1 名称，最终包版本与 hash 以 release-final.json 为准。用户后续授权的仓库同步见 [GitHub 交付记录](UPGRADE_GITHUB_DELIVERY.zh-CN.md)。

下面保留历史交付记录；旧日期和版本的验收不作为本轮重跑证据。

# 当前交付入口（2026-10-02）

## 当前服务器候选：Science Workbench 0.9.4

新增 162 项固定 commit 的 K-Dense 科研技能，与原有 33 项技能合计 195 项。通过 DSH 原生 provider 按需加载，统一检索、资源定位、许可来源和成果记录；nf-core Docker 路径保留。

- [集成交付与用法](KDENSE_SKILLS_DELIVERY.zh-CN.md) · [安装包 0.9.4](../dist/dsh-science-workbench-0.9.4.tgz) · [不可变的上一版 0.9.3](../dist/dsh-science-workbench-0.9.3.tgz)
- [DSH 0.2.0-rc.2 兼容性验收](../audit/workbench-history/0.9.4/dsh-0.2-compatibility-20261005.json) · [0.9.4 发布清单](../audit/workbench-history/0.9.4/package.json) · [1,962 文件安装核对](../audit/workbench-history/0.9.4/release-install.json) · [31 项原生宿主回归](../audit/workbench-history/0.9.4/dsh-0.2-native/core-native/native-host.json) · [17 项技能回归](../audit/workbench-history/0.9.4/dsh-0.2-native/kdense-native/native-host.json)

0.9.4 精确面向 DeepSeek Harness `0.2.0-rc.2` / 官方 tag commit `639ed015397290b3745d163aafe02ffee4aa3f84`；无需也未使用兼容性风险豁免。正式包 SHA-256 为 `e03ee20ed76e010486f8b745b01f724ffd4e7e376252cd4d3c7b9f0c5ffb5120`。本轮完成 30 项 Node 基线、107 项 Python/迁移/安装基线、正式包 1,962 文件核对，以及正式包的 31/31 核心原生回归和 17/17 技能回归；推送后又从私有 GitHub `main` 安装到全新 DSH 0.2 profile 并成功组合 Science 配置。隔离宿主已停止，外部模型调用、数据外发和费用均为 0。

版本矩阵：0.9.4 对应 DSH `0.2.0-rc.2`；0.9.3 对应 DSH `0.1.7-rc.2`。DSH 0.2 会在加载插件前检查 `@deepseek-ai/dsh-*` peer，不能把 0.9.3 的拒绝通过 `allow-version` 强行绕过。

## 前一版服务器科研验收：Science Workbench 0.9.3

- [0.9.3 服务器历史验收摘要](../audit/workbench-history/0.9.3/verification.json) · [仓库根组合包修复记录](../audit/workbench-history/0.9.3/root-bundle-management-addendum-20261005.json) · [元数据证据等级 v2 追加记录](../audit/workbench-history/0.9.3/metadata-evidence-addendum-v2-20261004.json) · [用户决定追加记录](../audit/workbench-history/0.9.3/user-decisions-20261004.json) · [AI 科学复核追加记录](../audit/workbench-history/0.9.3/ai-scientific-review-addendum-20261005.json) · [0.9.3 发布清单](../audit/workbench-history/0.9.3/package.json) · [1,962 文件安装核对](../audit/workbench-history/0.9.3/release-install.json)
- [0.9.2 历史 71 项工程与宿主检查](../audit/kdense/verification.json) · [0.9.2 原生技能与合成 CSV 小任务](../audit/kdense/native-host.json) · [依赖与许可边界](../packages/dsh-science-workbench/docs/KDENSE.zh-CN.md)

0.9.3 已安装到服务器隔离 DSH 测试 profile，完成原生 DSH、技能、MCP、Python/R、Docker 路由、真实本地 FASTQ 的完整 nf-core/rnaseq 及脚本化下游复跑；测试宿主已停止。技术 QC 与条件性计算基准通过；用户已确认不存在主实验设计表，因此文件名前缀分组不能证明处理、剂量或独立生物重复，确认性生物学保持 `BLOCKED`。用户授权的独立上下文 `gpt-6-astra` 高强度 AI 科学证据复核判定为 `APPROVE_CONDITIONAL_COMPUTATIONAL_BENCHMARK`，三档发现均为 0；这不是独立人类领域验证。DeepSeek 尚未上线，真实流程保持 `NOT_RUN_MODEL_NOT_ONLINE`，调用、外发与费用均为 0。上游四项文档技能因独立许可限制未纳入。

2026-10-05 发现从 GitHub 仓库根目录安装时，根 `package.json` 仍是旧开发包身份且没有 `dsh.bundle`，因此插件管理页将其列为普通依赖。仓库根现作为当前产品的薄封装声明相同名称、版本、入口、peer 与组合包 patch，并随当前 0.9.4 指向 DSH 0.2.0-rc.2；真实 DSH CLI 已验证自动加入 bundle 列表并成功组合配置。不可变的 0.9.3 tgz 原本就有合法声明，本次未覆盖或重打包。

## 前一版：Science Workbench 0.8.0

0.8.0 为现有四项 nf-core skills 增加 Docker 运行方式，将 Java、Nextflow、nf-core/tools 封装进运行镜像；总技能数保持 33。项目、缓存、日志和成果保留在磁盘，并绑定实际镜像版本与运行范围。

- [Docker 交付与验收](NFCORE_DOCKER_DELIVERY.zh-CN.md) · [科研人员使用说明](../packages/dsh-science-workbench/docs/NFCORE_DOCKER.zh-CN.md)
- [安装包 0.8.0](../dist/dsh-science-workbench-0.8.0.tgz) · [插件源码与入门](../packages/dsh-science-workbench/README.md)
- [91 项工程检查及边界](../audit/nfcore-docker/verification.json) · [真实 Docker 任务与缓存恢复](../audit/nfcore-docker/smoke-final.json)
- [DSH 调用实际 Docker](../audit/nfcore-docker/native-host.json) · [71 文件安装核对](../audit/nfcore-docker/release-install.json)
- [0.7.0 nf-core 技能交付](NFCORE_SKILLS_DELIVERY.zh-CN.md) · [0.6.0 六项原则交付](SCIENCE_WORKBENCH_DELIVERY.zh-CN.md)

在 0.8.0 时点，真实 Docker 小任务、参数拒绝和缓存恢复已通过，但完整 nf-core 生信流程尚未验收；当时联调曾观察到 pipeline 插件下载 TLS 失败。这是历史边界，0.9.3 的服务器完整流程结果以上方当前摘要为准。真实 DeepSeek 科研质量、远程调度和独立研究者试用仍未验证。历史 Phase 3B 结果与预算保持独立。

## 历史 Phase 3B 验收结果

**整体PARTIAL，模型测试已在原正常预算门停止。** 官方`.14`实际运行后完整科研流程失败；已交付`.16`离线修复候选并完成针对故障的真实宿主测试，未进行新模型复测。

- [最新真实结果、费用与六项答复](PHASE3B_SUMMARY.md)。
- [最新核心候选`.16`（本地工程验证，模型NOT_RUN）](../dist/dsh-lab-science-0.3.1-phase3b.16.tgz)。
- [官方实际测试的`.14`（流程FAIL/PARTIAL）](../dist/dsh-lab-science-0.3.1-phase3b.14.tgz)、[只与`.14`组合验证的可选领域包alpha.3](../dist/dsh-lab-science-domains-0.4.0-alpha.3.tgz)。
- [Phase4本地工程范围](PHASE4_SUMMARY.md)、[Phase5本地交付与缺失评估](PHASE5_SUMMARY.md)、[真实合成图表与示例报告](PHASE45_SYNTHETIC_REPORT.md)。
- [本机使用说明](PHASE45_GETTING_STARTED.md)、[兼容矩阵](PHASE45_COMPATIBILITY.md)、[原34项映射](PHASE45_ACCEPTANCE_MAP.json)。
- 最终归因、证据清单和预算账本的结论保留在[本轮总结](PHASE3B_SUMMARY.md)；原始机器记录仍是本机材料，未纳入 Git，范围见[仓库收录说明](GIT_SYNC.zh-CN.md)。

不需要再次输入密钥。当前正常余额不能容纳下一笔保守预留；没有自动挪用USD0.60总额中的安全余量。实例和模型访问关闭，心跳PAUSED。完整科研、Reviewer促成实际修订、三组比较及独立研究者试用仍缺验收证据。未宣称与完整Claude Science等效，未发布、未push。NEXT_PHASE_AUTHORIZED: NO。


## Figure Intelligence 当前候选

0.10.0-dev.5 的实现、测试、限制、包与 SHA-256 入口：[Figure Intelligence 实施报告](FIGURE_IMPLEMENTATION_REPORT.zh-CN.md)。0.10.0-dev.4 及之前候选/审计仍是不可变历史，不被本次报告替换。
