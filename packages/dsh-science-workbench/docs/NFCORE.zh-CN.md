# 用 nf-core 做生物信息学分析

Science Workbench 在 0.7.0 新增四个按需加载的 skills，总数为 33。0.8.0 加入 [Docker 运行方式](NFCORE_DOCKER.zh-CN.md)，将 Java、Nextflow 和 nf-core/tools 放进运行镜像，减少宿主机安装步骤。它们把研究设计、参数、执行记录和成果复核接入同一工作区。Docker 引擎、集群账号与参考数据库仍由实际执行环境提供。

## 在会话中使用

选择 **Science · 科研工作区**，提供数据位置和分析目标，例如：

> 我有小鼠双端 bulk RNA-seq，3 个对照、3 个处理，样本信息在 samples.csv。用 nf-core 帮我选择合适版本，先检查样本设计、参考基因组和计算条件，输出可以审查的运行方案。

> 这个 nf-core 运行中断了。读取 run 目录中的账本和日志，确认旧任务状态与缓存，再判断能否 resume。

> 解读这个 rnaseq 输出目录的 MultiQC、样本比对和定量结果，列出异常样本及证据，再提出后续差异分析方案。

助手按任务阶段加载技能：

|技能|负责的工作|
|---|---|
|`science-nfcore`|从研究问题选择流程，核对官方 release 与输入输出约定|
|`science-nfcore-prepare`|检查生物学重复、lane、批次、样本表、参考资源和参数，冻结运行包|
|`science-nfcore-run`|检查执行条件，提交一次、保留运行记录、监测失败和精确恢复|
|`science-nfcore-results`|分开评估流程完成、输出完整性、QC 和科学结论，登记可追溯成果|

入口示例包括 rnaseq、scrnaseq、atacseq、chipseq、sarek。它们只是常用候选；可用已安装的 `nf-core pipelines list --json` 发现完整目录，再为所选流程核对其版本专属文档。[nf-core 目录接口](https://nf-co.re/docs/nf-core-tools/cli/pipelines/list)

## 从准备到运行

1. **确认分析对象。** 明确物种、测序类型、建库方法、单/双端、样本关系、对照、批次与研究问题。lane 不是独立生物学重复；流程产生 counts、peaks 或 variants 也不代表已经回答研究问题。
2. **检查执行环境。** 简化部署时先用 `science-workbench nfcore docker doctor`，按 Docker 指南构建一次镜像。已有完整宿主机环境则用 `science-workbench nfcore doctor`。探测报告不能代替挂载、配额和实际执行检查。没有全局 CLI 时可用插件目录内的 `node bin/science.mjs nfcore ...`。
3. **固定流程版本。** `inspect` 将选定 release 解析为 commit，保存官方 schema、配置与说明的来源和哈希。资料只供分析；下载它们不会执行流程。
4. **准备可审查的运行包。** 依据该 release 编写 JSON 参数、样本表和基础设施 config。`prepare` 复制小文件及 helper，登记显式输入、输出模式、等待时限和尝试次数，输出 `plan.json` 与命令预览。先检查科学设计和计算资源，沿用会话已有授权。
5. **实际提交。** 在配置好的环境，用运行包内 helper 的 `launch --execute` 启动；参数先经 `nf-core pipelines schema validate`，然后交给固定 commit 的 Nextflow。DSH 使用原生 terminal/jobs 跟踪长任务。完整命令见 [调用合同](../skills/science-nfcore/references/commands.md)。
6. **保存和复核。** 每次尝试保留自己的日志、退出状态、trace、report、timeline 和输出清单。主要成果用 `science_artifact` 固定版本，并关联输入、设计与运行记录。QC 和统计解释由结果 skill 继续处理。

快速检查只读入口：

```sh
science-workbench nfcore doctor
science-workbench nfcore catalog
science-workbench nfcore list
```

`catalog` 可离线列出五个候选；`list` 需要已安装的 nf-core/tools。实际执行需要选择具体 pipeline、release、profile、参考数据和输出验收项，没有一份适合所有测序类型的默认样本表。

通用 Science preset 提供原生终端与任务工具；分析专家沿用原来的工具范围，可在 Python 中做有界准备。长流程使用具备对应能力的会话或已配置的远程执行环境。SSH/Slurm 使用已有账号与工具，任务记录中保存真实远端 ID。

## 运行包保留什么

```text
run-directory/
  inspection.json          官方 commit、元数据来源与哈希
  nextflow_schema.json     本次参数 schema
  params.json              实际参数，输出指向 results/
  samplesheet.csv 或 .tsv  按所选格式复制并规范化路径
  infrastructure-*.config  按顺序应用的配置
  nfcore-helper.py          本次使用的 helper 副本
  plan.json                文件哈希、显式输入和验收要求
  attempts/<unique-id>/    每次运行的独立记录与报告
  current.json             最近尝试的索引
  .nextflow/cache/          Nextflow 缓存元数据
  work/                    Nextflow 工作文件
  results/                 发布的分析结果
```

`--expected-plan-sha256` 核对计划字节，不能代替授权。大输入只登记 size/mtime，未自动做完整内容哈希；远端输入内容未自动验证。ambient config、远程 include、容器与原始数据也不因此完全锁定。完整可复现性需要继续保存这些依赖和环境证据。

恢复使用精确的既有 run name，并保留原 launch 目录、缓存与 work 文件。参数或输入变化需要新计划。取消或超时后，先核实 launcher 与调度器任务是否真正停止，再提供观察记录；helper 保存该记录但不会冒充独立核验。它不会自动删除锁、缓存或重新提交未知状态的任务。[Nextflow 恢复机制](https://docs.seqera.io/nextflow/cache-and-resume)

## 如何理解状态

`PREPARED_NOT_RUN` 表示只有运行方案。`EXECUTION_COMPLETED_OUTPUTS_PRESENT` 表示 Nextflow 退出成功且声明输出和基础报告存在。后者仍不代表 QC 合格、样本设计正确、统计结论成立或达到临床用途要求。失败、缺失输出、未知停止状态都会单独保留。

工程检查使用公开元数据、构造的输入、命令夹具以及 Docker 基础设施检查；各自的证据范围分别记录。它们不等于真实测序流程验收。Docker 方式可提供宿主机缺少的 Nextflow 与 nf-core/tools，完整科学 pipeline 仍需单独验证；第一次正式分析应在实际执行环境中验证所选 release 的小规模测试，再处理研究数据。

进一步参考：[准备 skill](../skills/science-nfcore-prepare/SKILL.md)、[运行 skill](../skills/science-nfcore-run/SKILL.md)、[结果 skill](../skills/science-nfcore-results/SKILL.md)、[nf-core 参数 schema](https://nf-co.re/docs/nf-core-tools/cli/pipelines/schema)、[Nextflow 运行选项](https://docs.seqera.io/nextflow/reference/cli/run)。
