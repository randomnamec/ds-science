#!/usr/bin/env python3
"""
ds-science PCA Studio (Python, no extra dependencies) — interactive adjustment of the 10 reference figure PCA templates
==============================================================================================================
Same controls as R/app.R. Preview can be rendered by the Python engine OR the R engine (Rscript), so you can
check that both produce the same figure. Supports both Mode A (pre-computed PC1/PC2 table) and Mode B
(expression matrix -> SVD PCA). Downloads: PDF / PNG / SVG, standalone .py and standalone .R.

Run:   python shiny_studio.py --port 8765      then open http://127.0.0.1:8765
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ["PLOTTIE_INTERNAL_RENDER"] = "1"
if str(HERE.parent.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent.parent))
sys.path.insert(0, str(HERE))
PYLIB = HERE.parent.parent.parent / "_pylib"
if PYLIB.exists():
    sys.path.insert(0, str(PYLIB))

import pca_engine as pe  # noqa: E402

SKILL_DIR = pe.SKILL_DIR
ARCHIVE = SKILL_DIR.parent.parent / "pca"
RSCRIPT = shutil.which("Rscript") or (
    "/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None
)

from ui_theme import themed_page, reference_preview

PAGE = r"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>美图复现 · PCA</title>
<style>
:root{--b:#dfe4ee;--p:#2563eb}*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;background:#f5f7fb;color:#1e293b}
header{background:#0f172a;color:#fff;padding:12px 20px;display:flex;justify-content:space-between;align-items:center}
header h1{margin:0;font-size:17px}
.wrap{display:grid;grid-template-columns:390px 1fr;gap:16px;padding:16px}
.side{background:#fff;border:1px solid var(--b);border-radius:10px;padding:12px 14px;max-height:calc(100vh - 80px);overflow:auto}
details{border-bottom:1px solid var(--b);padding:6px 0}summary{font-weight:700;color:var(--p);cursor:pointer;font-size:13px;padding:4px 0}
label{display:block;font-size:12px;font-weight:600;margin:6px 0 3px;color:#334155}
input[type=text],input[type=number],select{width:100%;padding:5px 7px;border:1px solid #cbd5e1;border-radius:5px;font-size:12.5px}
.g2{display:grid;grid-template-columns:1fr 1fr;gap:6px}.g3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px}.g4{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
.chk{display:flex;gap:12px;font-size:12px;margin-top:6px;flex-wrap:wrap}.chk label{display:flex;gap:4px;align-items:center;font-weight:500;margin:0}
.main{display:grid;grid-template-columns:3fr 2fr;gap:16px;align-items:start}
.card{background:#fff;border:1px solid var(--b);border-radius:10px;padding:12px}
.card h3{margin:0 0 8px;font-size:14px;display:flex;justify-content:space-between;align-items:center}
.card img{max-width:100%;display:block;margin:auto}
button{background:var(--p);color:#fff;border:0;border-radius:5px;padding:6px 10px;font-size:12px;font-weight:600;cursor:pointer}
button.alt{background:#334155}button.ok{background:#16a34a}
.msg{border-radius:6px;padding:8px 10px;font-size:12.5px;margin-bottom:8px}.msg ul{margin:0;padding-left:18px}
.err{background:#fee2e2;border:1px solid #fca5a5}.warn{background:#fef9c3;border:1px solid #fde047}.good{background:#dcfce7;border:1px solid #86efac}
pre{background:#0f172a;color:#e2e8f0;padding:10px;border-radius:6px;font-size:11.5px;white-space:pre-wrap;max-height:300px;overflow:auto}
.hint{font-size:11px;color:#64748b}
.seg{display:flex;gap:0}.seg button{border-radius:0;background:#e2e8f0;color:#334155}.seg button.on{background:var(--p);color:#fff}
.seg button:first-child{border-radius:5px 0 0 5px}.seg button:last-child{border-radius:0 5px 5px 0}
</style></head><body>
<header><h1>美图复现 · PCA交互调参</h1><span class="hint" style="color:#93c5fd" id="ver"></span></header>
<div class="wrap"><div class="side">
<details open><summary>模板与数据（支持坐标表或表达矩阵自动 SVD）</summary>
<label>参考图模板（按归档收藏数排序）</label><select id="tpl"></select>
<label>上传数据表（CSV/TSV：主成分坐标表或表达矩阵；留空 = 模板示例数据）</label><input type="file" id="file" accept=".csv,.tsv,.txt">
<div class="g3"><div><label>样本列</label><select id="col_sample"></select></div><div><label>PC1 / 横轴列</label><select id="col_pc1"></select></div><div><label>PC2 / 纵轴列</label><select id="col_pc2"></select></div></div>
<div class="g3"><div><label>分组列 (group)</label><select id="col_group"></select></div><div><label>连续值列 (score)</label><select id="col_score"></select></div><div><label>分面列 (facet)</label><select id="col_facet"></select></div></div>
<div class="g2"><div><label>总样本数 (防呆检查)</label><input type="number" id="n_samples" min="1"></div><div><label>最小组重复数</label><input type="number" id="min_group_n" min="1"></div></div>
</details>
<details open><summary>置信椭圆与散点样式</summary>
<div class="chk"><label><input type="checkbox" id="show_ellipse">显示 95% 置信椭圆</label><label><input type="checkbox" id="ellipse_edge">椭圆描边</label><label><input type="checkbox" id="show_zero_lines">原点虚线</label><label><input type="checkbox" id="grid">背景网格</label></div>
<div class="g3"><div><label>椭圆置信水平</label><input type="number" step="0.01" min="0.5" max="0.99" id="ellipse_level"></div><div><label>椭圆缩放系数</label><input type="number" step="0.05" id="ellipse_scale"></div><div><label>椭圆填充透明度</label><input type="number" step="0.02" min="0" max="1" id="ellipse_alpha"></div></div>
<div class="g2"><div><label>点直径 pt</label><input type="number" step="0.2" id="point_size"></div><div><label>点透明度</label><input type="number" step="0.05" min="0.05" max="1" id="point_alpha"></div></div>
</details>
<details><summary>文字与标注（支持 {pc1_var} {pc2_var} {n_samples}）</summary>
<label>标题</label><input type="text" id="title">
<div class="g2"><div><label>X 轴标题</label><input type="text" id="xlab"></div><div><label>Y 轴标题</label><input type="text" id="ylab"></div></div>
<div class="g2"><div><label>图例标题</label><input type="text" id="legend_title"></div><div><label>图例位置</label><select id="legend"><option>right</option><option>top</option><option>top_left_stack</option><option>colorbar</option><option>none</option></select></div></div>
<div class="g2"><div><label>自动标注样本 Top N</label><input type="number" min="0" id="top_n_labels"></div><div><label>指定标注样本 (逗号分隔)</label><input type="text" id="label_samples"></div></div>
</details>
<details><summary>字号、边框与尺寸</summary>
<div class="g3"><div><label>刻度 pt</label><input type="number" step="0.2" id="tick_size"></div><div><label>轴标题 pt</label><input type="number" step="0.2" id="axis_title_size"></div><div><label>标题 pt</label><input type="number" step="0.2" id="title_size"></div></div>
<div class="g2"><div><label>边框样式</label><select id="frame"><option>box</option><option>classic</option><option>corner_axes</option></select></div><div><label>线宽 pt</label><input type="number" step="0.1" id="axis_line_width"></div></div>
<div class="g2"><div><label>宽 inch</label><input type="number" step="0.1" id="width"></div><div><label>高 inch</label><input type="number" step="0.1" id="height"></div></div>
<div class="g4"><div><label>x 最小</label><input type="number" id="xmin"></div><div><label>x 最大</label><input type="number" id="xmax"></div><div><label>y 最小</label><input type="number" id="ymin"></div><div><label>y 最大</label><input type="number" id="ymax"></div></div>
</details>
<div style="margin-top:10px;display:flex;gap:6px"><button onclick="resetTpl()" class="alt">重置为模板默认</button></div>
</div>
<div class="main">
<div class="card"><h3><span>实时预览（导出尺寸，所见即所得）</span>
<span class="seg"><button id="eng_py" class="on" onclick="setEngine('python')">Python</button><button id="eng_r" onclick="setEngine('r')">R</button></span></h3>
<div id="msgs"></div><img id="live"><div style="margin-top:10px;display:flex;gap:6px;flex-wrap:wrap">
<button onclick="dl('pdf')">PDF</button><button onclick="dl('png')">PNG 300dpi</button><button onclick="dl('svg')">SVG</button>
<button class="ok" onclick="dl('R')">R 脚本（独立）</button><button class="ok" onclick="dl('py')">Python 脚本（独立）</button></div></div>
<div class="card"><h3>参考原图</h3><img id="orig"><pre id="diag"></pre></div>
</div></div>
<script>
let T={},UP=null,UPNAME="",ENGINE="python",timer=null;
const $=id=>document.getElementById(id);
const NUM=["ellipse_level","ellipse_scale","ellipse_alpha","point_size","point_alpha","top_n_labels","tick_size","axis_title_size","title_size","axis_line_width","width","height"];
const TXT=["title","xlab","ylab","legend_title","label_samples"];
const SEL=["legend","frame"];
const CHK=["show_ellipse","ellipse_edge","show_zero_lines","grid"];
async function init(){const r=await fetch("/api/templates");const j=await r.json();T=j.templates;$("ver").textContent="spec "+j.spec_version+(j.r_available?" · R engine available":" · R engine not found");
 const s=$("tpl");T.forEach(t=>{const o=document.createElement("option");o.value=t.id;o.textContent=`#${String(t.rank).padStart(2,"0")} ${t.journal} ${t.year} · ${t.name} (♥${t.likes})`;s.appendChild(o)});
 document.querySelectorAll(".side input,.side select").forEach(el=>{if(el.id!="tpl"&&el.id!="file")el.addEventListener("change",schedule);if(el.type=="text"||el.type=="number")el.addEventListener("input",schedule)});
 s.addEventListener("change",resetTpl);$("file").addEventListener("change",onFile);if(!j.r_available)$("eng_r").disabled=true;resetTpl()}
function setEngine(e){ENGINE=e;$("eng_py").classList.toggle("on",e=="python");$("eng_r").classList.toggle("on",e=="r");schedule()}
async function resetTpl(){const r=await fetch("/api/params?tpl="+$("tpl").value);const p=await r.json();
 NUM.forEach(k=>$(k).value=p[k]??"");TXT.forEach(k=>$(k).value=(Array.isArray(p[k])?p[k].join(","):p[k])??"");
 SEL.forEach(k=>$(k).value=p[k]);CHK.forEach(k=>$(k).checked=!!p[k]);
 ["xmin","xmax","ymin","ymax"].forEach(k=>$(k).value="");
 $("orig").src="/api/original?tpl="+$("tpl").value;await loadHeaders();render()}
async function onFile(){const f=$("file").files[0];if(!f){UP=null;UPNAME="";}else{UP=await f.text();UPNAME=f.name}await loadHeaders();render()}
async function loadHeaders(){const r=await fetch("/api/headers",{method:"POST",body:JSON.stringify({tpl:$("tpl").value,upload:UP})});const j=await r.json();
 ["col_sample","col_pc1","col_pc2","col_group","col_score","col_facet"].forEach(k=>{const s=$(k);s.innerHTML='<option value="">自动</option>'+(j.headers||[]).map(h=>`<option value="${h}">${h||"(行名)"}</option>`).join("")})}
function params(){const p={};NUM.forEach(k=>{if($(k).value!=="")p[k]=parseFloat($(k).value)});TXT.forEach(k=>p[k]=$(k).value);
 SEL.forEach(k=>p[k]=$(k).value);CHK.forEach(k=>p[k]=$(k).checked);
 if($("xmin").value!==""&&$("xmax").value!=="")p.xlim=[+$("xmin").value,+$("xmax").value];if($("ymin").value!==""&&$("ymax").value!=="")p.ylim=[+$("ymin").value,+$("ymax").value];return p}
function payload(extra){const m={col_sample:$("col_sample").value,col_pc1:$("col_pc1").value,col_pc2:$("col_pc2").value,col_group:$("col_group").value,col_score:$("col_score").value,col_facet:$("col_facet").value};
 const d={};if($("n_samples").value)d.n_samples=+$("n_samples").value;if($("min_group_n").value)d.min_group_n=+$("min_group_n").value;
 return Object.assign({tpl:$("tpl").value,upload:UP,upload_name:UPNAME,mapping:m,design:Object.keys(d).length?d:null,params:params(),engine:ENGINE},extra||{})}
function schedule(){clearTimeout(timer);timer=setTimeout(render,350)}
async function render(){const r=await fetch("/api/render",{method:"POST",body:JSON.stringify(payload())});const j=await r.json();const box=$("msgs");
 if(j.error){box.innerHTML=`<div class="msg err"><b>无法出图：</b>${j.error}</div>`;$("live").src="";$("diag").textContent=j.trace||"";return}
 const w=(j.warnings||[]);const cls=j.guardrail=="block"?"err":(w.length?"warn":"good");box.innerHTML=w.length?`<div class="msg ${cls}"><ul>${w.map(x=>"<li>"+x+"</li>").join("")}</ul></div>`:'<div class="msg good">数据检查通过。</div>';
 $("live").src="data:image/png;base64,"+j.png;$("diag").textContent=j.diag}
async function dl(kind){const r=await fetch("/api/export",{method:"POST",body:JSON.stringify(payload({kind}))});if(!r.ok){alert(await r.text());return}
 const b=await r.blob();const a=document.createElement("a");a.href=URL.createObjectURL(b);a.download=(kind=="R"?"reproduce_":kind=="py"?"reproduce_":"")+$("tpl").value+"."+kind;a.click()}
init();
</script></body></html>"""


def _source_and_label(body: dict):
    tpl = pe.get_template(body.get("tpl") or pe.list_templates()[0]["id"])
    if body.get("upload"):
        return body["upload"], body.get("upload_name") or "your_pca_table.tsv", tpl, False
    path = pe.DATASETS_DIR / tpl["demo_dataset"]
    return str(path), str(path), tpl, True


def _clean_params(body: dict, demo: bool, tid: str) -> dict:
    p = dict(body.get("params") or {})
    if isinstance(p.get("label_samples"), str):
        p["label_samples"] = [g.strip() for g in p["label_samples"].split(",") if g.strip()]
    if demo:
        for k, v in pe.get_template(tid).get("demo_overrides", {}).items():
            p.setdefault(k, v)
    return p


def _mapping(body: dict) -> dict:
    m = body.get("mapping") or {}
    return {k: v for k, v in m.items() if v}


def _load(body: dict):
    src, label, tpl, demo = _source_and_label(body)
    params = _clean_params(body, demo, tpl["id"])
    design = dict(body.get("design") or {})
    if params.get("show_ellipse"):
        design["show_ellipse"] = True
    records, diag = pe.load_and_validate_data(src, design=design or None, **_mapping(body))
    return records, diag, tpl, params, label, src, demo


def _render_r(src: str, tid: str, params: dict, mapping: dict, design: dict | None, fmt: str, dpi: int, demo: bool = False) -> bytes:
    if not RSCRIPT:
        raise RuntimeError("未找到 Rscript，无法用 R 引擎渲染。")
    with tempfile.TemporaryDirectory() as td:
        data_path = src
        if not Path(str(src)).exists():
            data_path = os.path.join(td, "input.tsv")
            Path(data_path).write_text(src, encoding="utf-8")
        out = os.path.join(td, f"out.{fmt}")
        pj = os.path.join(td, "params.json")
        Path(pj).write_text(json.dumps(params, ensure_ascii=False), encoding="utf-8")
        cmd = [
            RSCRIPT, str(SKILL_DIR / "R" / "pca_engine.R"),
            "--input", data_path, "--template", tid, "--out", out, "--params", pj, "--dpi", str(dpi),
        ]
        if demo:
            cmd.append("--demo")
        for k, v in mapping.items():
            cmd += ["--" + k.replace("_", "-"), v]
        if design:
            if design.get("n_samples"):
                cmd += ["--n-samples", str(design["n_samples"])]
            if design.get("min_group_n"):
                cmd += ["--min-group-n", str(design["min_group_n"])]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not Path(out).exists():
            raise RuntimeError("R 引擎报错：\n" + proc.stderr[-2000:])
        return Path(out).read_bytes()


PAGE = themed_page(PAGE)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        return

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        from data_recommendations import handle_request
        if handle_request(self):
            return
        path, _, qs = self.path.partition("?")
        q = dict(kv.split("=", 1) for kv in qs.split("&") if "=" in kv)
        if path in ("/", "/index.html"):
            try:
                import shiny_launcher
                html = shiny_launcher.enhance_studio_page(PAGE, skill_id=SKILL_DIR.name, api_prefix="/api")
            except Exception:
                html = PAGE
            return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/api/studio-state":
            try:
                import shiny_launcher
                st = shiny_launcher.read_studio_state(include_data=(q.get("include_data") == "1"), skill_filter=q.get("skill"))
                return self._json({"hub_version": "2.0.0", "render": st})
            except Exception:
                return self._json({"hub_version": "2.0.0", "render": None})
        if path == "/api/templates":
            return self._json({"templates": pe.list_templates(), "spec_version": pe.load_spec()["spec_version"], "r_available": bool(RSCRIPT)})
        if path == "/api/params":
            return self._json(pe.resolve_params(q.get("tpl", pe.list_templates()[0]["id"])))
        if path == "/api/original":
            t = pe.get_template(q.get("tpl"))
            f = ARCHIVE / f"plot_{t['plot_id']}" / "figure.webp"
            return self._send(200, *reference_preview(f))
        self._send(404, b"not found", "text/plain")

    def do_POST(self):
        from data_recommendations import handle_request
        if handle_request(self):
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if self.path == "/api/headers":
                src, _, _, _ = _source_and_label(body)
                headers, _ = pe._read_table(src)
                return self._json({"headers": headers})
            if self.path == "/api/render":
                records, diag, tpl, params, label, src, demo = _load(body)
                if body.get("engine") == "r":
                    png = _render_r(src, tpl["id"], params, _mapping(body), body.get("design"), "png", 170, demo=demo)
                    _, meta = pe.render(records, tpl["id"], params, fmt="png", dpi=72, demo=demo)
                else:
                    png, meta = pe.render(records, tpl["id"], params, fmt="png", dpi=170, demo=demo)
                prov = tpl["provenance"]
                diag_txt = (
                    f"渲染引擎: {body.get('engine', 'python').upper()}\n"
                    f"来源: {tpl['journal']} {tpl['year']} {tpl['figure_panel']}  doi:{tpl['doi']}\n"
                    f"复现方式: 数据={('用户上传' if body.get('upload') else prov['data'])}  样式={prov['style']}  引擎={body.get('engine', 'python')}\n"
                    f"输入模式: {diag['input_mode']}  |  列映射: {diag['mapped_columns']}\n"
                    f"有效行: {diag['n_rows']} / {diag['n_input_rows']}\n"
                    f"摘要: {meta['counts']}  |  版式: {meta['layout']}"
                )
                return self._json({
                    "png": base64.b64encode(png).decode("ascii"),
                    "warnings": diag["warnings"] + meta["warnings"],
                    "guardrail": diag["guardrail"],
                    "diag": diag_txt,
                })
            if self.path == "/api/export":
                records, diag, tpl, params, label, src, demo = _load(body)
                kind = body.get("kind", "pdf")
                if kind == "py":
                    code = pe.generate_python_script(tpl["id"], params, label, _mapping(body), body.get("design"))
                    return self._send(200, code.encode("utf-8"), "text/x-python; charset=utf-8")
                if kind == "R":
                    code = pe.generate_r_script(tpl["id"], params, label, _mapping(body), body.get("design"))
                    return self._send(200, code.encode("utf-8"), "text/plain; charset=utf-8")
                if body.get("engine") == "r":
                    data = _render_r(src, tpl["id"], params, _mapping(body), body.get("design"), kind, 300, demo=demo)
                else:
                    data, _ = pe.render(records, tpl["id"], params, fmt=kind, dpi=300, demo=demo)
                mime = {"pdf": "application/pdf", "png": "image/png", "svg": "image/svg+xml"}[kind]
                return self._send(200, data, mime)
        except Exception as e:
            if self.path == "/api/render":
                return self._json({"error": str(e), "trace": traceback.format_exc()})
            self._send(400, str(e).encode("utf-8"), "text/plain; charset=utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), H)
    print(f"PCA Studio running at http://{a.host}:{a.port}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
