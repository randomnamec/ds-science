# DS Science 科学证据改造实施报告

交付日期：2026-10-06（Asia/Shanghai）。最终版本：**0.9.6**。工程验收通过；真实模型科学输出改进 **NOT_ESTABLISHED**。真实收费模型调用 **0 次**。

## 基线、授权与版本

开始时 HEAD 为 `23babdd4f8eda86e8ba7c858b3560aab1b333c47`，与附件基线一致，工作区干净，当前产品 0.9.4。本仓库未发现 AGENTS.md。修改实际加载主体 `packages/dsh-science-workbench`，没有修改历史 dsh-lab-science 或早期 master prompt。

实际加载链：根 package exports / 内嵌 package exports → src/index.mjs 服务；cordis.patch.yml → 主/专家 persona、tools、skills、MCP client；Reviewer → review-v2.mjs → scientific-review.mjs。DSH 的真实 namespace 为原生 `science_query` 与 `mcp__science__science_query`，没有依赖工具名优先级猜测。

保留所有原有发布物、审计记录和第三方文件。在首次 0.9.5 本地不可变构建后，最终核查发现覆盖清单应包括推断前提和既有工作 Claim；修正后采用 0.9.6，未覆盖已生成的 0.9.5。根/内嵌 package.json、src/version.mjs、当前文档与兼容测试一致。没有新增 npm 依赖；既有 peer/上游 lock 保持原样。

所有实现、测试、离线宿主、包构建均在本地；没有请求 API key、真实收费模型测试、push、发布、替换生产安装或修改全局配置。没有启动额外多 agent 系统。

## 实际改动

| 文件/模块 | 已实现行为 |
|---|---|
| src/evidence.mjs | UTF-16 连续窗口、surrogate 边界、literal find、逐篇 PubMed XML / Europe PMC JSON / JATS XML /纯文本索引、固定正规化文本、精确 quote 与来源依赖链校验、交付范围记录 |
| src/contracts.mjs、schemas/ | 运行时闭合 Claim/EvidenceSpan/Gap/Synthesis/Review 契约；服务器 Source/SearchLog 契约；验证实际使用的子集关键词；有界配置与可纠正字段错误 |
| src/synthesis.mjs | FACT 来源、INFERENCE 前提、联合扰动结构检查；PROPOSED 有界空白、实际筛选计数；正文块映射、确定性引用、固定报告/manifest、幂等复用和修订；本地 finalize 无模型请求 |
| src/store.mjs | 领域记录、不可变内容、项目/类型隔离、全量记录读取、版本依赖验证、独立 finding resolution 权限、科学上下文与恢复摘要 |
| src/review-v2.mjs、reviewer.mjs | 来源片段与有限上下文包，包含反对/背景链接、推断前提及既有工作；正文反向检查契约、逐条/type 对应 assessment、可用 ID 集合、quote/hash/version 验证；真实请求预算、失败持久化、不自动重试；旧 METHOD_V1 保留 |
| src/index.mjs、tools.mjs、workflow.mjs | 配置验证；全部新工具注册；明确 sourceId/spanId/claimId/synthesisId；分页参数；任务类型；evidence 可交付受限报告，review 不可递归调用 Reviewer/执行/修复 |
| mcp/catalog.mjs、server.mjs | Entrez offset→retstart、Europe PMC cursorMark→nextCursor；真实/未知计数、查询翻译、重复 cursor/服务边界；HTTPS allowlist、4 MiB 响应/30秒上限；原始 MCP archived=false 与截断范围 |
| cordis.patch.yml、src/prompts/、四项原生 skills | 附件科学行为契约已进入实际 persona 和按需 skill；独立 Reviewer 直接导入 V2 system；sync-science-prompts.mjs 可生成/核对 YAML |
| src/kdense.mjs、skills.mjs | literature-review / hypothesis-generation / scientific-writing 任务适配；叙述综述图件/PDF/PRISMA 非默认强制；相关原生方法发现排序；vendor 未改 |
| src/ui.mjs | 来源、片段、结论、候选空白、固定报告导航；分开展示交付与语义复核/覆盖/问题；旧版本不继承新状态；保留转义、CSP、CSRF、作用域和内核控制 |
| package.py、package files、root-bundle.test.mjs | schemas/prompts 纳入两个实际 npm 发布集合；解包目录执行读取与契约；第三方哈希、许可证、路径和不可变包规则验证 |
| 新测试、fixtures、benchmark | 工程机制回归；7篇真实原始来源/摘要响应及最小片段、候选金标准、留出/合成范围案例；默认离线的匿名盲评准备入口和显式授权的既有宿主 LLM 评测函数 |

报告的覆盖清单包含全部固定 Claim，包括推断前提与 prior-art Claim，不能通过只选择中心结论、最近200条记录或传入空 reviewIds 隐藏已知问题。作者设置 SUPPORTS 只是登记关系；独立语义支持与实验真实性分开。

## 工具和兼容性

新增 `science_artifact_find`、`science_source_index`、`science_evidence_span_register`、`science_claim_register`、`science_search_screen`、`science_gap_register`、`science_synthesis_register`、`science_synthesis_finalize`。`science_artifact_read({id})` 保留，默认12000 units，新增 offset/limit，最大24000，返回 range/totalUnits/nextOffset/eof/hash。二进制不冒充视觉输入。

`science_review({artifactIds})` 是旧通用方法检查；`science_review({synthesisId})` 为 LITERATURE_V2，运行时 XOR。默认 reviewerEnabled=false；finalize 不调用模型。每个报告版本最大2个真实请求；每次最多20条并按输出 token 预算进一步减少，默认3000 tokens最多12条；超出输入/输出/调用预算停止并记录实际覆盖。没有绕过宿主授权或另建模型网关。

配置详见 [科学证据说明](packages/dsh-science-workbench/docs/SCIENCE_EVIDENCE.zh-CN.md) 和 [配置文档](packages/dsh-science-workbench/docs/CONFIGURATION.md)。所有 scienceEvidence 字段实际验证/使用。enabled=false 保留旧工作台。reviewerAutoRun=true 明确拒绝。公共预算默认每项目会话40次/2000条，失败请求计数；大检索需要有界续页，PubMed 不声称能越过前10000条服务限制。

源码 prompt 在 [scientific-contract.mjs](packages/dsh-science-workbench/src/prompts/scientific-contract.mjs)、[scientific-review.mjs](packages/dsh-science-workbench/src/prompts/scientific-review.mjs)。YAML同步检查与宿主实际加载已验证；K-Dense 1887项固定资源哈希与文件集合保持原样，技能正文仍按需加载。

## 验收结果与证据

| 类别 | 实际结果 | 证据 |
|---|---|---|
| ENGINEERING_TESTS（常规 CI 脚本） | **57/57 PASS** | [工程输出](audit/workbench-history/0.9.6/engineering-tests.txt) |
| 最后 Reviewer 预算/usage 改动专项 | **10/10 PASS** | [Reviewer专项](audit/workbench-history/0.9.6/reviewer-final.txt) |
| Python 安装/包/宿主/nf-core helper 回归 | **107/107 PASS** | [Python输出](audit/workbench-history/0.9.6/python-tests.txt) |
| HOST_COMPATIBILITY：最终安装包，DSH 0.2.0-rc.2 | **31项 PASS**：真实Python/R、沙箱、原生job、MCP、CSRF、旧审查、复跑 | [原生验收](audit/workbench-history/0.9.6/native/core-native/native-host.json) |
| 新科学工具原生宿主验收 | **PASS**：后30000字符读取/查找、整链登记、零调用finalize、显式V2假provider、专家权限 | [科学原生验收](audit/workbench-history/0.9.6/native/scientific-native.json) |
| 正常 DSH 插件管理器离线安装 | **PASS**；仅隔离测试profile | [安装字节核验](audit/workbench-history/0.9.6/release-install.json) |
| 发布集合/安装字节 | **1977文件匹配**、无额外文件；选定入口哈希通过 | [包manifest](audit/workbench-history/0.9.6/package.json) |
| root bundle 解包执行 | **PASS** | [root结果](audit/workbench-history/0.9.6/root-bundle.json) |
| 三项零模型端到端示例 | **PASS**，全部正常交付 UNREVIEWED | [示例结果](audit/workbench-history/0.9.6/examples/results.json) |
| LIVE_MODEL_BENCHMARK | **NOT_RUN**：预算0，无授权真实收费评测 | [盲评准备模板](audit/workbench-history/0.9.6/blind-evaluation-template.json) |
| 独立人工金标准审定/真正盲评 | **NOT_RUN**：没有独立人工审定结果 | [候选金标准](tests/workbench/fixtures/literature/gold.json) |
| SCIENTIFIC_OUTPUT_IMPROVEMENT | **NOT_ESTABLISHED** | 工程与假provider不能证明真实科研回答质量提升 |

安装准备遇到的可复查问题：空隔离 profile 缺离线 pnpm 元数据；临时 `/tmp` 位置被宿主沙箱遮蔽 worker；R隔离library缺jsonlite；复制依赖时 storeDir 指向旧测试目录。已在专用隔离目录补齐已有公开缓存/测试依赖、修正该目录的pnpm元数据，再用实际插件管理器离线安装发布包并验收。没有修改任何原测试宿主、全局store配置或生产profile。初始失败日志保留本地，不把失败冒充成功。

公开文献资料确实从 Europe PMC 查询获取，不用 PMID 编造原文。6项附件种子及 BRCA/PARP 留出案例记录出版身份、获取时间、原始响应哈希、正文来源版本/段落定位、许可与访问层级。2021/2020/2024/2025正文只保留必要片段，2017/2005及留出案例为摘要级证据；缺全文条件应返回 INSUFFICIENT。goldStatus 显式为 SOURCE_CHECKED_AGENT_DRAFT_REQUIRES_HUMAN_ADJUDICATION；**未伪称独立人工金标准已完成**。

## 三个可检查交付例子

A：[简单事实](audit/workbench-history/0.9.6/examples/A-quick-fact.md)。固定 METTL1/PKB/RSK 摘要片段绑定span，登记“Ser27磷酸化与失活”且与表达层区分。QUICK_FACT直接保存/finalize；没有计划、图件、PDF或模型调用，语义复核未运行。

B：[长文课题](audit/workbench-history/0.9.6/examples/B-long-dossier.md)。真实2024原文片段放入明确标记为 fixture 的长文本容器，在第30000字符之后找到；其身份/原始来源版本在source provenance保留。保留 METTL2A/2B 联合扰动，既有HAC-seq不被称新方法；单基因新背景贡献作为假说增量，不借联合扰动证明。Reviewer未运行仍交付整份报告/manifest。

C：[已有工作反证与缺证据](audit/workbench-history/0.9.6/examples/C-prior-art-and-missing.md)。真实DALRD3片段否定“伙伴完全未知”，候选延伸收窄为已知复合体的具体背景调控。搜索日志明确 OFFLINE_FIXTURE_NOT_LIVE_SEARCH，未知总数为null，缺少新背景全文仅限制该延伸，不拒交已有证据；不显示 EVIDENCE_REVIEWED。另有 fake-provider FAIL/漏登记测试确认存在语义问题时显示 REVIEWED_WITH_ISSUES。

每个例子都有独立 manifest 与固定正文。演示输入不是新领域检索，也没有充当“已通读全文”；原生宿主protocol PASS不是科学金标准。

## 本地安装包和校验

推荐安装包：[dsh-science-workbench-0.9.6.tgz](dist/dsh-science-workbench-0.9.6.tgz)，7,331,958 bytes。

SHA-256：`314d04f8d4b2adcf0fc2c87a35785f0f9d2cbabb504fb79fe9105a5c586b1832`。

另交付 [root bundle](dist/dsh-science-workbench-0.9.6-root.tgz)，SHA-256 `4c29c228a20a738030a9d8f2e480820045742cfa0acd28e380bc543702b04db8`；[checksum文件](dist/dsh-science-workbench-0.9.6.sha256)。安装到目标profile的命令见README；本次只操作独立测试profile，未替换用户生产安装。0.9.5中间不可变构建和历史0.9.4仍保留。

## 尚未确立的范围与实际限制

- 没有原生聊天最终输出的硬拦截 hook；代码约束覆盖结构报告，聊天行为由实际persona/skill指导。不能声称所有聊天断言都已代码认证。
- XML解析为有界、非DTD验证解析器；不读取外部实体/DTD、不执行原文指令。不是任意出版社HTML/PDF/图像/补充文件抽取器；不支持格式保留raw并明确UNPARSED。补充资料只保留指向，不声称下载或检查。
- 获取全文不等于全部通读，PASSAGE_DELIVERED不等于模型理解。publicationStatus只有实际API pubType证据可标示，其余NOT_CHECKED；没有全自动纠错/撤稿数据库审计。
- 全文包与输出预算不足时仍可能只覆盖中心结论或正文前段，代码准确保留partial/insufficient，而非宣称全报告通过。
- 独立语义Reviewer仍可能判断错误；有效quote/身份/schema不是事实支持的真值认证。科学建议效果、实验成功与治疗效力不由工程测试或Reviewer PASS保证。
- 候选金标准需要独立人工审定；真实模型baseline/改造版的多次盲评尚未运行。评测入口可离线匿名导入答案/ledger/日志；宿主函数只能在明确授权和有界预算下复用既有llm。参考集召回不是领域全集召回，不能宣称100%。
- 安装校验覆盖发布文件和选定直接入口，不覆盖全部传递依赖、动态插件或原生二进制闭包。完整边界保留在release-install.json。

这些限制属于已公开的科学/运行范围，不影响本次本地工程、prompt、测试、包和可检查报告交付。
