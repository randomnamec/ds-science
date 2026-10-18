# 功能清单

Science Workbench 的工作区功能、技能入口和公开数据连接器。具体分析依赖、参考数据、模型权重和远程账号按任务准备。

## 工作区功能

|模块|功能|入口|使用方法|
|---|---|---|---|
|使用指南与教程|七张手绘卡片、七门课程和 78 个步骤|使用指南 → 分析模块 → 进入教程|准备材料、查看方法、完成练习并保存当前会话的学习进度。|
|技能检索|按名称、描述和任务检索工作台及 K-Dense 技能|science_discover / science-workbench skills|按需加载正文，运行前检查具体依赖。|
|公开数据检索|24 类公开科研数据连接器|science_connector_catalog / science_connector|按实体和参数查询，保存响应和来源。|
|证据与报告|来源、文本片段、结论、检索记录和固定报告|科学证据工作流|让结论关联到来源及成果版本。|
|Python/R 分析|隔离作业、运行记录、输入与输出成果|science_run|跨作业使用文件传递数据，运行前检查环境和资源。|
|计算资源|本地、SSH、Slurm 及已配置的计算连接|本地与远程计算配置|选择执行资源，核对权限、资源限额和运行环境。|
|文件与终端|目录浏览、图片/PDF/文本/表格/Notebook 预览|会话顶部「服务器」|选择本地或已配置服务器，查看文件并连接终端。|
|任务管理|计划、资源授权、状态、日志与取消|任务账本与计算工作流|授权绑定项目、会话和具体输入输出；查看实际执行状态。|
|成果版本|内容快照、父版本、依赖和生成运行记录|science_artifact / 成果卡|文件更新生成新版本，已有引用保留原版本。|
|绘图模板|7 类核心绘图技能、72 套模板、32 类组学 477 套预设|science-workbench figure|选择模板、导入结果表、调整参数并导出图表或脚本。|
|参考图复现|参考图解释、数据契约、绘图任务与分层检查|参考图复现工作流|核对图中元素、输入数据及目标输出。|
|交互调参|Python/R 绘图预览、Shiny 控件和导出|Shiny 调参 / science-workbench figure studio|渲染后可立即打开，也可使用输出目录中的重开入口。|
|nf-core 流程|流程发现、样本表检查、准备、运行和恢复|science-workbench nfcore|固定流程版本、样本关系、参考数据和计算资源。|
|独立复核|独立上下文、问题记录、修订与复核状态|science_workflow_complete / 复核配置|指定成果及证据，按模型配置和预算执行复核。|
|成果续接|固定成果版本的后续问题与会话分支|成果卡「从此版本继续研究」|保留输入版本，继续追踪后续成果。|
|代码与复跑|实际代码导出、复跑包和输出比较|science-workbench replay|在新目录中运行已确认的代码并比较产物。|

## 科研技能

当前可发现 196 项技能：34 项工作台方法，以及 162 项 K-Dense 技能。使用 `science-workbench skills search` 检索，使用 `skills info` 查看方法及资源位置。

|工作台技能|用途|运行前提|
|---|---|---|
|[science-alphafold2](../skills/science-alphafold2/SKILL.md)|AlphaFold2 / ColabFold 蛋白结构预测；单体、多聚体和 MSA 质量核查。|GPU, ColabFold, locally permitted sequence/MSA service|
|[science-boltz](../skills/science-boltz/SKILL.md)|Boltz 结构及蛋白配体复合物预测，区分置信度和亲和力输出。|GPU, versioned Boltz package and weights|
|[science-borzoi](../skills/science-borzoi/SKILL.md)|Borzoi DNA 序列到功能轨道预测与变异效应比较。|GPU, Borzoi implementation, matching reference assembly and track annotation|
|[science-chai1](../skills/science-chai1/SKILL.md)|Chai-1 多分子复合物建模与结构置信度检查。|GPU, chai-lab, licensed weights and inputs|
|[science-compute-env-setup](../skills/science-compute-env-setup/SKILL.md)|科研 Python/R 环境诊断、依赖隔离和运行环境记录。|Local Python/R; optional isolated environment manager|
|[science-customize](../skills/science-customize/SKILL.md)|科研工作区定制：偏好、项目记忆、技能和审查配置。|Science workbench and native DSH configuration|
|[science-diffdock](../skills/science-diffdock/SKILL.md)|DiffDock 蛋白配体姿态预测、配体准备和候选姿态复核。|GPU, DiffDock and matching weights; prepared receptor/ligand|
|[science-esmfold2](../skills/science-esmfold2/SKILL.md)|Biohub ESMFold2 多分子结构预测；勿与 fair-esm 的旧 ESMFold 混用。|Compatible Biohub esm/transformers, GPU and ESMFold2 weights|
|[science-evo2](../skills/science-evo2/SKILL.md)|Evo 2 DNA 语言模型打分、嵌入与序列比较。|Compatible GPU, Evo 2 package and explicit weight variant|
|[science-fair-esm2](../skills/science-fair-esm2/SKILL.md)|Meta fair-esm ESM-2 蛋白嵌入与掩码突变打分。|fair-esm, PyTorch; CPU/GPU selected for checkpoint size|
|[science-figure-composer](../skills/science-figure-composer/SKILL.md)|科研多面板图排版、源文件拼装与图注一致性核查。|Matplotlib/R graphics or another native editable figure tool|
|[science-figure-reconstruction](../skills/science-figure-reconstruction/SKILL.md)|解析论文/截图/数据库参考图，拆分 panel，建立 FigureRecipe 与数据契约，用已有 R/Python 原生适配器复现并在认证 Shiny 调参；区分科学复算、视觉风格、近似取点与未运行验证。|按技能说明检查运行环境、输入和所需软件。|
|[science-figure-style](../skills/science-figure-style/SKILL.md)|科研作图风格：颜色、字体、误差线、单位与可读性。|Matplotlib or R graphics|
|[science-indication-dossier](../skills/science-indication-dossier/SKILL.md)|靶点或适应证研究档案：机制、遗传、药理、临床与证据冲突。|Public connectors and explicit disease/target scope|
|[science-ligandmpnn](../skills/science-ligandmpnn/SKILL.md)|LigandMPNN 结合配体环境的蛋白序列设计。|LigandMPNN implementation/weights; prepared structure|
|[science-literature-review](../skills/science-literature-review/SKILL.md)|文献检索、滚雪球追踪、证据分级与可追溯综合。|Public literature connectors; full text when available|
|[science-managed-model-endpoints](../skills/science-managed-model-endpoints/SKILL.md)|科研模型服务登记与可用性检查，使用原生 MCP 配置。|User-configured native DSH MCP client and endpoint mapping|
|[science-nfcore](../skills/science-nfcore/SKILL.md)|nf-core / Nextflow 生物信息学流程入口：选择 RNA-seq、单细胞、ATAC/ChIP-seq、变异检测等 pipeline；支持 Docker 封装运行环境，衔接输入准备、运行与结果解读。|按技能说明检查运行环境、输入和所需软件。|
|[science-nfcore-prepare](../skills/science-nfcore-prepare/SKILL.md)|为选定 nf-core pipeline 准备样本表、参考基因组、参数和执行计划；检查技术重复、配对关系与版本 schema，生成可追溯的运行包。|按技能说明检查运行环境、输入和所需软件。|
|[science-nfcore-results](../skills/science-nfcore-results/SKILL.md)|解读 nf-core / Nextflow 的 MultiQC、trace、pipeline_info 与分析产物；识别失败/部分完成、样本排除和统计限制，形成有证据的生信报告。|按技能说明检查运行环境、输入和所需软件。|
|[science-nfcore-run](../skills/science-nfcore-run/SKILL.md)|调用 Nextflow 执行固定版本的 nf-core 流程，保存实际命令与日志，监测本地/HPC 任务，并在核对缓存和任务状态后精确 resume。|按技能说明检查运行环境、输入和所需软件。|
|[science-openfold3](../skills/science-openfold3/SKILL.md)|OpenFold3 生物分子复合物结构预测与方法比较。|OpenFold3-compatible runtime, GPU, weight access and matching preprocessing|
|[science-paper-narrative](../skills/science-paper-narrative/SKILL.md)|论文叙事：主张与图表、统计、原始证据逐项对应。|Recorded analysis artifacts and scoped research question|
|[science-pdf-explore](../skills/science-pdf-explore/SKILL.md)|论文 PDF 阅读、图表定位、页码证据与 OCR 不确定性。|Local PDF reader/parser; OCR only when text is unavailable|
|[science-product-self-knowledge](../skills/science-product-self-knowledge/SKILL.md)|Science 插件功能、限制、任务状态及科研工作区操作。|Science preset|
|[science-proteinmpnn](../skills/science-proteinmpnn/SKILL.md)|ProteinMPNN 固定骨架的蛋白序列设计。|ProteinMPNN runtime and weights; validated backbone|
|[science-remote-compute-modal](../skills/science-remote-compute-modal/SKILL.md)|Modal 云端 GPU 运行、费用边界、产物回收与停止。|User-owned Modal account/CLI; approved compute plan|
|[science-remote-compute-ssh](../skills/science-remote-compute-ssh/SKILL.md)|SSH / Slurm 科研计算：提交、续查、取消和输出校验。|User-configured SSH alias, remote workspace, optional Slurm|
|[science-scgpt](../skills/science-scgpt/SKILL.md)|scGPT 单细胞基础模型：词表、预处理、嵌入和外推检查。|scGPT runtime, matching vocabulary and permitted checkpoint|
|[science-scvi-tools](../skills/science-scvi-tools/SKILL.md)|scVI/scANVI 单细胞建模、批次校正与标签转移。|scvi-tools, AnnData/Scanpy; counts and batch metadata|
|[science-self-awareness](../skills/science-self-awareness/SKILL.md)|科研任务自检：证据、假设、待验证项和能力边界。|Current project records|
|[science-skill-creator](../skills/science-skill-creator/SKILL.md)|把验证过的科研流程写成可发现、可复用的 DSH skill。|A concrete repeated workflow and its validation evidence|
|[science-solublempnn](../skills/science-solublempnn/SKILL.md)|SolubleMPNN 可溶蛋白背景下的序列设计与溶解性假设。|ProteinMPNN soluble weights and validated structure|
|[science-using-model-endpoint](../skills/science-using-model-endpoint/SKILL.md)|调用已配置科研模型端点并保存输入输出、费用与失败证据。|Configured science_endpoint mapping and approved plan|

K-Dense 技能使用 `kdense-*` 名称；脚本、资源和依赖说明见 [K-Dense 使用说明](KDENSE.zh-CN.md)。技能文件随插件提供，具体分析包、权重和外部服务在使用环境中检查。

## 公开数据连接器

共 24 类、52 项操作。`science_connector_catalog` 返回操作名与参数，`science-workbench mcp-config` 输出 DSH 原生 MCP client 配置。

|类别|操作|接口文档|
|---|---|---|
|NCBI taxonomy and biological records (bio)|`taxonomy_search`、`taxonomy_record`|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|Ensembl BioMart and gene identifiers (biomart)|`registry`、`lookup_symbol`|[文档](https://www.ensembl.org/info/data/biomart/biomart_restful.html)|
|bioRxiv and medRxiv preprints (biorxiv)|`interval`、`doi`|[文档](https://api.biorxiv.org/)|
|Cancer cohorts and model evidence via cBioPortal (cancer_models)|`studies`、`study`、`profiles`|[文档](https://www.cbioportal.org/api/swagger-ui/index.html)|
|CELLxGENE public single-cell collections (cellguide)|`collections`、`collection`|[文档](https://api.cellxgene.cziscience.com/curation/ui/)|
|ChEMBL compounds, activity and mechanisms (chembl)|`molecules`、`activities`、`mechanisms`|[文档](https://www.ebi.ac.uk/chembl/api/data/docs)|
|PubChem compound identity and properties (chemistry)|`properties`、`cid`|[文档](https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest)|
|ClinVar clinical variant assertions (clinical_genomics)|`search`、`record`|[文档](https://www.ncbi.nlm.nih.gov/clinvar/docs/maintenance_use/)|
|ClinicalTrials.gov registered studies (clinical_trials)|`search`、`study`|[文档](https://clinicaltrials.gov/data-api/api)|
|openFDA labels and drug approval records (drug_regulatory)|`labels`、`approvals`|[文档](https://open.fda.gov/apis/)|
|Expression and functional genomics study metadata (expression)|`search`、`study`|[文档](https://www.ebi.ac.uk/biostudies/help)|
|Genes and ontology annotations (genes_ontologies)|`gene`、`ontology`、`xrefs`|[文档](https://rest.ensembl.org/)|
|Reference genomes and sequence (genomes)|`assembly`、`sequence`|[文档](https://rest.ensembl.org/)|
|GWAS Catalog associations and trait discovery (human_genetics)|`studies`、`variant_associations`|[文档](https://www.ebi.ac.uk/gwas/rest/docs/api)|
|Europe PMC literature and full-text availability (literature)|`search`、`fulltext`|[文档](https://europepmc.org/RestfulWebService)|
|NCBI GEO and SRA public archive discovery (omics_archives)|`geo_search`、`sra_search`、`geo_record`|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|UniProt protein records and annotation (protein_annotation)|`search`、`entry`|[文档](https://www.uniprot.org/help/api_queries)|
|PubMed citations and abstracts (pubmed)|`search`、`abstracts`、`summary`|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|ENCODE regulatory genomics experiments (regulation)|`search`、`experiment`|[文档](https://www.encodeproject.org/help/rest-api/)|
|BioProjects and public research resources (research_resources)|`search`、`record`|[文档](https://www.ncbi.nlm.nih.gov/books/NBK25501/)|
|RNAcentral sequence records (rna)|`record`、`annotations`|[文档](https://rnacentral.org/api)|
|RCSB structures and STRING functional associations (structures_interactions)|`structure`、`interactions`|[文档](https://data.rcsb.org/)|
|Ensembl variants and consequences (variants)|`variant`、`consequences`|[文档](https://rest.ensembl.org/)|
|ZINC compound lookup (zinc)|`substance`|[文档](https://zinc15.docking.org/)|

公开服务的可用性和数据范围按实际响应核对。`cancer_models` 查询 cBioPortal 队列与分子特征；`cellguide` 查询 CELLxGENE 公共集合元数据。

## 常用操作

- [使用指南](USAGE_HELP.zh-CN.md)与[分析教程](CLASSROOM.zh-CN.md)
- [环境、模型与权限配置](CONFIGURATION.md)
- [文件与终端](WORKSPACE_TERMINAL.zh-CN.md)
- [本地与远程计算](REMOTE_COMPUTE.zh-CN.md)
- [nf-core](NFCORE.zh-CN.md)与[Docker 方式](NFCORE_DOCKER.zh-CN.md)
- [参考图复现](FIGURE_RECONSTRUCTION.zh-CN.md)与[图形编辑](PLOT_EDITOR.zh-CN.md)
- [科学证据与报告](SCIENCE_EVIDENCE.zh-CN.md)
