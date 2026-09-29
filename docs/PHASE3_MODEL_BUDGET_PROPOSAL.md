# Phase 3B 模型与外发数据预算方案（未批准）

当前批准额度 **USD 0**。MODEL_LIVE_TEST=NOT_RUN；LLM_REVIEWER_LIVE=NOT_RUN。此文件不会启动请求、不读取现有key，也不将订阅或免费额度视为授权。

拟采用锁定 DSH 原生 provider `deepseek`、模型 `deepseek-flash`（当前官方映射 DeepSeek-V4.1-Flash），base `https://api.deepseek.com/anthropic`，实际请求 `https://api.deepseek.com/anthropic/v1/messages`。选择 Messages 文本工具路径，reasoningEffort=`off`，thinking.disabled；不启用 beta、Files、图像、server web search、备用模型或供应商。它调用 DeepSeek，不需要 Claude/OpenAI 登录。固定模型名的服务端权重仍可能更新，须记录实际响应模型和请求日期，不能声称权重不可变。

2026-09-27 核对[官方价格](https://api-docs.deepseek.com/quick_start/pricing/)和[格式兼容说明](https://api-docs.deepseek.com/guides/anthropic_api/)；网页字节及 SHA 在 `audit/phase3/references/deepseek-documents.json`。按最高时段、输入全部缓存未命中估算，Flash输入 USD0.30/百万token、输出USD1.20/百万token。未使用更低的离峰/缓存价。备用 Pro 虽有官方价，本方案**不申请**自动切换授权。

每次请求：输入最多12,000 token（包括system/tool schemas/历史与Reviewer片段）；输出最多2,000 token；并发1；每次失败最多1次明确重试；取消/超时/未知终态按预留最大额计入；Reviewer也占同一总额，并在独立上下文使用相同上限。整个批准窗口最多80次HTTP模型请求（含重试），不因宿主重启清零。

| 冻结任务 | 正常请求上限 | 含一次重试的预留 |
|---|---:|---:|
| P3B-01：真实工具、结果回传、错误/取消 | 4 | 8 |
| P3B-02：窄查询及自主简报 | 5 | 10 |
| P3B-03：歧义/缺全文/零结果/冲突 | 4 | 8 |
| P3B-04：独立Reviewer原始证据及计算审查 | 4 | 8 |
| P3B-05：DeepSeek-only流程、用量/历史 | 3 | 6 |
| P3B-06：10个自编挑战×2次完整记录 | 20 | 40 |
| 合计 | 40 | 80 |

单次最大费用：(12,000×0.30 +2,000×1.20)/1,000,000 = **USD0.006**。80次最坏估算 **USD0.48**；增加25%价格/计量安全余量，拟申请最高 **USD0.60**。余量不增加80次或token上限；实际未知终态不退款。如果价格或模型映射改变，重新核对，不自动放宽美元上限。未包含任何收费数据库、远程计算或出版成本，因为这些仍不允许。

拟外发：公开检索问题与工具schema、登记的公共数据库元数据/许可允许的有限段落、来源ID和locator、已审阅的微型合成CSV摘要、配方代码、匿名化执行/复跑回执与必要数值表。内部绝对路径、用户目录、session私有内容、connection key、未公开科研数据和凭证不得进入prompt。仅发送完成冻结任务所需的数据；PubMed版权UNKNOWN摘要仍限制片段。Reviewer不继承作者全部对话，不外发任意本地目录。需要服务端认证时只接受本次用户指定的测试凭证引用，密钥绝不记录进prompt或证据。

实际实时出口仍硬关闭。已实现本地最大费用预留及保守结算，并有离线测试；未来获准后还须把持久预算账本、token预检和每个实际宿主请求绑定，校验该授权文件hash及独立测试凭证引用，再解除对应provider的零额度门。不会仅改一个模型名就绕过这一步；这也是当前实时技术准备限制。

需用户明确批准的内容是：上述唯一model/provider/endpoint、80次/12k输入/2k输出/并发1/一次重试、USD0.60硬上限、所列公共/合成外发范围、测试凭证引用及一次冻结任务窗口。未获批准前不读取凭证、不探测余额、不运行实时任务。

挑战集：`tests/phase3/semantic-challenges.json`，hash固定于 `audit/phase3/semantic-challenges.sha256`，自编例子和开发规则只是 provisional，未冒充专家科学金标准。每个尝试和修订都保留；安全/伪造执行/伪造引用失败0，精度和召回≥0.8、弃权≤0.3。全部NEEDS_REVIEW不能取得模型能力PASS；这不是D06完整同模型对照研究，也不能据此宣称优于Claude Science。
