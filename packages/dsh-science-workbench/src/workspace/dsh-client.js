// DSH's documented Client bundle protocol; React is supplied by the host.
window.__ModuleLoader__.load({
  id: 'dsh-science-workbench',
  factory(require) {
    const { createElement, Fragment, useEffect, useRef, useState, useSyncExternalStore } = require('react');
    const provider='dsh-science-workbench',kind='science-workspace';
    const helpProvider='dsh-science-workbench-help',helpKind='science-usage-help';
    const updates=(()=>{
      let state={status:'IDLE',current:null,latest:null},csrf=null,timer=null,checking=null,posting=false,abort=new AbortController();
      const listeners=new Set(),publish=value=>{state=value;for(const listener of listeners)listener();};
      const statuses=new Set(['IDLE','CHECKING','AVAILABLE','UPDATING','RESTART_REQUIRED','UPDATED','CURRENT','AHEAD','CHECK_FAILED','UPDATE_FAILED','UNAVAILABLE']);
      const requestError=(code,httpStatus=0)=>Object.assign(Error(code),{code,httpStatus});
      const request=async(path,body)=>{
        let response,value;
        try{response=await fetch('/science/workspace/updates'+path,{credentials:'same-origin',signal:AbortSignal.any([abort.signal,AbortSignal.timeout(40000)]),
          ...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});}
        catch(error){throw requestError(error.name==='TimeoutError'?'REQUEST_TIMEOUT':'CONNECTION_FAILED');}
        try{value=await response.json();}catch{throw requestError(response.ok?'INVALID_RESPONSE':'HTTP_'+response.status,response.status);}
        if(!response.ok)throw requestError(typeof value?.error==='string'&&/^[A-Z][A-Z0-9_]{0,63}$/.test(value.error)?value.error:'HTTP_'+response.status,response.status);
        if(!statuses.has(value?.status)||typeof value.current?.version!=='string'||
          value.status==='AVAILABLE'&&(!/^[a-f0-9]{40}$/.test(value.latest?.revision)||typeof value.latest?.version!=='string')||
          (!body&&!/^[a-f0-9]{48}$/.test(value.csrf))||value.csrf!==undefined&&typeof value.csrf!=='string')throw requestError('INVALID_RESPONSE',response.status);
        if(value.csrf)csrf=value.csrf;return value;
      };
      const schedule=()=>{clearTimeout(timer);const pending=state.status==='UPDATING'||state.status==='UNKNOWN';timer=setTimeout(()=>pending?refresh():check(),pending?2000:3600000);};
      const refresh=()=>{
        if(checking)return checking;
        checking=(async()=>{try{publish(await request(''));}catch(error){if(!abort.signal.aborted)publish({...state,status:['UPDATING','UNKNOWN'].includes(state.status)?'UNKNOWN':'CHECK_FAILED',error:error.code});}finally{checking=null;if(!abort.signal.aborted)schedule();}})();
        return checking;
      };
      const check=async(manual=false)=>{
        if(state.status==='UNKNOWN')return refresh();
        if(checking||posting||['UPDATING','RESTART_REQUIRED','UPDATED'].includes(state.status))return;
        publish({...state,status:'CHECKING',error:null});
        checking=(async()=>{try{publish(await request('?check=1'+(manual?'&manual=1':'')));}catch(error){if(!abort.signal.aborted)publish({...state,status:'CHECK_FAILED',error:error.code});}finally{checking=null;if(!abort.signal.aborted)schedule();}})();
        return checking;
      };
      const update=async()=>{
        if(posting||state.status!=='AVAILABLE'||!state.latest?.revision)return;
        posting=true;let submitted=false;const revision=state.latest.revision;publish({...state,status:'CHECKING',error:null});
        try{
          if(checking)await checking;
          // Renew the page's CSRF token and validate its target before submitting.
          const fresh=await request('?check=1&manual=1');publish(fresh);
          if(fresh.status!=='AVAILABLE')return;
          if(fresh.latest.revision!==revision){publish({...fresh,error:'UPDATE_TARGET_CHANGED'});return;}
          publish({...fresh,status:'UPDATING',error:null});submitted=true;
          publish(await request('',{action:'update',revision,csrf}));
        }
        catch(error){if(!abort.signal.aborted)publish({...state,status:!submitted?'CHECK_FAILED':error.code==='UPDATE_IN_PROGRESS'?'UPDATING':error.httpStatus>=400&&error.httpStatus<500?'UPDATE_FAILED':'UNKNOWN',error:error.code});}
        finally{posting=false;if(!abort.signal.aborted)schedule();}
      };
      const visible=()=>{if(document.visibilityState==='visible')check();};
      return {getSnapshot:()=>state,subscribe:listener=>{listeners.add(listener);return()=>listeners.delete(listener);},check,refresh,update,
        start(){abort=new AbortController();check();document.addEventListener('visibilitychange',visible);},
        close(){abort.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visible);}};
    })();
    const examples=[
      {
        id:'rnaseq',title:'转录组分析',
        description:'从 bulk RNA-seq 原始数据或计数矩阵开始，完成质控、差异表达与通路分析。',
        inputs:['FASTQ 或原始基因计数矩阵、样本信息表。','物种、参考基因组版本、分组、生物学重复、批次和比较目标。'],
        prompt:`请分析工作区中的 bulk RNA-seq 数据。
计数矩阵：<counts.csv>；样本表：<samples.csv>。
物种与参考版本：<物种 / 参考版本>；比较：<处理组 vs 对照组>。
请先核对样本对应关系、生物学重复、批次和数据类型，再制定分析方案。
对原始计数做适当过滤、标准化和差异表达，报告效应量与多重检验校正结果，并做适合该物种的通路富集。
输出质控、PCA、火山图、热图、结果表、可复跑代码和方法说明。
如果输入是 FASTQ，请先检查运行环境与参考资源，准备 nf-core/rnaseq 方案。`,
        outputs:'质控与样本关系图、差异基因表、富集结果、图稿、分析脚本和方法说明。',
      },
      {
        id:'single-cell',title:'单细胞测序分析',
        description:'对单细胞 RNA 测序数据进行质控、整合、聚类、细胞注释与组间比较。',
        inputs:['10x 表达矩阵、h5ad 或已有单细胞对象。','样本、供体、分组与批次信息，以及物种和已知细胞类型。'],
        prompt:`请分析工作区的单细胞 RNA-seq 数据：<数据目录 / data.h5ad>。
样本与供体信息：<samples.csv>；物种：<物种>；研究问题：<研究问题>。
先检查原始计数是否保留、各样本质控分布、双细胞和批次情况，再说明过滤与整合方案。
完成降维、聚类、marker 分析和细胞类型注释，标明注释依据及不确定性。
比较 <处理组> 与 <对照组> 时以供体 / 样本为生物学重复；满足条件时使用 pseudobulk，不把单个细胞当作独立重复。
输出 UMAP、marker 图、样本级细胞组成、结果表、分析对象与可复跑代码。`,
        outputs:'质控汇总、UMAP、细胞注释与 marker 表、样本级比较结果、分析对象和脚本。',
      },
      {
        id:'spatial',title:'空间转录组',
        description:'结合表达矩阵、空间坐标与组织图像，探索组织区域和空间表达模式。',
        inputs:['表达矩阵、空间坐标，以及对应的组织图像与比例 / 配准信息。','平台、物种、切片与样本信息；需要映射时提供单细胞参考。'],
        prompt:`请分析空间转录组数据：<数据目录>；平台：<Visium / 其他平台>。
样本与切片信息：<samples.csv>；研究问题：<研究问题>。
先核对表达矩阵、空间坐标、组织图像和尺度是否匹配，并检查组织覆盖与质控。
识别组织区域、空间变异基因和区域 marker，绘制表达与组织图像叠加图。
如有 <单细胞参考>，评估是否适合做细胞类型映射，并说明方法假设。
组间统计以独立样本为重复，考虑空间相关性，区分探索性结果与验证结论。
输出空间分布图、区域结果表、分析对象、可复跑代码和解读。`,
        outputs:'组织与表达叠加图、空间区域图、空间基因 / marker 表、分析对象和结果解读。',
      },
      {
        id:'epigenetics',title:'各类表观遗传分析',
        description:'按实验类型选择 ATAC-seq、ChIP-seq、CUT&Tag / CUT&RUN 或 DNA 甲基化分析。',
        inputs:['FASTQ、BAM、peak / bigWig 或甲基化结果表。','实验类型、物种、参考版本、分组与重复；适用时提供 input / IgG 对照和 spike-in 信息。'],
        prompt:`请分析 <ATAC-seq / ChIP-seq / CUT&Tag / CUT&RUN / DNA 甲基化> 数据。
输入：<数据目录>；样本表：<samples.csv>；参考版本：<参考版本>。
研究目标：<组间差异 / 调控区域 / 其他目标>；对照与 spike-in：<适用信息>。
先核对实验设计与数据格式，选择适合该实验的质控、归一化和统计方法。
对适用的染色质实验分析 peaks、差异区域、注释和 motif；对甲基化数据检查覆盖度、转化质控与差异甲基化区域。
区分不同实验的分析步骤，报告多重检验校正和重复一致性。
输出质控、信号轨迹 / 热图、差异区域表、可复跑代码与方法说明。`,
        outputs:'实验对应的质控、信号或甲基化图、差异区域与注释表、统计结果和脚本。',
      },
      {
        id:'plotting',title:'各类生物信息学图像绘图与调整',
        description:'从结果表绘制图形，调整配色、字体、标注、坐标轴、图例和多面板布局。',
        inputs:['用于绘图的数据表或已登记的数据与绘图代码。','图形类型、列名含义、分组、尺寸、配色及导出格式要求。'],
        prompt:`请根据 <results.csv> 绘制 <火山图 / 热图 / UMAP / 富集气泡图 / 生存曲线 / 其他图形>。
列名与含义：<列名说明>；分组：<分组列>；图的重点：<希望展示的信息>。
请先检查数据与统计结果是否适合该图形，再使用 R 或 Python 绘图。
尺寸：<宽 × 高>；字体：<字体>；配色：<配色>；导出：<PDF / SVG / PNG，分辨率>。
调整坐标轴、图例、标签、防止文字遮挡；需要多面板时统一字号和布局。
保留源数据、实际绘图代码和参数，并说明如何继续调整。
涉及统计标注时使用已验证的检验结果，缺失统计信息先列出。`,
        outputs:'图稿、源数据、绘图脚本与参数；支持的图形可打开图形调参界面继续调整。',
      },
      {
        id:'reconstruction',title:'复现好图',
        description:'参考论文图片或自己的图稿，拆解布局、数据和样式，生成可调整的复现图。',
        inputs:['参考图路径或论文 PDF 与页码，以及对应的原始数据。','希望复现的面板、数据列对应关系、尺寸与输出格式。'],
        prompt:`请复现参考图：<参考图片路径 / 论文 PDF 与页码>，重点是 <面板编号>。
对应数据：<data.csv>；列名与面板对应关系：<对应关系>。
先拆解图形类型、布局、坐标轴、配色、标签和统计标注，列出缺失数据与歧义。
根据真实数据建立绘图方案，生成可调整的 R / Python 图稿，逐项对照参考图检查。
尺寸与导出要求：<要求>。保留代码、参数与数据来源。
如果只有截图而没有原始数据，请说明可复现的外观范围；若需演示数据，先征求我的同意并明确标注模拟数据。
不要把外观相似当作科学结果已经复现。`,
        outputs:'参考图拆解、数据需求、复现图稿、可调整参数、差异检查和绘图代码。',
      },
      {
        id:'report',title:'生成解读报告',
        description:'基于已有分析结果组织研究问题、方法、图表、证据和结论。',
        inputs:['分析结果目录、图表、统计表、方法与运行记录。','研究问题、实验设计、报告读者、语言与篇幅要求。'],
        prompt:`请根据工作区 <结果目录> 生成 <中文 / 英文> 解读报告。
研究问题：<研究问题>；实验设计：<设计说明>；读者与篇幅：<要求>。
先盘点实际可用的输入、方法、运行记录、统计结果和图表。
报告包含摘要、数据与方法、质控、主要发现、图表解读、局限性与后续建议。
每项关键结论关联到具体结果表、图或来源，区分直接观察、推断与待验证假设。
核对效应量、样本量和多重检验校正；证据不足时明确说明。
输出可追溯的报告与图表索引，并标明哪些复核已完成、哪些尚未运行。`,
        outputs:'解读报告、图表与证据索引、方法和统计说明、局限性以及后续验证建议。',
      },
    ];
    const englishExamples={
      rnaseq:{title:'Transcriptomics',description:'From bulk RNA-seq reads or counts to differential expression and pathways.',
        inputs:['FASTQ files or a raw gene-count matrix, plus a sample sheet.','Species, reference build, groups, biological replicates, batches and the contrast of interest.'],
        prompt:`Analyze the bulk RNA-seq data in this workspace.
Count matrix: <counts.csv>; sample sheet: <samples.csv>.
Species and reference: <species / build>; contrast: <treated vs control>.
First check sample matching, biological replicates, batches and the input data type, then propose an analysis plan.
Filter and normalize raw counts appropriately, test differential expression, report effect sizes and multiple-testing-adjusted results, and perform pathway enrichment appropriate to the species.
Deliver QC, PCA, volcano plots, heatmaps, result tables, reproducible code and a methods summary.
If the inputs are FASTQ files, first check compute resources and references and prepare an nf-core/rnaseq plan.`,
        outputs:'QC and sample relationship plots, differential gene and enrichment tables, figures, scripts and methods.'},
      'single-cell':{title:'Single-cell sequencing',description:'Quality control, integration, clustering, cell annotation and sample-level comparisons.',
        inputs:['10x expression matrices, an h5ad file or an existing single-cell object.','Sample, donor, group and batch metadata, species and known cell types.'],
        prompt:`Analyze the single-cell RNA-seq data at <data directory / data.h5ad>.
Sample and donor metadata: <samples.csv>; species: <species>; research question: <question>.
First check whether raw counts are retained, sample-level QC distributions, doublets and batches; explain the filtering and integration plan.
Perform dimensionality reduction, clustering, marker analysis and cell-type annotation, with evidence and uncertainty for the labels.
For <treated> versus <control>, use donors or samples as biological replicates. Use pseudobulk when appropriate; do not treat individual cells as independent biological replicates.
Deliver UMAP, marker plots, sample-level cell composition, result tables, analysis objects and reproducible code.`,
        outputs:'QC, UMAP, annotations and marker tables, sample-level comparisons, analysis objects and scripts.'},
      spatial:{title:'Spatial transcriptomics',description:'Connect expression, spatial coordinates and tissue images to explore tissue organization.',
        inputs:['Expression matrices, spatial coordinates, tissue images and scale / registration information.','Platform, species, sample and section metadata; a single-cell reference if mapping is needed.'],
        prompt:`Analyze spatial transcriptomics data at <data directory>, from <Visium / other platform>.
Sample and section metadata: <samples.csv>; research question: <question>.
First verify that expression, coordinates, images and scale information match; check tissue coverage and QC.
Identify tissue regions, spatially variable genes and region markers, and plot expression over the tissue image.
If <single-cell reference> is provided, assess its suitability for cell-type mapping and state the assumptions.
Use independent samples as replicates for group comparisons and account for spatial dependence. Distinguish exploratory findings from validated conclusions.
Deliver spatial maps, region tables, analysis objects, reproducible code and interpretation.`,
        outputs:'Tissue / expression overlays, region maps, spatial gene and marker tables, analysis objects and interpretation.'},
      epigenetics:{title:'Epigenetic analysis',description:'Choose an assay-specific workflow for chromatin accessibility, binding or DNA methylation.',
        inputs:['FASTQ, BAM, peak / bigWig files or methylation result tables.','Assay, species, reference, groups and replicates; input / IgG controls and spike-ins where applicable.'],
        prompt:`Analyze <ATAC-seq / ChIP-seq / CUT&Tag / CUT&RUN / DNA methylation> data.
Inputs: <data directory>; sample sheet: <samples.csv>; reference: <build>.
Research goal: <group differences / regulatory regions / other>; controls and spike-ins: <details>.
First check the experimental design and formats, and choose assay-appropriate QC, normalization and statistics.
For suitable chromatin assays, analyze peaks, differential regions, annotations and motifs. For methylation, examine coverage, conversion QC and differentially methylated regions.
Keep assay-specific steps distinct, and report multiple-testing correction and replicate concordance.
Deliver QC, signal tracks / heatmaps, region tables, reproducible code and methods.`,
        outputs:'Assay-specific QC, signal or methylation figures, differential regions, annotations, statistics and scripts.'},
      plotting:{title:'Plotting & refinement',description:'Make clear scientific figures and refine colors, labels, axes, legends and panel layouts.',
        inputs:['The source result table, or registered data and plotting code.','Plot type, column definitions, groups, dimensions, colors and export requirements.'],
        prompt:`Plot <volcano / heatmap / UMAP / enrichment bubble plot / survival curve / other> from <results.csv>.
Column definitions: <definitions>; groups: <group column>; focus: <message to show>.
First check that the data and statistical results support this plot, then use R or Python.
Dimensions: <width × height>; font: <font>; palette: <colors>; export: <PDF / SVG / PNG and resolution>.
Refine axes, legends and labels without overlapping text; keep fonts and layout consistent across panels.
Keep source data, the actual plotting code and parameters, and explain how to make further adjustments.
Use verified test results for statistical annotations; list any missing statistical information first.`,
        outputs:'Figures, source data, plotting code and parameters; supported plots can be refined in the figure editor.'},
      reconstruction:{title:'Figure reconstruction',description:'Recreate a reference figure with real data, editable code and a clear record of differences.',
        inputs:['A reference image or a paper PDF and page, plus the corresponding source data.','Target panels, column-to-panel mapping, dimensions and export format.'],
        prompt:`Recreate <reference image / paper PDF and page>, focusing on <panel labels>.
Source data: <data.csv>; column-to-panel mapping: <mapping>.
First identify plot types, layout, axes, colors, labels and statistical annotations; list missing data and ambiguities.
Build an editable R / Python figure from real data and check it against the reference.
Dimensions and exports: <requirements>. Preserve code, parameters and provenance.
If only a screenshot is available, explain what can be reproduced visually. Ask before using demonstration data and clearly label synthetic data.
Do not treat visual similarity as reproduction of the scientific result.`,
        outputs:'Reference breakdown, data requirements, editable figure, parameters, comparison checks and code.'},
      report:{title:'Interpretation reports',description:'Turn analysis outputs into a readable report with traceable evidence and clear limitations.',
        inputs:['The result directory, figures, statistics, methods and execution records.','Research question, experimental design, audience, language and length.'],
        prompt:`Create a <language> interpretation report from <result directory>.
Research question: <question>; experimental design: <design>; audience and length: <requirements>.
First inventory the actual inputs, methods, run records, statistics and figures.
Include a summary, data and methods, QC, main findings, figure interpretation, limitations and next steps.
Link each central conclusion to a specific table, figure or source. Separate observations, inferences and hypotheses.
Check effect sizes, sample sizes and multiple-testing correction; state where evidence is insufficient.
Deliver a traceable report and figure index, identifying completed and outstanding reviews.`,
        outputs:'An interpretation report, figure and evidence index, methods and statistical notes, limitations and validation proposals.'},
    };
    const workflowTools={
      rnaseq:[['nf-core/rnaseq','Raw-read processing','原始测序数据处理'],['PyDESeq2','Differential expression','差异表达分析'],['R / Python','Statistics and figures','统计与图表']],
      'single-cell':[['Scanpy','QC, clustering and annotation','质控、聚类与注释'],['scvi-tools','Integration models','数据整合模型'],['AnnData','Single-cell data objects','单细胞数据对象']],
      spatial:[['Scanpy','Expression analysis','表达分析'],['AnnData','Expression and spatial metadata','表达与空间信息'],['R / Python','Spatial statistics and maps','空间统计与绘图']],
      epigenetics:[['nf-core/atacseq','Chromatin accessibility','染色质可及性'],['nf-core/chipseq','Binding and enrichment','结合位点与富集'],['deepTools','Signal tracks and heatmaps','信号轨迹与热图']],
      plotting:[['ggplot2','R figures','R 科研绘图'],['matplotlib','Python figures','Python 科研绘图'],['Shiny','Supported plot refinement','支持图形的交互调参']],
      reconstruction:[['FigureRecipe','Reference layout and plot recipe','参考布局与绘图配方'],['DataContract','Data requirements and mapping','数据需求与对应关系'],['Shiny','Reference comparison and refinement','参考对照与调参']],
      report:[['science_synthesis_register','Fixed report and evidence links','固定报告与证据关联'],['science_synthesis_finalize','Local delivery checks','本地交付检查'],['science_review','Configured independent review','已配置的独立复核']],
    };
    const copy={
      en:{title:'How to use',intro:'Choose a workflow. Bring your data. Start with a clear question.',workflows:'Analysis workflows',open:'Open example',back:'All workflows',prompt:'Prompt',inputs:'Data & inputs',tools:'Tools & methods',outputs:'Deliverables',copy:'Copy prompt',copied:'Copied. Paste into the conversation and replace the <…> placeholders.',manual:'Select the prompt and press Ctrl+C / ⌘C to copy it.',toolNote:'Bundled methods and workflow helpers; software dependencies are checked for the chosen analysis.',headerTitle:'Browse analysis, plotting and reporting examples',cover:'illustration',language:'Help language'},
      zh:{title:'如何使用',intro:'选择分析场景，准备数据，从一个清晰的问题开始。',workflows:'分析场景',open:'打开示例',back:'全部分析场景',prompt:'提示词',inputs:'数据与材料',tools:'可用工具与方法',outputs:'预期产物',copy:'复制提示词',copied:'已复制，请粘贴到对话框并替换 <…> 中的内容。',manual:'请选中提示词，按 Ctrl+C / ⌘C 复制。',toolNote:'工作台技能与流程工具；具体分析使用前需核对软件依赖。',headerTitle:'查看分析、绘图和报告的使用示例',cover:'简笔画封面',language:'帮助页语言'},
    };
    const languageKey='science-workbench:help-language',languageEvent='science-help-language';
    let memoryLanguage=null;
    function readLanguage() {
      if(memoryLanguage)return memoryLanguage;
      try {return window.localStorage.getItem(languageKey)==='zh'?'zh':'en';} catch {return 'en';}
    }
    function useLanguage() {
      const [language,setLanguage]=useState(readLanguage);
      useEffect(()=>{
        const update=()=>setLanguage(readLanguage());
        const external=event=>{if(event.key===languageKey||event.key===null){memoryLanguage=null;update();}};
        window.addEventListener(languageEvent,update);window.addEventListener('storage',external);
        return ()=>{window.removeEventListener(languageEvent,update);window.removeEventListener('storage',external);};
      },[]);
      return [language,value=>{
        memoryLanguage=value;
        try {window.localStorage.setItem(languageKey,value);} catch {}
        window.dispatchEvent(new Event(languageEvent));setLanguage(value);
      }];
    }
    const localize=(example,language)=>language==='zh'?example:englishExamples[example.id];
    const coverURL=id=>'/science/workspace/help-covers/'+id+'.png';
    const lessonLabels={en:{start:'Learn with AI · real-data lesson',back:'Back to example',frame:'AI bioinformatics classroom'},zh:{start:'AI 教学 · 真实数据课程',back:'返回使用示例',frame:'AI 生物信息学课堂'}};
    const guideLabels={en:{title:'User guide',close:'Close user guide',conversation:'Open a conversation to start this AI lesson.'},zh:{title:'使用指南',close:'关闭使用指南',conversation:'打开一个对话后，即可开始这门 AI 教学课程。'}};
    const updateLabels={
      en:{title:'Science Workbench updates',check:'Check for updates',checking:'Checking for updates…',available:'New version available',update:'Update now',updating:'Downloading and installing…',restart:'Update installed. Restart DSH to use the new version.',updated:'Update installed. Reload this page.',reload:'Reload page',current:'You are up to date.',ahead:'You are using a newer version.',failed:'Could not check for updates. Check network access to the repository and try again.',installFailed:'Update failed. Check again to retry.',unknown:'Update status unavailable. Check status before retrying.',status:'Check update status',unavailable:'Updates require a managed DSH profile.',installed:'Running',latest:'Latest',action:'Update Science Workbench'},
      zh:{title:'Science Workbench 更新',check:'检查更新',checking:'正在检查更新…',available:'发现新版本',update:'立即更新',updating:'正在下载并安装…',restart:'更新已安装，重启 DSH 后启用新版本。',updated:'更新已安装，请刷新页面。',reload:'刷新页面',current:'已是最新版本。',ahead:'当前使用的版本较新。',failed:'暂时无法检查更新，请检查仓库网络访问后重试。',installFailed:'更新失败，请检查更新后重试。',unknown:'更新状态暂不可用，请先查询状态再重试。',status:'查询更新状态',unavailable:'自动更新需要 DSH 的受管配置。',installed:'当前运行',latest:'最新',action:'更新 Science Workbench'},
    };
    const updateErrors={
      en:{SCIENCE_CSRF_DENIED:'The page verification expired. Check for updates and try again.',SCIENCE_ORIGIN_DENIED:'The access address could not be verified. Check the DSH address or proxy settings.',UPDATE_CHECK_EXPIRED:'The version check expired. Check for updates again.',UPDATE_TARGET_CHANGED:'The available version changed. Check the new version before installing.',HTTP_401:'The DSH connection expired. Reload the page to reconnect.',HTTP_403:'DSH denied the request. Reconnect and check access permissions.',CONNECTION_FAILED:'Could not connect to the update service. Check the connection.',REQUEST_TIMEOUT:'The update service timed out. Check update status.',INVALID_RESPONSE:'The update service returned an invalid response. Reconnect to DSH.',GIT_REQUIRED:'Git is not available in the DSH runtime.',NETWORK_OR_ACCESS:'Could not access the repository or package source. Check network access and repository credentials.',INSTALL_TIMEOUT:'Package download or installation timed out.',INSTALL_INCOMPATIBLE:'The package is incompatible with this DSH version.',BUILD_APPROVAL_REQUIRED:'Review the pending build approval in DSH plugin settings.',INSTALL_UNCONFIRMED:'DSH did not confirm installation. Check plugin settings.',PROFILE_MANAGEMENT_REQUIRED:'Updates require a managed DSH profile.',UPDATER_CLOSED:'The update service restarted. Reconnect and check again.'},
      zh:{SCIENCE_CSRF_DENIED:'页面校验已过期，请重新检查更新后再试。',SCIENCE_ORIGIN_DENIED:'访问地址校验失败，请检查 DSH 的访问地址或代理设置。',UPDATE_CHECK_EXPIRED:'版本检查已过期，请重新检查更新。',UPDATE_TARGET_CHANGED:'可更新的版本已经变化，请核对新版本后再安装。',HTTP_401:'DSH 连接已过期，请刷新页面重新连接。',HTTP_403:'DSH 拒绝了此请求，请重新连接并检查访问权限。',CONNECTION_FAILED:'无法连接更新服务，请检查网络连接。',REQUEST_TIMEOUT:'更新服务响应超时，请查询状态。',INVALID_RESPONSE:'更新服务返回了异常响应，请重新连接 DSH。',GIT_REQUIRED:'DSH 运行环境中未找到 Git。',NETWORK_OR_ACCESS:'无法访问仓库或安装包来源，请检查网络和仓库访问凭据。',INSTALL_TIMEOUT:'安装包下载或安装超时。',INSTALL_INCOMPATIBLE:'安装包与当前 DSH 版本不兼容。',BUILD_APPROVAL_REQUIRED:'请在 DSH 插件设置中查看需要批准的构建操作。',INSTALL_UNCONFIRMED:'DSH 未确认安装结果，请查看插件设置。',PROFILE_MANAGEMENT_REQUIRED:'当前 DSH 未使用受管配置。',UPDATER_CLOSED:'更新服务已重启，请重新连接后检查。'},
    };
    function UpdateNotice({compact=false,wide=true}) {
      const [language]=useLanguage(),state=useSyncExternalStore(updates.subscribe,updates.getSnapshot),labels=updateLabels[language];
      const message={IDLE:labels.checking,CHECKING:labels.checking,AVAILABLE:labels.available,UPDATING:labels.updating,RESTART_REQUIRED:labels.restart,UPDATED:labels.updated,CURRENT:labels.current,AHEAD:labels.ahead,CHECK_FAILED:labels.failed,UPDATE_FAILED:labels.installFailed,UNKNOWN:labels.unknown,UNAVAILABLE:labels.unavailable}[state.status];
      const detail=updateErrors[language][state.error],description=detail?message+' '+detail:message;
      const busy=['IDLE','CHECKING','UPDATING'].includes(state.status),installed=['RESTART_REQUIRED','UPDATED'].includes(state.status);
      const action=state.status==='AVAILABLE'?updates.update:state.status==='UNKNOWN'?updates.refresh:state.status==='UPDATED'?()=>window.location.reload():()=>updates.check(true);
      const actionLabel=state.status==='AVAILABLE'?labels.update:state.status==='UNKNOWN'?labels.status:state.status==='UPDATED'?labels.reload:labels.check;
      if(compact&&!['AVAILABLE','UPDATING','RESTART_REQUIRED','UPDATED','UPDATE_FAILED','UNKNOWN'].includes(state.status))return null;
      const icon=createElement('svg',{width:18,height:18,viewBox:'0 0 24 24',fill:'none','aria-hidden':true},createElement('path',{d:installed?'m5 12 4 4L19 6':'M12 3v12m-5-5 5 5 5-5M5 17v4h14v-4',stroke:'currentColor',strokeWidth:1.5,strokeLinecap:'round',strokeLinejoin:'round'}));
      if(compact)return createElement('button',{type:'button',className:'science-update-navigation','data-wide':wide,'data-status':state.status,
        disabled:busy||state.status==='RESTART_REQUIRED','aria-label':state.status==='AVAILABLE'?labels.action:description,title:description,onClick:action},icon,
        wide&&createElement('span',null,message,state.status==='AVAILABLE'&&createElement('small',null,state.latest.version+' · '+labels.update)));
      return createElement('section',{className:'science-update-panel','aria-label':labels.title,'data-status':state.status},
        createElement('div',{role:'status'},message),
        detail&&createElement('p',{className:'science-update-error'},detail),
        state.current&&createElement('small',null,labels.installed+': '+state.current.version+(state.latest?' · '+labels.latest+': '+state.latest.version:'')),
        state.status!=='RESTART_REQUIRED'&&state.status!=='UNAVAILABLE'&&createElement('button',{type:'button',disabled:busy,onClick:action},actionLabel));
    }
    function Arrow({back=false}) {
      return createElement('svg',{width:16,height:16,viewBox:'0 0 24 24',fill:'none','aria-hidden':true},
        createElement('path',{d:back?'M19 12H5m6-6-6 6 6 6':'M5 12h14m-6-6 6 6-6 6',stroke:'currentColor',strokeWidth:1.5,strokeLinecap:'round',strokeLinejoin:'round'}));
    }
    function HelpExample({example,language,onBack,onLearn,headingRef,canLearn}) {
      const text=localize(example,language),labels=copy[language],prompt=useRef(null),[status,setStatus]=useState('');
      async function copyPrompt() {
        try {await navigator.clipboard.writeText(text.prompt);setStatus(labels.copied);}
        catch {prompt.current?.focus();prompt.current?.select();setStatus(labels.manual);}
      }
      return createElement('section',{className:'science-help-detail','aria-label':text.title},
        createElement('button',{type:'button',className:'science-help-back',onClick:onBack},createElement(Arrow,{back:true}),labels.back),
        createElement('div',{className:'science-help-detail-heading'},
          createElement('div',null,createElement('span',{className:'science-help-eyebrow'},'SCIENCE WORKBENCH'),
            createElement('h2',{ref:headingRef,tabIndex:-1},text.title),createElement('p',{className:'science-help-muted'},text.description)),
          createElement('img',{src:coverURL(example.id),alt:text.title+' '+labels.cover,className:'science-help-detail-cover'})),
        createElement('button',{type:'button',className:'science-help-learn',onClick:onLearn,disabled:!canLearn},lessonLabels[language].start,createElement(Arrow,{})),
        !canLearn&&createElement('p',{className:'science-help-note'},guideLabels[language].conversation),
        createElement('div',{className:'science-help-prompt-heading'},createElement('h3',null,labels.prompt),
          createElement('button',{type:'button',className:'science-help-copy',onClick:copyPrompt},labels.copy,createElement(Arrow,{}))),
        createElement('textarea',{ref:prompt,className:'science-help-prompt',readOnly:true,value:text.prompt,rows:language==='en'?12:10,'aria-label':text.title+' '+labels.prompt,spellCheck:false}),
        createElement('div',{className:'science-help-status',role:'status'},status),
        createElement('div',{className:'science-help-lists'},
          createElement('section',null,createElement('h3',null,labels.inputs),
            createElement('ul',null,...text.inputs.map(value=>createElement('li',{key:value},value)))),
          createElement('section',null,createElement('h3',null,labels.tools),
            createElement('ul',{className:'science-help-tools'},...workflowTools[example.id].map(tool=>
              createElement('li',{key:tool[0]},createElement('span',{className:'science-help-tool-name'},tool[0]),
                createElement('span',{className:'science-help-muted'},tool[language==='en'?1:2])))),
            createElement('p',{className:'science-help-note'},labels.toolNote))),
        createElement('section',{className:'science-help-outputs'},createElement('h3',null,labels.outputs),createElement('p',null,text.outputs)));
    }
    function UsageHelp({scienceSessionId}) {
      const [language,setLanguage]=useLanguage(),[selected,setSelected]=useState(null);
      const [classroom,setClassroom]=useState(false);
      const scroller=useRef(null),heading=useRef(null),galleryScroll=useRef(0),lastCard=useRef(null);
      const labels=copy[language],example=examples.find(item=>item.id===selected);
      useEffect(()=>{
        scroller.current?.scrollTo({top:selected?0:galleryScroll.current,behavior:'instant'});
        if(selected)heading.current?.focus({preventScroll:true});
        else if(lastCard.current)scroller.current?.querySelector('[data-workflow="'+lastCard.current+'"]')?.focus({preventScroll:true});
      },[selected,classroom]);
      useEffect(()=>{
        const onMessage=event=>{
          if(event.data?.type==='science:fill-composer'&&typeof event.data.text==='string'){
            const value=event.data.text;
            const target=document.querySelector('[data-composer-input]')||
                         [...document.querySelectorAll('textarea,[contenteditable="true"][role="textbox"],[contenteditable="true"]')].filter(el=>el.offsetParent!==null&&!el.closest('.science-help,.science-help-classroom,iframe')).pop();
            if(target){
              target.focus();
              if(target.getAttribute('contenteditable')==='true'||target.contentEditable==='true'||target.tagName!=='TEXTAREA'){
                const sel=window.getSelection(),range=document.createRange();
                range.selectNodeContents(target);sel.removeAllRanges();sel.addRange(range);
                try{document.execCommand('insertText',false,value);}catch{}
                target.dispatchEvent(new Event('input',{bubbles:true,composed:true}));
              }else if('value' in target){
                const setter=Object.getOwnPropertyDescriptor(target.constructor.prototype,'value')?.set||Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value')?.set;
                if(setter)setter.call(target,value);else target.value=value;
                target.dispatchEvent(new Event('input',{bubbles:true,composed:true}));
                target.dispatchEvent(new Event('change',{bubbles:true,composed:true}));
              }
            }
          }
        };
        window.addEventListener('message',onMessage);
        return ()=>window.removeEventListener('message',onMessage);
      },[]);
      function open(id) {galleryScroll.current=scroller.current?.scrollTop??0;lastCard.current=id;setSelected(id);}
      return createElement('div',{ref:scroller,className:'science-help',lang:language,'aria-label':language==='en'?'Science usage help':'Science 使用帮助'},
        createElement('link',{rel:'stylesheet',href:'/science/workspace/help.css'}),
        createElement('div',{className:'science-help-topbar'},
          createElement('div',{className:'science-help-language',role:'group','aria-label':labels.language},
            createElement('button',{type:'button','aria-label':'English','aria-pressed':language==='en',onClick:()=>setLanguage('en')},'EN'),
            createElement('span',{'aria-hidden':true},'/'),
            createElement('button',{type:'button','aria-label':'中文','aria-pressed':language==='zh',onClick:()=>setLanguage('zh')},'中文')),
          createElement('span',{className:'science-help-eyebrow'},'SCIENCE WORKBENCH')),
        createElement(UpdateNotice,{}),
        example?(classroom?createElement('div',{className:'science-help-classroom'},
          createElement('button',{type:'button',className:'science-help-back',onClick:()=>setClassroom(false)},createElement(Arrow,{back:true}),lessonLabels[language].back),
          createElement('iframe',{title:lessonLabels[language].frame,src:'/science/workspace/classroom?session='+encodeURIComponent(scienceSessionId)+'&lesson='+encodeURIComponent(example.id)+'&language='+language})):
          createElement(HelpExample,{key:example.id+language,example,language,onBack:()=>setSelected(null),onLearn:()=>setClassroom(true),headingRef:heading,canLearn:!!scienceSessionId})):
          createElement('div',null,
            createElement('header',{className:'science-help-heading'},createElement('h2',null,labels.title),createElement('p',null,labels.intro)),
            createElement('nav',{className:'science-help-gallery','aria-label':labels.workflows},...examples.map((item,index)=>{
              const text=localize(item,language);
              return createElement('button',{type:'button',className:'science-help-card',key:item.id,'data-workflow':item.id,
                'aria-label':labels.open+': '+text.title,onClick:()=>open(item.id)},
                createElement('div',{className:'science-help-cover'},createElement('img',{src:coverURL(item.id),alt:text.title+' '+labels.cover,loading:'eager'})),
                createElement('div',{className:'science-help-caption'},
                  createElement('div',{className:'science-help-card-heading'},createElement('h3',null,text.title),createElement(Arrow,{})),
                  createElement('p',null,text.description),
                  createElement('div',{className:'science-help-tags'},...workflowTools[item.id].slice(0,2).map(tool=>createElement('span',{key:tool[0]},tool[0]))),
                  createElement('span',{className:'science-help-index','aria-hidden':true},String(index+1).padStart(2,'0'))));
            }))));
    }
    function OpenHelp({openHelp}) {
      const [language]=useLanguage();
      return createElement('button',{type:'button',onClick:openHelp,title:copy[language].headerTitle,
        style:{font:'inherit',fontSize:12,color:'var(--dsw-alias-label-secondary,inherit)',background:'transparent',border:0,padding:'4px 6px',cursor:'pointer',textDecoration:'underline',textUnderlineOffset:3,whiteSpace:'nowrap'}},copy[language].title);
    }
    function OpenGuide({wide,openGuide,guideSession}) {
      const [language]=useLanguage(),[preview,setPreview]=useState(false),dialog=useRef(null);
      const mountedSession=useSyncExternalStore(listener=>guideSession.subscribe(listener),()=>guideSession.getSnapshot());
      const labels=guideLabels[language];
      useEffect(()=>{
        if(preview&&mountedSession){openGuide();setPreview(false);}
      },[preview,mountedSession,openGuide]);
      useEffect(()=>{
        const element=dialog.current;
        if(preview&&!element.open)element.showModal();
        else if(!preview&&element.open)element.close();
      },[preview]);
      return createElement('div',{className:'science-sidebar-tools'},
        createElement('link',{rel:'stylesheet',href:'/science/workspace/help.css'}),
        createElement(UpdateNotice,{compact:true,wide}),
        createElement('button',{type:'button',className:'science-guide-navigation','data-wide':wide,'aria-label':labels.title,title:labels.title,
          onClick:()=>{if(!openGuide())setPreview(true);}},
          createElement('svg',{width:20,height:20,viewBox:'0 0 24 24',fill:'none','aria-hidden':true},
            createElement('path',{d:'M12 5.5C9 3.5 5.5 3.5 3 4.5v15c2.5-1 6-1 9 1 3-2 6.5-2 9-1v-15c-2.5-1-6-1-9 1ZM12 5.5v15',stroke:'currentColor',strokeWidth:1.5,strokeLinecap:'round',strokeLinejoin:'round'})),
          wide&&createElement('span',null,labels.title)),
        createElement('dialog',{ref:dialog,className:'science-guide-preview','aria-label':labels.title,onClose:()=>setPreview(false),
          onClick:event=>{if(event.target===event.currentTarget)setPreview(false);}},
          preview&&createElement(Fragment,null,
            createElement('header',{className:'science-guide-preview-header'},createElement('span',null,labels.title),
              createElement('button',{type:'button',autoFocus:true,'aria-label':labels.close,onClick:()=>setPreview(false)},
                createElement('svg',{width:18,height:18,viewBox:'0 0 24 24',fill:'none','aria-hidden':true},
                  createElement('path',{d:'m6 6 12 12M6 18 18 6',stroke:'currentColor',strokeWidth:1.5,strokeLinecap:'round'})))),
            createElement(UsageHelp,{}))));
    }
    function HelpTabTitle() {
      const [language]=useLanguage();return createElement('span',null,'Science · '+copy[language].title);
    }
    function Workspace({scienceSessionId}) {
      return createElement('iframe',{
        title:'Science · 服务器文件与终端',
        src:'/science?session='+encodeURIComponent(scienceSessionId)+'&dock=1',
        style:{display:'block',width:'100%',height:'100%',minHeight:0,border:0},
      });
    }
    function OpenWorkspace({openScience}) {
      return createElement('button',{type:'button',onClick:openScience,title:'打开服务器目录、文件预览与终端',
        style:{font:'inherit',fontSize:12,color:'inherit',background:'transparent',border:'1px solid currentColor',borderRadius:6,padding:'4px 9px',cursor:'pointer'}},'服务器');
    }
    return {
      inject:['slots','sidebarRight','sidebarRightTabs'],
      apply(ctx) {
        ctx.effect(()=>{updates.start();return()=>updates.close();},'science-updates.poll');
        ctx.effect(()=>ctx.sidebarRightTabs.register({id:provider,kind,multiple:false,priority:'extension',
          title:()=> 'Science · 文件与终端',guide:[{id:'science-server',order:25,title:()=> 'Science · 服务器',
            description:()=> '目录浏览、文件预览、SSH 与 Colab 终端'}]}),'science-workspace.tab');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab',key:provider,inject:sessionId=>({scienceSessionId:sessionId}),
        },Workspace)),'science-workspace.body');
        ctx.effect(()=>ctx.slots.inject('conversation.session.header.actions',()=>ctx.slots.register({
          name:'conversation.session.header.actions',id:'science-workspace-open',
          inject:sessionId=>({openScience:()=>ctx.sidebarRight.openTabIn(sessionId,kind)}),
        },OpenWorkspace)),'science-workspace.header');
        ctx.effect(()=>ctx.sidebarRightTabs.register({id:helpProvider,kind:helpKind,multiple:false,priority:'extension',
          title:()=> 'Science · '+copy[readLanguage()].title,guide:[{id:'science-usage-help',order:24,title:()=> 'Science · '+copy[readLanguage()].title,
            description:()=> readLanguage()==='en'?'Seven analysis, figure and report workflows':'分析、绘图与报告的七类示例'}]}),'science-help.tab');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab',key:helpProvider,inject:sessionId=>({scienceSessionId:sessionId}),
        },UsageHelp)),'science-help.body');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab.title',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab.title',key:helpProvider,
        },HelpTabTitle)),'science-help.title');
        ctx.effect(()=>ctx.slots.inject('conversation.session.header.actions',()=>ctx.slots.register({
          name:'conversation.session.header.actions',id:'science-usage-help-open',order:-5,
          inject:sessionId=>({openHelp:()=>ctx.sidebarRight.openTabIn(sessionId,helpKind)}),
        },OpenHelp)),'science-help.header');
        ctx.effect(()=>ctx.slots.inject('sidebar.footer.action',()=>ctx.slots.register({
          name:'sidebar.footer.action',id:'science-user-guide-open',order:-5,
          inject:()=>({guideSession:ctx.sidebarRight.mounted,openGuide:()=>{
            if(!ctx.sidebarRight.mounted.getSnapshot())return false;
            ctx.sidebarRight.openTab(helpKind);return true;
          }}),
        },OpenGuide)),'science-help.navigation');
      },
    };
  },
});
