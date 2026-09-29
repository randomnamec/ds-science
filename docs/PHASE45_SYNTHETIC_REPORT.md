# 合成示例报告：设计检查与真实 Python/R 复跑

本报告由开发者根据真实工具记录整理，**不是 DeepSeek 生成的验收报告，也不含真实机制验证**。证据包括原生 DSH 工具事件、不可变设计记录和两种语言的真实 kernel 回执。

## 元数据检查

四个合成样本分为 control / treatment，每组两个独立合成生物单位，两个批次在两组间交叉分配。单位 `a.u.`，物种声明9606。这只是测试输入，不是人体数据。

三个可选领域目录（oncology、single-cell、transcriptomics）均通过原生工具加载。正常 oncology 记录为 `record-d0b1299d-5449-42f0-825a-02f21804a2d1`，状态 `CHECKED_LIMITED`。这个结果不证明样本量充足、效应有意义或方法得到专家认可。

将重复层级声明为 CELL 的负例实际生成 `record-73b26ffb-185e-4363-a07c-da4ddb19b339`：`NEEDS_CORRECTION`、`PSEUDOREPLICATION`，定位 `replicate_level`。浏览器真实卡片显示“技术孔或单个细胞不能直接计作独立生物学重复。”该负例不能晋升成可接受的方法版本。

实际 MethodRevision `record-1225b65f-7e01-4e8f-a4d7-d92775bf296b` 后有新的确认性声明修订，保留 previous_id 与修改理由；旧版本逐字不变。修订仍明确 `preregistration=NOT_ESTABLISHED`、`scientific_review=NOT_ASSESSED`、`execution_permission=NONE`。完整链在 `audit/phase4/latest-host.json` 指向的原始结果中。

## 合成计算分区

另外一份既有12行合成 CSV，经核心 `.14` 已审 analysis recipe 运行，与上述四行设计元数据是不同的测试数据。Python 与 R 都产生汇总表和 PNG，再在干净内核和目录中复跑。原始/复跑共4个真实执行；两语言均为 control 均值100、treated 均值70、差值−30。数值容差沿用 `atol=1e-10`、`rtol=1e-8`；图像核查尺寸、结构及绘图数值，不要求 PNG 字节相同。

持久内核请求成功有真实 reply/idle 依据；`kernel_process_exit_code=null`，没有伪造进程退出码0。Python 日志保留 OMP 临时文件大小 warning，计算和输出独立核查通过；不把该 warning 隐去。

| 语言 | 实际执行 | 干净复跑 | 图表与回执 |
|---|---|---|---|
| Python | `run-12c70ecc-b428-4d92-b4f6-40a3c4085f7c` | `run-7f31ebbb-1aa2-4e34-8368-d64f1d050599` | [Python 输出](../audit/phase5/examples/python/) |
| R | `run-95d618d7-d662-48d3-bd91-5d8d63e7ec86` | `run-21de3de3-8018-4a95-a458-5c123b2261b8` | [R 输出](../audit/phase5/examples/r/) |

![Python 合成计算图](../audit/phase5/examples/python/plot.png)

![R 合成计算图](../audit/phase5/examples/r/plot.png)

这些差异是人为构造的数据属性，不是公共文献证据或生物学效应。没有本轮实时公共检索、真实模型作者、原始证据 Reviewer 或新的模型 ClaimRevision，因此不用于提升 Phase3B 科学验收。
