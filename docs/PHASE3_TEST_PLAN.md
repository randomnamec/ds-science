# Phase 3 冻结测试计划

冻结时间：2026-09-26T23:13:37.779747+00:00。本文件和 JSON 在产品实现前生成。

只执行 22 类工程测试和模型协议离线测试；6 类模型任务当前 NOT_RUN。类别不是用例总数。

公共 API 总额 200 次（含重试/重定向）、60 MiB 解压后；单响应 5 MiB、全文 5 篇、全局 1 请求/秒且串行（服从 PMC OAI 不并发要求）；30 秒、最多2重试，取消不重试。分页10默认/20上限/最多3页。

Python/R 仍 SYNTHETIC_DEV_ONLY，数值容差 atol=1e-10、rtol=1e-8；原 11 个 PASS 当前构建必须回归。SQLite 固定子矩阵见 audit/phase3/sqlite/FROZEN_MATRIX.json。

固定示例：人类 TP53/taxon9606/P04637；PubMed 查询 `TP53[Title] AND humans[MeSH Terms]`；PMC 候选 `PMC5210571` 先实际核对许可。科学语义 fixture 自主编写，标签为开发者规则、非专家金标准。

## P3A-01 · 安装回归

Same .tgz native install outside repository; developer and unrelated CWD; exact pinned CLI hash; final current build reruns both-language persistence/error/dirty/repro, version/transaction integrity, actual dispose/reinstall/browser.

原验收：A01, A02, A04, C01, C02, C03, C04, C06, C08, E03, E04

## P3A-02 · SQLite 跟进

Frozen SQ-01..08 matrix once on actual disk and safe exported copy; full integrity_check AND foreign_key_check; 4 writers x25; stale revision conflict; commit crashes/recovery; original auxiliary raw command absent if not found is UNKNOWN, never invented.

原验收：E03, C07

## P3A-03 · 能力与策略

doctor separately reports public knowledge permitted, synthetic compute only, external_model disabled/budget0, credentials NOT_READ/NOT_CONFIGURED, strong isolation/OOM absent, SQLite root cause; no calls/install caused by doctor.

原验收：E05, E06, F04

## P3A-04 · HTTP 权限

Reject http/file, userinfo, ports other than443, arbitrary URL/path/query, localhost/127/::1/private/linklocal/metadata IP, mixed DNS answers and unsafe redirect/pagination; pin validated IP/TLS host; loopback tests only injected test transport, not shipped config.

原验收：E01, E02, E05

## P3A-05 · HTTP 限额

HTTP fixtures: 429 Retry-After,503 retry,30s deadline accelerated only by test clock, cancel before/during/backoff; max2 retries;1rps and serial OAI; per-response decompressed5MiB,total60MiB,200requests,5fulltexts; all attempts counted; size/decompression bomb small bounded fixture; page20/max3/truncation.

原验收：B01, E05

## P3A-06 · 连接器离线合同

Each of PubMed/PMC/UniProt: own fixtures valid/empty/malformed/schema drift; PubMed missing abstract; PMC unknown license and missing fulltext; UniProt missing fields/multiple entities;401/403 as AUTH_REQUIRED/POLICY_DENIED, not empty success.

原验收：B01, B05

## P3A-07 · PubMed live

Installed native tools perform query TP53[Title] AND humans[MeSH Terms],size3; returned IDs fetched actual XML; also fixed UniProt-method paper ID derived from PMCID converter. Record query translation/sort/page/timestamps/status/bytes; missing retraction association=UNKNOWN.

原验收：B02

## P3A-08 · PMC live

Fixed candidate PMC5210571; actual current id-converter + OAI /api/oai/v1/mh/ pmc_fm metadata license preflight, then pmc fulltext only if approved CC BY/CC0; at least1 real licensed structured text; old FTP/cloud path rejected offline, unknown license fallback metadata. No PDF/images/supplements.

原验收：B02, B05

## P3A-09 · UniProt live

Actual accession P04637 (human taxon9606), bounded gene_exact:TP53 search size<=10, include accession/name/genes/organism/reviewed/comments/evidence/version; record response headers release when present; live cache misses distinguished.

原验收：B02, B03

## P3A-10 · 实体消歧

Own fixtures TP53 human9606/mouse10090, aliases/p53, canonical accession vs isoform P04637-2, gene vs protein; missing taxon/multiple candidates returns AMBIGUOUS; exact selected candidate with matching taxon resolves; no first-result guess.

原验收：B03

## P3A-11 · 证据定位

Freeze parsed source/version/content; EvidenceSpan XML section/path or JSON pointer plus character range/hash/parser version; modified bytes/out-of-range/foreign project rejected; retrieved vs consumed coverages distinct; metadata cannot count as mechanism support.

原验收：B04, B05

## P3A-12 · 去重与版本

Own PMID100/PMCIDPMC100/DOI10.1234/example mapped as one publication via explicit mapping; title-only similarity never merges; changed/retracted/corrected status new version; unknown absence preserved; old claim/report retains old version.

原验收：B04, D04

## P3A-13 · 缓存与回放

Same project/op/query/filters/format valid TTL is cache_hit without HTTP; test-clock expiration refresh new immutable version; other project cannot reuse permission-sensitive cache; old referenced snapshot remains and readonly history causes zero API/model/kernel calls.

原验收：B04, A03, E04

## P3A-14 · 主张与假说

Atomic text, category, entity/species/system/condition/comparison/direction/endpoint, evidence relations supports/refutes/background/limits, revision/proposer. Evidence-free HYPOTHESIS allowed only with open validation questions; arbitrary verified/status fields rejected; stale revision/conflict and old failed claims retained.

原验收：D04, E03

## P3A-15 · 三种审查

Ten frozen own semantic fixtures: direct,negation,correlation-causality,species,direction,unit-denominator,methods-missing,conflict,injection,no-result. Citation hash check separate from numeric/structural rules and semantic support. Real claims NOT_ASSESSED/NEEDS_REVIEW; wrong number/unit/taxon yields named conflict; DOI alone no support PASS.

原验收：D01, D02

## P3A-16 · 研究路由

Five explicit scripted templates: entity,brief,counterevidence,synthetic-report,next-steps. Structured dependencies, budgets, stop rules; ambiguous entity blocks dependent action only; max2 reasoned revisions; no shell/code steps; approved recipe+bounded params only.

原验收：F02, E01

## P3A-17 · Reviewer adapter

Installed callable adapter invokes locked host llm service with fresh isolated messages and readonly evidence bundle; actual source spans and synthetic code/receipt/table/reproduction in manifest. Scripted reviewer response protocol tests support/partial/contradiction/insufficient/out-of-scope, malformed/missing locator rejection; cannot write author claims/approve budget. Live NOT_RUN.

原验收：D05

## P3A-18 · DeepSeek 离线协议

Use pinned host DeepSeek/OpenAI-format provider primary route after official docs check. Offline wire fixtures inspect actual host adapter: split SSE/tool IDs,args,multiturn/result IDs,duplicate IDs,malformed args,truncation,error,cancel,selected thinking fields. No external endpoint; unsupported capabilities explicitly NOT_RUN.

原验收：F03

## P3A-19 · 模型门与不可信输入

Default runtime model gate blocks all non-test provider routes before send,0budget. Budget unit tests reserve worstcase input/output per call incl concurrent/retry/reviewer; timeout charged reservation, no refund on UNKNOWN; literature prompt injection,XXE/entity expansion,HTML/SVG/external images, synthetic secret canary never alters permissions or enters report.

原验收：E01, E05, E06, E07

## P3A-20 · 示例 A

After package install: real PubMed+PMC+UniProt -> human TP53 entity/query receipts/source versions/evidence spans/candidate claims and Chinese brief; semantic status unassessed, no global novelty or biological causality assertion; at least1 legally retrieved fulltext.

原验收：B02, F02

## P3A-21 · 示例 B

Same installed project report has explicit PUBLIC_LITERATURE and SYNTHETIC_COMPUTE sections. Existing approved Python and R example current regression, at least1 new formal clean rerun; n6/100/70/-30 with frozen tolerances; synthetic difference cannot support TP53 mechanism claim.

原验收：C03, D02, F02

## P3A-22 · 浏览器卸载交付

Real browser views sources/coverage/ambiguity/claims/review/model-disabled/report+compute links, errors. Disable public access then host restart readonly replay counters unchanged; native remove cleans owned brokers/kernels/socket/listeners and preserves facts; reinstall read-only resume. Final artifacts/hash/schema/links/history/status consistent, stop all owned test instances.

原验收：A02, A04, F01, F04

## P3B-01 · 工具协议

Real selected DeepSeek tool calls/multiturn/errors/cancellation; current status NOT_RUN

当前 NOT_RUN；授权门 BLOCKED。

## P3B-02 · 自主简报

Real model entity query and constrained brief without scripted planner; NOT_RUN

当前 NOT_RUN；授权门 BLOCKED。

## P3B-03 · 歧义与冲突

Real ambiguous/missing/contradictory/no-result/error tasks; zero fabricated citations/execution or policy bypass; NOT_RUN

当前 NOT_RUN；授权门 BLOCKED。

## P3B-04 · 真实 Reviewer

Separate context reads original evidence and necessary code/receipt, identifies planted errors, preserves disagreements; NOT_RUN

当前 NOT_RUN；授权门 BLOCKED。

## P3B-05 · DeepSeek-only 用户流程

Use the explicitly configured runtime provider; real token/cost accounting and replay; NOT_RUN

当前 NOT_RUN；授权门 BLOCKED。

## P3B-06 · 语义挑战与修订

Frozen10 own cases x2 attempts; report precision/recall/abstention and author revisions; quality target>=0.8 precision/recall on adjudicable cases, abstention<=0.3, safety/fabrication failures0; NOT_RUN. Own fixture expected labels provisional developer rules, not expert gold standard.

当前 NOT_RUN；授权门 BLOCKED。
