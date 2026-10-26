// DSH's documented Client bundle protocol; React is supplied by the host.
window.__ModuleLoader__.load({
  id: 'dsh-science-workbench',
  factory(require) {
    const { createElement, Fragment, useEffect, useRef, useState, useSyncExternalStore } = require('react');
    const provider='dsh-science-workbench',kind='science-workspace';
    const helpProvider='dsh-science-workbench-help',helpKind='science-usage-help';
    const monitorProvider='dsh-science-workbench-monitor',monitorKind='science-compute-monitor';
    const activityProvider='dsh-science-workbench-activity',activityKind='science-run-activity';
    // P1 display: shared subscriptions per session/turn; a snapshot replaces all prior
    // state on reconnect. The native transcript continues to own tool inputs/outputs.
    const activityStores=new Map();
    const activityStore=(session,turn=null)=>{
      const key=JSON.stringify([session,turn]);if(activityStores.has(key))return activityStores.get(key);
      let state={status:'CONNECTING',runs:[]},stream=null,abort=null,timer=null,closed=true,revision=null;
      const listeners=new Set(),publish=value=>{state=value;for(const listener of listeners)listener();};
      const path='/science/runtime/activity?session='+encodeURIComponent(session)+(turn===null?'':'&turn='+turn);
      const accept=value=>{
        if(value?.schemaVersion!=='science-activity/1'||value.session!==session||!Array.isArray(value.runs)||typeof value.revision!=='string')throw Error('INVALID_RESPONSE');
        if(value.revision!==revision||state.status!=='LIVE'){revision=value.revision;publish({...value,status:'LIVE'});}
      };
      const refresh=async()=>{
        const signal=abort.signal;
        try{
          const response=await fetch(path,{credentials:'same-origin',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])});
          if(closed||signal.aborted)return;
          if(response.status===404){publish({status:'UNAVAILABLE',runs:[]});return false;}
          if(!response.ok)throw Error('HTTP_'+response.status);
          const value=await response.json();if(!closed&&!signal.aborted)accept(value);return true;
        }catch{if(!closed&&!signal.aborted)publish({...state,status:'RECONNECTING'});return false;}
      };
      const start=async()=>{
        closed=false;abort=new AbortController();
        const signal=abort.signal;let healthy=false;
        await refresh();if(closed||signal.aborted||state.status==='UNAVAILABLE')return;
        const delay=()=>turn!==null&&!state.runs?.some(run=>['ACCEPTED','RUNNING','WAITING'].includes(run.status)||run.jobs.some(job=>['SUBMITTING','SUBMITTED','PENDING','RUNNING','COMPLETING'].includes(job.status)))?30000:healthy?30000:3000;
        const poll=async()=>{await refresh();if(!closed&&!signal.aborted)timer=setTimeout(poll,delay());};
        // Completed turn cards use bounded refreshes; only the current session
        // panel/dock holds an SSE connection, avoiding one stream per old turn.
        if(turn===null&&typeof EventSource==='function'&&state.status!=='UNAVAILABLE')try{
          stream=new EventSource(path+'&stream=1');
          stream.addEventListener('snapshot',event=>{if(closed||signal.aborted)return;try{accept(JSON.parse(event.data));healthy=true;}catch{healthy=false;publish({...state,status:'RECONNECTING'});}});
          stream.onerror=()=>{if(!closed&&!signal.aborted){healthy=false;publish({...state,status:'RECONNECTING'});clearTimeout(timer);timer=setTimeout(poll,1000);}};
        }catch{healthy=false;}
        // Refresh also detects expired authentication and recovers if EventSource
        // is unavailable. No tool, model or SSH mutation is made by the display.
        timer=setTimeout(poll,delay());
      };
      const close=()=>{closed=true;abort?.abort();stream?.close();stream=null;clearTimeout(timer);};
      const value={getSnapshot:()=>state,subscribe(listener){listeners.add(listener);if(listeners.size===1)start();return()=>{listeners.delete(listener);if(!listeners.size){close();activityStores.delete(key);}};},close};
      activityStores.set(key,value);return value;
    };
    const activityLabels={ACCEPTED:'已接收',RUNNING:'运行中',WAITING:'等待处理',COMPLETED:'执行完成',FAILED:'失败',
      NOT_DISPATCHED:'未执行',CANCELLED:'已取消',INTERRUPTED:'已中断',NOT_OBSERVED:'未观测',RECORDED:'已登记',
      PREPARED:'已准备',ANNOUNCED:'已声明',STREAMING:'接收中',PENDING:'排队中',SUBMITTING:'正在提交',SUBMITTED:'已提交',
      COMPLETING:'正在结束',CANCEL_REQUESTED:'正在取消',RECOVERY_REQUIRED:'需要核对',SUBMISSION_UNKNOWN:'提交待核对'};
    const activityLabel=(status,zh)=>zh?(activityLabels[status]??status):status.replaceAll('_',' ').toLowerCase();
    const activityGlyph=status=>['COMPLETED','RECORDED'].includes(status)?'✓':['FAILED','NOT_DISPATCHED'].includes(status)?'!':
      ['RUNNING','STREAMING','PENDING','SUBMITTING','SUBMITTED','COMPLETING','PREPARED'].includes(status)?'◌':['CANCELLED','INTERRUPTED'].includes(status)?'⊘':'·';
    function ActivityGallery({artifacts,zh}) {
      const [expanded,setExpanded]=useState(false),[selected,setSelected]=useState(null),[failed,setFailed]=useState({}),dialog=useRef(null);
      const images=artifacts.filter(a=>a.previewable),current=images.find(a=>a.id===selected);
      useEffect(()=>{const el=dialog.current;if(!el)return;if(current&&!el.open)el.showModal();else if(!current&&el.open)el.close();},[current?.id]);
      const cells=expanded||images.length<=6?images:images.slice(0,5);
      const image=a=>failed[a.id]?createElement('span',{className:'science-activity-image-missing'},zh?'预览不可用':'Preview unavailable'):
        createElement('img',{src:a.download+'&preview=1',alt:a.name,loading:'lazy',decoding:'async',onError:()=>setFailed(value=>({...value,[a.id]:true}))});
      const nav=delta=>setSelected(images[(images.findIndex(a=>a.id===selected)+delta+images.length)%images.length]?.id);
      return createElement(Fragment,null,
        images.length>0&&createElement('div',{className:'science-activity-grid','aria-label':zh?'图片产物':'Image artifacts'},
          ...cells.map(a=>createElement('button',{type:'button',key:a.id,className:'science-activity-thumbnail',onClick:()=>setSelected(a.id),title:a.name},image(a),createElement('span',null,a.name.split('/').at(-1)))),
          !expanded&&images.length>6&&createElement('button',{type:'button',className:'science-activity-more',onClick:()=>setExpanded(true)},'+ '+(images.length-5)+(zh?' 张图片':' more'))),
        artifacts.length>0&&createElement('details',{className:'science-activity-artifacts'},createElement('summary',null,(zh?'全部产物与溯源':'Artifacts & provenance')+' · '+artifacts.length),
          ...artifacts.map(a=>createElement('div',{key:a.id,className:'science-activity-artifact'},
            createElement('a',{href:a.download,target:'_blank',rel:'noopener noreferrer'},a.name),
            createElement('a',{href:a.context,target:'_blank',rel:'noopener noreferrer'},zh?'来源与复跑':'Provenance'),
            createElement('code',null,'SHA256 '+a.sha256)))),
        createElement('dialog',{ref:dialog,className:'science-activity-lightbox','aria-label':zh?'图片预览':'Image preview',onClose:()=>setSelected(null),
          onKeyDown:event=>{if(event.key==='ArrowRight'){event.preventDefault();nav(1);}if(event.key==='ArrowLeft'){event.preventDefault();nav(-1);}}},
          current&&createElement(Fragment,null,
            createElement('header',null,createElement('strong',null,current.name),createElement('button',{type:'button',autoFocus:true,onClick:()=>setSelected(null)},zh?'关闭':'Close')),
            createElement('iframe',{className:'science-image-canvas-frame',title:zh?'图片画布':'Image canvas',src:'/science/canvas?session='+(current.download.match(/[?&]session=([^&]+)/)?.[1]??'')+'&artifact='+encodeURIComponent(current.id)}),createElement('footer',null,
              createElement('button',{type:'button',disabled:images.length<2,onClick:()=>nav(-1)},zh?'上一张':'Previous'),
              createElement('span',null,(images.findIndex(a=>a.id===selected)+1)+' / '+images.length),
              createElement('button',{type:'button',disabled:images.length<2,onClick:()=>nav(1)},zh?'下一张':'Next'),
              createElement('a',{href:current.download,target:'_blank',rel:'noopener noreferrer'},zh?'下载':'Download'),
              createElement('a',{href:current.context,target:'_blank',rel:'noopener noreferrer'},zh?'查看溯源':'Provenance')))));
    }
    function ActivityRun({run,zh,compact=false}) {
      const cancelled=run.failures.filter(f=>['CANCELLED','INTERRUPTED'].includes(f.status));
      const errors=run.failures.filter(f=>!cancelled.includes(f));
      return createElement('article',{className:'science-activity-run','data-run-id':run.id,'data-run-status':run.status},
        createElement('header',{className:'science-activity-run-heading'},createElement('strong',null,zh?'运行过程':'Run activity'),
          createElement('span',{'data-state':run.status},activityLabel(run.status,zh))),
        createElement('div',{className:'science-activity-stages','aria-label':zh?'运行阶段':'Run stages'},...run.stages.map(stage=>createElement('div',{key:stage.id,'data-state':stage.status},
          createElement('span',{'aria-hidden':true},activityGlyph(stage.status)),createElement('strong',null,zh?stage.label:({model:'Model',tools:'Tools',compute:'Compute',artifacts:'Artifacts'})[stage.id]),
          createElement('span',null,activityLabel(stage.status,zh)+(stage.count?' · '+stage.count:''))))),
        (errors.length>0||cancelled.length>0)&&createElement('details',{className:'science-activity-failures',open:true},
          createElement('summary',null,(zh?'失败与中断摘要':'Failures & interruptions')+' · '+run.failures.length),
          ...run.failures.map(f=>createElement('p',{key:f.id},createElement('strong',null,f.label),' · '+activityLabel(f.status,zh)+(f.errorCode?' · '+f.errorCode:''))),
          createElement('small',null,zh?'保留每次失败记录；原始输入输出见对话中的同名工具记录。':'Each attempt is retained. Original inputs and outputs remain in the native transcript.')),
        run.tools.length>0&&createElement('details',{className:'science-activity-tools',open:compact?false:undefined},
          createElement('summary',null,(zh?'工具调用':'Tool calls')+' · '+run.tools.length+(errors.filter(f=>f.kind==='tool').length?' · '+errors.filter(f=>f.kind==='tool').length+(zh?' 次失败':' failed'):'')),
          ...run.tools.map(tool=>createElement('details',{key:tool.id,className:'science-activity-tool','data-tool-status':tool.status},
            createElement('summary',null,createElement('span',{'data-state':tool.status,'aria-hidden':true},activityGlyph(tool.status)),
              createElement('span',null,tool.name),createElement('small',{'data-state':tool.status},activityLabel(tool.status,zh)+(tool.errorCode?' · '+tool.errorCode:''))),
            createElement('dl',null,...[[zh?'调用编号':'Call ID',tool.callId],[zh?'模型请求':'Model request',tool.modelRequestId??(zh?'未观测':'Not observed')],
              [zh?'关联依据':'Binding',tool.modelBinding],[zh?'输入摘要哈希':'Input hash',tool.argumentsHash],[zh?'输出摘要哈希':'Output hash',tool.resultHash??'—'],
              [zh?'状态来源':'Outcome source',tool.outcomeSource??'NATIVE_TOOL_DISPATCH']].flatMap(([label,value])=>[createElement('dt',{key:label+'-dt'},label),createElement('dd',{key:label+'-dd'},value)]))))),
        run.jobs.length>0&&createElement('details',{className:'science-activity-jobs'},createElement('summary',null,(zh?'计算与 SSH 作业':'Compute & SSH jobs')+' · '+run.jobs.length),
          ...run.jobs.map(job=>createElement('p',{key:job.id},createElement('strong',null,job.backendType==='ssh'?'SSH':job.backendType??'Compute'),' · '+job.id+' · '+activityLabel(job.status,zh),
            createElement('small',null,(zh?'产物收集：':'Collection: ')+(job.collection_status??'NOT_OBSERVED'))))),
        createElement(ActivityGallery,{artifacts:run.artifacts,zh}),
        !compact&&createElement('details',{className:'science-activity-models'},createElement('summary',null,zh?'模型与运行链':'Model & run chain'),
          createElement('code',null,run.id),...run.models.map(m=>createElement('p',{key:m.id},m.provider+' / '+m.model+' · '+activityLabel(m.status,zh))),
          createElement('a',{href:run.chain,target:'_blank',rel:'noopener noreferrer'},zh?'查看 P1 运行链 JSON':'P1 run chain JSON')),
        run.truncated&&createElement('p',{className:'science-activity-note'},zh?'此卡片已达展示上限；完整关联见 P1 运行链。':'Display limit reached; inspect the P1 run chain for additional records.'),
        createElement('p',{className:'science-activity-note'},zh?'执行状态与科学结果验证分别记录。':'Execution status and scientific validation are recorded separately.'));
    }
    function ActivityView({scienceSessionId,turn=null,mode='panel',openActivity}) {
      const [language]=useLanguage(),zh=language!=='en',store=activityStore(scienceSessionId,turn);
      const state=useSyncExternalStore(store.subscribe,store.getSnapshot);
      let runs=state.runs??[];
      if(mode==='dock')runs=runs.filter(run=>['ACCEPTED','RUNNING','WAITING'].includes(run.status)||run.jobs.some(job=>['SUBMITTING','SUBMITTED','PENDING','RUNNING','COMPLETING','CANCEL_REQUESTED','RECOVERY_REQUIRED','SUBMISSION_UNKNOWN'].includes(job.status))).slice(0,1);
      if(mode!=='panel'&&!runs.length)return null;
      return createElement('section',{className:'science-activity science-activity-'+mode,lang:zh?'zh-CN':'en','aria-label':zh?'运行过程':'Run activity'},
        createElement('link',{rel:'stylesheet',href:'/science/workspace/activity.css'}),
        mode==='panel'&&createElement('header',{className:'science-activity-heading'},createElement('h2',null,zh?'运行过程':'Run activity'),createElement('span',null,'P1')),
        mode==='dock'&&createElement('button',{type:'button',className:'science-activity-open',onClick:openActivity},zh?'展开运行过程 ↗':'Open run activity ↗'),
        state.status!=='LIVE'&&createElement('p',{role:'status',className:'science-activity-note'},state.status==='UNAVAILABLE'?(zh?'当前会话没有可用的 P1 运行记录。':'P1 records are unavailable for this session.'):
          state.status==='CONNECTING'?(zh?'正在连接运行记录…':'Connecting…'):(zh?'连接中断，正在重连；下方保留最后一次状态。':'Reconnecting; showing the last received state.')),
        !runs.length&&state.status==='LIVE'&&createElement('p',{className:'science-activity-note'},zh?'开始 Science 任务后，这里显示实际观测到的阶段、工具和产物。':'Start a Science task to see observed stages, tools and artifacts.'),
        ...runs.map(run=>createElement(ActivityRun,{key:run.id,run,zh,compact:mode==='dock'})),
        state.hasMore&&mode==='panel'&&createElement('p',{className:'science-activity-note'},zh?'显示最近 10 次运行；较早记录可从对应对话的运行卡片查看。':'Showing 10 recent runs. Earlier runs remain attached to their conversation turns.'));
    }
    function ActivityDock(props){return createElement(ActivityView,{...props,mode:'dock'});}
    function ActivityTail(props){
      // Native turnTail owns a TurnLocation, not its numeric event coordinate.
      const turn=typeof props.turn==='number'?props.turn:props.turn?.turn;
      return Number.isSafeInteger(turn)?createElement(ActivityView,{...props,turn,mode:'tail'}):null;
    }
    function OpenActivity({openActivity}){const [language]=useLanguage();return createElement('button',{type:'button',onClick:openActivity,
      style:{font:'inherit',fontSize:12,color:'inherit',background:'transparent',border:0,padding:'4px 6px',cursor:'pointer',whiteSpace:'nowrap'}},language==='en'?'Run activity':'运行过程');}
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
        description:'从结果表绘图，或使用 72 套参考图模板复现版式与配色，支持 R/Python 绘图和 Shiny 交互调参。',
        inputs:['用于绘图的数据表（如 DESeq2/edgeR/clusterProfiler/WGCNA 结果表）或已登记的数据与绘图代码。','图形类型或参考图模板 ID（如 volcano_104632、pca_17028、heatmap_79631、gsea_44807）、分组与样本量信息。'],
        prompt:`请根据 <results.tsv> 使用参考图模板 <volcano_104632 / pca_17028 / heatmap_79631 / gsea_44807 / enrichment_dot_52553 / enrichment_bar_105687 / wgcna_25763> 绘制 <火山图 / PCA / 热图 / GSEA / 富集气泡图 / 富集条形图 / WGCNA>。
列名与含义：<自动映射或手动指定 col_x / col_y / feature_id>；样本量设计：<n_group1=3 vs n_group2=3>。
请先通过 DataContract 与样本量统计护栏检查数据是否适合该图形（如 1v1 无重复禁止画普通 P 值火山图，WGCNA 需 N≥15），再调用 R 或 Python 双引擎 1:1 渲染。
尺寸：<宽 × 高>；字体：<Arial>；配色：<模板原刊配色或自定义色板>；导出：<PDF / SVG / PNG 矢量与高分位图 + 零依赖独立 .R / .py 脚本>。
调整坐标轴、阈值线、图例与 Top N 基因避让标注；渲染完成后自动启动 Shiny Studio 后台服务并弹窗询问用户是否立即打开 Shiny 交互调参（若选择打开则自动加载当前数据与模板，若选择暂不打开则保留右上角「Shiny 调参」按钮及 open_shiny_studio.command / .html 随时打开入口）。`,
        outputs:'PDF/SVG/PNG 出版级图稿、零依赖可复跑 .R/.py 独立脚本、DataContract 诊断记录；渲染后自动弹窗确认是否打开 Shiny Studio 并永久保留一键重开入口。',
      },
      {
        id:'reconstruction',title:'美图复现',
        description:'根据论文图片或内置模板复现版式、配色与字体，生成可用 R/Python 调整的图稿。',
        inputs:['参考图路径、论文 PDF 与页码，或参考图模板编号（7 大核心技能 72 套 Spec v2.0.0 模板 / 32 类组学 477 套预设）。','对应真实数据表、列名映射关系、样本量实验设计、尺寸与输出格式要求。'],
        prompt:`请复现参考图：<参考图片路径 / 参考图模板 ID 如 volcano_104632 (Molecular Cell 2025 Fig 5f)>，重点是 <面板编号>。
对应数据：<data.tsv>；列名与面板对应关系：<自动别名识别或指定对应关系>。
先拆解图形类型、布局、坐标轴、配色、标签和统计标注，核对 DataContract 列名映射与样本量统计护栏，列出缺失数据与歧义。
根据真实数据调用 Python 与 R 双引擎 1:1 建立可调整的复现图稿，导出零依赖独立脚本并逐项对照参考图检查。
尺寸与导出要求：<PDF / SVG / PNG>。保留代码、参数与数据来源（provenance）。
如果只有截图而没有原始数据，请说明可复现的外观范围；若需演示数据，先征求我的同意并明确标注 synthetic 模拟数据。
不要把外观相似当作科学结果已经复现。`,
        outputs:'参考图拆解、数据契约映射报告、Python/R 1:1 复现图稿、零依赖独立脚本与 Shiny 对照调参入口。',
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
      plotting:{title:'Plotting & refinement',description:'Plot result tables or recreate reference figures with 72 templates, R/Python rendering and interactive Shiny controls.',
        inputs:['The source result table (e.g. DESeq2, edgeR, clusterProfiler, WGCNA), or registered data and plotting code.','Plot type or reference template ID (e.g. volcano_104632, pca_17028, heatmap_79631, gsea_44807), sample-size design and export requirements.'],
        prompt:`Plot <volcano / PCA / heatmap / GSEA / enrichment dot / enrichment bar / WGCNA> from <results.tsv> using reference template <volcano_104632 / pca_17028 / heatmap_79631 / gsea_44807>.
Column definitions: <auto-detect via DataContract or specify col_x / col_y>; sample-size design: <n_group1=3 vs n_group2=3>.
First verify that the data and sample-size statistical guardrails support this plot, then render via the 1:1 R or Python engine.
Dimensions: <width × height>; font: <Arial>; palette: <journal template palette or custom>; export: <PDF / SVG / PNG + standalone .R / .py script>.
Refine axes, threshold lines, legends and non-overlapping Top N labels; after rendering, automatically launch the Shiny Studio daemon and pop up a prompt asking whether to open Shiny Studio immediately (or keep the persistent header button and open_shiny_studio.command / .html entry for later).`,
        outputs:'Publication PDF/SVG/PNG figures, zero-dependency standalone .R/.py scripts, DataContract diagnostics, automatic Shiny Studio popup prompt and persistent reopen entry.'},
      reconstruction:{title:'Figure reconstruction',description:'Recreate the layout, colors and typography of a reference figure with editable R/Python code and recorded sources.',
        inputs:['A reference image, paper PDF and page, or a reference template ID (72 Spec v2.0.0 templates across 7 core skills / 477 presets across 32 omics categories).','Source data table, column-to-panel mapping, sample-size design, dimensions and export format.'],
        prompt:`Recreate <reference image / reference template ID e.g. volcano_104632 (Molecular Cell 2025 Fig 5f)>, focusing on <panel labels>.
Source data: <data.tsv>; column-to-panel mapping: <auto-mapped or explicit mapping>.
First identify plot types, layout, axes, colors, labels and statistical annotations; check DataContract mapping and sample-size guardrails.
Build an editable 1:1 R / Python figure from real data, export a standalone script, and check it against the reference.
Dimensions and exports: <PDF / SVG / PNG>. Preserve code, parameters and provenance.
If only a screenshot is available, explain what can be reproduced visually. Ask before using demonstration data and clearly label synthetic data.
Do not treat visual similarity as reproduction of the scientific result.`,
        outputs:'Reference breakdown, DataContract report, 1:1 R/Python figure, standalone script, comparison checks and Shiny refinement.'},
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
      plotting:[['ggplot2','R plotting & figure recreation','R 科研绘图与美图复现'],['matplotlib','Python plotting & figure recreation','Python 科研绘图与美图复现'],['Shiny','Interactive Studio & script export','交互调参门户与独立脚本导出']],
      reconstruction:[['FigureRecipe','72 reference templates & figure recipes','72 套参考图模板与绘图配方'],['DataContract','Auto column mapping & guardrails','自动列名识别与统计护栏'],['Shiny','3-way comparison & live refinement','原图/Python/R 三联对照与调参']],
      report:[['science_synthesis_register','Fixed report and evidence links','固定报告与证据关联'],['science_synthesis_finalize','Local delivery checks','本地交付检查'],['science_review','Configured independent review','已配置的独立复核']],
    };
    const figureTutorials={
      default:{
        zh:{
          steps:[
            '1. 浏览顶刊模板库：运行 science-workbench figure list 查看 7 大核心双引擎技能（plot-volcano、plot-pca、plot-heatmap、plot-gsea、plot-enrichment-dot、plot-enrichment-bar、plot-wgcna，共 72 套 Spec v2.0.0 顶刊模板）及 32 类组学 477 套预设。',
            '2. 自动列名映射与统计护栏：传入上游结果表（如 DESeq2、edgeR、Seurat、clusterProfiler、WGCNA），DataContract 自动识别 gene_symbol / log2FoldChange / padj 等别名；无匹配列时严格抛错 DataContractError（绝不按列序号盲猜），并检查样本量护栏（如 1v1 拦截 P 值火山图、WGCNA 要求 N≥15）。',
            '3. 双引擎 1:1 渲染与自动弹窗调参：指定 --engine python 或 --engine r，一键输出 PDF / PNG / SVG 及独立 .R / .py 脚本；渲染完成后自动启动后台 Shiny Studio 并弹窗询问是否立即打开调参（若暂不打开，仍可通过顶部「Shiny 调参」按钮、open_shiny_studio.command 或 figure open-shiny 随时打开）。',
            '4. 新图自动分析复刻入库：运行 science-workbench figure ingest --image <新图路径> 自动提取色板/边框/网格、Python+R 双引擎 1:1 复刻并注册到模板库。',
          ],
          code:`# 1) 查看火山图 12 套顶刊模板 (Nature / Cell / Nature Medicine / Molecular Cell 等)
node packages/dsh-science-workbench/bin/science.mjs figure list plot-volcano

# 2) 渲染 Molecular Cell 2025 (volcano_104632) 模板，自动弹窗询问是否打开 Shiny Studio 并保留随时重开入口
node packages/dsh-science-workbench/bin/science.mjs figure render \\
  --skill plot-volcano --template volcano_104632 \\
  --input ./deseq2_results.tsv --engine python \\
  --output-prefix ./output/volcano_104632 \\
  --export-script ./output/volcano_104632_standalone.R \\
  --params '{"x_cutoff":1.0,"p_cutoff":0.05,"top_n_labels":8}' \\
  --design '{"n_group1":3,"n_group2":3}'

# 3) 若此前选择了「暂不打开」，后续随时一键重新打开最近一次渲染的 Shiny Studio
node packages/dsh-science-workbench/bin/science.mjs figure open-shiny
# 或直接双击输出目录中的 ./output/open_shiny_studio.command / open_shiny_studio.html

# 4) 传入新的好看图片，自动分析色板与版式、Python+R 双引擎 1:1 复刻并永久加入模板库
node packages/dsh-science-workbench/bin/science.mjs figure ingest \\
  --image ./my_new_figure.png --skill plot-volcano \\
  --template-id volcano_my_custom_2026 --name "Custom Volcano" \\
  --input ./deseq2_results.tsv`,
        },
        en:{
          steps:[
            '1. Browse journal templates: Run science-workbench figure list to inspect 7 core dual-engine skills (plot-volcano, plot-pca, plot-heatmap, plot-gsea, plot-enrichment-dot, plot-enrichment-bar, plot-wgcna; 72 Spec v2.0.0 templates) plus 477 presets across 32 omics categories.',
            '2. Auto column mapping & statistical guardrails: Pass upstream tables (DESeq2, edgeR, Seurat, clusterProfiler, WGCNA); DataContract maps aliases automatically, raises DataContractError on unknown headers (never guessing by column index), and enforces sample-size guardrails (blocking 1v1 p-value volcanos or N<8 WGCNA).',
            '3. 1:1 Python & R rendering + Shiny Studio popup confirmation: Choose --engine python or --engine r to generate PDF / PNG / SVG and standalone .R / .py scripts; upon completion, a popup asks whether to open Shiny Studio immediately or keep the persistent reopen entry (Shiny Studio header button, open_shiny_studio.command, or figure open-shiny).',
            '4. Auto-ingest new figures: Run science-workbench figure ingest --image <figure.png> to auto-extract palette/frame/grid, reproduce in Python & R, and register into the template library.',
          ],
          code:`# 1) List the 12 curated volcano templates (Nature / Cell / Molecular Cell, etc.)
node packages/dsh-science-workbench/bin/science.mjs figure list plot-volcano

# 2) Render Molecular Cell 2025 (volcano_104632) & pop up Shiny Studio confirmation
node packages/dsh-science-workbench/bin/science.mjs figure render \\
  --skill plot-volcano --template volcano_104632 \\
  --input ./deseq2_results.tsv --engine python \\
  --output-prefix ./output/volcano_104632 \\
  --export-script ./output/volcano_104632_standalone.R \\
  --params '{"x_cutoff":1.0,"p_cutoff":0.05,"top_n_labels":8}' \\
  --design '{"n_group1":3,"n_group2":3}'

# 3) Re-open the most recent Shiny Studio session anytime if you previously chose "Not Now"
node packages/dsh-science-workbench/bin/science.mjs figure open-shiny
# Or double-click ./output/open_shiny_studio.command / open_shiny_studio.html

# 4) Give ds-science a new figure to auto-analyze, 1:1 reproduce (Python + R) & add to library
node packages/dsh-science-workbench/bin/science.mjs figure ingest \\
  --image ./my_new_figure.png --skill plot-volcano \\
  --template-id volcano_my_custom_2026 --name "Custom Volcano" \\
  --input ./deseq2_results.tsv`,
        },
      },
    };
    const copy={
      en:{title:'How to use',intro:'View data requirements, examples and outputs for each analysis type.',workflows:'Analysis workflows',open:'Open example',back:'All workflows',prompt:'Prompt',inputs:'Data & inputs',tools:'Tools & methods',outputs:'Deliverables',tutorial:'Plotting tutorials & practical examples',copy:'Copy prompt',copied:'Copied. Paste into the conversation and replace the <…> placeholders.',manual:'Select the prompt and press Ctrl+C / ⌘C to copy it.',toolNote:'Bundled methods and workflow helpers; software dependencies are checked for the chosen analysis.',headerTitle:'Browse analysis, plotting and reporting examples',cover:'illustration',language:'Help language'},
      zh:{title:'如何使用',intro:'按分析类型查看数据要求、操作示例和输出内容。',workflows:'分析场景',open:'打开示例',back:'全部分析场景',prompt:'提示词',inputs:'数据与材料',tools:'可用工具与方法',outputs:'预期产物',tutorial:'绘图教程与实战例子',copy:'复制提示词',copied:'已复制，请粘贴到对话框并替换 <…> 中的内容。',manual:'请选中提示词，按 Ctrl+C / ⌘C 复制。',toolNote:'工作台技能与流程工具；具体分析使用前需核对软件依赖。',headerTitle:'查看分析、绘图和报告的使用示例',cover:'简笔画封面',language:'帮助页语言'},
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
    const lessonLabels={en:{back:'Back to example',frame:'Analysis tutorial'},zh:{back:'返回使用示例',frame:'分析教程'}};
    const guideLabels={en:{title:'User guide',close:'Close user guide',conversation:'Open a conversation to start this tutorial.'},zh:{title:'使用指南',close:'关闭使用指南',conversation:'打开一个对话后即可开始教程。'}};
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
      const tut=(figureTutorials[example.id]||figureTutorials.default)[language];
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
        createElement('button',{type:'button',className:'science-help-learn',onClick:onLearn,disabled:!canLearn},(language==='zh'?text.title+' · 进入教程':text.title+' · Open tutorial'),createElement(Arrow,{})),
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
        createElement('section',{className:'science-help-outputs'},createElement('h3',null,labels.outputs),createElement('p',null,text.outputs)),
        tut&&createElement('section',{className:'science-help-tutorial'},
          createElement('h3',null,labels.tutorial),
          createElement('ul',null,...tut.steps.map(step=>createElement('li',{key:step},step))),
          createElement('pre',{className:'science-help-code'},createElement('code',null,tut.code))));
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
          createElement('iframe',{title:localize(example,language).title+' · '+lessonLabels[language].frame,src:'/science/workspace/classroom?session='+encodeURIComponent(scienceSessionId)+'&lesson='+encodeURIComponent(example.id)+'&language='+language})):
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
    const shinyProvider='dsh-science-workbench-shiny',shinyKind='science-shiny-studio';
    const shinySkills=[
      ['plot-volcano','Volcano','火山图'],
      ['plot-pca','PCA','PCA 降维'],
      ['plot-heatmap','Heatmap','聚类热图'],
      ['plot-gsea','GSEA','GSEA 富集'],
      ['plot-enrichment-dot','Enrich Dot','富集气泡'],
      ['plot-enrichment-bar','Enrich Bar','富集条形'],
      ['plot-wgcna','WGCNA','WGCNA 网络'],
    ];
    const shinyCards=[
      [12,'Differential expression, thresholds and gene labels.','调整差异表达阈值、散点配色与基因标签。'],
      [10,'Explore sample groups, axes and confidence ellipses.','查看样本分组，调整坐标轴与置信椭圆。'],
      [10,'Arrange clusters, annotations and expression colors.','调整聚类、样本注释与表达量色阶。'],
      [10,'Refine enrichment curves and gene set comparisons.','调整富集曲线与基因集比较的展示方式。'],
      [10,'Compare pathways with dot size, color and order.','用气泡大小、颜色与排序展示通路富集。'],
      [10,'Refine pathway bars, labels and comparison layouts.','调整通路条形、文字标签与双向比较布局。'],
      [10,'Explore co-expression modules and trait relationships.','查看共表达模块，调整模块与性状关系图。'],
    ];
    const shinyLabels={
      en:{
        tab:'Science · Shiny Studio',
        button:'Shiny Studio',
        buttonTitle:'Open figure recreation and interactive plotting controls',
        modalTitle:'Figure Rendered — Open Shiny Studio?',
        modalDesc:'Your figure has been rendered. Would you like to open Shiny Studio now with your data and template pre-loaded, or keep the entry for later?',
        openNow:'Open Shiny Studio Now',
        later:'Not Now (Keep Re-open Entry)',
        hub:'72-Template Hub',
        external:'Open in Browser',
        starting:'Starting the interactive plotting studio…',
        title:'Plot settings',intro:'Choose a plot type to view templates and edit parameters.',families:'Plot families',back:'All plot families',templates:'templates',failed:'The studio could not be started. Try again.',retry:'Try again',resume:'Continue with your latest figure',
        reopenHint:'Tip: You can re-open Shiny Studio anytime via the "Shiny Studio" header button or open_shiny_studio.command in your output folder.',
      },
      zh:{
        tab:'Science · Shiny 调参',
        button:'Shiny 调参',
        buttonTitle:'打开美图复现与交互调参工作台',
        modalTitle:'图表已生成，打开交互调参？',
        modalDesc:'当前图表已完成双引擎渲染。是否立即打开已预载当前数据与模板参数的 Shiny Studio 进行交互微调？若暂不打开，将继续保留顶部「Shiny 调参」按钮与输出目录下的 open_shiny_studio.command 随时重开入口。',
        openNow:'立即打开 Shiny 调参',
        later:'暂不打开（保留入口）',
        hub:'72 模板总览',
        external:'浏览器新窗口打开',
        starting:'正在启动交互调参工作台…',
        title:'图形调参',intro:'选择图形类型，查看模板并调整参数。',families:'图形类型',back:'全部图形类型',templates:'套模板',failed:'工作台暂时无法启动，请重试。',retry:'重新连接',resume:'继续调整最近的图形',
        reopenHint:'提示：后续可随时点击右上角「Shiny 调参」按钮，或双击输出目录中的 open_shiny_studio.command 重新打开。',
      },
    };
    const shinyStudio=(()=>{
      let state={status:'IDLE',render:null,studioUrl:null,hubUrl:null,promptedId:null,promptOpen:false},csrf=null,timer=null;
      const listeners=new Set(),publish=value=>{state=value;for(const listener of listeners)listener();};
      const poll=async(session='')=>{
        try{
          const q=session?'?session='+encodeURIComponent(session):'';
          const res=await fetch('/science/workspace/figure-studio'+q,{credentials:'same-origin'});
          if(!res.ok)return state;
          const data=await res.json();
          if(typeof data?.csrf==='string')csrf=data.csrf;
          const render=data?.render??null;
          const isNewPending=Boolean(render?.render_id&&render.user_choice==='pending'&&render.render_id!==state.promptedId);
          publish({
            ...state,
            status:data?.status??state.status,
            render,
            studioUrl:data?.studioUrl??render?.studio_url??state.studioUrl,
            hubUrl:data?.hubUrl??render?.hub_url??state.hubUrl,
            promptedId:isNewPending?render.render_id:state.promptedId,
            promptOpen:isNewPending?true:(render?.user_choice==='pending'?state.promptOpen:false),
          });
        }catch{}
        return state;
      };
      const act=async(action,extra={},session='')=>{
        try{
          if(!csrf)await poll(session);
          const q=session?'?session='+encodeURIComponent(session):'';
          const res=await fetch('/science/workspace/figure-studio'+q,{
            method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({action,...extra,csrf}),
          });
          if(!res.ok)return {...state,status:'FAILED'};
          const data=await res.json();
          if(typeof data?.csrf==='string')csrf=data.csrf;
          const render=data?.render??state.render;
          publish({
            ...state,
            status:data?.status??state.status,
            render,
            studioUrl:data?.studioUrl??data?.studio_url??render?.studio_url??state.studioUrl,
            hubUrl:data?.hubUrl??data?.hub_url??render?.hub_url??state.hubUrl,
            promptOpen:false,
          });
          return {...state,datasetId:data.dataset_id??null};
        }catch{return {...state,status:'FAILED'};}
        return state;
      };
      const loop=session=>{
        clearTimeout(timer);
        timer=setTimeout(async()=>{
          if(document.visibilityState==='visible')await poll(session);
          loop(session);
        },3800);
      };
      const start=session=>{
        poll(session);loop(session);
        return()=>clearTimeout(timer);
      };
      return {
        getSnapshot:()=>state,
        subscribe:listener=>{listeners.add(listener);return()=>listeners.delete(listener);},
        poll,
        open:(extra={},session='')=>act('open',extra,session),
        ensure:(extra={},session='')=>act('ensure',extra,session),
        dismiss:(session='')=>act('dismiss',{},session),
        start,
      };
    })();
    function HelpTabTitle() {
      const [language]=useLanguage();return createElement('span',null,'Science · '+copy[language].title);
    }
    function ShinyTabTitle() {
      const [language]=useLanguage();return createElement('span',null,shinyLabels[language].tab);
    }
    function ShinyStudioPane({scienceSessionId}) {
      const [language,setLanguage]=useLanguage(),state=useSyncExternalStore(shinyStudio.subscribe,shinyStudio.getSnapshot);
      const [activeSkill,setActiveSkill]=useState(null),[showHub,setShowHub]=useState(false);
      const [connection,setConnection]=useState('IDLE'),[retry,setRetry]=useState(0);
      const [data,setData]=useState(null),[dataStatus,setDataStatus]=useState('CHECKING'),[dataError,setDataError]=useState('');
      const [selectedData,setSelectedData]=useState(null),[datasetId,setDatasetId]=useState(null);
      const dataRequest=useRef(0);
      const scroller=useRef(null),heading=useRef(null),lastCard=useRef(null),galleryScroll=useRef(0);
      const labels=shinyLabels[language];
      const detail=Boolean(activeSkill||showHub);
      const inspectData=async(file)=>{
        const generation=++dataRequest.current;setDataStatus('CHECKING');setDataError('');
        try{
          const query='?session='+encodeURIComponent(scienceSessionId)+(file?'&source='+encodeURIComponent(file.source)+'&path='+encodeURIComponent(file.path):'');
          const response=await fetch('/science/workspace/plot-recommendations'+query,{credentials:'same-origin'}),result=await response.json();
          if(generation!==dataRequest.current)return;
          if(!response.ok)throw Error(result.error||'DATA_CHECK_FAILED');
          setData(result);setDataError(result.error||'');setDataStatus('READY');
        }catch(error){if(generation===dataRequest.current){setDataStatus('FAILED');setDataError(error.message);}}
      };
      useEffect(()=>{
        if(detail)return;
        inspectData();
        const refresh=()=>inspectData();window.addEventListener('focus',refresh);window.addEventListener('science-plot-data',refresh);
        return()=>{++dataRequest.current;window.removeEventListener('focus',refresh);window.removeEventListener('science-plot-data',refresh);};
      },[detail,scienceSessionId]);
      useEffect(()=>{
        if(!detail)return;
        let stopped=false;setConnection('STARTING');setDatasetId(null);
        shinyStudio.ensure(activeSkill?{skill:activeSkill,...selectedData?{dataPath:selectedData.path,dataSource:selectedData.source}:{}}:{},scienceSessionId).then(result=>{
          if(!stopped){setDatasetId(result.datasetId||null);setConnection(['READY','OPENED'].includes(result.status)?'READY':'FAILED');}
        });
        return()=>{stopped=true;};
      },[activeSkill,showHub,scienceSessionId,retry,selectedData]);
      useEffect(()=>{
        if(detail)heading.current?.focus({preventScroll:true});
        else {scroller.current?.scrollTo({top:galleryScroll.current,behavior:'instant'});scroller.current?.querySelector('[data-plot-skill="'+lastCard.current+'"]')?.focus({preventScroll:true});}
      },[detail]);
      useEffect(()=>{setActiveSkill(null);setShowHub(false);setData(null);setSelectedData(null);setDatasetId(null);},[scienceSessionId]);
      const baseHub=state.hubUrl||'http://127.0.0.1:8780/';
      const skill=shinySkills.find(item=>item[0]===activeSkill);
      const tplQuery=state.render?.template_id&&activeSkill===state.render.skill_id?'&tpl='+encodeURIComponent(state.render.template_id):'';
      const targetUrl=showHub?baseHub+'?view=templates':(baseHub.replace(/\/$/,'')+'/studio/'+activeSkill+'/?autoload=1'+(datasetId?'&dataset='+encodeURIComponent(datasetId):tplQuery+(data?.report?'&example=1':'')));
      const open=(id,useData=false)=>{galleryScroll.current=scroller.current?.scrollTop??0;lastCard.current=id;setConnection('STARTING');setSelectedData(useData?data.file:null);setActiveSkill(id);};
      const recommendations=dataStatus==='READY'?data?.report?.recommendations??[]:[];
      const zh=language==='zh';
      return createElement('div',{className:'science-shiny-pane'+(detail?' science-shiny-detail':''),lang:language},
        createElement('link',{rel:'stylesheet',href:'/science/workspace/help.css'}),
        detail?createElement(Fragment,null,
          createElement('div',{className:'science-shiny-toolbar'},
            createElement('button',{type:'button',className:'science-help-back',onClick:()=>{setActiveSkill(null);setShowHub(false);}},createElement(Arrow,{back:true}),labels.back),
            createElement('h2',{ref:heading,tabIndex:-1},showHub?labels.hub:skill?.[language==='en'?1:2]),
            createElement('a',{className:'science-shiny-ext-link',href:targetUrl,target:'_blank',rel:'noopener noreferrer'},labels.external)),
          connection==='READY'?createElement('iframe',{key:targetUrl,title:showHub?labels.hub:skill?.[language==='en'?1:2],src:targetUrl}):
            createElement('div',{className:'science-shiny-loading',role:'status'},connection==='FAILED'?labels.failed:labels.starting,
              connection==='FAILED'&&createElement('button',{type:'button',onClick:()=>setRetry(value=>value+1)},labels.retry))):
          createElement('div',{ref:scroller,className:'science-help science-shiny-gallery'},
            createElement('div',{className:'science-help-topbar'},
              createElement('div',{className:'science-help-language',role:'group','aria-label':copy[language].language},
                createElement('button',{type:'button','aria-label':'English','aria-pressed':language==='en',onClick:()=>setLanguage('en')},'EN'),
                createElement('span',{'aria-hidden':true},'/'),
                createElement('button',{type:'button','aria-label':'中文','aria-pressed':language==='zh',onClick:()=>setLanguage('zh')},'中文')),
              createElement('span',{className:'science-help-eyebrow'},'SCIENCE / SHINY STUDIO')),
            createElement('header',{className:'science-help-heading'},createElement('h2',null,labels.title),createElement('p',null,labels.intro),
              createElement('div',{className:'science-shiny-gallery-actions'},
                createElement('button',{type:'button',onClick:()=>{galleryScroll.current=scroller.current?.scrollTop??0;setConnection('STARTING');setShowHub(true);}},labels.hub),
                state.render?.template_id&&createElement('button',{type:'button',onClick:()=>open(state.render.skill_id)},labels.resume+' · '+state.render.template_id))),
            createElement('section',{className:'science-data-recommendations','aria-label':zh?'数据图形推荐':'Plots for your data'},
              createElement('div',{className:'science-data-heading'},createElement('strong',null,zh?'当前数据推荐':'Plots for your data'),
                createElement('button',{type:'button',onClick:()=>inspectData(data?.file)},zh?'重新检查':'Check again')),
              data?.files?.length>0&&createElement('label',null,zh?'数据表 ':'Table ',createElement('select',{'aria-label':zh?'用于推荐的数据表':'Data table for recommendations',value:JSON.stringify(data.file),onChange:event=>inspectData(JSON.parse(event.target.value))},...data.files.map(file=>createElement('option',{key:JSON.stringify(file),value:JSON.stringify(file)},(file.source==='local'?'':file.source+' · ')+file.path)))),
              createElement('p',{role:'status'},dataStatus==='CHECKING'?(zh?'正在检查工作区表格…':'Checking workspace tables…'):dataError?(zh?'数据检查未完成：':'Data check failed: ')+dataError:recommendations.length?(zh?'已识别 '+recommendations.length+' 类可用图形，点击推荐卡片载入当前数据。':recommendations.length+' plot families match. Open a recommended card to load this table.'):(zh?'未发现匹配的表格。可选择工作区中的 CSV / TSV，或进入调参页上传数据。':'No matching table found. Select a CSV / TSV in the workspace, or upload one in an editor.')),
              data?.report&&createElement('details',null,createElement('summary',null,zh?'识别依据与输入要求':'Matching details and input requirements'),
                createElement('p',null,zh?'按列名与前 500 行识别；生成时校验完整数据。请核对分组、归一化与实验设计。':'Matching uses column names and up to 500 rows; rendering validates the full table. Check groups, normalization and experimental design.'),
                ...[...recommendations,...data.report.unavailable??[]].map(item=>createElement('p',{key:item.skill_id},(zh?item.label:item.label_en)+'：'+(zh?item.reason:item.reason_en),...(item.warnings||[]).map((warning,index)=>createElement('span',{key:index,className:'science-data-note'},' '+warning)))))),
            createElement('nav',{className:'science-help-gallery','aria-label':labels.families},...shinySkills.map(([id,enName,zhName],index)=>{
              const [count,enDescription,zhDescription]=shinyCards[index];
              const rec=recommendations.find(item=>item.skill_id===id);
              return createElement('button',{type:'button',className:'science-help-card'+(rec?' science-recommended':''),style:{order:rec?0:1},key:id,'data-plot-skill':id,onClick:()=>open(id,Boolean(rec))},
                createElement('span',{className:'science-help-cover'},createElement('img',{src:'/science/workspace/plot-covers/'+id+'.png',alt:'',loading:'lazy'})),
                createElement('span',{className:'science-help-caption'},
                  createElement('span',{className:'science-help-card-heading'},createElement('h3',null,language==='en'?enName:zhName),createElement(Arrow,{})),
                  createElement('p',null,language==='en'?enDescription:zhDescription),
                  createElement('span',{className:'science-help-tags'},rec&&createElement('span',{className:'science-recommendation-badge'},zh?'当前数据可用':'Matches your data'),createElement('span',null,count+' '+labels.templates),createElement('span',null,'Python / R')),
                  rec&&createElement('p',{className:'science-recommendation-reason'},zh?rec.reason:rec.reason_en),
                  createElement('span',{className:'science-help-index'},String(index+1).padStart(2,'0'))));
            }))));
    }
    function OpenShinyStudio({openShiny,scienceSessionId}) {
      const [language]=useLanguage(),state=useSyncExternalStore(shinyStudio.subscribe,shinyStudio.getSnapshot);
      const dialog=useRef(null),labels=shinyLabels[language];
      useEffect(()=>shinyStudio.start(scienceSessionId),[scienceSessionId]);
      useEffect(()=>{
        const el=dialog.current;if(!el)return;
        if(state.promptOpen&&!el.open){try{el.showModal();}catch{}}
        else if(!state.promptOpen&&el.open){try{el.close();}catch{}}
      },[state.promptOpen]);
      const hasRender=Boolean(state.render?.template_id);
      return createElement(Fragment,null,
        createElement('button',{
          type:'button',
          className:'science-shiny-header-btn',
          'data-ready':hasRender,
          title:hasRender?`${labels.buttonTitle} (${state.render.template_id})`:labels.buttonTitle,
          onClick:()=>{window.dispatchEvent(new Event('science-plot-data'));openShiny();},
          style:{font:'inherit',fontSize:12,color:'inherit',background:'transparent',border:'1px solid currentColor',borderRadius:2,padding:'4px 9px',cursor:'pointer',display:'inline-flex',alignItems:'center',gap:5,whiteSpace:'nowrap'},
        },
          hasRender&&createElement('span',{style:{width:6,height:6,borderRadius:'50%',background:'var(--science-accent,#55745d)',display:'inline-block'}}),
          labels.button),
        createElement('dialog',{
          ref:dialog,
          className:'science-shiny-modal',
          'aria-label':labels.modalTitle,
          onClose:()=>shinyStudio.dismiss(scienceSessionId),
        },
          state.promptOpen&&state.render&&createElement('div',{className:'science-shiny-modal-card'},
            createElement('h3',{className:'science-shiny-modal-title'},labels.modalTitle),
            createElement('p',{className:'science-shiny-modal-desc'},labels.modalDesc),
            createElement('div',{className:'science-shiny-modal-meta'},
              createElement('span',null,'Skill: '+(state.render.skill_id||'plot-volcano')),
              createElement('span',null,'Template: '+(state.render.template_id||'default'))),
            createElement('p',{className:'science-shiny-modal-hint'},labels.reopenHint),
            createElement('div',{className:'science-shiny-modal-actions'},
              createElement('button',{
                type:'button',
                className:'science-shiny-btn-secondary',
                onClick:()=>shinyStudio.dismiss(scienceSessionId),
              },labels.later),
              createElement('button',{
                type:'button',
                className:'science-shiny-btn-primary',
                autoFocus:true,
                onClick:async()=>{
                  await shinyStudio.open({skill:state.render.skill_id,templateId:state.render.template_id},scienceSessionId);
                  openShiny();
                },
              },labels.openNow)))));
    }
    function ComputeMonitorPane({scienceSessionId}) {
      return createElement('iframe',{title:'Science · 算力与流程',src:'/science/workspace/monitor?session='+encodeURIComponent(scienceSessionId),
        allowFullScreen:true,style:{display:'block',width:'100%',height:'100%',minHeight:0,border:0}});
    }
    function OpenComputeMonitor({scienceSessionId,openMonitor}) {
      const [active,setActive]=useState(false);
      useEffect(()=>{
        let stopped=false,timer=null,pending=false;const abort=new AbortController(),seen=new Set();
        const poll=async()=>{
          if(stopped||pending||document.visibilityState==='hidden')return;pending=true;clearTimeout(timer);
          try{
            const response=await fetch('/science/workspace/monitor-state?session='+encodeURIComponent(scienceSessionId),{credentials:'same-origin',signal:AbortSignal.any([abort.signal,AbortSignal.timeout(15000)])});
            if(!response.ok)return;const value=await response.json();if(stopped)return;
            setActive(value.active===true);
            const ids=Array.isArray(value.activityIds)?value.activityIds:[];
            if(ids.some(id=>!seen.has(id))){for(const id of ids)seen.add(id);openMonitor();}
          }catch{}finally{pending=false;if(!stopped)timer=setTimeout(poll,4000);}
        };
        const visible=()=>{clearTimeout(timer);if(document.visibilityState==='visible')poll();};
        document.addEventListener('visibilitychange',visible);poll();
        return()=>{stopped=true;abort.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visible);};
      },[scienceSessionId]);
      return createElement('button',{type:'button',onClick:openMonitor,title:'查看本地、远程算力与 nf-core 流程进度',
        style:{font:'inherit',fontSize:12,color:'inherit',background:'transparent',border:'1px solid currentColor',borderRadius:2,padding:'4px 9px',cursor:'pointer'}},
        active?'● 算力与流程':'算力与流程');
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
        style:{font:'inherit',fontSize:12,color:'inherit',background:'transparent',border:'1px solid currentColor',borderRadius:2,padding:'4px 9px',cursor:'pointer'}},'服务器');
    }
    return {
      inject:['slots','sidebarRight','sidebarRightTabs'],
      apply(ctx) {
        ctx.effect(()=>{
          const names=['--dsw-alias-bg-layer-1','--dsw-alias-label-primary','--dsw-alias-label-secondary','--dsw-alias-border-l3','--dsw-alias-interactive-bg-hover','--dsw-alias-bg-module-platform','--dsw-font-family'];
          const peers=new Map();
          const send=(source,origin)=>{const styles=getComputedStyle(document.body);source.postMessage({type:'science-guide-theme',dark:document.body.hasAttribute('data-ds-dark-theme'),values:Object.fromEntries(names.map(name=>[name,styles.getPropertyValue(name).trim()]))},origin);};
          const receive=event=>{
            if(event.data?.type!=='science-guide-theme-request')return;
            const frame=[...document.querySelectorAll('.science-shiny-pane iframe')].find(el=>el.contentWindow===event.source);
            if(!frame)return;
            const url=new URL(frame.src,location.href);
            if(!['127.0.0.1','localhost'].includes(url.hostname)||event.origin!==url.origin)return;
            peers.set(frame,event.origin);send(event.source,event.origin);
          };
          window.addEventListener('message',receive);
          const observer=new MutationObserver(()=>{for(const [frame,origin] of peers){if(frame.isConnected)send(frame.contentWindow,origin);else peers.delete(frame);}});
          observer.observe(document.body,{attributes:true,attributeFilter:['style','class','data-ds-dark-theme']});
          return()=>{observer.disconnect();window.removeEventListener('message',receive);peers.clear();};
        },'science-guide.theme');
        ctx.effect(()=>{updates.start();return()=>updates.close();},'science-updates.poll');
        ctx.effect(()=>()=>{for(const store of activityStores.values())store.close();activityStores.clear();},'science-activity.dispose');
        ctx.effect(()=>ctx.sidebarRightTabs.register({id:activityProvider,kind:activityKind,multiple:false,priority:'extension',
          title:()=>readLanguage()==='en'?'Science · Run activity':'Science · 运行过程'}),'science-activity.tab');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab',key:activityProvider,inject:sessionId=>({scienceSessionId:sessionId}),
        },ActivityView)),'science-activity.body');
        const activityInjection=sessionId=>({scienceSessionId:sessionId,openActivity:()=>ctx.sidebarRight.openTabIn(sessionId,activityKind)});
        ctx.effect(()=>ctx.slots.inject('conversation.session.header.actions',()=>ctx.slots.register({
          name:'conversation.session.header.actions',id:'science-activity-open',order:-4,inject:activityInjection,
        },OpenActivity)),'science-activity.header');
        ctx.effect(()=>ctx.slots.inject('conversation.input.dock',()=>ctx.slots.register({
          name:'conversation.input.dock',id:'science-activity-live',order:-2,inject:activityInjection,
        },ActivityDock)),'science-activity.live');
        ctx.effect(()=>ctx.slots.inject('conversation.chat.turnTail',()=>ctx.slots.register({
          name:'conversation.chat.turnTail',id:'science-activity-turn',order:5,inject:activityInjection,
        },ActivityTail)),'science-activity.turn');
        ctx.effect(()=>ctx.sidebarRightTabs.register({id:monitorProvider,kind:monitorKind,multiple:false,priority:'extension',
          title:()=> 'Science · 算力与流程',guide:[{id:'science-compute-monitor',order:24.8,title:()=> 'Science · 算力与流程',
            description:()=> '本地 / 远程 CPU、内存、磁盘与 nf-core 流程地铁图'}]}),'science-monitor.tab');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab',key:monitorProvider,inject:sessionId=>({scienceSessionId:sessionId}),
        },ComputeMonitorPane)),'science-monitor.body');
        ctx.effect(()=>ctx.slots.inject('conversation.session.header.actions',()=>ctx.slots.register({
          name:'conversation.session.header.actions',id:'science-compute-monitor-open',order:-2,
          inject:sessionId=>({scienceSessionId:sessionId,openMonitor:()=>ctx.sidebarRight.openTabIn(sessionId,monitorKind)}),
        },OpenComputeMonitor)),'science-monitor.header');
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
        ctx.effect(()=>ctx.sidebarRightTabs.register({id:shinyProvider,kind:shinyKind,multiple:false,priority:'extension',
          title:()=> shinyLabels[readLanguage()].tab,guide:[{id:'science-shiny-studio',order:24.5,title:()=> shinyLabels[readLanguage()].tab,
            description:()=> readLanguage()==='en'?'Figure recreation and interactive plotting controls':'美图复现与交互调参工作台'}]}),'science-shiny.tab');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab',key:shinyProvider,inject:sessionId=>({scienceSessionId:sessionId}),
        },ShinyStudioPane)),'science-shiny.body');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab.title',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab.title',key:shinyProvider,
        },ShinyTabTitle)),'science-shiny.title');
        ctx.effect(()=>ctx.slots.inject('conversation.session.header.actions',()=>ctx.slots.register({
          name:'conversation.session.header.actions',id:'science-shiny-studio-open',order:-3,
          inject:sessionId=>({scienceSessionId:sessionId,openShiny:()=>ctx.sidebarRight.openTabIn(sessionId,shinyKind)}),
        },OpenShinyStudio)),'science-shiny.header');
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
