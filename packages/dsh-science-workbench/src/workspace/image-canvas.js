const $=id=>document.getElementById(id),session=document.body.dataset.session,artifactId=document.body.dataset.artifact;
const query=new URLSearchParams({session,artifact:artifactId}),endpoint='/science/canvas';
let context,region=null,start=null,selected=new Set(),saving=false,redrawKey=null;
const message=text=>{$('status').textContent=text;};
const post=async(action,extra={})=>{
  const response=await fetch(endpoint+'/action?'+query,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,artifactId,sha256:context.artifact.sha256,csrf:context.csrf,...extra})});
  const value=await response.json();if(!response.ok)throw Error(value.error??'REQUEST_FAILED');return value;
};
const node=(name,text)=>{const n=document.createElement(name);if(text!==undefined)n.textContent=text;return n;};
function overlay(){
  $('overlay').replaceChildren();
  const draw=(r,label,color)=>{
    if(!r)return;const el=document.createElementNS('http://www.w3.org/2000/svg',r.type==='point'?'circle':'rect');
    const fields=r.type==='point'?{cx:r.x,cy:r.y,r:.008}:{x:r.x,y:r.y,width:r.width,height:r.height};
    for(const [key,value]of Object.entries({...fields,fill:color+'22',stroke:color,'stroke-width':.003}))el.setAttribute(key,value);
    const title=document.createElementNS('http://www.w3.org/2000/svg','title');title.textContent=label;el.append(title);$('overlay').append(el);
  };
  for(const [i,a]of context?.annotations.entries()??[])try{draw(JSON.parse(a.anchor),`${i+1}: ${a.text}`,'#c45b25');}catch{}
  draw(region,'当前选区','#2667bd');
}
async function refresh(){
  const response=await fetch(endpoint+'/context?'+query,{credentials:'same-origin'});if(!response.ok)throw Error((await response.json()).error);
  context=await response.json();$('identity').textContent=context.artifact.name+' · SHA256 '+context.artifact.sha256.slice(0,16);
  if(!$('image').src)$('image').src=endpoint+'/image?'+query;
  $('download').href='/science?'+new URLSearchParams({session,artifact:artifactId});
  $('provenance').href='/science?'+new URLSearchParams({session,focus:artifactId})+'#focus';
  $('annotations').replaceChildren();
  context.annotations.forEach((a,i)=>{const li=node('li'),label=node('label'),check=node('input');check.type='checkbox';check.checked=selected.has(a.id);check.onchange=()=>{if(check.checked)selected.add(a.id);else selected.delete(a.id);redrawKey=null;};label.append(check,node('span',`${i+1}. ${a.text}`));li.append(label);$('annotations').append(li);});
  $('requests').replaceChildren();
  for(const r of context.requests){const div=node('div',r.status+' · '+r.id);div.className='request';for(const id of r.outputs??[]){const a=node('a','打开新图片');a.href=endpoint+'?'+new URLSearchParams({session,artifact:id});div.append(document.createElement('br'),a);}$('requests').append(div);}
  $('compare').disabled=!context.recipe?.referenceArtifactId;
  if(context.recipe?.referenceArtifactId&&!$('reference').dataset.loaded){
    const image=new Image();image.onload=()=>{const c=context.recipe.referenceCrop??{x:0,y:0,width:1,height:1},canvas=$('reference');canvas.width=Math.round(image.naturalWidth*c.width);canvas.height=Math.round(image.naturalHeight*c.height);canvas.getContext('2d').drawImage(image,c.x*image.naturalWidth,c.y*image.naturalHeight,canvas.width,canvas.height,0,0,canvas.width,canvas.height);canvas.dataset.loaded='1';$('reference-note').textContent='参考 SHA256 '+context.recipe.referenceHash+'；裁切仅用于对照。';};
    image.src=endpoint+'/image?'+new URLSearchParams({session,artifact:context.recipe.referenceArtifactId});
  }
  overlay();return context;
}
const position=event=>{const rect=$('overlay').getBoundingClientRect();return {x:Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),y:Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height))};};
$('overlay').onpointerdown=event=>{start=position(event);$('overlay').setPointerCapture(event.pointerId);region={type:'point',...start};overlay();};
$('overlay').onpointermove=event=>{if(!start||$('mode').value==='point')return;const p=position(event);region={type:'rectangle',x:Math.min(p.x,start.x),y:Math.min(p.y,start.y),width:Math.abs(p.x-start.x),height:Math.abs(p.y-start.y)};overlay();};
$('overlay').onpointerup=()=>{if(region?.type==='rectangle'&&(region.width<.001||region.height<.001))region={type:'point',...start};start=null;overlay();};
$('reset-region').onclick=()=>{region=null;overlay();};
$('zoom').oninput=()=>{$('surface').style.width=$('zoom').value+'%';$('zoom-value').textContent=$('zoom').value+'%';};
$('compare').onchange=()=>{$('reference-pane').hidden=!$('compare').checked;$('comparison').classList.toggle('comparing',$('compare').checked);};
$('save').onclick=async()=>{
  if(saving)return;if(!region||!$('annotation').value.trim()){message('请先选择图片位置并填写批注。');return;}
  saving=true;$('save').disabled=true;try{const a=await post('annotate',{region,text:$('annotation').value});selected.add(a.id);$('annotation').value='';region=null;redrawKey=null;await refresh();message('批注已固定到当前图片版本；可勾选批注提交重绘。');}catch(e){message(e.message);}finally{saving=false;$('save').disabled=false;}
};
$('instruction').oninput=()=>{redrawKey=null;};
$('redraw').onclick=async()=>{
  $('redraw').disabled=true;redrawKey??=crypto.randomUUID();try{const r=await post('redraw',{annotationIds:[...selected],instruction:$('instruction').value,idempotencyKey:redrawKey});message('已提交原生 DeepSeek 重绘：'+r.id+'。代码审查和 SSH 授权状态见原生对话。');await refresh();}catch(e){message(e.message);}finally{$('redraw').disabled=false;}
};
$('shiny').onclick=async()=>{
  $('shiny').disabled=true;$('shiny-dialog').showModal();$('shiny-status').textContent='正在为当前固定图片生成 Shiny 交互界面…';
  try{const result=await post('shiny');if(result.status!=='RUNNING'){$('shiny-status').replaceChildren(node('span',result.status+'：请在原生工作区完成所需检查。'));if(result.url){const a=node('a','打开检查记录');a.href=result.url;a.target='_blank';$('shiny-status').append(a);}return;}
    $('shiny-frame').src=result.url;$('shiny-frame').hidden=false;$('shiny-status').textContent='实时预览基于固定结果表；正式导出通过 DeepSeek 和原生 SSH 作业生成。';
  }catch(e){$('shiny-status').textContent=e.message;}finally{$('shiny').disabled=false;}
};
$('close-shiny').onclick=()=>$('shiny-dialog').close();
await refresh().then(()=>message('画布已就绪。批注、参考图与新版本保留各自来源；Shiny 仅在点击按钮后启动。')).catch(e=>message(e.message));
let timer;const poll=async()=>{try{if(document.visibilityState==='visible')await refresh();}catch{}timer=setTimeout(poll,5000);};timer=setTimeout(poll,5000);window.addEventListener('pagehide',()=>clearTimeout(timer),{once:true});
