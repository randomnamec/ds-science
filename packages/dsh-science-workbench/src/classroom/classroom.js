(()=>{
  const boot=JSON.parse(document.getElementById('classroom-data').textContent),lesson=boot.lesson,lang=boot.language;
  let state=boot.state,busy=false,teacherBusy=false,feedback='',teacherStatus='',executionStatus='',draft='',courseStatus=null;
  const text=value=>typeof value==='object'&&value?.en?value[lang]:value;
  const labels={"en": {"question": "Learning goal", "paper": "Paper and data", "summary": "About the study", "learningFocus": "What you will learn", "data": "Source data", "raw": "Materials", "design": "Samples and analysis", "limits": "About this exercise", "start": "Start lesson", "resume": "Progress is saved in this conversation.", "intro": "Read the example, try the question, then ask for help or run the step.", "what": "What to do", "why": "Why this method", "look": "What to check", "quiz": "Check your understanding", "tryAgain": "Read the explanation or ask the tutor, then try again.", "back": "Previous step", "next": "Next step", "inspect": "Inspect data & environment", "download": "Download selected raw data", "run": "Run this step", "hands": "Practise with real data", "limit": "Download limit (GiB)", "budget": "Inspect lists complete source files and their sizes. This limit caps the download; selecting a teaching subset requires a separate sampling step.", "accepted": "Sent to the conversation. Check the outputs and logs there when the task finishes.", "teacher": "Ask your AI tutor", "teacherIntro": "Ask about this step, your chosen method or a result you are reading.", "placeholder": "Ask a question about this step.", "ask": "Ask tutor", "thinking": "Preparing an answer…", "you": "You", "ai": "AI tutor", "failed": "Request failed. Please retry.", "startFirst": "Start the lesson to ask questions or run a step.", "progress": "Course steps", "wrong": "Not quite.", "correct": "Correct.", "status": "Course status", "notRun": "Quiz progress and analysis results are recorded separately.", "busy": "Saving…", "measurabilityTitle": "Learning progress", "reviewedCount": "Steps reviewed", "quizScore": "Quizzes passed", "overallProgress": "Progress", "estTime": "Suggested time", "difficulty": "Difficulty", "statusPassed": "Quiz passed", "statusPending": "Quiz to do", "intuition": "An explanation", "intuitionDesc": "Read this before the commands:", "diagnosticCorrect": "Correct.", "diagnosticWrong": "Not quite.", "checkpointsTitle": "Step checklist", "jumpPending": "Next unfinished step", "exportReport": "Copy progress report", "reportCopied": "Progress report copied.", "methodMounted": "Selected for this step", "envLaptop": "About 8 GB RAM or less", "envPC": "About 16 GB RAM", "envServer": "32 GB RAM or more", "dynamicTokens": "Parameters to fill in:", "stopCriteriaHeading": "Fix these issues before continuing", "troubleshootHeading": "Troubleshooting", "tagSymptom": "Problem", "tagFix": "What to check"}, "zh": {"question": "学习目标", "paper": "论文与数据", "summary": "研究简介", "learningFocus": "本课学习重点与内容", "data": "数据来源", "raw": "准备材料", "design": "样本与分析安排", "limits": "练习说明", "start": "开始学习", "resume": "学习进度保存在当前对话中。", "intro": "阅读示例，完成练习题，再提问或运行当前步骤。", "what": "这一步做什么", "why": "为什么这样做", "look": "检查哪些结果", "quiz": "练习题", "tryAgain": "可以重读说明或向老师提问，再试一次。", "back": "上一步", "next": "下一步", "inspect": "检查数据与运行环境", "download": "下载选定原始数据", "run": "运行当前步骤", "hands": "动手练习", "limit": "下载上限（GiB）", "budget": "检查会列出完整源文件及其大小。此项限制下载总量；少量数据练习还需要单独进行抽样。", "accepted": "已发送到对话，任务完成后在对话中查看输出和日志。", "teacher": "问问 AI 老师", "teacherIntro": "可以询问当前步骤、所选方法，或正在查看的结果。", "placeholder": "输入与当前步骤有关的问题。", "ask": "向老师提问", "thinking": "正在准备回答……", "you": "你", "ai": "AI 老师", "failed": "请求未成功，请重试。", "startFirst": "开始学习后即可提问或运行步骤。", "progress": "课程步骤", "wrong": "还不完全准确。", "correct": "回答正确。", "status": "课程状态", "notRun": "练习题进度与实际分析结果分别记录。", "busy": "正在保存……", "measurabilityTitle": "学习进度", "reviewedCount": "已完成步骤", "quizScore": "答对题目", "overallProgress": "课程进度", "estTime": "建议用时", "difficulty": "难度", "statusPassed": "本题已通过", "statusPending": "本题待完成", "intuition": "先理解这一步", "intuitionDesc": "运行命令前先读一读：", "diagnosticCorrect": "回答正确。", "diagnosticWrong": "还不完全准确。", "checkpointsTitle": "本步检查清单", "jumpPending": "下一处未完成步骤", "exportReport": "复制学习记录", "reportCopied": "学习记录已复制。", "methodMounted": "本步已选择此方法", "envLaptop": "约 8 GB 或更少内存", "envPC": "约 16 GB 内存", "envServer": "32 GB 或更多内存", "dynamicTokens": "待填写参数：", "stopCriteriaHeading": "先处理这些问题再继续", "troubleshootHeading": "常见问题与处理", "tagSymptom": "问题", "tagFix": "检查方法"}}[lang];
  const root=document.getElementById('classroom');
  const more={"en": {"position": "Inputs and outputs", "inputs": "Input", "outputs": "Output", "background": "Terms used in this step", "principle": "How it works", "paper": "Worked example", "paperHint": "Work through this example:", "solution": "Show explanation", "methods": "Choose a method", "recommended": "Suggested starting point", "chosen": "Selected", "choose": "Use this method", "pros": "Strengths", "cons": "Limitations", "suitable": "Useful when", "unsuitable": "Less suitable when", "resources": "Estimated resources", "laptop": "Suitable for a laptop", "notLaptop": "Check memory and disk first", "nfcore": "nf-core module", "branchNote": "Using the method selected in", "prompt": "Example prompt", "promptIntro": "Edit the request before sending it. Fill in remaining {parameters} using your files.", "fill": "Fill conversation", "copy": "Copy prompt", "send": "Run this step", "reset": "Reset prompt", "filled": "Filled in the conversation and copied.", "fillFallback": "Prompt copied. Paste it in the conversation.", "copied": "Prompt copied.", "copyFailed": "Copy failed. Select the text and copy it manually.", "promptEmpty": "Enter a prompt first.", "commands": "Command examples", "interpret": "Read the results", "good": "Expected pattern", "borderline": "Check more closely", "bad": "Needs attention", "stop": "Before continuing", "errors": "Troubleshooting", "reference": "Reference run", "referenceNotRun": "No reference run is recorded. Use the checks above to read your own outputs.", "referenceInvalid": "The reference record could not be displayed.", "nfcoreMap": "nf-core workflow reference", "step": "Lesson step", "module": "Module", "param": "Parameter", "output": "Output", "settings": "Practice settings", "compute": "Run on", "local": "This computer", "remote": "Configured server", "scope": "Use", "subset": "Small practice dataset", "full": "Complete selected dataset", "remoteNote": "Choose a registered server with an approved project grant.", "changeSettings": "Change practice settings", "settingsHint": "These choices guide tutor answers and later run requests. Course steps and your method selection stay the same."}, "zh": {"position": "输入与输出", "inputs": "输入", "outputs": "输出", "background": "本步用到的概念", "principle": "方法原理", "paper": "实例练习", "paperHint": "跟着这个例子做一遍：", "solution": "查看解析", "methods": "选择分析方法", "recommended": "建议起点", "chosen": "已选择", "choose": "使用此方法", "pros": "优点", "cons": "局限", "suitable": "适用情况", "unsuitable": "不适用情况", "resources": "预计资源", "laptop": "适合个人电脑", "notLaptop": "先检查内存与磁盘", "nfcore": "nf-core 模块", "branchNote": "沿用上一步选择的方法：", "prompt": "提示词示例", "promptIntro": "发送前可修改要求；剩余的 {参数} 按实际文件填写。", "fill": "填入对话框", "copy": "复制提示词", "send": "运行当前步骤", "reset": "恢复默认", "filled": "已填入对话框并复制。", "fillFallback": "提示词已复制，可粘贴到对话框。", "copied": "提示词已复制。", "copyFailed": "复制失败，请选中文本手动复制。", "promptEmpty": "请先填写提示词。", "commands": "命令示例", "interpret": "怎么看结果", "good": "预期表现", "borderline": "需要留意", "bad": "需要处理", "stop": "继续前检查", "errors": "常见问题", "reference": "参考运行记录", "referenceNotRun": "还没有参考运行记录，可按上面的检查项阅读自己的输出。", "referenceInvalid": "暂时无法显示参考记录。", "nfcoreMap": "nf-core 流程对照", "step": "课程步骤", "module": "模块", "param": "参数", "output": "输出", "settings": "练习设置", "compute": "运行位置", "local": "本机", "remote": "已配置的服务器", "scope": "数据范围", "subset": "少量数据练习", "full": "所选案例完整数据", "remoteNote": "请选择已注册且具备项目运行授权的服务器。", "changeSettings": "更改练习设置", "settingsHint": "设置用于后续答疑与运行请求，课程步骤和已选方法保持不变。"}}[lang];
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
    const gradeBadges={good:'',borderline:'',bad:''};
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
  let settingsOpen=false;
  function settingsBar(course){
    const radio=(name,value,label,current,key)=>node('label',{class:'choice'},node('input',{type:'radio',name,value,...(current===value?{checked:''}:{}),disabled:busy,onchange:()=>{settingsOpen=true;update('settings',{[key]:value});}}),label);
    const compute=course.compute??'local',scope=course.dataScope??'subset';
    return node('section',{class:'settings','aria-label':more.settings},
      node('h3',{},more.settings+' · '+(compute==='remote'?more.remote:more.local)+' / '+(scope==='full'?more.full:more.subset)),
      node('p',{class:'practice-plan','aria-live':'polite'},boot.teachingPlans[compute+':'+scope]),
      node('details',{...(settingsOpen?{open:''}:{})},node('summary',{},more.changeSettings),
        node('p',{class:'notice'},more.settingsHint),
        node('fieldset',{class:'settings-row'},node('legend',{},more.compute),radio('compute','local',more.local,compute,'compute'),radio('compute','remote',more.remote,compute,'compute')),
        node('fieldset',{class:'settings-row'},node('legend',{},more.scope),radio('scope','subset',more.subset,scope,'dataScope'),radio('scope','full',more.full,scope,'dataScope')),
        compute==='remote'?node('p',{class:'notice'},more.remoteNote):null));
  }
  const notices={en:{starting:'Starting lesson…',started:'Lesson started. Read the first step, then try the question.',expired:'This classroom session has expired. Refresh the classroom to reconnect; your saved progress will remain.',refresh:'Refresh classroom',timeout:'The request timed out. Please retry; your saved progress is retained.',connection:'Cannot reach DSH service. Check connection and retry.',invalid:'DSH returned an unexpected response. Refresh the classroom and retry.'},zh:{starting:'正在开始学习……',started:'已开始学习，先阅读第一步，再做练习题。',expired:'课程页面已过期。请刷新课堂后重试，已保存的学习进度完全保留。',refresh:'刷新课堂',timeout:'请求等待超时。可以重试，已保存的进度完全保留。',connection:'无法连接到 DSH 服务。请检查网络与服务连接后重试。',invalid:'DSH 返回了无法识别的响应。请刷新课堂后重试。'}}[lang];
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
      feedback=result.correct===undefined?'':(result.correct?`${labels.diagnosticCorrect} ${text(result.feedback)} (${lang==='zh'?'已记录':'Saved'})`:`${labels.diagnosticWrong} ${result.feedback?text(result.feedback)+' —— ':''}${labels.tryAgain}`);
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
    const diffLabels={basic:{en:'Fundamental',zh:'基础'},intermediate:{en:'Intermediate',zh:'进阶'},advanced:{en:'Advanced / Core',zh:'进阶'},capstone:{en:'Capstone',zh:'综合'}};
    return {diffKey,difficulty:diffLabels[diffKey][lang],duration:lang==='zh'?`${durationMinutes-2}-${durationMinutes+3} 分钟`:`${durationMinutes-2}-${durationMinutes+3} min`};
  }
  let reportStatus='';
  async function copyStudyReport(){
    const total=lesson.steps.length,reviewed=state.course?.reviewedSteps?.length??0,pct=Math.round((reviewed/total)*100);
    const quizResults=state.course?.quizResults??{},passedCount=Object.values(quizResults).filter(r=>r?.correct).length;
    const dateStr=new Date().toISOString().slice(0,10);
    let report=`# 🎓 课程学习记录 (${dateStr})\n\n### 1. 课程与案例\n- **课程主题**：${text(lesson.title)}\n- **学习目标**：${text(lesson.question)}\n- **依托论文**：${lesson.study.title} (PMID: ${lesson.study.pmid})\n- **实验设计**：${text(lesson.design)}\n\n### 2. 学习进度\n- **已完成步骤**：${reviewed} / ${total} 步骤 (${pct}%)\n- **答对题目**：${passedCount} / ${total} 测评通过\n- **当前计算配置**：后端=${state.course?.compute??'local'}，规模=${state.course?.dataScope??'subset'}\n\n### 3. 各步骤记录\n`;
    lesson.steps.forEach((s,i)=>{
      const passed=quizResults[s.id]?.correct||(state.course?.reviewedSteps??[]).includes(s.id);
      const mark=passed?'[x]':'[ ]';
      const chosen=state.course?.choices?.[s.id];
      report+=`- ${mark} 步骤 ${String(i+1).padStart(2,'0')}: ${text(s.title)}${chosen?` (所选方法: ${chosen})`:''}\n`;
    });
    report+=`\n*记录来自分析教程 (ds-science)*\n`;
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
        node('div',{class:'measurability-title-group'},node('span',{class:'measurability-badge'},lang==='zh'?'进度':'PROGRESS'),node('strong',{},labels.measurabilityTitle)),
        node('span',{class:'measurability-pct'},`${labels.overallProgress}：${pct}%`)),
      node('progress',{class:'meter-bar',value:pct,max:'100','aria-label':labels.overallProgress},pct+'%'),
      node('div',{class:'metric-chips'},
        node('span',{class:'metric-chip'},`${labels.reviewedCount}：${reviewed} / ${total} (${pct}%)`),
        node('span',{class:'metric-chip'},`${labels.quizScore}：${passedCount} / ${total}`),
        node('span',{class:'metric-chip'},`${labels.estTime}：${meta.duration}`),
        node('span',{class:`metric-chip badge-${meta.diffKey}`},`${labels.difficulty}：${meta.difficulty}`),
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
    const hero=node('header',{class:'hero'},node('div',{},node('h1',{},text(lesson.title)),node('p',{class:'case-title'},text(lesson.caseTitle))),node('img',{src:'/science/workspace/help-covers/'+lesson.id+'.png',alt:''}));
    const overview=node('section',{class:'course-overview'},
      node('section',{class:'paper-focus'},node('h2',{},labels.learningFocus),node('ul',{},...lesson.learningFocus.map(item=>node('li',{},text(item))))),
      node('dl',{class:'course-materials'},node('dt',{},labels.raw),node('dd',{},text(lesson.inputs)),node('dt',{},labels.design),node('dd',{},text(lesson.design))),
      node('p',{class:'notice'},text(lesson.note)));
    const paper=node('details',{class:'paper'},
      node('summary',{},labels.paper+' · '+lesson.study.author),
      node('h2',{class:'paper-title'},lesson.study.title),
      node('p',{class:'paper-meta muted'},lesson.study.assay+' ('+lesson.study.organism+')'),
      node('p',{class:'paper-summary'},text(lesson.study.summary)),
      node('div',{class:'paper-links'},node('a',{href:lesson.sourceURL,target:'_blank',rel:'noopener noreferrer'},'PubMed · '+lesson.study.pmid),node('a',{href:lesson.dataURL,target:'_blank',rel:'noopener noreferrer'},labels.data+' · '+(lesson.study.geo??lesson.study.sra))));
    const initial=node('section',{class:'intro'},
      node('p',{},labels.intro),
      button(busy?notices.starting:labels.start,()=>update('start'),{class:'primary',disabled:busy,'aria-busy':String(busy)}),
      status,node('p',{class:'notice'},labels.resume));
    const progress=node('nav',{class:'progress','aria-label':labels.progress},...lesson.steps.map((item,index)=>button([node('span',{class:'step-number'},String(index+1).padStart(2,'0')+(course?.reviewedSteps.includes(item.id)?' ✓':'')),text(item.title)],()=>{feedback='';reportStatus='';update('navigate',{step:index});},{'aria-current':index===stepIndex?'step':'false',disabled:busy,'aria-label':text(item.title)})));
    const quiz=node('fieldset',{class:'quiz'},node('legend',{},labels.quiz),node('p',{},text(step.quiz.question)),node('div',{class:'quiz-options'},...step.quiz.options.map((option,index)=>button(text(option),()=>update('quiz',{answer:index}),{'aria-pressed':course?.quizResults?.[step.id]?.answer===index?'true':'false',disabled:busy}))),feedback?node('div',{class:'quiz-feedback '+(course?.quizResults?.[step.id]?.correct?'correct':'wrong'),role:'status'},feedback):null);
    const hands=node('section',{class:'hands-on'},node('h3',{},labels.hands),node('p',{class:'muted'},text(step.position?.inputs??lesson.inputs)));
    const dataStep=step.actions?.length?step.actions.includes('download'):(!step.position&&stepIndex===1);
    if(dataStep){hands.append(node('div',{class:'actions'},button(labels.inspect,()=>execute('inspect'),{disabled:busy})),node('label',{class:'download-limit',for:'download-limit'},labels.limit,node('input',{id:'download-limit',type:'number',min:'0.05',max:'200',step:'0.5',value:'10'})),node('p',{class:'notice'},labels.budget),button(labels.download,()=>execute('download'),{class:'primary',disabled:busy}));}
    else if(step.position||stepIndex>1)hands.append(button(step.position?more.send:labels.run,()=>execute('step'),{class:step.position?'primary':'',disabled:busy}));
    else hands.append(node('p',{class:'notice'},labels.intro));
    hands.append(node('p',{class:'status',role:'status'},executionStatus),...state.executions.slice(-3).map(item=>node('p',{class:'receipt'},lesson.steps[item.step]?.id+(item.method?' · '+item.method:'')+' · '+item.operation+(item.compute?' · '+item.compute:'')+' · '+(item.status==='ACCEPTED'?labels.accepted:item.status))));
    const lessonStep=node('section',{class:'lesson-step','aria-label':text(step.title)},node('span',{class:'eyebrow'},String(stepIndex+1).padStart(2,'0')+' / '+lesson.steps.length),node('h2',{tabindex:'-1'},text(step.title)),node('div',{class:'explanations'},...[[labels.what,step.explanation],[labels.why,step.why],[labels.look,step.inspect]].map(([heading,value])=>node('section',{},node('h3',{},heading),node('p',{},text(value))))),...pipelinePanels(step,stepIndex),hands,quiz,node('div',{class:'navigation'},button(labels.back,()=>{feedback='';promptStatus='';reportStatus='';update('navigate',{step:stepIndex-1});},{disabled:busy||stepIndex===0}),button(labels.next,()=>{feedback='';promptStatus='';reportStatus='';update('navigate',{step:stepIndex+1});},{disabled:busy||stepIndex===lesson.steps.length-1})));
    const messages=node('div',{class:'messages','aria-live':'polite'},...state.turns.flatMap(item=>[node('div',{class:'message user'},node('span',{class:'message-label'},labels.you),item.question),node('div',{class:'message'},node('span',{class:'message-label'},labels.ai),item.status==='COMPLETED'?item.answer:labels.failed)]));
    const input=node('textarea',{id:'teacher-question',placeholder:text(lesson.teacherExample)??labels.placeholder,maxlength:'4000','aria-label':labels.teacher,oninput:event=>{draft=event.target.value;}});input.value=draft;
    const teacher=node('section',{class:'teacher','aria-label':labels.teacher},node('h2',{},labels.teacher),node('p',{class:'muted'},labels.teacherIntro),messages,node('form',{onsubmit:ask},input,node('div',{class:'teacher-actions'},node('p',{class:'status',role:'status'},teacherStatus),node('button',{type:'submit',class:'primary',disabled:teacherBusy},labels.ask))));
    root.replaceChildren(hero,node('p',{class:'question'},node('strong',{},labels.question),text(lesson.question)),overview,paper,...course?[measurabilityBar(course,step,stepIndex),progress,...status?[status]:[],...(lesson.curriculum==='pipeline-v2'?[settingsBar(course)]:[]),node('div',{class:'columns'},lessonStep,teacher),node('p',{class:'execution-note'},labels.notRun)]:[initial]);
  }
  render();
})();
