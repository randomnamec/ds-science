# Science Workbench 0.6.0 · 科研插件交付

> 本页保留 0.6.0 的交付与验收。当前 0.7.0 新增 nf-core 技能，见 [最新交付](NFCORE_SKILLS_DELIVERY.zh-CN.md)。下文源码、配置与覆盖矩阵链接指向当前源文件，0.6.0 验收链接指向历史快照。

已将用户提供的 Claude Science 0.1.53 安装包做静态逆向，并据此独立实现一个 DeepSeek Harness 原生科研插件。交付包含可安装的 `.tgz`、完整源码、29 项科研技能、24 类公开数据连接器的 52 项操作，以及可实际运行的研究工作区。

- [安装包](../dist/dsh-science-workbench-0.6.0.tgz)
- [六项原则的实现与操作合同](../packages/dsh-science-workbench/docs/SIX_PRINCIPLES.zh-CN.md)
- [源码与快速入门](../packages/dsh-science-workbench/README.md)
- [环境、权限、MCP 与模型设置](../packages/dsh-science-workbench/docs/CONFIGURATION.md)
- [完整设计对应与能力边界](../packages/dsh-science-workbench/docs/COVERAGE.md)
- [原始逆向分析](CLAUDE_SCIENCE_0.1.53_DESIGN_STUDY.zh-CN.md)

## 研究者现在可以做什么

六项设计思想已落实到具体操作：

|原则|当前操作|
|---|---|
|成果为中心|从成果卡查看输入版本、代码、环境、批注与审查；将下一步问题固定到此版本|
|计算状态持续存在|查看最近变量快照，接管 Python/R 内核，用原变量执行自己的代码，再交还助手|
|流程随复杂度展开|小任务直接完成；复杂任务形成计划，远程或付费操作使用有范围的授权|
|专业能力按需组合|三类专家共用 29 项技能与运行时，分别限制证据检索、分析、审查的工具|
|审查有生命周期|作者声明修复仅进入待复核；明确的后续证据检查才能关闭问题|
|控制落到对象|版本批注、会话与资源范围授权、真实会话分支、中断控制和持久任务账本|

批准绑定会话、计划内容、资源、声明的输入输出、调用次数、时限和有效期；外部端点还绑定目标工具与参数哈希。用户接管期间，助手的该内核运行、重置和软中断工具被拒绝。新的会话分支使用冷内核且共享工作区文件，保留成果起点；它不会自动发起模型调用。宿主重启后，记录仍可恢复，内存变量不会冒充已恢复。

从研究问题开始，按需加载文献、图表、单细胞或结构模型技能。公开查询会保存原始响应及来源。Python/R 可以在会话内连续计算，输出会成为带版本、代码、环境和输入链接的成果。用户在工作区查看图表、下载可编辑文件、添加版本批注、批准复杂计划和编辑项目记忆。

独立复核通过用户配置的 DSH 原生模型 provider 发起，使用单独上下文，不携带作者聊天记录，也没有执行工具。作者标记修复后必须由后续审查明确确认，才能将发现改为已解决。复核默认关闭，可在配置中启用。

长计算使用 DSH 的原生 jobs。Python 软中断可保留变量；完整取消会关闭内核。下载的复跑包包含实际提交的单元与声明输入，可以在新目录执行并比较输出。SSH、Slurm、Modal 和模型端点有对应技能与任务记录接口，执行仍使用用户配置的原生工具和账号。

## 安装与体验

本版验证的宿主是 **DeepSeek Harness 0.1.7-rc.2**，Node.js ≥24。安装到已有的 profile，例如：

```sh
dsh plugin --profile web add /absolute/path/dsh-science-workbench-0.6.0.tgz
dsh --profile web
```

选择 **Science · 科研工作区**。先用 [十分钟示例](../packages/dsh-science-workbench/examples/README.md) 测试自己的 Python 环境，再处理研究资料。R 需要 `jsonlite`。大型模型的权重与 GPU 环境不包含在这个小型插件包内。

测试安装已经在本机的独立 `workbench` profile 中完成，且安装后的 57 个文件均与发布清单一致。测试 profile 只启用离线模型夹具；它不用于真实 DeepSeek 科研能力评估。

## 实际验证结果

|验证范围|结果|证据|
|---|---|---|
|核心存储、版本、范围授权、复杂度分流、修复确认与恢复合同|15 项通过|[测试输出](../audit/workbench-history/0.6.0/unit-tests.txt)|
|DSH 原生宿主|31 项通过|[宿主报告](../audit/workbench-history/0.6.0/native-host.json)|
|六项原则新增宿主与浏览器操作|33 项通过|[集成报告](../audit/workbench-six-principles/integration.json)|
|重启后的变量状态、接管、版本、任务与真实分支恢复|7 项通过|[重启报告](../audit/workbench-six-principles/restart.json)|
|真实浏览器|认证页、图像加载、分类过滤、记忆确认/重载、窄屏布局通过|[浏览器报告](../audit/workbench-history/0.6.0/browser.json)|
|公开连接器|沿用 0.5.1 有日期探测：24 类各取 1 项读取；23 成功、ZINC 失败，本轮未重测|[逐项响应状态](../audit/workbench-history/0.6.0/public-connectors.json)|
|实际复跑|合成 CSV → Python 汇总，在新目录复跑后输出字节一致|[宿主报告中的 clean-directory replay](../audit/workbench-history/0.6.0/native-host.json)|
|正式发布包安装|57 个文件逐一校验一致|[安装核对](../audit/workbench-history/0.6.0/release-install.json)|
|真实 DeepSeek 研究质量、GPU 推理、远程作业、独立用户试用|NOT_RUN|不由离线夹具、HTTP 成功或哈希一致替代|

31 项宿主检查包含真实 Python/R 执行与持久变量、原生 MCP 往返、原生 skill 加载、工作区越界拒绝、失败与缺失输出处理、计划批准与伪造请求拒绝、独立 reviewer 协议、软中断、完整取消和新目录复跑。复核协议通过只说明工程接线与状态处理正确，不说明模型对真实科学问题判断正确。

## 覆盖深度

44 项设计证据中，20 项直接实现，17 项使用 DSH 的适配实现，6 项部分覆盖，1 项未纳入。具体差异逐项写在覆盖矩阵。所有 29 项参考技能都有对应的原生 SKILL.md；它们是可用的方法指南，而不是已经部署并验证的 29 个科研模型。

没有重做全部分子/显微/单细胞专用查看器、完整 Jupyter Notebook 前端、后台书签和远程守护进程。本版已有内核接管与代码执行面板。24 类连接器的深度也不同，表中只列出实际实现的操作，不把同领域替代接口算成原私有 MCP 的逐函数等价。

文件权限继承 DSH，会话可写范围由宿主决定。插件记录显式输入依赖，不能保证捕捉到代码所有隐式文件或网络读取。精确字节复跑是工程验证；生物学正确性、统计设计和实验可重复性仍需对应证据。

## 示例与文件校验

这张图来自真实 Python 执行，使用构造的演示数据，保留每个观测点和均值线：

![构造数据演示](../audit/workbench-history/0.6.0/demo/group-comparison.png)

[可编辑 SVG](../audit/workbench-history/0.6.0/demo/group-comparison.svg) · [工作区截图](../audit/workbench-history/0.6.0/demo/workbench.png) · [窄屏截图](../audit/workbench-history/0.6.0/demo/workbench-mobile.png)

[用户接管与成果续接界面](../audit/workbench-six-principles/workbench-desktop.png) · [接管面板窄屏截图](../audit/workbench-six-principles/workbench-mobile.png)

安装包 SHA-256：

```text
06fd6a689f692158caa092f63443547294a7077177e5bc015b6a667398b7d4ab
```

57 个发布文件的哈希和构建检查见 [清单](../audit/workbench-history/0.6.0/package.json)。0.5.1 发布包与验收快照、旧的 Phase 3B 账本和失败结果均保留；本轮没有调用真实 DeepSeek 模型或使用原预算继续运行。
