# Phase 3A 运行边界与数据契约

固定 DSH 0.1.7-rc.2 / commit477b4f420553e8a52c2fbccc464d7561b239c443；原生profile/preset/tools/sessions/event持久化与llm服务。实际外部安装入口、包hash、日志与当前结果见 `PHASE3_SUMMARY.md` 与 `PHASE3_TEST_RESULTS.json`。Phase 0—2 原记录不覆盖；研究数据schema3.0与执行回执schema2.0同时有效，ADR-020仍适用。

## 三个来源族与受控出口

| 来源 / 操作 | 精确入口与参数 | 内容、许可及限制 |
|---|---|---|
| PubMed search | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi；db=pubmed, term来自TP53/BRCA1/MAPK1及human/mouse模板，retmode=json，retmax≤20，retstart<60，sort=pub date，tool=dsh_lab_science | 最多3页，零结果不同于请求失败，记录querytranslation；不是领域穷尽 |
| PubMed fetch | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi；db=pubmed,id为规范PMID,retmode=xml,rettype=abstract,tool | 标题/DOI/PMID/PMCID/版本/日期/公开摘要最小片段；摘要版权UNKNOWN，不打包完整摘要，不抓出版商 |
| PMC ID | https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/；一个ids、format=json、versions=yes、tool | 显式映射形成同一论文组；不能按相似标题假定独立研究/版本 |
| PMC metadata/fulltext | https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/；verb=GetRecord,identifier=oai:pubmedcentral.nih.gov:ID；metadataPrefix=pmc_fm后才可pmc | 先取得实际逐篇许可；首版只允许明确CC-BY或CC0子集。正文最多300段，不取原图/补充/PDF。无许可/无全文保持CONTENT_RESTRICTED/NOT_FOUND |
| UniProt search | https://rest.uniprot.org/uniprotkb/search；query为catalog+taxon；format=json；size≤20；fields=accession,id,protein_name,gene_names,organism_id,organism_name,reviewed；仅登记过的Link cursor | gene/protein/isoform区分，taxon缺失或多候选不能选第一项 |
| UniProt entry | https://rest.uniprot.org/uniprotkb/ACCESSION.json | 实取完整JSON，保留选定注释、ECO依据、基因别名、物种、isoform、entry/sequence/release版本；CC-BY-4.0，署名UniProt Consortium；不是独立机制实验 |
| 公共DNS（基础设施） | https://dns.google/resolve；name仅上述3个API域名、type=A；固定8.8.8.8引导及dns.google证书校验 | 本机假IP被拒绝，不放行198.18/15。DNS HTTPS也计入总额度，响应必须全为公网A记录；不发送研究问题/数据/凭证 |

官方证据：[NCBI使用政策](https://www.ncbi.nlm.nih.gov/home/about/policies/)、[PMC开发者入口](https://pmc.ncbi.nlm.nih.gov/tools/developers/)、[PMC OAI](https://pmc.ncbi.nlm.nih.gov/tools/oai/)、[2026迁移](https://pmc.ncbi.nlm.nih.gov/tools/cloud/)、[UniProt可读官方API帮助](https://rest.uniprot.org/help/api_queries)、[UniProt许可](https://rest.uniprot.org/help/license)、[Google DoH](https://developers.google.com/speed/public-dns/docs/doh/json)。读取限制与缓存文档证据位于audit/phase3/references。NCBI建议分发软件登记联系email；本阶段无用户提供联系地址、无商业分发，不伪造email或自动注册；未来分发前需落实。

所有API使用匿名GET；无Authorization、Cookie、代理或用户key读取。单一账本≤200次HTTP尝试、60MiB解压累计、每响应5MiB、全文尝试≤5；串行且1秒间隔；每次30秒、最多2次重试，Retry-After过长则返回延期不自动无限等候。重定向逐跳验证并计数，不接受从来源转向任意域。DNS也计入，stage额度比单任务20次上限更外层；任务先预留DNS+来源最坏6次，执行同任务查询串行。无论是否完成，已发送/不确定请求不能消失。未知发送状态单独记录，byte额度按整个预留收费。每次源响应最多200k JSON节点/深度32、XML50k节点/深度64；实体/内部DTD拒绝，外部DTD不联网。UniProt P04637真实条目超出最初50k节点限制，原失败保存；有依据地将JSON节点上限提升到200k，5MiB字节上限未放宽。

## 原生工具与不可变记录

在原13工具基础上新增9个：science_research_plan、science_search、science_entity_resolve、science_evidence_register、science_claim_register、science_claim_check、science_reviewer、science_research_report、science_research_history。每次由当前宿主session绑定project和CWD；工具参数schema拒绝额外字段、任意代码/URL、verified和权限变更。ScienceProjects与ScienceExecutor继续使用原生服务、私有Unix IPC及真实事件。

ResearchTask记录scripted模板、问题/假设/范围、依赖、预算、停止与最多两轮有理由修订；并不是一般自然语言自主推理。歧义暂停依赖文献步骤，独立任务可继续；code只能选审核recipe。SearchRun保存状态、参数/查询、起止时间、尝试/重试/大小/缓存模式/解析器、翻译、返回ID、分页截断；缓存命中不标live，失败不变成“没有文献”。SourceRecord保存稳定身份；SourceVersion保存实际来源版本、获取时间、许可、获取/保留/消费范围、规范化快照blob与原响应hash。raw完整响应通常不保留，不能声称重放未保存的原文/图像；更新或刷新新增版本不改旧报告。

EvidenceSpan 新登记绑定 task_id，SQLite 同一事务内强制每任务最多20个不同片段；相同请求幂等重试不消耗新配额，第21项不改变项目revision。公共来源可从原SearchRun推导任务；显式改绑只接受该任务自己的查询/缓存引用；合成成果必须提供task_id。旧3.0片段保留原字节，不追写任务归属或追溯扣费。

EvidenceSpan是规范化段落/JSON字段/摘要片段或登记合成表中的确切范围与hash，有前后文和source-version定位。ClaimRevision区分LITERATURE/COMPUTED/INFERENCE/HYPOTHESIS/OBSERVED/USER_SUPPLIED，关系supports/contradicts/background/limits只是提议；假说必须附验证问题，revision不覆盖旧失败。ReviewRecord分开citation_integrity、structural_numeric_consistency、semantic_support；hash/DOI不能提升语义状态。支持的数值规则核对真实登记table的方向、差值、unit与n；物种/元数据覆盖/撤稿状态有明确命名规则。普通文献的因果、方向、条件不靠关键词判定，进入NEEDS_REVIEW。

Reviewer接收独立的原始片段/上下文、查询范围；计算还包括真实receipt/recipe/code/table/reproduction。adapter用宿主llm服务的一次请求、零可写工具、不继承作者对话。只能把当前本地脚本响应记为SCRIPTED_REVIEWER_PROTOCOL_ONLY，保留5类协议标签、locator、manifest hash、provider/model/request及usagefixture标记；semantic仍NOT_ASSESSED，verified=false。访问日志仅证明已提供内容，不证明理解。

ReportVersion保存固定来源、实体消歧、主张/审查及计算引用；中文Markdown转义不可信文本，公共证据与合成演示分区。/science-view为已认证只读视图；CSP禁脚本和外部资源，只呈现本地登记PNG。浏览/重启不会取新论文、启动模型或运行内核。

## 仍然存在的边界

仅macOS arm64和固定版本通过本机范围测试；生产0.1.1未修改，其他OS/版本UNKNOWN。同UID强隔离、硬内存/OOM、真实患者/私有科研数据、任意生成代码、远程计算/发布均不开放。SQLite历史辅助错误根因UNKNOWN，已重现系统库只读WAL条件不能替代原始缺失日志。模型live和Reviewer真实语义能力均NOT_RUN；默认模型门/预算0，不能称完整科研Agent或与Claude Science的能力比较已完成。
