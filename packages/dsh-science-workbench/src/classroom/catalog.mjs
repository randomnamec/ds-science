// Teaching cases are public studies. A lesson plan is not a completed analysis.
import {rnaseqSteps} from './rnaseq-curriculum.mjs';
import {singleCellSteps} from './single-cell-curriculum.mjs';
import {spatialSteps} from './spatial-curriculum.mjs';
import {atacSteps} from './atac-curriculum.mjs';
import {plottingSteps} from './plotting-curriculum.mjs';
import {reconstructionSteps} from './reconstruction-curriculum.mjs';
import {reportSteps} from './report-curriculum.mjs';
import {referenceFor} from './reference-results.mjs';
const t=(en,zh)=>({en,zh});
const studies={
  airway:{id:'airway',pmid:'24926665',doi:'10.1371/journal.pone.0099625',geo:'GSE52778',sra:'SRP033351',
    title:'RNA-Seq transcriptome profiling identifies CRISPLD2 as a glucocorticoid responsive gene that modulates cytokine function in airway smooth muscle cells',
    author:'Himes et al., 2014',assay:'bulk RNA-seq',organism:'Homo sapiens',
    design:t('Four donors, with treated and untreated cells from each donor. The lesson selects the dexamethasone versus untreated comparison; other treatments are excluded explicitly.','四位供体，每位都有处理与未处理细胞。本课只选择地塞米松与未处理的比较，明确排除其他处理。'),
    raw:t('Paired-end FASTQ reads and the original sample metadata.','双端 FASTQ 原始读段和原始样本信息。'),
    limits:t('This is a paired cell-culture study, not a clinical drug-effect estimate. A teaching subset cannot reproduce the full paper.','这是配对的细胞培养研究，不能直接估计临床药效。教学子集不等于完整论文复现。')},
  pbmc:{id:'pbmc',pmid:'28091601',doi:'10.1038/ncomms14049',geo:null,sra:'SRP073767',
    title:'Massively parallel digital transcriptional profiling of single cells',author:'Zheng et al., 2017',assay:'single-cell RNA-seq',organism:'Homo sapiens',
    design:t('Select the human PBMC library from the original archive metadata. A cell is a measurement unit; it is not an independent donor.','从原始归档信息选择人外周血单个核细胞（PBMC）文库。一个细胞是测量单位，不等于一位独立供体。'),
    raw:t('Original FASTQ reads, chemistry, barcode/UMI layout and reference information.','原始 FASTQ、建库版本、细胞条码/UMI 结构和参考信息。'),
    limits:t('The archive contains multiple experiments. Verify the PBMC library and chemistry before selecting reads. A single library does not support a treatment comparison between people.','归档中包含多种实验。选择读段前核对 PBMC 文库与建库版本；单文库不能用于人与人之间的治疗差异检验。')},
};
studies.dlpfc={id:'dlpfc',pmid:'33558695',doi:'10.1038/s41593-020-00787-0',geo:'GSE144136',sra:null,
  title:'Transcriptome-scale spatial gene expression in the human dorsolateral prefrontal cortex',author:'Maynard et al., 2021',assay:'Visium spatial RNA-seq',organism:'Homo sapiens',
  design:t('Choose one named cortex section for the first map; recover donor and section identity from the study metadata. Sections and spots are not independent people.','先选择一张有明确编号的皮层切片练习绘图，并从研究信息恢复供体与切片关系。切片和测量点都不等于独立的人。'),
  raw:t('Original FASTQ reads, tissue image, spatial barcode coordinates and image scale information.','原始 FASTQ、组织图像、空间条码坐标与图像比例信息。'),
  limits:t('Raw reads alone cannot restore the tissue map. Image/coordinate correspondence and the assay-specific counting software must be verified. A single section is exploratory.','仅有原始读段无法恢复组织地图，必须核对图像与坐标对应关系以及实验匹配的计数软件。单张切片仅用于探索。')};
studies.atac={id:'atac',pmid:'24097267',doi:'10.1038/nmeth.2688',geo:'GSE47753',sra:null,
  title:'Transposition of native chromatin for fast and sensitive epigenomic profiling of open chromatin, DNA-binding proteins and nucleosome position',author:'Buenrostro et al., 2013',assay:'ATAC-seq',organism:'Homo sapiens',
  design:t('Use a named GM12878 ATAC library from the original study. First learn accessibility QC and fragment lengths; differential accessibility requires a separate replicated design.','从原研究选择有明确编号的 GM12878 ATAC 文库。先学习可及性质控和片段长度；差异可及性需要另行满足重复与分组设计。'),
  raw:t('Original paired-end FASTQ reads, sample metadata, genome and annotation.','原始双端 FASTQ、样本信息、基因组与注释。'),
  limits:t('This lesson teaches ATAC-seq. ChIP-seq, CUT&Tag and methylation need their own controls and methods; a detected peak is not a proven regulatory effect.','本课讲 ATAC-seq。ChIP-seq、CUT&Tag 与甲基化需要各自的对照与方法；检测到峰不等于证实调控作用。')};

const stages=[
  {id:'question',title:t('What question are we asking?','我们想回答什么问题？'),
    explanation:t('DNA is a cell’s instruction library. RNA is a temporary working copy. Different experiments measure different parts of this process. Start with one question, and identify which biological samples can answer it.','DNA 像细胞的说明书库，RNA 像临时抄出的工作副本。不同实验测量这个过程的不同部分。先提出一个问题，再确认哪些生物样本能够回答它。'),
    why:t('A question determines what to compare. Choosing a chart before the question can produce a beautiful picture that answers the wrong thing.','问题决定比较什么。先选图、后想问题，可能得到漂亮但答非所问的图片。'),
    inspect:t('Find the experimental unit, conditions and controls in the paper and sample sheet.','在论文和样本表中找到实验单位、处理条件与对照。'),
    quiz:{question:t('What should we decide first?','我们应该先确定什么？'),options:[t('The biological question and samples','生物学问题与样本'),t('The plot colors','图的颜色'),t('The result we hope to see','我们想看到的结果')],answer:0,feedback:t('Yes. The question and design guide every later step.','对。问题和实验设计会指导后面的每一步。')}},
  {id:'raw-data',title:t('Find and download the original data','找到并下载最原始的数据'),
    explanation:t('A FASTQ file stores short DNA/RNA-derived sequence reads and a quality score for each letter. PubMed describes the paper; GEO/SRA and ENA link to the data. We first list the real files and their sizes, then download the selected files.','FASTQ 保存一条条由 DNA/RNA 得来的短序列，以及每个字母的质量分数。PubMed 是论文入口；GEO/SRA 和 ENA 提供数据。先列出实际文件与大小，再下载选定文件。'),
    why:t('We need both the measurements and their labels. Without sample identity, treatment labels or barcode information, an analysis can compare the wrong things.','测量数据和标签同样重要。缺少样本身份、处理标签或条码信息，分析就可能比较错对象。'),
    inspect:t('Check accession, library type, read mates, sample labels, file sizes and checksums. A count matrix is a later product, not raw sequencing reads.','核对编号、文库类型、双端对应、样本标签、文件大小与校验值。计数矩阵是后续产物，不是原始测序读段。'),
    quiz:{question:t('Is a downloaded count matrix the same as raw FASTQ?','下载的计数矩阵等于原始 FASTQ 吗？'),options:[t('Yes, they are identical','是，两者完全相同'),t('No, the matrix was calculated from reads','不是，矩阵是从读段计算出来的'),t('Only if it is a CSV','只有 CSV 格式才是')],answer:1,feedback:t('Correct. We record how reads became counts instead of hiding that step.','对。需要记录读段如何变成计数，而不是跳过这一步。')}},
  {id:'qc',title:t('Check the measurements before using them','先检查测量是否可靠'),
    explanation:t('Quality control is like checking a scale before weighing ingredients. We examine sequencing quality, unexpected sequence content and agreement between samples. Different assays need additional checks.','质控就像称食材前检查秤是否正常。我们检查测序质量、异常序列内容和样本间是否一致。不同实验还需要不同的检查。'),
    why:t('A difference may come from a damaged sample or measurement problem. QC helps separate those problems from the biological question.','观察到的差异可能来自坏样本或测量问题。质控帮助我们区分这些问题与真正的生物学问题。'),
    inspect:t('Read the actual QC reports. Explain what is acceptable for this dataset, what is uncertain and what would stop the analysis.','查看实际质控报告。说明对本数据什么可接受、什么仍不确定，以及什么问题会让分析停止。'),
    quiz:{question:t('Should every sample use an unexplained universal cutoff?','每个样本都应该套用没有解释的统一阈值吗？'),options:[t('Yes, biology never matters','应该，生物学背景不重要'),t('Yes, discard half the data','应该，直接丢弃一半数据'),t('No, justify thresholds using the assay and observed distributions','不应该，应结合实验类型和实际分布解释阈值')],answer:2,feedback:t('Correct. A cutoff needs a reason and an audit trail.','对。阈值需要理由，也需要留下记录。')}},
  {id:'measure',title:t('Turn short reads into useful measurements','把短读段变成可比较的测量'),
    explanation:t('A reference genome is a map. Alignment finds where a read fits on that map. Counting summarizes how many observations belong to a gene, cell or region. Barcode-aware assays also preserve which cell or location a read came from.','参考基因组像地图，比对帮助我们找到读段来自地图的哪里。计数把观测汇总到基因、细胞或区域。带条码的实验还必须保留读段来自哪个细胞或位置。'),
    why:t('Short reads are not yet a comparison table. The counting method must match the library and reference, or the table can be misleading.','短读段还不是可以直接比较的表格。计数方法必须匹配文库和参考版本，否则得到的表可能误导我们。'),
    inspect:t('Check reference/annotation compatibility, read assignment, barcode roles and count representation. Preserve the original counts separately.','核对参考与注释是否配套、读段归属、条码含义和计数类型，单独保留原始计数。'),
    quiz:{question:t('What does alignment do?','比对主要做什么？'),options:[t('Find where reads fit on the reference','寻找读段对应的参考位置'),t('Make every gene significant','让每个基因都显著'),t('Choose attractive colors','选择漂亮配色')],answer:0,feedback:t('Yes. Finding a location is a measurement step, not proof of a biological effect.','对。找到位置是测量步骤，还不能证明生物学作用。')}},
  {id:'analysis',title:t('Compare or organize the measurements','比较或整理测量结果'),
    explanation:t('Samples can have different sequencing depth, so comparable measurements need suitable normalization. Statistics then ask whether a pattern is larger than the variation we expect. Exploratory clustering instead organizes similar measurements.','不同样本的测序量可能不同，因此需要合适的标准化。统计分析再判断一种变化是否超过我们预期的波动；探索性的聚类则把相似测量放在一起。'),
    why:t('More reads do not automatically mean stronger biology. Multiple genes also mean many chances for accidental findings, so uncertainty and multiple testing matter.','读段多不自动意味着生物学作用更强。同时检查很多基因会增加偶然发现的机会，因此不确定性与多重检验很重要。'),
    inspect:t('Use the appropriate experimental unit. Keep effect size, uncertainty and adjusted significance separate. Do not test a comparison with missing biological replication.','使用正确的实验单位，区分效应量、不确定性与校正后的显著性。缺少生物学重复时，不强行做比较检验。'),
    quiz:{question:t('Do many cells from one donor equal many independent donors?','同一供体的很多细胞等于很多独立供体吗？'),options:[t('Yes, each cell is a new person','是，每个细胞都等于一个人'),t('No, the donor remains the biological replicate','不是，供体仍是生物学重复'),t('Only after drawing UMAP','画完 UMAP 后才等于')],answer:1,feedback:t('Correct. Cells, spots, reads and lanes are not automatically independent biological replicates.','对。细胞、空间点、读段与测序通道都不自动等于独立生物学重复。')}},
  {id:'figures',title:t('Learn to read and improve the figures','学会读图，再调整图'),
    explanation:t('Start with the axes, units, points and legend. A plot summarizes measurements; its appearance is not evidence by itself. Changing a palette should improve readability without changing the underlying result.','先看坐标轴、单位、点和图例。图形是在概括测量，外观本身不是证据。改配色应当提高可读性，而不是改变底层结果。'),
    why:t('A clear figure lets another person check what you observed and how you calculated it. A reproduced layout is different from a reproduced scientific result.','清楚的图能让别人核对你观察到了什么、如何计算。复现布局和复现科学结果是两件事。'),
    inspect:t('Trace every panel to actual data and code. Label teaching subsets and preserve both the reference and differences.','将每个面板关联到实际数据与代码，标明教学子集，并保留参考图和差异。'),
    quiz:{question:t('Does a figure that looks like the paper prove reproduction?','图看起来像论文，就证明科学结果已经复现了吗？'),options:[t('Yes, appearance is sufficient','是，外观相似就足够'),t('Yes, if the colors match','是，只要颜色一致'),t('No, data, methods and numerical results must also be checked','不是，还需要核对数据、方法和数值结果')],answer:2,feedback:t('Correct. Visual similarity is only one check.','对。外观相似只是检查的一部分。')}},
  {id:'report',title:t('Explain the result and its limits','解释结果，也解释局限'),
    explanation:t('A report connects a question to the data, method, actual result and limitations. Write “we observed” for measurements and “this may suggest” for interpretations that still need testing.','报告把问题、数据、方法、实际结果和局限连接起来。对测量写“我们观察到”，对仍需验证的解释写“这可能提示”。'),
    why:t('Another learner should be able to follow the evidence and repeat the calculation. Honest uncertainty is part of good science.','另一位学习者应该能够沿着证据理解并重复计算。诚实说明不确定性，是做好科学的一部分。'),
    inspect:t('Link statements to output files, retain code and versions, and distinguish completed checks from checks not run.','把结论关联到输出文件，保留代码和版本，区分已经完成与尚未运行的检查。'),
    quiz:{question:t('What should an interpretation report include?','解读报告应该包含什么？'),options:[t('Evidence, methods and limitations','证据、方法与局限'),t('Only exciting findings','只写令人兴奋的发现'),t('Claims without sources','不带来源的结论')],answer:0,feedback:t('Yes. A completed program does not automatically mean a validated biological conclusion.','对。程序完成不自动等于生物学结论已经验证。')}},
];

const definitions=[
 ['rnaseq','airway',t('From RNA reads to a paired drug-response comparison','从 RNA 读段到配对药物响应比较'),['nf-core/rnaseq','PyDESeq2 / DESeq2'],t('Does dexamethasone change RNA abundance within the same donor?','同一供体内，地塞米松是否改变 RNA 丰度？'),
  'Resolve and select the eight dexamethasone/untreated samples from four donors; exclude albuterol combinations. Use a paired design such as ~ donor + treatment after validating metadata. Process original FASTQ with a pinned nf-core/rnaseq workflow and compatible references. Check gene-count representation before differential expression.'],
 ['single-cell','pbmc',t('From barcoded reads to blood-cell groups','从带条码的读段认识血细胞群'),['Assay-compatible counting','Scanpy'],t('Which cell groups are present in a verified PBMC library?','已核实的 PBMC 文库中有哪些细胞群？'),
  'Resolve the PBMC library and verify the original 10x chemistry/read structure. Use a compatible counter (for example STARsolo or a licensed Cell Ranger installation) with explicit barcode/UMI layout. Do not generically trim barcode reads. Preserve sparse raw counts; inspect cell QC distributions and doublets, then PCA/neighbors/UMAP and evidence-based marker annotation. Do not infer treatment effects from a single library.'],
 ['spatial','dlpfc',t('From reads and tissue to a brain-expression map','从读段与组织建立脑切片表达地图'),['Assay-compatible spatial counting','Scanpy / R'],t('Where do gene-expression patterns lie within a named cortex section?','一张有明确编号的皮层切片中，基因表达模式位于哪里？'),
  'Resolve the GEO-linked original SRA study and select one named section. Obtain its raw FASTQ, tissue image, spatial barcodes, coordinates and scales from the authoritative study resources. Verify a compatible Visium counting installation and reference; do not silently substitute a published matrix. Match expression, coordinates and image before spatial QC/maps. A single section is exploratory, not an independent-donor group comparison.'],
 ['epigenetics','atac',t('From ATAC reads to accessible chromatin','从 ATAC 读段认识开放染色质'),['nf-core/atacseq','deepTools'],t('Which regions show accessibility, and are the measurements credible?','哪些区域呈现可及性，这些测量可靠吗？'),
  'Resolve the GEO-linked SRA study; select a named GM12878 ATAC library and retain original sample labels. Use pinned nf-core/atacseq with compatible genome/annotation/blacklist. Examine mitochondrial fraction, duplicates, fragment lengths, TSS enrichment and FRiP where available. Distinguish exploratory peaks from replicated differential accessibility; this is not a universal ChIP/CUT&Tag/methylation pipeline.'],
 ['plotting','airway',t('Make and refine a volcano plot from real RNA-seq','用真实 RNA-seq 结果绘制和调整火山图'),['RNA-seq prerequisite','ggplot2 / matplotlib'],t('How do we show change size and statistical uncertainty clearly?','怎样清楚地展示变化幅度与统计不确定性？'),
  'Start from the same original airway FASTQ and paired analysis, or reuse provenanced outputs from the rnaseq lesson. Do not download a normalized matrix and label it raw. Build a volcano plot from complete validated differential results: log2 fold change and adjusted significance, handling missing/zero p values explicitly. Show actual thresholds, labels, source code and an before/after style comparison without changing statistics.'],
 ['reconstruction','atac',t('Rebuild a paper’s fragment-length figure','复现论文中的片段长度图'),['ATAC prerequisite','FigureRecipe / R / Python'],t('Can the original ATAC reads recover the fragment-length pattern in Figure 2a?','原始 ATAC 读段能否恢复图 2a 中的片段长度模式？'),
  'Use Buenrostro 2013 Figure 2a as the reference. Start with original matching GM12878 ATAC FASTQ and alignment, or reuse verified outputs of the epigenetics lesson. Recover paired fragment lengths using the actual alignment/filtering decisions. Rebuild a histogram/distribution from those measurements; record binning, normalization, sample selection and differences from the original. Do not use synthetic points or claim pixel similarity proves the whole paper.'],
 ['report','airway',t('Write an evidence-linked RNA-seq interpretation','撰写有证据关联的 RNA-seq 解读'),['RNA-seq prerequisite','science_synthesis_register'],t('What can this paired experiment support, and what remains uncertain?','这个配对实验支持什么，哪些问题仍不确定？'),
  'Start with original airway FASTQ and paired-analysis outputs, or reuse verified rnaseq lesson outputs with provenance. Produce a beginner-readable report connecting actual QC, model, contrasts, effect sizes, corrected tests and figures. Explain donor pairing and cell-culture limits. Register actual evidence sources and findings; fix the report using synthesis tools. Mark independent/visual reviews NOT_RUN unless they actually occurred.'],
];
const caseExplanations={
  rnaseq:{measure:t('Here we count RNA-derived reads per gene for each donor and condition. Think of a gene as a recipe and RNA copies as how often the kitchen requested it. Preserve raw counts before normalization.','这里按基因统计每位供体、每种条件的 RNA 读段。可以把基因想成一道菜的做法，RNA 副本像厨房请求使用这份做法的次数。标准化前保留原始计数。'),analysis:t('Compare treated and untreated cells within the same donor, then combine the evidence across donors. Pairing is like measuring each person before and after a change, rather than comparing unrelated people. The model must include donor and treatment.','先比较同一供体的处理与未处理细胞，再综合不同供体的证据。配对像比较同一个人变化前后，而不是随意比较两个不同的人。统计模型要考虑供体和处理。')},
  'single-cell':{measure:t('A cell barcode is an address label telling us which cell produced a read. A UMI is a molecule label that helps avoid counting copied versions repeatedly. The counter must understand this library’s exact barcode layout.','细胞条码像地址标签，告诉我们读段来自哪个细胞；UMI 是分子标签，帮助避免把扩增出的复制品反复计数。计数程序必须理解这一文库的具体条码结构。'),analysis:t('Group cells with similar expression patterns and examine marker genes to suggest cell types. UMAP is a summary map, not a photograph of cells or proof of a new cell type. A cluster label needs supporting markers and uncertainty.','把表达模式相似的细胞归组，再查看标记基因推测细胞类型。UMAP 是概括性的地图，不是细胞照片，也不能独自证明出现了新细胞类型。群体注释需要标记基因支持并说明不确定性。')},
  spatial:{measure:t('A spatial barcode is an address on the tissue slide. We keep that address when counting reads, then align the count table with the tissue image and coordinate scale. One capture spot can contain several cells.','空间条码是组织玻片上的地址。计数时保留地址，再将计数表与组织图像和坐标比例对应起来。一个测量点可能包含多个细胞。'),analysis:t('Map expression onto one verified cortex section and look for regional patterns. Nearby spots are related spatially; thousands of spots are not thousands of independent people. Check the image registration before interpreting a pattern.','把表达映射回一张核实过的皮层切片，观察不同区域的模式。相邻测量点在空间上有关联；几千个点不等于几千位独立的人。解释模式前先核对图像配准。')},
  epigenetics:{measure:t('ATAC-seq measures which DNA regions are accessible to the enzyme. An open book page is a useful analogy, but accessibility does not by itself show that a gene is active. Paired reads also let us estimate fragment lengths.','ATAC-seq 测量哪些 DNA 区域容易被酶接触，可以类比为书本中展开的页。但容易接触不直接证明某个基因正在工作。双端读段还帮助估计片段长度。'),analysis:t('Look for enriched accessible regions and check the signal around transcription start sites. Peaks are detected signals, not automatically treatment differences or proof of a particular regulator. Differential testing needs a suitable replicated design.','寻找可及性信号富集的区域，并检查转录起始位置周围的信号。峰是检测到的信号，不自动等于处理差异，也不能单独证明某个调控因子的作用。差异检验需要合适的重复设计。')},
  plotting:{analysis:t('First obtain the real paired RNA-seq statistics. A volcano plot puts change size on one axis and statistical evidence on the other. Large change and strong evidence are different properties; neither a palette nor a label can replace them.','先取得真实配对 RNA-seq 的统计结果。火山图将变化幅度放在一个轴上，将统计证据放在另一个轴上。变化大与证据强是不同性质，配色和标签不能替代它们。'),figures:t('Read the axis definitions and significance correction first. Then compare the original and refined plot made from the same result table. Adjust labels, palette and dimensions without altering the measurements or statistical tests.','先读懂坐标轴定义与显著性校正，再比较用同一结果表绘制的初稿和调整稿。可以改变标签、配色与尺寸，但不能改变测量或统计检验。')},
  reconstruction:{analysis:t('Use paired ATAC alignment records to measure actual fragment lengths. The reference is Figure 2a of Buenrostro 2013. Match the sample and filtering choices before comparing the distribution. A histogram counts measurements in length intervals.','从双端 ATAC 比对记录测量实际片段长度。参考图是 Buenrostro 2013 的图 2a。比较分布前先对应样本与过滤条件。直方图是在不同长度区间统计观测数量。'),figures:t('Rebuild the length distribution from measured fragments, then document bin width, normalization and differences from the paper. A smaller exercise dataset may miss the full pattern. Do not invent points to make the shape match.','从实际片段重画长度分布，再记录区间宽度、标准化和与论文的差异。较小的练习数据可能无法恢复完整模式，不应编造点来追求形状一致。')},
  report:{analysis:t('Collect the actual airway analysis outputs: QC, paired model, gene statistics and figures. Keep observations separate from interpretation. A change in RNA abundance does not by itself prove a clinical treatment effect.','收集实际气道细胞分析输出，包括质控、配对模型、基因统计与图形。区分观察和解释。RNA 丰度的变化本身不能证明临床治疗效果。'),report:t('Write one plain-language claim at a time and point to its actual table or figure. Explain the donor pairing, sample size and cell-culture limitations. State which reviews have happened and which have not.','每次写清楚一项结论，并指出实际支持它的表或图。解释供体配对、样本量和细胞培养研究的局限，说明哪些复核已经进行、哪些还没有。')},
};
// Pipeline curricula: one real analysis step per page, with method choices,
// visible prompts and nf-core mapping. The generic stages above remain a
// fallback for a lesson without a curriculum.
const curricula={rnaseq:rnaseqSteps,'single-cell':singleCellSteps,spatial:spatialSteps,epigenetics:atacSteps,plotting:plottingSteps,reconstruction:reconstructionSteps,report:reportSteps};
const nfcorePipelines={rnaseq:'nf-core/rnaseq','single-cell':'nf-core/scrnaseq',spatial:'nf-core/spatialvi',epigenetics:'nf-core/atacseq',plotting:'nf-core/differentialabundance',reconstruction:'nf-core/atacseq',report:'nf-core/differentialabundance'};
export const computeTargets=['local','remote'];
export const dataScopes=['subset','full'];
export const lessons=definitions.map(([id,studyId,title,methods,question,recipe])=>({id,title,question,methods,recipe,study:studies[studyId],
  curriculum:curricula[id]?.length?'pipeline-v2':'generic-v1',nfcore:nfcorePipelines[id],
  steps:curricula[id]?.length?curricula[id]:stages.map(step=>({...step,explanation:caseExplanations[id]?.[step.id]??step.explanation})),
  reference:referenceFor(id),
  sourceURL:'https://pubmed.ncbi.nlm.nih.gov/'+studies[studyId].pmid+'/',
  dataURL:studies[studyId].geo?'https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc='+studies[studyId].geo:'https://www.ncbi.nlm.nih.gov/sra/?term='+studies[studyId].sra,
  verifiedPublicationAt:'2026-10-12',executionValidation:'NOT_RUN'}));
// Resolve the method a step uses: its own choice, the choice of the step it
// branches from, or the recommended method.
export function chosenMethod(lesson,stepIndex,choices={}){
  const step=lesson.steps[stepIndex];const source=step?.branchFrom?lesson.steps.find(item=>item.id===step.branchFrom):step;
  if(!source?.methods)return null;const id=choices[source.id];
  return source.methods.find(item=>item.id===id)??source.methods.find(item=>item.recommended)??source.methods[0];
}
export function lessonById(id){const lesson=lessons.find(item=>item.id===id);if(!lesson)throw Object.assign(new Error('CLASSROOM_LESSON_UNKNOWN'),{code:'CLASSROOM_LESSON_UNKNOWN'});return lesson;}
export const localize=(value,language)=>typeof value==='object'&&value?.en&&value?.zh?value[language==='zh'?'zh':'en']:value;
