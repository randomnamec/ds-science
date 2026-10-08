# 已知边界与未验收项目

候选在声明的本地 Linux/DSH 环境可使用；不是生产稳定发布。所有逐项 NOT_RUN 都保留在验收表，不隐藏为全部 PASS。

- 没有真实收费 provider 科学内容验收。原生独立请求协议测试为 MOCK；真实模型调用 0，实验与独立人类评审 NOT_RUN。没有使用旧实验剩余预算或扫描密钥。
- 原生工作台服务针对包含 @deepseek-ai/dsh-web-app 的 profile，依赖真实 webServer/connection；纯 CLI 环境可运行 doctor/软件检查/复跑命令，但无 Shiny UI，不宣称该 host 配置已验收。
- 服务器同源 HTTP/资源/WebSocket 在本机 headless 浏览器通过；跨电脑 HTTPS、外部反向代理/TLS、其他操作系统和物理设备未测。Shiny 依赖真实 R UI 环境；不附带 R/Python/模型或依赖安装器。
- 所有 20 类图形在两种语言真实运行，但 fixture 是受控的小型 JSON 数据。矩阵为预处理输入；不提供任意 raw counts 差异 GLM/批次协变量、复杂 Cox 公式、categorical reference、自动训练/验证切分，也不宣称全功能 Seurat/AnnData/ComplexHeatmap/clusterProfiler/fgsea 替代。
- GSEA 实现是基因标签置换 preranked 算法，不是 phenotype permutation 或 fgsea multilevel；当前最小精度为 plus-one p，置换次数受参数和运行时间限制。GO/通路来自用户固定基因集，不自动联网建立可变数据库/ID 映射。物种、标识和基因集版本是固定输入元信息。
- 469 个可编辑 type-key/语言均有声明控件，条件参数标注适用条件；不是所有库函数参数，也没有对 938 行逐个浏览器点击。图像字节跨字体/设备可能不相同，科学数值容差单独验收。
- 科学变化准确回退 FULL_RECIPE_RECOMPUTATION，尚无最小节点执行器。新结论/报告由作者基于新结果登记；后端失效和当前结果依赖约束阻止沿用旧 PASS，不自动生成新的生物学结论。
- inline 图形输入上限 8 MiB、成果 32 MiB；大文件采用既有清单/运行链路，尚无通用分块大矩阵绘图 recipe。未完整哈希的原始 FASTQ 身份强度按 nf-core plan 的文件 stat/采样/完整哈希实况说明。
- 新 Docker 镜像构建的三种引导选择有终端和不可覆盖 tag 约束；本轮使用已有固定镜像，未下载/构建新候选镜像，最新 nf-core 基础镜像 API 兼容需实际环境验收。
- 版本解析静态覆盖直接 imports/library 和字面量 CLI；动态加载、bash/shell 直接执行、远程集群和未登记软件不能被本插件完全拦截。公开边界不等于已绕过主 science_run/Shiny/plot/nf-core 的管理门。
- PyPI requires_python 和 Bioc release 只是元数据兼容，不证明 wheels/ABI/API。Java 适配器目前查询 LTS 主版本；nf-core CLI 版本排序为数字稳定 tag 子集，并非任意非标准 tag。Python 常规发行包使用完整 PEP 440 稳定规则。Bioc stable config 本次 403，因此失败状态不宣称最新版。
- 旧 profile 的显式关闭保留，旧 preset 用专用兼容 profile 恢复；没有自动批量改用户保存历史。用户真实旧只读会话恢复 NOT_RUN。0.9.6 没签名的旧 nf-core plan 使用原安装恢复或在新独立目录重新冻结，不能直接绕过新门。
- 自动复核保留 V2 包大小/结论数量/轮数与任务总预算。长报告可能只覆盖 12/25 等；支持后续受限复核，但不自动无界分批。二进制图像只记录未视觉审查；METHOD_V1 文本 >16000 字符预览会标记截断。
- 敌意代码的网络隔离、所有传递依赖闭包、第三方 API 长期可用性未由本次工程验收证明。安装校验仅证明本包文件和已声明直接宿主入口，不宣称完整系统供应链验证。


## 0.10.0-dev.5 Figure Intelligence 范围

- 分解和语义工具保存结构化作者/模型解释，不实现独立自动视觉模型、OCR/PDF 区域提取或通用像素边界检测。没有已执行的可信视觉模型路径，visualInspection 保持 NOT_RUN；普通浏览器看到图片不算模型视觉检验。
- 原生 20 类型映射限现有算法与固定输入合同；EXACT 不支持任意 Seurat/Scanpy/DESeq2/fgsea/ComplexHeatmap 全流程。科学自检查 PASS 仅是明确声明配方和实际基准数值等价，独立语义支持/生物学有效性另记 NOT_RUN。
- 多 panel 保存整体布局/順序，Shiny 显示对比及 deferred panel；整图共享图例、复合轴/annotation 和统一 PNG/PDF 合成导出仍 deferred，结构验证保持 UNRESOLVED。
- additional geometry 仅可解释、数据需求和候选库，不是已渲染支持。机制插画仍走 illustration/composer。
- 来源解析复用匿名公共 connector，限元数据/固定证据；未进行任意真实论文→大型公开数据下载的端到端验证。exact ID 关系不证明生物学队列匹配，变换和样本身份须另检查；失败不是不存在。
- 近似取点是明确选取 PNG 像素的轴标定及误差传播，不是自动曲线/文字识别。近似 lineage 只覆盖已声明 artifact 依赖；不能验证外部有意剥离所有标签/依赖的数据。KM/ROC 曲线不重造患者/分类记录。
- supplied differential statistics 与 fixed embedding 允许可审计重画，但原检验/embedding 算法为 NOT_RUN；科学参数不可从它们被重新发明。
- AUTO 是明确来源生态或 Python 推荐，执行依赖交给原软件门；缺少解释器/库不会静默换算法或安装共享环境。既有图保留原生语言。
- 修复上限计自动重建配方尝试；后续人工 Shiny 调参保留原手动工作流。没有循环到视觉 PASS；scientific repair 仍需显式重算。
- 新测试使用确定性生成数据与已知参数，非真实论文或真实实验。实际 R/Python/浏览器成功不提升 MOCK 官方版本响应、MOCK reviewer 内容、视觉模型/独立领域验证或跨机器部署为 PASS。跨电脑 TLS、真实收费模型/独立人类研究者和任意旧用户会话续接未测。


## 0.10.0-dev.6 计算与权限范围

- 真实 SSH、Slurm、个人 Colab 登录/GPU/长运行/中断/回收/运行时重启、R、跨设备本机桥接均为 NOT_RUN；源码/模拟合同不能换成 LIVE_PASS。当前 Colab 缺少经审查的真实浏览器工具与硬执行能力，默认拒绝计算；提交在代码中禁用，配置布尔值不能冒充真实硬执行能力。
- 本地 CPU 采用继承核集合与 seccomp 禁止扩展；MemoryMax 配合禁用 swap，启动时读取真实 cgroup 值。没有用户级 cgroup/namespace/libseccomp 的环境拒绝，不回落宿主执行。
- 磁盘只有额度准入/收集，费用只有拒绝正预算/付费后端；没有磁盘配额、GPU 设备隔离或费用计量，要求这些硬约束的项目拒绝。真实磁盘满不在本轮通过填满宿主验证。
- 旧宿主持久 Python/R execute 关闭，science_run 使用冷隔离作业。跨步骤变量改用显式 artifacts；这是兼容变化，不能称旧交互内核语义已完整回归。图形与分析结果/Apply 语义保留。
- 远端安装、主机信任、节点隔离与签名密钥配置须有实际授权。SSH 只接受经审核配置快照，首轮拒绝任意 Include/Match/ProxyCommand。Slurm 需节点支持隔离以及持久 job_comment 归属证据。
- 远端 R/Python 环境固定探测覆盖声明包与解释器；完整传递依赖/ABI/任意容器和 GPU 不在验证闭包中。运行时目录需可信管理员审核为专用、无凭证且不混放其他科研项目。
- 无通用 checkpoint/resume、Apptainer 或公共远端 Shiny 部署。所有不支持的恢复明确 UNSUPPORTED，没有无限重新提交、跨后端数据转移或 Colab 保活。
- 受管执行与认证授权卡进入真实代码，但宿主 bash/普通 MCP、显式用户 CLI/replay 仍可在插件之外执行。整个 Agent 的不可绕过验收与独立第三方安全审计为 NOT_RUN。
- 科学审查状态保留 NOT_RUN；安全代码复查、OS 受控故障和数值/渲染回归不替代独立领域验证。实际日志与待完成清单见仓库远程算力实施报告。


## 0.10.0-dev.7 独立复核范围

- 完成的是两个独立上下文的 AI 安全/科学代码与受控计算复核，不是独立人类研究者或第三方安全认证。初审缺陷与修复复核分别保留，真实远端/账户验收不改变。
- 断网撤销保存待同步状态，已接收任务可能继续运行，不能承诺即时远端停止。重连后须核验远端确认和资源终止，有限重试耗尽等待人工恢复。
- 远端完整内容、实际依赖查询和冻结作业需要分别分类与限定 upload 授权；授权缺项会阻断远端 plot/version 环节，不自动放宽策略。
- 图稿复现含有界日志尾部及所关联计算快照，缺少旧证据会明确 unavailable。大工件仍可能只有远端引用，不承诺离线完全复跑。R 未中心化缩放修复可能改变旧数值，需要明确重算。


## 0.10.0-dev.8 未知提交范围

- dev.7 封包复核发现资源预留竞态，保留包和REQUEST_CHANGES记录；dev.8修复采用签名关闭准入、同一每作业锁与迟到拒绝。
- 缺少已签关闭证明、目录存在但owner缺失、锁/调度查询失败时保留预留待人工恢复，不自动重复提交。Slurm共享scratch必须实际核验跨节点锁语义；本地flock不证明真实站点通过。
