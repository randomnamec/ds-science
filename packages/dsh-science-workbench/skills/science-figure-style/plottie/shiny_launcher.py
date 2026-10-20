#!/usr/bin/env python3
"""美图复现 · Shiny Studio Auto-Launcher, Popup Confirmation & Persistent Entry Manager (Spec v2.0.0).

After any figure is rendered:
1. Automatically starts (or reuses) the background Shiny Studio server (`studio_hub.py`)
   hosting all 7 interactive dual-engine Shiny Studios under `/studio/<skill_id>/`.
2. Saves the rendered state (`skill_id`, `template_id`, `input_path`, `params`, `design`)
   and generates persistent reopen interfaces (`open_shiny_studio.command`, `open_shiny_studio.html`,
   and `.plottie_studio_state.json`) so the user can open Shiny Studio at any time.
3. Pops up a confirmation window asking the user whether to open Shiny Studio immediately:
   - If "Yes" ("立即打开 Shiny 调参"): automatically opens the browser to the live Shiny Studio
     pre-loaded with the user's rendered template, data table, and parameters.
   - If "No" ("暂不打开（保留入口）"): dismisses the popup while keeping the background Shiny Studio
     service and all reopen interfaces active for later use.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from ui_theme import themed_page, WORKSPACE_ASSETS

PLOTTIE_ROOT = Path(__file__).resolve().parent
DEV_PYLIB = Path("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib")
for _cand in (PLOTTIE_ROOT.parent / "_pylib", DEV_PYLIB):
    if _cand.exists() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

GLOBAL_STATE_FILE = Path(tempfile.gettempdir()) / Path("ds_science_plottie_studio_state.json")
POPUP_LOCK_FILE = Path(tempfile.gettempdir()) / Path("ds_science_plottie_popup_lock.json")
CLIENT_HEARTBEAT_FILE = Path(tempfile.gettempdir()) / Path("ds_science_plottie_client_heartbeat.json")
DEFAULT_STUDIO_PORT = 8780

SKILL_LABELS = {
    "plot-volcano": "火山图 (Volcano Plot)",
    "plot-pca": "主成分降维图 (PCA / PCoA / MDS)",
    "plot-heatmap": "聚类与块状热图 (Clustered & Dot Heatmap)",
    "plot-gsea": "GSEA 富集曲线与 NES 图 (GSEA)",
    "plot-enrichment-dot": "富集气泡/点阵图 (Enrichment Dot Plot)",
    "plot-enrichment-bar": "富集条形/双向蝶形图 (Enrichment Bar Plot)",
    "plot-wgcna": "WGCNA 共表达模块图 (WGCNA Co-expression)",
}


def _build_env() -> dict[str, str]:
    env = os.environ.copy()
    pylibs = [str(p) for p in (PLOTTIE_ROOT.parent / "_pylib", DEV_PYLIB) if p.exists()]
    if pylibs:
        env["PYTHONPATH"] = os.pathsep.join(pylibs + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    env["PLOTTIE_INTERNAL_RENDER"] = "1"
    return env


def is_server_alive(port: int, timeout: float = 0.35) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/studio-state", timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return bool(data.get("hub_version")) and data.get("data_recommendations") == 1
    except Exception:
        pass
    return False


def _is_port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", port)) != 0


def find_or_pick_port(preferred: int = DEFAULT_STUDIO_PORT) -> int:
    # 1. Check existing state file port first
    prev = read_studio_state()
    if prev and isinstance(prev.get("studio_port"), int):
        p = int(prev["studio_port"])
        if is_server_alive(p):
            return p
    if is_server_alive(preferred):
        return preferred
    for p in range(preferred, preferred + 25):
        if _is_port_free(p):
            return p
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def ensure_studio_server(preferred_port: int = DEFAULT_STUDIO_PORT) -> int:
    """Ensure the background Unified 美图复现 · Shiny Studio Hub is running and return its port."""
    port = find_or_pick_port(preferred_port)
    if is_server_alive(port):
        return port
    hub_script = PLOTTIE_ROOT / "studio_hub.py"
    if not hub_script.exists():
        return port
    try:
        subprocess.Popen(
            [sys.executable, str(hub_script), "--port", str(port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
            creationflags=(subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else 0,
            env=_build_env(),
        )
        for _ in range(28):
            time.sleep(0.1)
            if is_server_alive(port, timeout=0.25):
                return port
    except Exception:
        pass
    return port


def read_studio_state(include_data: bool = False, skill_filter: str | None = None) -> dict | None:
    """Read the latest reference figure render state from /tmp or workspace."""
    candidates = [GLOBAL_STATE_FILE, Path.cwd() / ".plottie_studio_state.json"]
    best: dict | None = None
    for c in candidates:
        try:
            if c.exists():
                obj = json.loads(c.read_text(encoding="utf-8"))
                if isinstance(obj, dict) and obj.get("timestamp"):
                    if best is None or int(obj.get("timestamp", 0)) > int(best.get("timestamp", 0)):
                        best = obj
        except Exception:
            continue
    if not best:
        return None
    if skill_filter and best.get("skill_id") != skill_filter:
        # Still return metadata, or only attach upload_text if skill matches
        pass
    out = dict(best)
    if include_data:
        inp = out.get("input_path")
        if inp and Path(inp).is_file():
            try:
                p = Path(inp)
                if p.stat().st_size <= 5 * 1024 * 1024:
                    out["upload_text"] = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                pass
    return out


def update_user_choice(choice: str, render_id: str | None = None) -> dict | None:
    """Record user's popup decision ('opened' or 'deferred') in state files."""
    state = read_studio_state(include_data=False)
    if not state:
        return None
    if render_id and state.get("render_id") != render_id:
        return state
    state["user_choice"] = choice
    state["choice_timestamp"] = int(time.time() * 1000)
    for target in (GLOBAL_STATE_FILE, Path.cwd() / ".plottie_studio_state.json"):
        try:
            target.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    out_dir = state.get("out_dir")
    if out_dir and Path(out_dir).is_dir():
        try:
            (Path(out_dir) / "shiny_studio_entry.json").write_text(
                json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        except Exception:
            pass
    return state


def _should_ignore_render(out_path: str | Path | None) -> bool:
    if os.environ.get("PLOTTIE_INTERNAL_RENDER") == "1":
        return True
    if not out_path:
        return True
    try:
        resolved = Path(out_path).resolve()
    except Exception:
        return True
    # Ignore renders into system temporary directories (unit tests, R studio temp files, etc.)
    tmp_roots = {
        str(Path(tempfile.gettempdir()).resolve()),
        "/tmp",
        "/private/tmp",
        "/var/folders",
        "/private/var/folders",
    }
    res_str = str(resolved)
    for tr in tmp_roots:
        if res_str.startswith(tr + "/") or res_str == tr:
            return True
    # Ignore verify_all 3-way compare preview generation inside skill/previews/
    if resolved.parent.name == "previews" and (resolved.parent.parent / "spec" / "templates.json").exists():
        return True
    return False


def write_reopen_artifacts(out_dir: Path, state: dict) -> dict[str, str]:
    """Create persistent reopen scripts & HTML portal in out_dir so the user can open Shiny anytime."""
    out_dir.mkdir(parents=True, exist_ok=True)
    entry_json = out_dir / "shiny_studio_entry.json"
    cmd_file = out_dir / ("open_shiny_studio.cmd" if os.name == "nt" else "open_shiny_studio.command")
    html_file = out_dir / "open_shiny_studio.html"

    studio_url = state["studio_url"]
    hub_url = state["hub_url"]
    port = state["studio_port"]
    skill_id = state["skill_id"]
    tpl_id = state["template_id"]
    launcher_py = str(PLOTTIE_ROOT / "shiny_launcher.py")

    cmd_content = f"""#!/usr/bin/env bash
# DS-Science 美图复现 · Shiny Studio — Persistent Re-open Launcher
# Double-click this file in Finder or run `bash "{cmd_file.name}"` to open Shiny Studio anytime.
set -e
python3 "{launcher_py}" --open-now --skill "{skill_id}" --template "{tpl_id}" --port {port}
"""
    if os.name == "nt":
        ps_file = out_dir / "open_shiny_studio.ps1"
        ps_file.write_text("$ErrorActionPreference = 'Stop'\n$c = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'shiny_studio_entry.json') -Raw -Encoding UTF8 | ConvertFrom-Json\n& $c.python_executable $c.launcher_script --open-now --skill $c.skill_id --template $c.template_id --port $c.studio_port\nexit $LASTEXITCODE\n", encoding="utf-8-sig")
        cmd_content = '@echo off\r\npowershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0open_shiny_studio.ps1"\r\nexit /b %errorlevel%\r\n'
        state["launcher_powershell"] = str(ps_file)
    else:
        import shlex
        cmd_content = "#!/usr/bin/env bash\nset -e\nexec " + shlex.join([sys.executable, launcher_py, "--open-now", "--skill", skill_id, "--template", tpl_id, "--port", str(port)]) + "\n"
    state["python_executable"] = sys.executable
    state["launcher_script"] = launcher_py
    try:
        cmd_file.write_text(cmd_content, encoding="utf-8")
        cmd_file.chmod(0o755)
    except Exception:
        pass

    html_content = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>打开 Shiny Studio 交互调参 · {tpl_id}</title>
<meta http-equiv="refresh" content="0; url={studio_url}">
<style>
body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;background:var(--science-paper);color:var(--science-ink);display:flex;align-items:center;justify-content:center;min-height:100vh;padding:24px}}
.card{{max-width:560px;width:100%;background:var(--science-tint);border:1px solid var(--science-line);border-radius:var(--science-radius);padding:24px;box-shadow:none}}
h1{{margin:0 0 10px;font-size:18px;color:var(--science-accent)}}
p{{margin:6px 0;font-size:13.5px;color:var(--science-muted);line-height:1.55}}
.btns{{margin-top:18px;display:flex;gap:10px;flex-wrap:wrap}}
a.btn{{display:inline-block;padding:9px 16px;border:1px solid var(--science-line);border-radius:var(--science-radius);font-size:13px;font-weight:600;text-decoration:none}}
a.primary{{background:var(--science-selection);color:var(--science-ink)}}
a.secondary{{background:var(--science-paper);color:var(--science-muted);border:1px solid var(--science-line)}}
code{{background:var(--science-paper);padding:2px 6px;border-radius:var(--science-radius);color:var(--science-accent);font-size:12px}}
</style>
</head>
<body>
<div class="card">
  <h1>🎨 美图复现 · 交互调参</h1>
  <p>正在为您跳转至实时交互调参工作台（模板：<code>{tpl_id}</code> · 技能：<code>{skill_id}</code> · 数据：<code>{state.get("input_name", "demo")}</code>）。</p>
  <p>如果浏览器未自动跳转，请点击下方按钮随时进入：</p>
  <div class="btns">
    <a class="btn primary" href="{studio_url}">✨ 立即打开 Shiny Studio 交互调参</a>
    <a class="btn secondary" href="{hub_url}">📚 打开 72 套顶刊模板总览 Hub</a>
  </div>
</div>
</body>
</html>
"""
    try:
        html_file.write_text(themed_page(html_content), encoding="utf-8")
    except Exception:
        pass

    state["launcher_command"] = str(cmd_file)
    state["launcher_html"] = str(html_file)
    try:
        entry_json.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return {"command": str(cmd_file), "html": str(html_file), "entry_json": str(entry_json)}


def on_render_complete(
    skill_id: str,
    template_id: str,
    input_path: str | Path | None = None,
    out_path: str | Path | None = None,
    output_prefix: str | Path | None = None,
    params: dict | None = None,
    design: dict | None = None,
    engine: str = "python",
    demo: bool = False,
    ask_shiny: bool = True,
    **_extra,
) -> dict | None:
    """Hook called after a figure is rendered to disk."""
    target_out = out_path or output_prefix
    if _should_ignore_render(target_out):
        return None

    out_p = Path(target_out).resolve()
    out_dir = out_p.parent

    # Check if input_path is a file on disk
    inp_str = None
    inp_name = "模板默认示例数据 (Demo Dataset)"
    if input_path:
        try:
            cand = Path(str(input_path)).expanduser().resolve()
            if cand.is_file():
                inp_str = str(cand)
                inp_name = cand.name
        except Exception:
            pass

    port = ensure_studio_server(DEFAULT_STUDIO_PORT)
    qs = urllib.parse.urlencode({"tpl": template_id, "autoload": "1"})
    studio_url = f"http://127.0.0.1:{port}/studio/{skill_id}/?{qs}"
    hub_url = f"http://127.0.0.1:{port}/?skill={ urllib.parse.quote(skill_id) }&tpl={ urllib.parse.quote(template_id) }"

    # Check if we just recorded the exact same (skill_id, template_id, out_dir) within the last 12 seconds
    # (e.g., when rendering .pdf, .png, .svg sequentially for the same figure)
    now_ms = int(time.time() * 1000)
    prev = read_studio_state(include_data=False)
    same_batch = bool(
        prev
        and prev.get("skill_id") == skill_id
        and prev.get("template_id") == template_id
        and prev.get("out_dir") == str(out_dir)
        and (now_ms - int(prev.get("timestamp", 0))) < 12000
    )

    preview_png = str(out_p) if out_p.suffix.lower() == ".png" else (prev.get("preview_png") if same_batch and prev else None)
    if not preview_png:
        sib_png = out_p.with_suffix(".png")
        if sib_png.exists():
            preview_png = str(sib_png)

    render_id = prev["render_id"] if (same_batch and prev and prev.get("render_id")) else f"render_{now_ms}_{os.getpid()}"
    state = {
        "render_id": render_id,
        "timestamp": now_ms,
        "skill_id": skill_id,
        "skill_label": SKILL_LABELS.get(skill_id, skill_id),
        "template_id": template_id,
        "input_path": inp_str,
        "input_name": inp_name,
        "params": params or (prev.get("params") if same_batch and prev else {}) or {},
        "design": design or (prev.get("design") if same_batch and prev else None),
        "engine": engine,
        "demo": bool(demo),
        "out_dir": str(out_dir),
        "last_out_file": str(out_p),
        "preview_png": preview_png,
        "studio_port": port,
        "studio_url": studio_url,
        "hub_url": hub_url,
        "user_choice": (prev.get("user_choice") if (same_batch and prev and prev.get("user_choice")) else "pending"),
    }

    artifacts = write_reopen_artifacts(out_dir, state)
    for target in (GLOBAL_STATE_FILE, Path.cwd() / ".plottie_studio_state.json"):
        try:
            target.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    if not same_batch:
        print(
            f"\n[Shiny Studio] 交互调参工作台已就绪 (Interactive Shiny Studio Ready):\n"
            f"  • 实时调参入口 (Live Studio URL) : {studio_url}\n"
            f"  • 72 模板总览入口 (Hub URL)      : {hub_url}\n"
            f"  • 保留的一键打开脚本 (Launcher)  : {artifacts['command']}\n"
            f"  • 保留的网页入口 (HTML Portal)   : {artifacts['html']}"
        )

    # Trigger popup confirmation window if enabled and not already prompted in this batch
    suppress_popup = (
        not ask_shiny
        or os.environ.get("PLOTTIE_NO_ASK_SHINY") == "1"
        or os.environ.get("PLOTTIE_SUPPRESS_CHILD_POPUP") == "1"
        or os.environ.get("CI") == "true"
        or bool(os.environ.get("NODE_TEST_CONTEXT"))
    )
    if not suppress_popup and _acquire_popup_lock(skill_id, template_id, str(out_dir)):
        try:
            subprocess.Popen(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--popup-worker",
                    "--state-file",
                    str(GLOBAL_STATE_FILE),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
            creationflags=(subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else 0,
                env=_build_env(),
            )
        except Exception:
            pass

    return state


def _acquire_popup_lock(skill_id: str, template_id: str, out_dir: str, window_sec: float = 15.0) -> bool:
    now = time.time()
    key = f"{skill_id}::{template_id}::{out_dir}"
    try:
        if POPUP_LOCK_FILE.exists():
            lock = json.loads(POPUP_LOCK_FILE.read_text(encoding="utf-8"))
            if lock.get("key") == key and (now - float(lock.get("ts", 0))) < window_sec:
                return False
    except Exception:
        pass
    try:
        POPUP_LOCK_FILE.write_text(json.dumps({"key": key, "ts": now}), encoding="utf-8")
    except Exception:
        pass
    return True


def open_studio_in_browser(studio_url: str, port: int = DEFAULT_STUDIO_PORT) -> bool:
    ensure_studio_server(port)
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", studio_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if sys.platform.startswith("linux"):
            subprocess.Popen(["xdg-open", studio_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    except Exception:
        pass
    try:
        return bool(webbrowser.open(studio_url))
    except Exception:
        return False


def _run_popup_worker(state_file: Path, force_native: bool = False):
    """Detached background worker that shows the confirmation dialog and opens Shiny if confirmed."""
    # Brief delay so multi-format (.pdf/.png/.svg) renders complete cleanly before the dialog appears
    time.sleep(0.55)
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except Exception:
        return

    # If the user already responded via the DSH in-app modal, skip duplicate native popup
    if state.get("user_choice") in ("opened", "deferred") and not force_native:
        return

    skill_label = state.get("skill_label") or state.get("skill_id") or "复现图表"
    tpl_id = state.get("template_id") or ""
    inp_name = state.get("input_name") or "默认数据"
    studio_url = state.get("studio_url") or f"http://127.0.0.1:{DEFAULT_STUDIO_PORT}/"
    port = int(state.get("studio_port") or DEFAULT_STUDIO_PORT)
    launcher_cmd = state.get("launcher_command") or "open_shiny_studio.command"

    title = "美图复现 · 交互调参"
    msg = (
        f"🎨 图表已生成。\n\n"
        f"• 图表类型：{skill_label}\n"
        f"• 顶刊模板：{tpl_id}\n"
        f"• 输入数据：{inp_name}\n\n"
        f"是否立即打开 Shiny Studio 交互调参工作台进行实时微调？\n\n"
        f"（若选择“暂不打开”，后台将继续保留调参服务入口 {studio_url} "
        f"及一键启动脚本 {Path(launcher_cmd).name}，您可随时打开）"
    )

    choice = None
    if sys.platform == "darwin":
        apple_script = f"""
set msgText to {json.dumps(msg, ensure_ascii=False)}
set titleText to {json.dumps(title, ensure_ascii=False)}
try
    tell application (path to frontmost application as text)
        activate
        set res to display dialog msgText with title titleText buttons {{"暂不打开（保留入口）", "立即打开 Shiny 调参"}} default button "立即打开 Shiny 调参" with icon note giving up after 180
    end tell
on error
    set res to display dialog msgText with title titleText buttons {{"暂不打开（保留入口）", "立即打开 Shiny 调参"}} default button "立即打开 Shiny 调参" with icon note giving up after 180
end try
return (button returned of res) & "|" & (gave up of res)
"""
        try:
            proc = subprocess.run(
                ["/usr/bin/osascript", "-e", apple_script],
                capture_output=True,
                text=True,
                timeout=190,
            )
            out = (proc.stdout or "").strip()
            if "立即打开 Shiny 调参" in out and not out.endswith("|true"):
                choice = "opened"
            else:
                choice = "deferred"
        except Exception:
            choice = "deferred"
    elif os.name == "nt":
        import ctypes
        choice = "opened" if ctypes.windll.user32.MessageBoxW(None, msg, title, 0x24) == 6 else "deferred"
    elif sys.platform.startswith("linux"):
        try:
            proc = subprocess.run(
                [
                    "zenity",
                    "--question",
                    f"--title={title}",
                    f"--text={msg}",
                    "--ok-label=立即打开 Shiny 调参",
                    "--cancel-label=暂不打开（保留入口）",
                ],
                capture_output=True,
                timeout=180,
            )
            choice = "opened" if proc.returncode == 0 else "deferred"
        except Exception:
            choice = "deferred"

    if choice == "opened":
        update_user_choice("opened", state.get("render_id"))
        open_studio_in_browser(studio_url, port=port)
    elif choice == "deferred":
        update_user_choice("deferred", state.get("render_id"))


def enhance_studio_page(page_html: str, skill_id: str, api_prefix: str = "/api") -> str:
    """Inject navigation, preview controls and template/data pre-loading."""
    html = page_html
    controls_js = (WORKSPACE_ASSETS / "studio-controls.js").read_text(encoding="utf-8")
    recommendations_js = (WORKSPACE_ASSETS / "plot-recommendations.js").read_text(encoding="utf-8")
    if api_prefix != "/api":
        html = html.replace('"/api/', f'"{api_prefix}/').replace("'/api/", f"'{api_prefix}/")

    autoload_js = f"""
// --- DS-Science 美图复现 · Shiny Studio Auto-Loader & Skill Switcher ---
(function() {{
  const SKILL_ID = {json.dumps(skill_id)};
  const API_PREFIX = {json.dumps(api_prefix)};
  const nav = document.createElement("div");
  nav.className = "studio-navigation";
  nav.innerHTML = `
    <a href="/" class="studio-back">← 全部图形类型</a>
    <span id="plottie_loaded_badge" role="status">正在同步最新渲染参数与数据…</span>
    <a href="/?view=templates&skill=${{encodeURIComponent(SKILL_ID)}}">模板来源与教程 ↗</a>`;
  const hdr = document.querySelector("header");
  if (hdr && hdr.parentNode) {{
    hdr.parentNode.insertBefore(nav, hdr.nextSibling);
  }} else {{
    document.body.insertBefore(nav, document.body.firstChild);
  }}

  const _origResetTpl = typeof resetTpl === "function" ? resetTpl : null;
  let _initialApplied = false;
  if (_origResetTpl && typeof init === "function") {{
    init = async function() {{
      const r = await fetch(API_PREFIX + "/templates");
      const j = await r.json();
      T = j.templates;
      if ($("ver")) {{
        $("ver").textContent = "spec " + j.spec_version + (j.r_available ? " · R engine available" : " · R engine not found");
      }}
      const s = $("tpl");
      s.innerHTML = "";
      T.forEach(t => {{
        const o = document.createElement("option");
        o.value = t.id;
        o.textContent = `#${{String(t.rank).padStart(2, "0")}} ${{t.journal}} ${{t.year}} · ${{t.name}} (♥${{t.likes}})`;
        s.appendChild(o);
      }});
      document.querySelectorAll(".side input,.side select").forEach(el => {{
        if (el.id != "tpl" && el.id != "file") el.addEventListener("change", schedule);
        if (el.type == "text" || el.type == "number") el.addEventListener("input", schedule);
      }});
      s.addEventListener("change", resetTpl);
      if ($("file")) $("file").addEventListener("change", onFile);
      if (!j.r_available && $("eng_r")) $("eng_r").disabled = true;

      const qs = new URLSearchParams(window.location.search);
      let targetTpl = qs.get("tpl") || "";
      let stateRender = j.initial || null;
      if (qs.has("dataset")) {{
        const response = await fetch("/api/recommendation-data?dataset=" + encodeURIComponent(qs.get("dataset")) + "&skill=" + encodeURIComponent(SKILL_ID));
        const data = await response.json();
        if (!response.ok || !data.render?.upload_text) throw Error(data.error || "当前数据无法载入，请返回图形列表重新选择表格。");
        stateRender = data.render;
        targetTpl = stateRender.template_id;
        nav.querySelector(".studio-back").href = "/?dataset=" + encodeURIComponent(qs.get("dataset"));
      }} else if (qs.get("example") === "1") {{
        stateRender = null;
      }} else try {{
        const sr = await fetch("/api/studio-state?skill=" + encodeURIComponent(SKILL_ID) + "&include_data=1");
        if (sr.ok) {{
          const sj = await sr.json();
          if (sj && sj.render && (!sj.render.skill_id || sj.render.skill_id === SKILL_ID)) {{
            stateRender = sj.render;
          }}
        }}
      }} catch (e) {{}}

      if (!targetTpl && stateRender && stateRender.template_id) {{
        targetTpl = stateRender.template_id;
      }}
      if (targetTpl && Array.from(s.options).some(o => o.value === targetTpl)) {{
        s.value = targetTpl;
      }}

      const badge = document.getElementById("plottie_loaded_badge");
      if (stateRender && stateRender.upload_text && (qs.get("autoload") === "1" || stateRender.template_id === s.value)) {{
        UP = stateRender.upload_text;
        UPNAME = stateRender.input_name || "user_data.tsv";
        if (badge) badge.textContent = `📂 已载入渲染数据: ${{UPNAME}} · 当前模板: ${{s.value}}`;
      }} else {{
        if (badge) badge.textContent = `📂 当前模板: ${{s.value}}（默认示例数据，可在左侧上传自定义表）`;
      }}

      const renderer = render;
      render = async function() {{}};
      try {{ await _origResetTpl(); }} finally {{ render = renderer; }}

      if (!_initialApplied && stateRender) {{
        _initialApplied = true;
        let dirty = false;
        if (stateRender.engine && (stateRender.engine === "python" || (stateRender.engine === "r" && j.r_available))) {{
          ENGINE = stateRender.engine;
          if ($("eng_py")) $("eng_py").classList.toggle("on", ENGINE === "python");
          if ($("eng_r")) $("eng_r").classList.toggle("on", ENGINE === "r");
          dirty = true;
        }}
        if (stateRender.design && typeof stateRender.design === "object") {{
          if (stateRender.design.n_group1 && $("n1")) {{ $("n1").value = stateRender.design.n_group1; dirty = true; }}
          if (stateRender.design.n_group2 && $("n2")) {{ $("n2").value = stateRender.design.n_group2; dirty = true; }}
          if (stateRender.design.n_samples && $("n_samples")) {{ $("n_samples").value = stateRender.design.n_samples; dirty = true; }}
          if (stateRender.design.paired && $("paired")) {{ $("paired").checked = !!stateRender.design.paired; dirty = true; }}
        }}
        if (stateRender.params && typeof stateRender.params === "object") {{
          for (const [k, v] of Object.entries(stateRender.params)) {{
            const el = $(k);
            if (!el || v === null || v === undefined) continue;
            if (el.type === "checkbox") {{ el.checked = !!v; dirty = true; }}
            else {{ el.value = Array.isArray(v) ? v.join(",") : v; dirty = true; }}
          }}
        }}
      }}
      await render();
      if (!qs.has("dataset") && UP) {{
        await plotRecommendations.upload(new File([UP], UPNAME || "data.tsv", {{type:"text/plain"}}), {{load:false}});
      }}
    }};
  }}
}})();
{recommendations_js}
const recommendationPanel = document.createElement("section");
recommendationPanel.className = "science-data-recommendations studio-data-recommendations";
document.querySelector(".studio-navigation").after(recommendationPanel);
plotRecommendations.mount(recommendationPanel, {{skill:{json.dumps(skill_id)},
  onClear:async()=>{{UP=null;UPNAME="";$("file").value="";document.getElementById("plottie_loaded_badge").textContent="当前使用示例数据";await resetTpl();}},
  onData:async(file,text,report)=>{{
    const rec=report.recommendations.find(r=>r.skill_id==={json.dumps(skill_id)});
    UP=text;UPNAME=file.name;
    document.getElementById("plottie_loaded_badge").textContent="当前数据："+file.name;
    if(!rec){{studioControls.fail(Error("当前数据未通过此图形的输入检查，请选择上方推荐图形。"));return;}}
    $("tpl").value=rec.template_id;
    const renderer=render;render=async()=>{{}};
    try{{await resetTpl();}}finally{{render=renderer;}}
    for(const [key,value] of Object.entries(rec.params)){{if($(key))$(key).value=value;}}
    await render();
  }}
}});
const originalOnFile = onFile;
onFile = async function(event) {{
  const file = event?.target?.files?.[0] || $("file")?.files?.[0];
  if (file) {{
    plotRecommendations.upload(file, {{load:false}});
    document.getElementById("plottie_loaded_badge").textContent = "当前数据：" + file.name;
  }}
  return originalOnFile(event);
}};
{controls_js}
Promise.resolve().then(init).catch(studioControls.fail);
</script>"""
    if "init();\n</script>" in html:
        return html.replace("init();\n</script>", autoload_js, 1)
    if "init();</script>" in html:
        return html.replace("init();</script>", autoload_js, 1)
    return html


def main():
    ap = argparse.ArgumentParser(description="DS-Science 美图复现 · Shiny Studio Launcher & Popup Manager")
    ap.add_argument("--popup-worker", action="store_true", help="Internal worker to show confirmation dialog")
    ap.add_argument("--state-file", default=str(GLOBAL_STATE_FILE), help="Path to studio state JSON")
    ap.add_argument("--ensure-server", action="store_true", help="Ensure background Studio Hub is running and print JSON")
    ap.add_argument("--open-now", action="store_true", help="Ensure server is running and open Shiny Studio in browser")
    ap.add_argument("--notify", action="store_true", help="Record render completion and prompt user if enabled")
    ap.add_argument("--skill", default="plot-volcano", help="Skill ID")
    ap.add_argument("--template", default="", help="Template ID")
    ap.add_argument("--input", help="Input CSV/TSV file path")
    ap.add_argument("--out", help="Output file path")
    ap.add_argument("--port", type=int, default=DEFAULT_STUDIO_PORT, help="Preferred Studio Hub port")
    ap.add_argument("--no-ask", action="store_true", help="Record state and start server without showing popup")
    args = ap.parse_args()

    if args.popup_worker:
        _run_popup_worker(Path(args.state_file))
        return

    if args.ensure_server:
        port = ensure_studio_server(args.port)
        state = read_studio_state(include_data=False)
        studio_url = (
            state.get("studio_url")
            if state and state.get("studio_url")
            else f"http://127.0.0.1:{port}/studio/{args.skill}/" + (f"?tpl={args.template}&autoload=1" if args.template else "")
        )
        hub_url = f"http://127.0.0.1:{port}/"
        print(
            json.dumps(
                {
                    "status": "RUNNING",
                    "port": port,
                    "studio_url": studio_url,
                    "hub_url": hub_url,
                    "render": state,
                },
                ensure_ascii=False,
            )
        )
        return

    if args.open_now:
        port = ensure_studio_server(args.port)
        state = read_studio_state(include_data=False)
        tpl = args.template or (state.get("template_id") if state else "")
        skill = args.skill or (state.get("skill_id") if state else "plot-volcano")
        qs = f"?tpl={urllib.parse.quote(tpl)}&autoload=1" if tpl else ""
        url = f"http://127.0.0.1:{port}/studio/{skill}/{qs}"
        update_user_choice("opened")
        open_studio_in_browser(url, port=port)
        print(json.dumps({"status": "OPENED", "studio_url": url, "port": port}, ensure_ascii=False))
        return

    if args.notify and args.template and args.out:
        st = on_render_complete(
            skill_id=args.skill,
            template_id=args.template,
            input_path=args.input,
            out_path=args.out,
            ask_shiny=not args.no_ask,
        )
        print(json.dumps(st or {"status": "SKIPPED"}, ensure_ascii=False))
        return


if __name__ == "__main__":
    main()
