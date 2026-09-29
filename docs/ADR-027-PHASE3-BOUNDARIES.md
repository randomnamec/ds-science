# ADR-027 — 公共检索、只读证据与默认关闭的模型路径

日期：2026-09-27。状态：已实施；实测状态见 Phase 3 结果，不以 ADR 替代测试。

继续固定 DSH 0.1.7-rc.2 / 477b4f420553e8a52c2fbccc464d7561b239c443 与原生插件入口。Python/R 环境复用 Phase 2 锁定 prefix 的只读内容；新宿主、DSH_HOME、项目、临时目录、HTTP 额度账本均位于 Phase 3 独立目录。没有更改生产环境。

SQLite 的原始历史辅助失败仍为 UNKNOWN：Phase 2 没有留下可核对的原始 stderr。有限复测在系统 SQLite 3.43.2 的只读 WAL/无 sidecar 条件下重现失败；产品固定 SQLite 3.53.4、事务、故障恢复与应用链接检查通过。不能把这一条件重现写成历史根因确认或修复。证据：`audit/phase3/sqlite/conclusion.json` 及完整失败/复测矩阵。

研究记录新增 schema 3.0、数据库 user_version=3，创建独立研究事实/链接/缓存表；链接使用组合外键。保留科学执行 schema 2.0 和 ADR-020 的持久请求语义，不改写旧记录、不伪造退出码。迁移测试比较旧表每一行，完整性检查和外键检查分别进行。未来打开高于支持版本的库必须拒绝。

公共 HTTPS 使用独立可回收进程，固定来源与操作、TLS hostname、严格路径/参数、只读 GET、有限重试；网络权限与合成计算权限分开。200 次 HTTP 尝试/60 MiB 解压后字节/5 MiB 每响应/5 次全文/1 请求每秒/串行/30 秒/最多2次重试；失败、重定向和不确定终态计入额度。持有排他账本 lease，重启对不确定请求按最大字节收费。该“收费”是本地额度记账，不是金钱支付。

本机系统与显式 UDP DNS 都返回 198.18/15 假 IP；不扩大 SSRF 放行范围。附加固定 Google Public DNS HTTPS JSON 解析，仅允许三个已注册来源域名，以8.8.8.8为公网引导，TLS校验dns.google。该解析也计入同一HTTP额度。来源连接仅使用经过验证的公网IP，SNI/证书仍为原始域名。不修改系统DNS或代理。依据：https://developers.google.com/speed/public-dns/docs/doh/json 。冻结计划补充：`audit/phase3/DNS_PLAN_ADDENDUM.json`。

PMC 采用当前 OAI `https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/`。先 `pmc_fm` 核验逐篇许可，再 `pmc` 取有许可正文。ID转换使用 `/tools/idconv/api/v1/articles/`。不沿用2026年8月迁移前批量下载路径，不抓取出版商网页。PubMed保存元数据和最小摘要片段，全文版权UNKNOWN不视为许可；UniProt按CC-BY-4.0标来源。产品发行包不包含真实API内容快照。

锁定源码实际自带 DeepSeek **Messages** 适配器。冻结计划 P3A-18 的“DeepSeek/OpenAI-format”措辞经源码与当前官方文档校正为原生 Messages 主路径；测试强度与范围不减少。主候选 `deepseek-flash`，base `https://api.deepseek.com/anthropic`，线请求 `/v1/messages`，reasoningEffort=`off`→thinking.disabled；不启用 beta、图片、Files、server tools或备用provider。格式兼容不代表依赖 Anthropic/Claude 登录。依据：固定源码 packages/llm/llm-deepseek/src 与官方 https://api-docs.deepseek.com/guides/anthropic_api/，文件快照见 audit/phase3/references。当前API忽略tool_result.is_error，因此错误也必须明确写入工具结果文本。

模型门拦截宿主 llm/stream；默认批准额度0、非测试provider拒绝，外部模型网络还被宿主OS策略拒绝。Reviewer只通过宿主llm服务发一个独立上下文请求，不另建Agent主循环。脚本响应仅为协议fixture，不能写入SUPPORTED科学认证；记录保留实际提供的原始片段、代码/回执/表格/复跑定位、输入hash、provider/model/request ID及fixture标记。六类真实模型测试继续NOT_RUN。

无关语义不能凭DOI、关键词或总分签发verified。引用完整性、数值/结构规则和语义评估分别记录；规则不能判定的方向、因果或条件进入NEEDS_REVIEW。来源文本始终不可信，报告使用转义文本，浏览器CSP不允许脚本/外部资源。只读历史不会刷新来源或执行模型/内核。当前计算依然仅已审核合成recipe和有界参数；不声称强同UID恶意代码隔离、硬内存上限或科学机制已验证。

## 收尾预算修正：0.3.0-phase3.12

最终覆盖检查发现旧 .11 的 evidence_spans=20 仅写入计划。新增独立边界测试在已安装 .11 上真实复现第21个片段被接受；初版测试 fixture 缺 entryType 的失败也保留。修复为 SQLite 事务内按 task_id 计数、幂等重试不扣新额度、越额不改revision。新片段增加可选schema字段 task_id；旧schema3.0记录不改写，旧无任务片段不追溯计入新任务。合成片段必须显式指定任务，公共片段可从查询推导，缓存归属需查询回执支持。五种模板显式区分步骤，补齐 background 关系。源schema2.0不变。新 .12 安装包需要再次通过必要回归；不以 .11 的旧通过替代。
