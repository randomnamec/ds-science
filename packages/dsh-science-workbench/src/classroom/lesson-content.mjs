// Course introductions belong to the analysis module, not to the source paper.
// A paper can support several courses with different inputs and learning goals.
const t=(en,zh)=>({en,zh});
export const lessonContent={
  rnaseq:{
    title:t('RNA-seq analysis tutorial','转录组分析教程'),
    caseTitle:t('Dexamethasone response in airway smooth muscle cells','案例：地塞米松处理后的气道平滑肌细胞'),
    question:t('Compare gene expression before and after dexamethasone treatment within each donor.','比较同一供体的细胞在地塞米松处理前后的基因表达变化。'),
    learningFocus:[t('Read the sample sheet and build the paired model ~ donor + treatment.','整理样本表，建立 ~ donor + treatment 配对模型。'),t('Download FASTQ, check file integrity and review read quality.','下载 FASTQ，校验文件并检查读段质量。'),t('Compare alignment and quantification methods and build a gene-count matrix.','比较比对与定量方法，生成基因计数矩阵。'),t('Run differential expression and read effect sizes and adjusted p values.','进行差异表达分析，阅读变化幅度和校正后 p 值。'),t('Make volcano plots, heatmaps and pathway summaries.','绘制火山图、热图，整理通路分析结果。')],
    inputs:t('Paired-end FASTQ and a sample sheet for 8 samples from 4 donors.','4 位供体的 8 个样本：双端 FASTQ 和样本表。'),
    design:t('Each donor contributes an untreated and a dexamethasone-treated sample. Include donor in the model.','每位供体各有一个未处理样本和一个地塞米松处理样本，分析时将供体纳入模型。'),
    note:t('This course uses the dexamethasone comparison in GSE52778.','本课使用 GSE52778 中的地塞米松处理组与未处理组。'),
    teacherExample:t('Why include donor in the model?','为什么模型里要加入供体？'),
    practice:{subset:t('Use fewer paired reads from every selected sample to practise QC, counting and the model. Keep all 4 donor pairs; discuss how lower depth affects gene detection.','保留 4 位供体的配对关系，对每个样本抽取较少的双端读段，练习质控、计数和建模，观察测序深度对基因检出的影响。'),full:t('Process all reads for the selected 8 samples. Compare sample QC, estimate treatment effects and review differential genes and pathways.','处理选定 8 个样本的全部读段，比较样本质控，估计处理效应，检查差异基因与通路结果。')}
  },
  'single-cell':{
    title:t('Single-cell sequencing analysis tutorial','单细胞测序分析教程'),
    caseTitle:t('Cell types in human peripheral blood','案例：人外周血中的细胞类型'),
    question:t('Identify the main immune-cell groups in a PBMC library using expression profiles and marker genes.','根据表达谱和标记基因，识别人外周血单个核细胞（PBMC）文库中的主要免疫细胞群。'),
    learningFocus:[t('Read cell barcodes and UMIs and select a compatible counter.','认识细胞条码和 UMI，选择与建库版本匹配的计数方法。'),t('Check empty droplets, cell quality and possible doublets.','检查空液滴、细胞质量和可能的双细胞。'),t('Normalize counts and select highly variable genes.','进行标准化，筛选高变基因。'),t('Build PCA, a neighbor graph, UMAP and cell clusters.','完成 PCA、邻近图、UMAP 和细胞聚类。'),t('Annotate cell types with marker genes and save the analysis object.','用标记基因注释细胞类型，保存分析对象。')],
    inputs:t('PBMC FASTQ, library chemistry, barcode/UMI layout and genome reference.','PBMC 原始 FASTQ、建库版本、条码与 UMI 结构，以及参考基因组。'),
    design:t('Select a human PBMC library from SRP073767 and record its Run accession and chemistry.','从 SRP073767 选择人 PBMC 文库，记录 Run 编号和建库版本。'),
    note:t('The exercise describes cell populations within this library.','本课分析这份文库中的细胞组成。'),
    teacherExample:t('How do marker genes help name a cell cluster?','怎样根据标记基因判断细胞群的类型？'),
    practice:{subset:t('After checking read structure, sample matched reads without changing cell barcodes or UMIs. Practise counting, filtering and annotation; examine how reduced depth affects small cell groups.','核对读段结构后，成对抽样并保留细胞条码和 UMI，练习计数、过滤与注释，观察低深度对小细胞群的影响。'),full:t('Count the complete selected PBMC library and assess cell QC, doublets, cluster stability and marker support.','对选定 PBMC 文库完整计数，检查细胞质控、双细胞、聚类稳定性及标记基因的支持情况。')}
  },
  spatial:{
    title:t('Spatial transcriptomics analysis tutorial','空间转录组分析教程'),
    caseTitle:t('Gene expression across a human cortex section','案例：人脑皮层切片中的基因表达'),
    question:t('Map gene expression onto a cortex section and identify tissue regions.','把基因表达映射到脑皮层切片，识别组织区域及其表达特征。'),
    learningFocus:[t('Match FASTQ, tissue image, spot coordinates and image scales.','对应 FASTQ、组织图像、测量点坐标和图像比例。'),t('Count spatial reads and check image registration.','完成空间计数，检查图像配准。'),t('Review spot quality and normalize expression.','检查测量点质量，进行表达标准化。'),t('Find spatially variable genes and cluster tissue domains.','寻找空间变异基因，对组织区域聚类。'),t('Overlay marker expression on the tissue image.','把标记基因表达叠加到组织图像上。')],
    inputs:t('FASTQ for one section, its tissue image, coordinates and scale factors.','同一张切片的 FASTQ、组织图像、测量点坐标和比例信息。'),
    design:t('Use a named DLPFC section, starting with sample 151673 after checking the archive.','从 DLPFC 研究中选择有编号的切片，核对归档后以 151673 为练习对象。'),
    note:t('A capture spot may contain several cells; interpret it alongside the image.','一个测量点可能覆盖多个细胞，结合组织图像解读表达。'),
    teacherExample:t('Why must image coordinates match the expression matrix?','为什么表达矩阵必须与图像坐标对应？'),
    practice:{subset:t('Keep the complete tissue image and coordinate table while using fewer matched reads. Practise registration and spot QC, then inspect a few marker maps.','保留完整组织图像和坐标表，使用较少的配对读段练习配准、测量点质控和标记基因绘图。'),full:t('Process all reads from the selected section and compare spatial domains, spatially variable genes and tissue annotations.','处理选定切片的全部读段，比较空间区域、空间变异基因与组织标注。')}
  },
  epigenetics:{
    title:t('ATAC-seq analysis tutorial','ATAC-seq 分析教程'),
    caseTitle:t('Open chromatin in GM12878 cells','案例：GM12878 细胞的开放染色质'),
    question:t('Locate accessible chromatin regions in GM12878 cells and assess library quality.','定位 GM12878 细胞中的开放染色质区域，检查文库质量。'),
    learningFocus:[t('Understand Tn5 and check paired-end read quality.','理解 Tn5 的作用，检查双端读段质量。'),t('Trim adapters, align reads and handle duplicates.','修剪接头、比对读段并处理重复片段。'),t('Read fragment-length distributions and TSS enrichment.','阅读片段长度分布和 TSS 富集结果。'),t('Call peaks and calculate FRiP.','检测开放染色质峰，计算 FRiP。'),t('Plot coverage and annotate peaks.','绘制覆盖度图，注释峰的位置。')],
    inputs:t('GM12878 paired-end FASTQ, sample metadata, genome, annotation and blacklist.','GM12878 双端 FASTQ、样本表、基因组、注释和 blacklist。'),
    design:t('Select a named GM12878 ATAC-seq library from GSE47753.','从 GSE47753 选择有明确编号的 GM12878 ATAC-seq 文库。'),
    note:t('This course covers ATAC-seq library QC and peak analysis.','本课学习 ATAC-seq 文库质控与峰分析。'),
    teacherExample:t('What does the fragment-length distribution tell us?','片段长度分布能反映什么？'),
    practice:{subset:t('Use fewer paired reads to practise alignment, filtering and fragment-length QC. Compare how read depth changes TSS enrichment and peak detection.','使用较少的双端读段练习比对、过滤和片段长度质控，观察深度变化对 TSS 富集和峰检出的影响。'),full:t('Process the complete selected library and assess fragment periodicity, TSS enrichment, FRiP and peak coverage together.','处理选定文库的全部读段，综合检查片段周期、TSS 富集、FRiP 和峰覆盖情况。')}
  },
  plotting:{
    title:t('Bioinformatics plotting tutorial','生物信息学绘图与调整教程'),
    caseTitle:t('Volcano plots and heatmaps for the airway RNA-seq results','案例：气道细胞 RNA-seq 结果的火山图与热图'),
    question:t('Turn differential-expression results into clear, reproducible figures.','把差异表达结果绘制成清楚、可复现的图表。'),
    learningFocus:[t('Check input columns, contrast direction and adjusted p values.','核对输入表字段、比较方向和校正后 p 值。'),t('Choose volcano, MA, PCA or heatmap views for the question.','按问题选择火山图、MA 图、PCA 或热图。'),t('Set axes, thresholds, colors and gene labels.','设置坐标、阈值、配色和基因标签。'),t('Compare figure drafts made from the same result table.','用同一份结果表比较调整前后的图。'),t('Export vector figures and save plotting code.','导出矢量图，保存作图代码。')],
    inputs:t('The RNA-seq course’s differential results, VST matrix and sample sheet, with source paths.','转录组课程的差异结果表、VST 矩阵、样本表及其来源路径。'),
    design:t('Reuse the paired airway analysis results; begin at plotting when those outputs are available.','沿用气道细胞的配对分析结果，已有这些文件时直接从作图开始。'),
    note:t('Adjust the figure while keeping the statistical results fixed.','调整图形时保留原来的统计结果。'),
    teacherExample:t('How should I choose which genes to label?','火山图上应该标注哪些基因？'),
    practice:{subset:t('Start with one volcano plot and a small heatmap. Keep the full tested-gene table for significance and choose a few genes only for display.','先完成一张火山图和一张小热图。显著性使用完整检验结果，展示时再选择少量基因。'),full:t('Use the complete result table to produce volcano, MA, PCA and heatmap views with consistent labels, colors and exports.','使用完整结果表制作火山图、MA 图、PCA 和热图，统一标签、配色与导出格式。')}
  },
  reconstruction:{
    title:t('Scientific figure reconstruction tutorial','科研图像复现教程'),
    caseTitle:t('Rebuilding an ATAC-seq fragment-length distribution','案例：重画 ATAC-seq 片段长度分布图'),
    question:t('Rebuild the paper’s fragment-length distribution from the matching ATAC-seq measurements.','用对应的 ATAC-seq 数据重画论文中的片段长度分布图。'),
    learningFocus:[t('Read the reference figure’s axes, caption and sample information.','阅读参考图的坐标、图注和样本信息。'),t('Reuse a matching alignment or prepare it from FASTQ.','复用对应的比对结果，或从 FASTQ 准备输入。'),t('Extract fragment lengths and compare filtering rules.','提取片段长度，比较过滤规则。'),t('Set bin widths, normalization and axis scales.','设置分箱宽度、标准化和坐标刻度。'),t('Compare the new figure with the reference and save the recipe.','对照参考图，记录差异并保存绘图步骤。')],
    inputs:t('Buenrostro 2013 Figure 2a, its caption, and matching ATAC-seq alignments or FASTQ.','Buenrostro 2013 图 2a、图注，以及对应的 ATAC-seq 比对文件或 FASTQ。'),
    design:t('Reuse GM12878 outputs from the ATAC-seq course and compare the same sample and filtering choices.','复用 ATAC-seq 课程的 GM12878 结果，对应样本和过滤条件后比较分布。'),
    note:t('Describe differences in data, filtering and plotting alongside the figure.','随图记录数据、过滤与绘图设置的差异。'),
    teacherExample:t('How does bin width change the shape of this histogram?','分箱宽度会怎样改变直方图的形状？'),
    practice:{subset:t('Use a documented subset of paired fragments to practise length extraction, binning and plotting. Compare the stability of the distribution as more fragments are included.','用有记录的配对片段子集练习长度提取、分箱和作图，比较增加片段数后分布是否稳定。'),full:t('Use all eligible fragments from the selected library and compare filtering, normalization and peak patterns with the reference figure.','使用选定文库中全部符合条件的片段，对照参考图检查过滤、标准化和分布峰形。')}
  },
  report:{
    title:t('Analysis interpretation report tutorial','分析结果解读报告教程'),
    caseTitle:t('Writing up the airway cell drug-response analysis','案例：整理气道细胞药物处理的分析结果'),
    question:t('Write a report that connects sample design, QC, gene results and figures.','把样本设计、质控、基因分析结果和图表整理成一份解读报告。'),
    learningFocus:[t('Collect result files and record the source of each number.','汇总结果文件，记录各项数值的来源。'),t('Describe samples, donor pairing and analysis methods.','写清样本、供体配对和分析方法。'),t('Explain effect sizes, adjusted p values and pathway results.','解释变化幅度、校正后 p 值与通路结果。'),t('Link each result paragraph to a table or figure.','让每段结果对应具体的表格或图。'),t('Check numbers, figure captions and references before export.','导出前核对数值、图注和引用。')],
    inputs:t('RNA-seq QC reports, the paired model, differential results, figures and analysis logs.','转录组质控报告、配对模型、差异结果表、图形和分析日志。'),
    design:t('Use the existing airway analysis outputs and keep the same donor pairing and contrast throughout the report.','使用已有气道细胞分析结果，报告中的供体配对与比较方向保持一致。'),
    note:t('Describe measured expression changes and give their table or figure source.','描述实际观察到的表达变化，标明对应的表格或图。'),
    teacherExample:t('How do I describe fold change and adjusted p value in one sentence?','怎样用一句话写清变化幅度和校正后 p 值？'),
    practice:{subset:t('Write one results paragraph for a few genes with their source table and one figure. Preserve statistics from the complete analysis and label any reduced-depth input.','选几个基因写一段结果，附上来源表和一张图。沿用完整分析的统计结果；若输入来自低深度练习，注明数据范围。'),full:t('Write the complete report from the selected analysis: samples, QC, methods, gene and pathway results, figures and references. Check every reported number against its file.','围绕选定分析完成样本、质控、方法、基因与通路结果、图表和引用，逐项核对报告数值与源文件。')}
  }
};

export function teachingPlan(lesson,{compute='local',dataScope='subset'}={},language='en'){
  const lang=language==='zh'?'zh':'en';
  const practice=lesson.practice[dataScope==='full'?'full':'subset'][lang];
  const environment=compute==='remote'
    ?t('On the configured server, teach project paths, environment checks, job submission, logs and output retrieval.','在已配置的服务器上，学习项目路径、环境检查、作业提交、日志查看和结果取回。')
    :t('On this computer, check memory and disk first, then explain paths and commands for the selected method.','在本机先检查内存和磁盘，再按所选方法讲解路径与命令。');
  return practice+' '+environment[lang];
}
