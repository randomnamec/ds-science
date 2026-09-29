# Science Workbench 0.7.0 · nf-core 技能交付

> 本页为 0.7.0 历史交付。当前 Docker 运行方式见 [0.8.0 交付](NFCORE_DOCKER_DELIVERY.zh-CN.md)；下文源码和使用文档链接指向当前源文件，验收链接指向历史快照。

在现有 DeepSeek Harness 科研插件中加入四项 nf-core skills，当前共 33 项。新增能力按研究阶段加载：流程选择、样本与参数准备、运行与恢复、结果解读。另附可执行 helper 和 CLI 入口，能够生成固定 commit 的运行包并在具备运行条件的主机调用 Nextflow。

- [可安装包 0.7.0](../dist/dsh-science-workbench-0.7.0.tgz)
- [科研人员使用说明与会话示例](../packages/dsh-science-workbench/docs/NFCORE.zh-CN.md)
- [命令参数与状态合同](../packages/dsh-science-workbench/skills/science-nfcore/references/commands.md)
- [入口 skill](../packages/dsh-science-workbench/skills/science-nfcore/SKILL.md) · [helper 源码](../packages/dsh-science-workbench/skills/science-nfcore/scripts/nfcore.py)
- [机器可读验收](../audit/nfcore-history/0.7.0/verification.json) · [包文件清单](../audit/workbench-history/0.7.0/package.json)

## 新增能力

|技能|交付行为|
|---|---|
|`science-nfcore`|按研究问题匹配候选流程，发现官方目录并检查所选 release|
|`science-nfcore-prepare`|核对样本设计与参考资源，检查 CSV/TSV，分开保存参数与配置，生成冻结的运行包|
|`science-nfcore-run`|先做参数 schema 校验，再调用固定 commit；保留每次尝试、限制重复提交、记录失败与恢复|
|`science-nfcore-results`|核查输出与 MultiQC/trace，区分计算完成、数据 QC 和科学结论，登记版本及复核证据|

常用入口为 rnaseq、scrnaseq、atacseq、chipseq、sarek；完整目录仍由官方接口发现，所选流程必须单独检查输入和运行要求。`doctor`、`catalog`、`list`、`inspect`、`sheet`、`prepare`、`launch`、`resume`、`status` 均有可执行命令。

此次沿用原插件的成果版本、计划、任务与复核机制。运行包中的输入、参数、代码/config、日志和输出可以登记为成果，恢复时从账本定位具体尝试。大测序数据保留外部路径与显式文件身份；没有假称已复制或完整哈希全部数据。

## 安装与使用

目标宿主仍为 DeepSeek Harness **0.1.7-rc.2**、Node.js ≥24：

```sh
dsh plugin --profile web add /absolute/path/dsh-science-workbench-0.7.0.tgz
```

选择 **Science · 科研工作区** 后，可以说：“用 nf-core 检查这些 RNA-seq 数据的样本设计和运行条件，先生成可以审查的参数与计划。”具体步骤见使用说明。新增 skills 会进入原生发现与加载机制，无需分别安装四份技能。

本轮已在隔离的 `workbench` 测试 profile 从最终发布包安装，并逐一核对 66 个文件。日常研究 profile 未因此更改；测试 profile 只使用离线模型夹具。

## 验证证据

|范围|结果|证据|
|---|---|---|
|辅助脚本合同|15 项通过：固定版本、CSV/TSV、冻结参数、命令参数传递、失败与缺失输出、重复提交、锁、resume、超时|[测试输出](../audit/nfcore-history/0.7.0/helper-tests.txt)|
|原有核心逻辑回归|15 项通过|[核心测试](../audit/nfcore-history/0.7.0/core-regression.txt)|
|最终包的 DSH 原生宿主回归|31 项通过，包含实际 Python/R、MCP、技能、权限、取消与复跑|[宿主报告](../audit/workbench-history/0.7.0/native-host.json)|
|最终包的 nf-core 宿主集成|13 项通过：发现并加载四项技能、实际调用 helper、生成运行包、成果关联、缺少 CLI 时拒绝启动|[nf-core 集成报告](../audit/nfcore-history/0.7.0/native-host.json)|
|四项 SKILL.md 格式|全部通过|[验证汇总](../audit/nfcore-history/0.7.0/verification.json)|
|官方公开元数据读取|实际取得 rnaseq 3.27.0 的 commit、schema、配置和文档|[元数据来源与哈希](../audit/nfcore-history/0.7.0/rnaseq-inspection/inspection.json)|
|正式安装包|66 文件哈希一致|[安装核对](../audit/nfcore-history/0.7.0/release-install.json)|
|完整 nf-core 流程与真实测序数据|NOT_RUN；本机缺少 Nextflow 和 nf-core/tools|[环境检查](../audit/nfcore-history/0.7.0/local-readiness.json)|
|真实 DeepSeek 科研质量、远程调度、GPU 与临床解释|NOT_RUN|没有用工程检查代替科学验收|

15 项 helper 检查使用明确标记的 Nextflow/nf-core 命令夹具；13 项宿主集成使用真实 DSH 和 Python，但输入是构造文件，且没有启动实际 pipeline。真实 nf-core 参数 schema CLI 校验也尚未运行。官方元数据读取成功只说明版本与文件已取得。

0.6.0 的界面、六项原则和重启检查保留为 [历史验收](../audit/workbench-history/0.6.0/verification.json)，此次没有重复计入当前 74 项工程检查。既有 24 类连接器未新增也未重新做公开服务探测。旧 Phase 3B 账本与模型预算不变，本轮没有付费模型调用。

## 交付边界

使用者需要在实际执行环境中配置 Nextflow、nf-core/tools、兼容 Java、容器/调度器、参考数据与资源上限。helper 的 timeout 约束 launcher 等待时间，不是远程任务费用上限；取消后仍需核实远端任务状态。计划哈希用于完整性检查，不是授权凭证。

完整 pipeline 第一次使用前，应在所选环境和 release 下验证小型测试流程。参数、样本设计或参考版本变更后需要新的计划；不要把旧缓存复用等同于新方案的科学有效性。

包大小 99,347 字节，SHA-256：

```text
1663423a33ef3a7f9aa39bfeb5e2e243fb4e683fc828ea63af55a7f9f4a9bea5
```

旧版 [0.6.0](../dist/dsh-science-workbench-0.6.0.tgz) 与 [0.5.1](../dist/dsh-science-workbench-0.5.1.tgz) 保留。新包尚未发布到公共仓库。
