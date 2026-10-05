# K-Dense Scientific Agent Skills 集成

Science Workbench 0.9.4 保留 33 项原生工作台技能，并增加 162 项 K-Dense 技能，共 195 项。上游固定为 [065b734670d7d990627dbc06a05b5a99be33f1f1](https://github.com/K-Dense-AI/scientific-agent-skills/tree/065b734670d7d990627dbc06a05b5a99be33f1f1)，不在启动或会话中自动更新。

## 科研人员如何使用

选择 Science preset 后直接描述交付物，例如“对这份单细胞数据做质控，保留参数、代码和图表”。助手用 `science_discover` 检索方法，再用原生 `skill` 加载选中的技能。也可直接指定 `kdense-scanpy`、`kdense-pydeseq2`、`kdense-statistical-analysis`、`kdense-literature-review` 或 `kdense-scientific-visualization`。

|组件|集成方式|
|---|---|
|发现|原有方法与 K-Dense 共用 `science_discover`；支持 `source: all/workbench/kdense`。常见科研任务补充中文检索词。|
|加载|原生 DSH provider 提供元数据，只有选择技能后读取正文。模型目录中的每项描述最多 160 字符。|
|重名|原有技能保留 `science-*`；新增技能使用 `kdense-*`，原文件夹和上游文件内容不改写。|
|资料|原生 loader 返回安装后的实际资源目录。脚本与参考资料相对该目录解析，研究输出写入项目。|
|成果|加载时加入工作台适配说明：登记输入、保存实际执行代码和环境、登记输出与复核证据。|
|权限|导入的 `allowed-tools` 仅作为上游元数据保留，不安装新工具、不扩大证据/分析/审查 preset 的权限。|
|nf-core|继续使用现有选择、准备、执行、恢复、解读路径与 Docker 适配器；`kdense-nextflow` 补充开发和排错知识。|
|数据库与 MCP|数据库技能提供方法和脚本；不将技能目录误报成新增且已上线的 MCP 服务。原有 24 类适配器保持独立。|

命令行查看与核验：

```sh
science-workbench skills --source kdense
science-workbench skills search '单细胞 质控 聚类'
science-workbench skills search '统计分析' --source kdense
science-workbench skills info kdense-scanpy
science-workbench skills verify
```

## 环境状态

本次安装的是技能、脚本、参考资料和资源文件。它不代表 Scanpy、GPU 环境、远程服务或模型权重已就绪。每个技能的 `compatibility` 和正文描述其环境要求；正式执行前检查当前环境和所选版本。互相冲突的依赖使用单独环境，现有 nf-core Docker 镜像不因加入技能库而被重建。

所有技能正文可加载、资源字节一致、宿主协议检查通过，与真实数据分析和科研结论有效性是不同的验收范围。新增技能没有自动触发真实研究任务、批量 API 查询或付费模型调用。

## 来源、许可与更新

原始资源位于 `third_party/kdense/skills/`。索引记录完整 commit、各技能的上游名字和许可元数据，以及 1,887 个源文件的 SHA-256。构建时还与 GitHub 的固定 Git tree 校对 Git blob 哈希；原始字节不变。运行时加载会验证 SKILL.md 哈希，`skills verify` 检查全部登记资源及脚本执行权限。发布包保留上游可执行文件的模式。

保留 [仓库许可证](../third_party/kdense/LICENSE.md) 和技能中的独立声明。上游元数据有时描述相关软件或服务的许可，不能据此推断所有依赖、数据和服务都按同一许可证分发。

上游共 166 项技能，`docx`、`pdf`、`pptx`、`xlsx` 的独立许可明确限制复制和分发，因此没有纳入本包。详见上游 [docx 许可](https://github.com/K-Dense-AI/scientific-agent-skills/blob/065b734670d7d990627dbc06a05b5a99be33f1f1/skills/docx/LICENSE.txt)；其余三项亦各自保留许可入口于索引的 `excluded` 字段。文档处理使用宿主另行提供的工具。

维护者更新时应选择新的固定 commit，通过 skill-installer 复制所选技能，重新核对 Git tree、许可和依赖差异，生成索引并运行宿主集成检查；修改发布包时增加版本。不要只将索引 commit 改成新值，也不要在运行时拉取浮动 main 分支。
