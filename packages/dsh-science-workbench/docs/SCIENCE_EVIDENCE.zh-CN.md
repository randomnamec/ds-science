# 科学证据工作流（0.9.6 合同，0.10.0-dev.4 默认调度更新）

研究问题 → 有界检索 → 逐篇来源 → 相关片段 → 固定结论 → 既有工作挑战 → 报告 → 可选语义复核。

QUICK_FACT 可直接回答并保存关键来源与结论。叙述综述、靶点档案、明确要求的系统综述分别记录适当的边界；分析任务继续使用原来的 Python/R、nf-core 与方法审查。普通综述不强制 PRISMA、图件、PDF、多数据库配额或额外模型调用。

## 工具与 ID

1. `science_query({group:"pubmed",operation:"search",params:{query:"target",limit:10,offset:0}})` 返回 `rawArtifactId`、`sourceIds`、`searchLogId`、真实计数、查询翻译和分页提示。后续 PubMed 页用 offset；Europe PMC 用 `params.cursorMark` 和返回的 `pagination.nextCursor`。一次调用只取一页，不自动下载整个领域。
2. `science_source_index({artifactId:rawArtifactId,cursor:0,limit:20})` 按文章拆分固定来源。重复索引复用结果；`nextCursor` 非空时继续读取来源元数据。PubMed 搜索只有 PMID，属于 SEARCH_RESULT；abstracts 操作取得的 XML 才可能升级到 ABSTRACT；PMC XML 中存在 body 才标记 FULLTEXT。
3. `science_artifact_find({id:normalizedTextArtifactId,needle:"actual entity"})` 查找固定字符串。`science_artifact_read({id:normalizedTextArtifactId,offset:30000,limit:12000})` 可读取后段。索引、窗口、片段使用 UTF16_CODE_UNIT，禁止从 Unicode surrogate pair 中间开始。二进制仅返回元数据与下载链接。
4. `science_evidence_span_register({sourceId,textArtifactId,start,end,quote,role:"RESULT"})` 返回 `spanId`。quote 必须严格等于固定文本切片；这证明位置绑定，不证明科学支持。
5. `science_claim_register({text,claimType:"FACT",importance:"CENTRAL",scope,evidenceLinks:[{spanId,relation:"SUPPORTS",scopeRelation:"DIRECT"}]})` 返回 `claimId`。scope 的完整字段见 [Claim schema](../schemas/claim.schema.json)。实体、实际扰动、底物、模型、测量层级和方向必须保留；联合扰动不升级为单基因因果性。INFERENCE 指向 premiseClaimIds；HYPOTHESIS 明确标为假说；SEARCH_GAP 需搜索边界后才能进入报告。
6. `science_search_screen({searchLogId,decisions:[{sourceId,decision:"INCLUDE",inspectedLevel:"ABSTRACT",reason:"Relevant model"}]})` 保存实际筛选记录。全文获取与全文片段交付分别记录；取回、去重、筛选和全文检查数不混用。重叠查询 totalHits 不求和。
7. `science_gap_register({claimId,searchLogIds,boundary,priorArtClaimIds,remainingUnknowns,proposedNovelty})` 只登记 PROPOSED。boundary 的 target/species/model/intervention/measurement/cutoff/aliases/fields 都必需。零命中支持某次有边界的检索观察，不支持全领域不存在研究。
8. `science_synthesis_register({taskType:"NARRATIVE_REVIEW",title,sections:[{title:"结论",blocks:[{markdown,claimIds:[claimId]}]}],searchLogIds})` 返回 `synthesisId`、`reportArtifactId`、`manifestArtifactId`。服务器产生 blockId、引用映射、依赖哈希和来源列表。相同内容复用；修订用 supersedes，所有引用都绑定原版本。
9. `science_synthesis_finalize({synthesisId})` 仅做本地校验与固定版本交付，额外模型请求为 0。正文不附加 PASS footer；状态保存为独立检查记录。
10. 启用现有独立 provider 并明确调用 `science_review({synthesisId,reviewScope:"ALL_REGISTERED_CLAIMS"})` 才运行 V2。旧 `science_review({artifactIds:[id]})` 仍是 METHOD_V1；二者恰好选一项。

这些变量必须用实际工具返回值，不能填占位 ID。artifactId 不接受 claimId。出错时先用 science_record 查看关联，修正字段一次；不要重复登记、重启内核或生成新版本来绕过预算。

## 固定版本与状态

FINALIZED 表示交付版本已固定，独立于语义复核。NOT_RUN 的报告可正常交付。只有当前版本的全部登记结论和完整正文均被实际复核、结构检查通过且没有问题，才显示 EVIDENCE_REVIEWED。只复核中心结论的整份报告仍是 PARTIALLY_REVIEWED；发现矛盾、漏登记命题或不足证据显示 REVIEWED_WITH_ISSUES。

V2 对 FACT/INFERENCE/HYPOTHESIS/SEARCH_GAP 分别使用 SUPPORTED/REASONABLE_INFERENCE/LABELLED_HYPOTHESIS/BOUNDED_SEARCH_SUPPORTED。PASS 不能用空 findings 替代逐结论 assessments。哈希、锚点、实体字段检查与语义支持是不同层级；没有代码可以从一个有效 DOI 证明其支持任意命题。

每个报告版本默认最多 2 次真实 Reviewer 请求，每次最多 20 条且根据输出预算进一步减少（默认 3000 tokens 对应最多 12 条）。输入预算不足时记录未交付片段或未覆盖正文。不会暗中重试、扩大预算、再建报告循环调用。超过预算仍交付实际覆盖。旧审查只在旧版本可查看。作者 CLAIMED_FIXED 不能变成 RESOLVED；替代报告需显式关联原 finding，并重新独立核验。

## 默认配置与范围

`scienceEvidence` 所有字段均验证并实际生效：

```json
{"enabled":true,"textWindowUnits":12000,"maxSourceIndexBytes":8388608,"maxRegisteredClaimsPerSynthesis":1000,"maxReportBytes":524288,"maxReviewInputBytes":64000,"maxReviewClaimsPerCall":20,"maxReviewCallsPerReportVersion":2,"reviewMaxTokens":3000,"reviewerAutoRun":true,"maxPublicCalls":40,"maxPublicRecords":2000}
```

公共预算按项目内会话累计，失败的请求也计数；limit 最大100，公开响应最大4 MiB、超时30秒。PubMed 检索不能通过 retstart 越过服务的前10000条限制，应收窄问题。Europe PMC 的重复 cursor 被拒绝。未知命中数用 null。新候选接受 reviewerAutoRun:true，且 reviewerEnabled 默认 true；显式 false 保留，完整任务由上层 workflow_complete 调度，finalize 本身不调用模型。enabled=false 保留旧工作台，新领域工具明确返回未启用。

公共接口说明：[NCBI 分页限制](https://ncbiinsights.ncbi.nlm.nih.gov/2021/10/05/updated-pubmed-api/)、[Europe PMC API](https://europepmc.org/RestfulWebService)。没有新增任意 URL 或本地路径导入入口。XML 解析不读取外部 DTD/实体、不访问网络；不验证 DTD，不支持任意 XML/HTML/PDF 内容抽取，失败保留 raw 并给 UNPARSED。

evidence 专家能登记和交付结构报告，但没有 shell/kernel/endpoint/Reviewer 权限。review 专家只能读取和注释，不能修改结论、修复或递归启动 Reviewer。原始 MCP `mcp__science__science_query` 与原生 `science_query` 通过实际 namespace 区分；MCP 预览标记 archived=false，不能直接充当完整已归档来源。

## 真实性与评测

固定文献资料与候选金标准在 tests/workbench/fixtures/literature；7 篇真实来源（6 篇种子、1 篇 BRCA 留出），含身份、获取时间、原始摘要响应哈希、最小必要片段及访问/许可层级。正文 excerpt 来自固定下载版本，全文未作为测试资料复制。片段核对和候选答案由编码 agent 完成；独立人工金标准审定仍为 NOT_RUN，不能假称已经完成盲评。

`npm run benchmark:literature -- --answers recorded.json --out blind.json` 默认不调用模型，导出固定 rubric、匿名顺序、评分空表与单独解盲 key。纯文本答案亦可导入。真实基座/改造版比较需固定问题、模型、采样、上下文、截止日、费用/token预算和重复次数，并提供原始答案、claim ledger、工具日志及 usage。只有已授权的宿主可执行真实模型，离线入口不会读取凭证。LLM judge 不是唯一真值；核心立项错误触发硬失败，不能靠格式或全部写“未知”抵消。

当前无已验证的原生聊天最终输出拦截 hook；代码约束覆盖工作台结构报告，persona/按需 skill 指导聊天行为。ENGINEERING_TESTS 和 HOST_COMPATIBILITY 与 LIVE_MODEL_BENCHMARK、SCIENTIFIC_OUTPUT_IMPROVEMENT 分开报告；本次收费调用 0，科学质量改善 NOT_ESTABLISHED。

已有授权的宿主还可调用 benchmark 模块导出的 `runAuthorizedBenchmark(ctx, options, onRecord)`：ctx 仅提供既有原生 llm 服务，enabled/authorized 必须显式 true，并指定固定 provider/model/modelVersion、maxCalls/maxTokens 和相同 question/context。默认 disabled、0次请求；事件回调可持久化每次开始/完成、usage、finish 和耗时。入口不建立网关、不发现或复制 key、没有自动检索/工具调用/重试。CLI 的 --live 不接受隐式授权；宿主收集的真实答案再交给离线匿名评分入口。
