import { synthesisState } from './synthesis.mjs';
import { randomBytes } from 'node:crypto';
import { bounded, fail } from './store.mjs';
import { WorkspaceService } from './workspace/service.mjs';
import { workspaceHandler, validateCSRF } from './workspace/http.mjs';
import { workspaceAssets, workspaceMarkup } from './workspace/view.mjs';
import { ClassroomService } from './classroom/service.mjs';
import { PluginUpdater } from './updates/service.mjs';
import { runtimeHandler } from './runtime/http.mjs';
import { imageCanvasHandler } from './image-canvas-http.mjs';

export const name='science-workbench-view';
export const inject=['webServer','connection','scienceWorkbench','sessions','sessionController','fs','jobs','subprocess','sandbox','sandboxPolicy','llm','pluginManager','profileContext'];
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const json=value=>esc(JSON.stringify(value,null,2));
function badge(status){return `<span class="badge ${['COMPLETED','PASS','APPROVED','CONFIRMED','RESOLVED'].includes(status)?'good':['FAILED','FAIL','REJECTED'].includes(status)?'bad':''}">${esc(status)}</span>`;}
const labels={'figure-state':'参考图复现','figure-reference':'参考来源','figure-recipe':'FigureRecipe','figure-data-contract':'数据就绪度','figure-validation':'分层验证','figure-repair':'有界修复','figure-source-resolution':'数据源解析',source:'原始来源','evidence-span':'来源片段',claim:'科学结论','search-gap':'研究空白',synthesis:'固定版本报告','synthesis-check':'交付检查','search-log':'检索边界',artifact:'成果',run:'计算',plan:'计划',review:'复核',finding:'发现',annotation:'批注',memory:'记忆',branch:'研究分支',continuation:'研究续接','kernel-control':'内核控制','remote-job':'远程任务'};
export function render(scope,records,csrf,nonce,{kernels=[],recovery=null,focus=null,backends=[],dock=false,reviewerEnabled=true}={}){
  const count=kind=>records.filter(x=>x.kind===kind).length;
  const form=(action,id,fields,button)=>`<form method="post"><input type="hidden" name="csrf" value="${csrf}"><input type="hidden" name="action" value="${action}"><input type="hidden" name="id" value="${esc(id)}">${fields}<button>${button}</button></form>`;
  const cards=records.map(r=>{
    const setupState=r.kind==='compute-backend-request'?records.find(x=>x.kind==='compute-backend-setup'&&x.request_id===r.id):null;
    const approvedGrant=r.kind==='compute-grant-request'?records.find(x=>x.kind==='compute-grant'&&x.request_id===r.id):null;
    const displayStatus=setupState?.status==='READY'?'CONFIGURED':setupState?.status??(approvedGrant?'APPROVED':r.status);
    let content='';
    if(r.kind==='software-check') {
      content=`<p>执行器：${esc(r.environment.identity.path)} · ${esc(r.environment.version)}</p><p>${esc(r.status)}。未选择时不提交计算，不安装软件。</p><table><thead><tr><th>软件 / 已安装</th><th>官方稳定版 / 核验</th><th>选择</th></tr></thead><tbody>${r.software.map((v,i)=>`<tr><td>${esc(v.id)}<br>${esc(v.currentVersion)}</td><td>${esc(v.latestStable??'未核验')}<br>${esc(v.verification)}<br><a href="${esc(v.sourceURL)}">官方来源</a><br>${esc(v.checkedAt)}</td><td><select name="choice-${i}" form="decision-${esc(r.id)}"><option value="KEEP">保留当前版本</option><option value="UPDATE">使用已解析的新版</option><option value="SPECIFY">指定版本</option></select><input name="version-${i}" form="decision-${esc(r.id)}" placeholder="指定的精确版本"></td></tr>`).join('')}</tbody></table>`;
      if(r.session===scope.session)content+=`<form method="post" id="decision-${esc(r.id)}"><input type="hidden" name="csrf" value="${csrf}"><input type="hidden" name="action" value="version-decide"><input type="hidden" name="id" value="${esc(r.id)}"><button>保存我的版本选择</button></form><p class="sub">选择新版后需配置对应隔离环境；实际版本一致才允许运行。保存选择不会执行任务。</p>`;
    }
    else if(r.kind==='compute-grant-request'){
      content=`<p>项目内计算授权请求。授权与代码审查分别记录；批准前无执行权限。</p><pre>${json(r.terms)}</pre>`;
      if(r.session===scope.session&&!approvedGrant)content+=form('compute-grant-approve',r.id,'','授予所示项目范围');
    }
    else if(r.kind==='compute-grant'){
      content=`<p>计算范围已授予 ${esc(r.decidedBy)} · 截止 ${esc(r.terms.expires_at)}</p><p>绘图最多 ${r.terms.max_plot_seconds} 秒 · 无限分析 ${r.terms.unbounded_analysis?'允许':'不允许'} · 并发最多 ${r.terms.max_concurrent}</p><pre>${json(r.terms)}</pre>`+form('compute-grant-revoke',r.id,'<p>撤销后阻止新提交与传输，停止所属任务；取消和清理仍可进行。</p>','撤销授权并停止所属作业');
    }
    else if(r.kind==='compute-code'){
      content=`<p>${esc(r.language)} · ${esc(r.job_kind)} · ${esc(r.code_hash)}</p><pre>${esc(r.code)}</pre>`;
      if(!r.builtin)content+=form('compute-code-review',r.id,'<select name="jobKind"><option value="analysis">分析任务</option><option value="plot">绘图任务（最高 3600 秒）</option></select><p>记录你对这个固定代码版本的安全审查。此操作不授予执行权限，也不标记科学验证通过。</p>','记录代码安全审查');
    }
    else if(r.kind==='compute-revocation-control'){
      content=`<p>授权撤销 ${esc(r.status)} · 运行器确认 ${r.remote_acknowledged?'是':'待核实'} · 尝试 ${esc(r.attempts)}</p><p>只有已确认资源停止后才释放额度；待确认期间后端拒绝新提交。</p><pre>${json({grant_id:r.grant_id,error:r.error,next_attempt_at:r.next_attempt_at})}</pre>`;
      if(r.status!=='CONFIRMED')content+=form('compute-grant-revoke',r.grant_id,'','重试同步撤销并核实资源停止');
    }
    else if(r.kind==='compute-backend-request'){
      const setup=records.find(x=>x.kind==='compute-backend-setup'&&x.request_id===r.id);
      content=`<p>${esc(r.type)} / ${esc(r.alias??'')}</p>`;
      if(r.type==='ssh')content+=setup?.status==='READY'?`<p>SSH 已接入 · ${esc(setup.alias)} · ${esc(setup.backend_id)}。执行任务需要项目授权与代码审查。</p>`:
        form('compute-ssh-setup',r.id,`<label>本机 SSH 别名<input name="alias" value="${esc(setup?.alias??r.alias??'')}" required pattern="(?:[A-Za-z0-9_]|-){1,120}" placeholder="PI"></label><p>复用本机 ~/.ssh/config 与已有密钥或 ssh-agent，创建固定配置快照，连接服务器，在用户私有目录部署插件运行器并探测能力。保留严格主机密钥校验。此次仅授予 1 小时连接和探测权限。</p>${setup?.error?`<pre>${esc(setup.error)}</pre>`:''}`,'连接并部署 SSH 运行器');
      content+=`<details><summary>手动配置已有运行器</summary>`+form('compute-backend-configure',r.id,`<textarea name="configuration" required placeholder="可信后端 JSON 配置">${json({type:r.type,alias:r.alias,paid:false})}</textarea><p>填写已审核的配置快照、运行器和签名密钥引用。不填写私钥正文。</p>`,'登记可信后端配置')+'</details>';
    }
    else if(r.kind==='compute-backend-setup'){
      content=`<p>SSH ${esc(r.alias)} · ${esc(r.backend_id)} · ${esc(r.status)}</p><pre>${json(r.error??r.capabilities??{})}</pre>`;
    }
    else if(r.kind==='compute-job'){
      content=`<p>${esc(r.backend_id)} · ${esc(r.remote_id??'远端提交尚未确认')}</p><p>監控 ${esc(r.health?.status??'PENDING')} · 最长检查间隔 ${r.health_interval_seconds} 秒 · 科学审查 ${esc(r.scientific_review)}</p><pre>${json({observation:r.observation,health:r.health,reservation:r.reservation,outputs:r.outputs,error:r.error})}</pre>`+form('compute-job-cancel',r.id,'','请求取消并核实终止');
    }
    else if(r.kind==='version-decision'){content=`<p>${esc(r.status)} · ${esc(r.source)}</p><pre>${json(r.choices)}</pre>`;if(r.status==='ENVIRONMENT_REQUIRED'&&r.session===scope.session)content+=form('version-activate',r.id,'<input name="executable" required placeholder="所选版本隔离环境的解释器绝对路径"><input name="rLibrary" placeholder="R library 绝对路径（可选）"><p>验证全部版本后建立新的受管理计算上下文，保留旧内核与环境。</p>','验证并使用选定环境');}
    else if(r.kind==='plot-spec') {
      const revision=records.find(v=>v.id===r.currentRevisionId),figure=records.find(v=>v.id===(revision?.previewArtifactId??revision?.figureArtifactId));
      content=`<p>${esc(r.language)} / ${esc(r.type)} · ${r.schema.parameters.length} 个显式参数 · sequence ${r.sequence}</p>${figure?.mediaType==='image/png'?`<img src="?session=${encodeURIComponent(scope.session)}&artifact=${encodeURIComponent(figure.id)}&preview=1" alt="${esc(r.title)}">`:''}<p><a class="button" href="?session=${encodeURIComponent(scope.session)}&plotOpen=1">打开 Shiny 图形调参</a></p><p>分析复核 ${esc(r.reviewStatus)} · 视觉审查 ${esc(r.visualInspection)}</p><details><summary>参数、重算范围与历史版本</summary><pre>${json(r)}</pre></details>`;
    }
    else if(r.kind==='figure-state') {
      const recipe=records.find(x=>x.id===r.recipeId),contract=records.find(x=>x.id===r.contractId),ref=records.find(x=>x.id===r.referenceId),validation=records.find(x=>x.id===r.validationId),plots=records.filter(x=>x.kind==='plot-spec'&&x.figureId===r.id);
      const current=validation&&validation.recipeId===r.recipeId&&validation.targets.length===plots.length&&validation.targets.every(t=>plots.some(p=>p.id===t.plotId&&p.currentRevisionId===t.revisionId&&p.sequence===t.sequence));
      content=`<p>${esc(recipe?.reconstructionMode)} · 数据就绪 ${contract?.readinessPercent??0}% · ${esc(contract?.status??'DATA_MISSING')}</p><p>重建 ${r.attempts}/${r.maxAttempts} 次 · 视觉检查 NOT_RUN</p><p>${(recipe?.panels??[]).map(p=>`${esc(p.label)} / ${esc(p.plotFamily)} / ${esc(p.confidence)}`).join(' · ')}</p><p>科学（声明配方/数值） ${esc(current?validation.scientific.status:'NOT_RUN')} · 结构 ${esc(current?validation.structural.status:'NOT_RUN')} · 视觉 NOT_RUN${validation&&!current?' · 旧验证保留，不迁移':''}</p><p><a href="#${esc(ref?.id)}">参考来源</a> · <a href="#${esc(recipe?.id)}">固定配方</a> · <a href="#${esc(contract?.id)}">数据契约</a> · <a href="?session=${encodeURIComponent(scope.session)}&plotOpen=1">打开 Shiny 参考/复现比较与调参</a></p><details><summary>缺失数据与歧义</summary><pre>${json(contract?.panels)}</pre></details>`;
    }
    else if(r.kind==='source')content=`<p>${esc(r.publicationIdentity.title)}</p><p class="sub">${esc(r.retrievedLevel)} · 获取全文不代表已通读</p><p><a href="#${esc(r.rawArtifactId)}">原始响应</a> · <a href="#${esc(r.normalizedTextArtifactId)}">固定文本</a></p><details><summary>身份、解析和来源详情</summary><pre>${json(r)}</pre></details>`;
    else if(r.kind==='evidence-span')content=`<p>来源片段已绑定 · 语义支持需另行复核</p><blockquote>${esc(r.quote)}</blockquote><p><a href="#${esc(r.sourceId)}">来源</a> · <a href="#${esc(r.textArtifactId)}">文本版本</a></p><details><summary>位置与校验</summary><pre>${json(r)}</pre></details>`;
    else if(r.kind==='claim')content=`<p>${esc(r.text)}</p><p class="sub">${esc(r.claimType)} · 版本 ${r.revision} · 作者登记</p><p>${r.evidenceLinks.map(l=>`<a href="#${esc(l.spanId)}">${esc(l.relation)} · ${esc(l.scopeRelation)}</a>`).join(' · ')}</p><details><summary>实体、干预与测量范围</summary><pre>${json(r.scope)}</pre></details>`;
    else if(r.kind==='search-gap')content=`<p>候选空白 · 尚需既有工作反证检查</p><p>${esc(r.proposedNovelty)}</p><p>${r.searchLogIds.map(id=>`<a href="#${esc(id)}">检索边界</a>`).join(' · ')}</p><details><summary>已知工作与未解问题</summary><pre>${json(r)}</pre></details>`;
    else if(r.kind==='synthesis') {
      const state=r.derivedState??{workflowStatus:'DRAFT',semanticReview:'NOT_RUN',evidenceStatus:'UNREVIEWED',scopeCoverage:{assessed:0,total:r.claimIds.length}};
      content=`<p>固定版本 ${r.revision} · ${state.workflowStatus==='FINALIZED'?'已固定交付':'草稿'}</p><p>${state.semanticReview==='NOT_RUN'?'语义复核未运行':`已复核 ${state.scopeCoverage.assessed}/${state.scopeCoverage.total} 条`} · ${esc(state.evidenceStatus)}</p><p><a href="?session=${encodeURIComponent(scope.session)}&artifact=${encodeURIComponent(r.reportArtifactId)}">下载正文</a> · <a href="#${esc(r.manifestArtifactId)}">固定依赖清单</a></p><p>关键来源：${r.dependencies.filter(d=>d.kind==='source').map(d=>`<a href="#${esc(d.id)}">来源</a>`).join(' · ')||'无文献来源'}</p><p>待解决问题：${state.issues?.map(id=>`<a href="#${esc(id)}">问题</a>`).join(' · ')||'请查看实际复核范围'}</p><details><summary>结论与版本详情（旧复核不迁移）</summary><pre>${json({...r,derivedState:state})}</pre></details>`;
    }
    else if(r.kind==='artifact'){
      const editable=records.some(v=>v.kind==='plot-revision'&&[v.figureArtifactId,v.previewArtifactId].includes(r.id));
      const href=`?session=${encodeURIComponent(scope.session)}&artifact=${encodeURIComponent(r.id)}`;
      content=`<p class="sub">版本 ${r.version} · ${esc(r.mediaType)} · ${r.bytes.toLocaleString()} bytes</p>${r.mediaType==='image/png'?`<a href="${href}"><img loading="lazy" alt="${esc(r.name)}" src="${href}&preview=1"></a>`:''}<p><a href="${href}">下载此版本</a>${r.mediaType.startsWith('image/')?` · <a href="/science/canvas?session=${encodeURIComponent(scope.session)}&artifact=${encodeURIComponent(r.id)}">画布批注与 Shiny 实时修图</a>`:editable?` · <a href="?session=${encodeURIComponent(scope.session)}&plotOpen=1">调整参数</a>`:''}</p><p>输入：${(r.inputs??[]).map(id=>`<a href="#${esc(id)}">${esc(id.slice(0,20))}</a>`).join(' · ')||'未声明'}</p><details><summary>来源与校验值</summary><pre>${json({sha256:r.sha256,source:r.source,runId:r.runId,dependencyCapture:r.dependencyCapture})}</pre></details>`;
      content+=`<a href="?session=${encodeURIComponent(scope.session)}&focus=${encodeURIComponent(r.id)}#focus">查看证据、生成代码与审查</a><details><summary>从此版本继续研究</summary>${form('continue',r.id,'<textarea name="question" placeholder="基于这个成果，下一步研究什么？" required maxlength="4000"></textarea><select name="mode"><option value="current">在当前会话继续</option><option value="fork">从当前会话分支继续</option></select><p class="sub">分支保留会话历史和此版本引用，使用新内核；工作区文件共享。此操作不自动发起模型请求。</p>','建立研究续接')}</details>`;
      content+=form('compute-data-label',r.id,'<select name="label"><option value="UNKNOWN">来源未确定</option><option value="PUBLIC">公开数据</option><option value="SYNTHETIC">模拟数据</option><option value="PRIVATE">非公开数据</option></select><input name="sourceRef" required placeholder="数据来源 URL 或模拟数据生成说明"><p>标签仅由你确定；UNKNOWN 和 PRIVATE 不进入个人 Colab。</p>','记录可信数据来源');
      content+=form('annotate',r.id,`<input type="hidden" name="sha256" value="${r.sha256}"><input name="anchor" placeholder="页码、行号或图中位置" required><textarea name="text" placeholder="对此版本的批注" required maxlength="8000"></textarea>`,'添加批注');
      if(r.status==='STALE_INPUT')content+=`<p>STALE_INPUT · 上游已有更新版本：${(r.staleInputs??[]).map(a=>`<a href="#${esc(a.latestId)}">${esc(a.name)} v${a.version} → v${a.latestVersion}</a>`).join(' · ')}。此成果仍绑定原输入。</p>`;
      if(r.storage?.kind==='external')content+='<p>外部哈希引用 · 原文件未复制入证据库；下载内容为引用清单。使用前校验完整文件。</p>';
      content+=reviewerEnabled?form('review',r.id,'<textarea name="question" maxlength="8000" placeholder="复核重点（可选）：方法、统计设计、结论与证据"></textarea><p class="sub">复核此固定版本；沿用已配置的模型、预算和数据上传授权。</p>','提交独立复核'):'<p>独立复核未启用。</p>';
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
    return `<article id="${esc(r.id)}" data-kind="${r.kind}"><div class="card-head"><span class="eyebrow">${labels[r.kind]??esc(r.kind)}</span>${badge(r.verdict??displayStatus??'SAVED')}</div><h2>${esc(r.name??r.title??r.question??r.id)}</h2>${content}<footer>${esc(r.id)} · ${esc(r.created)}</footer></article>`;
  }).join('');
  const kernelPanel=`<details class="panel" id="kernels"><summary>计算状态与用户接管</summary><p class="sub">变量表来自最近完成的单元。接管会阻止助手提交新计算；正在运行的计算可单独中断。</p>${kernels.map(k=>`<section class="kernel" data-language="${k.language}"><h2>${esc(k.language)} · ${badge(k.status)} · ${k.owner==='user'?'用户接管中':'助手可使用'}</h2><p class="sub">已执行 ${k.cells} 个单元 · ${esc(k.generation??'尚未启动')}</p><table><thead><tr><th>变量</th><th>类型</th><th>长度 / 值</th></tr></thead><tbody>${(k.namespace?.items??[]).map(v=>`<tr><td>${esc(v.name)}</td><td>${esc(v.type)}</td><td>${esc(v.preview??v.length??'—')}</td></tr>`).join('')||'<tr><td colspan="3">尚无变量快照</td></tr>'}</tbody></table>${k.namespace?.truncated?'<p>只显示前 100 个变量。</p>':''}${form(k.owner==='user'?'kernel-release':'kernel-takeover',k.language,'',k.owner==='user'?'交还助手':'接管此内核')}${k.language==='python'?form('kernel-interrupt',k.language,'','软中断当前计算'):''}${form('kernel-reset',k.language,'','终止并清空变量')}${k.owner==='user'?form('kernel-execute',k.language,'<textarea name="code" placeholder="输入要在此内核执行的代码" required maxlength="16000"></textarea><input name="inputs" placeholder="输入成果 ID，用逗号分隔"><input name="outputs" placeholder="输出相对路径，用逗号分隔"><input name="packages" placeholder="直接使用的软件包名，逗号分隔"><input name="checkId" placeholder="版本检查 ID（可选）"><input name="planId" placeholder="需要授权时填写计划 ID"><p class="sub">本次最多运行 120 秒，代码、执行者和输出写入记录。</p>','运行我的代码'):''}</section>`).join('')}</details>`;
  const backendPanel=`<details class="panel"><summary>计算后端与能力证据</summary>${form('compute-ssh-add','',`<label>接入服务器<input name="alias" required pattern="(?:[A-Za-z0-9_]|-){1,120}" placeholder="本机 SSH 别名，例如 PI"></label><p>使用本地 SSH 配置连接并部署运行器；仅授予 1 小时连接和探测权限。密钥由本机 OpenSSH 使用。</p>`,'接入 SSH 服务器')}${backends.map(b=>`<p>${esc(b.name)} · ${esc(b.type)} · ${esc(b.id)} · ${esc(b.status)}</p><pre>${json(b.capabilities)}</pre>${b.type==='colab'?form('compute-backend-connect',b.id,'<p>由你的本机浏览器登录并连接官方 Colab MCP；需要已有 connect 授权。连接不授予执行权限。</p>','通过本机浏览器连接'):''}`).join('')}</details>`;
  const recoveryPanel=recovery?`<details class="panel" id="recovery"><summary>任务账本 · ${recovery.items.length}${recovery.truncated?'+':''} 项待处理</summary><p class="sub">事件位置 ${recovery.cursor}。恢复时先核对记录与证据；中断任务不会自动重跑，远端状态需要重新查询。</p><ul>${recovery.items.map(x=>`<li><a href="?session=${encodeURIComponent(x.session)}#${encodeURIComponent(x.id)}">${esc(x.label??x.id)}</a> · ${badge(x.status)}<br><small>${esc({INSPECT_CODE_AND_OUTPUTS_BEFORE_REPLAY:'检查代码和已生成输出，再决定是否复跑',RECHECK_REVIEW_RESULT:'核对复核是否已有结果',VERIFY_REPAIR_WITH_EVIDENCE:'用对应版本证据核验修复',USER_DECISION:'等待用户决定',RECONCILE_MANAGED_JOB_NO_RESUBMIT:'核实受管作业，禁止重复提交',RECHECK_REMOTE_STATUS:'查询远端实际状态',CONTINUE_FROM_PINNED_ARTIFACT:'从固定成果版本继续研究',FINALIZE_FIXED_REPORT_WITH_ACCURATE_REVIEW_STATUS:'固定报告并确认实际复核状态'}[x.next])}</small></li>`).join('')||'<li>没有待恢复事项。</li>'}</ul></details>`:'';
  const focusPanel=focus?`<section class="panel" id="focus"><span class="eyebrow">成果上下文</span><h2>${esc(focus.artifact.name)} · 版本 ${focus.artifact.version}</h2><p>固定校验值 ${esc(focus.artifact.sha256)}</p><p><a href="#${esc(focus.artifact.id)}">定位成果与续接操作</a></p><details open><summary>输入版本</summary><pre>${json(focus.inputs)}</pre></details><details open><summary>生成代码与环境</summary><pre>${json(focus.generatingRun??focus.generatingCompute??'外部资料，无生成计算')}</pre></details>${focus.runtimeProvenance?`<details open><summary>运行链路</summary><p>当前会话中的模型、工具与受管作业记录。</p>${focus.runtimeProvenance.runs.length?focus.runtimeProvenance.runs.map(r=>`<p><a href="${esc(r.chain)}">${esc(r.runId)}</a> · ${esc(r.role)} · ${esc(r.status)}</p>`).join(''):'<p>当前会话中没有捕获到该成果的运行链路。</p>'}</details>`:''}<details open><summary>批注、复核与问题生命周期</summary><pre>${json(focus.linkedRecords)}</pre></details>${focus.linkedRecordsTruncated?'<p>只显示最近 20 条关联记录摘要。完整文本可在对应记录中查看。</p>':''}</section>`:'';
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Science · 研究工作区</title>${workspaceAssets(nonce)}<link rel="stylesheet" href="/science/workspace/workspace-page.css"><body data-science-session="${esc(scope.session)}" class="${dock?'workspace-dock':''}"><aside><h1>Science<span>.</span></h1><p>DEEPSEEK HARNESS<br>研究，计算，留有依据。</p><nav>${[['all','全部记录'],['source','来源'],['claim','科学结论'],['search-gap','研究空白'],['synthesis','固定版本报告'],['plot-spec','图形库'],['software-check','软件版本选择'],['workflow','研究工作流'],['review-schedule','自动复核状态'],['artifact','成果与证据'],['run','计算记录'],['plan','研究计划'],['review','独立复核'],['finding','待解决问题'],['annotation','版本批注'],['memory','项目记忆'],['branch','研究分支'],['continuation','研究续接'],['compute-job','受管作业'],['compute-grant-request','授权申请'],['compute-grant','项目计算授权'],['compute-code','代码审查'],['remote-job','历史远程记录']].map(([k,v])=>`<button data-filter="${k}" class="${k==='all'?'active':''}">${v}</button>`).join('')}</nav></aside><main><header class="hero"><div><span class="eyebrow">Research workspace</span><h1>让研究过程可追溯</h1><p>成果、代码与证据，共同构成一次研究。</p></div><a class="button" href="?session=${encodeURIComponent(scope.session)}">刷新状态</a></header><div class="stats">${[['artifact','成果版本'],['run','计算记录'],['review','独立复核'],['finding','复核发现']].map(([k,v])=>`<div class="stat"><b>${count(k)}</b><span>${v}</span></div>`).join('')}</div>${focusPanel}${backendPanel}${kernelPanel}${recoveryPanel}<div id="cards">${cards||'<div class="empty"><h2>从一个具体问题开始</h2><p>检索文献并整理证据 · 分析数据并生成图表 · 复核已有结论</p><p>在 DSH 中选择 Science，告诉助手你的研究问题和希望交付的文件。</p></div>'}</div><p class="rule">计算完成、方法复核和实验验证分别记录。复跑包包含实际代码；下载本身不代表复现成功。<br>工作区 ${esc(scope.root)}</p></main>${workspaceMarkup(scope,csrf)}<script type="module" nonce="${nonce}" src="/science/workspace/science-forms.js"></script><script nonce="${nonce}">for(const d of document.querySelectorAll('details'))if(location.hash==='#'+d.id)d.open=true;for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{for(const x of document.querySelectorAll('[data-filter]'))x.classList.toggle('active',x===b);for(const c of document.querySelectorAll('[data-kind]'))c.hidden=b.dataset.filter!=='all'&&c.dataset.kind!==b.dataset.filter;};</script></html>`;
}
export function apply(ctx){
  const tokens=new Map();const service=ctx.scienceWorkbench;
  const workspace=new WorkspaceService(ctx,service);
  ctx.effect(()=>()=>workspace.close());
  const classroom=new ClassroomService(ctx,service);
  ctx.effect(()=>()=>classroom.close());
  const updater=new PluginUpdater(ctx);
  ctx.provide?.('sciencePluginUpdater',updater);
  ctx.effect(()=>()=>updater.close());
  // Route disposers must follow the UI fiber across disable, reload and failed activation.
  ctx.effect(()=>ctx.webServer.register({kind:'prefix',path:'/science/plots',handler:(req,res)=>service.plots.shiny.proxy(req,res)}));
  ctx.effect(()=>ctx.webServer.register({kind:'prefix',path:'/science/canvas',handler:imageCanvasHandler(ctx,service)}));
  if(service.runtime)ctx.effect(()=>ctx.webServer.register({kind:'prefix',path:'/science/runtime',handler:runtimeHandler(ctx,service)}));
  ctx.effect(()=>ctx.webServer.register({kind:'prefix',path:'/science/workspace',handler:workspaceHandler(ctx,service,workspace,tokens,classroom,updater)}));
  ctx.effect(()=>ctx.webServer.register({kind:'exact',path:'/science',async handler(req,res){
    let recoveryURL='/science';
    try{
      if(!ctx.connection.authorizeIndex(req,res))return;
      res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','same-origin');
      const request=new URL(req.url,'http://localhost');const session=request.searchParams.get('session');
      if(!session){res.setHeader('Content-Type','text/html; charset=utf-8');res.end('<h1>Science 研究工作区</h1><p>在 Science 会话中调用 science_status，然后打开返回的工作区链接。</p>');return;}
      if(!ctx.sessions.get(session))await ctx.sessionController.resolveAgent(session);
      const scope=service.scope(session);const store=service.store;
      recoveryURL='/science?'+new URLSearchParams({session});
      if(req.method==='POST'){
        const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>256000)fail('SCIENCE_FORM_TOO_LARGE');chunks.push(chunk);}
        const data=new URLSearchParams(Buffer.concat(chunks).toString('utf8'));const token=tokens.get(session);
        if(data.get('id'))recoveryURL+='#'+encodeURIComponent(data.get('id').slice(0,160));
        validateCSRF(req,data.get('csrf'),token,ctx.connection);
        const id=data.get('id');let destination=`/science?session=${encodeURIComponent(session)}`;
        if(data.get('action')?.startsWith('kernel-')&&!['python','r'].includes(id))fail('SCIENCE_LANGUAGE_INVALID');
        switch(data.get('action')){
          case 'version-activate':{const decision=service.versions.scoped(scope,id,'version-decision'),check=service.versions.scoped(scope,decision.checkId??service.store.all(scope.project,'user-request-check-link').find(r=>r.decisionId===decision.id)?.checkId,'software-check'),backend=service.compute.backend(check.environment.backend_id??'compute-backend-local');service.compute.requireOperation(scope,backend.id,'probe');await service.compute.versionPolicy(backend).activate(scope,{decisionId:id,executable:data.get('executable'),rLibrary:data.get('rLibrary')||undefined},{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});break;}
          case 'version-decide': {
            const check=service.versions.scoped(scope,id,'software-check');
            service.compute.versionPolicy(service.compute.backend(check.environment.backend_id??'compute-backend-local')).decide(scope,{checkId:id,choices:check.software.map((v,i)=>({id:v.id,action:data.get('choice-'+i),version:data.get('version-'+i)}))},{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});destination+='#'+encodeURIComponent(id);break;
          }
          case 'compute-grant-approve':service.compute.approveGrant(scope,id,{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});break;
          case 'compute-grant-revoke':await service.compute.revokeGrant(scope,id,{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});break;
          case 'compute-code-review':service.compute.reviewCode(scope,id,{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'},data.get('jobKind'));break;
          case 'compute-backend-configure':service.compute.configureBackend(scope,id,JSON.parse(data.get('configuration')),{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});break;
          case 'compute-ssh-setup':await service.compute.setupSSH(scope,id,{alias:data.get('alias')},{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});break;
          case 'compute-ssh-add':{const alias=data.get('alias');const request=service.compute.requestBackend(scope,{type:'ssh',name:alias,alias});await service.compute.setupSSH(scope,request.id,{alias},{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'});break;}
          case 'compute-data-label':service.compute.labelData(scope,id,data.get('label'),{actor:'user',identity:'authenticated-host-operator',source:'AUTHENTICATED_BROWSER'},data.get('sourceRef'));break;
          case 'compute-backend-connect':await service.compute.connectBrowser(scope,id);break;
          case 'compute-job-cancel':await service.compute.cancel(scope,id);break;
          case 'plan-approve':store.decidePlan(scope,id,true);break;
          case 'plan-reject':store.decidePlan(scope,id,false);break;
          case 'memory-confirm':store.get(id,scope.project,'memory');store.update(id,scope.project,{text:bounded(data.get('text'),8000),status:'CONFIRMED'},'user');break;
          case 'memory-archive':store.get(id,scope.project,'memory');store.update(id,scope.project,{status:'ARCHIVED'},'user');break;
          case 'annotate':store.annotate(scope,{artifactId:id,sha256:data.get('sha256'),anchor:data.get('anchor'),text:data.get('text')});break;
          case 'review':{store.get(id,scope.project,'artifact');const result=await service.review(scope,{artifactIds:[id],question:bounded(data.get('question')||'Check support for conclusions, method, statistics and provenance.',8000)});destination+='#'+encodeURIComponent(result.id);break;}
          case 'continue':destination=(await service.continueFrom(scope,{artifactId:id,question:data.get('question'),mode:data.get('mode')})).workbench;break;
          case 'continuation-close':store.get(id,scope.project,'continuation');store.update(id,scope.project,{status:'CLOSED',closedBy:'user'},'user');break;
          case 'kernel-takeover':store.setKernelOwner(scope,id,'user');destination+='#kernels';break;
          case 'kernel-release':store.setKernelOwner(scope,id,'agent');destination+='#kernels';break;
          case 'kernel-interrupt':service.kernels.interrupt(scope,id);destination+='#kernels';break;
          case 'kernel-reset':service.active.get(`${scope.session}:${id}`)?.abort();await service.kernels.reset(scope,id);destination+='#kernels';break;
          case 'kernel-execute': {
            if(store.kernelOwner(scope,id)!=='user')fail('SCIENCE_TAKEOVER_REQUIRED');
            const split=name=>(data.get(name)??'').split(/[,\n]/).map(x=>x.trim()).filter(Boolean);
            await service.startRun(scope,ctx.fs,{language:id,code:bounded(data.get('code'),16000),inputs:split('inputs'),outputs:split('outputs'),packages:split('packages'),checkId:data.get('checkId')||undefined,planId:data.get('planId')||undefined,timeoutMs:120000,label:'用户接管计算'},'user');
            destination+='#kernels';break;
          }
          default:fail('SCIENCE_ACTION_UNKNOWN');
        }
        res.writeHead(303,{Location:destination});res.end();return;
      }
      if(req.method!=='GET'){res.writeHead(405).end();return;}
      if(request.searchParams.has('plotOpen')){const editor=await service.plots.shiny.open(scope);res.writeHead(303,{Location:editor.url});res.end();return;}
      if(request.searchParams.has('artifact')){
        const artifact=store.get(request.searchParams.get('artifact'),scope.project,'artifact');const preview=request.searchParams.has('preview')&&artifact.mediaType==='image/png';
        if(artifact.storage?.kind==='external'){store.verifyArtifact(artifact);res.setHeader('Content-Type','application/json');res.setHeader('Content-Disposition','attachment; filename="science-external-reference.json"');res.end(JSON.stringify({format:'science-external-reference/1',artifact,availability:'REQUIRES_ORIGINAL_FILE_AND_HASH_VERIFICATION'},null,2));return;}
        res.setHeader('Content-Type',preview?'image/png':'application/octet-stream');
        res.setHeader('Content-Disposition',`${preview?'inline':'attachment'}; filename="${artifact.id}${artifact.mediaType==='image/png'?'.png':''}"; filename*=UTF-8''${encodeURIComponent(artifact.name.split('/').at(-1)).replace(/'/g,'%27')}`);
        res.end(store.readBlob(artifact.sha256));return;
      }
      if(request.searchParams.has('reproduce')){res.setHeader('Content-Type','application/json');res.setHeader('Content-Disposition','attachment; filename="science-reproduction.json"');res.end(JSON.stringify(service.export(scope,request.searchParams.get('reproduce')),null,2));return;}
      const nonce=randomBytes(18).toString('base64');const previous=tokens.get(session);
      const csrf=previous&&Date.now()-previous.created<3600000?previous.value:randomBytes(24).toString('hex');
      if(csrf!==previous?.value)tokens.set(session,{value:csrf,created:Date.now()});if(tokens.size>1000)tokens.delete(tokens.keys().next().value);
      if(request.searchParams.get('csrf')==='1'){res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify({csrf}));return;}
      res.setHeader('Content-Security-Policy',`default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'nonce-${nonce}' 'strict-dynamic'; worker-src 'self'; connect-src 'self'; img-src 'self' blob:; font-src 'self' blob:; form-action 'self'; base-uri 'none'; frame-ancestors 'self'`);
      const kernels=['python','r'].map(language=>service.kernelStatus(scope,language));
      const focusId=request.searchParams.get('focus');
      const focus=focusId?(service.artifactContext?.(scope,focusId)??store.artifactContext(scope,focusId)):null;
      const freshness=store.artifactFreshness(scope.project);
      res.setHeader('Content-Type','text/html; charset=utf-8');res.end(render(scope,store.list(scope.project,undefined,1000).map(r=>r.kind==='synthesis'?{...r,derivedState:synthesisState(store,scope,r)}:r.kind==='artifact'?{...r,...freshness.get(r.id)}:r),csrf,nonce,{kernels,backends:service.compute.list(),recovery:store.recovery(scope),focus,dock:request.searchParams.get('dock')==='1',reviewerEnabled:service.config?.reviewerEnabled!==false}));
    }catch(error){
      if((error.code??error.message)==='SCIENCE_CSRF_DENIED'){
        res.setHeader('Content-Security-Policy',"default-src 'none'; base-uri 'none'; frame-ancestors 'self'");
        res.writeHead(403,{'Content-Type':'text/html; charset=utf-8'}).end(`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>选择尚未保存</title><h1>页面已过期，选择尚未保存</h1><p>请重新打开确认卡，再点击“保存我的版本选择”。</p><p><a href="${esc(recoveryURL)}">重新打开确认卡</a></p><p>SCIENCE_CSRF_DENIED</p></html>`);return;
      }
      res.writeHead(400,{'Content-Type':'text/plain; charset=utf-8'}).end(String(error.code??error.message).slice(0,300));
    }
  }}));
}
