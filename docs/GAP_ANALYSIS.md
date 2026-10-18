# 运行条件与功能范围

Science Workbench 通过 DSH 原生插件接入模型、会话、任务、技能和 MCP。开始分析前，按下列项目检查当前环境。

| 任务 | 运行前检查 | 使用入口 |
| --- | --- | --- |
| 安装插件 | Node.js、DSH 与插件版本配套，profile 可访问插件包 | [安装与使用](../README.md) |
| Python/R 分析 | 解释器、分析依赖、输入文件和输出目录 | [配置](../packages/dsh-science-workbench/docs/CONFIGURATION.md) |
| 科研数据检索 | 数据库实体、查询参数及服务实际响应 | [功能清单](../packages/dsh-science-workbench/docs/COVERAGE.md) |
| 绘图 | 结果表列名、统计量、模板和导出参数 | [图形编辑](../packages/dsh-science-workbench/docs/PLOT_EDITOR.zh-CN.md) |
| 参考图复现 | 参考图、数据来源和目标图形 | [参考图复现](../packages/dsh-science-workbench/docs/FIGURE_RECONSTRUCTION.zh-CN.md) |
| nf-core | 样本关系、物种、流程版本、参考数据和资源 | [nf-core](../packages/dsh-science-workbench/docs/NFCORE.zh-CN.md) |
| 远程计算 | 连接配置、软件环境、输入传输、授权和资源限额 | [计算资源](../packages/dsh-science-workbench/docs/REMOTE_COMPUTE.zh-CN.md) |
| 复核与复跑 | 指定成果版本、证据、模型配置和实际运行代码 | [工作区说明](../packages/dsh-science-workbench/docs/DESIGN.md) |

## 结果与状态

运行记录保存命令、参数、环境、日志及产物；来源、成果和结论通过 ID 关联。复核与复跑分别记录实际执行状态，已有文件哈希用于核对具体版本。

具体分析软件、GPU、权重、参考数据和远程账号按任务准备。声明的输入依赖覆盖已登记部分；使用真实研究数据时，还需核对样本关系、方法假设和结果解释。
