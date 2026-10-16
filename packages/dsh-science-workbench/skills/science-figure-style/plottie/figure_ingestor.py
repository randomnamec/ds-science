#!/usr/bin/env python3
"""Automated Figure Analysis, 1:1 Dual-Engine Reproduction & Library Ingestion (Spec v2.0.0).

Given any new scientific figure (PNG/JPG/WebP) and optional data/metadata:
  1. Analyzes visual geometry, frame style (box vs classic L-axis), grid lines, background,
     and dominant scientific color palette (col_up, col_down, col_ns, col_highlight, palette_hex).
  2. Automatically infers (or accepts) the target plotting skill among the 7 Spec v2.0.0 skills
     and selects the closest structural baseline template.
  3. Synthesizes a complete Spec v2.0.0 template definition and validates/prepares its dataset.
  4. Registers the template into `<skill>/spec/templates.json` and `catalog_v2.json`.
  5. Renders 1:1 reproductions via BOTH the Python engine and the R ggplot2 engine, exports
     standalone `.py` and `.R` scripts, and produces a 3-way comparison image
     (`Original Input Figure | Python 1:1 Engine | R 1:1 Engine`).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parent
DEV_ARCHIVE_SKILLS = Path("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/skills")
DEV_PYLIB = Path("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib")
for candidate_pylib in (SKILLS_ROOT.parent / "_pylib", DEV_PYLIB):
    if candidate_pylib.exists() and str(candidate_pylib) not in sys.path:
        sys.path.insert(0, str(candidate_pylib))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SKILL_MAP = {
    "plot-volcano": {"skill_id": "plot-volcano", "category": "volcano", "prefix": "volcano", "py_engine": "python/volcano_engine.py", "r_engine": "R/volcano_engine.R"},
    "volcano": {"skill_id": "plot-volcano", "category": "volcano", "prefix": "volcano", "py_engine": "python/volcano_engine.py", "r_engine": "R/volcano_engine.R"},
    "plot-pca": {"skill_id": "plot-pca", "category": "pca", "prefix": "pca", "py_engine": "python/pca_engine.py", "r_engine": "R/pca_engine.R"},
    "pca": {"skill_id": "plot-pca", "category": "pca", "prefix": "pca", "py_engine": "python/pca_engine.py", "r_engine": "R/pca_engine.R"},
    "plot-heatmap": {"skill_id": "plot-heatmap", "category": "heatmap", "prefix": "heatmap", "py_engine": "python/heatmap_engine.py", "r_engine": "R/heatmap_engine.R"},
    "heatmap": {"skill_id": "plot-heatmap", "category": "heatmap", "prefix": "heatmap", "py_engine": "python/heatmap_engine.py", "r_engine": "R/heatmap_engine.R"},
    "plot-gsea": {"skill_id": "plot-gsea", "category": "gsea", "prefix": "gsea", "py_engine": "python/gsea_engine.py", "r_engine": "R/gsea_engine.R"},
    "gsea": {"skill_id": "plot-gsea", "category": "gsea", "prefix": "gsea", "py_engine": "python/gsea_engine.py", "r_engine": "R/gsea_engine.R"},
    "plot-enrichment-dot": {"skill_id": "plot-enrichment-dot", "category": "enrichment_dot", "prefix": "enrichment_dot", "py_engine": "python/enrichment_dot_engine.py", "r_engine": "R/enrichment_dot_engine.R"},
    "enrichment_dot": {"skill_id": "plot-enrichment-dot", "category": "enrichment_dot", "prefix": "enrichment_dot", "py_engine": "python/enrichment_dot_engine.py", "r_engine": "R/enrichment_dot_engine.R"},
    "plot-enrichment-bar": {"skill_id": "plot-enrichment-bar", "category": "enrichment_bar", "prefix": "enrichment_bar", "py_engine": "python/enrichment_bar_engine.py", "r_engine": "R/enrichment_bar_engine.R"},
    "enrichment_bar": {"skill_id": "plot-enrichment-bar", "category": "enrichment_bar", "prefix": "enrichment_bar", "py_engine": "python/enrichment_bar_engine.py", "r_engine": "R/enrichment_bar_engine.R"},
    "plot-wgcna": {"skill_id": "plot-wgcna", "category": "wgcna", "prefix": "wgcna", "py_engine": "python/wgcna_engine.py", "r_engine": "R/wgcna_engine.R"},
    "wgcna": {"skill_id": "plot-wgcna", "category": "wgcna", "prefix": "wgcna", "py_engine": "python/wgcna_engine.py", "r_engine": "R/wgcna_engine.R"},
}


def _rgb_to_hex(rgb: tuple[int, int, int] | np.ndarray) -> str:
    r, g, b = int(round(rgb[0])), int(round(rgb[1])), int(round(rgb[2]))
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def _extract_palette(arr: np.ndarray, max_colors: int = 8) -> dict:
    """Deterministic chromaticity clustering of scientific figure pixels."""
    # Downsample for fast analysis
    step_y = max(1, arr.shape[0] // 240)
    step_x = max(1, arr.shape[1] // 240)
    sub = arr[::step_y, ::step_x, :3].reshape(-1, 3).astype(np.float32)

    cmax = sub.max(axis=1)
    cmin = sub.min(axis=1)
    delta = cmax - cmin
    sat = np.where(cmax > 0, delta / np.maximum(cmax, 1.0), 0.0)
    val = cmax / 255.0

    # Chromatic pixels: non-white, non-black, meaningful saturation
    chrom_mask = (sat >= 0.20) & (val >= 0.16) & (val <= 0.96)
    neutral_mask = (sat < 0.16) & (val >= 0.30) & (val <= 0.86)

    # Neutral grey estimate
    if np.any(neutral_mask):
        med_grey = np.median(sub[neutral_mask], axis=0)
        col_ns = _rgb_to_hex(med_grey)
    else:
        col_ns = "#BDBDBD"

    chrom = sub[chrom_mask]
    if len(chrom) < 20:
        chrom = sub[(val >= 0.18) & (val <= 0.92)]

    palette_rgb: list[np.ndarray] = []
    counts: list[int] = []
    if len(chrom) > 0:
        # Quantize to 16-level bins in RGB and merge nearby bins (DeltaE >= 36)
        q = (chrom // 16.0).astype(np.int32)
        keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
        uniq, inv, cnts = np.unique(keys, return_inverse=True, return_counts=True)
        order = np.argsort(-cnts)
        for idx in order:
            if cnts[idx] < max(3, int(len(chrom) * 0.004)):
                continue
            mean_rgb = chrom[inv == idx].mean(axis=0)
            if all(np.linalg.norm(mean_rgb - prev) >= 36.0 for prev in palette_rgb):
                palette_rgb.append(mean_rgb)
                counts.append(int(cnts[idx]))
            if len(palette_rgb) >= max_colors:
                break

    default_pal = ["#D64541", "#2E75B6", "#2CA02C", "#E69F00", "#7E57C2", "#00A087", "#F39B7F", "#8491B4"]
    palette_hex = [_rgb_to_hex(c) for c in palette_rgb]
    for dhex in default_pal:
        if len(palette_hex) >= max_colors:
            break
        if dhex not in palette_hex:
            palette_hex.append(dhex)

    # Separate warm (R > B) vs cool (B >= R or G > R) for col_up and col_down
    warm_candidates = [c for c in palette_rgb if (c[0] - c[2]) >= 18]
    cool_candidates = [c for c in palette_rgb if (c[2] - c[0]) >= 10 or (c[1] - c[0]) >= 15]

    col_up = _rgb_to_hex(warm_candidates[0]) if warm_candidates else palette_hex[0]
    col_down = _rgb_to_hex(cool_candidates[0]) if cool_candidates else (palette_hex[1] if len(palette_hex) > 1 else "#2E75B6")
    if col_down == col_up and len(palette_hex) > 1:
        col_down = next((h for h in palette_hex if h != col_up), "#2E75B6")
    col_highlight = next((h for h in palette_hex if h not in (col_up, col_down)), "#2CA02C")

    return {
        "palette_hex": palette_hex[:max_colors],
        "col_up": col_up,
        "col_down": col_down,
        "col_ns": col_ns,
        "col_highlight": col_highlight,
        "chromatic_fraction": round(float(np.mean(chrom_mask)), 4),
    }


def _detect_frame_and_grid(arr: np.ndarray) -> dict:
    """Detect background hex, box vs classic L-frame, and interior grid lines."""
    h, w, _ = arr.shape
    border = np.concatenate([arr[0, :, :3], arr[-1, :, :3], arr[:, 0, :3], arr[:, -1, :3]], axis=0)
    bg_rgb = np.median(border, axis=0)
    bg_color = _rgb_to_hex(bg_rgb)

    gray = arr[:, :, :3].mean(axis=2)
    dark = gray < 110.0

    # Check inner 10%..92% region for strong horizontal and vertical axis lines
    y0, y1 = int(h * 0.05), int(h * 0.94)
    x0, x1 = int(w * 0.06), int(w * 0.95)
    roi = dark[y0:y1, x0:x1]
    rh, rw = roi.shape
    row_density = roi.mean(axis=1)
    col_density = roi.mean(axis=0)

    top_has_line = bool(np.max(row_density[: max(2, rh // 3)]) > 0.48)
    bot_has_line = bool(np.max(row_density[max(0, 2 * rh // 3) :]) > 0.48)
    left_has_line = bool(np.max(col_density[: max(2, rw // 3)]) > 0.48)
    right_has_line = bool(np.max(col_density[max(0, 2 * rw // 3) :]) > 0.48)

    frame = "box" if (top_has_line and bot_has_line and left_has_line and right_has_line) else "classic"

    # Check light grey grid lines inside central region
    mid = gray[int(h * 0.22) : int(h * 0.78), int(w * 0.22) : int(w * 0.78)]
    light_line = (mid >= 205.0) & (mid <= 242.0)
    grid_rows = np.sum(light_line.mean(axis=1) > 0.55)
    grid_cols = np.sum(light_line.mean(axis=0) > 0.55)
    grid = bool((grid_rows >= 2) or (grid_cols >= 2))

    return {
        "bg_color": bg_color,
        "frame": frame,
        "grid": grid,
        "axis_line_width": 1.0 if frame == "box" else 0.85,
    }


def _infer_skill_and_base_template(arr: np.ndarray, pal_info: dict, frame_info: dict, skill_hint: str | None = None) -> tuple[str, str, str]:
    """Infer target skill_id and closest base_template_id from visual structure."""
    if skill_hint and skill_hint != "auto":
        key = skill_hint.strip().lower()
        if key not in SKILL_MAP:
            raise ValueError(f"Unsupported skill: {skill_hint}. Supported: { sorted(set(v['skill_id'] for v in SKILL_MAP.values())) }")
        skill_id = SKILL_MAP[key]["skill_id"]
    else:
        h, w, _ = arr.shape
        aspect = w / max(h, 1)
        cf = pal_info["chromatic_fraction"]
        # Spatial distribution of chromatic pixels in the interior
        sub = arr[int(h * 0.12) : int(h * 0.85), int(w * 0.15) : int(w * 0.88), :3].astype(np.float32)
        sat = (sub.max(axis=2) - sub.min(axis=2)) / np.maximum(sub.max(axis=2), 1.0)
        val = sub.max(axis=2) / 255.0
        cm = (sat >= 0.20) & (val >= 0.16) & (val <= 0.96)
        upper_half = float(cm[: cm.shape[0] // 2, :].mean())
        lower_half = float(cm[cm.shape[0] // 2 :, :].mean())
        horiz_runs = float(np.mean(cm[:, 1:] & cm[:, :-1]))
        vert_runs = float(np.mean(cm[1:, :] & cm[:-1, :]))

        if cf > 0.34:
            skill_id = "plot-heatmap"
        elif horiz_runs > vert_runs * 1.35 and cf > 0.08:
            skill_id = "plot-enrichment-bar"
        elif upper_half > lower_half * 1.25 and 0.72 <= aspect <= 1.38:
            skill_id = "plot-volcano"
        elif aspect >= 1.35 and cf < 0.15:
            skill_id = "plot-gsea"
        elif frame_info["grid"] and cf < 0.12:
            skill_id = "plot-enrichment-dot"
        else:
            skill_id = "plot-pca"

    # Choose closest single-panel base template in that skill
    spec_path = SKILLS_ROOT / skill_id / "spec" / "templates.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    defaults = spec.get("defaults", {})
    h, w, _ = arr.shape
    target_ar = w / max(h, 1)

    best_tpl = spec["templates"][0]
    best_score = 1e9
    for tpl in spec["templates"]:
        st = {**defaults, **tpl.get("style", {})}
        tw = float(st.get("width", 3.6))
        th = float(st.get("height", 3.4))
        ar_diff = abs((tw / max(th, 0.1)) - target_ar)
        frame_pen = 0.0 if st.get("frame") == frame_info["frame"] else 0.25
        # Prefer versatile single-panel templates without exotic extra column requirements
        req_pen = 0.4 * len(st.get("requires", []))
        score = ar_diff + frame_pen + req_pen
        if score < best_score:
            best_score = score
            best_tpl = tpl

    layout = best_tpl.get("style", {}).get("layout", defaults.get("layout", "single"))
    return skill_id, best_tpl["id"], layout


def analyze_figure(image_path: str | Path, skill_hint: str | None = None) -> dict:
    """Analyze a scientific figure image and return extracted visual recipe & parameters."""
    img_p = Path(image_path).resolve()
    if not img_p.exists():
        raise FileNotFoundError(f"Image not found: {img_p}")

    im = Image.open(img_p).convert("RGB")
    arr = np.asarray(im)
    h, w, _ = arr.shape
    aspect_ratio = round(w / max(h, 1), 3)
    height_in = 3.5
    width_in = round(max(2.8, min(6.2, height_in * aspect_ratio)), 2)

    pal_info = _extract_palette(arr)
    frame_info = _detect_frame_and_grid(arr)
    skill_id, base_template_id, layout = _infer_skill_and_base_template(arr, pal_info, frame_info, skill_hint)

    return {
        "status": "ANALYZED",
        "image_path": str(img_p),
        "width": int(w),
        "height": int(h),
        "width_px": int(w),
        "height_px": int(h),
        "aspect_ratio": aspect_ratio,
        "recommended_figsize": [width_in, height_in],
        "inferred_skill": skill_id,
        "base_template_id": base_template_id,
        "layout": layout,
        "frame": frame_info["frame"],
        "grid": frame_info["grid"],
        "palette_hex": pal_info["palette_hex"],
        "palette": pal_info,
        "frame_style": frame_info,
    }


def _build_skill_style(skill_id: str, base_style: dict, analysis: dict, user_params: dict | None = None) -> dict:
    """Adapt extracted colors, frame, grid, and aspect ratio to the target skill's style dict."""
    style = dict(base_style)
    pal = analysis["palette"]
    frm = analysis["frame_style"]
    w_in, h_in = analysis["recommended_figsize"]

    style["width"] = w_in
    style["height"] = h_in
    style["frame"] = frm["frame"]
    style["grid"] = frm["grid"]
    style["axis_line_width"] = frm["axis_line_width"]

    if skill_id == "plot-volcano":
        style["col_up"] = pal["col_up"]
        style["col_down"] = pal["col_down"]
        style["col_ns"] = pal["col_ns"]
        style["col_highlight"] = pal["col_highlight"]
        # Use single layout unless user explicitly asks for multi-contrast/complex
        if style.get("layout") in ("grid", "complex", "bubble") and not (user_params and "layout" in user_params):
            style["layout"] = "single"
            style["requires"] = []
        if style.get("label_color") == "group":
            style["label_color"] = "direction"
    elif skill_id == "plot-pca":
        style["palette"] = pal["palette_hex"]
        if "group_colors" in style and isinstance(style["group_colors"], dict):
            keys = list(style["group_colors"].keys())
            style["group_colors"] = {k: pal["palette_hex"][i % len(pal["palette_hex"])] for i, k in enumerate(keys)}
        if "ellipse_colors" in style and isinstance(style["ellipse_colors"], dict):
            keys = list(style["ellipse_colors"].keys())
            style["ellipse_colors"] = {k: pal["palette_hex"][i % len(pal["palette_hex"])] for i, k in enumerate(keys)}
    elif skill_id == "plot-heatmap":
        style["col_low"] = pal["col_down"]
        style["col_mid"] = "#FFFFFF"
        style["col_high"] = pal["col_up"]
        style["palette_hex"] = [pal["col_down"], "#FFFFFF", pal["col_up"]]
    elif skill_id == "plot-gsea":
        style["col_up"] = pal["col_up"]
        style["col_down"] = pal["col_down"]
        style["col_ns"] = pal["col_ns"]
        style["col_highlight"] = pal["col_highlight"]
        style["col_curve"] = pal["col_up"]
    elif skill_id == "plot-enrichment-dot":
        style["col_low"] = pal["col_down"]
        style["col_mid"] = pal["col_highlight"]
        style["col_high"] = pal["col_up"]
        style["cmap_colors"] = [pal["col_down"], pal["col_highlight"], pal["col_up"]]
    elif skill_id == "plot-enrichment-bar":
        style["col_up"] = pal["col_up"]
        style["col_down"] = pal["col_down"]
        style["col_ns"] = pal["col_ns"]
    elif skill_id == "plot-wgcna":
        style["col_pos"] = pal["col_up"]
        style["col_mid"] = "#FFFFFF"
        style["col_neg"] = pal["col_down"]
        style["col_accent"] = pal["col_highlight"]
        style["col_bar"] = pal["col_up"]

    if user_params:
        style.update(user_params)
    return style


def _compose_three_way_comparison(
    orig_path: Path,
    py_png: Path,
    r_png: Path | None,
    out_path: Path,
    title: str,
    palette_hex: list[str],
) -> None:
    """Create a 3-panel comparison image: Original Input | Python 1:1 | R 1:1 with palette header."""
    imgs = [("Original Reference Figure", Image.open(orig_path).convert("RGB"))]
    if py_png.exists():
        imgs.append(("Python 1:1 Engine", Image.open(py_png).convert("RGB")))
    if r_png and r_png.exists():
        imgs.append(("R ggplot2 1:1 Engine", Image.open(r_png).convert("RGB")))

    target_h = 540
    resized = []
    for label, im in imgs:
        scale = target_h / max(im.height, 1)
        nw = max(180, int(round(im.width * scale)))
        resized.append((label, im.resize((nw, target_h), Image.Resampling.LANCZOS)))

    pad = 18
    header_h = 68
    total_w = sum(im.width for _, im in resized) + pad * (len(resized) + 1)
    total_h = header_h + target_h + pad * 2

    canvas = Image.new("RGB", (total_w, total_h), (248, 250, 252))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()

    draw.rectangle([0, 0, total_w, 42], fill=(15, 23, 42))
    draw.text((pad, 13), title, fill=(248, 250, 252), font=font)

    # Draw extracted color swatches on top-right
    sx = total_w - pad - len(palette_hex[:6]) * 24
    for hex_c in palette_hex[:6]:
        rgb = tuple(int(hex_c.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
        draw.rectangle([sx, 11, sx + 18, 29], fill=rgb, outline=(255, 255, 255))
        sx += 24

    x = pad
    for label, im in resized:
        draw.text((x + 6, 48), label, fill=(30, 41, 59), font=font)
        draw.rectangle([x - 1, header_h - 1, x + im.width + 1, header_h + target_h + 1], outline=(203, 213, 225))
        canvas.paste(im, (x, header_h))
        x += im.width + pad

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")


def _load_py_engine_by_skill(skill_id: str):
    info = SKILL_MAP[skill_id]
    sdir = SKILLS_ROOT / skill_id
    eng_path = sdir / info["py_engine"]
    mod_name = f"ing_eng_{info['prefix']}"
    spec = importlib.util.spec_from_file_location(mod_name, eng_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def ingest_figure(
    image_path: str | Path,
    skill: str | None = None,
    template_id: str | None = None,
    name: str | None = None,
    journal: str = "Custom / User Figure",
    year: int = 2026,
    figure_panel: str = "Custom",
    doi: str = "",
    input_path: str | Path | None = None,
    params: dict | None = None,
    output_dir: str | Path | None = None,
    register_in_library: bool = True,
    with_r: bool = True,
    rscript: str = "/Users/aya/miniconda3/bin/Rscript",
) -> dict:
    """Analyze a new figure, synthesize a Spec v2.0.0 template, reproduce in Python + R, and add to library."""
    analysis = analyze_figure(image_path, skill_hint=skill)
    skill_id = analysis["inferred_skill"]
    info = SKILL_MAP[skill_id]
    sdir = SKILLS_ROOT / skill_id
    spec_path = sdir / "spec" / "templates.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    img_p = Path(analysis["image_path"])
    digest = hashlib.sha1(img_p.read_bytes()).hexdigest()[:6]
    tid = template_id.strip() if template_id else f"{info['prefix']}_custom_{digest}"
    if not tid.startswith(f"{info['prefix']}_"):
        tid = f"{info['prefix']}_{tid}"

    base_tpl = next(
        (t for t in spec["templates"] if t["id"] == analysis["base_template_id"]),
        spec["templates"][0],
    )
    style = _build_skill_style(skill_id, base_tpl.get("style", {}), analysis, params)

    # Validate or clone dataset
    mod = _load_py_engine_by_skill(skill_id)
    ds_filename = f"{tid}.tsv"
    target_ds_path = sdir / "datasets" / ds_filename
    base_ds_path = sdir / "datasets" / base_tpl["demo_dataset"]

    if input_path:
        inp_p = Path(input_path).resolve()
        # Validate via skill's DataContract before registering
        mod.load_and_validate_data(str(inp_p))
        data_provenance = "author"
        source_ds_path = inp_p
    else:
        data_provenance = "synthetic"
        source_ds_path = base_ds_path

    existing_ranks = [int(t.get("rank", idx + 1)) for idx, t in enumerate(spec["templates"]) if t["id"] != tid]
    next_rank = (max(existing_ranks) + 1) if existing_ranks else 1

    new_tpl_entry = {
        "id": tid,
        "rank": next_rank,
        "plot_id": f"custom_{digest}",
        "likes": 100,
        "views": 100,
        "name": name or f"Auto-reconstructed {info['category']} template from {img_p.name}",
        "journal": journal,
        "year": int(year),
        "doi": doi,
        "figure_panel": figure_panel,
        "provenance": {
            "data": data_provenance,
            "style": "auto_reconstructed_from_figure",
            "source_image": img_p.name,
            "base_template_id": base_tpl["id"],
            "extracted_palette": analysis["palette"]["palette_hex"],
        },
        "demo_dataset": ds_filename,
        "style": style,
    }

    # Backup original spec in case register_in_library=False
    orig_spec_text = spec_path.read_text(encoding="utf-8")
    created_ds = not target_ds_path.exists()

    try:
        shutil.copyfile(source_ds_path, target_ds_path)
        updated_templates = [t for t in spec["templates"] if t["id"] != tid] + [new_tpl_entry]
        spec["templates"] = updated_templates
        spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")

        out_root = Path(output_dir).resolve() if output_dir else (sdir / "previews")
        out_root.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        pylibs = [str(p) for p in (SKILLS_ROOT.parent / "_pylib", DEV_PYLIB) if p.exists()]
        if pylibs:
            env["PYTHONPATH"] = ":".join(pylibs + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))

        rendered_files = []
        # 1. Render with Python engine (PDF, PNG, SVG)
        for ext in ("pdf", "png", "svg"):
            out_f = out_root / f"{tid}_py.{ext}"
            rc = subprocess.call(
                [
                    sys.executable,
                    str(sdir / info["py_engine"]),
                    "--input",
                    str(target_ds_path),
                    "--template",
                    tid,
                    "--out",
                    str(out_f),
                ],
                env=env,
                stdout=sys.stderr,
            )
            if rc != 0:
                raise RuntimeError(f"Python engine failed rendering {tid} ({ext})")
            rendered_files.append(str(out_f))

        # 2. Export standalone Python and R scripts
        mod_reloaded = _load_py_engine_by_skill(skill_id)
        py_script_path = out_root / f"{tid}_standalone.py"
        r_script_path = out_root / f"{tid}_standalone.R"
        py_script_path.write_text(
            mod_reloaded.generate_python_script(tid, {}, str(target_ds_path)), encoding="utf-8"
        )
        r_script_path.write_text(
            mod_reloaded.generate_r_script(tid, {}, str(target_ds_path)), encoding="utf-8"
        )
        rendered_files.extend([str(py_script_path), str(r_script_path)])

        # 3. Render with R engine (if enabled and Rscript exists)
        r_png_path = None
        r_exe = rscript if Path(rscript).exists() else shutil.which("Rscript")
        if with_r and r_exe:
            for ext in ("pdf", "png", "svg"):
                out_rf = out_root / f"{tid}_r.{ext}"
                rc = subprocess.call(
                    [
                        str(r_exe),
                        str(sdir / info["r_engine"]),
                        "--input",
                        str(target_ds_path),
                        "--template",
                        tid,
                        "--out",
                        str(out_rf),
                    ],
                    env=env,
                    stdout=sys.stderr,
                )
                if rc == 0 and out_rf.exists():
                    rendered_files.append(str(out_rf))
                    if ext == "png":
                        r_png_path = out_rf

        # 4. Build 3-way comparison image
        py_png_path = out_root / f"{tid}_py.png"
        cmp_path = out_root / f"{tid}_compare.png"
        _compose_three_way_comparison(
            img_p,
            py_png_path,
            r_png_path,
            cmp_path,
            f"{skill_id} :: {tid} ({journal} {year})",
            analysis["palette"]["palette_hex"],
        )
        rendered_files.append(str(cmp_path))

        if register_in_library:
            prev_dir = sdir / "previews"
            prev_dir.mkdir(parents=True, exist_ok=True)
            if cmp_path.resolve() != (prev_dir / f"{tid}_compare.png").resolve():
                shutil.copyfile(cmp_path, prev_dir / f"{tid}_compare.png")
            # Sync to DEV_ARCHIVE_SKILLS if present
            if DEV_ARCHIVE_SKILLS.exists() and (DEV_ARCHIVE_SKILLS / skill_id).exists():
                shutil.copyfile(spec_path, DEV_ARCHIVE_SKILLS / skill_id / "spec" / "templates.json")
                shutil.copyfile(target_ds_path, DEV_ARCHIVE_SKILLS / skill_id / "datasets" / ds_filename)
                (DEV_ARCHIVE_SKILLS / skill_id / "previews").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(cmp_path, DEV_ARCHIVE_SKILLS / skill_id / "previews" / f"{tid}_compare.png")

            # Rebuild catalog_v2.json
            from studio_hub import build_catalog
            cat = build_catalog(save=True)
            if DEV_ARCHIVE_SKILLS.exists():
                (DEV_ARCHIVE_SKILLS / "catalog_v2.json").write_text(
                    json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8"
                )
        else:
            spec_path.write_text(orig_spec_text, encoding="utf-8")
            if created_ds and target_ds_path.exists():
                target_ds_path.unlink()

        return {
            "status": "INGESTED" if register_in_library else "REPRODUCED_ONLY",
            "skill_id": skill_id,
            "template_id": tid,
            "base_template_id": base_tpl["id"],
            "registered_in_library": register_in_library,
            "python_verified": py_png_path.exists(),
            "r_verified": bool(r_png_path and r_png_path.exists()),
            "catalog_total_templates": cat["total_templates"] if register_in_library else None,
            "analysis": analysis,
            "template_entry": new_tpl_entry,
            "dataset_path": str(target_ds_path) if register_in_library else str(source_ds_path),
            "compare_preview": str(cmp_path),
            "files": rendered_files,
        }
    except Exception:
        spec_path.write_text(orig_spec_text, encoding="utf-8")
        if created_ds and target_ds_path.exists():
            target_ds_path.unlink()
        raise


def remove_template(skill: str, template_id: str, force: bool = False) -> dict:
    """Remove an ingested custom template from a skill's library and rebuild catalog_v2.json."""
    key = skill.strip().lower()
    if key not in SKILL_MAP:
        raise ValueError(f"Unknown skill: {skill}")
    skill_id = SKILL_MAP[key]["skill_id"]
    sdir = SKILLS_ROOT / skill_id
    spec_path = sdir / "spec" / "templates.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    target = next((t for t in spec["templates"] if t["id"] == template_id), None)
    if not target:
        raise KeyError(f"Template {template_id} not found in {skill_id}")

    is_custom = (
        target.get("provenance", {}).get("style") == "auto_reconstructed_from_figure"
        or "_custom_" in template_id
    )
    if not is_custom and not force:
        raise PermissionError(f"Refusing to delete built-in template {template_id} without force=True")

    spec["templates"] = [t for t in spec["templates"] if t["id"] != template_id]
    spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")

    ds_name = target.get("demo_dataset")
    if ds_name and not any(t.get("demo_dataset") == ds_name for t in spec["templates"]):
        for base in (SKILLS_ROOT, DEV_ARCHIVE_SKILLS):
            ds_p = base / skill_id / "datasets" / ds_name
            if ds_p.exists():
                ds_p.unlink()

    for base in (SKILLS_ROOT, DEV_ARCHIVE_SKILLS):
        prev_dir = base / skill_id / "previews"
        if prev_dir.exists():
            for prev_p in prev_dir.glob(f"{template_id}_*"):
                if prev_p.is_file():
                    prev_p.unlink()

    if DEV_ARCHIVE_SKILLS.exists() and (DEV_ARCHIVE_SKILLS / skill_id).exists():
        shutil.copyfile(spec_path, DEV_ARCHIVE_SKILLS / skill_id / "spec" / "templates.json")

    from studio_hub import build_catalog
    cat = build_catalog(save=True)
    if DEV_ARCHIVE_SKILLS.exists():
        (DEV_ARCHIVE_SKILLS / "catalog_v2.json").write_text(
            json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    return {
        "status": "REMOVED",
        "skill_id": skill_id,
        "template_id": template_id,
        "remaining_templates": len(spec["templates"]),
        "catalog_total_templates": cat["total_templates"],
    }
