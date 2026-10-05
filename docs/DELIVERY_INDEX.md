# 当前交付入口（2026-10-02）

## 当前服务器候选：Science Workbench 0.9.3

新增 162 项固定 commit 的 K-Dense 科研技能，与原有 33 项技能合计 195 项。通过 DSH 原生 provider 按需加载，统一检索、资源定位、许可来源和成果记录；nf-core Docker 路径保留。

- [集成交付与用法](KDENSE_SKILLS_DELIVERY.zh-CN.md) · [安装包 0.9.3](../dist/dsh-science-workbench-0.9.3.tgz) · [不可变的上一版 0.9.2](../dist/dsh-science-workbench-0.9.2.tgz)
- [0.9.3 服务器历史验收摘要](../audit/workbench-history/0.9.3/verification.json) · [仓库根组合包修复记录](../audit/workbench-history/0.9.3/root-bundle-management-addendum-20261005.json) · [元数据证据等级 v2 追加记录](../audit/workbench-history/0.9.3/metadata-evidence-addendum-v2-20261004.json) · [用户决定追加记录](../audit/workbench-history/0.9.3/user-decisions-20261004.json) · [AI 科学复核追加记录](../audit/workbench-history/0.9.3/ai-scientific-review-addendum-20261005.json) · [0.9.3 发布清单](../audit/workbench-history/0.9.3/package.json) · [1,962 文件安装核对](../audit/workbench-history/0.9.3/release-install.json)
- [0.9.2 历史 71 项工程与宿主检查](../audit/kdense/verification.json) · [0.9.2 原生技能与合成 CSV 小任务](../audit/kdense/native-host.json) · [依赖与许可边界](../packages/dsh-science-workbench/docs/KDENSE.zh-CN.md)

0.9.3 已安装到服务器隔离 DSH 测试 profile，完成原生 DSH、技能、MCP、Python/R、Docker 路由、真实本地 FASTQ 的完整 nf-core/rnaseq 及脚本化下游复跑；测试宿主已停止。技术 QC 与条件性计算基准通过；用户已确认不存在主实验设计表，因此文件名前缀分组不能证明处理、剂量或独立生物重复，确认性生物学保持 `BLOCKED`。用户授权的独立上下文 `gpt-6-astra` 高强度 AI 科学证据复核判定为 `APPROVE_CONDITIONAL_COMPUTATIONAL_BENCHMARK`，三档发现均为 0；这不是独立人类领域验证。DeepSeek 尚未上线，真实流程保持 `NOT_RUN_MODEL_NOT_ONLINE`，调用、外发与费用均为 0。上游四项文档技能因独立许可限制未纳入。

2026-10-05 发现从 GitHub 仓库根目录安装时，根 `package.json` 仍是旧开发包身份且没有 `dsh.bundle`，因此插件管理页将其列为普通依赖。仓库根现作为当前产品的薄封装声明相同名称、版本、入口、peer 与组合包 patch；真实 DSH CLI 已验证自动加入 bundle 列表并成功组合配置。不可变的 0.9.3 tgz 原本就有合法声明，本次未覆盖或重打包。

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
