(()=>{
  const session=document.body.dataset.monitorSession;if(!session)return;
  const $=id=>document.getElementById(id),NS='http://www.w3.org/2000/svg';
  const el=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
  const svg=(tag,attrs={})=>{const n=document.createElementNS(NS,tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,String(v));return n;};
  const percent=value=>typeof value==='number'&&Number.isFinite(value)?value.toFixed(1)+'%':'不可用';
  const bytes=value=>{if(typeof value!=='number')return '—';if(value>=1024**4)return (value/1024**4).toFixed(1)+' TiB';if(value>=1024**3)return (value/1024**3).toFixed(1)+' GiB';if(value>=1024**2)return (value/1024**2).toFixed(0)+' MiB';return value.toFixed(0)+' B';};
  const states={RUNNING:'运行中',VALIDATING:'参数验证中',PREPARED_NOT_RUN:'已准备，等待启动',EXECUTION_COMPLETED_OUTPUTS_PRESENT:'执行完成',EXECUTION_FAILED:'执行失败',EXECUTION_EVIDENCE_INCOMPLETE:'执行证据不完整',EXPECTED_OUTPUTS_MISSING:'预期输出缺失',PARAMETER_VALIDATION_FAILED:'参数验证失败',MONITORING_UNAVAILABLE:'监控不可用',SUPERVISOR_FAILED_STATE_UNKNOWN:'执行器状态待核实',STOP_REQUESTED_STATE_UNKNOWN:'停止状态待核实',COMPLETED:'已完成',FAILED:'失败',CACHED:'缓存命中',SUBMITTED:'已提交',SUBMITTING:'提交中',PENDING:'排队中',QUEUED:'排队中',CANCELLED:'已取消',CANCEL_REQUESTED:'取消待确认',TIMEOUT:'超时',OUT_OF_MEMORY:'内存不足',RECOVERY_REQUIRED:'需要核实状态',BACKEND_TERMINATED:'后端已终止'};
  let state=null,selected='',selectedCode='',stationId='',timer=null,controller=null,disposed=false;
  const history=new Map();
  function meter(label,value,detail){
    const box=el('div',undefined,'resource-meter'),top=el('div',undefined,'meter-heading');
    top.append(el('span',label),el('strong',percent(value)));const bar=el('progress');bar.max=100;
    bar.value=typeof value==='number'?value:0;bar.setAttribute('aria-label',label+' '+percent(value));
    if(value===null||value===undefined)bar.className='unavailable';
    box.append(top,bar,el('small',detail));return box;
  }
  function renderHosts(hosts){
    $('hosts').replaceChildren();
    for(const host of hosts){
      const m=host.metrics,age=m?.sampledAt?Math.max(0,Math.round((Date.now()-m.sampledAt)/1000)):null;
      const stale=age===null||age>Math.max(15,(host.intervalSeconds??4)*2.5),live=host.status==='LIVE'&&m?.scope==='HOST'&&!stale;
      const card=el('article',undefined,'host-card'),heading=el('div',undefined,'host-heading');
      card.dataset.host=host.id;card.dataset.stale=String(!live);
      const name=el('div');name.append(el('strong',host.name),el('span',host.type==='local'?'LOCAL':host.type.toUpperCase(),'host-type'));
      heading.append(name,el('span',host.status==='PERMISSION_REQUIRED'?'需要会话访问权限':host.status==='UNAVAILABLE'?'连接不可用':m?.scope!=='HOST'?'采集不可用':stale?'数据已过期':'实时','host-status'));
      card.append(heading);
      const metrics=el('div',undefined,'resource-grid');
      const mem=m?.memoryTotal>0?100*m.memoryUsed/m.memoryTotal:null,disk=m?.diskTotal>0?100*m.diskUsed/m.diskTotal:null;
      metrics.append(meter('CPU',m?.cpuPercent??null,host.type==='local'?'本机全部核心':'远端全部核心'),
        meter('内存',mem,m?.memoryTotal?bytes(m.memoryUsed)+' / '+bytes(m.memoryTotal):'等待采样'),
        meter('存储',disk,m?.diskTotal?bytes(m.diskUsed)+' / '+bytes(m.diskTotal):'等待采样'));
      card.append(metrics);
      if(live&&typeof m.cpuPercent==='number'){
        const previous=history.get(host.id)??[];if(previous.at(-1)?.at!==m.sampledAt)previous.push({at:m.sampledAt,value:m.cpuPercent});
        history.set(host.id,previous.slice(-28));
      }
      const samples=history.get(host.id)??[];
      if(samples.length>1){const chart=svg('svg',{viewBox:'0 0 280 28',class:'cpu-history',role:'img','aria-label':'最近 '+samples.length+' 次 CPU 占用采样'});
        chart.append(svg('polyline',{points:samples.map((s,i)=>(i*280/Math.max(samples.length-1,1))+','+(26-s.value*.24)).join(' '),fill:'none',stroke:'currentColor','stroke-width':1.5}));card.append(chart);}
      const note=el('small',m?.reason==='SLURM_COMPUTE_NODE_METRICS_REQUIRED'?'Slurm 需配置计算节点采集，登录节点负载不能代表作业占用。':
        (m?.diskPath?'磁盘：'+m.diskPath+' · ':'')+(age===null?'尚无采样':age+' 秒前采样'),'host-note');card.append(note);$('hosts').append(card);
    }
  }
  function currentRun(){return state?.runs.find(r=>r.id===selected);}
  function codeEntries(){const entries=state?.executingCode??[];return [...entries.filter(item=>item.runId===selected),...entries.filter(item=>!item.runId)];}
  function renderCode(){
    const entries=codeEntries(),select=$('code-select'),previous=$('code-pre').dataset.codeId;
    if(!entries.some(item=>item.id===selectedCode))selectedCode=entries[0]?.id??'';
    select.replaceChildren();select.disabled=!entries.length;
    if(!entries.length)select.append(new Option('等待计算启动',''));
    for(const item of entries)select.append(new Option((item.language==='r'?'R':item.language??'任务')+' · '+item.name,item.id));
    select.value=selectedCode;
    const item=entries.find(entry=>entry.id===selectedCode),hasCode=typeof item?.code==='string'&&item.code.length>0;
    $('code-meta').replaceChildren();$('copy-code').disabled=!hasCode;$('code-view').hidden=!hasCode;$('code-empty').hidden=hasCode;
    if(item){
      const host=state.hosts.find(h=>h.id===item.hostId)?.name??item.hostId;
      $('code-meta').append(el('span',({FROZEN_COMPUTE_PLAN:'提交时冻结的源码',NEXTFLOW_TASK:'Nextflow 任务执行正文',RUN_RECORD:'运行记录源码'}[item.source]??'执行源码')),
        el('span',(item.language==='r'?'R':item.language??'CODE').toUpperCase()+' · '+host));
      if(item.sha256){const digest=el('small','SHA-256 '+item.sha256.slice(0,16));digest.title=item.sha256;$('code-meta').append(digest);}
      $('code-status').textContent=item.status==='MONITORING_UNAVAILABLE'?'状态待核实 · 最后观测代码':item.source==='NEXTFLOW_TASK'?'活动任务 · 已提交至执行器':item.status==='COMPLETING'?'正在收尾':states[item.status]??item.status;
      $('code-empty').textContent='已观测到活动任务，暂时无法取得实际代码正文。';
      if(hasCode&&($('code-content').textContent!==item.code||previous!==selectedCode)){
        $('code-content').textContent=item.code;
        $('code-lines').textContent=Array.from({length:item.code.split('\n').length},(_,i)=>i+1).join('\n');
        if(previous!==selectedCode){$('code-pre').scrollTop=0;$('code-pre').scrollLeft=0;}
      }
    }else{
      $('code-status').textContent='';$('code-content').textContent='';$('code-lines').textContent='';
      $('code-empty').textContent=(state?.jobs??[]).some(j=>['PENDING','QUEUED','SUBMITTED','SUBMITTING'].includes(j.status))?'任务正在排队，开始运行后显示源码。':'当前没有正在运行的代码。';
    }
    $('code-pre').dataset.codeId=selectedCode;$('code-lines').scrollTop=$('code-pre').scrollTop;
    const omitted=(state?.codeTasksOmitted??0)+(currentRun()?.codeTasksOmitted??0);
    $('code-note').textContent=(item?.truncated?'代码正文较长，当前显示有界片段。 ':'')+(omitted?'另有 '+omitted+' 个任务超出本次展示数量。 ':'')+
      (item?.source==='NEXTFLOW_TASK'?'正文已完成 Nextflow 参数替换；执行器的提交事件用于识别活动任务。':'显示当前作业提交的源码；按任务展示执行内容。');
  }
  function showStation(run,node){
    stationId=node.id;const panel=$('stage-details');panel.replaceChildren();
    panel.append(el('h3',node.label),el('p',node.completed+' 已完成 · '+node.running+' 运行中 · '+node.failed+' 失败 · '+node.total+' 已观测任务'));
    const list=el('ul');for(const task of node.tasks??[]){const item=el('li');item.append(el('code',task.name),el('span',states[task.status]??task.status));list.append(item);}panel.append(list);
    if(!node.total)panel.append(el('p','尚无任务事件；此步骤可能尚未开始，或未被本次参数启用。'));
    $('expanded-details').replaceChildren(...[...panel.childNodes].map(n=>n.cloneNode(true)));
  }
  function draw(run){
    if(!run?.nodes?.length)return el('div',run?.state==='MONITORING_UNAVAILABLE'?'暂时无法读取流程状态。连接恢复后将继续更新。':'等待 Nextflow 任务事件…','map-empty');
    const width=(Math.max(...run.nodes.map(n=>n.x))+1)*116+70,height=(Math.max(...run.nodes.map(n=>n.y))+1)*96+105;
    const root=svg('svg',{viewBox:'0 0 '+width+' '+height,width,height,role:'group','aria-label':(run.pipeline??'nf-core')+' 分析阶段地铁图',class:'metro-svg'});
    const position=n=>({x:65+n.x*116,y:70+n.y*96});
    const points=new Map(run.nodes.map(n=>[n.id,n]));
    for(const [index,line] of run.lines.entries()){
      for(let i=1;i<line.stops.length;i++){
        const from=points.get(line.stops[i-1]),to=points.get(line.stops[i]);if(!from||!to)continue;
        const a=position(from),b=position(to),offset=index*3-3;a.y+=offset;b.y+=offset;
        const mid=(a.x+b.x)/2,sign=Math.sign(b.y-a.y),direction=Math.sign(b.x-a.x)||1,r=14;
        const d=a.y===b.y?`M${a.x},${a.y} H${b.x}`:`M${a.x},${a.y} H${mid-r*direction} Q${mid},${a.y} ${mid},${a.y+r*sign} V${b.y-r*sign} Q${mid},${b.y} ${mid+r*direction},${b.y} H${b.x}`;
        const observed=to.state==='running'?'running':to.state==='failed'?'failed':from.state==='completed'&&to.state==='completed'?'completed':'pending';
        const path=svg('path',{d,stroke:observed==='pending'?'var(--metro-pending)':observed==='failed'?'var(--metro-failed)':line.color,'data-state':observed,class:'metro-edge'});
        const title=svg('title');title.textContent=line.label;path.append(title);root.append(path);
      }
    }
    for(const node of run.nodes){
      const p=position(node),color=run.lines.find(l=>l.stops.includes(node.id))?.color??'#617f87';
      const g=svg('g',{class:'metro-station','data-state':node.state,tabindex:'0',role:'button','aria-label':node.label+'：'+({completed:'已观测任务完成',running:'运行中',pending:'尚未观测',failed:'失败',unknown:'状态待核实'}[node.state])});
      g.append(svg('circle',{cx:p.x,cy:p.y,r:12,class:'station-halo'}));
      g.append(svg('circle',{cx:p.x,cy:p.y,r:7,stroke:node.state==='failed'?'var(--metro-failed)':node.state==='pending'?'var(--metro-pending)':color,class:'station-dot'}));
      if(node.state==='completed'){const mark=svg('text',{x:p.x,y:p.y+3,'text-anchor':'middle',class:'station-check'});mark.textContent='✓';g.append(mark);}
      const label=svg('text',{x:p.x,y:p.y+29,'text-anchor':'middle',class:'station-label'});
      label.textContent=node.label.length>21?node.label.slice(0,19)+'…':node.label;g.append(label);
      const count=svg('text',{x:p.x,y:p.y+46,'text-anchor':'middle',class:'station-count'});count.textContent=node.total?node.completed+'/'+node.total+' 任务':'等待事件';g.append(count);
      const title=svg('title');title.textContent=node.en+' · '+node.completed+'/'+node.total;g.append(title);
      const open=()=>showStation(run,node);g.addEventListener('click',open);g.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();open();}});root.append(g);
    }
    return root;
  }
  function replaceMap(target,run){
    const x=target.scrollLeft,y=target.scrollTop,active=run?.nodes?.find(n=>n.state==='running');
    const focusKey=(run?.id??'')+':'+(active?.id??'');
    target.replaceChildren(draw(run));
    if(target.dataset.focusKey!==focusKey&&active){target.scrollLeft=Math.max(0,65+active.x*116-target.clientWidth/2);target.scrollTop=Math.max(0,70+active.y*96-target.clientHeight/2);}
    else{target.scrollLeft=x;target.scrollTop=y;}
    target.dataset.focusKey=focusKey;
  }
  function renderRun(){
    const run=currentRun(),summary=$('run-summary');summary.replaceChildren();$('expand').disabled=!run?.nodes?.length;
    if(run){
      const heading=el('div',undefined,'run-heading');heading.append(el('strong',run.pipeline??run.runDirectory),el('span',states[run.state]??run.state,'run-state'));summary.append(heading);
      if(run.revision)summary.append(el('p','版本 '+run.revision+' · '+(run.runName??'等待启动'),'run-meta'));
      const paths=el('p',run.runDirectory,'run-path');paths.title=run.runDirectory;summary.append(paths);
      summary.append(el('p',(run.completedTasks??0)+' / '+(run.observedTasks??0)+' 个已观测任务完成；非总体百分比','run-count'));
      const routes=el('div',undefined,'route-legend');for(const line of run.lines??[]){const tag=el('span',(line.active?'● ':'')+line.label);tag.style.setProperty('--route-color',line.color);tag.dataset.active=String(line.active);routes.append(tag);}summary.append(routes);
      $('pipeline-note').textContent=(run.knownMap?'阶段概览按实际任务聚合，可能包含本次未启用的可选站点。':'此流程按已观测 process 展示，站点顺序不表示依赖关系。')+' 已完成任务可随更多样本进入而再次运行。'+(run.truncated?' 当前为有界日志片段，部分任务未包含。':'');
    }
    replaceMap($('map'),run);if($('metro-dialog').open){$('dialog-title').textContent=run?.pipeline??'流程地铁图';replaceMap($('expanded-map'),run);}
    const node=run?.nodes?.find(n=>n.id===stationId);if(node)showStation(run,node);else{$('stage-details').replaceChildren();$('expanded-details').replaceChildren();}
    renderCode();
  }
  function render(value){
    state=value;renderHosts(value.hosts??[]);
    const runs=value.runs??[];if(!runs.some(r=>r.id===selected))selected=runs[0]?.id??'';
    const select=$('run-select');select.replaceChildren();select.disabled=!runs.length;
    if(!runs.length)select.append(new Option('尚未启动 nf-core 流程',''));
    for(const run of runs)select.append(new Option((run.pipeline??'nf-core')+' · '+(states[run.state]??run.state)+' · '+(value.hosts.find(h=>h.id===run.hostId)?.name??''),run.id));select.value=selected;renderRun();
    const jobs=value.jobs??[];$('jobs-section').hidden=!jobs.length;$('jobs').replaceChildren(...jobs.map(j=>el('li',j.id.slice(-12)+' · '+(states[j.status]??j.status))));
  }
  async function poll(){
    if(disposed||controller)return;clearTimeout(timer);
    if(document.visibilityState==='hidden')return;
    controller=new AbortController();
    try{const response=await fetch('/science/workspace/monitor-state?session='+encodeURIComponent(session),{credentials:'same-origin',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])});
      if(!response.ok)throw Error('HTTP_'+response.status);const value=await response.json();if(!Array.isArray(value.hosts)||!Array.isArray(value.runs)||value.error)throw Error('INVALID_RESPONSE');
      document.body.classList.remove('monitor-disconnected');$('connection').textContent=value.active?'计算进行中 · 自动更新':'已连接 · 等待计算';render(value);
    }catch(error){if(!disposed){document.body.classList.add('monitor-disconnected');$('connection').textContent='监控连接中断，显示最后一次观测；正在重试。';if(selectedCode)$('code-status').textContent='连接中断 · 最后观测代码';}}
    finally{controller=null;if(!disposed)timer=setTimeout(poll,state?.active?4000:10000);}
  }
  $('refresh').onclick=poll;$('run-select').onchange=()=>{selected=$('run-select').value;selectedCode='';stationId='';renderRun();};
  $('code-select').onchange=()=>{selectedCode=$('code-select').value;renderCode();};
  $('code-pre').onscroll=()=>{$('code-lines').scrollTop=$('code-pre').scrollTop;};
  $('copy-code').onclick=async()=>{
    const text=$('code-content').textContent;let copied=false;
    try{await navigator.clipboard.writeText(text);copied=true;}catch{
      const input=el('textarea',text);input.readOnly=true;input.className='copy-buffer';document.body.append(input);input.select();
      try{copied=document.execCommand('copy');}catch{}finally{input.remove();$('copy-code').focus();}
    }
    $('copy-code').textContent=copied?'已复制':'请选中代码复制';setTimeout(()=>{$('copy-code').textContent='复制代码';},1800);
  };
  $('expand').onclick=()=>{const run=currentRun(),dialog=$('metro-dialog');$('dialog-title').textContent=run?.pipeline??'流程地铁图';dialog.showModal();replaceMap($('expanded-map'),run);if(document.fullscreenEnabled&&window.parent!==window)dialog.requestFullscreen().catch(()=>{});};
  $('close-dialog').onclick=()=>{if(document.fullscreenElement=== $('metro-dialog'))document.exitFullscreen().catch(()=>{});$('metro-dialog').close();};
  document.addEventListener('visibilitychange',()=>{clearTimeout(timer);if(document.visibilityState==='visible')poll();});
  window.addEventListener('resize',()=>{delete $('map').dataset.focusKey;delete $('expanded-map').dataset.focusKey;renderRun();});
  window.addEventListener('pagehide',()=>{disposed=true;clearTimeout(timer);controller?.abort();},{once:true});poll();
})();
