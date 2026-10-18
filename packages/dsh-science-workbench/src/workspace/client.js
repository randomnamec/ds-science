(() => {
  'use strict';
  const panel=document.getElementById('workspace-files');if(!panel)return;
  const $=id=>document.getElementById(id),session=panel.dataset.session,csrf=panel.dataset.csrf;
  const api='/science/workspace/api?session='+encodeURIComponent(session);
  let runtimeLoaded=false;
  let sources=[],directory='',next=null,fileGeneration=0,previewGeneration=0,active=null,pollGeneration=0;
  let objectURLs=[],pdfTask=null,inputQueue=Promise.resolve(),inputGeneration=0,inputBlocked=false,terminals=new Map();
  const messages={WORKSPACE_REMOTE_REQUIRES_FULL_ACCESS_SESSION:'此会话尚未启用完整访问权限，请在 DSH 会话权限中设置后连接远端。',
    WORKSPACE_TERMINAL_POLICY_CHANGED:'会话权限发生变化，终端已停止。请按当前权限重新连接。',
    WORKSPACE_TERMINAL_SANDBOX_UNAVAILABLE:'宿主未提供此权限模式下的终端沙箱。',
    WORKSPACE_FILE_TOO_LARGE:'文件超过预览上限（8 MiB）或下载上限（32 MiB），可在终端中查看。',
    WORKSPACE_BRIDGE_TERMINAL_DISABLED:'此桥接只开放文件访问。请在 Notebook 中启用终端后重新添加连接。',
    WORKSPACE_PATH_OUTSIDE_ROOT:'目录超出所选服务器的根目录。',
    WORKSPACE_TERMINAL_LIMIT:'已达到终端数量上限，请先断开一个终端。',
    SCIENCE_WSL_ORDINARY_USER_REQUIRED:'请填写 Ubuntu 中已有的普通用户名，或更改发行版默认用户。',
    SCIENCE_WSL_UBUNTU_24_04_REQUIRED:'目前支持 Ubuntu 24.04 LTS，请选择该发行版。',
    SCIENCE_WSL2_REQUIRED:'所选发行版尚未使用 WSL2，请按指南完成设置。',
    SCIENCE_WSL_DISTRIBUTION_NOT_INSTALLED:'未找到所选发行版，请先安装 Ubuntu 24.04 LTS。'};
  const describe=error=>messages[error.message]??error.message;
  async function request(action,args={}) {
    const response=await fetch(api,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action,csrf,...args}),signal:AbortSignal.timeout(40000)});
    const result=await response.json();if(!response.ok)throw new Error(result.error||'请求失败');return result;
  }
  function element(tag,content,className) {const e=document.createElement(tag);if(content!==undefined)e.textContent=content;if(className)e.className=className;return e;}
  const source=()=>sources.find(s=>s.id===$('file-source').value);
  const size=n=>n==null?'':n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KB':(n/1048576).toFixed(1)+' MB';
  function status(message) {$('file-status').textContent=message;}
  function terminalStatus(message) {$('terminal-status').textContent=message;}
  function option(select,value,label) {const o=element('option',label);o.value=value;select.append(o);}
  async function refreshSources(selected) {
    const info=await request('info');sources=info.sources;
    const runtime=info.runtime;if(runtime?.available){$('windows-runtime').hidden=false;$('windows-runtime-mode').value=runtime.mode;$('windows-wsl-user').value=runtime.user??'';if(runtime.distribution&&!Array.from($('windows-wsl-distribution').options).some(o=>o.value===runtime.distribution))option($('windows-wsl-distribution'),runtime.distribution,runtime.distribution);$('windows-wsl-options').hidden=runtime.mode!=='wsl2';$('windows-runtime-status').textContent=runtime.error?'WSL2 尚未就绪：'+runtime.error:'当前：'+runtime.label+'。选择按项目保存，新任务使用所选环境。';}
    const old=selected??(!runtimeLoaded&&runtime?.mode==='wsl2'?'backend:'+runtime.backendId:$('file-source').value);runtimeLoaded=true;$('file-source').replaceChildren();
    sources.forEach(s=>option($('file-source'),s.id,s.name));
    if(sources.some(s=>s.id===old))$('file-source').value=old;
    terminals=new Map(info.terminals.map(t=>[t.id,t]));renderTerminals();
  }
  async function loadDistributions(){
    const result=await request('windows-runtimes'),select=$('windows-wsl-distribution'),old=select.value;select.replaceChildren();
    result.distributions.forEach(name=>option(select,name,name));
    if(result.distributions.includes(old))select.value=old;
    else if(result.distributions.includes('Ubuntu-24.04'))select.value='Ubuntu-24.04';
    if(!result.distributions.length)$('windows-runtime-status').textContent='未找到 WSL 发行版，请先按指南安装 Ubuntu 24.04 LTS。';
  }
  $('windows-runtime-mode').onchange=async e=>{const wsl=e.target.value==='wsl2';$('windows-wsl-options').hidden=!wsl;if(wsl)try{await loadDistributions();}catch(error){$('windows-runtime-status').textContent=describe(error);}};
  $('windows-runtime').onsubmit=async e=>{e.preventDefault();const button=$('windows-runtime-save');button.disabled=true;$('windows-runtime-status').textContent='正在检查环境…';
    try{const result=await request('windows-runtime-select',Object.fromEntries(new FormData(e.target)));await refreshSources(result.mode==='wsl2'?'backend:'+result.backendId:'local');directory='';clearPreview();await list();}
    catch(error){$('windows-runtime-status').textContent=error.message.startsWith('SCIENCE_WSL_SETUP_REQUIRED:')?'Ubuntu 环境尚未准备完成：'+error.message.split(':')[1]+'。请按 WSL2 使用指南配置。':describe(error);}
    finally{button.disabled=false;}
  };
  function clearPreview() {previewGeneration++;pdfTask?.destroy().catch(()=>{});pdfTask=null;objectURLs.forEach(URL.revokeObjectURL);objectURLs=[];$('preview-content').replaceChildren();$('file-download').hidden=true;}
  async function list(path='',append=false) {
    const generation=++fileGeneration,id=$('file-source').value;directory=path;$('file-path').value=path;
    status('正在读取目录…');$('file-more').hidden=true;
    if(!append)$('file-list').replaceChildren();
    try {
      const result=await request('list',{source:id,path,offset:append?next:0});
      if(generation!==fileGeneration)return;
      next=result.next;$('file-root').textContent='根目录：'+result.root;
      for(const entry of result.entries) {
        const button=element('button',undefined,'file-entry');button.type='button';button.dataset.name=entry.name;
        button.setAttribute('role','listitem');button.setAttribute('aria-label',(entry.type==='directory'?'目录 ':'文件 ')+entry.name);
        button.append(element('span',entry.type==='directory'?'▸':'·','file-icon'),element('span',entry.name,'file-name'),element('small',size(entry.size)));
        button.disabled=!['file','directory'].includes(entry.type);
        button.onclick=()=>{const target=[directory,entry.name].filter(Boolean).join('/');
          if(entry.type==='directory'){clearPreview();list(target);}else {
            document.querySelectorAll('.file-entry').forEach(e=>e.removeAttribute('aria-current'));button.setAttribute('aria-current','true');preview(id,target);
          }};
        $('file-list').append(button);
      }
      status(result.entries.length?'':'此目录为空。');$('file-more').hidden=next===null;
    } catch(error) {if(generation===fileGeneration)status(describe(error)+'。SSH 文件访问需要密钥或已在终端完成的登录。');}
  }
  function decode(base64) {return Uint8Array.from(atob(base64),c=>c.charCodeAt(0));}
  function blobURL(bytes,type) {const url=URL.createObjectURL(new Blob([bytes],{type}));objectURLs.push(url);return url;}
  function parseDelimited(content,delimiter) {
    const rows=[];let row=[],cell='',quoted=false;
    for(let i=0;i<content.length&&rows.length<201;i++) {
      const c=content[i];if(c==='"'){if(quoted&&content[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;}
      else if(c===delimiter&&!quoted){row.push(cell);cell='';}
      else if(c==='\n'&&!quoted){row.push(cell.replace(/\r$/,''));rows.push(row.slice(0,30));row=[];cell='';}
      else cell+=c;
    }
    if(cell||row.length){row.push(cell);rows.push(row.slice(0,30));}return rows;
  }
  function tablePreview(content,delimiter) {
    const rows=parseDelimited(content,delimiter),container=element('div',undefined,'preview-table'),table=element('table');
    for(let i=0;i<rows.length;i++){const tr=element('tr');rows[i].forEach(value=>tr.append(element(i===0?'th':'td',value)));table.append(tr);}
    container.append(table);$('preview-content').append(container,element('p','展示前 200 行、30 列；下载可获取完整文件。','workspace-note'));
    const numeric=(rows[0]??[]).map((_,i)=>i).filter(i=>rows.slice(1).some(r=>r[i]?.trim()!==''&&Number.isFinite(Number(r[i]))));
    if(numeric.length)drawChart(rows,numeric);
  }
  function drawChart(rows,numeric) {
    const controls=element('div',undefined,'chart-controls'),x=document.createElement('select'),y=document.createElement('select');
    option(x,'index','行号');numeric.forEach(i=>{option(x,String(i),rows[0][i]);option(y,String(i),rows[0][i]);});
    const xl=element('label','X '),yl=element('label','Y ');xl.append(x);yl.append(y);controls.append(xl,yl);
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 320 190');svg.setAttribute('role','img');svg.setAttribute('aria-label','表格数值散点预览');
    function draw(){svg.replaceChildren();const points=rows.slice(1).map((r,i)=>[x.value==='index'?i+1:Number(r[Number(x.value)]),Number(r[Number(y.value)])])
      .filter((p,i)=>p.every(Number.isFinite)&&rows[i+1][Number(y.value)]?.trim()!==''&&(x.value==='index'||rows[i+1][Number(x.value)]?.trim()!==''));
      if(!points.length)return;const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]),xmin=Math.min(...xs),ymin=Math.min(...ys),dx=Math.max(...xs)-xmin||1,dy=Math.max(...ys)-ymin||1;
      const line=document.createElementNS(svg.namespaceURI,'path');line.setAttribute('d','M30 12 V165 H310');line.setAttribute('fill','none');line.setAttribute('stroke','#a0b5a6');svg.append(line);
      points.forEach(([vx,vy])=>{const c=document.createElementNS(svg.namespaceURI,'circle');c.setAttribute('cx',String(30+(vx-xmin)/dx*272));c.setAttribute('cy',String(160-(vy-ymin)/dy*140));c.setAttribute('r','3');c.setAttribute('fill','#285d49');const title=document.createElementNS(svg.namespaceURI,'title');title.textContent=vx+', '+vy;c.append(title);svg.append(c);});
    }
    x.onchange=y.onchange=draw;$('preview-content').append(controls,svg,element('p','仅可视化当前预览数据；未进行统计分析。','workspace-note'));draw();
  }
  function notebookPreview(content) {
    const notebook=JSON.parse(content);if(!Array.isArray(notebook.cells))throw Error('Notebook 格式无效');
    const cells=notebook.cells.slice(0,80);
    for(const cell of cells){const section=element('section',undefined,'notebook-cell');section.append(element('small',cell.cell_type==='code'?'代码':'文本'),element('pre',Array.isArray(cell.source)?cell.source.join(''):String(cell.source??'')));
      for(const output of (cell.outputs??[]).slice(0,10)) {
        const content=output.text??output.data?.['text/plain'];if(content)section.append(element('pre',Array.isArray(content)?content.join(''):String(content)));
        const png=output.data?.['image/png'];if(png&&typeof png==='string'&&png.length<4*1024*1024){const image=element('img');image.alt='Notebook 已保存的图像输出';image.src=blobURL(decode(png),'image/png');section.append(image);}
      }$('preview-content').append(section);
    }
    $('preview-content').append(element('p','读取已保存的单元格与输出；预览不会执行代码。','workspace-note'));
  }
  async function pdfPreview(bytes,generation) {
    const pdf=await globalThis.scienceLoadPDF();if(generation!==previewGeneration)return;
    const task=pdf.getDocument({data:bytes,isEvalSupported:false,enableXfa:false,
      cMapUrl:'/science/workspace/cmaps/',cMapPacked:true,standardFontDataUrl:'/science/workspace/standard_fonts/',wasmUrl:'/science/workspace/wasm/'});
    pdfTask=task;const document=await task.promise;if(generation!==previewGeneration){await task.destroy();return;}
    const controls=element('div',undefined,'workspace-toolbar'),previous=element('button','上一页'),counter=element('span'),next=element('button','下一页'),canvas=element('canvas');
    controls.append(previous,counter,next);canvas.setAttribute('aria-label','PDF 页面');canvas.style.maxWidth='100%';$('preview-content').append(controls,canvas);
    let pageNumber=1,rendering;
    async function draw() {
      previous.disabled=next.disabled=true;if(rendering){rendering.cancel();try{await rendering.promise;}catch{}}
      const page=await document.getPage(pageNumber);if(generation!==previewGeneration)return;
      const original=page.getViewport({scale:1}),width=Math.max(200,Math.min(900,$('preview-content').clientWidth)),ratio=Math.min(devicePixelRatio||1,2);
      const scale=Math.min(width*ratio/original.width,4096/Math.max(original.width,original.height)),viewport=page.getViewport({scale});
      canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);canvas.style.width=Math.ceil(viewport.width/ratio)+'px';
      counter.textContent=pageNumber+' / '+document.numPages;rendering=page.render({canvasContext:canvas.getContext('2d'),viewport});
      try{await rendering.promise;}catch(error){if(error.name!=='RenderingCancelledException')throw error;}
      if(generation!==previewGeneration)return;canvas.dataset.page=String(pageNumber);previous.disabled=pageNumber===1;next.disabled=pageNumber===document.numPages;
    }
    previous.onclick=()=>{pageNumber--;draw().catch(error=>status(describe(error)));};next.onclick=()=>{pageNumber++;draw().catch(error=>status(describe(error)));};
    await draw();
  }
  async function preview(id,path) {
    clearPreview();const generation=previewGeneration;$('preview-name').textContent=path.split('/').at(-1);
    const query=new URLSearchParams({session,source:id,path});$('file-download').href='/science/workspace/download?'+query;$('file-download').hidden=false;
    $('preview-content').append(element('p','正在加载预览…','workspace-note'));
    try {
      const result=await request('read',{source:id,path});if(generation!==previewGeneration)return;
      const bytes=decode(result.base64);$('preview-content').replaceChildren();
      if(result.mediaType.startsWith('image/')){const image=element('img');image.alt=result.name;image.src=blobURL(bytes,result.mediaType);$('preview-content').append(image);}
      else if(result.mediaType==='application/pdf')await pdfPreview(bytes,generation);
      else {
        let content;try{content=new TextDecoder('utf-8',{fatal:!result.truncated}).decode(bytes);}catch{$('preview-content').append(element('p','此文件包含二进制数据，请下载或在终端中查看。','workspace-note'));return;}
        if(content.includes('\0')){$('preview-content').append(element('p','二进制文件：'+size(result.size),'workspace-note'));return;}
        if(result.mediaType==='text/csv'||result.mediaType==='text/tab-separated-values')tablePreview(content,result.mediaType==='text/csv'?',':'\t');
        else if(result.mediaType==='application/x-ipynb+json'&&!result.truncated)notebookPreview(content);
        else {if(result.mediaType==='application/json'&&!result.truncated){try{content=JSON.stringify(JSON.parse(content),null,2);}catch{}}$('preview-content').append(element('pre',content));}
      }
      if(result.truncated)$('preview-content').append(element('p','预览已截断至 256 KiB。下载可获取完整内容。','workspace-note'));
    }catch(error){if(generation===previewGeneration)$('preview-content').replaceChildren(element('p',describe(error),'workspace-note'));}
  }
  $('file-source').onchange=()=>{clearPreview();list('');};$('file-refresh').onclick=()=>list(directory);
  $('file-parent').onclick=()=>{clearPreview();list(directory.split('/').slice(0,-1).join('/'));};$('file-more').onclick=()=>list(directory,true);
  $('file-path-form').onsubmit=e=>{e.preventDefault();clearPreview();list($('file-path').value.trim());};
  $('connection-toggle').onclick=()=>{$('workspace-connection').hidden=!$('workspace-connection').hidden;};
  $('workspace-connection').elements.type.onchange=e=>document.querySelectorAll('[data-connection-type]').forEach(el=>el.hidden=el.dataset.connectionType!==e.target.value);
  $('workspace-connection').onsubmit=async e=>{e.preventDefault();const form=e.target,args=Object.fromEntries(new FormData(form));status('正在添加连接…');
    try{const connected=await request('connect',args);form.elements.token.value='';await refreshSources(connected.id);form.hidden=true;clearPreview();await list('');}
    catch(error){status(describe(error));}};
  $('connection-disconnect').onclick=async()=>{try{await request('disconnect',{source:source()?.id});if(active&&terminals.get(active)?.source===source()?.id){active=null;pollGeneration++;}await refreshSources('local');clearPreview();await list('');}catch(error){status(describe(error));}};
  $('files-collapse').onclick=()=>{document.body.classList.add('workspace-files-hidden');$('files-expand').hidden=false;};
  $('files-expand').onclick=()=>{document.body.classList.remove('workspace-files-hidden');$('files-expand').hidden=true;};

  function terminalTheme(){
    const styles=getComputedStyle(document.body);
    const color=name=>styles.getPropertyValue(name).trim();
    // Resolve custom properties through a temporary element (values may contain var()).
    const probe=document.createElement('span');document.body.append(probe);
    const resolve=name=>{probe.style.color=color(name);return getComputedStyle(probe).color;};
    const theme={background:resolve('--science-paper'),foreground:resolve('--science-ink'),cursor:resolve('--science-ink')};
    probe.remove();return theme;
  }
  const terminal=new Terminal({fontSize:13,fontFamily:'ui-monospace, SFMono-Regular, Menlo, monospace',cursorBlink:true,scrollback:3000,
    theme:terminalTheme(),allowProposedApi:false});
  new MutationObserver(()=>{terminal.options.theme=terminalTheme();}).observe(document.body,{attributes:true,attributeFilter:['style','data-ds-dark-theme','class']});
  const fit=new FitAddon.FitAddon();terminal.loadAddon(fit);terminal.open($('terminal-screen'));fit.fit();
  terminal.writeln('Science Terminal · 选择服务器后点击连接。');
  function renderTerminals() {
    $('terminal-sessions').replaceChildren();option($('terminal-sessions'),'',terminals.size?'选择终端':'尚未连接');
    for(const t of terminals.values())option($('terminal-sessions'),t.id,t.name+(t.closed?' · 已结束':''));
    if(active&&terminals.has(active))$('terminal-sessions').value=active;
  }
  async function attach(id) {
    active=id;inputGeneration++;inputBlocked=false;const generation=++pollGeneration;let cursor=0;terminal.reset();terminal.focus();
    terminalStatus(terminals.get(id)?.name??'正在连接…');
    while(active===id&&generation===pollGeneration) {
      try{const result=await request('terminal-poll',{id,cursor});if(generation!==pollGeneration)return;
        if(result.lost)terminal.writeln('\r\n[较早输出已超出缓存范围]\r\n');
        if(result.base64)terminal.write(decode(result.base64));cursor=result.cursor;
        if(result.closed){const t=terminals.get(id);if(t)t.closed=true;renderTerminals();terminalStatus('终端已结束 · 退出码 '+(result.exitCode??'未知'));return;}
      }catch(error){if(generation===pollGeneration)terminalStatus('连接中断：'+describe(error)+'。可选择终端重新接入；输入不会自动重发。');return;}
      await new Promise(resolve=>setTimeout(resolve,document.hidden?1000:180));
    }
  }
  function sendInput(data) {
    if(!active||inputBlocked||terminals.get(active)?.closed)return;const id=active,generation=inputGeneration,bytes=new TextEncoder().encode(data);
    for(let i=0;i<bytes.length;i+=16384){const chunk=bytes.slice(i,i+16384),base64=btoa(String.fromCharCode(...chunk));
      inputQueue=inputQueue.then(()=>{if(!inputBlocked&&generation===inputGeneration)return request('terminal-input',{id,base64});}).catch(error=>{if(generation===inputGeneration){inputBlocked=true;terminalStatus('输入发送失败：'+describe(error)+'。请重新选择终端核对状态，输入不会重发。');}});}
  }
  terminal.onData(sendInput);$('terminal-interrupt').onclick=()=>sendInput('\x03');$('terminal-clear').onclick=()=>terminal.clear();
  $('terminal-open').onclick=async()=>{const button=$('terminal-open');button.disabled=true;terminalStatus('正在打开终端…');
    try{document.body.classList.remove('workspace-terminal-collapsed');fit.fit();const opened=await request('terminal-open',{source:source().id,path:directory,cols:terminal.cols,rows:terminal.rows});
      terminals.set(opened.id,opened);active=opened.id;renderTerminals();attach(opened.id);
    }catch(error){terminalStatus(describe(error));}finally{button.disabled=false;}};
  $('terminal-sessions').onchange=e=>{if(e.target.value)attach(e.target.value);else{active=null;inputGeneration++;pollGeneration++;terminal.clear();terminalStatus('请选择要接入的终端。');}};
  $('terminal-close').onclick=async()=>{if(!active)return;const id=active;try{await request('terminal-close',{id});if(active===id){active=null;pollGeneration++;terminal.clear();}
    terminals.delete(id);renderTerminals();terminalStatus('终端已断开。');}catch(error){terminalStatus(describe(error));}};
  $('terminal-collapse').onclick=()=>{const collapsed=document.body.classList.toggle('workspace-terminal-collapsed');$('terminal-collapse').textContent=collapsed?'展开':'折叠';if(!collapsed)fit.fit();};
  let resizing=false;const resizer=$('terminal-resize');resizer.onpointerdown=e=>{resizing=true;resizer.setPointerCapture(e.pointerId);};
  resizer.onpointermove=e=>{if(resizing){document.body.classList.remove('workspace-terminal-collapsed');document.documentElement.style.setProperty('--terminal-height',Math.min(innerHeight*.7,Math.max(140,innerHeight-e.clientY))+'px');}};
  resizer.onpointerup=()=>{resizing=false;};resizer.onkeydown=e=>{if(['ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();const h=$('workspace-terminal').getBoundingClientRect().height;document.documentElement.style.setProperty('--terminal-height',Math.min(innerHeight*.7,Math.max(140,h+(e.key==='ArrowUp'?20:-20)))+'px');}};
  let resizeTimer;new ResizeObserver(()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{if(document.body.classList.contains('workspace-terminal-collapsed'))return;fit.fit();if(active)request('terminal-resize',{id:active,cols:terminal.cols,rows:terminal.rows}).catch(error=>terminalStatus(describe(error)));},120);}).observe($('terminal-screen'));
  refreshSources().then(async()=>{await list('');const first=[...terminals.values()].find(t=>!t.closed);if(first){active=first.id;renderTerminals();attach(first.id);}}).catch(error=>status(describe(error)));
})();
