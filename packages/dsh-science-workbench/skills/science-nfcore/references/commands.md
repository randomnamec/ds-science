# nf-core 辅助脚本合同

脚本使用 Python 3 标准库。通过 native `skill` 返回的 `science-nfcore` 资源目录定位 `scripts/nfcore.py`；以下把其绝对路径写作 `HELPER`。路径和版本示例需要换成实际值。脚本不会安装 Nextflow、Java、nf-core/tools、容器或参考库。

0.8.0 可使用 [Docker 运行方式](../../../docs/NFCORE_DOCKER.zh-CN.md)：`python3 HELPER docker build --execute` 构建一次运行镜像，然后 `python3 HELPER docker run --project PROJECT -- <以下命令>`。这会把 Java、Nextflow 和 nf-core/tools 放进容器。已有宿主机环境仍可直接调用下列命令。构建会下载基础镜像，与只读检查分开。

## 发现和检查

```sh
python3 HELPER doctor
python3 HELPER catalog
python3 HELPER list
python3 HELPER inspect --pipeline nf-core/rnaseq --revision SELECTED_RELEASE --out inspection-rnaseq
```

`catalog` 是五个入口示例；`list` 调用已安装的 `nf-core pipelines list --json`。`inspect` 只读取 GitHub 官方组织的有界公开元数据，把明确的版本号解析为 commit，并下载该 commit 的 schema、配置与使用/输出说明；不执行下载内容。任意分支名不被接受。原始配置仍需要审核，它可能包含其他远程 include；一次 commit 固定不等于整个环境都已锁定。

## 样本表与准备

先依据选定 release 确定列。下面的列只是 RNA-seq 风格示例：

```sh
python3 HELPER sheet --samplesheet samples.csv --required-columns sample,fastq_1,strandedness --path-columns fastq_1,fastq_2
python3 HELPER prepare --inspection inspection-rnaseq/inspection.json --params selected-params.json --samplesheet samples.csv --required-columns sample,fastq_1,strandedness --path-columns fastq_1,fastq_2 --path-param fasta --path-param gtf --profile docker --config resources.config --run-dir new-rnaseq-run --expect 'multiqc/**/multiqc_report.html' --expect 'SELECTED_RELEASE_OUTPUT_PATTERN' --timeout-seconds 3600 --max-attempts 2
```

参数和预期输出必须来自实际选定的流程，不要直接运行含占位输出模式的示例。预期输出支持相对于 `results/` 的 glob；例如近期 nf-core/rnaseq 在启用比对时会把总 MultiQC 报告发布到 `multiqc/<aligner>/multiqc_report.html`，因此示例使用递归的 `**`，而不是假定报告直接位于 `multiqc/`。`--path-param` 可重复，明确哪些顶层参数是输入文件；所有其他相对路径应由调用者改成执行主机上的正确绝对路径。`--samplesheet` 可省略以支持其他 pipeline 输入，此时若 params 含 input，需要用 `--path-param input` 显式声明。

表格支持逗号或 `--delimiter tab`。检查完整重复行、表头/列宽、必填值、本地文件存在性和同一行读段列复用；同名 sample 跨 lane 不会自动被视为重复样本。输出状态仅为结构检查通过，不能代替 release-specific schema 和设计审查。远端输入须显式 `--allow-remote-inputs`，不会自动下载验证。

`prepare` 要求新目录，复制参数、表格、配置、schema、inspection 和当前 helper，记录 SHA-256 与大输入的 size/mtime；不复制大型测序数据。outdir 固定为此目录下的 results，work 也在该目录下。代码/config 与参数分开保存；多配置按给定顺序传给 Nextflow。资源上限由审核后的 process/executor config 定义，helper timeout 只约束 launcher 等待时间。

输出 `planSha256` 和 argv 预览。准备不会执行流程。原参数使用 JSON；不直接接受 YAML 是本辅助脚本的范围，Nextflow 自身可支持其他参数格式。[nf-core 参数文档](https://nf-co.re/docs/nf-core-tools/cli/pipelines/schema) 说明 schema 文件验证方式；[Nextflow CLI](https://docs.seqera.io/nextflow/reference/cli/run) 定义运行选项。

## 执行、恢复与记录

固定的 run 目录中保留 helper 副本，后续更新插件时仍应使用这个副本：

```sh
python3 new-rnaseq-run/nfcore-helper.py launch --run-dir new-rnaseq-run --expected-plan-sha256 REVIEWED_PLAN_HASH --execute
python3 new-rnaseq-run/nfcore-helper.py status --run-dir new-rnaseq-run
python3 new-rnaseq-run/nfcore-helper.py resume --run-dir new-rnaseq-run --from-run EXACT_RECORDED_RUN_NAME --expected-plan-sha256 REVIEWED_PLAN_HASH --execute
```

执行前核对已批准范围，再用 DSH 原生 terminal/jobs 提交一次。摘要哈希只检查计划字节一致，不构成授权。脚本验证冻结文件和已声明输入的 size/mtime，执行 `nf-core pipelines schema validate`，成功后才启动固定 commit 的 Nextflow。不会把 pipeline 参数写进 `-c`，不会使用 shell 拼接命令，也不会增加 `-bg` 脱离宿主任务。

0.8.0 额外使用 nf-core 的 Python 环境运行 JSON Schema 校验，防止 nf-core CLI 报告参数无效却返回 0 时误放行。记录分别保存 `cliExitCode` 与 `schemaExitCode`。宿主机模式需要可识别的 nf-core Python console-script 入口及其 jsonschema 依赖；无法定位时明确失败，可改用已封装依赖的 Docker 运行方式。

每次尝试保存在 `attempts/唯一目录/`：`result.json`、schema-validation.log、console.log、nextflow.log、trace.tsv、report.html、timeline.html。`current.json` 只是最近尝试的索引；旧尝试保留。将小文件与主要结果用 `science_artifact` 绑定到计划/输入成果；大文件保存清单与外部校验信息。

恢复需要明确的已登记 run name、原 launch 目录、`.nextflow/cache` 和 work 目录。缓存机制见 [Nextflow resume](https://docs.seqera.io/nextflow/cache-and-resume)。参数/config/输入变更需新计划。脚本不会删除缓存或自动忽略锁。对先前取消、超时或控制进程失败的运行，需先核实 launcher 和调度器任务已停止，再通过 `--prior-stop-evidence 文件路径` 提供保存的观察证据；脚本只保存该证据和哈希，明确标记为调用者报告，不冒充独立远端核验。崩溃留下的锁须先核对其主机/PID和调度器状态，确认旧工作已停止后才能处理该锁。

## 状态与解释

|状态|含义|
|---|---|
|RUNTIME_NOT_READY|关键 CLI 缺失或版本探测失败|
|PREPARED_NOT_RUN|已有固定运行包，未执行|
|PARAMETER_VALIDATION_FAILED|schema 校验失败，未启动 Nextflow|
|RUNNING / VALIDATING|持久记录中的最近状态；status 不主动查询远端|
|EXECUTION_FAILED|本次 launcher 返回非零退出码|
|OUTPUTS_INCOMPLETE / EXECUTION_EVIDENCE_INCOMPLETE|流程退出成功，但验收所需文件或报告不全|
|EXECUTION_COMPLETED_OUTPUTS_PRESENT|退出成功，声明输出与基础报告存在；科学有效性仍未验证|
|STOP_REQUESTED_STATE_UNKNOWN|已请求停止，须另外核实容器/调度器是否仍在工作|

trace 中失败尝试可能随后重试成功，因此输出按尝试计数，不把任一历史 FAILED 当成整个流程的最终失败。报告与 trace 的用途见 [Nextflow reports](https://docs.seqera.io/nextflow/reports)。临床解释、因果推断、批次处理和统计有效性继续由结果 skill 与研究设计证据约束。
