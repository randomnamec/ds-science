// DSH's documented Client bundle protocol; React is supplied by the host.
window.__ModuleLoader__.load({
  id: 'dsh-science-workbench',
  factory(require) {
    const { createElement, useRef, useState } = require('react');
    const provider='dsh-science-workbench',kind='science-workspace';
    const helpProvider='dsh-science-workbench-help',helpKind='science-usage-help';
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
    const helpStyles=`
      .science-help{box-sizing:border-box;height:100%;min-height:0;overflow:auto;padding:20px;color:var(--dsw-alias-label-primary,inherit);font:13px/1.65 var(--dsw-font-family,sans-serif)}
      .science-help *{box-sizing:border-box}
      .science-help h2{margin:0 0 8px;font-size:18px;line-height:1.4;font-weight:600}
      .science-help h3{margin:20px 0 8px;font-size:13px;font-weight:600}
      .science-help p{margin:0 0 12px}
      .science-help-muted{color:var(--dsw-alias-label-secondary,#687080)}
      .science-help-nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin:16px 0 20px}
      .science-help button{font:inherit;cursor:pointer;color:inherit}
      .science-help-nav button{display:flex;align-items:baseline;gap:7px;text-align:left;padding:8px 10px;border:1px solid var(--dsw-alias-border-l3,#d9dee7);border-radius:8px;background:transparent;overflow-wrap:anywhere}
      .science-help-nav button:hover,.science-help-copy:hover{background:var(--dsw-alias-interactive-bg-hover,#edf0f6)}
      .science-help-nav button[aria-pressed="true"]{background:var(--dsw-alias-bg-layer-2,#f1f3f9);border-color:var(--dsw-alias-label-secondary,#687080);font-weight:600}
      .science-help-number{font-size:11px;color:var(--dsw-alias-label-tertiary,#687080);font-variant-numeric:tabular-nums}
      .science-help-detail{border-top:1px solid var(--dsw-alias-border-l3,#d9dee7);padding-top:20px}
      .science-help ul{padding-left:19px;margin:0}
      .science-help li+li{margin-top:4px}
      .science-help-prompt-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:20px}
      .science-help-prompt-heading h3{margin:0}
      .science-help-copy{flex:none;padding:4px 10px;border:1px solid var(--dsw-alias-border-l3,#d9dee7);border-radius:6px;background:transparent}
      .science-help-prompt{display:block;resize:vertical;width:100%;max-width:100%;margin-top:8px;padding:12px;border:1px solid var(--dsw-alias-border-l3,#d9dee7);border-radius:8px;background:var(--dsw-alias-bg-layer-1,#f7f8fa);color:inherit;font:12px/1.7 var(--dsw-font-family,sans-serif)}
      .science-help-status{min-height:22px;margin-top:6px;font-size:12px}
      .science-help button:focus-visible,.science-help-prompt:focus-visible{outline:2px solid var(--dsw-alias-label-secondary,#687080);outline-offset:2px}
      @media(max-width:480px){.science-help{padding:16px}.science-help-nav{grid-template-columns:1fr}}
    `;
    function HelpExample({example}) {
      const prompt=useRef(null),[status,setStatus]=useState('');
      async function copyPrompt() {
        try {
          await navigator.clipboard.writeText(example.prompt);
          setStatus('已复制，请粘贴到对话框并替换 <…> 中的内容。');
        } catch {
          prompt.current?.focus();prompt.current?.select();
          setStatus('请选中示例文字，按 Ctrl+C / ⌘C 复制后粘贴到对话框。');
        }
      }
      return createElement('section',{className:'science-help-detail','aria-label':example.title},
        createElement('h2',null,example.title),
        createElement('p',{className:'science-help-muted'},example.description),
        createElement('h3',null,'准备材料'),
        createElement('ul',null,...example.inputs.map(text=>createElement('li',{key:text},text))),
        createElement('div',{className:'science-help-prompt-heading'},
          createElement('h3',null,'示例提问'),
          createElement('button',{type:'button',className:'science-help-copy',onClick:copyPrompt},'复制示例')),
        createElement('textarea',{ref:prompt,className:'science-help-prompt',readOnly:true,value:example.prompt,rows:10,'aria-label':example.title+'示例提问',spellCheck:false}),
        createElement('div',{className:'science-help-status science-help-muted',role:'status'},status),
        createElement('h3',null,'预期产物'),
        createElement('p',null,example.outputs));
    }
    function UsageHelp() {
      const [selected,setSelected]=useState(examples[0].id);
      const example=examples.find(item=>item.id===selected);
      return createElement('div',{className:'science-help','aria-label':'Science 使用示例'},
        createElement('style',null,helpStyles),
        createElement('h2',null,'如何使用'),
        createElement('p',{className:'science-help-muted'},'选择使用场景，复制示例提问，替换 <…> 中的路径与研究信息后发送。'),
        createElement('nav',{className:'science-help-nav','aria-label':'使用示例分类'},...examples.map((item,index)=>
          createElement('button',{type:'button',key:item.id,'aria-pressed':selected===item.id,onClick:()=>setSelected(item.id)},
            createElement('span',{className:'science-help-number','aria-hidden':true},String(index+1).padStart(2,'0')),item.title))),
        createElement(HelpExample,{key:example.id,example}));
    }
    function OpenHelp({openHelp}) {
      return createElement('button',{type:'button',onClick:openHelp,title:'查看科研分析、绘图与报告的使用示例',
        style:{font:'inherit',fontSize:12,color:'var(--dsw-alias-label-secondary,inherit)',background:'transparent',border:0,padding:'4px 6px',cursor:'pointer',textDecoration:'underline',textUnderlineOffset:3,whiteSpace:'nowrap'}},'如何使用');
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
          title:()=> 'Science · 如何使用',guide:[{id:'science-usage-help',order:24,title:()=> 'Science · 如何使用',
            description:()=> '分析、绘图、参考图复现与解读报告的七类示例'}]}),'science-help.tab');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab',key:helpProvider,
        },UsageHelp)),'science-help.body');
        ctx.effect(()=>ctx.slots.inject('conversation.session.header.actions',()=>ctx.slots.register({
          name:'conversation.session.header.actions',id:'science-usage-help-open',order:-5,
          inject:sessionId=>({openHelp:()=>ctx.sidebarRight.openTabIn(sessionId,helpKind)}),
        },OpenHelp)),'science-help.header');
      },
    };
  },
});
