# 用 Docker 简化 nf-core 环境

0.8.0 提供 Docker 运行方式：宿主机保留 DSH、Docker 和 Python 3.9+，Java、Nextflow、nf-core/tools 由运行镜像提供。四项 nf-core skills 沿用原来的研究设计、运行包、恢复和成果记录。

运行容器负责调度，分析步骤使用流程声明的各自镜像。两者通过同一 Docker daemon 工作；项目在容器内外使用相同绝对路径。这样 Nextflow 生成的文件挂载在任务容器中仍有效。[Nextflow 容器机制](https://docs.seqera.io/nextflow/container)、[Docker 文件挂载](https://docs.docker.com/engine/storage/bind-mounts/)

## 最短使用路径

先启动 Docker Desktop，或在 Linux 上启动本机 Docker Engine。在插件的 CLI 可用时执行：

```sh
science-workbench nfcore docker doctor
science-workbench nfcore docker build --execute
mkdir -p "$PWD/nfcore-project"
science-workbench nfcore docker smoke --project "$PWD/nfcore-project" --execute
```

镜像只需构建一次；首次会下载官方基础镜像。没有全局 CLI 时，在插件目录使用 `node bin/science.mjs nfcore docker ...`。构建只复制明确列出的运行文件，不把整个工作区当成 Docker build context。

`smoke` 使用三行构造数据，验证真实 nf-core 参数校验、Nextflow → Docker 任务、结果落盘和缓存恢复。它不下载参考基因组，也不代表某个完整 nf-core 生物学流程已经通过。检查项目下 `smoke-*/smoke-result.json`。

之后可在 Science 会话中说：

> 用 Docker 方式运行 nf-core。项目目录是这个路径；先检查数据和样本设计，选择流程与版本，准备运行包后按已有授权执行。

## 准备、提交和恢复

`docker run` 把后面的原有 helper 命令放进运行容器。以下 `PROJECT`、`SELECTED_RELEASE`、`REVIEWED_HASH` 和输出模式都是需要替换的值：

```sh
science-workbench nfcore docker run --project PROJECT -- inspect --pipeline nf-core/rnaseq --revision SELECTED_RELEASE --out inspection
science-workbench nfcore docker run --project PROJECT -- prepare --inspection inspection/inspection.json --params params.json --samplesheet samples.csv --required-columns sample,fastq_1,strandedness --path-columns fastq_1,fastq_2 --profile docker --run-dir run-001 --expect SELECTED_OUTPUT_PATTERN
science-workbench nfcore docker run --project PROJECT -- launch --run-dir run-001 --expected-plan-sha256 REVIEWED_HASH --execute
science-workbench nfcore docker run --project PROJECT -- status --run-dir run-001
science-workbench nfcore docker run --project PROJECT -- resume --run-dir run-001 --from-run EXACT_PREVIOUS_NAME --expected-plan-sha256 REVIEWED_HASH --execute
```

参数、列、参考资源和预期输出仍必须依据选定 release 确定。`prepare` 要求 profile 含 `docker`。项目之外的数据或参考资源，在准备时显式增加 `--read-root /absolute/reference-directory`；这个目录以相同路径只读挂载到运行容器。不要挂载整个系统根目录或用户主目录。项目目录可写，保存研究输入、计划、缓存、日志和结果。

计划会固定实际 image ID、项目位置、显式数据挂载、daemon 身份和用户 UID/GID。后续 launch/resume 自动读取这些信息，防止 tag 更新后悄悄换环境。旧 image ID 应保留到研究结束；修改输入、参数、挂载或运行镜像后需要新计划。0.7.0 的宿主机运行方式继续可用，但旧宿主机计划需要在 Docker 中重新准备，不能直接改成“已验证的容器计划”。

完整参数与状态见 [helper 合同](../skills/science-nfcore/references/commands.md)。

运行前同时检查 nf-core CLI 和独立 JSON Schema 校验结果。实测 nf-core/tools 4.1.0 会在某些参数错误时仍返回退出码 0，因此不会仅凭退出码放行。独立校验使用 nf-core 自身 Python 环境中的 jsonschema；该依赖已包含在 Docker 基础镜像中。

## 平台与资源

支持本机 Docker Desktop 和 Linux Docker Engine。远端 `ssh://` 或 TCP daemon 不接收本地目录：应在远端研究工作区使用相同命令，避免把本地路径误认为服务器文件。Linux 的 rootless daemon 使用对应 Unix socket；非标准 VM 可用 `--socket-source` 显式选择 daemon 主机上的 socket 路径。

运行镜像提供 amd64 和 arm64 基础版本，构建时可指定 `--platform`。运行容器可启动并不说明所有分析镜像支持 Apple Silicon。以此次核对的 rnaseq 3.27.0 为例，其配置提供 `arm64` 和 `emulate_amd64`；实际选择需检查所选 release 的工具覆盖，不能为所有 pipeline 自动套用同一个 ARM profile。仿真可能更慢，也可能不支持个别工具。

CPU、内存、磁盘、参考库和任务时间要求仍取决于流程。Docker Desktop 分配给虚拟机的资源也需要足够。运行镜像解决软件安装，不减少数据和分析本身的计算需求；资源配置继续写入审核后的 Nextflow config。

## 控制与记录

只在执行/恢复或显式 smoke 时挂载 Docker socket。该 socket 允许运行容器调用宿主 Docker daemon；这不是不可信代码沙箱，需要使用已审查的流程和配置。准备、元数据读取和普通 doctor 不获得 socket。Docker 注册表凭证和用户主目录不会挂载进容器。

控制进程以前台方式运行，由 DSH 原生任务管理；中断会请求停止该次命名的运行容器。单独的分析任务仍可能需要核实，不能把关闭控制容器当成所有任务都停止。每次调用在 `.science-nfcore-runtime/dispatches/` 留记录；各分析尝试的日志和报告沿用原运行包。不要用全局 Docker 清理或删除缓存来解决一次失败。

基础镜像使用公开官方镜像并固定 digest。构建时 apt 软件包索引仍随时间变化，因此最终 image ID 才标识本地构建产物；它不是已发布到公共镜像仓库的版本。完整科研复现还需保留流程版本、数据和参考资源证据。
