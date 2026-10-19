# 服务器上游分析：nf-core、Docker 与结果回传

默认在选定服务器上使用适合的官方 nf-core pipeline，通过 Docker 运行。流程的 release/commit、运行镜像 ID、样本设计、参考基因组、资源与预期输出均须固定。没有适合该实验的 nf-core 流程时，先说明方法缺口。每个步骤使用流程声明的任务镜像；控制容器及任务容器共享服务器 Docker daemon，项目路径在内外保持一致，见 [Nextflow 容器文档](https://docs.seqera.io/nextflow/container)。

以下命令复用本地 OpenSSH 配置中的精确别名 `PI`，也支持其他已有别名。无需复制或读取私钥内容，主机密钥检查保持启用。`REMOTE_PROJECT` 必须替换为服务器上的具体绝对项目目录。没有全局 CLI 时，使用插件内的 `node bin/science.mjs nfcore ...` 或 `python3 skills/science-nfcore/scripts/nfcore.py ...`。

```sh
science-workbench nfcore remote doctor --ssh PI
science-workbench nfcore remote setup --ssh PI --project REMOTE_PROJECT --execute
science-workbench nfcore remote run --ssh PI --project REMOTE_PROJECT --image OBSERVED_RUNTIME_IMAGE -- doctor
science-workbench nfcore remote run --ssh PI --project REMOTE_PROJECT --image OBSERVED_RUNTIME_IMAGE -- inspect --pipeline nf-core/rnaseq --revision SELECTED_RELEASE --out inspection
science-workbench nfcore remote run --ssh PI --project REMOTE_PROJECT --image OBSERVED_RUNTIME_IMAGE -- prepare --inspection inspection/inspection.json --params params.json --samplesheet samples.csv --required-columns sample,fastq_1,strandedness --path-columns fastq_1,fastq_2 --run-dir run-001 --expect 'multiqc/**/multiqc_report.html'
science-workbench nfcore remote run --ssh PI --project REMOTE_PROJECT -- launch --run-dir run-001 --expected-plan-sha256 REVIEWED_PLAN_HASH --execute
science-workbench nfcore remote run --ssh PI --project REMOTE_PROJECT -- status --run-dir run-001
science-workbench nfcore remote collect --ssh PI --project REMOTE_PROJECT --run-dir run-001 --out LOCAL_NEW_DIRECTORY
```

`doctor` 只读探测；`setup --execute` 只上传随插件发布、逐文件校验的 helper 到内容寻址目录，保留旧版本，不安装 Docker、拉镜像或启动分析。`run` 总是调用已有 Docker adapter；`prepare` 默认 Docker profile，所用输入/参数/参考路径是服务器路径。`--read-root SERVER_ABSOLUTE_DIRECTORY` 可重复，声明额外只读数据根目录。未预备镜像时报告缺失，不回退到宿主机临时脚本。镜像构建与软件版本选择沿用 [Docker 指南](NFCORE_DOCKER.zh-CN.md) 的实际用户终端与签名凭据，不能由模型捏造；`run --interactive` 只接受真实用户 TTY。`--image` 用于选定服务器已有的兼容镜像，launch/resume 默认沿用计划中记录的不可变镜像 ID。

这里的样本列、版本和输出模式是占位示例，须依据实际 pipeline release 确定。默认参数不会跳过版本决策、schema 验证、输入校验、冻结计划、运行锁或精确 resume 要求。准备运行包不等于已授权执行。原生任务权限不足时停止依赖它的步骤。这个前台 standalone Docker 路线不代表 ComputeService 对全体任务的资源、网络和文件系统硬限制；项目如要求这些条件，应先验证，无法验证就明确不支持。Docker socket 的能力范围不等于容器沙箱。

通过 DSH 原生长任务运行前台命令并保存任务 ID，不使用 nohup、`-bg` 或脱离任务的启动器。SSH 中断显示远端状态未知；先核对该次控制容器、任务容器与运行记录，不能自动重投或声称全体任务已停止。恢复仍需原 run name、work/cache 与固定运行包。

`collect` 默认回传 published `results/`、`attempts/` 和固定计划、参数、样本表、schema、inspection、配置与 helper，逐文件计算并核对 SHA-256，完成后保存 `transfer-manifest.json` 和 VERIFIED 的 `transfer-receipt.json`。它不覆盖已有本机目录、不复制 work/cache 或原始输入目录、不删除服务器文件；被 published 输出引用的项目内 symlink 会转成普通文件，项目外链接会被拒绝。

默认上限为 20 GiB、20000 个文件。可用 `--include results/multiqc --include plan.json --include attempts` 选择结果子集，或按授权范围显式提高 `--max-bytes` / `--max-files`。未完成任务默认拒绝回传；有意取回部分结果时用 `--allow-partial`，清单仍保留原执行状态。传输失败保留排查材料、不生成 VERIFIED 凭据，重试到新目录。结果迁回后注册本机成果并连接原计划和输入 ID，再做下游统计与解释。
