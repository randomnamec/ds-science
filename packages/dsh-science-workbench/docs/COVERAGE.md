# 逐项覆盖矩阵

“对应”表示设计思想或能力类别被纳入，不表示复制原实现或全部工具函数等价。IMPLEMENTED 为已实现；ADAPTED 为使用 DSH 的不同实现；PARTIAL 为明确存在缺项；NOT_INCLUDED 为未纳入。科学正确性不由这张表证明。

## 44 项设计证据

|证据|参考设计|状态|DSH 对应|差异与说明|
|---|---|---|---|---|
|E01|任务复杂度决定是否规划|IMPLEMENTED|science_route + science_plan|简单任务直接执行；复杂任务记录计划，只有明确要求批准时进入批准流程|
|E02|面向用户的成果显式登记|IMPLEMENTED|science_artifact / science_run|面向用户的输出文件自动或显式登记|
|E03|版本、代码、环境、父版本成为持久字段|IMPLEMENTED|store.artifact / run|版本、父版本、代码、环境和来源持久保存|
|E04|成果依赖指向明确版本|IMPLEMENTED|artifact.inputs|依赖绑定具体成果 ID；不自动将引用升级到 latest|
|E05|执行记录保存提交代码与错误状态|IMPLEMENTED|run ledger|精确提交代码、stdout、stderr、错误和终止状态|
|E06|AI 复现代码重建失败时保留实际代码回退|ADAPTED|reproduction bundle|直接导出实际单元，不另外生成可能失真的重建代码|
|E07|界面区分生成的复现代码和执行记录|ADAPTED|Science view / replay CLI|实际代码与复跑结果分别呈现；未跑复现始终标记 NOT_RUN|
|E08|仅静态分析推断的依赖有提示|ADAPTED|dependencyCapture|标记 DECLARED_INPUTS_ONLY；没有把静态推断当作完整依赖|
|E09|Reviewer 的权限与追溯职责|IMPLEMENTED|reviewer.mjs|独立上下文，无工具；仅指定成果及运行证据|
|E10|长期成果比过程叙述适用更严格的审查标准|ADAPTED|review question + evidence|持久成果可单独审查；没有强制每次普通对话都审查|
|E11|审查结论及处置状态有持久结构|IMPLEMENTED|review / finding|四类 verdict 与 OPEN / CLAIMED_FIXED / RESOLVED 状态|
|E12|完成阶段存在审查等待与有限次数的返回修正路径|PARTIAL|review round limit|每个主成果版本最多两轮；自动作者返工调度未实现|
|E13|技能发现按当前上下文检索并避免重复注入|ADAPTED|native skills + science_discover|按名称/描述/正文关键词排名；主体按需加载。没有复制原嵌入检索器|
|E14|技能发现被接入用户请求和子任务|PARTIAL|native skill and subagent tools|主会话和原生委派可发现技能；自动子任务钩子未逐项复现|
|E15|内置技能检索数量上限的配置值|IMPLEMENTED|science_discover|默认返回 4 项，最大 8 项|
|E16|调度与科学分析分属不同内核|ADAPTED|host control + Python/R workers|宿主工具控制与分析内核分离；通过文件及成果记录交换资料|
|E17|Python 在多次执行间复用命名空间|IMPLEMENTED|Kernels|每会话 Python 命名空间跨单元保留|
|E18|界面支持用户接入分析内核并区分内部控制通道|ADAPTED|kernel ownership + Science view|变量快照、用户接管和代码执行面板；沿用 DSH 内核控制，不实现 Jupyter 协议|
|E19|中断计算保留内核与变量|PARTIAL|science_kernel_interrupt|Python 软中断保留变量已实测；R 只支持终止重启|
|E20|异步计算由守护进程轮询并收回成果|PARTIAL|native jobs / remote ledger|本地后台任务自动回收；远端调度由终端/MCP 与技能指导操作|
|E21|计算句柄丢失后通过持久账本恢复|ADAPTED|science_recover + durable ledger|持久任务账本提供具体下一步；重启内核为 COLD，远端 ID 保留但不虚构重连|
|E22|委派结果报告覆盖偏差|PARTIAL|native subagent + persona|复用宿主委派能力；未新增覆盖偏差专用报告器|
|E23|任务及父子关系成为数据库实体|ADAPTED|native sessions + branch records|父子会话由宿主维护，成果依赖及研究分支由本插件记录|
|E24|会话可从历史回答处建立分支|ADAPTED|science_continue + sessionController.fork|成果卡建立真实会话分支并固定成果起点；历史切点使用宿主已完成回合边界|
|E25|批注绑定目标和内容校验和|IMPLEMENTED|annotations|目标成果 ID、内容 SHA-256 与位置锚点绑定|
|E26|界面计算文件变化后的旧批注数量|IMPLEMENTED|Science view|旧版本批注显示已有更新版本，保留原绑定|
|E27|权限卡使用不同的授权作用域|ADAPTED|scoped authorization + native sandbox|授权绑定会话、资源、输入输出、次数、时限、有效期与端点参数哈希；宿主控制系统权限|
|E28|自定义专家是可配置的能力配置|ADAPTED|three scoped expert presets|证据检索、数据分析和方法审查共用运行时与按需技能库，限制实际注册的工具|
|E29|切换专家保留当前会话与内核|ADAPTED|global service, session-keyed kernels|内核以会话和语言定位；具体宿主切换专家流程需单独验证|
|E30|关闭记忆后保留用户编辑权|IMPLEMENTED|memoryEnabled + user view|关闭模型侧记忆使用后，用户仍可编辑与归档已有条目|
|E31|入门围绕具体任务及其成果|IMPLEMENTED|status onboarding + empty view|三个具体科研任务入口|
|E32|工具设置在首个任务选定之后|ADAPTED|skills runtime prerequisites|根据任务发现所需环境，不要求先配置全部模型|
|E33|多种科学对象查看器|PARTIAL|artifact preview/download|PNG、文本和可编辑源文件可用；分子、显微、单细胞等专用查看器未重做|
|E34|字体角色与低饱和配色变量|ADAPTED|Science view CSS|低饱和绿/米白，内容与元数据分层；并非视觉克隆|
|E35|审核节奏与返工次数有预算|IMPLEMENTED|reviewerEnabled + round limit|按需启用，限定每版本两轮；费用由宿主 provider 正常处理|
|E36|后台书签功能有定义但配置默认关闭|NOT_INCLUDED|no background bookmarker|参考功能本就默认关闭；未加入自动后台书签任务|
|E37|数据库可查询的科研工作历史与项目作用域|IMPLEMENTED|SQLite records/events|项目作用域、记录 ID 与事件日志|
|E38|Python 执行实际使用共享命名空间|IMPLEMENTED|Python namespace / R environment|真实持久命名空间，两种语言均实测|
|E39|作者自报已修复只推进到待复核状态|IMPLEMENTED|claimRepair|作者只能推进到 CLAIMED_FIXED|
|E40|待复核状态需要后续审查确认|IMPLEMENTED|explicit resolvedFindingIds|后续独立复核必须明确确认对应发现才会解决|
|E41|记忆区分陈述、观察与推断|IMPLEMENTED|memory.basis|stated / observed / inferred；模型提议需用户确认|
|E42|执行日志和成果生成单元直接关联|IMPLEMENTED|artifact.runId|成果生成单元和原始运行直接关联|
|E43|后台警告与打断作者执行的策略有区别|ADAPTED|explicit review tool|此版采用请求式复核，不复制后台告警中断策略|
|E44|后台数据库工作线程使用 SQLite WAL|ADAPTED|SQLite WAL + owner lock|WAL 持久存储及单宿主写锁；未另起数据库 worker|

## 29 项技能

所有条目都有可加载的 SKILL.md，内容为独立改写的方法与交付约定。模型运行时、GPU、权重和外部账号并未随包安装；这些技能不是 29 个已经部署的推理服务。

|原能力名称|原生技能|运行前提|
|---|---|---|
|alphafold2|[science-alphafold2](../skills/science-alphafold2/SKILL.md)|GPU, ColabFold, locally permitted sequence/MSA service|
|boltz|[science-boltz](../skills/science-boltz/SKILL.md)|GPU, versioned Boltz package and weights|
|borzoi|[science-borzoi](../skills/science-borzoi/SKILL.md)|GPU, Borzoi implementation, matching reference assembly and track annotation|
|chai1|[science-chai1](../skills/science-chai1/SKILL.md)|GPU, chai-lab, licensed weights and inputs|
|compute-env-setup|[science-compute-env-setup](../skills/science-compute-env-setup/SKILL.md)|Local Python/R; optional isolated environment manager|
|customize|[science-customize](../skills/science-customize/SKILL.md)|Science workbench and native DSH configuration|
|diffdock|[science-diffdock](../skills/science-diffdock/SKILL.md)|GPU, DiffDock and matching weights; prepared receptor/ligand|
|esmfold2|[science-esmfold2](../skills/science-esmfold2/SKILL.md)|Compatible Biohub esm/transformers, GPU and ESMFold2 weights|
|evo2|[science-evo2](../skills/science-evo2/SKILL.md)|Compatible GPU, Evo 2 package and explicit weight variant|
|fair-esm2|[science-fair-esm2](../skills/science-fair-esm2/SKILL.md)|fair-esm, PyTorch; CPU/GPU selected for checkpoint size|
|figure-composer|[science-figure-composer](../skills/science-figure-composer/SKILL.md)|Matplotlib/R graphics or another native editable figure tool|
|figure-style|[science-figure-style](../skills/science-figure-style/SKILL.md)|Matplotlib or R graphics|
|indication-dossier|[science-indication-dossier](../skills/science-indication-dossier/SKILL.md)|Public connectors and explicit disease/target scope|
|ligandmpnn|[science-ligandmpnn](../skills/science-ligandmpnn/SKILL.md)|LigandMPNN implementation/weights; prepared structure|
|literature-review|[science-literature-review](../skills/science-literature-review/SKILL.md)|Public literature connectors; full text when available|
|managed-model-endpoints|[science-managed-model-endpoints](../skills/science-managed-model-endpoints/SKILL.md)|User-configured native DSH MCP client and endpoint mapping|
|openfold3|[science-openfold3](../skills/science-openfold3/SKILL.md)|OpenFold3-compatible runtime, GPU, weight access and matching preprocessing|
|paper-narrative|[science-paper-narrative](../skills/science-paper-narrative/SKILL.md)|Recorded analysis artifacts and scoped research question|
|pdf-explore|[science-pdf-explore](../skills/science-pdf-explore/SKILL.md)|Local PDF reader/parser; OCR only when text is unavailable|
|product-self-knowledge|[science-product-self-knowledge](../skills/science-product-self-knowledge/SKILL.md)|Science preset|
|proteinmpnn|[science-proteinmpnn](../skills/science-proteinmpnn/SKILL.md)|ProteinMPNN runtime and weights; validated backbone|
|remote-compute-modal|[science-remote-compute-modal](../skills/science-remote-compute-modal/SKILL.md)|User-owned Modal account/CLI; approved compute plan|
|remote-compute-ssh|[science-remote-compute-ssh](../skills/science-remote-compute-ssh/SKILL.md)|User-configured SSH alias, remote workspace, optional Slurm|
|scgpt|[science-scgpt](../skills/science-scgpt/SKILL.md)|scGPT runtime, matching vocabulary and permitted checkpoint|
|scvi-tools|[science-scvi-tools](../skills/science-scvi-tools/SKILL.md)|scvi-tools, AnnData/Scanpy; counts and batch metadata|
|self-awareness|[science-self-awareness](../skills/science-self-awareness/SKILL.md)|Current project records|
|skill-creator|[science-skill-creator](../skills/science-skill-creator/SKILL.md)|A concrete repeated workflow and its validation evidence|
|solublempnn|[science-solublempnn](../skills/science-solublempnn/SKILL.md)|ProteinMPNN soluble weights and validated structure|
|using-model-endpoint|[science-using-model-endpoint](../skills/science-using-model-endpoint/SKILL.md)|Configured science_endpoint mapping and approved plan|

## 新增 nf-core 能力

在上述 29 项参考能力之外，新增 4 个原生 skills，原生方法共 33 个。自 0.9.3 起另接入 162 项 K-Dense 技能，全部可发现技能共 195 个，见 [集成说明](KDENSE.zh-CN.md)。Nextflow、nf-core/tools、Java、执行器和参考数据由运行环境提供。辅助脚本能生成与调用固定版本命令；包内不包含完整生信运行时。

|新增技能|用途|
|---|---|
|[science-nfcore](../skills/science-nfcore/SKILL.md)|nf-core / Nextflow 生物信息学流程入口：按研究问题选择 RNA-seq、单细胞、ATAC/ChIP-seq、变异检测等 pipeline，核对版本并衔接输入准备、运行与结果解读。|
|[science-nfcore-prepare](../skills/science-nfcore-prepare/SKILL.md)|为选定 nf-core pipeline 准备样本表、参考基因组、参数和执行计划；检查技术重复、配对关系与版本 schema，生成可追溯的运行包。|
|[science-nfcore-results](../skills/science-nfcore-results/SKILL.md)|解读 nf-core / Nextflow 的 MultiQC、trace、pipeline_info 与分析产物；识别失败/部分完成、样本排除和统计限制，形成有证据的生信报告。|
|[science-nfcore-run](../skills/science-nfcore-run/SKILL.md)|调用 Nextflow 执行固定版本的 nf-core 流程，保存实际命令与日志，监测本地/HPC 任务，并在核对缓存和任务状态后精确 resume。|

## 24 类 MCP / 科研数据连接

独立适配公开接口，共 52 项操作。每类只进行一次代表性只读在线检查；其它操作只做了 URL 构造与合同测试，不宣称所有数据库内容、分页、实体映射都已经验证。

|参考服务类别|本版连接器与操作|代表性在线探测|官方接口|
|---|---|---|---|
|mcp_bio|NCBI taxonomy and biological records：`taxonomy_search`、`taxonomy_record`|HTTP_AND_FORMAT_PASS|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|mcp_biomart|Ensembl BioMart and gene identifiers：`registry`、`lookup_symbol`|HTTP_AND_FORMAT_PASS|[文档](https://www.ensembl.org/info/data/biomart/biomart_restful.html)|
|mcp_biorxiv|bioRxiv and medRxiv preprints：`interval`、`doi`|HTTP_AND_FORMAT_PASS|[文档](https://api.biorxiv.org/)|
|mcp_cancer_models|Cancer cohorts and model evidence via cBioPortal：`studies`、`study`、`profiles`|HTTP_AND_FORMAT_PASS|[文档](https://www.cbioportal.org/api/swagger-ui/index.html)|
|mcp_cellguide|CELLxGENE public single-cell collections：`collections`、`collection`|HTTP_AND_FORMAT_PASS|[文档](https://api.cellxgene.cziscience.com/curation/ui/)|
|mcp_chembl|ChEMBL compounds, activity and mechanisms：`molecules`、`activities`、`mechanisms`|HTTP_AND_FORMAT_PASS|[文档](https://www.ebi.ac.uk/chembl/api/data/docs)|
|mcp_chemistry|PubChem compound identity and properties：`properties`、`cid`|HTTP_AND_FORMAT_PASS|[文档](https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest)|
|mcp_clinical_genomics|ClinVar clinical variant assertions：`search`、`record`|HTTP_AND_FORMAT_PASS|[文档](https://www.ncbi.nlm.nih.gov/clinvar/docs/maintenance_use/)|
|mcp_clinical_trials|ClinicalTrials.gov registered studies：`search`、`study`|HTTP_AND_FORMAT_PASS|[文档](https://clinicaltrials.gov/data-api/api)|
|mcp_drug_regulatory|openFDA labels and drug approval records：`labels`、`approvals`|HTTP_AND_FORMAT_PASS|[文档](https://open.fda.gov/apis/)|
|mcp_expression|Expression and functional genomics study metadata：`search`、`study`|HTTP_AND_FORMAT_PASS|[文档](https://www.ebi.ac.uk/biostudies/help)|
|mcp_genes_ontologies|Genes and ontology annotations：`gene`、`ontology`、`xrefs`|HTTP_AND_FORMAT_PASS|[文档](https://rest.ensembl.org/)|
|mcp_genomes|Reference genomes and sequence：`assembly`、`sequence`|HTTP_AND_FORMAT_PASS|[文档](https://rest.ensembl.org/)|
|mcp_human_genetics|GWAS Catalog associations and trait discovery：`studies`、`variant_associations`|HTTP_AND_FORMAT_PASS|[文档](https://www.ebi.ac.uk/gwas/rest/docs/api)|
|mcp_literature|Europe PMC literature and full-text availability：`search`、`fulltext`|HTTP_AND_FORMAT_PASS|[文档](https://europepmc.org/RestfulWebService)|
|mcp_omics_archives|NCBI GEO and SRA public archive discovery：`geo_search`、`sra_search`、`geo_record`|HTTP_AND_FORMAT_PASS|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|mcp_protein_annotation|UniProt protein records and annotation：`search`、`entry`|HTTP_AND_FORMAT_PASS|[文档](https://www.uniprot.org/help/api_queries)|
|mcp_pubmed|PubMed citations and abstracts：`search`、`abstracts`、`summary`|HTTP_AND_FORMAT_PASS|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|mcp_regulation|ENCODE regulatory genomics experiments：`search`、`experiment`|HTTP_AND_FORMAT_PASS|[文档](https://www.encodeproject.org/help/rest-api/)|
|mcp_research_resources|BioProjects and public research resources：`search`、`record`|HTTP_AND_FORMAT_PASS|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|mcp_rna|RNAcentral sequence records：`record`、`annotations`|HTTP_AND_FORMAT_PASS|[文档](https://rnacentral.org/api)|
|mcp_structures_interactions|RCSB structures and STRING functional associations：`structure`、`interactions`|HTTP_AND_FORMAT_PASS|[文档](https://data.rcsb.org/)|
|mcp_variants|Ensembl variants and consequences：`variant`、`consequences`|HTTP_AND_FORMAT_PASS|[文档](https://rest.ensembl.org/)|
|mcp_zinc|ZINC compound lookup：`substance`|UNAVAILABLE_IN_THIS_PROBE|[文档](https://zinc15.docking.org/)|

这些类别的覆盖深度不同：cancer_models 使用 cBioPortal 队列/分子特征，尚未实现原包所有细胞系筛选数据库；cellguide 使用 CELLxGENE 公共集合元数据，未内置 Cell Guide 图形界面；expression、human_genetics 等只包含表内列出的服务。ZINC 代表性请求失败，保留 UNAVAILABLE，不用其他数据库冒名替代。

额外参考项 Ketcher 化学结构编辑器：本版提供 PubChem 化学身份查询及原生 MCP 扩展接口，未内置 Ketcher 前端。因此这是一套可安装、可扩展的科研工作区基础版，并非 Claude Science 全部闭源行为的等价克隆。
