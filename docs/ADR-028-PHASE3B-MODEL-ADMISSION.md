# ADR-028：Phase 3B 费用准入、外发投影与关闭的 live 通路

## 2026-09-27 补充决定（以下历史结论不覆盖）

用户明确补充唯一引用 `env:DSH_SCIENCE_DEEPSEEK_API_KEY`，并允许以官方容量建立输入上界。本轮不重批、不重置 USD 0.60；原授权、方案和六类冻结计划哈希不变。原 schema1 grant 不覆盖，以 `CAPACITY_METHOD_ACTIVATED` 追加记录引用补充授权、价格与协议字节哈希。原输入 12,000 是计划尺寸，不能宣称已证明；新的准入采用官方 1M 容量的保守解释 1,048,576 token，仍只允许原批准的 2,000 输出 token、thinking.disabled、native Messages 文本和普通工具。没有 Images、Files、beta、server web search、其他模型、模式或付费组件。

按最高时段、缓存全部未命中价格，输入 300 nanoUSD/token、输出 1,200 nanoUSD/token，单次预留 316,972,800 nanoUSD。S+U+R+next 同时受原 480,000,000 正常计划和 600,000,000 总额约束，不承诺原来“80次最坏合计0.48”的估计成立。完整可信 usage 才可结算并释放差额；取消、断流、进程终止和终态未知保留完整预留。单个未知请求可能使后续请求无法准入，不缩减必需测试换 PASS。没有账户账单或账户硬封顶核对。

锁定宿主的实际 `DeepSeekAdapter` 负责序列化并由原生 Agent loop 执行工具。产品适配层只登记 native provider、限制上下文、投影允许数据和接入传输门，没有另建 Agent 循环。最终 HTTP body 字节、endpoint、provider/model、协议、max_tokens、case/role/session/logical request 组成持久绑定。预留、绑定、一次性消费记录先于网络发送；请求发生变化或消费重复即拒绝。上游 provider retryPolicy 明确 maxRetries=0，不依赖 SDK 默认值。未登记辅助/压缩请求关闭；Reviewer 使用新上下文且 tools=[]，计入同一账本。

认证组件独立进程持有密钥，使用原官方 HTTPS endpoint、标准 TLS 和 redirect:error。宿主只持有 Unix socket；Python/R、工具与浏览器不继承 key。仅本地 launcher 的认证模块可以解析指定 env 引用，或在真正控制终端确认关闭 ECHO 后使用 getpass；无 TTY、无法关闭 ECHO、getpass 回退均停止。密钥经匿名管道进入认证进程，不进入 argv、文件、日志或产品包。这里只承诺进程内存生命周期隔离，不声称语言运行时安全擦除内存或抵御同 UID 恶意代码。

真实安装后的 localhost HTTP 接收端测试保留原生序列化、准入、SQLite 和宿主，只替代服务端响应，使用合成认证值和独立 OFFLINE_TEST_DOUBLE 账本。测试确认 body 哈希相同、预留先于接收、拒绝路径零接收、三种角色共账本、无隐式重试、取消/断流/认证进程崩溃恢复，以及真实工具调用和回传。独立 Reviewer 从实际合成执行读取代码、回执、表格和复跑记录，其输出仍标 NATIVE_HTTP_FIXTURE_REVIEW / NOT_ASSESSED。首次官方调用的前置条件是这些本地事实、有效原授权、凭证就绪及剩余额度，不要求先有官方成功证明。

当前真实测试 key 未配置，官方模型/Reviewer 仍 NOT_RUN。最终安装包、逐项结果和唯一启动命令见 `docs/PHASE3B_SUMMARY.md`。本段取代下面关于“引用缺失/不能建立完整输入上界/尚无实际传输绑定”的历史现状；下面保留为原决策历史。

状态：IMPLEMENTED_OFFLINE / LIVE_BLOCKED。本轮用户明确批准总额 USD0.60；原预算方案内容及哈希保留，不把其历史“未批准”状态当作本轮拒绝授权。授权的唯一主路径是 deepseek / deepseek-flash / https://api.deepseek.com/anthropic/v1/messages / thinking.disabled。没有具体测试凭证引用，不查找全局 auth 文件，不读取真实密钥。

金额采用整数 nanoUSD：输入每 token 300、输出 1200；最高时段、缓存未命中。80次×(12000×300+2000×1200)=480000000 nanoUSD；正常计划额度0.48，总批准0.60，余量不是新增请求次数。`model-budget.mjs` 用 SQLite schema_version=1 保存不可变 grant 哈希、请求和追加事件；BEGIN IMMEDIATE、synchronous=FULL、唯一 logical_id/attempt 保证多进程预留原子性。R 为活动预留，U 为未知终态预留，S 为可信 usage 按最高价计算的估算；S/U/R 不重复。收到真实使用量超出预留时持久保存实际估算与违规标记并冻结后续准入，不把差额丢弃。没有账单核对，不能标计费确认。

一个进程的活动预留排斥其他请求；仅在持有者 PID 已死亡时，恢复将 R 转 U。PID 复用会保守阻塞，不能据此退回费用。401/403、余额拒绝、不支持参数/模型、断流、取消和超时不自动重试；只有预登记429/503允许最多一次、单独计账。开发测试使用显式 OFFLINE_TEST_DOUBLE 的独立账本；真实授权账本 mode=AUTHORIZED_BUT_BLOCKED，拒绝 reserve。它不能因重启/重装/新用例重置。SQLite 文件访问依靠本机可信测试目录；不宣称抵御同UID恶意篡改。

该实现是经过测试的准入组件，**尚未与真实凭证解析、请求全序列化 token 上界和网络出站完成端到端绑定**。没有真实网络模型调用，也没有自称已完成该绑定。原生 `llm/stream` 仍在 provider 前拒绝所有非指定 scripted provider。旧 ModelBudget 类仅保留历史离线 fixture 兼容，不是生产准入器。模型资料不因预算获准而自动解锁。

`model-outbound.mjs` 是有类型的材料准备接口，拒绝额外字段，使用逻辑 ID、必要片段和两个已审核 analysis 配方的实际哈希；Reviewer 请求不继承作者历史且 tools=[]。自由文本中的路径/凭证模式检查只是有限附加检查，不是通用隐私检测或可信来源认证。真正 live 前还必须将原始登记证据投影到该接口，并证明 transport 全程只接受批准材料。当前 scripted reviewer 的本地原始 bundle 是审计材料，不能直接外发。

新的 runtime-challenges.json 使用 opaque case ID，没有 expected、错误类型名、阈值或评分代码；scoring-private.json 和 score.mjs 不装入产品。旧 future harness 原先把完整挑战对象交给 harness，现改为 runtime 投影；所有评分逻辑只在独立开发评估侧。自编标签仍为 provisional，不是专家金标准。两个重复批次预先冻结，不反复抽样择优。

科学执行回执沿用 ADR-020 和 schema2.0，持久内核成功仍要求真实 reply/idle 与成果提交，退出码保持 null。没有为模型状态改写执行成功语义、旧回执或原34项。

证据：docs/PHASE3B_TEST_PLAN.json；audit/phase3b/offline/；audit/phase3b/runtime-boundaries.json；audit/phase3b/MODEL_BUDGET_LEDGER.json。限制与最终状态见 PHASE3B_SUMMARY.md。


## Phase3B 补充授权下的修复续行（2026-09-27）

用户在当前对话明确批准指定第18笔人工核账、修复调用重新分配及公开输出格式。对照旧.9包、身份、金额、原账本和附件后，追加批准/核账/释放三事件，一次性释放USD0.316972800。原UNKNOWN行、usage=null、历史事件和18个请求槽位完整保留。不是供应商账单确认，不扩展为其他U的自动释放规则。

原USD0.60、正常USD0.48、80条记录和完整容量预留不变；补充授权激活作为独立事件。新请求绑定case/role/task/sample/repetition/config；旧case限额仅对带有效补充身份的新修复调用放宽。修复配置公开五个assessment枚举和必需JSON字段，金标准与评分器仍不外发。

产品从.10修至.14：Reviewer空证据与缺复跑拒绝；原始JSON指针定位保留；工具参数和结果说明补全；新增research schema3.1支持真实审查记录，schema2.0和历史3.0不改；报告和界面不再固定宣称模型未运行。首次.11的schema连接错误、.12的定位拒绝及浏览器选择器失败均保留；修复后当前包真实安装、工具/内核、ReviewRecord、新ClaimRevision、重启浏览器、卸载重装通过。模型响应是明确标记HTTP替身，这些是工程证据。

新启动器按冻结配置和持久任务状态续行；完成/失败/不确定任务不自动重发，取消最后执行。官方修复验收尚未开始：当前准备检查PASS，获批认证组件在非交互环境返回CREDENTIAL_REQUIRES_LOCAL_TTY；未新增预留或官方请求。仅需用户在本地终端隐藏输入。SQLite历史问题仍UNKNOWN，原34项不升级，Phase3整体PARTIAL。

证据：audit/phase3b/continuations/20260927T151458Z-repair/reconciliation-applied.json、configuration.json、local-results.json、credential-boundary.json。
