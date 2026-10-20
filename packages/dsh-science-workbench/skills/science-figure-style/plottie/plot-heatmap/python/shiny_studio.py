#!/usr/bin/env python3
"""
ds-science Heatmap Studio (Python, zero extra dependencies) — interactive adjustment of the 10 reference figure templates
=================================================================================================================
Same controls as R/app.R. Preview can be rendered by the Python engine OR the R engine (Rscript).
Downloads: PDF / PNG / SVG, standalone .py and standalone .R.

Run:   python shiny_studio.py --port 8767      then open http://127.0.0.1:8767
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

import heatmap_engine as he  # noqa: E402

SKILL_DIR = he.SKILL_DIR
ARCHIVE = SKILL_DIR.parent.parent / "heatmap"
RSCRIPT = shutil.which("Rscript") or ("/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None)

from ui_theme import themed_page, reference_preview

PAGE = r"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>美图复现 · 热图</title>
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
input[type=color]{width:100%;height:30px;border:1px solid #cbd5e1;border-radius:5px;padding:1px}
.g2{display:grid;grid-template-columns:1fr 1fr;gap:6px}.g3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px}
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
<header><h1>美图复现 · 热图交互调参</h1><span class="hint" style="color:#93c5fd" id="ver"></span></header>
<div class="wrap"><div class="side">
<details open><summary>模板与数据（自动兼容宽矩阵 / 长表）</summary>
<label>参考图模板（按归档收藏数排序）</label><select id="tpl"></select>
<label>上传矩阵或长表（CSV/TSV；留空 = 模板示例数据）</label><input type="file" id="file" accept=".csv,.tsv,.txt">
<div class="g3"><div><label>行标识列</label><select id="col_row"></select></div><div><label>列标识列(长表)</label><select id="col_col"></select></div><div><label>数值列(长表)</label><select id="col_value"></select></div></div>
<div class="g3"><div><label>气泡大小列</label><select id="col_size"></select></div><div><label>显著性/文本列</label><select id="col_sig"></select></div><div><label>行分组列</label><select id="col_row_group"></select></div></div>
<div class="g3"><div><label>组1 样本数</label><input type="number" id="n1" min="1"></div><div><label>组2 样本数</label><input type="number" id="n2" min="1"></div><div class="chk" style="margin-top:22px"><label><input type="checkbox" id="paired">配对</label></div></div>
</details>
<details open><summary>标准化与层次聚类</summary>
<div class="g2"><div><label>标准化方式 (scale)</label><select id="scale"><option value="none">不缩放 (none)</option><option value="row">行 Z-score (row)</option><option value="col">列 Z-score (col)</option></select></div>
<div><label>色阶范围 (vmin / vmax)</label><div class="g2"><input type="number" step="0.2" id="vmin" placeholder="自动"><input type="number" step="0.2" id="vmax" placeholder="自动"></div></div></div>
<div class="chk"><label><input type="checkbox" id="cluster_rows">行层次聚类</label><label><input type="checkbox" id="cluster_cols">列层次聚类</label><label><input type="checkbox" id="show_cell_text">显示星号/数值</label></div>
</details>
<details open><summary>色阶配色与边框</summary>
<div class="g3"><div><label>低值色</label><input type="color" id="col_low"></div><div><label>中值色</label><input type="color" id="col_mid"></div><div><label>高值色</label><input type="color" id="col_high"></div></div>
<div class="g2"><div><label>网格线宽 pt</label><input type="number" step="0.1" id="cell_border_width"></div><div><label>最大圆点 pt</label><input type="number" step="0.5" id="dot_max_size"></div></div>
</details>
<details><summary>标题、标签与图例</summary>
<label>主标题</label><input type="text" id="title">
<div class="g2"><div><label>色阶图例标题</label><input type="text" id="legend_title"></div><div><label>气泡图例标题</label><input type="text" id="size_legend_title"></div></div>
<div class="g3"><div><label>行字号 pt</label><input type="number" step="0.2" id="row_label_size"></div><div><label>列字号 pt</label><input type="number" step="0.2" id="col_label_size"></div><div><label>列旋转角</label><input type="number" step="15" id="col_names_angle"></div></div>
<div class="chk"><label><input type="checkbox" id="show_row_names">显示行名</label><label><input type="checkbox" id="show_col_names">显示列名</label><label><input type="checkbox" id="row_italic">行名斜体</label></div>
</details>
<details><summary>画布尺寸</summary>
<div class="g2"><div><label>宽 inch</label><input type="number" step="0.1" id="width"></div><div><label>高 inch</label><input type="number" step="0.1" id="height"></div></div>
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
const NUM=["vmin","vmax","cell_border_width","dot_max_size","row_label_size","col_label_size","col_names_angle","width","height"];
const TXT=["title","legend_title","size_legend_title"];
const COL=["col_low","col_mid","col_high"];
const SEL=["scale"];
const CHK=["cluster_rows","cluster_cols","show_cell_text","show_row_names","show_col_names","row_italic"];
async function init(){const r=await fetch("/api/templates");const j=await r.json();T=j.templates;$("ver").textContent="spec "+j.spec_version+(j.r_available?" · R engine available":" · R engine not found");
 const s=$("tpl");T.forEach(t=>{const o=document.createElement("option");o.value=t.id;o.textContent=`#${String(t.rank).padStart(2,"0")} ${t.journal} ${t.year} · ${t.name} (♥${t.likes})`;s.appendChild(o)});
 document.querySelectorAll(".side input,.side select").forEach(el=>{if(el.id!="tpl"&&el.id!="file")el.addEventListener("change",schedule);if(el.type=="text"||el.type=="number")el.addEventListener("input",schedule)});
 s.addEventListener("change",resetTpl);$("file").addEventListener("change",onFile);if(!j.r_available)$("eng_r").disabled=true;resetTpl()}
function setEngine(e){ENGINE=e;$("eng_py").classList.toggle("on",e=="python");$("eng_r").classList.toggle("on",e=="r");schedule()}
async function resetTpl(){const r=await fetch("/api/params?tpl="+$("tpl").value);const p=await r.json();
 NUM.forEach(k=>$(k).value=p[k]??"");TXT.forEach(k=>$(k).value=p[k]??"");COL.forEach(k=>$(k).value=p[k]||"#000000");
 SEL.forEach(k=>$(k).value=p[k]||"none");CHK.forEach(k=>$(k).checked=!!p[k]);
 $("orig").src="/api/original?tpl="+$("tpl").value;await loadHeaders();render()}
async function onFile(){const f=$("file").files[0];if(!f){UP=null;UPNAME="";}else{UP=await f.text();UPNAME=f.name}await loadHeaders();render()}
async function loadHeaders(){const r=await fetch("/api/headers",{method:"POST",body:JSON.stringify({tpl:$("tpl").value,upload:UP})});const j=await r.json();
 ["col_row","col_col","col_value","col_size","col_sig","col_row_group"].forEach(k=>{const s=$(k);s.innerHTML='<option value="">自动</option>'+(j.headers||[]).map(h=>`<option value="${h}">${h||"(行名)"}</option>`).join("")})}
function params(){const p={};NUM.forEach(k=>{if($(k).value!=="")p[k]=parseFloat($(k).value)});TXT.forEach(k=>p[k]=$(k).value);COL.forEach(k=>p[k]=$(k).value);
 SEL.forEach(k=>p[k]=$(k).value);CHK.forEach(k=>p[k]=$(k).checked);return p}
function payload(extra){const m={col_row:$("col_row").value,col_col:$("col_col").value,col_value:$("col_value").value,col_size:$("col_size").value,col_sig:$("col_sig").value,col_row_group:$("col_row_group").value};
 const d=($("n1").value&&$("n2").value)?{n_group1:+$("n1").value,n_group2:+$("n2").value,paired:$("paired").checked}:null;
 return Object.assign({tpl:$("tpl").value,upload:UP,upload_name:UPNAME,mapping:m,design:d,params:params(),engine:ENGINE},extra||{})}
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
    tpl = he.get_template(body.get("tpl") or he.list_templates()[0]["id"])
    raw_up = body.get("upload") or body.get("csv") or body.get("data_text")
    if raw_up:
        return raw_up, body.get("upload_name") or "your_heatmap.tsv", tpl, False
    path = he.DATASETS_DIR / tpl["demo_dataset"]
    return str(path), str(path), tpl, True


def _clean_params(body: dict, demo: bool, tid: str) -> dict:
    p = dict(body.get("params") or {})
    base = he.resolve_params(tid)
    # Only override palette if user actually changed col_low/col_mid/col_high away from template defaults
    if all(p.get(k) == base.get(k) for k in ("col_low", "col_mid", "col_high")):
        for k in ("col_low", "col_mid", "col_high"):
            p.pop(k, None)
    if demo:
        for k, v in he.get_template(tid).get("demo_overrides", {}).items():
            p.setdefault(k, v)
    return p


def _mapping(body: dict) -> dict:
    m = body.get("mapping") or {}
    return {k: v for k, v in m.items() if v}


def _load(body: dict):
    src, label, tpl, demo = _source_and_label(body)
    params = _clean_params(body, demo, tpl["id"])
    scale_mode = params.get("scale", "none")
    records, diag = he.load_and_validate_data(src, scale=scale_mode, design=body.get("design"), **_mapping(body))
    return records, diag, tpl, params, label, src


def _render_r(src: str, tid: str, params: dict, mapping: dict, design: dict | None, fmt: str, dpi: int) -> bytes:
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
        cmd = [RSCRIPT, str(SKILL_DIR / "R" / "heatmap_engine.R"), "--input", data_path, "--template", tid, "--out", out, "--params", pj, "--dpi", str(dpi)]
        for k, v in mapping.items():
            cmd += ["--" + k.replace("_", "-"), v]
        if design and design.get("n_group1") and design.get("n_group2"):
            cmd += ["--n1", str(design["n_group1"]), "--n2", str(design["n_group2"])]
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
            return self._json({"templates": he.list_templates(), "spec_version": he.load_spec()["spec_version"], "r_available": bool(RSCRIPT)})
        if path == "/api/params":
            return self._json(he.resolve_params(q.get("tpl", he.list_templates()[0]["id"])))
        if path == "/api/original":
            t = he.get_template(q.get("tpl"))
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
                headers, _ = he._read_table(src)
                return self._json({"headers": headers})
            if self.path == "/api/render":
                records, diag, tpl, params, label, src = _load(body)
                if body.get("engine") == "r":
                    png = _render_r(src, tpl["id"], params, _mapping(body), body.get("design"), "png", 170)
                    _, meta = he.render(records, tpl["id"], params, fmt="png", dpi=40)
                else:
                    png, meta = he.render(records, tpl["id"], params, fmt="png", dpi=170)
                prov = tpl["provenance"]
                all_warns = list(dict.fromkeys(diag["warnings"] + meta["warnings"]))
                guard = diag["guardrail"]
                if guard in ("ok", "unknown") and any("⚠️" in w for w in all_warns):
                    guard = "caution"
                d = (
                    f"来源: {tpl['journal']} {tpl['year']} {tpl['figure_panel']}  doi:{tpl['doi']}\n"
                    f"复现方式: 数据={('用户上传' if body.get('upload') else prov['data'])}  样式={prov['style']}\n"
                    f"输入格式: {diag['input_format']}  映射={diag['mapped_columns']}\n"
                    f"矩阵维度: {meta['summary']['n_rows']} 行 × {meta['summary']['n_cols']} 列  ({meta['summary']['n_cells']} 单元格)\n"
                    f"版式={meta['layout']}  引擎={body.get('engine', 'python')}"
                )
                return self._json({"png": base64.b64encode(png).decode(), "warnings": all_warns, "guardrail": guard, "diag": d, "engine": body.get("engine", "python")})
            if self.path == "/api/export":
                records, diag, tpl, params, label, src = _load(body)
                kind = body.get("kind") or body.get("fmt", "pdf")
                if kind in ("pdf", "png", "svg"):
                    if body.get("engine") == "r":
                        data = _render_r(src, tpl["id"], params, _mapping(body), body.get("design"), kind, 300)
                    else:
                        data, _ = he.render(records, tpl["id"], params, fmt=kind, dpi=300)
                    ctype = {"pdf": "application/pdf", "png": "image/png", "svg": "image/svg+xml"}[kind]
                    return self._send(200, data, ctype)
                data_ref = label
                if kind == "py":
                    code = he.generate_python_script(tpl["id"], params, data_ref, _mapping(body), body.get("design"))
                else:
                    code = he.generate_r_script(tpl["id"], params, data_ref, _mapping(body), body.get("design"))
                return self._send(200, code.encode("utf-8"), "text/plain; charset=utf-8")
            self._send(404, b"not found", "text/plain")
        except he.DataContractError as e:
            self._json({"error": str(e)}, 200 if self.path == "/api/render" else 400)
        except Exception as e:
            self._json({"error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-2500:]}, 200 if self.path == "/api/render" else 500)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8767)
    a = ap.parse_args()
    print(f"ds-science Heatmap Studio: http://{a.host}:{a.port}   (R engine: {RSCRIPT or 'not found'})")
    ThreadingHTTPServer((a.host, a.port), H).serve_forever()


if __name__ == "__main__":
    main()
