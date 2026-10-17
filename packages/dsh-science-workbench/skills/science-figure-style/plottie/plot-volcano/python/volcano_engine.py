#!/usr/bin/env python3
"""
ds-science publication volcano engine (Python / matplotlib)  — spec v2
=====================================================================

Single source of truth:  ../spec/templates.json  and  ../spec/column_aliases.json
(the R engine ../R/volcano_engine.R reads the same two files, so both renderers
draw the same template from the same parameters).

Public API
----------
load_and_validate_data(source, col_feature=None, col_x=None, col_y=None, y_kind=None, design=None)
    -> (records, diagnostics)          raises DataContractError on anything ambiguous
list_templates() / get_template(id) / resolve_params(id, params, demo=False)
render(records, template_id, params=None, fmt="png", dpi=300, demo=False) -> (bytes, meta)
render_volcano(records, template_id, params=None, out_path=..., dpi=300, demo=False) -> meta
generate_python_script(...) / generate_r_script(...)   standalone, reproducible scripts

CLI:  python volcano_engine.py --list
      python volcano_engine.py --input deseq2.tsv --template volcano_128 --out fig.pdf
      python volcano_engine.py --verify-all [--with-r]
"""
from __future__ import annotations

import argparse
import copy
import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.transforms as mtransforms
from matplotlib.lines import Line2D
import numpy as np

try:
    _ENGINE_FILE = Path(__file__).resolve()
    SKILL_DIR = _ENGINE_FILE.parent.parent
except NameError:  # executed from an exported standalone script
    _ENGINE_FILE = None
    SKILL_DIR = Path.cwd()
SPEC_DIR = SKILL_DIR / "spec"
DATASETS_DIR = SKILL_DIR / "datasets"

_SPEC_CACHE: dict | None = None
_ALIAS_CACHE: dict | None = None


class DataContractError(ValueError):
    """Raised when an input table cannot be mapped to the volcano DataContract unambiguously."""


# ---------------------------------------------------------------------------
# 1. Spec access
# ---------------------------------------------------------------------------
def load_spec() -> dict:
    global _SPEC_CACHE
    if _SPEC_CACHE is None:
        _SPEC_CACHE = json.loads((SPEC_DIR / "templates.json").read_text(encoding="utf-8"))
    return _SPEC_CACHE


def load_aliases() -> dict:
    global _ALIAS_CACHE
    if _ALIAS_CACHE is None:
        _ALIAS_CACHE = json.loads((SPEC_DIR / "column_aliases.json").read_text(encoding="utf-8"))
    return _ALIAS_CACHE


def list_templates() -> list[dict]:
    return sorted(load_spec()["templates"], key=lambda t: t["rank"])


def resolve_template_id(template_id: str) -> str:
    for t in load_spec()["templates"]:
        if template_id == t["id"] or template_id in t.get("legacy_ids", []):
            return t["id"]
    raise KeyError(f"未知模板 / unknown template: {template_id!r}. 可用: {[t['id'] for t in list_templates()]}")


def get_template(template_id: str) -> dict:
    tid = resolve_template_id(template_id)
    return next(t for t in load_spec()["templates"] if t["id"] == tid)


def resolve_params(template_id: str, params: dict | None = None, demo: bool = False) -> dict:
    """defaults <- template style <- (demo_overrides if demo) <- user params (None / '' ignored)."""
    tpl = get_template(template_id)
    p = copy.deepcopy(load_spec()["defaults"])
    p.update(copy.deepcopy(tpl.get("style", {})))
    if demo:
        p.update(copy.deepcopy(tpl.get("demo_overrides", {})))
    for k, v in (params or {}).items():
        if v is None or (isinstance(v, str) and v == "" and k not in ("title", "xlab", "ylab", "footnote", "legend_title")):
            continue
        if isinstance(v, dict) and isinstance(p.get(k), dict):
            merged = dict(p[k])
            merged.update({kk: vv for kk, vv in v.items() if vv is not None})
            p[k] = merged
        else:
            p[k] = v
    return p


# ---------------------------------------------------------------------------
# 2. DataContract loader
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _read_table(source) -> tuple[list[str], list[list[str]]]:
    if isinstance(source, bytes):
        text = source.decode("utf-8-sig", errors="replace")
    elif isinstance(source, Path) or (isinstance(source, str) and "\n" not in source and len(source) < 4096 and Path(source).exists()):
        text = Path(source).read_text(encoding="utf-8-sig", errors="replace")
    else:
        text = str(source)
    text = text.lstrip("\ufeff")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise DataContractError("输入表为空 / input table is empty.")
    first = lines[0]
    if "\t" in first:
        delim = "\t"
    elif "," in first:
        delim = ","
    elif ";" in first:
        delim = ";"
    else:
        raise DataContractError("无法识别分隔符：请提供 TSV（制表符）或 CSV（逗号）表格。")
    rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delim))
    headers = [h.strip() for h in rows[0]]
    body = rows[1:]
    # R write.table(..., row.names=TRUE) without col.names=NA -> header is one field short
    if body and len(body[0]) == len(headers) + 1:
        headers = [""] + headers
    return headers, body


def _match_exact(headers: list[str], aliases: list[str], exclude: set[str]) -> str | None:
    nmap = {}
    for h in headers:
        if h not in exclude:
            nmap.setdefault(_norm(h), h)
    for a in aliases:
        if _norm(a) in nmap:
            return nmap[_norm(a)]
    return None


def _match_suffix(headers: list[str], suffixes: list[str], exclude: set[str]) -> list[str]:
    hits = []
    for h in headers:
        if h in exclude:
            continue
        hl = h.lower()
        if any(hl.endswith(s) and len(hl) > len(s) for s in suffixes):
            hits.append(h)
    return hits


def _is_number(s: str) -> bool:
    try:
        v = float(s)
        return not math.isnan(v)
    except (TypeError, ValueError):
        return False


def map_columns(headers: list[str], body: list[list[str]] | None = None, col_feature=None, col_x=None, col_y=None, y_kind=None) -> dict:
    al = load_aliases()
    for name, col in (("col_feature", col_feature), ("col_x", col_x), ("col_y", col_y)):
        if col and col not in headers:
            raise DataContractError(f"{name}={col!r} 不在表头中。可用列：{headers}")
    used: set[str] = set()
    info: dict = {"warnings": []}

    # --- x (effect size)
    if col_x:
        cx = col_x
    else:
        cx = _match_exact(headers, al["x_val"], used)
        if cx is None:
            hits = _match_suffix(headers, al["x_val_suffix"], used)
            if len(hits) > 1:
                raise DataContractError(f"找到多个可能的效应量列 {hits}（多组比较？）。请用 col_x 指定其中一列。")
            cx = hits[0] if hits else None
    if cx is None:
        raise DataContractError(
            "找不到效应量（横轴）列。支持的列名示例：log2FoldChange (DESeq2) / logFC (edgeR, limma) / avg_log2FC (Seurat) / "
            f"log2_ratio, Difference (蛋白组) / *_change (TOBIAS) / log10_HR (Cox)。当前表头：{headers}。请在 col_x 中手动指定。"
        )
    used.add(cx)

    # --- y (significance)
    kind = None
    cy = col_y
    if cy:
        n = _norm(cy)
        kind = y_kind or ("neglog10" if ("log10" in n or n.startswith("log")) else "p")
    else:
        prefix = cx[: -len(next((s for s in al["x_val_suffix"] if cx.lower().endswith(s)), ""))] if any(cx.lower().endswith(s) for s in al["x_val_suffix"]) else None
        for aliases, k in ((al["neg_log10_y"], "neglog10"), (al["y_adjusted"], "p_adj")):
            cy = _match_exact(headers, aliases, used)
            if cy:
                kind = k
                break
        if cy is None:
            for suffixes, k in ((al["y_adjusted_suffix"], "p_adj"), (al["y_raw_suffix"], "p_raw")):
                hits = _match_suffix(headers, suffixes, used)
                if prefix:
                    paired = [h for h in hits if h.lower().startswith(prefix.lower())]
                    hits = paired or hits
                if len(hits) > 1:
                    raise DataContractError(f"找到多个可能的显著性列 {hits}。请用 col_y 指定其中一列。")
                if hits:
                    cy, kind = hits[0], k
                    break
        if cy is None:
            cy = _match_exact(headers, al["y_raw"], used)
            kind = "p_raw" if cy else None
        if cy is None:
            raise DataContractError(
                "找不到显著性（纵轴）列。支持：padj / FDR / adj.P.Val / p_val_adj / qvalue（优先）或 pvalue / P.Value / p_val，"
                f"或已转换的 -log10(P)。当前表头：{headers}。请在 col_y 中手动指定。"
            )
        if y_kind:
            kind = y_kind if y_kind == "neglog10" else kind
    used.add(cy)
    if kind == "p_raw":
        info["warnings"].append(f"使用的是未校正 P 值列 '{cy}'（表中没有 padj/FDR 类列）。发表时建议使用多重检验校正后的值。")

    # --- feature id
    if col_feature:
        cf = col_feature
    else:
        cf = _match_exact(headers, al["feature_id"], used)
        if cf is None and "" in headers:
            cf = ""
        if cf is None and body:
            for h in headers:
                if h in used:
                    continue
                idx = headers.index(h)
                vals = [r[idx] for r in body[:50] if idx < len(r)]
                if vals and sum(_is_number(v) for v in vals) < 0.5 * len(vals):
                    cf = h
                    break
    if cf is None:
        info["warnings"].append("未找到基因/特征名列，将用行号命名（Feature_1, Feature_2 ...），无法自动标注基因名。")
    else:
        used.add(cf)

    optional = {}
    for key, aliases in al["optional"].items():
        c = _match_exact(headers, aliases, used)
        if c is not None:
            optional[key] = c
    info.update({"feature_id": cf, "x_val": cx, "y_val": cy, "y_kind": "neglog10" if kind == "neglog10" else ("p_adj" if kind == "p_adj" else "p_raw" if kind == "p_raw" else "p"), "optional": optional})
    return info


def load_and_validate_data(source, col_feature: str | None = None, col_x: str | None = None, col_y: str | None = None,
                           y_kind: str | None = None, design: dict | None = None) -> tuple[list[dict], dict]:
    """Read CSV/TSV text, path or bytes and map it onto the DataContract.

    Never guesses silently: if x or y cannot be identified a DataContractError explains what is missing.
    `design` (optional): {"n_group1": int, "n_group2": int, "paired": bool} -> sample-size guardrails.
    """
    headers, body = _read_table(source)
    m = map_columns(headers, body, col_feature, col_x, col_y, y_kind)
    al = load_aliases()
    warnings = list(m.pop("warnings"))
    hi_true = {v.lower() for v in al["highlight_true_values"]}
    ex_left = {v.lower() for v in al["exclusive_values"]["left"]}
    ex_right = {v.lower() for v in al["exclusive_values"]["right"]}
    idx = {h: i for i, h in enumerate(headers)}

    def cell(row, col):
        if col is None or col not in idx:
            return ""
        i = idx[col]
        return row[i].strip() if i < len(row) else ""

    records, dropped = [], 0
    for n, row in enumerate(body):
        xs, ys = cell(row, m["x_val"]), cell(row, m["y_val"])
        try:
            xv, yv = float(xs), float(ys)
        except ValueError:
            dropped += 1
            continue
        if math.isnan(xv) or math.isnan(yv) or math.isinf(xv):
            dropped += 1
            continue
        opt = m["optional"]
        hl_raw = cell(row, opt.get("highlight")) or cell(row, opt.get("shape"))
        ex_raw = cell(row, opt.get("exclusive_side")).lower()
        size_raw = cell(row, opt.get("size"))
        records.append({
            "feature_id": cell(row, m["feature_id"]) or f"Feature_{n + 1}",
            "x_val": xv,
            "y_input": yv,
            "label": cell(row, opt.get("label")),
            "group": cell(row, opt.get("group")),
            "shape": cell(row, opt.get("shape")),
            "highlight": hl_raw.lower() in hi_true,
            "size": float(size_raw) if _is_number(size_raw) else None,
            "contrast": cell(row, opt.get("contrast")),
            "exclusive": "left" if ex_raw in ex_left else ("right" if ex_raw in ex_right else ""),
        })
    if not records:
        raise DataContractError(f"列 x='{m['x_val']}', y='{m['y_val']}' 中没有任何有效数值行（共 {len(body)} 行）。请检查列映射。")
    if dropped:
        warnings.append(f"剔除了 {dropped} 行（x 或 y 为空 / NA / 非数值），保留 {len(records)} 行。")

    ys = np.array([r["y_input"] for r in records])
    kind = m["y_kind"]
    if kind != "neglog10":
        if ys.min() < 0:
            raise DataContractError(f"显著性列 '{m['y_val']}' 含负值，不可能是 P 值。若它是 log10(P)，请设置 y_kind='neglog10'。")
        if ys.max() > 1.0:
            raise DataContractError(
                f"显著性列 '{m['y_val']}' 被识别为 P 值，但最大值为 {ys.max():.3g} > 1。若它已是 -log10(P)，请设置 y_kind='neglog10'。"
            )
        pos = ys[ys > 0]
        floor = (pos.min() * 0.1) if pos.size else 1e-300
        n_zero = int((ys == 0).sum())
        if n_zero:
            warnings.append(f"{n_zero} 个 P 值恰好为 0（数值下溢），已按最小非零 P 值的 1/10 = {floor:.2g} 截断显示。")
        for r in records:
            pv = max(r["y_input"], floor)
            r["p_value"] = pv
            r["neg_log10_y"] = -math.log10(pv)
    else:
        if ys.max() <= 0 and ys.min() < 0:
            warnings.append(f"列 '{m['y_val']}' 全为非正值，按 log10(P) 处理并取相反数。")
            for r in records:
                r["y_input"] = -r["y_input"]
        for r in records:
            r["neg_log10_y"] = r["y_input"]
            r["p_value"] = 10 ** (-min(r["y_input"], 300.0))

    xs = np.array([r["x_val"] for r in records])
    if xs.min() > 0 and 0.3 < float(np.median(xs)) < 3:
        warnings.append("横轴全部为正且中位数接近 1，看起来像线性倍数变化（FC）而非 log2FC。火山图通常需要 log2 尺度。")
    ids = [r["feature_id"] for r in records]
    n_dup = len(ids) - len(set(ids))
    if n_dup:
        warnings.append(f"有 {n_dup} 个重复的特征名（如多个转录本对应同一基因）。")

    guard = design_guardrail(design)
    warnings.extend(guard["messages"])
    diag = {
        "n_input_rows": len(body),
        "n_rows": len(records),
        "n_dropped": dropped,
        "mapped_columns": {"feature_id": m["feature_id"], "x_val": m["x_val"], "y_val": m["y_val"]},
        "y_kind": kind,
        "optional_columns": m["optional"],
        "available_columns": headers,
        "warnings": warnings,
        "guardrail": guard["level"],
    }
    globals()["_LAST_LOAD_CONTEXT"] = {
        "source": str(source) if isinstance(source, (str, Path)) and len(str(source)) < 1024 and "\n" not in str(source) else None,
        "design": design,
    }
    return records, diag


def design_guardrail(design: dict | None) -> dict:
    """Sample-size rules agreed in the design review (n per group)."""
    if not design:
        return {"level": "unknown", "messages": ["未提供实验设计（每组样本数）。若为 1 vs 1 无重复，P 值与火山图在统计上不成立，请在 design 中填写 n_group1 / n_group2 以启用检查。"]}
    try:
        n1, n2 = int(design.get("n_group1") or 0), int(design.get("n_group2") or 0)
    except (TypeError, ValueError):
        return {"level": "unknown", "messages": ["design 中的样本数不是整数，已跳过重复数检查。"]}
    if n1 <= 0 or n2 <= 0:
        return {"level": "unknown", "messages": ["design 中的样本数缺失，已跳过重复数检查。"]}
    n = min(n1, n2)
    if n < 2:
        return {"level": "block", "messages": [
            f"⛔ 设计为 {n1} vs {n2}，至少一组没有生物学重复：组内方差无法估计，P 值不可靠，不应以火山图发表。"
            "建议改用 MA 图或 log2FC 排序/散点图；如必须检验，只能作为探索（edgeR 固定 BCV / NOISeq / GFOLD），并在图注中说明。"]}
    if n < 3:
        return {"level": "caution", "messages": [f"⚠️ 设计为 {n1} vs {n2}：每组仅 2 个重复，统计功效很低，建议在图注中注明样本量并谨慎解释。"]}
    msgs = []
    if design.get("paired"):
        msgs.append("配对设计：请确认上游模型已包含配对因子（如 DESeq2 ~ patient + condition）。")
    return {"level": "ok", "messages": msgs}


# ---------------------------------------------------------------------------
# 3. Classification, text helpers, colours
# ---------------------------------------------------------------------------
def classify(records: list[dict], p: dict) -> dict:
    xc, yc = float(p["x_cutoff"]), float(p["y_cutoff"])
    n = {"up": 0, "down": 0, "ns": 0}
    for r in records:
        x, y = r["x_val"], r["neg_log10_y"]
        if y >= yc and ((x >= xc and x > 0) if xc > 0 else x > 0):
            d = "up"
        elif y >= yc and ((x <= -xc and x < 0) if xc > 0 else x < 0):
            d = "down"
        else:
            d = "ns"
        r["dir"] = d
        n[d] += 1
    return {"n_up": n["up"], "n_down": n["down"], "n_ns": n["ns"], "n_total": len(records), "n_sig": n["up"] + n["down"]}


def text_context(counts: dict, p: dict) -> dict:
    pc = 10 ** (-float(p["y_cutoff"]))
    ctx = {k: f"{v:,}" for k, v in counts.items()}
    ctx["x_cutoff"] = f"{float(p['x_cutoff']):g}"
    ctx["p_cutoff"] = f"{pc:.2g}"
    return ctx


_PH_RE = re.compile(r"\{(n_up|n_down|n_ns|n_total|n_sig|x_cutoff|p_cutoff)\}")
_MARK_RE = re.compile(r"(\*[^*\n]+\*|_\{[^}]*\}|\^\{[^}]*\})")


def fill(text: str | None, ctx: dict) -> str:
    if not text:
        return ""
    return _PH_RE.sub(lambda m: ctx.get(m.group(1), m.group(0)), str(text))


def _mt_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch == " ":
            out.append(r"\ ")
        elif ch in "{}_#%&$":
            out.append("\\" + ch)
        elif ch == "^":
            out.append(r"\^{}")
        elif ch == "\\":
            out.append(r"\backslash ")
        elif ch == "-":
            out.append("\u2212")
        else:
            out.append(ch)
    return "".join(out)


def markup_to_mpl(text: str, bold: bool = False, italic: bool = False) -> str:
    """Convert the shared mini-markup (_{sub} ^{sup} *italic*) to matplotlib mathtext."""
    if not text:
        return ""
    lines = []
    for line in str(text).split("\n"):
        out = []
        for part in _MARK_RE.split(line):
            if not part:
                continue
            if part.startswith("*") and part.endswith("*") and len(part) > 2:
                cmd = r"\mathbfit" if bold else r"\mathit"
                out.append("$" + cmd + "{" + _mt_escape(part[1:-1]) + "}$")
            elif part.startswith("_{") or part.startswith("^{"):
                cmd = r"\mathbfit" if (bold and italic) else (r"\mathbf" if bold else (r"\mathit" if italic else r"\mathrm"))
                out.append("$" + part[0] + "{" + cmd + "{" + _mt_escape(part[2:-1]) + "}}$")
            else:
                out.append(part.replace("$", r"\$"))
        lines.append("".join(out))
    return "\n".join(lines)


def color_of(key_or_hex, p: dict, default="#888888") -> str:
    if not key_or_hex:
        return default
    k = str(key_or_hex)
    table = {"up": p["col_up"], "down": p["col_down"], "ns": p["col_ns"], "highlight": p["col_highlight"]}
    return table.get(k, k)


def lighten(hex_color: str, amount: float) -> str:
    r, g, b = mcolors.to_rgb(hex_color)
    return mcolors.to_hex((r + (1 - r) * amount, g + (1 - g) * amount, b + (1 - b) * amount))


def _layout_ok(records: list[dict], p: dict) -> tuple[bool, str]:
    need = p.get("requires", [])
    for req in need:
        if req == "contrast" and len({r["contrast"] for r in records if r["contrast"]}) < 2:
            return False, "该模板的多面板版式需要 contrast 列（≥2 个比较）"
        if req == "group" and not any(r["group"] for r in records):
            return False, "该模板需要 group 列（分组/复合物/显著性类别）"
        if req == "size" and not any(r["size"] is not None for r in records):
            return False, "该模板的气泡版式需要 size 列（如患者数、baseMean）"
    return True, ""


# ---------------------------------------------------------------------------
# 4. Label selection and repel
# ---------------------------------------------------------------------------
def select_labels(records: list[dict], p: dict) -> list[dict]:
    top_n = int(p.get("top_n_labels") or 0)
    extra = {g.strip() for g in (p.get("label_genes") or []) if str(g).strip()}
    if isinstance(p.get("label_genes"), str):
        extra = {g.strip() for g in p["label_genes"].split(",") if g.strip()}
    if any(r["label"] for r in records):
        chosen = [r for r in records if r["label"]]
        chosen.sort(key=lambda r: -r["neg_log10_y"])
        if top_n > 0:
            chosen = chosen[:top_n]
        elif not extra:
            chosen = []
    else:
        sig = [r for r in records if r.get("dir") in ("up", "down")]
        sig.sort(key=lambda r: (-r["neg_log10_y"], -abs(r["x_val"])))
        chosen = sig[:top_n] if top_n > 0 else []
    ids = {id(r) for r in chosen}
    for r in records:
        if r["feature_id"] in extra and id(r) not in ids:
            chosen.append(r)
            ids.add(id(r))
    seen, unique = set(), []
    for r in chosen:  # duplicated gene rows (e.g. several transcripts) -> label once, at the most significant row
        key = r["label"] or r["feature_id"]
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


def _label_color(r: dict, p: dict, group_color: dict | None = None) -> str:
    mode = p.get("label_color", "#111111")
    if mode == "group":
        if group_color is not None and r.get("group") in group_color:
            return group_color[r["group"]]
        mode = "direction"
    if mode == "direction":
        return {"up": p["col_up"], "down": p["col_down"]}.get(r.get("dir"), "#111111")
    return color_of(mode, p, "#111111")


def repel_labels(ax, items: list[dict], avoid_xy: np.ndarray, p: dict, point_radius_px: float = 4.0):
    """Force-based label placement in display space (labels vs labels, labels vs points, inside axes)."""
    if not items:
        return
    fig = ax.figure
    style = p.get("label_style", "repel_text")
    boxed = style == "repel_box"
    plain = style == "plain"
    fs = float(p.get("label_size", 7))
    weight = "bold" if p.get("label_bold") else "normal"
    fstyle = "italic" if p.get("label_italic") else "normal"
    bbox_kw = dict(boxstyle="round,pad=0.22,rounding_size=0.25", facecolor="white", edgecolor="#222222", linewidth=0.6) if boxed else None
    dpi = fig.dpi
    pt = dpi / 72.0

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    ax_bb = ax.get_window_extent(renderer)
    trans = ax.transData
    anchors = trans.transform(np.array([[it["x"], it["y"]] for it in items]))
    sizes = []
    for it in items:
        t = ax.text(0, 0, it["text"], fontsize=fs, fontweight=weight, fontstyle=fstyle, bbox=bbox_kw, transform=None)
        t.draw(renderer)
        bb = (t.get_bbox_patch().get_window_extent(renderer) if boxed else t.get_window_extent(renderer))
        sizes.append((bb.width + 2 * pt, bb.height + 1 * pt))
        t.remove()
    sizes = np.array(sizes)
    gap = (4.5 if plain else 11.0) * pt
    pos = anchors.copy()
    cx_mid = (ax_bb.x0 + ax_bb.x1) / 2
    for i, it in enumerate(items):
        side = -1 if it["x"] < 0 or (it["x"] == 0 and anchors[i, 0] < cx_mid) else 1
        pos[i, 0] = anchors[i, 0] + side * (gap + sizes[i, 0] / 2)
        pos[i, 1] = anchors[i, 1] + (1.5 * pt if plain else 3 * pt)
    pts = trans.transform(avoid_xy) if len(avoid_xy) else np.zeros((0, 2))
    pr = point_radius_px
    xmin, xmax, ymin, ymax = ax_bb.x0, ax_bb.x1, ax_bb.y0, ax_bb.y1
    n = len(items)
    for _ in range(260):
        moved = 0.0
        disp = np.zeros_like(pos)
        for i in range(n):
            w, h = sizes[i]
            for j in range(i + 1, n):
                dx = pos[j, 0] - pos[i, 0]
                dy = pos[j, 1] - pos[i, 1]
                ox = (w + sizes[j, 0]) / 2 - abs(dx)
                oy = (h + sizes[j, 1]) / 2 - abs(dy)
                if ox > 0 and oy > 0:
                    if ox > 3 * pt or oy < ox:
                        s = (oy / 2 + 0.5) * (1 if dy >= 0 else -1)
                        disp[i, 1] -= s
                        disp[j, 1] += s
                    else:
                        s = (ox / 2 + 0.5) * (1 if dx >= 0 else -1)
                        disp[i, 0] -= s
                        disp[j, 0] += s
            if len(pts):
                inside = (np.abs(pts[:, 0] - pos[i, 0]) < w / 2 + pr) & (np.abs(pts[:, 1] - pos[i, 1]) < h / 2 + pr)
                if inside.any():
                    c = pts[inside].mean(axis=0)
                    v = pos[i] - c
                    norm = np.hypot(*v) or 1.0
                    disp[i] += v / norm * 1.6
            # spring back towards anchor neighbourhood
            v = pos[i] - anchors[i]
            dist = np.hypot(*v)
            limit = gap + sizes[i, 0] / 2 + 6 * pt
            if dist > limit:
                disp[i] -= v / dist * min(2.0, (dist - limit) * 0.05)
        pos += disp
        for i in range(n):
            w, h = sizes[i]
            pos[i, 0] = min(max(pos[i, 0], xmin + w / 2 + 1), xmax - w / 2 - 1)
            pos[i, 1] = min(max(pos[i, 1], ymin + h / 2 + 1), ymax - h / 2 - 1)
        moved = float(np.abs(disp).sum())
        if moved < 0.5:
            break
    inv = trans.inverted()
    data_pos = inv.transform(pos)
    seg_w = float(p.get("label_segment_width", 0.5))
    for i, it in enumerate(items):
        # leader line only when the label had to move away from its natural slot
        natural = abs(pos[i, 1] - anchors[i, 1]) < 5 * pt and abs(abs(pos[i, 0] - anchors[i, 0]) - (gap + sizes[i, 0] / 2)) < 3 * pt
        draw_seg = (not plain) or (not natural)
        ax.annotate(
            it["text"], xy=(it["x"], it["y"]), xytext=tuple(data_pos[i]), textcoords="data",
            fontsize=fs, fontweight=weight, fontstyle=fstyle, color=it["color"], ha="center", va="center",
            bbox=bbox_kw, zorder=12, annotation_clip=False,
            arrowprops=(dict(arrowstyle="-", color="#222222" if boxed else it.get("seg_color", "#333333"), lw=seg_w,
                             shrinkA=0, shrinkB=max(1.0, point_radius_px / pt * 0.9)) if draw_seg else None),
        )


# ---------------------------------------------------------------------------
# 5. Axes styling helpers
# ---------------------------------------------------------------------------
def _setup_fonts(p: dict):
    fam = p.get("font_family") or "Arial"
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [fam, "Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
        "mathtext.fontset": "custom",
        "mathtext.rm": fam, "mathtext.it": f"{fam}:italic", "mathtext.bf": f"{fam}:bold",
        "mathtext.bfit": f"{fam}:bold:italic", "mathtext.sf": fam,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
        "axes.unicode_minus": True,
    })


def _linestyle(name: str):
    return {"dashed": (0, (4, 3)), "longdash": (0, (7, 4)), "dotted": (0, (1.2, 1.8)), "solid": "-"}.get(name, (0, (4, 3)))


def _style_axes(ax, p: dict):
    lw = float(p["axis_line_width"])
    fc = p.get("frame_color", "#111111")
    box = p.get("frame", "classic") == "box"
    for side, sp in ax.spines.items():
        sp.set_linewidth(lw)
        sp.set_color(fc)
        if side in ("top", "right"):
            sp.set_visible(box)
    tick_w = "bold" if p.get("tick_bold") else "normal"
    ax.tick_params(axis="both", which="major", labelsize=float(p["tick_size"]), width=lw, length=max(2.5, lw * 3.2), color=fc, pad=2)
    for lab in ax.get_xticklabels() + ax.get_yticklabels():
        lab.set_fontweight(tick_w)
    if p.get("minor_ticks"):
        ax.minorticks_on()
        ax.tick_params(axis="both", which="minor", width=lw * 0.8, length=max(1.5, lw * 1.8), color=fc)
    if p.get("grid"):
        ax.grid(True, color="#E6E6E6", linewidth=0.6, zorder=0)
        ax.set_axisbelow(True)


def _finalize_ticks(ax, p: dict):
    """Fixed tick steps, compact tick labels and (optional) inward mirror ticks; call after limits are final."""
    xs, ys = p.get("x_tick_step"), p.get("y_tick_step")
    if xs:
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(float(xs)))
    if ys:
        ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(float(ys)))
    if p.get("abs_x_ticks"):
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{abs(v):g}".replace("-", "\u2212")))
    elif not p.get("x_ticks_ratio"):
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace("-", "\u2212")))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace("-", "\u2212")))
    if p.get("tick_bold"):
        for lab in ax.get_xticklabels() + ax.get_yticklabels():
            lab.set_fontweight("bold")
    if p.get("mirror_ticks"):
        lw = float(p["axis_line_width"])
        fc = p.get("frame_color", "#111111")
        L = max(2.5, lw * 3.2) / 72.0  # inches
        fig = ax.figure
        bb = ax.get_position()
        lx = L / (bb.width * fig.get_figwidth())
        ly = L / (bb.height * fig.get_figheight())
        xl, yl = ax.get_xlim(), ax.get_ylim()
        bx = mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
        by = mtransforms.blended_transform_factory(ax.transAxes, ax.transData)
        for t in ax.get_xticks():
            if xl[0] < t < xl[1]:
                ax.plot([t, t], [1, 1 - ly], transform=bx, color=fc, lw=lw, clip_on=False, zorder=20, solid_capstyle="butt")
        for t in ax.get_yticks():
            if yl[0] < t < yl[1]:
                ax.plot([1, 1 - lx], [t, t], transform=by, color=fc, lw=lw, clip_on=False, zorder=20, solid_capstyle="butt")


def _axis_titles(ax, p: dict, ctx: dict):
    xb = p.get("xlab_bold", p.get("axis_title_bold", False))
    yb = p.get("ylab_bold", p.get("axis_title_bold", False))
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab"), ctx), bold=xb), fontsize=float(p["axis_title_size"]), fontweight="bold" if xb else "normal", labelpad=2)
    ax.set_ylabel(markup_to_mpl(fill(p.get("ylab"), ctx), bold=yb), fontsize=float(p["axis_title_size"]), fontweight="bold" if yb else "normal", labelpad=2)


def _title(ax, p: dict, ctx: dict, y=1.02):
    t = fill(p.get("title"), ctx)
    if t:
        ax.set_title(markup_to_mpl(t, bold=p.get("title_bold", True)), fontsize=float(p["title_size"]),
                     fontweight="bold" if p.get("title_bold", True) else "normal", color=p.get("title_color", "#111111"), pad=4)


def _limits(records: list[dict], p: dict, x_extra: float = 0.0):
    xs = np.array([r["x_val"] for r in records]) if records else np.array([-1.0, 1.0])
    ys = np.array([r["neg_log10_y"] for r in records]) if records else np.array([0.0, 1.0])
    if p.get("xlim"):
        xlim = tuple(float(v) for v in p["xlim"])
    else:
        if p.get("symmetric_x", True):
            m = max(abs(xs.min()), abs(xs.max()), float(p["x_cutoff"]) * 1.5, 1e-6) * 1.1 + x_extra
            xlim = (-m, m)
        else:
            span = (xs.max() - xs.min()) or 1.0
            xlim = (xs.min() - 0.06 * span, xs.max() + 0.06 * span)
    if p.get("ylim"):
        ylim = tuple(float(v) for v in p["ylim"])
    else:
        top = max(ys.max(), float(p["y_cutoff"]) * 1.2, 1e-6)
        ylim = (-0.03 * top, top * 1.07)
    return xlim, ylim


def _cutoff_lines(ax, p: dict):
    ls = _linestyle(p.get("cutoff_linetype", "dashed"))
    col, lw = p.get("cutoff_color", "#555555"), float(p.get("cutoff_width", 0.6))
    xc, yc = float(p["x_cutoff"]), float(p["y_cutoff"])
    if p.get("show_vlines", True) and xc > 0:
        ax.axvline(-xc, color=col, ls=ls, lw=lw, zorder=1.5)
        ax.axvline(xc, color=col, ls=ls, lw=lw, zorder=1.5)
    if p.get("vline_at_zero"):
        ax.axvline(0, color=col, ls=ls, lw=lw, zorder=1.5)
    if p.get("show_hline", True) and yc > 0:
        ax.axhline(yc, color=p.get("hline_color", col), ls=ls, lw=lw, zorder=1.5)


def _scatter_layers(ax, records: list[dict], p: dict):
    d = float(p["point_size"])
    alpha, ns_alpha = float(p["point_alpha"]), float(p["ns_alpha"])
    edge = p.get("point_edge_color")
    ew = float(p.get("point_edge_width") or 0)
    for key, col, s, a, z in (
        ("ns", p["col_ns"], (d * float(p["ns_point_scale"])) ** 2, ns_alpha, 2),
        ("down", p["col_down"], d ** 2, alpha, 3),
        ("up", p["col_up"], d ** 2, alpha, 3),
    ):
        pts = [r for r in records if r["dir"] == key]
        if pts:
            ax.scatter([r["x_val"] for r in pts], [r["neg_log10_y"] for r in pts], s=s, c=col, alpha=a,
                       edgecolors=edge if edge else "none", linewidths=ew, zorder=z, rasterized=len(pts) > 4000)
    hs = p.get("highlight_style", "none")
    hi = [r for r in records if r["highlight"]]
    if hs == "none" or not hi:
        return
    sc = float(p.get("highlight_size_scale", 1.35))
    if hs == "diamond":
        hd = p.get("col_highlight_down") or p["col_down"]
        for side_pts, col in (([r for r in hi if r["x_val"] >= 0], p["col_highlight"]), ([r for r in hi if r["x_val"] < 0], hd)):
            if side_pts:
                ax.scatter([r["x_val"] for r in side_pts], [r["neg_log10_y"] for r in side_pts], marker="D", s=(d * sc) ** 2 * 0.62,
                           c=col, edgecolors="#111111", linewidths=0.6, zorder=6)
    elif hs == "ring":
        ax.scatter([r["x_val"] for r in hi], [r["neg_log10_y"] for r in hi], s=(d * sc) ** 2, facecolors="none",
                   edgecolors="#111111", linewidths=0.7, zorder=6)
    elif hs == "filled":
        ax.scatter([r["x_val"] for r in hi], [r["neg_log10_y"] for r in hi], s=(d * sc) ** 2, c=p["col_highlight"],
                   edgecolors="none", zorder=6)


def _legend_handles(p: dict, ctx: dict, keys=None):
    labels = p.get("legend_labels") or {}
    cols = {"up": p["col_up"], "down": p["col_down"], "ns": p["col_ns"]}
    ms = max(4.0, float(p["point_size"]) * 1.25)
    hs = []
    for k in keys or p.get("legend_order", ["up", "down", "ns"]):
        if k not in labels:
            continue
        a = float(p["ns_alpha"] if k == "ns" else p["point_alpha"])
        hs.append(Line2D([0], [0], marker="o", ls="", markersize=ms, markerfacecolor=cols[k], markeredgecolor="none", alpha=a,
                         label=markup_to_mpl(fill(labels[k], ctx))))
    return hs


def _draw_legend(ax, p: dict, ctx: dict):
    mode = p.get("legend", "none")
    if mode == "none":
        return
    hs = _legend_handles(p, ctx)
    if not hs:
        return
    fs = float(p.get("legend_size", 7))
    title = markup_to_mpl(fill(p.get("legend_title"), ctx)) or None
    common = dict(frameon=False, fontsize=fs, title=title, title_fontsize=fs * 1.08, handletextpad=0.25, borderaxespad=0.2,
                  labelspacing=0.45)
    if mode == "right":
        leg = ax.legend(handles=hs, loc="center left", bbox_to_anchor=(1.01, 0.5), **common)
    elif mode == "bottom":
        leg = ax.legend(handles=hs, loc="upper left", bbox_to_anchor=(-0.13, -0.17), ncol=len(hs), columnspacing=0.9, **common)
    elif mode == "inline_topright":
        leg = ax.legend(handles=hs, loc="upper right", **common)
    elif mode == "inline_bottomleft":
        leg = ax.legend(handles=hs, loc="lower left", **common)
    else:
        leg = ax.legend(handles=hs, loc="best", **common)
    if leg and leg.get_title():
        leg._legend_box.align = "left"


def _decorations(ax, p: dict, ctx: dict, xlim, counts):
    fig = ax.figure
    # coloured counts at the top (e.g. Nature 2025 "1,482 | 151")
    if p.get("counts") == "top":
        xc = float(p["x_cutoff"])
        span = xlim[1] - xlim[0]
        y = 0.985
        bt = mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
        ax.text(-xc - 0.02 * span, y, ctx["n_down"], transform=bt, ha="right", va="top", color=p["col_down"], fontsize=float(p["counts_size"]))
        ax.text(xc + 0.02 * span, y, ctx["n_up"], transform=bt, ha="left", va="top", color=p["col_up"], fontsize=float(p["counts_size"]))
    cl = p.get("corner_labels")
    if cl:
        fs = float(cl.get("size", 10))
        fw = "bold" if cl.get("bold", True) else "normal"
        if cl.get("left"):
            ax.text(0.035, 0.965, markup_to_mpl(fill(cl["left"], ctx), bold=fw == "bold"), transform=ax.transAxes, ha="left", va="top",
                    color=cl.get("left_color") or p["col_down"], fontsize=fs, fontweight=fw, zorder=13)
        if cl.get("right"):
            ax.text(0.965, 0.965, markup_to_mpl(fill(cl["right"], ctx), bold=fw == "bold"), transform=ax.transAxes, ha="right", va="top",
                    color=cl.get("right_color") or p["col_up"], fontsize=fs, fontweight=fw, zorder=13)
    st = p.get("side_title")
    if st:
        fs = float(st.get("size", 10))
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        sep = ax.text(0.5, 1.025, markup_to_mpl(fill(st.get("sep", "vs"), ctx)), transform=ax.transAxes, ha="center", va="bottom", fontsize=fs * 0.92, color="#111111")
        w = sep.get_window_extent(r).width / ax.get_window_extent(r).width
        ax.text(0.5 - w / 2 - 0.015, 1.025, markup_to_mpl(fill(st.get("left"), ctx)), transform=ax.transAxes, ha="right", va="bottom", fontsize=fs, color=p["col_down"])
        ax.text(0.5 + w / 2 + 0.015, 1.025, markup_to_mpl(fill(st.get("right"), ctx)), transform=ax.transAxes, ha="left", va="bottom", fontsize=fs, color=p["col_up"])
    ft = fill(p.get("footnote"), ctx)
    if ft:
        ax.text(1.0, -0.2 if p.get("legend") == "bottom" else -0.16, markup_to_mpl(ft), transform=ax.transAxes, ha="right", va="top",
                fontsize=float(p.get("legend_size", 7)), color="#111111")
    yt = fill(p.get("y_cutoff_text"), ctx)
    if yt and p.get("layout") not in ("grid",):
        bt = mtransforms.blended_transform_factory(ax.transAxes, ax.transData)
        ax.text(0.015, float(p["y_cutoff"]), yt, transform=bt, ha="left", va="top", fontsize=float(p["label_size"]) * 0.95, color="#111111")


def _point_radius_px(ax, p):
    return float(p["point_size"]) * ax.figure.dpi / 72.0 / 2.0


# ---------------------------------------------------------------------------
# 6. Layout renderers
# ---------------------------------------------------------------------------
def _render_single(records, p, ctx, counts):
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300, layout="constrained")
    fig.get_layout_engine().set(w_pad=0.03, h_pad=0.03, wspace=0, hspace=0)
    _style_axes(ax, p)
    xlim, ylim = _limits(records, p)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    _cutoff_lines(ax, p)
    _scatter_layers(ax, records, p)
    _finalize_ticks(ax, p)
    _axis_titles(ax, p, ctx)
    _title(ax, p, ctx)
    _draw_legend(ax, p, ctx)
    _decorations(ax, p, ctx, xlim, counts)
    lab = select_labels(records, p)
    avoid = np.array([[r["x_val"], r["neg_log10_y"]] for r in records if r["dir"] != "ns" or r in lab]) if records else np.zeros((0, 2))
    items = [{"x": r["x_val"], "y": r["neg_log10_y"], "text": markup_to_mpl(r["label"] or r["feature_id"]), "color": _label_color(r, p)} for r in lab]
    repel_labels(ax, items, avoid, p, _point_radius_px(ax, p))
    return fig, lab


def _nice_ticks(lo, hi, n=6):
    span = hi - lo
    if span <= 0:
        return [lo]
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s * mag for s in (1, 2, 2.5, 5, 10)), key=lambda s: abs(s - raw))
    start = math.ceil(lo / step) * step
    out, v = [], start
    while v <= hi + 1e-9:
        out.append(round(v, 10))
        v += step
    return out


def _render_grid(records, p, ctx, counts):
    contrasts = []
    for r in records:
        if r["contrast"] and r["contrast"] not in contrasts:
            contrasts.append(r["contrast"])
    ncol = int(p.get("panel_ncol", 2))
    nrow = math.ceil(len(contrasts) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(float(p["width"]), float(p["height"])), dpi=300, squeeze=False)
    fig.subplots_adjust(hspace=0.62, wspace=0.28, left=0.08, right=0.98, top=0.90, bottom=0.1)
    all_lab = []
    xc, yc = float(p["x_cutoff"]), float(p["y_cutoff"])
    ex_text = p.get("exclusive_text", "Detected\nonly in\nthis group")
    for i, ax in enumerate(axes.flat):
        if i >= len(contrasts):
            ax.axis("off")
            continue
        cname = contrasts[i]
        sub = [dict(r) for r in records if r["contrast"] == cname]
        normal = [r for r in sub if not r["exclusive"]] or sub
        m = max(abs(r["x_val"]) for r in normal) * 1.08
        m = max(m, xc * 2.5)
        strip = m * 0.16
        xlim = (-m - strip, m + strip)
        for r in sub:
            if r["exclusive"] == "left":
                r["x_val"] = xlim[0] + strip * 0.5
            elif r["exclusive"] == "right":
                r["x_val"] = xlim[1] - strip * 0.5
        top = max(r["neg_log10_y"] for r in sub) * 1.08
        ylim = (-top * 0.035, top)
        _style_axes(ax, p)
        ax.set_xlim(xlim)
        ax.set_ylim(ylim)
        lw, col = float(p["cutoff_width"]), p["cutoff_color"]
        for xv in (-xc, 0, xc):
            ax.axvline(xv, color=col, lw=lw, zorder=1.5)
        ax.axhline(0, color=col, lw=lw, zorder=1.5)
        ax.axhline(yc, color=col, lw=lw, zorder=1.5)
        _scatter_layers(ax, sub, p)
        ticks = [t for t in _nice_ticks(-m, m, 4) if abs(t) >= xc * 2.2] + [-xc, 0, xc]
        ticks = sorted(set(ticks))
        ax.set_xticks([xlim[0] + strip * 0.5] + ticks + [xlim[1] - strip * 0.5])
        ax.set_xticklabels([ex_text] + [f"{t:g}" for t in ticks] + [ex_text])
        for lab in ax.get_xticklabels()[:1] + ax.get_xticklabels()[-1:]:
            lab.set_fontsize(float(p["tick_size"]) * 0.92)
            lab.set_linespacing(0.95)
        yt = fill(p.get("y_cutoff_text"), ctx)
        if yt:
            bt = mtransforms.blended_transform_factory(ax.transAxes, ax.transData)
            ax.text(-0.012, yc, yt, transform=bt, ha="right", va="bottom", fontsize=float(p["tick_size"]) * 0.9, linespacing=0.85)
        left, right = (cname.split("|", 1) + [""])[:2]
        hdr = p.get("panel_header", "Expressed higher in")
        hs = float(p.get("panel_header_size", 7))
        ax.text(0.0, 1.03, f"{hdr}\n{left.strip()}", transform=ax.transAxes, ha="left", va="bottom", fontsize=hs)
        ax.text(1.0, 1.03, f"{hdr}\n{right.strip()}", transform=ax.transAxes, ha="right", va="bottom", fontsize=hs)
        _axis_titles(ax, p, ctx)
        sub_counts = classify(sub, p)
        if i == 0:
            _draw_legend(ax, p, text_context(sub_counts, p))
        lab = select_labels(sub, p)
        all_lab.extend(lab)
        avoid = np.array([[r["x_val"], r["neg_log10_y"]] for r in sub if r["dir"] != "ns"]) if sub else np.zeros((0, 2))
        items = [{"x": r["x_val"], "y": r["neg_log10_y"], "text": markup_to_mpl(r["label"] or r["feature_id"]), "color": _label_color(r, p)} for r in lab]
        repel_labels(ax, items, avoid, p, _point_radius_px(ax, p))
    return fig, all_lab


def _render_clinical(records, p, ctx, counts):
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(top=float(p.get("margin_top", 0.78)), right=0.97, left=float(p.get("margin_left", 0.2)), bottom=float(p.get("margin_bottom", 0.14)))
    _style_axes(ax, p)
    xlim, ylim = _limits(records, p)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    _cutoff_lines(ax, p)
    gmap = {g: color_of(c, p) for g, c, *rest in p.get("group_colors", [])}
    d = float(p["point_size"])
    for r in records:
        tri = str(r["shape"]).strip().lower() in ("true", "t", "yes", "1")
        ax.scatter([r["x_val"]], [r["neg_log10_y"]], s=(d * (1.15 if tri else 1.0)) ** 2, marker="^" if tri else "o",
                   c=gmap.get(r["group"], p["col_ns"]), edgecolors="none", alpha=float(p["point_alpha"]), zorder=4 if tri else 3)
    if p.get("x_ticks_ratio"):
        cands = [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]
        tk = [c for c in cands if xlim[0] <= math.log10(c) <= xlim[1]]
        ax.set_xticks([math.log10(c) for c in tk])
        ax.set_xticklabels([f"{c:.1f}" if c >= 0.1 else f"{c:g}" for c in tk])
    _finalize_ticks(ax, p)
    _axis_titles(ax, p, ctx)
    dt = p.get("direction_text") or {}
    zero_frac = (0 - xlim[0]) / (xlim[1] - xlim[0])
    fs = float(p.get("direction_size", 8))
    if dt.get("left"):
        ax.text(zero_frac / 2, 1.13, dt["left"], transform=ax.transAxes, ha="center", va="bottom", fontsize=fs)
        ax.annotate("", xy=(0.0, 1.08), xytext=(max(zero_frac - 0.05, 0.02), 1.08), xycoords="axes fraction",
                    arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.25", lw=2.2, color="#A0A0A0"))
    if dt.get("right"):
        ax.text((zero_frac + 1) / 2, 1.13, dt["right"], transform=ax.transAxes, ha="center", va="bottom", fontsize=fs)
        ax.annotate("", xy=(1.0, 1.08), xytext=(min(zero_frac + 0.05, 0.98), 1.08), xycoords="axes fraction",
                    arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.25", lw=2.2, color="#A0A0A0"))
    # inline legend (groups, then shapes)
    fsl = float(p.get("legend_size", 7))
    x0, y0, dy = 0.70, 0.50, 0.072
    ax.text(x0, y0, markup_to_mpl(p.get("group_legend_title", "")), transform=ax.transAxes, fontsize=fsl, va="center")
    y = y0 - dy
    entries = [(g, color_of(c, p)) for g, c, *rest in p.get("group_colors", [])] + [(p.get("group_other_label", "NA"), p["col_ns"])]
    for g, col in entries:
        ax.scatter([x0 + 0.03], [y], transform=ax.transAxes, s=(fsl * 0.62) ** 2, c=col, clip_on=False, zorder=7)
        ax.text(x0 + 0.07, y, g, transform=ax.transAxes, fontsize=fsl, va="center")
        y -= dy
    ax.text(x0 - 0.02, y, markup_to_mpl(p.get("shape_legend_title", "")), transform=ax.transAxes, fontsize=fsl, va="center")
    y -= dy
    for mk, lab in zip(("o", "^"), p.get("shape_labels", ["False", "True"])):
        ax.scatter([x0 + 0.03], [y], transform=ax.transAxes, s=(fsl * 0.62) ** 2, c="#111111", marker=mk, clip_on=False, zorder=7)
        ax.text(x0 + 0.07, y, lab, transform=ax.transAxes, fontsize=fsl, va="center")
        y -= dy
    lab = select_labels(records, p)
    avoid = np.array([[r["x_val"], r["neg_log10_y"]] for r in records])
    items = [{"x": r["x_val"], "y": r["neg_log10_y"], "text": markup_to_mpl(r["label"] or r["feature_id"]), "color": _label_color(r, p)} for r in lab]
    repel_labels(ax, items, avoid, p, _point_radius_px(ax, p))
    return fig, lab


def _render_complex(records, p, ctx, counts):
    gc = p.get("group_colors", [])
    gmap = {e[0]: color_of(e[1], p) for e in gc}
    palette = ["#4E79A7", "#F28E2B", "#59A14F", "#B07AA1", "#76B7B2", "#EDC948", "#FF9DA7", "#9C755F"]
    for g in sorted({r["group"] for r in records if r["group"]}):
        if g not in gmap:
            gmap[g] = palette[len(gmap) % len(palette)]
    box_groups = [(e[0], e[3] if len(e) > 3 else None) for e in gc if len(e) > 3 and e[3]]
    if p.get("box_order"):
        rank = {g: i for i, g in enumerate(p["box_order"])}
        box_groups.sort(key=lambda bg: rank.get(bg[0], 99))
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300, layout="constrained")
    fig.get_layout_engine().set(w_pad=0.03, h_pad=0.03)
    gs = fig.add_gridspec(2, 1, height_ratios=[3.1, 1.2])
    ax = fig.add_subplot(gs[0])
    axb = fig.add_subplot(gs[1])
    axb.axis("off")
    _style_axes(ax, p)
    xlim, ylim = _limits(records, p)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    xc, yc = float(p["x_cutoff"]), float(p["y_cutoff"])
    sh = p.get("shade") or {}
    side = sh.get("side", "none")
    if side in ("left", "right"):
        x0, x1 = (xlim[0] + 0.004 * (xlim[1] - xlim[0]), -xc) if side == "left" else (xc, xlim[1])
        ax.add_patch(mpatches.FancyBboxPatch((x0, yc), x1 - x0, ylim[1] - yc - 0.004 * (ylim[1] - ylim[0]),
                                             boxstyle="round,pad=0,rounding_size=0.06", facecolor=sh.get("color", "#E6E6E6"), edgecolor="none", zorder=0.5))
        if sh.get("text"):
            ax.text(x0 + 0.01 * (xlim[1] - xlim[0]), ylim[1] - 0.012 * (ylim[1] - ylim[0]), sh["text"], ha="left", va="top",
                    fontsize=float(p["label_size"]), linespacing=0.95, zorder=1)
    _cutoff_lines(ax, p)
    d = float(p["point_size"])
    order = [e[0] for e in gc][::-1]
    for g in sorted(gmap, key=lambda g: order.index(g) if g in order else -1, reverse=True)[::-1]:
        pts = [r for r in records if r["group"] == g]
        if not pts:
            continue
        is_bg = g in [e[0] for e in gc if color_of(e[1], p) == p["col_ns"]]
        ax.scatter([r["x_val"] for r in pts], [r["neg_log10_y"] for r in pts], s=(d * (float(p["ns_point_scale"]) if is_bg else 1.0)) ** 2,
                   c=gmap[g], edgecolors="none", alpha=float(p["point_alpha"]), zorder=2 if is_bg else 4)
    ungrouped = [r for r in records if not r["group"]]
    if ungrouped:
        ax.scatter([r["x_val"] for r in ungrouped], [r["neg_log10_y"] for r in ungrouped], s=(d * 0.8) ** 2, c=p["col_ns"], edgecolors="none", zorder=2)
    _finalize_ticks(ax, p)
    _axis_titles(ax, p, ctx)
    _title(ax, p, ctx)
    _decorations(ax, p, ctx, xlim, counts)
    hs = []
    for e in gc:
        if len(e) > 2 and e[2]:
            hs.append(Line2D([0], [0], marker="o", ls="", markersize=d * 1.15, markerfacecolor=color_of(e[1], p), markeredgecolor="none", label=e[2]))
    if hs and p.get("legend") != "none":
        leg = ax.legend(handles=hs, loc="upper right", frameon=False, fontsize=float(p["legend_size"]), handletextpad=0.1,
                        labelspacing=0.3, borderaxespad=0.3)
    lab = select_labels(records, p)
    avoid = np.array([[r["x_val"], r["neg_log10_y"]] for r in records])
    items = [{"x": r["x_val"], "y": r["neg_log10_y"], "text": markup_to_mpl(r["label"] or r["feature_id"]), "color": _label_color(r, p, gmap)} for r in lab]
    repel_labels(ax, items, avoid, p, _point_radius_px(ax, p))
    # gene boxes for the shaded (enriched) side, derived from the data
    if side in ("left", "right") and box_groups:
        enriched = [r for r in records if r["neg_log10_y"] > yc and ((r["x_val"] <= -xc) if side == "left" else (r["x_val"] >= xc))]
        chunks = []
        maxr = int(p.get("box_max_rows", 6))
        for g, cap in box_groups:
            genes = [r["feature_id"] for r in sorted([r for r in enriched if r["group"] == g], key=lambda r: -r["neg_log10_y"])]
            parts = [genes[k:k + maxr] for k in range(0, len(genes), maxr)] or []
            for j, part in enumerate(parts):
                chunks.append((g, part, cap if j == len(parts) - 1 else None))
        if chunks:
            axb.text(0.0, 1.0, p.get("boxes_title", ""), transform=axb.transAxes, ha="left", va="top", fontsize=float(p["label_size"]) * 0.95)
            n = len(chunks)
            w = 1.0 / n
            for k, (g, genes, cap) in enumerate(chunks):
                col = gmap.get(g, "#999999")
                axb.add_patch(mpatches.FancyBboxPatch((k * w + 0.008, 0.16), w - 0.016, 0.68, boxstyle="round,pad=0,rounding_size=0.02",
                                                      transform=axb.transAxes, facecolor=lighten(col, 0.72 if col != p["col_highlight"] else 0.86), edgecolor="none"))
                axb.text(k * w + w / 2, 0.5, "\n".join(genes), transform=axb.transAxes, ha="center", va="center",
                         fontsize=float(p["label_size"]) * 0.92, linespacing=1.0)
                if cap:
                    axb.text(k * w + w / 2, 0.12, cap, transform=axb.transAxes, ha="center", va="top", fontsize=float(p["label_size"]) * 0.88,
                             color=col if col != p["col_highlight"] else "#111111")
    return fig, lab


def _nice_round(v):
    if v <= 0:
        return 1
    mag = 10 ** math.floor(math.log10(v))
    return round(v / mag) * mag


def _render_bubble(records, p, ctx, counts):
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(top=float(p.get("margin_top", 0.66)), bottom=float(p.get("margin_bottom", 0.26)), left=float(p.get("margin_left", 0.13)), right=0.97)
    _style_axes(ax, p)
    xlim, ylim = _limits(records, p)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    _cutoff_lines(ax, p)
    sizes = np.array([r["size"] if r["size"] is not None else 0.0 for r in records])
    smax = sizes.max() if sizes.size and sizes.max() > 0 else 1.0
    dmax = float(p.get("bubble_max_size", 12.0))
    m = max(abs(xlim[0]), abs(xlim[1]))
    cmap = mcolors.LinearSegmentedColormap.from_list("div", [p["col_down"], p["col_ns"], p["col_up"]])
    norm = mcolors.Normalize(vmin=-m * 0.85, vmax=m * 0.85)
    order = np.argsort(-sizes)
    xs = np.array([records[i]["x_val"] for i in order])
    ys = np.array([records[i]["neg_log10_y"] for i in order])
    ss = np.array([max(float(p["point_size"]), dmax * math.sqrt(max(sizes[i], 0) / smax)) ** 2 for i in order])
    ax.scatter(xs, ys, s=ss, c=cmap(norm(xs)), edgecolors=p.get("point_edge_color") or "#666666", linewidths=float(p.get("point_edge_width") or 0.8),
               alpha=float(p["point_alpha"]), zorder=3)
    _finalize_ticks(ax, p)
    _axis_titles(ax, p, ctx)
    t = fill(p.get("title"), ctx)
    if t:
        ax.text(-0.08, 1.05, markup_to_mpl(t), transform=ax.transAxes, ha="left", va="bottom", fontsize=float(p["title_size"]))
    # size legend from the data
    step = _nice_round(smax / 4.0)
    breaks = [step * k for k in (1, 2, 3)]
    fs = float(p.get("legend_size", 7))
    ax.text(0.32, 1.36, p.get("size_legend_title", ""), transform=ax.transAxes, ha="right", va="center", fontsize=fs * 1.08, linespacing=0.95)
    for k, b in enumerate(breaks):
        bx = 0.38 + k * 0.22
        ax.scatter([bx], [1.36], transform=ax.transAxes, s=(dmax * math.sqrt(b / smax)) ** 2, facecolors="none",
                   edgecolors="#6E6E6E", linewidths=0.9, clip_on=False)
        ax.text(bx + 0.045, 1.36, f"{b:,.0f}", transform=ax.transAxes, ha="left", va="center", fontsize=fs * 1.08)
    dt = p.get("direction_text") or {}
    if dt:
        ax.annotate("", xy=(-0.1, -0.27), xytext=(1.0, -0.27), xycoords="axes fraction",
                    arrowprops=dict(arrowstyle="<|-|>,head_length=0.5,head_width=0.22", lw=1.0, color="#2C3E50"), annotation_clip=False)
        fsd = float(p.get("direction_size", 8))
        ax.text(-0.08, -0.31, dt.get("left", ""), transform=ax.transAxes, ha="left", va="top", fontsize=fsd, linespacing=0.95)
        ax.text(0.98, -0.31, dt.get("right", ""), transform=ax.transAxes, ha="right", va="top", fontsize=fsd, linespacing=0.95)
    lab = select_labels(records, p)
    avoid = np.array([[r["x_val"], r["neg_log10_y"]] for r in records if r["neg_log10_y"] >= float(p["y_cutoff"]) * 0.8 or r in lab])
    items = [{"x": r["x_val"], "y": r["neg_log10_y"], "text": markup_to_mpl(r["label"] or r["feature_id"]), "color": _label_color(r, p)} for r in lab]
    rad = dmax * fig.dpi / 72.0 / 2.0 * 0.6
    repel_labels(ax, items, avoid, p, rad)
    return fig, lab


_LAYOUTS = {"single": _render_single, "grid": _render_grid, "clinical": _render_clinical, "complex": _render_complex, "bubble": _render_bubble}


# ---------------------------------------------------------------------------
# 7. Public render API
# ---------------------------------------------------------------------------
def render(records: list[dict], template_id: str, params: dict | None = None, fmt: str = "png", dpi: int = 300,
           demo: bool = False) -> tuple[bytes, dict]:
    tid = resolve_template_id(template_id)
    p = resolve_params(tid, params, demo=demo)
    recs = [dict(r) for r in records]
    counts = classify(recs, p)
    ctx = text_context(counts, p)
    _setup_fonts(p)
    layout = p.get("layout", "single")
    warnings = []
    ok, why = _layout_ok(recs, p)
    if not ok:
        warnings.append(f"{why}；已退回为通用单面板火山图。")
        layout = "single"
        p["layout"] = "single"
    fig, labelled = _LAYOUTS[layout](recs, p, ctx, counts)
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, facecolor="white")  # exact width x height (journal column sizes)
    plt.close(fig)
    meta = {
        "template_id": tid, "layout": layout, "counts": counts, "labelled": [r["feature_id"] for r in labelled],
        "warnings": warnings, "params": p,
    }
    return buf.getvalue(), meta


def render_volcano(records: list[dict], template_id: str, params: dict | None = None, out_path: str | Path = "volcano.pdf",
                   dpi: int = 300, demo: bool = False) -> dict:
    out_path = Path(out_path)
    fmt = out_path.suffix.lstrip(".").lower() or "png"
    data, meta = render(records, template_id, params, fmt=fmt, dpi=dpi, demo=demo)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    meta["out_path"] = str(out_path)
    _cb = globals().get("_on_engine_render_complete")
    if _cb:
        _cb(template_id, params, out_path, demo)
    return meta


def load_demo(template_id: str):
    tpl = get_template(template_id)
    return load_and_validate_data(DATASETS_DIR / tpl["demo_dataset"])


# ==== END OF ENGINE ====
# ---------------------------------------------------------------------------
# 8. Reproducible script export (standalone: engine + spec are embedded)
# ---------------------------------------------------------------------------
ENGINE_END_MARKER = "# ==== END OF " + "ENGINE ===="


def _on_engine_render_complete(template_id: str, params: dict | None, out_path: Path, demo: bool = False):
    try:
        _hub_dir = SKILL_DIR.parent
        if str(_hub_dir) not in sys.path:
            sys.path.insert(0, str(_hub_dir))
        import shiny_launcher
        ctx = globals().get("_LAST_LOAD_CONTEXT") or {}
        shiny_launcher.on_render_complete(
            skill_id=SKILL_DIR.name,
            template_id=template_id,
            input_path=ctx.get("source"),
            out_path=str(out_path),
            params=params,
            design=ctx.get("design"),
            engine="python",
            demo=demo,
        )
    except Exception:
        pass


def _engine_source() -> str:
    src = _ENGINE_FILE.read_text(encoding="utf-8")
    return src.split(ENGINE_END_MARKER)[0]


def _embedded_spec(tid: str) -> dict:
    spec = load_spec()
    return {"spec_version": spec["spec_version"], "defaults": spec["defaults"], "templates": [get_template(tid)]}


def _user_params(tid: str, params: dict | None) -> dict:
    """Only the parameters that differ from the template defaults (keeps exported scripts readable)."""
    base = resolve_params(tid, None)
    full = resolve_params(tid, params)
    return {k: v for k, v in full.items() if base.get(k) != v}


def generate_python_script(template_id: str, params: dict | None, data_path: str, mapping: dict | None = None,
                           design: dict | None = None) -> str:
    tid = resolve_template_id(template_id)
    tpl = get_template(tid)
    mapping = mapping or {}
    up = _user_params(tid, params)
    header = f'''#!/usr/bin/env python3
# ============================================================================
# Reproducible volcano plot — ds-science plot-volcano (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : python>=3.9, matplotlib, numpy        Run: python this_script.py
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
'''
    call = f'''
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
_SPEC_CACHE = json.loads(r"""{json.dumps(_embedded_spec(tid), ensure_ascii=False, indent=1)}""")
_ALIAS_CACHE = json.loads(r"""{json.dumps(load_aliases(), ensure_ascii=False)}""")

DATA_PATH = {data_path!r}
TEMPLATE_ID = {tid!r}
COLUMN_MAPPING = {json.dumps({k: v for k, v in mapping.items() if v}, ensure_ascii=False)}
DESIGN = {json.dumps(design or {}, ensure_ascii=False)}
PARAMS = {json.dumps(up, ensure_ascii=False, indent=4)}

if __name__ == "__main__":
    records, diag = load_and_validate_data(DATA_PATH, design=DESIGN or None, **COLUMN_MAPPING)
    print("mapped columns:", diag["mapped_columns"], "| rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    for ext in ("pdf", "png", "svg"):
        meta = render_volcano(records, TEMPLATE_ID, PARAMS, out_path=f"volcano_{{TEMPLATE_ID}}.{{ext}}")
    print("counts:", meta["counts"], "->", f"volcano_{{TEMPLATE_ID}}.pdf/.png/.svg")
'''
    return header + _engine_source() + call


def generate_r_script(template_id: str, params: dict | None, data_path: str, mapping: dict | None = None,
                      design: dict | None = None) -> str:
    tid = resolve_template_id(template_id)
    tpl = get_template(tid)
    mapping = mapping or {}
    up = _user_params(tid, params)
    r_engine = (SKILL_DIR / "R" / "volcano_engine.R").read_text(encoding="utf-8").split(ENGINE_END_MARKER)[0]

    def rstr(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    spec_json = json.dumps(_embedded_spec(tid), ensure_ascii=False)
    alias_json = json.dumps(load_aliases(), ensure_ascii=False)
    params_json = json.dumps(up, ensure_ascii=False)
    mapping_args = ", ".join(f"{k} = {rstr(v)}" for k, v in mapping.items() if v)
    return f'''#!/usr/bin/env Rscript
# ============================================================================
# Reproducible volcano plot — ds-science plot-volcano (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork (svg export: base svg())
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
{r_engine}
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
.VOLCANO_SPEC <- jsonlite::fromJSON({rstr(spec_json)}, simplifyVector = FALSE)
.VOLCANO_ALIASES <- jsonlite::fromJSON({rstr(alias_json)}, simplifyVector = FALSE)

DATA_PATH   <- {rstr(data_path)}
TEMPLATE_ID <- {rstr(tid)}
DESIGN      <- jsonlite::fromJSON({rstr(json.dumps(design or {}))}, simplifyVector = FALSE)
PARAMS      <- jsonlite::fromJSON({rstr(params_json)}, simplifyVector = FALSE)

dat <- load_volcano_data(DATA_PATH{", " + mapping_args if mapping_args else ""}, design = if (length(DESIGN)) DESIGN else NULL)
message("mapped columns: ", paste(names(dat$diag$mapped_columns), unlist(dat$diag$mapped_columns), sep = "=", collapse = ", "))
for (w in dat$diag$warnings) message("WARNING: ", w)
res <- plot_volcano(dat$data, TEMPLATE_ID, PARAMS)
for (ext in c("pdf", "png", "svg")) save_volcano(res, paste0("volcano_", TEMPLATE_ID, ".", ext))
message("counts: up=", res$counts$n_up, " down=", res$counts$n_down, " ns=", res$counts$n_ns)
'''


# ==== END OF ENGINE ====
# ---------------------------------------------------------------------------
# 9. Verification and CLI (not embedded in exported scripts)
# ---------------------------------------------------------------------------
def _side_by_side(paths: list[Path], titles: list[str], out: Path, target_h: int = 700):
    from PIL import Image, ImageDraw, ImageFont
    ims = []
    for pth in paths:
        im = Image.open(pth).convert("RGB")
        w = int(im.width * target_h / im.height)
        ims.append(im.resize((w, target_h), Image.LANCZOS))
    pad, head = 24, 44
    W = sum(i.width for i in ims) + pad * (len(ims) + 1)
    canvas = Image.new("RGB", (W, target_h + head + pad), "white")
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26)
    except Exception:
        font = ImageFont.load_default()
    x = pad
    for im, t in zip(ims, titles):
        draw.text((x, 8), t, fill="#333333", font=font)
        canvas.paste(im, (x, head))
        x += im.width + pad
    canvas.save(out)


def verify_all(with_r: bool = False, only: list[str] | None = None) -> list[dict]:
    out_dir = SKILL_DIR / "previews"
    out_dir.mkdir(exist_ok=True)
    archive = SKILL_DIR.parent.parent / "volcano"
    rscript = shutil.which("Rscript") or ("/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None)
    results = []
    for tpl in list_templates():
        tid = tpl["id"]
        if only and tid not in only:
            continue
        records, diag = load_demo(tid)
        py_png = out_dir / f"{tid}_python.png"
        meta = render_volcano(records, tid, None, out_path=py_png, dpi=220, demo=True)
        render_volcano(records, tid, None, out_path=out_dir / f"{tid}_python.pdf", demo=True)
        paths, titles = [archive / f"plot_{tpl['plot_id']}" / "figure.webp"], [f"Original (Source figure #{tpl['plot_id']})"]
        paths.append(py_png)
        titles.append("Python engine")
        if with_r and rscript:
            r_png = out_dir / f"{tid}_R.png"
            cmd = [rscript, str(SKILL_DIR / "R" / "volcano_engine.R"), "--input", str(DATASETS_DIR / tpl["demo_dataset"]),
                   "--template", tid, "--out", str(r_png), "--demo", "--dpi", "220"]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and r_png.exists():
                paths.append(r_png)
                titles.append("R engine")
            else:
                print(f"[R FAIL] {tid}\n{proc.stderr[-1500:]}")
        _side_by_side(paths, titles, out_dir / f"{tid}_compare.png")
        print(f"[OK] rank {tpl['rank']:>2} {tid:16s} layout={meta['layout']:8s} counts={meta['counts']} warnings={meta['warnings']}")
        results.append(meta)
    return results


def main():
    ap = argparse.ArgumentParser(description="ds-science volcano engine (spec v2)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--with-r", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--input")
    ap.add_argument("--template", default="volcano_65487")
    ap.add_argument("--out", default="volcano.pdf")
    ap.add_argument("--col-feature")
    ap.add_argument("--col-x")
    ap.add_argument("--col-y")
    ap.add_argument("--y-kind", choices=["p", "neglog10"])
    ap.add_argument("--params", help="JSON string or path with parameter overrides")
    ap.add_argument("--demo", action="store_true", help="apply the template's demo axis overrides")
    ap.add_argument("--n1", type=int)
    ap.add_argument("--n2", type=int)
    a = ap.parse_args()
    if a.list:
        for t in list_templates():
            print(f"{t['rank']:>2}  {t['id']:16s} likes={t['likes']} views={t['views']:<4} {t['journal']} {t['year']} — {t['name']}")
        return
    if a.verify_all:
        verify_all(with_r=a.with_r, only=a.only)
        return
    if not a.input:
        ap.error("--input is required (or use --list / --verify-all)")
    params = None
    if a.params:
        params = json.loads(Path(a.params).read_text() if Path(a.params).exists() else a.params)
    design = {"n_group1": a.n1, "n_group2": a.n2} if a.n1 and a.n2 else None
    try:
        records, diag = load_and_validate_data(a.input, a.col_feature, a.col_x, a.col_y, a.y_kind, design)
    except DataContractError as e:
        print("DataContractError:", e, file=sys.stderr)
        sys.exit(2)
    print("mapped:", diag["mapped_columns"], "rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    meta = render_volcano(records, a.template, params, out_path=a.out, demo=a.demo)
    for w in meta["warnings"]:
        print("WARNING:", w)
    print("wrote", a.out, meta["counts"])


if __name__ == "__main__":
    main()
