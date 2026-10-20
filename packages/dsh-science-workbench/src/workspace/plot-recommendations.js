/* Shared by the gallery and all seven plot editors. Data stays in the local hub. */
const plotRecommendations = (() => {
  let current = null, generation = 0, root = null, options = {};
  const savedKey = 'science-plot-dataset';
  const el = (tag, text, cls) => {const n=document.createElement(tag);if(text)n.textContent=text;if(cls)n.className=cls;return n;};
  const url = (report, rec) => '/studio/'+encodeURIComponent(rec.skill_id)+'/?dataset='+encodeURIComponent(report.dataset_id)+'&tpl='+encodeURIComponent(rec.template_id)+'&autoload=1';
  const saved = () => {try{return sessionStorage.getItem(savedKey);}catch{return null;}};
  function clearSaved(){try{sessionStorage.removeItem(savedKey);}catch{}}
  async function request(path, init){const r=await fetch(path,init),j=await r.json();if(!r.ok||j.error)throw Error(j.error||'无法检查当前数据。');return j;}
  function paint(report){
    current=report;root.replaceChildren();
    const row=el('div',null,'science-data-heading');
    row.append(el('strong',report?'当前数据 · '+report.name:'按数据推荐图形'));
    const label=el('label','选择 CSV / TSV','science-data-picker'),input=el('input');
    input.type='file';input.accept='.csv,.tsv,.txt';input.setAttribute('aria-label','选择数据并推荐图形');
    input.addEventListener('change',async()=>{if(input.files[0])await upload(input.files[0]);});label.append(input);row.append(label);
    if(report){const clear=el('button','清除数据');clear.type='button';clear.onclick=()=>{++generation;clearSaved();const u=new URL(location.href);u.searchParams.delete('dataset');if(options.skill)u.searchParams.set('example','1');history.replaceState(null,'',u);paint(null);options.onClear?.();};row.append(clear);}
    root.append(row);
    const status=el('p',null,'science-data-status');status.setAttribute('role','status');root.append(status);
    if(!report){status.textContent='选择表格后自动识别可用图形；已有数据也会随推荐载入调参页。';}
    else {
      status.textContent=report.recommendations.length?'已检查 '+report.checked_rows+' 行'+(report.sampled?'（前 500 行）':'')+'，可使用 '+report.recommendations.length+' 类图形。':'当前表格没有匹配的图形，请查看输入要求。';
      if(!options.gallery){const links=el('nav',null,'science-data-links');links.setAttribute('aria-label','当前数据可用图形');
        for(const rec of report.recommendations){const a=el('a',rec.label+(rec.skill_id===options.skill?' · 当前':''));a.href=url(report,rec);a.title=rec.reason;links.append(a);}root.append(links);}
      const details=el('details'),summary=el('summary','识别依据与输入要求');details.append(summary);
      for(const rec of report.recommendations){const p=el('p',rec.label+'：'+rec.reason);details.append(p);for(const warning of rec.warnings||[])details.append(el('p',String(warning),'science-data-note'));}
      if(report.unavailable?.length){details.append(el('p','未匹配的图形：'));for(const item of report.unavailable)details.append(el('p',item.label+'：'+item.reason,'science-data-note'));}
      details.append(el('p','按列名与前 500 行识别；生成图片时校验完整数据。请核对分组、归一化与实验设计。','science-data-note'));root.append(details);
    }
    if(options.gallery){for(const card of document.querySelectorAll('[data-plot-skill]')){
      card.querySelector('.science-recommendation-badge')?.remove();card.querySelector('.science-recommendation-reason')?.remove();
      const rec=report?.recommendations.find(r=>r.skill_id===card.dataset.plotSkill);
      card.classList.toggle('science-recommended',!!rec);card.style.order=rec?'0':'1';
      card.href=rec?url(report,rec):'/studio/'+encodeURIComponent(card.dataset.plotSkill)+'/?example=1';
      if(rec){card.querySelector('.science-help-tags').prepend(el('span','当前数据可用','science-recommendation-badge'));card.querySelector('.science-help-caption').append(el('p',rec.reason,'science-recommendation-reason'));}
    }}
  }
  async function upload(file,{load=true}={}){
    const mine=++generation;paint(null);root.querySelector('[role=status]').textContent='正在识别数据 · '+file.name+'…';
    try{
      if(file.size>8*1024*1024)throw Error('表格超过 8 MiB，请选择较小的结果表。');
      const text=await file.text();
      const report=await request('/api/recommendations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,name:file.name})});
      if(mine!==generation)return;
      try{sessionStorage.setItem(savedKey,report.dataset_id);}catch{}
      const u=new URL(location.href);u.searchParams.set('dataset',report.dataset_id);u.searchParams.delete('example');history.replaceState(null,'',u);
      paint(report);
      if(load)await options.onData?.(file,text,report);
    }catch(error){if(mine===generation)root.querySelector('[role=status]').textContent=error.message;}
  }
  async function mount(node, config={}){
    root=node;options=config;paint(null);
    const mine=++generation,qs=new URLSearchParams(location.search),id=qs.get('dataset')||(config.gallery?saved():null);
    if(id){try{const report=await request('/api/recommendations?dataset='+encodeURIComponent(id));if(mine===generation)paint(report);}
      catch(error){if(mine===generation){clearSaved();root.querySelector('[role=status]').textContent=error.message;}}}
  }
  return {mount,upload};
})();
