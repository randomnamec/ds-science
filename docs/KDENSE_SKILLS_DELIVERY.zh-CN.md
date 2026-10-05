# Science Workbench 0.9.4 · K-Dense 科研技能集成

已将 [Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/065b734670d7d990627dbc06a05b5a99be33f1f1) 的 162 项技能接入工作台，保留原有 33 项方法，总共 195 项。安装、检索、原生加载、资源路径、成果关联和原有功能回归已验证。

- [安装包 0.9.4](../dist/dsh-science-workbench-0.9.4.tgz) · [不可变的上一版 0.9.3](../dist/dsh-science-workbench-0.9.3.tgz)
- [使用、依赖与许可说明](../packages/dsh-science-workbench/docs/KDENSE.zh-CN.md)
- [完整验证记录](../audit/kdense/verification.json) · [DSH 实测](../audit/kdense/native-host.json)
- [安装文件核对](../audit/kdense/release-install.json) · [源文件索引](../packages/dsh-science-workbench/third_party/kdense/index.json)

## 使用

本机已将最终包安装到自有隔离的 DSH `workbench` 测试 profile。测试宿主已关闭，日常用户 profile 未改动。科研使用时在自己的 DSH profile 安装：

```sh
dsh plugin --profile web add /absolute/path/dsh-science-workbench-0.9.4.tgz
```

打开新的 **Science · 科研工作区** 会话，可以直接说：

> 用 kdense-scanpy 检查这份单细胞数据，先确认输入与环境，再保存可追溯的分析成果。

> 用 kdense-statistical-analysis 检查这份研究设计与统计方法。

也可以直接描述研究问题。`science_discover` 会检索原有和新增方法，原生 `skill` 按需读取正文。新增技能采用 `kdense-*`，原有方法保留 `science-*`。提供常见任务的中文检索词，目录描述限长，避免把全部技能正文一次性放进上下文。

```sh
science-workbench skills search '单细胞 质控 聚类'
science-workbench skills info kdense-scanpy
science-workbench skills verify
```

## 如何接入现有架构

Skills 提供方法，原有 Harness 继续负责会话、工具范围、计算、任务管理和成果记录。导入技能的 `allowed-tools` 不新增权限。脚本和参考资料保留原目录，加载器返回实际安装路径，输出保存在研究项目中。

nf-core 继续沿用现有 Docker 与冻结运行包、显式执行、精确恢复流程。`kdense-nextflow` 补充流程开发和排错知识。此次没有重建已经验证过的 nf-core Docker 镜像，也没有将数据库技能误报成新部署的 MCP 服务。

## 验证结果

|范围|结果|
|---|---|
|0.9.2 历史核心与新技能库单元检查|23 项通过|
|K-Dense 原生 DSH 集成|17 项通过，包含全部 162 个正文加载|
|原有 DSH 功能回归|31 项通过，覆盖 Python/R、MCP、复核、成果、权限和恢复|
|上游来源|1,887 个文件与固定 Git tree 的原始字节一致|
|最终安装|1,962 个发布文件哈希一致，保留 43 个上游可执行文件的执行权限|
|真实脚本小任务|上游 tabular_profile.py 分析 6 行、2 列合成 CSV，均值 3.5；两个输出进入成果库并关联输入、代码及脚本哈希|

以上 **71 项工程与宿主检查** 是 0.9.2 历史证据，另有文件完整性核对。0.9.3 服务器候选另完成 26 项 JavaScript 基线、17 项 nf-core helper、9 项 Docker 合同、27 项宿主迁移检查，以及 31/17/13/7 项四组已安装原生宿主检查；计数存在复用，不应简单相加。服务器还用 12 个本地真实 FASTQ 跑通 6 个样本的完整 nf-core/rnaseq，并完成脚本化下游分析和干净复跑；计算验收带有限制，真实 DeepSeek 仍为 `NOT_RUN`。

## 安装范围与许可

固定 commit：`065b734670d7d990627dbc06a05b5a99be33f1f1`。发布包包含技能、脚本、参考资料和原始许可声明，不自动拉取更新。

上游总计 166 项；四项 `docx/pdf/pptx/xlsx` 的独立许可限制复制与分发，因此未纳入。它们的许可链接保存在索引 `excluded` 字段；文档处理使用宿主另行提供的工具。原始 K-Dense 文件没有被重新标成工作台自有代码。

技能安装不代表 Scanpy 等科学软件包、模型权重、远程账号和外部 API 已就绪；这些依赖在选定任务和环境后检查。其余上游脚本没有逐一执行，完整 nf-core 生信流程与真实模型科研质量也未在本次验证。

0.9.4 包大小 7,294,503 字节，SHA-256：

```text
e03ee20ed76e010486f8b745b01f724ffd4e7e376252cd4d3c7b9f0c5ffb5120
```

0.9.4 对应 DSH `0.2.0-rc.2`；0.9.3 对应 DSH `0.1.7-rc.2`。0.9.3 包保持 7,294,119 字节、SHA-256 `bf65385d54bb4c2c5a78e48a85686b04a8a486971767650889f16c57602a24bc`，没有覆盖。0.8.0 与 0.9.2 发布包和相关验收快照也继续保留。
