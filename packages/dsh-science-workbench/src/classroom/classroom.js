(()=>{
  const boot=JSON.parse(document.getElementById('classroom-data').textContent),lesson=boot.lesson,lang=boot.language;
  let state=boot.state,busy=false,teacherBusy=false,feedback='',teacherStatus='',executionStatus='',draft='',courseStatus=null;
  const text=value=>typeof value==='object'&&value?.en?value[lang]:value;
  const labels={en:{eyebrow:'AI BIOINFORMATICS CLASSROOM',question:'Our research question',paper:'Paper & scientific context',summary:'Paper summary & core findings',learningFocus:'What we learn in this course',data:'Original data',raw:'Starting experimental material',design:'Experimental design',limits:'What this case cannot prove',start:'Start lesson',resume:'Your learning progress is saved in this conversation.',intro:'Master foundational bioinformatics one concept at a time. Study the scientific rationale, walk through the concrete example, verify your understanding, then ask the AI tutor or run the analysis with real data.',what:'Research objective & scientific context',why:'Statistical & methodological rationale',look:'Key checkpoints & deliverables',quiz:'Comprehension check',tryAgain:'Re-evaluate the question, re-read the rationale, or ask your AI tutor for guidance.',back:'Previous step',next:'Next step',inspect:'Inspect data & environment',download:'Download selected raw data',run:'Run this step in the conversation',hands:'Execute with real data',limit:'Maximum raw-data download (GiB)',budget:'The inspection lists actual files and sizes. This limit applies to the selected reads; a large study may need a higher limit and more disk space.',accepted:'Task dispatched to the workspace conversation. An accepted request does not mean the download or analysis has completed. Inspect actual outputs in the conversation.',teacher:'Ask your AI tutor',teacherIntro:'Inquire about this analytical stage in your own words. The tutor explains foundational principles, statistical mechanics, and diagnostic criteria.',placeholder:'For example: Why is a paired design necessary here? How does Phred+33 calculate error probability?',ask:'Ask tutor',thinking:'The tutor is formulating a response…',you:'You',ai:'AI tutor',failed:'Request failed. Your saved curriculum progress remains intact; please retry.',startFirst:'Please start the lesson before submitting questions or running pipeline steps.',progress:'Reviewed curriculum milestones',wrong:'Not quite correct.',correct:'Correct.',status:'Classroom status',notRun:'Reading course explanations and completing quizzes tracks educational milestones; it does not mark computational analyses as finished.',busy:'Processing…',measurabilityTitle:'Mastery & Assessment Dashboard',reviewedCount:'Mastered pipeline stages',quizScore:'Assessments passed',overallProgress:'Curriculum progress',estTime:'Est. study time',difficulty:'Difficulty',statusPassed:'Assessment Passed ✓',statusPending:'Pending Quiz Assessment',intuition:'Core Biological & Statistical Intuition',intuitionDesc:'Biochemical and statistical reality before equations and scripts:',diagnosticCorrect:'Correct! Mechanistic rationale:',diagnosticWrong:'Not quite accurate. Conceptual diagnosis:',checkpointsTitle:'📋 Step Mastery Competency Checklist',jumpPending:'🎯 Jump to Next Pending Step',exportReport:'📋 Copy Study Report for PI',reportCopied:'✓ Study report copied to clipboard!',methodMounted:'✓ Active in current analysis pipeline',envLaptop:'💻 Laptop Friendly (<=8GB)',envPC:'⚡ Standard Workstation (16GB)',envServer:'🖥️ High-Memory Server / Cluster (>=32GB)',dynamicTokens:'Dynamic scientific parameters:',stopCriteriaHeading:'🛑 Mandatory Analysis Halt & Re-experimentation Criteria:',troubleshootHeading:'🚨 Quality Redlines & Troubleshooting',tagSymptom:'Symptom',tagFix:'Underlying Mechanism & Fix'},
    zh:{eyebrow:'AI 生物信息学课堂',question:'本课的核心科学问题',paper:'论文与研究背景',summary:'论文摘要与核心内容',learningFocus:'本课学习重点与内容',data:'原始数据',raw:'起始实验材料',design:'实验设计架构',limits:'本案例的推断边界与局限',start:'开始上课',resume:'学习进度会实时保存在当前对话中。',intro:'从底层原理学透生物信息学。先研读科学假说与设计原理，跟随实例解析推演数据流向，做一道理解小测，再向 AI 导师提问或在科研工作区运行真实数据。',what:'核心任务与科学问题',why:'统计学原理与设计动机',look:'关键检查点与产物核对',quiz:'理解度小测',tryAgain:'再想一想，建议重读原理部分或向 AI 导师提问。',back:'上一步',next:'下一步',inspect:'检查数据与运行环境',download:'下载选定原始数据',run:'在工作区运行此步骤',hands:'真实数据练习与工作区执行',limit:'原始数据下载上限（GiB）',budget:'检查步骤会列出实际文件与字节大小。此上限针对选定读段；较大规模数据集请准备充足磁盘空间。',accepted:'任务已发送到对话。收到请求不代表下载或分析已完成，请在对话中核对实际产物与日志。',teacher:'问问 AI 导师',teacherIntro:'用你自己的学术语言提问。导师会从底层数学模型、生物学机理与质控原理为你深度拆解。',placeholder:'例如：为什么要用配对设计？DESeq2 是如何估计离散度的？',ask:'向导师提问',thinking:'导师正在深入分析……',you:'你',ai:'AI 导师',failed:'请求未成功，已保存的学习进度不受影响，请重试。',startFirst:'请先点击“开始上课”，即可提问或运行分析环节。',progress:'已掌握的分析环节',wrong:'还不完全准确。',correct:'回答正确！',status:'课堂运行状态',notRun:'阅读课程和完成小测记录的是知识掌握进度，不会把实际生信分析标记为已完成。',busy:'正在处理……',measurabilityTitle:'学习与掌握测度看板',reviewedCount:'已掌握分析环节',quizScore:'理论考核达标',overallProgress:'全课程研读进度',estTime:'建议研读时长',difficulty:'知识难度评级',statusPassed:'考核达标已掌握 ✓',statusPending:'待完成理解度小测',intuition:'💡 核心生化与统计直觉',intuitionDesc:'进入严谨数学模型与代码前的生化机理白话图景：',diagnosticCorrect:'回答正确！机制剖析与核心要点：',diagnosticWrong:'还不完全准确。诊断式解析：',checkpointsTitle:'📋 核心知识掌握自检清单',jumpPending:'🎯 跳转至待达标步骤',exportReport:'📋 复制学习测度汇报 (PI周报)',reportCopied:'✓ 学习测度汇报已成功复制到剪贴板，可直接发送导师！',methodMounted:'✓ 当前分析流水线已挂载该算法',envLaptop:'💻 个人轻薄本即可运行 (<=8GB)',envPC:'⚡ 需标配电脑或工作站 (16GB)',envServer:'🖥️ 需大内存服务器或集群算力 (>=32GB)',dynamicTokens:'动态绑定的科研参数：',stopCriteriaHeading:'🛑 必须立即终止分析并返工重测的红线情形：',troubleshootHeading:'🚨 质量红线判定与底层机制排查',tagSymptom:'异常现象',tagFix:'底层机制剖析与修复对策'}}[lang];
  const root=document.getElementById('classroom');
  const more={en:{position:'Workflow stage: inputs & outputs',inputs:'Input',outputs:'Output',background:'Foundational concepts & terminology',principle:'Underlying principles & algorithms',paper:'Worked example & step-by-step demonstration',paperHint:'Step-by-step walkthrough of the data transformation:',solution:'Detailed walkthrough & resolution',methods:'Method selection & resource trade-offs',recommended:'Recommended',chosen:'Chosen',choose:'Select this method',pros:'Strengths',cons:'Limitations',suitable:'Recommended when',unsuitable:'Not recommended when',resources:'Computational resources',laptop:'Feasible on a personal laptop',notLaptop:'Requires high-memory server or remote compute',nfcore:'nf-core pipeline module',branchNote:'This step follows the upstream method selected in',prompt:'Prompt 示例',promptIntro:'Reference prompt for interacting with the AI research assistant. Placeholders {…} are dynamically populated from your verified parameters.',fill:'填入对话框',copy:'复制 Prompt',send:'在工作区运行此步骤',reset:'恢复默认 Prompt',filled:'已填入对话框，并已同步复制到剪贴板（如未自动显示可直接按 ⌘V / Ctrl+V 粘贴）。',fillFallback:'Prompt 已复制到剪贴板，请直接在对话框中按 ⌘V / Ctrl+V 粘贴。',copied:'Prompt 已成功复制到剪贴板。',copyFailed:'复制失败，请手动选中文本复制。',promptEmpty:'提示词不能为空。',commands:'Underlying command-line execution',interpret:'结果的解读',good:'预期理想表现（好的结果）',borderline:'临界可疑特征（需警惕）',bad:'异常与失败信号（不好的结果）',stop:'质量底线与终止判定',errors:'异常排查与底层机制剖析',reference:'Maintainer benchmark reference run',referenceNotRun:'No maintainer reference run has been recorded yet (NOT_RUN). Compare your outputs against the good/borderline/bad diagnostic criteria above.',referenceInvalid:'The reference execution record is invalid and cannot be displayed.',nfcoreMap:'Mapping from classroom steps to production nf-core pipeline',step:'Classroom step',module:'Pipeline module',param:'CLI parameter',output:'Standard output artifact',settings:'Compute backend & data scope',compute:'Compute engine',local:'Local machine (default)',remote:'Configured remote server',scope:'Data scope',subset:'Teaching balanced subset',full:'Full archive dataset',remoteNote:'Remote execution requires a registered backend and approved compute grant; the assistant will verify and stop if missing.'},
    zh:{position:'分析阶段与数据流向',inputs:'输入数据',outputs:'预期产物',background:'基础概念与专业术语解析',principle:'底层原理与算法模型',paper:'推演示例与实例解析',paperHint:'以下通过具体数据实例展示分析推演过程：',solution:'详细推演解析',methods:'方法对比与资源权衡',recommended:'官方推荐',chosen:'当前选择',choose:'选用此方法',pros:'方法优势',cons:'局限性',suitable:'适用场景',unsuitable:'不适用场景',resources:'所需计算资源',laptop:'普通个人电脑可运行',notLaptop:'需要大内存服务器或集群算力',nfcore:'对应 nf-core 模块',branchNote:'此步骤沿用你在上游环节选择的方法：',prompt:'Prompt 示例',promptIntro:'与科研助手交互的参考 Prompt 示例；{占位符} 会自动替换为你核实后的实际参数。',fill:'填入对话框',copy:'复制 Prompt',send:'在工作区运行此步骤',reset:'恢复默认 Prompt',filled:'已填入对话框，并已同步复制到剪贴板（如未自动显示可直接按 ⌘V / Ctrl+V 粘贴）。',fillFallback:'Prompt 已复制到剪贴板，请直接在对话框中按 ⌘V / Ctrl+V 粘贴。',copied:'Prompt 已成功复制到剪贴板。',copyFailed:'复制失败，请手动选中文本复制。',promptEmpty:'提示词不能为空。',commands:'后台执行的主要命令示例',interpret:'结果的解读',good:'预期理想表现（好的结果）',borderline:'临界可疑特征（需警惕）',bad:'异常与失败信号（不好的结果）',stop:'质量底线与终止判定',errors:'异常排查与底层机制剖析',reference:'维护者基准参考运行结果',referenceNotRun:'维护者尚未录入参考运行记录（NOT_RUN）。请先对照上方“预期理想 / 临界特征 / 异常信号”标准核查结果。',referenceInvalid:'参考记录格式不合规，未予显示。',nfcoreMap:'课堂分步学习与工业级 nf-core 流水线对照',step:'课堂步骤',module:'对应模块',param:'关键参数',output:'标准产物',settings:'计算环境与数据规模',compute:'算力位置',local:'本机环境（默认）',remote:'已配置的远程服务器',scope:'数据规模',subset:'教学精选子集（推荐）',full:'完整原始数据',remoteNote:'使用远程算力需要注册的计算后端与审批授权；缺少环境时助手会提前拦截说明。'}}[lang];
  const section=(heading,...children)=>node('section',{class:'pipeline-section'},node('h3',{},heading),...children);
  function pipelinePanels(step,stepIndex){
    if(!step.position)return [];
    const panels=[];
    panels.push(section(more.position,node('p',{},node('strong',{},more.inputs+'：'),text(step.position.inputs)),node('p',{},node('strong',{},more.outputs+'：'),text(step.position.outputs))));
    panels.push(node('details',{class:'pipeline-section',open:''},node('summary',{},more.background),node('dl',{class:'terms'},...step.background.flatMap(item=>[node('dt',{},text(item.term)),node('dd',{},text(item.definition))]))));
    panels.push(section(more.principle,node('p',{},text(step.principle))));
    panels.push(node('details',{class:'pipeline-section paper-exercise',open:''},node('summary',{},more.paper),node('p',{class:'muted'},more.paperHint),node('p',{class:'pre'},text(step.paper.task)),node('details',{open:''},node('summary',{},more.solution),node('p',{class:'pre'},text(step.paper.solution)))));
    const chosen=currentMethod(stepIndex);
    if(step.methods){
      panels.push(section(more.methods,node('div',{class:'methods'},...step.methods.map(item=>{
        const envBadge=item.resources.ramGB<=8?labels.envLaptop:(item.resources.ramGB<=16?labels.envPC:labels.envServer);
        return node('article',{class:'method'+(chosen?.id===item.id?' chosen':'')},
          node('header',{},node('strong',{},item.name),item.recommended?node('span',{class:'badge'},more.recommended):null,chosen?.id===item.id?node('span',{class:'badge chosen'},more.chosen):null),
          node('p',{},text(item.principle)),
          node('dl',{class:'method-facts'},...[[more.pros,item.pros],[more.cons,item.cons],[more.suitable,item.suitable],[more.unsuitable,item.unsuitable]].flatMap(([k,v])=>[node('dt',{},k),node('dd',{},text(v))]),
            node('dt',{},more.resources),node('dd',{},`RAM ≈ ${item.resources.ramGB} GB · disk ≈ ${item.resources.diskGB} GB · `+envBadge),
            item.nfcore?node('dt',{},more.nfcore):null,item.nfcore?node('dd',{},node('code',{},item.nfcore)):null),
          chosen?.id===item.id?node('div',{class:'method-mounted-pill'},labels.methodMounted):null,
          button(more.choose,()=>update('choose',{stepId:step.id,methodId:item.id}),{disabled:busy||chosen?.id===item.id}));
      }))));
    }else if(step.branchFrom&&chosen){const source=sourceStep(stepIndex);panels.push(node('p',{class:'notice'},more.branchNote+' '+text(source.title)+' → '+chosen.name));}
    const draftValue=promptText();
    const area=node('textarea',{id:'step-prompt','aria-label':more.prompt,maxlength:'6000',oninput:event=>{promptDrafts[promptKey()]=event.target.value;}});area.value=draftValue;
    const tokens=[...draftValue.matchAll(/\{([A-Za-z0-9_-]+)\}/g)].map(m=>m[1]);
    const tokenBar=tokens.length?node('div',{class:'prompt-tokens-bar'},node('span',{class:'muted'},labels.dynamicTokens),...[...new Set(tokens)].map(t=>node('span',{class:'token-pill'},'{'+t+'}'))):null;
    panels.push(section(more.prompt,node('p',{class:'muted'},more.promptIntro),tokenBar,area,node('div',{class:'actions'},button(more.fill,fillComposer,{class:'primary',disabled:busy}),button(more.copy,copyPrompt,{disabled:busy}),button(more.reset,()=>{delete promptDrafts[promptKey()];render();},{disabled:busy})),node('p',{class:'status',role:'status'},promptStatus)));
    const commands=(step.commands??[]).filter(item=>!item.method||item.method===chosen?.id);
    if(commands.length)panels.push(node('details',{class:'pipeline-section'},node('summary',{},more.commands),...commands.map(item=>node('div',{class:'command'},node('pre',{},node('code',{},item.cmd)),node('p',{},text(item.explain))))));
    const gradeBadges={good:lang==='zh'?'✓ [质量达标 · PASS]':'✓ [PASS · Quality Met]',borderline:lang==='zh'?'⚠️ [临界预警 · WARNING]':'⚠️ [WARNING · Borderline]',bad:lang==='zh'?'🚨 [质量红线 · CRITICAL FAIL]':'🚨 [CRITICAL FAIL · Redline]'};
    panels.push(section(more.interpret,node('div',{class:'interpretation'},...[['good',more.good],['borderline',more.borderline],['bad',more.bad]].map(([key,label])=>node('div',{class:'grade '+key},node('strong',{},gradeBadges[key]+' '+label),node('p',{},text(step.interpretation[key])))))));
    if(step.stopIf?.length||step.errors?.length){
      panels.push(node('details',{class:'pipeline-section redline-section',open:''},
        node('summary',{},labels.troubleshootHeading),
        step.stopIf?.length?node('div',{class:'stop-criteria-box'},node('h4',{},labels.stopCriteriaHeading),node('ul',{},...step.stopIf.map(item=>node('li',{},text(item))))):null,
        step.errors?.length?node('div',{class:'error-cards-grid'},...step.errors.map(item=>node('article',{class:'error-card'},
          node('div',{class:'error-symptom'},node('span',{class:'tag-symptom'},labels.tagSymptom),node('strong',{},text(item.symptom))),
          node('div',{class:'error-fix'},node('span',{class:'tag-fix'},labels.tagFix),node('p',{},text(item.fix)))
        ))):null
      ));
    }
    const reference=lesson.reference??{status:'NOT_RUN'};const entry=reference.status==='RECORDED'?reference.steps?.[step.id]?.[chosen?.id??'default']??Object.values(reference.steps?.[step.id]??{})[0]:null;
    panels.push(section(more.reference,entry?node('div',{},node('p',{},text(entry.summary)),node('p',{class:'notice'},`${reference.pipeline?.name??''} ${reference.pipeline?.release??''} · ${reference.computeTarget} · ${reference.dataScope} · ${reference.runAt}`),...(entry.files??[]).map(file=>node('p',{class:'receipt'},file.path+' · sha256 '+file.sha256.slice(0,12)))):node('p',{class:'muted'},reference.status==='INVALID'?more.referenceInvalid:more.referenceNotRun)));
    if(step.nfcoreMap)panels.push(section(more.nfcoreMap+(lesson.nfcore?' · '+lesson.nfcore:''),node('div',{class:'table-wrap'},node('table',{},node('thead',{},node('tr',{},...[more.step,more.module,more.param,more.output].map(h=>node('th',{},h)))),node('tbody',{},...step.nfcoreMap.map(row=>node('tr',{},node('td',{},text(row.step)),node('td',{},node('code',{},row.module)),node('td',{},node('code',{},row.param)),node('td',{},node('code',{},row.output)))))))));
    return panels;
  }
  function settingsBar(course){
    const radio=(name,value,label,current,key)=>node('label',{class:'choice'},node('input',{type:'radio',name,value,...(current===value?{checked:''}:{}),disabled:busy,onchange:()=>update('settings',{[key]:value})}),label);
    return node('section',{class:'settings',role:'group','aria-label':more.settings},node('h3',{},more.settings),
      node('div',{class:'settings-row'},node('span',{},more.compute),radio('compute','local',more.local,course.compute??'local','compute'),radio('compute','remote',more.remote,course.compute??'local','compute')),
      node('div',{class:'settings-row'},node('span',{},more.scope),radio('scope','subset',more.subset,course.dataScope??'subset','dataScope'),radio('scope','full',more.full,course.dataScope??'subset','dataScope')),
      (course.compute==='remote')?node('p',{class:'notice'},more.remoteNote):null);
  }
  const notices={en:{starting:'Initializing lesson environment…',started:'Lesson started. Begin with the foundational rationale below, walk through the worked example, then test your understanding or ask your AI tutor.',expired:'This classroom session has expired. Refresh the classroom to reconnect; your saved progress will remain.',refresh:'Refresh classroom',timeout:'The request timed out. Please retry; your saved progress is retained.',connection:'Cannot reach DSH service. Check connection and retry.',invalid:'DSH returned an unexpected response. Refresh the classroom and retry.'},zh:{starting:'正在初始化课程学习环境……',started:'课程已开始。请从下方的设计原理与科学问题开始研读，跟随实例解析推演数据变化，再回答小测或向导师提问。',expired:'课程页面已过期。请刷新课堂后重试，已保存的学习进度完全保留。',refresh:'刷新课堂',timeout:'请求等待超时。可以重试，已保存的进度完全保留。',connection:'无法连接到 DSH 服务。请检查网络与服务连接后重试。',invalid:'DSH 返回了无法识别的响应。请刷新课堂后重试。'}}[lang];
  function failure(error){
    const code=String(error.message);
    if(/CSRF|HTTP_401/.test(code))return {kind:'error',message:notices.expired,refresh:true};
    if(error.name==='TimeoutError'||error.name==='AbortError')return {kind:'error',message:notices.timeout};
    if(error instanceof TypeError)return {kind:'error',message:notices.connection};
    if(code==='CLASSROOM_RESPONSE_INVALID')return {kind:'error',message:notices.invalid,refresh:true};
    return {kind:'error',message:labels.failed+' ('+code+')'};
  }
  const node=(tag,attributes={},...children)=>{const element=document.createElement(tag);for(const [key,value]of Object.entries(attributes)){if(key.startsWith('on'))element.addEventListener(key.slice(2),value);else if(key==='class')element.className=value;else if(key==='disabled')element.disabled=!!value;else element.setAttribute(key,value);}for(const child of children.flat()){if(child!==null&&child!==undefined)element.append(child instanceof Node?child:document.createTextNode(String(child)));}return element;};
  const button=(label,handler,attributes={})=>node('button',{type:'button',onclick:handler,...attributes},label);
  async function api(action,args={}){
    const response=await fetch('/science/workspace/classroom-api?session='+encodeURIComponent(boot.session),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,lessonId:lesson.id,language:lang,csrf:boot.csrf,...args}),signal:AbortSignal.timeout(['teach','execute'].includes(action)?100000:15000)});
    if(response.status===401)throw Error('HTTP_401');
    let result;try{result=await response.json();}catch{throw Error('CLASSROOM_RESPONSE_INVALID');}
    if(!response.ok)throw Error(result.error??'HTTP_'+response.status);return result;
  }
  async function update(action,args={}){
    if(busy)return;busy=true;courseStatus={message:action==='start'?notices.starting:labels.busy};render();let succeeded=false;
    try{
      const result=await api(action,args);
      if(!result?.course||!Array.isArray(result.turns)||!Array.isArray(result.executions))throw Error('CLASSROOM_RESPONSE_INVALID');
      state=result;succeeded=true;courseStatus=action==='start'?{message:notices.started}:null;
      feedback=result.correct===undefined?'':(result.correct?`${labels.diagnosticCorrect} ${text(result.feedback)} (${lang==='zh'?'已掌握并记录入学习测度看板 ✓':'Mastery verified and recorded in your dashboard ✓'})`:`${labels.diagnosticWrong} ${result.feedback?text(result.feedback)+' —— ':''}${labels.tryAgain}`);
    }catch(error){courseStatus=failure(error);}
    finally{busy=false;render();if(succeeded&&['start','navigate'].includes(action)){const heading=root.querySelector('.lesson-step h2');heading?.focus({preventScroll:true});heading?.scrollIntoView({block:'center'});}else if(!succeeded){const alert=root.querySelector('[role="alert"]');alert?.focus({preventScroll:true});alert?.scrollIntoView({block:'nearest'});}}
  }
  async function execute(operation){if(busy)return;const maxDownloadGiB=Number(document.getElementById('download-limit')?.value??10);const prompt=promptText();if(!prompt.trim()){executionStatus=more.promptEmpty;render();return;}busy=true;executionStatus=labels.busy;render();try{const result=await api('execute',{operation,maxDownloadGiB,prompt,requestId:crypto.randomUUID()});state.executions=[...state.executions,result.execution];executionStatus=labels.accepted;}catch(error){executionStatus=labels.failed+' ('+error.message+')';}finally{busy=false;render();}}
  // Pipeline curriculum helpers: method choice, visible prompt, composer fill.
  const promptDrafts={};let promptStatus='';
  function sourceStep(index){const step=lesson.steps[index];return step?.branchFrom?lesson.steps.find(item=>item.id===step.branchFrom):step;}
  function currentMethod(index=state.course?.step??0){const source=sourceStep(index);if(!source?.methods)return null;const id=state.course?.choices?.[source.id];return source.methods.find(item=>item.id===id)??source.methods.find(item=>item.recommended)??source.methods[0];}
  function promptKey(){const index=state.course?.step??0;return index+':'+(currentMethod(index)?.id??'default');}
  function defaultPrompt(){const index=state.course?.step??0,step=lesson.steps[index],method=currentMethod(index);const value=(method&&step.prompts?.[method.id])??step.prompts?.default;return value?text(value):'';}
  function promptText(){const key=promptKey();return promptDrafts[key]??defaultPrompt();}
  async function copyPrompt(){try{await navigator.clipboard.writeText(promptText());promptStatus=more.copied;}catch{promptStatus=more.copyFailed;}render();}
  // Reliably place prompt into conversation composer or copy with clipboard fallback
  async function fillComposer(){
    const value=promptText();let filled=false;
    try{await navigator.clipboard.writeText(value);}catch{}
    try{
      const doc=parent.document;
      const candidates=[...doc.querySelectorAll('[data-composer-input],textarea,[contenteditable="true"][role="textbox"],[contenteditable="true"]')].filter(element=>{
        if(!element||element.offsetParent===null)return false;
        if(element.closest('.science-help,.science-help-classroom,iframe'))return false;
        return true;
      });
      const target=doc.querySelector('[data-composer-input]')||candidates[0]||candidates.pop();
      if(target){
        target.focus();
        if(target.getAttribute('contenteditable')==='true'||target.contentEditable==='true'||target.tagName!=='TEXTAREA'){
          const sel=parent.window.getSelection(),range=parent.document.createRange();
          range.selectNodeContents(target);sel.removeAllRanges();sel.addRange(range);
          try{filled=doc.execCommand('insertText',false,value);}catch{}
          if(!filled){
            target.textContent=value;
            target.dispatchEvent(new parent.Event('input',{bubbles:true,composed:true}));
            filled=true;
          }
        }else if('value' in target){
          const setter=Object.getOwnPropertyDescriptor(target.constructor.prototype,'value')?.set||Object.getOwnPropertyDescriptor(parent.HTMLTextAreaElement.prototype,'value')?.set;
          if(setter)setter.call(target,value);else target.value=value;
          target.dispatchEvent(new parent.Event('input',{bubbles:true,composed:true}));
          target.dispatchEvent(new parent.Event('change',{bubbles:true,composed:true}));
          filled=true;
        }
      }
    }catch{}
    try{parent.postMessage({type:'science:fill-composer',text:value},'*');}catch{}
    promptStatus=filled?more.filled:more.fillFallback;
    render();
  }
  async function ask(event){event.preventDefault();if(teacherBusy||!draft.trim())return;const question=draft;teacherBusy=true;teacherStatus=labels.thinking;draft='';render();try{const result=await api('teach',{question,requestId:crypto.randomUUID()});state.turns=[...state.turns,result.turn];teacherStatus='';}catch(error){draft=question;teacherStatus=labels.failed+' ('+error.message+')';}finally{teacherBusy=false;render();document.getElementById('teacher-question')?.focus();}}
  function getStepMeta(step,stepIndex,totalSteps){
    let diffKey='intermediate',durationMinutes=15;
    if(stepIndex===0||stepIndex===1){diffKey='basic';durationMinutes=12;}
    else if(stepIndex===totalSteps-1){diffKey='capstone';durationMinutes=18;}
    else if(step.methods||/differen|bayes|peak|cluster|deconv|model|doublet/i.test(step.id)){diffKey='advanced';durationMinutes=22;}
    else{diffKey='intermediate';durationMinutes=16;}
    const diffLabels={basic:{en:'Fundamental',zh:'基础原理'},intermediate:{en:'Intermediate',zh:'进阶推演'},advanced:{en:'Advanced / Core',zh:'核心推断'},capstone:{en:'Capstone',zh:'综合实战'}};
    return {diffKey,difficulty:diffLabels[diffKey][lang],duration:lang==='zh'?`${durationMinutes-2}-${durationMinutes+3} 分钟`:`${durationMinutes-2}-${durationMinutes+3} min`};
  }
  function getStepIntuition(step,stepIndex){
    if(step.intuition)return text(step.intuition);
    const id=step.id;
    const map={
      'design':{zh:'生物学重复（Biological replicate）衡量的是“同一种生理状态在不同独立个体间的自然波动”，而技术重复（Technical replicate）衡量的只是仪器和移液误差。在差异表达检验中，必须依赖生物学重复估计总体方差；配对设计（如肿瘤 vs 癌旁）将患者个体基线作为自身对照（blocking factor），能够大幅消除人际固有方差，用较少样本实现高统计功效。',en:'Biological replicates capture natural phenotypic variation across distinct individuals, whereas technical replicates only capture machine noise. Paired designs (e.g. matched tumor/normal) use the individual as their own control, canceling out huge baseline interpersonal variance and dramatically increasing statistical power.'},
      'md5':{zh:'高通量测序数据文件动辄数十吉字节（GB），网络传输过程中的偶发丢包或磁盘坏道会导致 FASTQ 文件发生静默损坏（Silent corruption）。MD5 校验利用密码学哈希函数生成固定 128 位指纹，只要原始文件有一个碱基错漏，校验码就会彻底改变。这是生信流水线绝不可跳过的严密底线。',en:'High-throughput sequencing datasets span tens of gigabytes. Packet loss or disk sector corruption causes silent truncation. Cryptographic MD5 checksums verify bit-exact fidelity before expensive compute begins.'},
      'fastq-qc':{zh:'Illumina 测序本质是边合成边测序（SBS），荧光分子淬灭与聚合酶脱落会导致读长 3\' 端的测序质量天然下降。而在 RNA-seq 中，头部 10-12 bp 碱基比例不均等并非接头污染，而是反转录建库时六聚体随机引物热力学退火偏好导致的预期生理现象。',en:'Sequencing-by-synthesis experiences fluorophore phasing lag and signal degradation toward 3\' ends. The skewed base composition in the first 10-12 bp of RNA-seq is caused by random hexamer priming bias during cDNA synthesis, not adapter contamination.'},
      'trimming':{zh:'当测序文库的 cDNA 插片段短于读长时，测序仪会一直合成并读入人工合成的 3\' 接头序列；如果不修剪接头和低质量碱基，比对软件会误判为大量错配或假外显子剪接。但修剪必须克制，过度修剪将导致读段过短，急剧增加全基因组多重假比对（Multi-mapping）的几率。',en:'When insert fragments are shorter than the read length, the instrument reads into the synthetic 3\' adapter. Trimming removes adapters and terminal errors, but over-trimming shortens reads excessively, causing ambiguous multi-mapping.'},
      'align-quant':{zh:'真核生物成熟 mRNA 经过内含子剪接，比对至基因组时必须识别跨越数千至数万碱基的外显子接合区（Spliced Alignment）。而基于转录本组的拟比对（如 Salmon）通过 k-mer 哈希表跳过复杂的动态规划比对，直接用 EM 期望最大化算法将多同工型重叠 read 概率性分配给相应转录本，实现秒级高精度定量。',en:'Eukaryotic mRNAs undergo splicing; alignment to reference genomes requires split-read spliced alignment across junctions. Transcriptome pseudoaligners (Salmon/Kallisto) bypass base-level dynamic programming with k-mer indexing and EM algorithms to assign multi-isoform reads in seconds.'},
      'count-matrix':{zh:'直接把不同转录本的 TPM 简单相加会带来致命错误：因为不同生理条件下不同转录本同工型的丰度比例会改变基因的“有效长度”。tximport 通过构建逐样本、逐基因的丰度偏置补偿矩阵（Offset matrix），将转录本定量无损降维至基因水平，保留了负二项分布广义线性模型所必需的离散计数基础。',en:'Summing transcript TPMs ignores sample-specific isoform shifts that alter a gene\'s effective length. tximport generates an abundance-weighted effective length offset matrix, preserving the integer-count basis required for negative binomial GLMs.'},
      'normalization':{zh:'在任何细胞中，高表达的少数基因（如核糖体 RNA、线粒体转录本）可能霸占文库 50% 以上的总测序深度。若简单使用总数归一化（RPM/CPM），高表达基因的剧烈波动会人为“挤压”其余正常表达基因，产生假阳性下调。DESeq2 的中位数比值法（Median of Ratios）基于“全基因组绝大多数基因表达未变”的稳健假说，规避了极端值扭曲。',en:'A handful of hyper-abundant housekeeping genes can consume >50% of sequencing reads. Total-count normalization (RPM/CPM) falsely inflates or deflates unperturbed genes. The median-of-ratios method anchors scaling to stable geometric ratios across non-outlier genes.'},
      'differential-expression':{zh:'生物学样本存在个体异质性，仅凭几个生物学重复，极小均值基因的经验样本方差往往严重失真。经验贝叶斯模型（Empirical Bayes）通过“向全基因组均值-离散度趋势线收缩”（Shrinkage），借用上万个基因的全局信息来稳健估计每个基因的方差，避免因抽样偶发方差极小而引发大量假阳性。',en:'Few biological replicates result in noisy sample variances. Empirical Bayes shrinks individual gene dispersions toward a global mean-dispersion trend, borrowing strength across all genes to prevent false discoveries driven by accidental variance under-estimation.'},
      'multiple-testing':{zh:'人类基因组有 20,000 个基因，若在 α = 0.05 显著性阈值下检验 20,000 次，即使全部基因均无生物学差异，随机抽样也会产生 20000 × 0.05 = 1000 个假阳性！Benjamini-Hochberg (BH) 算法动态控制错误发现率（FDR），保证最终筛选出的候选基因集中，假阳性期望比例严格不超过设定阈值（如 5%）。',en:'Testing 20,000 genes at α=0.05 yields ~1,000 accidental false positives under the null. The Benjamini-Hochberg procedure controls the False Discovery Rate (FDR), guaranteeing that expected false discoveries among significant genes do not exceed the chosen cutoff (e.g. 5%).'},
      'enrichment':{zh:'散落的一百多个差异基因难辨因果，但细胞内的分子调控是通过生化级联通路协同执行的。超几何检验（ORA）通过“抽球模型”回答：差异基因集合中某一通路成员的聚集程度，是否显著超越全基因组随机抽样的背景概率，从而将高维基因列表提炼为清晰的生物学机制假说。',en:'Disjoint gene lists are hard to interpret, but cellular responses act through concerted pathways. Over-Representation Analysis (ORA) uses the hypergeometric urn model to test whether pathway members appear in the DE list significantly more often than random chance.'},
      'empty-droplets':{zh:'微流控油包水液滴（GEM）中超过 90% 并未捕获完整细胞，但破裂死细胞释放的环境游离 RNA（Ambient RNA）仍会被微球反转录，产生低 UMI 读段背景。emptyDrops 算法通过构建游离背景 RNA 的多项式特征轮廓，精准找回表达量极低但显著偏离环境背景的真实微小细胞（如静息 T 细胞）。',en:'Over 90% of microfluidic droplets contain no cells, capturing only ambient free-floating RNA. emptyDrops models ambient RNA multinomial distributions to distinguish small real cells (like resting T cells) from empty background droplets.'},
      'cell-qc':{zh:'细胞膜破裂时，细胞质 mRNA 会迅速泄漏至胞外缓冲液，而双层膜的线粒体相对完好地滞留在残破胞体中，导致线粒体 UMI 比例异常飙升（>15%-20%）。因此，高线粒体读段绝非代表细胞代谢旺盛，而是不可逆的细胞溶解、破碎或凋亡坏死标志。',en:'Ruptured cell membranes allow cytoplasmic mRNA to leak out, while double-membraned mitochondria remain trapped inside cellular debris. High mitochondrial fraction (>15-20%) indicates damaged, lysed, or apoptotic cells rather than metabolic activation.'},
      'doublets':{zh:'当微流控通道中偶发两个细胞被包入同一个油滴时，它们的转录本会被打上同一个细胞条形码。人工双细胞（如 T 细胞 + B 细胞）在降维空间会伪装成虚假的“全新中间过渡态”。DoubletFinder 通过计算机模拟人工双细胞并构建最近邻近分类器，剔除由于物理包裹假象造成的假亚群。',en:'When two cells accidentally share a droplet, their transcriptomes share one barcode. Artificial doublets (e.g. T cell + B cell) masquerade as novel intermediate transition cell states. DoubletFinder simulates synthetic multiplets to detect and remove them.'},
      'spatial-domains':{zh:'空间转录组 spot 具有物理切片坐标。组织切片中的肿瘤巢与基质在物理空间上是天然连续的。BayesSpace 利用马尔可夫随机场（MRF）的 Potts 模型先验：物理相邻的 spot 更可能属于同一种微环境表型，借助邻域连续性克服单 spot 捕获效率低的问题，平滑计数噪声并精确刻画浸润前沿边界。',en:'Spatial spots possess physical tissue coordinates. Biological tissue structures are continuous. BayesSpace employs a spatial Potts prior in a Markov Random Field: adjacent spots likely share histological states, borrowing neighborhood spatial context to overcome dropout and resolve crisp microenvironment borders.'},
      'deconvolution':{zh:'10x Visium 每个 spot 直径 55 µm，其下方覆盖 1-10 个不同细胞。若把 spot 当作单个细胞分析，所得表达量只是各类异质性细胞的混合平均值。解卷积算法（RCTD/Cell2location）利用单细胞转录组作为纯细胞参考基准，通过严格统计似然分解每个 spot 中各类细胞的精确组成比例。',en:'Visium spots (55 µm) capture 1-10 cells, producing an averaged mixture. Spatial deconvolution algorithms (RCTD, Cell2location) leverage matched single-cell signatures to probabilistically resolve the constituent cell-type proportions within each spot.'},
      'peak-calling':{zh:'ATAC-seq 利用高活性 Tn5 转座酶切入开放染色质并在切口插入测序接头。转座酶二聚体结合 DNA 时会产生 9 bp 的交错切口，因此读段必须正链 +4 bp、负链 -5 bp 向内移动，才能将断裂点精确重叠在转座酶结合中心。MACS2 通过局部动态泊松分布（λlocal）筛选显著富集的染色质开放峰区。',en:'ATAC-seq uses Tn5 transposase to insert sequencing adapters into accessible chromatin. The Tn5 dimer creates a 9 bp staggered cut; shifting reads +4 bp on the forward strand and -5 bp on the reverse strand centers cuts on the exact transposition site. MACS2 models local Poisson background rates λlocal to call regulatory peaks.'},
      'volcano-ma':{zh:'火山图正交组合了两个维度的统计量：横轴代表生物学效应量（log2 Fold Change），纵轴代表统计显著性（-log10 p）。真正的关键候选靶点必须同时满足“效应量足够大”与“假阳性率受控”两个独立条件，绝不能仅凭 p 值极小就草率下结论。',en:'Volcano plots unite biological effect size (log2 Fold Change, x-axis) with statistical significance (-log10 p, y-axis). Authentic candidate biomarkers must simultaneously meet stringent biological effect thresholds and rigorous false discovery control.'},
      'observation-vs-interpretation':{zh:'科学报告最致命的错误是将“数据观测值”（如测序读段数或富集倍数）等同于“生物学因果机制”（如特定信号轴激活）。优秀的生信科研人员必须清晰界定“已观测事实”与“模型推论假说”，绝不在有限的实验设计边界之外做过度推断。',en:'Confounding empirical observation (read depth, fold change) with causal mechanistic conclusions (pathway activation) is the gravest hazard in scientific interpretation. Rigorous reports strictly delineate measured evidence from downstream speculative hypotheses.'}
    };
    for(const [k,v] of Object.entries(map)){if(id===k||id.includes(k))return text(v);}
    return lang==='zh'?'【生化与统计直觉】本环节的核心在于将物理/生化反应产生的分子读段转化为具有严格统计基准的度量矩阵。严禁脱离底层实验文库构建机制与抽样分布假说，而把生信输出当成黑盒数字处理。':'[Biological & Statistical Intuition] This stage transforms raw biochemical library measurements into rigorous statistical inference. Avoid treating bioinformatics outputs as a black-box; always evaluate the underlying molecular sampling distributions and experimental constraints.';
  }
  function intuitionBox(step,stepIndex){
    return node('div',{class:'intuition-callout'},
      node('div',{class:'intuition-header'},node('span',{},'💡'),node('strong',{},labels.intuition)),
      node('p',{class:'intuition-desc'},labels.intuitionDesc),
      node('p',{class:'intuition-body'},getStepIntuition(step,stepIndex)));
  }
  function stepCheckpoints(step){
    const items=[
      {tag:lang==='zh'?'核心任务':'Objective',text:text(step.explanation)},
      {tag:lang==='zh'?'统计原理':'Rationale',text:text(step.why)},
      {tag:lang==='zh'?'质控检查':'Inspection',text:text(step.inspect)}
    ];
    return node('details',{class:'mastery-checklist',open:''},
      node('summary',{},labels.checkpointsTitle),
      node('div',{class:'checklist-items'},...items.map(it=>node('div',{class:'checklist-item'},
        node('span',{class:'checklist-tag'},it.tag),
        node('p',{},it.text)))));
  }
  let reportStatus='';
  async function copyStudyReport(){
    const total=lesson.steps.length,reviewed=state.course?.reviewedSteps?.length??0,pct=Math.round((reviewed/total)*100);
    const quizResults=state.course?.quizResults??{},passedCount=Object.values(quizResults).filter(r=>r?.correct).length;
    const dateStr=new Date().toISOString().slice(0,10);
    let report=`# 🎓 生信科研研读与掌握测度汇报 (${dateStr})\n\n### 1. 研读课题与文献背景\n- **课程主题**：${text(lesson.title)}\n- **核心科学问题**：${text(lesson.question)}\n- **依托论文**：${lesson.study.title} (PMID: ${lesson.study.pmid})\n- **实验设计**：${text(lesson.study.design)}\n\n### 2. 量化学习测度进度\n- **研读掌握进度**：${reviewed} / ${total} 步骤 (${pct}%)\n- **理论小测达标**：${passedCount} / ${total} 测评通过\n- **当前计算配置**：后端=${state.course?.compute??'local'}，规模=${state.course?.dataScope??'subset'}\n\n### 3. 各分析环节掌握清单\n`;
    lesson.steps.forEach((s,i)=>{
      const passed=quizResults[s.id]?.correct||(state.course?.reviewedSteps??[]).includes(s.id);
      const mark=passed?'[x]':'[ ]';
      const chosen=state.course?.choices?.[s.id];
      report+=`- ${mark} 步骤 ${String(i+1).padStart(2,'0')}: ${text(s.title)}${chosen?` (选定算法: ${chosen})`:''}\n`;
    });
    report+=`\n*汇报自动生成自 AI 生物信息学课堂 (ds-science)*\n`;
    try{await navigator.clipboard.writeText(report);reportStatus=labels.reportCopied;}
    catch{reportStatus=lang==='zh'?'复制失败，请手动选中复制':'Copy failed, please retry';}
    render();
  }
  function measurabilityBar(course,step,stepIndex){
    const total=lesson.steps.length,reviewed=course?.reviewedSteps?.length??0,pct=Math.round((reviewed/total)*100);
    const quizResults=course?.quizResults??{},passedCount=Object.values(quizResults).filter(r=>r?.correct).length;
    const isPassed=quizResults[step.id]?.correct||(course?.reviewedSteps??[]).includes(step.id);
    const meta=getStepMeta(step,stepIndex,total);
    const nextPendingIndex=lesson.steps.findIndex(s=>!(quizResults[s.id]?.correct||(course?.reviewedSteps??[]).includes(s.id)));
    return node('section',{class:'measurability-card',role:'region','aria-label':labels.measurabilityTitle},
      node('div',{class:'measurability-header'},
        node('div',{class:'measurability-title-group'},node('span',{class:'measurability-badge'},'METRICS'),node('strong',{},labels.measurabilityTitle)),
        node('span',{class:'measurability-pct'},`${labels.overallProgress}：${pct}%`)),
      node('div',{class:'meter-bar',role:'progressbar','aria-valuenow':pct,'aria-valuemin':'0','aria-valuemax':'100'},node('div',{class:'meter-fill',style:`width:${pct}%`})),
      node('div',{class:'metric-chips'},
        node('span',{class:'metric-chip'},`📚 ${labels.reviewedCount}：${reviewed} / ${total} (${pct}%)`),
        node('span',{class:'metric-chip'},`🎯 ${labels.quizScore}：${passedCount} / ${total}`),
        node('span',{class:'metric-chip'},`⏱️ ${labels.estTime}：${meta.duration}`),
        node('span',{class:`metric-chip badge-${meta.diffKey}`},`🏷️ ${labels.difficulty}：${meta.difficulty}`),
        node('span',{class:`metric-chip status-${isPassed?'passed':'pending'}`},isPassed?labels.statusPassed:labels.statusPending)),
      node('div',{class:'measurability-actions'},
        (nextPendingIndex!==-1&&nextPendingIndex!==stepIndex)?button(labels.jumpPending,()=>{feedback='';reportStatus='';update('navigate',{step:nextPendingIndex});},{class:'jump-pending-btn',disabled:busy}):null,
        button(labels.exportReport,copyStudyReport,{class:'export-report-btn',disabled:busy}),
        reportStatus?node('span',{class:'report-status',role:'status'},reportStatus):null));
  }
  function render(){
    const course=state.course,stepIndex=course?.step??0,step=lesson.steps[stepIndex];
    root.setAttribute('aria-busy',String(busy));
    const status=courseStatus?node('div',{class:'course-status'+(courseStatus.kind==='error'?' error':''),role:courseStatus.kind==='error'?'alert':'status',tabindex:'-1'},node('p',{},courseStatus.message),courseStatus.refresh?button(notices.refresh,()=>location.reload()):null):null;
    const hero=node('header',{class:'hero'},node('div',{},node('span',{class:'eyebrow'},labels.eyebrow),node('h1',{},text(lesson.title)),node('p',{class:'muted'},lesson.study.author+' · '+lesson.study.assay+' ('+lesson.study.organism+')')),node('img',{src:'/science/workspace/help-covers/'+lesson.id+'.png',alt:''}));
    const paper=node('section',{class:'paper'},
      node('span',{class:'eyebrow'},labels.paper),
      node('h2',{class:'paper-title'},lesson.study.title),
      node('p',{class:'paper-meta muted'},lesson.study.author+' · '+lesson.study.assay+' ('+lesson.study.organism+')'),
      lesson.study.summary?node('div',{class:'paper-summary'},node('strong',{},labels.summary+'：'),text(lesson.study.summary)):null,
      lesson.study.learningFocus?node('div',{class:'paper-focus'},node('strong',{},labels.learningFocus+'：'),text(lesson.study.learningFocus)):null,
      node('div',{class:'paper-links'},node('a',{href:lesson.sourceURL,target:'_blank',rel:'noopener noreferrer'},'PubMed · '+lesson.study.pmid),node('a',{href:lesson.dataURL,target:'_blank',rel:'noopener noreferrer'},labels.data+' · '+(lesson.study.geo??lesson.study.sra))),
      node('details',{},node('summary',{},labels.design+' / '+labels.limits),node('p',{},text(lesson.study.design)),node('p',{class:'muted'},text(lesson.study.limits))));
    const initial=node('section',{class:'intro'},
      node('p',{},labels.intro),
      lesson.study.summary?node('div',{class:'paper-summary'},node('strong',{},labels.summary+'：'),text(lesson.study.summary)):null,
      lesson.study.learningFocus?node('div',{class:'paper-focus'},node('strong',{},labels.learningFocus+'：'),text(lesson.study.learningFocus)):null,
      node('h3',{},labels.raw),node('p',{},text(lesson.study.raw)),
      node('h3',{},labels.design),node('p',{},text(lesson.study.design)),
      node('h3',{},labels.limits),node('p',{class:'muted'},text(lesson.study.limits)),
      button(busy?notices.starting:labels.start,()=>update('start'),{class:'primary',disabled:busy,'aria-busy':String(busy)}),
      status,node('p',{class:'notice'},labels.resume));
    const progress=node('nav',{class:'progress','aria-label':labels.progress},...lesson.steps.map((item,index)=>button([node('span',{class:'step-number'},String(index+1).padStart(2,'0')+(course?.reviewedSteps.includes(item.id)?' ✓':'')),text(item.title)],()=>{feedback='';reportStatus='';update('navigate',{step:index});},{'aria-current':index===stepIndex?'step':'false',disabled:busy,'aria-label':text(item.title)})));
    const quiz=node('fieldset',{class:'quiz'},node('legend',{},labels.quiz),node('p',{},text(step.quiz.question)),node('div',{class:'quiz-options'},...step.quiz.options.map((option,index)=>button(text(option),()=>update('quiz',{answer:index}),{'aria-pressed':course?.quizResults?.[step.id]?.answer===index?'true':'false',disabled:busy}))),feedback?node('div',{class:'quiz-feedback '+(course?.quizResults?.[step.id]?.correct?'correct':'wrong'),role:'status'},feedback):null);
    const hands=node('section',{class:'hands-on'},node('h3',{},labels.hands),node('p',{class:'muted'},text(lesson.study.raw)));
    const dataStep=step.actions?.length?step.actions.includes('download'):(!step.position&&stepIndex===1);
    if(dataStep){hands.append(node('div',{class:'actions'},button(labels.inspect,()=>execute('inspect'),{disabled:busy})),node('label',{class:'download-limit',for:'download-limit'},labels.limit,node('input',{id:'download-limit',type:'number',min:'0.05',max:'200',step:'0.5',value:'10'})),node('p',{class:'notice'},labels.budget),button(labels.download,()=>execute('download'),{class:'primary',disabled:busy}));}
    else if(step.position||stepIndex>1)hands.append(button(step.position?more.send:labels.run,()=>execute('step'),{class:step.position?'primary':'',disabled:busy}));
    else hands.append(node('p',{class:'notice'},labels.intro));
    hands.append(node('p',{class:'status',role:'status'},executionStatus),...state.executions.slice(-3).map(item=>node('p',{class:'receipt'},lesson.steps[item.step]?.id+(item.method?' · '+item.method:'')+' · '+item.operation+(item.compute?' · '+item.compute:'')+' · '+(item.status==='ACCEPTED'?labels.accepted:item.status))));
    const lessonStep=node('section',{class:'lesson-step','aria-label':text(step.title)},node('span',{class:'eyebrow'},String(stepIndex+1).padStart(2,'0')+' / '+lesson.steps.length),node('h2',{tabindex:'-1'},text(step.title)),intuitionBox(step,stepIndex),stepCheckpoints(step),node('div',{class:'explanations'},...[[labels.what,step.explanation],[labels.why,step.why],[labels.look,step.inspect]].map(([heading,value])=>node('section',{},node('h3',{},heading),node('p',{},text(value))))),...pipelinePanels(step,stepIndex),hands,quiz,node('div',{class:'navigation'},button(labels.back,()=>{feedback='';promptStatus='';reportStatus='';update('navigate',{step:stepIndex-1});},{disabled:busy||stepIndex===0}),button(labels.next,()=>{feedback='';promptStatus='';reportStatus='';update('navigate',{step:stepIndex+1});},{disabled:busy||stepIndex===lesson.steps.length-1})));
    const messages=node('div',{class:'messages','aria-live':'polite'},...state.turns.flatMap(item=>[node('div',{class:'message user'},node('span',{class:'message-label'},labels.you),item.question),node('div',{class:'message'},node('span',{class:'message-label'},labels.ai),item.status==='COMPLETED'?item.answer:labels.failed)]));
    const input=node('textarea',{id:'teacher-question',placeholder:labels.placeholder,maxlength:'4000','aria-label':labels.teacher,oninput:event=>{draft=event.target.value;}});input.value=draft;
    const teacher=node('section',{class:'teacher','aria-label':labels.teacher},node('h2',{},labels.teacher),node('p',{class:'muted'},labels.teacherIntro),messages,node('form',{onsubmit:ask},input,node('div',{class:'teacher-actions'},node('p',{class:'status',role:'status'},teacherStatus),node('button',{type:'submit',class:'primary',disabled:teacherBusy},labels.ask))));
    root.replaceChildren(hero,node('p',{class:'question'},labels.question+' · '+text(lesson.question)),paper,...course?[measurabilityBar(course,step,stepIndex),progress,...status?[status]:[],...(lesson.curriculum==='pipeline-v2'?[settingsBar(course)]:[]),node('div',{class:'columns'},lessonStep,teacher),node('p',{class:'execution-note'},labels.notRun)]:[initial]);
  }
  try{const source=parent.document.body;const sync=()=>document.body.toggleAttribute('data-ds-dark-theme',source.hasAttribute('data-ds-dark-theme'));sync();new MutationObserver(sync).observe(source,{attributes:true,attributeFilter:['data-ds-dark-theme']});}catch{}
  render();
})();
