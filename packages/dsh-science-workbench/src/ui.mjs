import { randomBytes, timingSafeEqual } from 'node:crypto';
import { bounded, fail } from './store.mjs';

export const name='science-workbench-view';
export const inject=['webServer','connection','scienceWorkbench','sessions','sessionController','fs','jobs','subprocess','sandbox','sandboxPolicy','llm'];
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const json=value=>esc(JSON.stringify(value,null,2));
function badge(status){return `<span class="badge ${['COMPLETED','PASS','APPROVED','CONFIRMED','RESOLVED'].includes(status)?'good':['FAILED','FAIL','REJECTED'].includes(status)?'bad':''}">${esc(status)}</span>`;}
const labels={artifact:'成果',run:'计算',plan:'计划',review:'复核',finding:'发现',annotation:'批注',memory:'记忆',branch:'研究分支',continuation:'研究续接','kernel-control':'内核控制','remote-job':'远程任务'};
export function render(scope,records,csrf,nonce,{kernels=[],recovery=null,focus=null}={}){
  const count=kind=>records.filter(x=>x.kind===kind).length;
  const form=(action,id,fields,button)=>`<form method="post"><input type="hidden" name="csrf" value="${csrf}"><input type="hidden" name="action" value="${action}"><input type="hidden" name="id" value="${esc(id)}">${fields}<button>${button}</button></form>`;
  const cards=records.map(r=>{
    let content='';
    if(r.kind==='artifact'){
      const href=`?session=${encodeURIComponent(scope.session)}&artifact=${encodeURIComponent(r.id)}`;
      content=`<p class="sub">版本 ${r.version} · ${esc(r.mediaType)} · ${r.bytes.toLocaleString()} bytes</p>${r.mediaType==='image/png'?`<a href="${href}"><img loading="lazy" alt="${esc(r.name)}" src="${href}&preview=1"></a>`:''}<p><a href="${href}">下载此版本</a></p><p>输入：${(r.inputs??[]).map(id=>`<a href="#${esc(id)}">${esc(id.slice(0,20))}</a>`).join(' · ')||'未声明'}</p><details><summary>来源与校验值</summary><pre>${json({sha256:r.sha256,source:r.source,runId:r.runId,dependencyCapture:r.dependencyCapture})}</pre></details>`;
      content+=`<a href="?session=${encodeURIComponent(scope.session)}&focus=${encodeURIComponent(r.id)}#focus">查看证据、生成代码与审查</a><details><summary>从此版本继续研究</summary>${form('continue',r.id,'<textarea name="question" placeholder="基于这个成果，下一步研究什么？" required maxlength="4000"></textarea><select name="mode"><option value="current">在当前会话继续</option><option value="fork">从当前会话分支继续</option></select><p class="sub">分支保留会话历史和此版本引用，使用新内核；工作区文件共享。此操作不自动发起模型请求。</p>','建立研究续接')}</details>`;
      content+=form('annotate',r.id,`<input type="hidden" name="sha256" value="${r.sha256}"><input name="anchor" placeholder="页码、行号或图中位置" required><textarea name="text" placeholder="对此版本的批注" required maxlength="8000"></textarea>`,'添加批注');
    }else if(r.kind==='run'){
      content=`<p class="sub">${esc(r.language)} · ${esc(r.started??r.created)}</p><pre>${esc(r.stdout??r.error??'任务已登记，完成后刷新查看。')}</pre><p>${(r.outputs??[]).map(id=>`<a href="#${esc(id)}">查看成果</a>`).join(' · ')}</p><details><summary>实际执行代码与环境</summary><pre>${esc(r.code)}</pre><pre>${json({environment:r.environment,enforcement:r.enforcement,captureErrors:r.captureErrors,error:r.error})}</pre></details><a href="?session=${encodeURIComponent(scope.session)}&reproduce=${r.id}">下载复跑包</a>`;
    }else if(r.kind==='plan'){
      content=`<ol>${r.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol><p>验收：${esc(r.checks.join('；'))}</p><p>停止条件：${esc(r.stopConditions)}</p>`;
      if(r.authorization)content+=`<details open><summary>本次授权范围</summary><p>限 ${esc(r.authorization.action)} / ${esc(r.authorization.resource)} · 已用 ${r.authorizationUsed??0} / ${r.authorization.maxCalls} 次<br>每次最多 ${r.authorization.maxRuntimeMs/1000} 秒 · 有效至 ${esc(r.authorization.expiresAt)}</p><pre>${json({inputs:r.authorization.inputs,outputs:r.authorization.outputs,payloadHash:r.authorization.payloadHash})}</pre></details>`;
      if(r.requiresApproval&&!r.authorization)content+='<p>此旧计划没有具体授权范围；新执行需要登记带范围的计划。</p>';
      if(r.session===scope.session&&r.requiresApproval&&r.authorization&&r.status==='AWAITING_APPROVAL')content+=form('plan-approve',r.id,'','批准计划')+form('plan-reject',r.id,'','拒绝');
      if(r.session===scope.session&&r.status==='APPROVED')content+=form('plan-reject',r.id,'','撤销后续授权');
    }else if(r.kind==='memory'){
      content=`<p class="sub">依据：${esc(r.basis)}</p>`+form('memory-confirm',r.id,`<textarea name="text" required maxlength="8000">${esc(r.text)}</textarea>`,'保存并确认')+form('memory-archive',r.id,'','归档');
    }else if(r.kind==='annotation'){
      const a=records.find(x=>x.id===r.artifactId);const newer=a&&records.some(x=>x.kind==='artifact'&&x.name===a.name&&x.version>a.version);
      content=`<p>${esc(r.text)}</p><p class="sub">${esc(r.anchor)} · <a href="#${esc(r.artifactId)}">所批注的版本</a>${newer?' · 已有更新版本，此批注仍指向旧版':''}</p>`;
    }else if(r.kind==='review')content=`<p>${esc(r.summary??r.error??'复核进行中')}</p><p class="sub">${esc(r.independence)}</p>${(r.findings??[]).map(id=>`<a href="#${esc(id)}">复核发现</a>`).join(' · ')}`;
    else if(r.kind==='finding')content=`<p>${esc(r.issue)}</p><p>建议：${esc(r.repair)}</p><p>证据：${(r.evidenceIds??[]).map(id=>`<a href="#${esc(id)}">${esc(id.slice(0,20))}</a>`).join(' · ')}</p><p>${esc(r.explanation??'')}</p>`;
    else if(r.kind==='continuation')content=`<p>${esc(r.question)}</p><p><a href="?session=${encodeURIComponent(r.targetSession??r.session)}&focus=${encodeURIComponent(r.artifactId)}">打开所关联的成果与研究会话</a></p><p class="sub">固定版本 ${esc(r.sha256?.slice(0,16))} · ${esc(r.kernelState??r.status)} · ${esc(r.files??'')}</p>${r.status==='READY'?form('continuation-close',r.id,'','标记此研究续接已结束'):''}`;
    else content=`<pre>${json(r)}</pre>`;
    return `<article id="${esc(r.id)}" data-kind="${r.kind}"><div class="card-head"><span class="eyebrow">${labels[r.kind]??esc(r.kind)}</span>${badge(r.verdict??r.status??'SAVED')}</div><h2>${esc(r.name??r.title??r.question??r.id)}</h2>${content}<footer>${esc(r.id)} · ${esc(r.created)}</footer></article>`;
  }).join('');
  const kernelPanel=`<details class="panel" id="kernels"><summary>计算状态与用户接管</summary><p class="sub">变量表来自最近完成的单元。接管会阻止助手提交新计算；正在运行的计算可单独中断。</p>${kernels.map(k=>`<section class="kernel" data-language="${k.language}"><h2>${esc(k.language)} · ${badge(k.status)} · ${k.owner==='user'?'用户接管中':'助手可使用'}</h2><p class="sub">已执行 ${k.cells} 个单元 · ${esc(k.generation??'尚未启动')}</p><table><thead><tr><th>变量</th><th>类型</th><th>长度 / 值</th></tr></thead><tbody>${(k.namespace?.items??[]).map(v=>`<tr><td>${esc(v.name)}</td><td>${esc(v.type)}</td><td>${esc(v.preview??v.length??'—')}</td></tr>`).join('')||'<tr><td colspan="3">尚无变量快照</td></tr>'}</tbody></table>${k.namespace?.truncated?'<p>只显示前 100 个变量。</p>':''}${form(k.owner==='user'?'kernel-release':'kernel-takeover',k.language,'',k.owner==='user'?'交还助手':'接管此内核')}${k.language==='python'?form('kernel-interrupt',k.language,'','软中断当前计算'):''}${form('kernel-reset',k.language,'','终止并清空变量')}${k.owner==='user'?form('kernel-execute',k.language,'<textarea name="code" placeholder="输入要在此内核执行的代码" required maxlength="16000"></textarea><input name="inputs" placeholder="输入成果 ID，用逗号分隔"><input name="outputs" placeholder="输出相对路径，用逗号分隔"><input name="planId" placeholder="需要授权时填写计划 ID"><p class="sub">本次最多运行 120 秒，代码、执行者和输出写入记录。</p>','运行我的代码'):''}</section>`).join('')}</details>`;
  const recoveryPanel=recovery?`<details class="panel" id="recovery"><summary>任务账本 · ${recovery.items.length}${recovery.truncated?'+':''} 项待处理</summary><p class="sub">事件位置 ${recovery.cursor}。恢复时先核对记录与证据；中断任务不会自动重跑，远端状态需要重新查询。</p><ul>${recovery.items.map(x=>`<li><a href="?session=${encodeURIComponent(x.session)}#${encodeURIComponent(x.id)}">${esc(x.label??x.id)}</a> · ${badge(x.status)}<br><small>${esc({INSPECT_CODE_AND_OUTPUTS_BEFORE_REPLAY:'检查代码和已生成输出，再决定是否复跑',RECHECK_REVIEW_RESULT:'核对复核是否已有结果',VERIFY_REPAIR_WITH_EVIDENCE:'用对应版本证据核验修复',USER_DECISION:'等待用户决定',RECHECK_REMOTE_STATUS:'查询远端实际状态',CONTINUE_FROM_PINNED_ARTIFACT:'从固定成果版本继续研究'}[x.next])}</small></li>`).join('')||'<li>没有待恢复事项。</li>'}</ul></details>`:'';
  const focusPanel=focus?`<section class="panel" id="focus"><span class="eyebrow">成果上下文</span><h2>${esc(focus.artifact.name)} · 版本 ${focus.artifact.version}</h2><p>固定校验值 ${esc(focus.artifact.sha256)}</p><p><a href="#${esc(focus.artifact.id)}">定位成果与续接操作</a></p><details open><summary>输入版本</summary><pre>${json(focus.inputs)}</pre></details><details open><summary>生成代码与环境</summary><pre>${json(focus.generatingRun??'外部资料，无生成计算')}</pre></details><details open><summary>批注、复核与问题生命周期</summary><pre>${json(focus.linkedRecords)}</pre></details>${focus.linkedRecordsTruncated?'<p>只显示最近 20 条关联记录摘要。完整文本可在对应记录中查看。</p>':''}</section>`:'';
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Science · 研究工作区</title><style>
  *{box-sizing:border-box}body{margin:0;background:#f5f5ef;color:#1d302c;font:15px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}aside{position:fixed;width:220px;inset:0 auto 0 0;background:#143a32;color:#dbe8df;padding:32px 22px}aside h1{font:32px Georgia,serif;letter-spacing:-1px;margin:0}aside p{font-size:12px;color:#9cb9ad}nav button{display:block;width:100%;text-align:left;margin:8px 0;background:transparent;color:inherit;border:0;padding:9px 12px;cursor:pointer;border-radius:6px}nav button:hover,nav button.active{background:#295044}main{margin-left:220px;padding:38px 5vw;max-width:1440px}.eyebrow{font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#71867d}.hero{display:flex;justify-content:space-between;align-items:end;border-bottom:1px solid #d3dad1;padding-bottom:25px}.hero h1{font-size:32px;font-weight:500;margin:4px 0}.hero p{color:#667970;margin:0}.sub{font-size:12px;color:#6b7e74}.stats{display:flex;gap:32px;margin:25px 0 32px}.stat b{font:32px Georgia,serif}.stat span{display:block;font-size:12px;color:#758078}#cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;align-items:start}article{background:#fff;border:1px solid #dce2d8;padding:24px;border-radius:10px;min-width:0;scroll-margin:20px}article:target{outline:2px solid #4f8972}h2{font-size:18px;font-weight:550;overflow-wrap:anywhere;margin:12px 0}.card-head{display:flex;justify-content:space-between;gap:10px}.badge{background:#f2ead2;color:#746132;font:10px/1.4 monospace;padding:4px 7px;border-radius:4px}.good{background:#e1eee3;color:#326341}.bad{background:#f6dfdc;color:#974b3c}pre{font:12px/1.6 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;max-height:320px;overflow:auto;background:#f6f7f2;padding:12px}img{max-width:100%;border:1px solid #e4e9df}a{color:#24715b}footer{font:10px monospace;color:#87958d;border-top:1px solid #eef0e9;margin-top:20px;padding-top:12px;overflow-wrap:anywhere}details{margin:14px 0}summary{cursor:pointer;color:#526c60;font-size:12px}form{margin:12px 0}input,textarea{font:inherit;width:100%;border:1px solid #d1dbd1;border-radius:5px;padding:8px;margin:4px 0}textarea{min-height:70px}button,.button{font:12px inherit;background:#285d49;color:white;border:0;padding:9px 14px;border-radius:5px;cursor:pointer;text-decoration:none}.empty{background:#e9eee3;padding:26px;border-radius:10px;grid-column:1/-1}.empty h2{margin-top:0}.rule{font-size:12px;color:#7c877d;margin:28px 0}@media(max-width:950px){#cards{grid-template-columns:1fr}aside{width:170px;padding:25px 16px}main{margin-left:170px;padding:30px 24px}}@media(max-width:600px){aside{position:static;width:auto}nav{display:flex;flex-wrap:wrap}nav button{width:auto}main{margin:0;padding:24px 16px}.hero{display:block}.stats{gap:25px}}
  .panel{background:#fff;border:1px solid #dce2d8;border-radius:10px;padding:20px;margin-bottom:22px;overflow-wrap:anywhere}.panel>summary{font-size:16px;color:#285d49}.kernel{border-top:1px solid #dce2d8;padding-top:8px}.kernel form{display:inline-block;margin-right:10px}.kernel form:has(textarea){display:block}table{width:100%;border-collapse:collapse;font-size:13px;table-layout:fixed}td,th{text-align:left;padding:7px;border-bottom:1px solid #edf0e9;overflow-wrap:anywhere}select{font:inherit;max-width:100%;padding:8px;border:1px solid #d1dbd1;background:#fff}.panel li{margin-bottom:12px}details:target{outline:2px solid #4f8972}</style><aside><h1>Science<span style="color:#a8c48e">.</span></h1><p>DEEPSEEK HARNESS<br>研究，计算，留有依据。</p><nav>${[['all','全部记录'],['artifact','成果与证据'],['run','计算记录'],['plan','研究计划'],['review','独立复核'],['finding','待解决问题'],['annotation','版本批注'],['memory','项目记忆'],['branch','研究分支'],['continuation','研究续接'],['remote-job','远程任务']].map(([k,v])=>`<button data-filter="${k}" class="${k==='all'?'active':''}">${v}</button>`).join('')}</nav></aside><main><header class="hero"><div><span class="eyebrow">Research workspace</span><h1>让研究过程可追溯</h1><p>成果、代码与证据，共同构成一次研究。</p></div><a class="button" href="?session=${encodeURIComponent(scope.session)}">刷新状态</a></header><div class="stats">${[['artifact','成果版本'],['run','计算记录'],['review','独立复核'],['finding','复核发现']].map(([k,v])=>`<div class="stat"><b>${count(k)}</b><span>${v}</span></div>`).join('')}</div>${focusPanel}${kernelPanel}${recoveryPanel}<div id="cards">${cards||'<div class="empty"><h2>从一个具体问题开始</h2><p>检索文献并整理证据 · 分析数据并生成图表 · 复核已有结论</p><p>在 DSH 中选择 Science，告诉助手你的研究问题和希望交付的文件。</p></div>'}</div><p class="rule">计算完成、方法复核和实验验证分别记录。复跑包包含实际代码；下载本身不代表复现成功。<br>工作区 ${esc(scope.root)}</p></main><script nonce="${nonce}">for(const d of document.querySelectorAll('details'))if(location.hash==='#'+d.id)d.open=true;for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{for(const x of document.querySelectorAll('[data-filter]'))x.classList.toggle('active',x===b);for(const c of document.querySelectorAll('[data-kind]'))c.hidden=b.dataset.filter!=='all'&&c.dataset.kind!==b.dataset.filter;};</script></html>`;
}
export function apply(ctx){
  const tokens=new Map();const service=ctx.scienceWorkbench;
  ctx.webServer.register({kind:'exact',path:'/science',async handler(req,res){
    try{
      if(!ctx.connection.authorizeIndex(req,res))return;
      res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','same-origin');
      const request=new URL(req.url,'http://localhost');const session=request.searchParams.get('session');
      if(!session){res.setHeader('Content-Type','text/html; charset=utf-8');res.end('<h1>Science 研究工作区</h1><p>在 Science 会话中调用 science_status，然后打开返回的工作区链接。</p>');return;}
      if(!ctx.sessions.get(session))await ctx.sessionController.resolveAgent(session);
      const scope=service.scope(session);const store=service.store;
      if(req.method==='POST'){
        const origin=req.headers.origin;if(!origin||new URL(origin).host!==req.headers.host)fail('SCIENCE_ORIGIN_DENIED');
        const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>256000)fail('SCIENCE_FORM_TOO_LARGE');chunks.push(chunk);}
        const data=new URLSearchParams(Buffer.concat(chunks).toString('utf8'));const token=tokens.get(session);
        if(!token||Date.now()-token.created>3600000||data.get('csrf')?.length!==token.value.length||!timingSafeEqual(Buffer.from(data.get('csrf')),Buffer.from(token.value)))fail('SCIENCE_CSRF_DENIED');
        const id=data.get('id');let destination=`/science?session=${encodeURIComponent(session)}`;
        if(data.get('action')?.startsWith('kernel-')&&!['python','r'].includes(id))fail('SCIENCE_LANGUAGE_INVALID');
        switch(data.get('action')){
          case 'plan-approve':store.decidePlan(scope,id,true);break;
          case 'plan-reject':store.decidePlan(scope,id,false);break;
          case 'memory-confirm':store.get(id,scope.project,'memory');store.update(id,scope.project,{text:bounded(data.get('text'),8000),status:'CONFIRMED'},'user');break;
          case 'memory-archive':store.get(id,scope.project,'memory');store.update(id,scope.project,{status:'ARCHIVED'},'user');break;
          case 'annotate':store.annotate(scope,{artifactId:id,sha256:data.get('sha256'),anchor:data.get('anchor'),text:data.get('text')});break;
          case 'continue':destination=(await service.continueFrom(scope,{artifactId:id,question:data.get('question'),mode:data.get('mode')})).workbench;break;
          case 'continuation-close':store.get(id,scope.project,'continuation');store.update(id,scope.project,{status:'CLOSED',closedBy:'user'},'user');break;
          case 'kernel-takeover':store.setKernelOwner(scope,id,'user');destination+='#kernels';break;
          case 'kernel-release':store.setKernelOwner(scope,id,'agent');destination+='#kernels';break;
          case 'kernel-interrupt':service.kernels.interrupt(scope,id);destination+='#kernels';break;
          case 'kernel-reset':service.active.get(`${scope.session}:${id}`)?.abort();await service.kernels.reset(scope,id);destination+='#kernels';break;
          case 'kernel-execute': {
            if(store.kernelOwner(scope,id)!=='user')fail('SCIENCE_TAKEOVER_REQUIRED');
            const split=name=>(data.get(name)??'').split(/[,\n]/).map(x=>x.trim()).filter(Boolean);
            await service.startRun(scope,ctx.fs,{language:id,code:bounded(data.get('code'),16000),inputs:split('inputs'),outputs:split('outputs'),planId:data.get('planId')||undefined,timeoutMs:120000,label:'用户接管计算'},'user');
            destination+='#kernels';break;
          }
          default:fail('SCIENCE_ACTION_UNKNOWN');
        }
        res.writeHead(303,{Location:destination});res.end();return;
      }
      if(req.method!=='GET'){res.writeHead(405).end();return;}
      if(request.searchParams.has('artifact')){
        const artifact=store.get(request.searchParams.get('artifact'),scope.project,'artifact');const preview=request.searchParams.has('preview')&&artifact.mediaType==='image/png';
        res.setHeader('Content-Type',preview?'image/png':'application/octet-stream');
        res.setHeader('Content-Disposition',`${preview?'inline':'attachment'}; filename="${artifact.id}${artifact.mediaType==='image/png'?'.png':''}"; filename*=UTF-8''${encodeURIComponent(artifact.name.split('/').at(-1)).replace(/'/g,'%27')}`);
        res.end(store.readBlob(artifact.sha256));return;
      }
      if(request.searchParams.has('reproduce')){res.setHeader('Content-Type','application/json');res.setHeader('Content-Disposition','attachment; filename="science-reproduction.json"');res.end(JSON.stringify(service.export(scope,request.searchParams.get('reproduce')),null,2));return;}
      const nonce=randomBytes(18).toString('base64');const csrf=randomBytes(24).toString('hex');tokens.set(session,{value:csrf,created:Date.now()});if(tokens.size>1000)tokens.delete(tokens.keys().next().value);
      res.setHeader('Content-Security-Policy',`default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-${nonce}'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'self'`);
      const kernels=['python','r'].map(language=>service.kernelStatus(scope,language));
      const focus=request.searchParams.has('focus')?store.artifactContext(scope,request.searchParams.get('focus')):null;
      res.setHeader('Content-Type','text/html; charset=utf-8');res.end(render(scope,store.list(scope.project,undefined,1000),csrf,nonce,{kernels,recovery:store.recovery(scope),focus}));
    }catch(error){res.writeHead(400,{'Content-Type':'text/plain; charset=utf-8'}).end(String(error.code??error.message).slice(0,300));}
  }});
}
