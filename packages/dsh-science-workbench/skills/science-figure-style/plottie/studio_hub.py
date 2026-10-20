#!/usr/bin/env python3
"""Unified figure recreation studio & CLI Dispatcher (Spec v2.0.0).

Unifies all 7 production-grade RNA-seq / omics plotting skills (72 journal templates):
  1. plot-volcano        (12 templates)
  2. plot-pca            (10 templates)
  3. plot-heatmap        (10 templates)
  4. plot-gsea           (10 templates)
  5. plot-enrichment-dot (10 templates)
  6. plot-enrichment-bar (10 templates)
  7. plot-wgcna          (10 templates)

Supports both subcommand style (`science-workbench figure <list|verify|test|render|studio>`)
and flag style (`python3 studio_hub.py --list | --verify-all | --test-all`).
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ui_theme import themed_page, PLOT_COVERS, WORKSPACE_ASSETS
from data_recommendations import handle_request as recommendation_request

SKILLS_ROOT = Path(__file__).resolve().parent
DEV_ARCHIVE_SKILLS = Path("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills")
DEV_PYLIB = Path("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib")
for candidate_pylib in (SKILLS_ROOT.parent / "_pylib", DEV_PYLIB):
    if candidate_pylib.exists() and str(candidate_pylib) not in sys.path:
        sys.path.insert(0, str(candidate_pylib))

SKILL_REGISTRY = [
    {
        "skill_id": "plot-volcano",
        "category": "volcano",
        "label": "火山图 (Volcano Plot)",
        "py_engine": "python/volcano_engine.py",
        "r_engine": "R/volcano_engine.R",
        "schema": "schemas/volcano_data_contract.json",
        "test": "tests/test_volcano_v2.py",
        "prefix": "volcano",
    },
    {
        "skill_id": "plot-pca",
        "category": "pca",
        "label": "主成分降维图 (PCA / PCoA / MDS)",
        "py_engine": "python/pca_engine.py",
        "r_engine": "R/pca_engine.R",
        "schema": "schemas/pca_data_contract.json",
        "test": "tests/test_pca_v2.py",
        "prefix": "pca",
    },
    {
        "skill_id": "plot-heatmap",
        "category": "heatmap",
        "label": "聚类与块状热图 (Clustered & Dot Heatmap)",
        "py_engine": "python/heatmap_engine.py",
        "r_engine": "R/heatmap_engine.R",
        "schema": "schemas/heatmap_data_contract.json",
        "test": "tests/test_heatmap_v2.py",
        "prefix": "heatmap",
    },
    {
        "skill_id": "plot-gsea",
        "category": "gsea",
        "label": "GSEA 富集曲线与 NES 图 (GSEA)",
        "py_engine": "python/gsea_engine.py",
        "r_engine": "R/gsea_engine.R",
        "schema": "schemas/gsea_data_contract.json",
        "test": "tests/test_gsea_v2.py",
        "prefix": "gsea",
    },
    {
        "skill_id": "plot-enrichment-dot",
        "category": "enrichment_dot",
        "label": "富集气泡/点阵图 (Enrichment Dot Plot)",
        "py_engine": "python/enrichment_dot_engine.py",
        "r_engine": "R/enrichment_dot_engine.R",
        "schema": "schemas/enrichment_dot_data_contract.json",
        "test": "tests/test_enrichment_dot_v2.py",
        "prefix": "enrichment_dot",
    },
    {
        "skill_id": "plot-enrichment-bar",
        "category": "enrichment_bar",
        "label": "富集条形/双向蝶形图 (Enrichment Bar Plot)",
        "py_engine": "python/enrichment_bar_engine.py",
        "r_engine": "R/enrichment_bar_engine.R",
        "schema": "schemas/enrichment_bar_data_contract.json",
        "test": "tests/test_enrichment_bar_v2.py",
        "prefix": "enrichment_bar",
    },
    {
        "skill_id": "plot-wgcna",
        "category": "wgcna",
        "label": "WGCNA 共表达模块图 (WGCNA Co-expression)",
        "py_engine": "python/wgcna_engine.py",
        "r_engine": "R/wgcna_engine.R",
        "schema": "schemas/wgcna_data_contract.json",
        "test": "tests/test_wgcna_v2.py",
        "prefix": "wgcna",
    },
]


def _resolve_preview_path(skill_id: str, prefix: str, tpl_id: str) -> Path | None:
    """Resolve previews created by the current package; legacy archive images may contain obsolete captions."""
    for base in (SKILLS_ROOT,):
        if not base.exists():
            continue
        for name in (f"{tpl_id}_compare.png", f"{prefix}_{tpl_id}_compare.png"):
            p = base / skill_id / "previews" / name
            if p.exists():
                return p
    return None


def _load_py_engine(item: dict):
    sdir = SKILLS_ROOT / item["skill_id"]
    eng_path = sdir / item["py_engine"]
    mod_name = f"eng_{item['prefix']}"
    spec = importlib.util.spec_from_file_location(mod_name, eng_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def build_catalog(save: bool = False) -> dict:
    """Build (and optionally save) the unified Spec v2.0.0 catalog across all 7 skills."""
    skills_out = []
    total_templates = 0
    for item in SKILL_REGISTRY:
        sdir = SKILLS_ROOT / item["skill_id"]
        spec_path = sdir / "spec" / "templates.json"
        alias_path = sdir / "spec" / "column_aliases.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        aliases = json.loads(alias_path.read_text(encoding="utf-8"))
        tpls = spec.get("templates", [])
        total_templates += len(tpls)
        skills_out.append({
            "skill_id": item["skill_id"],
            "category": item["category"],
            "label": item["label"],
            "spec_version": spec.get("spec_version", "2.0.0"),
            "selection_rule": spec.get("selection_rule", ""),
            "template_count": len(tpls),
            "defaults": spec.get("defaults", {}),
            "guardrails": aliases.get("guardrails", {}),
            "templates": [
                {
                    "id": t["id"],
                    "rank": t.get("rank"),
                    "plot_id": t.get("plot_id"),
                    "likes": t.get("likes", 0),
                    "views": t.get("views", 0),
                    "name": t.get("name"),
                    "journal": t.get("journal"),
                    "year": t.get("year"),
                    "doi": t.get("doi"),
                    "figure_panel": t.get("figure_panel", ""),
                    "layout": t.get("style", {}).get("layout", spec.get("defaults", {}).get("layout", "standard")),
                    "requires": t.get("style", {}).get("requires", []),
                    "provenance": t.get("provenance", {}),
                    "demo_dataset": f"{item['skill_id']}/datasets/{t.get('demo_dataset')}",
                    "compare_preview": f"{item['skill_id']}/previews/{t['id']}_compare.png",
                }
                for t in tpls
            ],
        })
    catalog = {
        "catalog_version": "2.0.0",
        "total_skills": len(skills_out),
        "total_templates": total_templates,
        "skills": skills_out,
    }
    if save:
        (SKILLS_ROOT / "catalog_v2.json").write_text(
            json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return catalog


def verify_all_skills(require_previews: bool = False) -> dict:
    """Verify all 7 skills conform to Spec v2.0.0 file & dataset requirements."""
    ok = True
    total_tpls = 0
    rows = []
    for item in SKILL_REGISTRY:
        sdir = SKILLS_ROOT / item["skill_id"]
        required_files = [
            "SKILL.md",
            "spec/templates.json",
            "spec/column_aliases.json",
            item["schema"],
            item["py_engine"],
            item["r_engine"],
            "python/shiny_studio.py",
            "R/app.R",
            item["test"],
        ]
        missing = [rf for rf in required_files if not (sdir / rf).exists()]
        spec = json.loads((sdir / "spec" / "templates.json").read_text(encoding="utf-8"))
        tpls = spec.get("templates", [])
        total_tpls += len(tpls)
        missing_ds = []
        missing_prev = []
        for t in tpls:
            ds_name = t.get("demo_dataset")
            if not ds_name or not (sdir / "datasets" / ds_name).exists():
                missing_ds.append(t["id"])
            if _resolve_preview_path(item["skill_id"], item["prefix"], t["id"]) is None:
                missing_prev.append(t["id"])
        status = "PASS" if (not missing and not missing_ds and (not require_previews or not missing_prev)) else "FAIL"
        if status != "PASS":
            ok = False
        rows.append({
            "skill_id": item["skill_id"],
            "status": status,
            "templates": len(tpls),
            "files_ok": f"{len(required_files)-len(missing)}/{len(required_files)}",
            "datasets_ok": f"{len(tpls)-len(missing_ds)}/{len(tpls)}",
            "previews_available": f"{len(tpls)-len(missing_prev)}/{len(tpls)}",
            "missing_files": missing,
            "missing_datasets": missing_ds,
        })
    return {
        "status": "PASS" if ok else "FAIL",
        "spec_version": "2.0.0",
        "total_skills": len(SKILL_REGISTRY),
        "total_templates": total_tpls,
        "skills": rows,
    }


def run_all_tests() -> bool:
    """Execute all 7 v2 automated test suites."""
    env = os.environ.copy()
    pylibs = [str(p) for p in (SKILLS_ROOT.parent / "_pylib", DEV_PYLIB) if p.exists()]
    if pylibs:
        env["PYTHONPATH"] = os.pathsep.join(pylibs + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    all_ok = True
    for item in SKILL_REGISTRY:
        sdir = SKILLS_ROOT / item["skill_id"]
        test_path = sdir / item["test"]
        print(f"\n>>> Running {item['skill_id']}/{item['test']} ...")
        res = subprocess.run([sys.executable, str(test_path)], cwd=str(sdir), env=env)
        if res.returncode != 0:
            all_ok = False
            print(f"[FAIL] {item['skill_id']} exited with code {res.returncode}")
    return all_ok


_STUDIO_CACHE: dict[str, object] = {}


def _load_studio_module(skill_id: str):
    item = next((x for x in SKILL_REGISTRY if x["skill_id"] == skill_id or x["category"] == skill_id), None)
    if not item:
        return None, None
    sid = item["skill_id"]
    if sid in _STUDIO_CACHE:
        return item, _STUDIO_CACHE[sid]
    sdir = SKILLS_ROOT / sid
    py_dir = sdir / "python"
    if str(py_dir) not in sys.path:
        sys.path.insert(0, str(py_dir))
    os.environ["PLOTTIE_INTERNAL_RENDER"] = "1"
    studio_path = py_dir / "shiny_studio.py"
    mod_name = f"plottie_studio_{item['prefix']}"
    spec = importlib.util.spec_from_file_location(mod_name, studio_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    _STUDIO_CACHE[sid] = mod
    return item, mod


HUB_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><title>美图复现 · 绘图工作台</title>
<style>
*{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif}
body{margin:0;background:#0f172a;color:#e2e8f0;display:flex;flex-direction:column;height:100vh;overflow:hidden}
header{background:#1e293b;border-bottom:1px solid #334155;padding:10px 18px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header h1{font-size:15px;margin:0;color:#38bdf8;font-weight:700}
.recent-banner{display:none;background:linear-gradient(90deg,#064e3b,#0f172a);border-bottom:1px solid #10b981;padding:8px 18px;align-items:center;justify-content:space-between;gap:12px;font-size:12.5px}
.recent-banner.show{display:flex}
.tabs{display:flex;gap:6px;flex-wrap:wrap}
.tab{padding:6px 12px;border-radius:6px;background:#0f172a;border:1px solid #334155;color:#cbd5e1;font-size:12px;cursor:pointer;font-weight:600;text-decoration:none;display:inline-flex;align-items:center;gap:5px}
.tab.active{background:#0284c7;border-color:#38bdf8;color:#fff}
.tab.shiny-btn{background:#16a34a;border-color:#4ade80;color:#fff}
.main{display:grid;grid-template-columns:330px 1fr;flex:1;overflow:hidden}
.side{background:#1e293b;border-right:1px solid #334155;padding:14px;overflow-y:auto}
.content{padding:16px;overflow-y:auto;display:flex;flex-direction:column;gap:14px}
.tpl-card{padding:9px 11px;border-radius:7px;background:#0f172a;border:1px solid #334155;margin-bottom:8px;cursor:pointer}
.tpl-card.active{border-color:#38bdf8;background:#172554}
.tpl-id{font-size:12px;font-weight:700;color:#38bdf8}
.tpl-meta{font-size:11px;color:#94a3b8;margin-top:2px}
.tpl-name{font-size:11.5px;color:#e2e8f0;margin-top:4px}
.card{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:14px}
.card h3{margin:0 0 8px;font-size:13px;color:#38bdf8;display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.img-wrap{background:#fff;border-radius:6px;padding:8px;text-align:center;overflow-x:auto}
.img-wrap img{max-width:100%;height:auto}.preview-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.preview-grid>div{min-width:0}.preview-grid h4{font-size:12px;font-weight:500;margin:0 0 12px}.preview-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:12px}@media(max-width:760px){.preview-grid{grid-template-columns:minmax(0,1fr)}}
.badge{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;background:#0284c7;color:#fff;margin-right:6px}
pre{background:#0f172a;padding:10px;border-radius:6px;font-size:11.5px;overflow-x:auto;border:1px solid #334155;color:#a5f3fc}
</style>
</head>
<body class="studio-hub">
<header class="hub-topbar">
  <button type="button" class="science-help-back" id="backGallery" onclick="showGallery()" hidden>← 全部图形类型</button>
  <span class="science-help-eyebrow" id="templateTitle">SCIENCE / SHINY STUDIO</span>
  <button type="button" class="hub-templates" onclick="selectSkill(curSkillIdx)">浏览模板与教程 →</button>
</header>
<section class="science-help" id="plotGallery" aria-label="图形类型">
  <header class="science-help-heading"><h2>图形调参</h2><p>选择图形类型，查看模板并调整参数。</p></header>
  <section id="dataRecommendations" class="science-data-recommendations" aria-label="数据图形推荐"></section>
  <nav class="science-help-gallery" id="skillCards" aria-label="图形类型"></nav>
</section>
<div class="recent-banner" id="recentBanner">
  <div id="recentText"></div>
  <div style="display:flex;gap:8px;align-items:center">
    <a class="tab shiny-btn" id="recentOpenBtn" href="#">🎨 立即打开该图表 Shiny 交互调参</a>
  </div>
</div>
<div class="main" id="templateBrowser" hidden>
  <div class="side" id="tplList"></div>
  <div class="content">
    <div class="card" id="tplDetail"></div>
    <div class="card">
      <h3>参考图与绘图结果</h3>
      <div class="preview-actions"><button type="button" onclick="setPreviewEngine('python')">Python</button><button type="button" onclick="setPreviewEngine('r')">R</button><span id="previewStatus" class="hint" role="status"></span></div>
      <div class="preview-grid"><div><h4>参考原图</h4><div class="img-wrap"><img id="referenceImg" alt="参考原图"></div></div><div><h4 id="previewHeading">Python 绘图示例</h4><div class="img-wrap"><img id="cmpImg" alt="绘图示例"></div></div></div>
    </div>
    <div class="card">
      <h3>绘图示例与调参命令</h3>
      <pre id="cliCmd"></pre>
    </div>
    <div class="card">
      <h3>添加参考图</h3>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px">
        <input id="ingImg" placeholder="/absolute/path/to/new_figure.png" style="flex:2;min-width:220px;padding:6px 8px;border-radius:5px;border:1px solid #334155;background:#0f172a;color:#e2e8f0;font-size:12px">
        <input id="ingId" placeholder="自定义模板ID (可选，如 volcano_my01)" style="flex:1;min-width:150px;padding:6px 8px;border-radius:5px;border:1px solid #334155;background:#0f172a;color:#e2e8f0;font-size:12px">
        <input id="ingJournal" placeholder="期刊/来源 (如 Nature Biotech)" style="flex:1;min-width:140px;padding:6px 8px;border-radius:5px;border:1px solid #334155;background:#0f172a;color:#e2e8f0;font-size:12px">
        <button class="tab active" onclick="ingestNewFigure()">自动分析 · 1:1双引擎复刻 · 加入图库</button>
      </div>
      <div id="ingStatus" style="font-size:11.5px;color:#38bdf8"></div>
    </div>
  </div>
</div>
<script>
let CATALOG=null, curSkillIdx=0, curTplIdx=0;
async function init(){
  const r=await fetch('/api/catalog');
  CATALOG=await r.json();
  renderCards();
  plotRecommendations.mount(document.getElementById('dataRecommendations'), {gallery:true});
  const qs=new URLSearchParams(window.location.search);
  const reqSkill=qs.get('skill')||'';
  const reqTpl=qs.get('tpl')||'';
  let sIdx=0;
  if(reqSkill){
    const found=CATALOG.skills.findIndex(s=>s.skill_id===reqSkill||s.category===reqSkill);
    if(found>=0)sIdx=found;
  }
  if(reqSkill||reqTpl||qs.get('view')==='templates')selectSkill(sIdx, reqTpl);
  try{
    const sr=await fetch('/api/studio-state');
    if(sr.ok){
      const sj=await sr.json();
      if(sj&&sj.render&&sj.render.template_id){
        const rb=document.getElementById('recentBanner');
        const rt=document.getElementById('recentText');
        const ro=document.getElementById('recentOpenBtn');
        rt.innerHTML=`🎯 <b>最近渲染图表已就绪：</b><code>${sj.render.template_id}</code>（${sj.render.skill_label||sj.render.skill_id} · 数据：<code>${sj.render.input_name||'demo'}</code>）`;
        ro.href=`/studio/${encodeURIComponent(sj.render.skill_id)}/?tpl=${encodeURIComponent(sj.render.template_id)}&autoload=1`;
        rb.classList.add('show');
      }
    }
  }catch(e){}
}
async function ingestNewFigure(){
  const img=document.getElementById('ingImg').value.trim();
  const tid=document.getElementById('ingId').value.trim();
  const journal=document.getElementById('ingJournal').value.trim()||'Custom User Figure';
  const st=document.getElementById('ingStatus');
  if(!img){st.textContent='请填写本地图片绝对路径 (--image)';return;}
  st.textContent='正在分析色彩/版式并调用 Python + R 双引擎 1:1 复刻入库...';
  const r=await fetch('/api/ingest',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({image_path:img,skill:CATALOG.skills[curSkillIdx].skill_id,template_id:tid||undefined,journal})});
  const data=await r.json();
  if(!r.ok){st.textContent='失败: '+(data.error||'Unknown error');return;}
  st.textContent=`入库成功！新增模板: ${data.template_id} (基准模板: ${data.base_template_id}，主色: ${data.analysis.palette.palette_hex.slice(0,4).join(', ')})`;
  const cr=await fetch('/api/catalog');
  CATALOG=await cr.json();
  selectSkill(curSkillIdx);
  selectTpl(CATALOG.skills[curSkillIdx].templates.length-1);
}
function renderCards(){
  const descriptions=['调整差异表达阈值、散点配色与基因标签。','查看样本分组，调整坐标轴与置信椭圆。','调整聚类、样本注释与表达量色阶。','调整富集曲线与基因集比较的展示方式。','用气泡大小、颜色与排序展示通路富集。','调整通路条形、文字标签与双向比较布局。','查看共表达模块，调整模块与性状关系图。'];
  const names=['火山图','PCA 降维','聚类热图','GSEA 富集','富集气泡','富集条形','WGCNA 网络'];
  const el=document.getElementById('skillCards');
  el.innerHTML='';
  CATALOG.skills.forEach((s,i)=>{
    const card=document.createElement('a');
    card.className='science-help-card';card.dataset.plotSkill=s.skill_id;
    card.href=`/studio/${encodeURIComponent(s.skill_id)}/?autoload=1`;
    const cover=document.createElement('span');cover.className='science-help-cover';
    const image=document.createElement('img');image.src='/assets/plot-covers/'+s.skill_id+'.png';image.alt='';image.loading='lazy';cover.appendChild(image);
    const caption=document.createElement('span');caption.className='science-help-caption';
    const heading=document.createElement('span');heading.className='science-help-card-heading';
    const title=document.createElement('h3');title.textContent=names[i];
    const arrow=document.createElement('span');arrow.textContent='↗';arrow.setAttribute('aria-hidden','true');heading.append(title,arrow);
    const description=document.createElement('p');description.textContent=descriptions[i];
    const tags=document.createElement('span');tags.className='science-help-tags';
    for(const text of [s.template_count+' 套模板','Python / R']){const tag=document.createElement('span');tag.textContent=text;tags.appendChild(tag);}
    const index=document.createElement('span');index.className='science-help-index';index.textContent=String(i+1).padStart(2,'0');
    caption.append(heading,description,tags,index);card.append(cover,caption);el.appendChild(card);
  });
}
function showGallery(){
  document.getElementById('plotGallery').hidden=false;
  document.getElementById('templateBrowser').hidden=true;
  document.getElementById('backGallery').hidden=true;
  document.getElementById('templateTitle').textContent='SCIENCE / SHINY STUDIO';
  ++previewGeneration;
  document.querySelectorAll('#skillCards a')[curSkillIdx]?.focus({preventScroll:true});
}
function selectSkill(idx, preferTplId){
  curSkillIdx=idx; curTplIdx=0;
  const s=CATALOG.skills[idx];
  document.getElementById('plotGallery').hidden=true;
  document.getElementById('templateBrowser').hidden=false;
  document.getElementById('backGallery').hidden=false;
  document.getElementById('templateTitle').textContent=s.label;
  const list=document.getElementById('tplList');
  list.innerHTML=`<div style="font-size:11px;color:#94a3b8;margin-bottom:10px">选择参考图，查看论文来源和对应的绘图示例。</div>`;
  s.templates.forEach((t,ti)=>{
    if(preferTplId && t.id===preferTplId) curTplIdx=ti;
    const d=document.createElement('div');
    d.className='tpl-card'+(ti===curTplIdx?' active':'');
    d.innerHTML=`<div class="tpl-id">#${t.rank} · ${t.id}</div>
      <div class="tpl-meta">${t.journal} (${t.year}) ${t.figure_panel} · ❤${t.likes} 👁${t.views}</div>
      <div class="tpl-name">${t.name}</div>`;
    d.onclick=()=>selectTpl(ti);
    list.appendChild(d);
  });
  selectTpl(curTplIdx);
}
let previewEngine='python',previewGeneration=0;
function setPreviewEngine(engine){previewEngine=engine;renderPreview();}
async function renderPreview(){
  const generation=++previewGeneration,s=CATALOG.skills[curSkillIdx],t=s.templates[curTplIdx];
  const status=document.getElementById('previewStatus'),image=document.getElementById('cmpImg');
  image.hidden=true;status.textContent='正在绘制示例…';
  document.getElementById('previewHeading').textContent=(previewEngine==='r'?'R':'Python')+' 绘图示例';
  try{
    const response=await fetch(`/studio/${encodeURIComponent(s.skill_id)}/api/render`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tpl:t.id,engine:previewEngine})});
    const result=await response.json();
    if(generation!==previewGeneration)return;
    if(!response.ok||result.error||!result.png)throw Error('PREVIEW_UNAVAILABLE');
    image.src='data:image/png;base64,'+result.png;image.hidden=false;
    status.textContent='模板示例数据 · '+(previewEngine==='r'?'R':'Python');
  }catch{
    if(generation===previewGeneration)status.textContent='暂时无法绘制此示例，请打开交互调参检查数据与运行环境。';
  }
}
function selectTpl(ti){
  curTplIdx=ti;
  const s=CATALOG.skills[curSkillIdx];
  const t=s.templates[ti];
  Array.from(document.querySelectorAll('.tpl-card')).forEach((c,i)=>c.classList.toggle('active',i===ti));
  const studioHref=`/studio/${encodeURIComponent(s.skill_id)}/?tpl=${encodeURIComponent(t.id)}&autoload=1`;
  document.getElementById('tplDetail').innerHTML=`
    <h3>
      <span><span class="badge">${s.skill_id}</span><span class="badge">${t.layout}</span>${t.id} — ${t.name}</span>
      <a class="tab shiny-btn" href="${studioHref}">🎨 打开当前模板 Shiny Studio 交互调参</a>
    </h3>
    <div style="font-size:12px;color:#cbd5e1">
      <b>来源期刊：</b><i>${t.journal}</i> (${t.year}) ${t.figure_panel} · <b>DOI：</b>${t.doi || 'N/A'} ·
      <b>数据溯源：</b><code>data=${t.provenance.data}</code> / <code>style=${t.provenance.style}</code> ·
      <b>示例数据：</b><code>${t.demo_dataset}</code>
    </div>`;
  document.getElementById('referenceImg').src=`/studio/${encodeURIComponent(s.skill_id)}/api/original?tpl=${encodeURIComponent(t.id)}`;
  renderPreview();
  document.getElementById('cliCmd').textContent=
`# 1. 使用 science-workbench CLI 调用 Python 引擎出图 (自动弹出是否打开 Shiny 调参询问窗口 + 保留随时打开入口)
science-workbench figure render --skill ${s.skill_id} --template ${t.id} --engine python --output-prefix out_${t.id} --export-script out_${t.id}.R

# 2. 使用 science-workbench CLI 调用 R (ggplot2 + ragg) 引擎 1:1 出图
science-workbench figure render --skill ${s.skill_id} --template ${t.id} --engine r --output-prefix out_${t.id}_r

# 3. 导入新图片自动分析、1:1 双引擎复刻并加入当前模板库
science-workbench figure ingest --image /path/to/new_figure.png --skill ${s.skill_id}

# 4. 随时打开该模板的交互式双引擎调参工作台 (Web Studio)
open "http://127.0.0.1:${window.location.port||8780}${studioHref}"`;
}
init();
</script>
</body>
</html>
"""


HUB_HTML = HUB_HTML.replace('<script>', '<script>' + (WORKSPACE_ASSETS / 'plot-recommendations.js').read_text() + '\n', 1)
HUB_HTML = themed_page(HUB_HTML, guide=True)

class HubHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _send_json(self, payload: dict, status: int = 200):
        self._json(payload, status)

    def _dispatch_studio(self, is_post: bool = False) -> bool:
        if not self.path.startswith("/studio/"):
            return False
        import urllib.parse
        import shiny_launcher

        parsed = urllib.parse.urlparse(self.path)
        rest = parsed.path[len("/studio/"):]
        skill_part, sep, sub_path = rest.partition("/")
        item, mod = _load_studio_module(skill_part)
        if not item or not mod:
            self.send_error(404, f"Unknown reference figure skill studio: {skill_part}")
            return True
        if not is_post and (not sep or sub_path in ("", "index.html")):
            html = shiny_launcher.enhance_studio_page(
                mod.PAGE,
                skill_id=item["skill_id"],
                api_prefix=f"/studio/{item['skill_id']}/api",
            )
            self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
            return True

        orig_path = self.path
        try:
            qs = f"?{parsed.query}" if parsed.query else ""
            self.path = "/" + sub_path + qs
            if is_post:
                mod.H.do_POST(self)
            else:
                mod.H.do_GET(self)
        finally:
            self.path = orig_path
        return True

    def do_GET(self):
        if recommendation_request(self):
            return
        if self._dispatch_studio(is_post=False):
            return
        import urllib.parse

        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            body = HUB_HTML.encode("utf-8")
            self._send(200, body, "text/html; charset=utf-8")
        elif parsed.path.startswith("/assets/plot-covers/"):
            name = parsed.path.removeprefix("/assets/plot-covers/")
            if name.removesuffix(".png") not in PLOT_COVERS or not name.endswith(".png"):
                self.send_error(404)
                return
            self._send(200, (WORKSPACE_ASSETS / "plot-covers" / name).read_bytes(), "image/png")
        elif parsed.path == "/api/catalog":
            self._send_json(build_catalog(save=False))
        elif parsed.path == "/api/studio-state":
            import shiny_launcher

            qs = urllib.parse.parse_qs(parsed.query)
            inc = qs.get("include_data", ["0"])[0] == "1"
            sk = qs.get("skill", [None])[0]
            st = shiny_launcher.read_studio_state(include_data=inc, skill_filter=sk)
            self._send_json({"hub_version": "2.0.0", "data_recommendations": 1, "render": st})
        elif parsed.path == "/api/preview":
            qs = urllib.parse.parse_qs(parsed.query)
            skill_id = qs.get("skill", [""])[0]
            tpl_id = qs.get("tpl", [""])[0]
            item = next((x for x in SKILL_REGISTRY if x["skill_id"] == skill_id), None)
            target = _resolve_preview_path(skill_id, item["prefix"] if item else "", tpl_id) if item else None
            if target and target.exists():
                self._send(200, target.read_bytes(), "image/png")
            else:
                self._send(200, (SKILLS_ROOT / "reference-unavailable.svg").read_bytes(), "image/svg+xml; charset=utf-8")
        else:
            self.send_error(404)

    def do_POST(self):
        if recommendation_request(self):
            return
        if self._dispatch_studio(is_post=True):
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if self.path == "/api/studio-choice":
                import shiny_launcher

                choice = payload.get("choice", "deferred")
                st = shiny_launcher.update_user_choice(choice, payload.get("render_id"))
                if choice == "opened" and payload.get("open_browser") and st and st.get("studio_url"):
                    shiny_launcher.open_studio_in_browser(st["studio_url"], port=int(st.get("studio_port", 8780)))
                self._send_json({"ok": True, "render": st}, 200)
                return

            from figure_ingestor import analyze_figure, ingest_figure, remove_template

            if self.path == "/api/analyze":
                res = analyze_figure(payload["image_path"], skill_hint=payload.get("skill"))
                self._send_json(res, 200)
            elif self.path == "/api/ingest":
                res = ingest_figure(
                    image_path=payload["image_path"],
                    skill=payload.get("skill"),
                    template_id=payload.get("template_id"),
                    name=payload.get("name"),
                    journal=payload.get("journal", "Custom / User Figure"),
                    year=int(payload.get("year", 2026)),
                    figure_panel=payload.get("figure_panel", "Custom"),
                    doi=payload.get("doi", ""),
                    input_path=payload.get("input_path"),
                    params=payload.get("params"),
                    output_dir=payload.get("output_dir"),
                    register_in_library=bool(payload.get("register_in_library", True)),
                    with_r=bool(payload.get("with_r", True)),
                )
                self._send_json(res, 200)
            elif self.path == "/api/remove":
                res = remove_template(payload["skill"], payload["template_id"], force=bool(payload.get("force", False)))
                self._send_json(res, 200)
            else:
                self._send_json({"error": f"Unknown endpoint {self.path}"}, 404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)


def main():
    raw_argv = sys.argv[1:]
    subcmd = None
    if raw_argv and raw_argv[0] in ("list", "verify", "test", "render", "analyze", "ingest", "remove", "studio", "catalog", "open-shiny"):
        subcmd = raw_argv.pop(0)
        if subcmd in ("list", "studio", "open-shiny") and raw_argv and not raw_argv[0].startswith("-"):
            raw_argv = ["--skill", raw_argv[0]] + raw_argv[1:]
        elif subcmd in ("analyze", "ingest") and raw_argv and not raw_argv[0].startswith("-"):
            raw_argv = ["--image", raw_argv[0]] + raw_argv[1:]

    ap = argparse.ArgumentParser(description="Figure recreation studio & CLI (v2.0.0)")
    ap.add_argument("--list", action="store_true", help="List all 7 skills and templates")
    ap.add_argument("--verify-all", action="store_true", help="Verify all 7 skills")
    ap.add_argument("--test-all", action="store_true", help="Run all 7 automated v2 test suites")
    ap.add_argument("--json", action="store_true", help="Output JSON format for list/verify/catalog/analyze/ingest")
    ap.add_argument("--skill", help="Skill ID (e.g. plot-volcano, plot-pca, or auto)")
    ap.add_argument("--template", "--template-id", dest="template", help="Template ID (e.g. volcano_104632 or custom ID)")
    ap.add_argument("--base-template", help="Optional base template ID override")
    ap.add_argument("--image", help="Reference figure image path (.png/.jpg/.webp) for analyze or ingest")
    ap.add_argument("--name", help="Custom template display name when ingesting a new figure")
    ap.add_argument("--journal", "--source-ref", dest="journal", default="Custom / User Figure", help="Journal/source name for ingested figure")
    ap.add_argument("--year", type=int, default=2026, help="Publication year for ingested figure")
    ap.add_argument("--figure-panel", default="Custom", help="Figure panel label (e.g. Fig 2b)")
    ap.add_argument("--doi", default="", help="DOI for ingested figure")
    ap.add_argument("--no-register", action="store_true", help="Reproduce figure without persisting to templates.json")
    ap.add_argument("--no-r", "--no-verify", dest="no_r", action="store_true", help="Skip R engine execution during ingest")
    ap.add_argument("--overwrite", action="store_true", help="Allow overwriting an existing custom template ID")
    ap.add_argument("--force", action="store_true", help="Force removal in remove subcommand")
    ap.add_argument("--input", "--data", dest="input", help="Input CSV/TSV path (defaults to template demo dataset)")
    ap.add_argument("--engine", choices=["python", "r"], default="python", help="Rendering engine")
    ap.add_argument("--rscript", default=os.environ.get("RSCRIPT", "Rscript"), help="Path to Rscript executable")
    ap.add_argument("--output-prefix", default="hub_render", help="Output file prefix or output directory for ingest")
    ap.add_argument("--export-script", help="Optional standalone .R or .py script path to export")
    ap.add_argument("--params", help="Optional JSON string of style/parameter overrides")
    ap.add_argument("--design", help="Optional JSON string of sample-size design metadata (e.g. '{\"n_group1\":3,\"n_group2\":3}')")
    ap.add_argument("--port", type=int, default=8780, help="Port for Web Studio / Hub")
    ap.add_argument("--no-ask-shiny", action="store_true", help="Keep background Shiny Studio entry without showing popup confirmation")
    ap.add_argument("--open-shiny", action="store_true", help="Immediately open Shiny Studio in browser after render")
    args = ap.parse_args(raw_argv)

    if subcmd == "open-shiny":
        import shiny_launcher
        port = shiny_launcher.ensure_studio_server(args.port)
        st = shiny_launcher.read_studio_state(include_data=False)
        skill = args.skill or (st.get("skill_id") if st else "plot-volcano")
        tpl = args.template or (st.get("template_id") if st else "")
        qs = f"?tpl={tpl}&autoload=1" if tpl else ""
        url = f"http://127.0.0.1:{port}/studio/{skill}/{qs}"
        shiny_launcher.update_user_choice("opened")
        shiny_launcher.open_studio_in_browser(url, port=port)
        print(json.dumps({"status": "OPENED", "studio_url": url, "port": port}, ensure_ascii=False))
        return

    if subcmd == "analyze":
        if not args.image:
            sys.exit("Error: --image is required for 'analyze'.")
        from figure_ingestor import analyze_figure
        res = analyze_figure(args.image, skill_hint=args.skill)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if subcmd == "ingest":
        if not args.image:
            sys.exit("Error: --image is required for 'ingest'.")
        from figure_ingestor import ingest_figure
        out_dir = args.output_prefix if args.output_prefix != "hub_render" else None
        params_dict = json.loads(args.params) if args.params else None
        res = ingest_figure(
            image_path=args.image,
            skill=args.skill,
            template_id=args.template,
            name=args.name,
            journal=args.journal,
            year=args.year,
            figure_panel=args.figure_panel,
            doi=args.doi,
            input_path=args.input,
            params=params_dict,
            output_dir=out_dir,
            register_in_library=not args.no_register,
            with_r=not args.no_r,
            rscript=args.rscript,
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(f"[PASS] Figure analyzed, reproduced (Python + R) & {'registered' if res['registered_in_library'] else 'exported'}:")
            print(f"  Skill       : {res['skill_id']}")
            print(f"  Template ID : {res['template_id']} (baseline: {res['base_template_id']})")
            print(f"  Palette     : {', '.join(res['analysis']['palette']['palette_hex'][:6])}")
            print(f"  Frame/Grid  : frame={res['analysis']['frame_style']['frame']}, grid={res['analysis']['frame_style']['grid']}")
            print(f"  3-Way Audit : {res['compare_preview']}")
            print(f"  Files       : {len(res['files'])} generated")
        return

    if subcmd == "remove":
        if not args.skill or not args.template:
            sys.exit("Error: --skill and --template are required for 'remove'.")
        from figure_ingestor import remove_template
        res = remove_template(args.skill, args.template, force=args.force)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if subcmd == "catalog":
        print(json.dumps(build_catalog(save=False), indent=2, ensure_ascii=False))
        return

    if subcmd == "list" or args.list:
        cat = build_catalog(save=False)
        skills = [s for s in cat["skills"] if not args.skill or s["skill_id"] == args.skill or s["category"] == args.skill]
        if args.json:
            print(json.dumps({**cat, "skills": skills}, indent=2, ensure_ascii=False))
            return
        for s in skills:
            print(f"\n=== {s['skill_id']} ({s['label']}) — {s['template_count']} templates ===")
            for t in s["templates"]:
                print(f"  [{t['rank']:2d}] {t['id']:<24} | {t['journal']} ({t['year']}) {t['figure_panel']:<8} | layout={t['layout']:<18} | {t['name']}")
        return

    if subcmd == "verify" or args.verify_all:
        rep = verify_all_skills(require_previews=False)
        if args.json:
            print(json.dumps(rep, indent=2, ensure_ascii=False))
        else:
            print("=" * 84)
            print("DS-SCIENCE FIGURE RECREATION SKILLS v2.0.0 — FULL ARCHITECTURE AUDIT")
            print("=" * 84)
            for r in rep["skills"]:
                print(
                    f"[{r['status']}] {r['skill_id']:<20} | templates={r['templates']:2d} | "
                    f"files_ok={r['files_ok']} | datasets_ok={r['datasets_ok']} | "
                    f"3way_previews={r['previews_available']}"
                )
            print("-" * 84)
            print(f"Total verified skills: {rep['total_skills']} | Total verified templates: {rep['total_templates']} | Status: {rep['status']}")
            print("=" * 84)
        sys.exit(0 if rep["status"] == "PASS" else 1)

    if subcmd == "test" or args.test_all:
        ok = run_all_tests()
        sys.exit(0 if ok else 1)

    if subcmd == "render" or (args.skill and args.template):
        if not args.skill or not args.template:
            sys.exit("Error: --skill and --template are required for rendering.")
        item = next((x for x in SKILL_REGISTRY if x["skill_id"] == args.skill or x["category"] == args.skill), None)
        if not item:
            sys.exit(f"Unknown skill: {args.skill}")
        sdir = SKILLS_ROOT / item["skill_id"]
        spec = json.loads((sdir / "spec" / "templates.json").read_text(encoding="utf-8"))
        tpl = next((t for t in spec["templates"] if t["id"] == args.template or args.template in t.get("legacy_ids", [])), None)
        if not tpl:
            sys.exit(f"Unknown template {args.template} in {item['skill_id']}")
        inp = Path(args.input).resolve() if args.input else (sdir / "datasets" / tpl["demo_dataset"])
        params_dict = json.loads(args.params) if args.params else {}
        design_dict = json.loads(args.design) if args.design else None
        out_prefix = Path(args.output_prefix)
        if out_prefix.suffix in (".png", ".pdf", ".svg"):
            out_prefix = out_prefix.with_suffix("")

        env = os.environ.copy()
        pylibs = [str(p) for p in (SKILLS_ROOT.parent / "_pylib", DEV_PYLIB) if p.exists()]
        if pylibs:
            env["PYTHONPATH"] = os.pathsep.join(pylibs + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
        env["PLOTTIE_SUPPRESS_CHILD_POPUP"] = "1"

        if args.engine == "python":
            for ext in ("pdf", "png", "svg"):
                cmd = [
                    sys.executable,
                    str(sdir / item["py_engine"]),
                    "--input",
                    str(inp),
                    "--template",
                    tpl["id"],
                    "--out",
                    f"{out_prefix}.{ext}",
                ]
                if args.params:
                    cmd.extend(["--params", args.params])
                if design_dict:
                    eng_txt = (sdir / item["py_engine"]).read_text(encoding="utf-8")
                    if '"--n1"' in eng_txt and "n_group1" in design_dict and "n_group2" in design_dict:
                        cmd.extend(["--n1", str(design_dict["n_group1"]), "--n2", str(design_dict["n_group2"])])
                    elif '"--n-samples"' in eng_txt and "n_samples" in design_dict:
                        cmd.extend(["--n-samples", str(design_dict["n_samples"])])
                rc = subprocess.call(cmd, env=env)
                if rc != 0:
                    sys.exit(rc)
        else:
            rscript = args.rscript if Path(args.rscript).exists() else "Rscript"
            for ext in ("pdf", "png", "svg"):
                cmd = [
                    rscript,
                    str(sdir / item["r_engine"]),
                    "--input",
                    str(inp),
                    "--template",
                    tpl["id"],
                    "--out",
                    f"{out_prefix}.{ext}",
                ]
                if args.params:
                    cmd.extend(["--params", args.params])
                if design_dict and "n_group1" in design_dict and "n_group2" in design_dict:
                    cmd.extend(["--n1", str(design_dict["n_group1"]), "--n2", str(design_dict["n_group2"])])
                rc = subprocess.call(cmd, env=env)
                if rc != 0:
                    sys.exit(rc)

        if args.export_script:
            mod = _load_py_engine(item)
            exp_path = Path(args.export_script).resolve()
            fn = mod.generate_r_script if exp_path.suffix.lower() == ".r" else mod.generate_python_script
            code = fn(tpl["id"], params_dict, str(inp), None, design_dict)
            exp_path.write_text(code, encoding="utf-8")
            print(f"exported standalone script -> {exp_path}")

        try:
            import shiny_launcher

            st = shiny_launcher.on_render_complete(
                skill_id=item["skill_id"],
                template_id=tpl["id"],
                input_path=str(inp),
                out_path=str(out_prefix.resolve()) + ".png",
                params=params_dict,
                design=design_dict,
                engine=args.engine,
                demo=not bool(args.input),
                ask_shiny=(not args.no_ask_shiny and not args.open_shiny),
            )
            if args.open_shiny and st and st.get("studio_url"):
                shiny_launcher.update_user_choice("opened", st.get("render_id"))
                shiny_launcher.open_studio_in_browser(st["studio_url"], port=int(st.get("studio_port", 8780)))
        except Exception:
            pass
        return

    if subcmd == "studio" and args.skill:
        item = next((x for x in SKILL_REGISTRY if x["skill_id"] == args.skill or x["category"] == args.skill), None)
        if not item:
            sys.exit(f"Unknown skill: {args.skill}")
        sdir = SKILLS_ROOT / item["skill_id"]
        env = os.environ.copy()
        pylibs = [str(p) for p in (SKILLS_ROOT.parent / "_pylib", DEV_PYLIB) if p.exists()]
        if pylibs:
            env["PYTHONPATH"] = os.pathsep.join(pylibs + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
        sys.exit(subprocess.call([sys.executable, str(sdir / "python" / "shiny_studio.py"), "--port", str(args.port)], env=env))

    os.environ["PLOTTIE_INTERNAL_RENDER"] = "1"
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), HubHandler)
    print(f"美图复现 · 绘图工作台 running at http://127.0.0.1:{args.port}")
    srv.serve_forever()


if __name__ == "__main__":
    main()

