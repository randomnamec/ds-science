#!/usr/bin/env python3
"""
ds-science publication enrichment dot / bubble engine (Python / matplotlib) — spec v2.0.0
=========================================================================================

Single source of truth:  ../spec/templates.json  and  ../spec/column_aliases.json
(the R engine ../R/enrichment_dot_engine.R reads the same two files, so both renderers
draw the same template from the same parameters).

Public API
----------
load_and_validate_data(source, col_term=None, col_x=None, col_color=None, col_size=None,
                       col_category=None, col_cluster=None, design=None)
    -> (records, diagnostics)          raises DataContractError on anything ambiguous
list_templates() / get_template(id) / resolve_params(id, params, demo=False)
render(records, template_id, params=None, fmt="png", dpi=300, demo=False) -> (bytes, meta)
render_enrichment_dot(records, template_id, params=None, out_path=..., dpi=300, demo=False) -> meta
generate_python_script(...) / generate_r_script(...)   standalone, reproducible scripts

CLI:  python enrichment_dot_engine.py --list
      python enrichment_dot_engine.py --input enrichGO.tsv --template enrichment_dot_61257 --out fig.pdf
      python enrichment_dot_engine.py --verify-all [--with-r]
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
    """Raised when an input table cannot be mapped to the enrichment_dot DataContract unambiguously."""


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
    """defaults <- template style <- (demo_overrides if demo) <- user params."""
    tpl = get_template(template_id)
    p = copy.deepcopy(load_spec()["defaults"])
    p.update(copy.deepcopy(tpl.get("style", {})))
    if demo:
        p.update(copy.deepcopy(tpl.get("demo_overrides", {})))
    for k, v in (params or {}).items():
        if v is None or (isinstance(v, str) and v == "" and k not in ("title", "xlab", "ylab", "footnote", "cbar_title", "size_title")):
            continue
        if isinstance(v, dict) and isinstance(p.get(k), dict):
            merged = dict(p[k])
            merged.update({kk: vv for kk, vv in v.items() if vv is not None})
            p[k] = merged
        else:
            p[k] = v
    return p


# ---------------------------------------------------------------------------
# 2. DataContract loader & fraction parser
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def parse_ratio_or_float(val: str | float | int | None) -> tuple[float | None, float | None, float | None]:
    """Parse numeric string or fraction '15/120' -> (float_value, numerator, denominator)."""
    if val is None:
        return None, None, None
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return None, None, None
        return float(val), None, None
    s = str(val).strip()
    if not s:
        return None, None, None
    if "/" in s:
        parts = s.split("/", 1)
        try:
            num = float(parts[0].strip())
            den = float(parts[1].strip())
            if den > 0 and not math.isnan(num) and not math.isnan(den):
                return num / den, num, den
        except ValueError:
            pass
    try:
        v = float(s)
        if math.isnan(v) or math.isinf(v):
            return None, None, None
        return v, None, None
    except ValueError:
        return None, None, None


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


def map_columns(headers: list[str], body: list[list[str]] | None = None,
                col_term: str | None = None, col_x: str | None = None,
                col_color: str | None = None, col_size: str | None = None,
                col_category: str | None = None, col_cluster: str | None = None) -> dict:
    al = load_aliases()
    for name, col in (("col_term", col_term), ("col_x", col_x), ("col_color", col_color),
                      ("col_size", col_size), ("col_category", col_category), ("col_cluster", col_cluster)):
        if col and col not in headers:
            raise DataContractError(f"{name}={col!r} 不在表头中。可用列：{headers}")
    used: set[str] = set()
    warnings: list[str] = []

    # 1. term (pathway / GO term / gene / feature)
    cterm = col_term if col_term else _match_exact(headers, al["term"], used)
    if cterm is None and "" in headers:
        cterm = ""
    if cterm is None:
        raise DataContractError(
            "找不到通路/特征名称列 (term)。支持的列名示例：Description / Term / term_name / pathway / features.plot / gene / ID。"
            f"当前表头：{headers}。请在 col_term 中手动指定。"
        )
    used.add(cterm)

    # 2. x_val (quantitative enrichment ratio/score OR categorical cluster)
    all_color_aliases = al["color_p_adj"] + al["color_neglog10"] + al["color_score"] + al["color_p_raw"]
    x_kind = "quantitative"
    if col_x:
        cx = col_x
        if _norm(cx) in {_norm(a) for a in al["x_categorical"]}:
            x_kind = "categorical"
    else:
        cx_quant = _match_exact(headers, al["x_quantitative"], used)
        cx_cat = _match_exact(headers, al["x_categorical"], used)
        if cx_quant is not None:
            rem_color = _match_exact(headers, all_color_aliases, used | {cx_quant})
            if rem_color is None and cx_cat is not None:
                cx = cx_cat
                x_kind = "categorical"
            else:
                cx = cx_quant
        else:
            cx = cx_cat
            if cx is not None:
                x_kind = "categorical"
    if cx is None:
        raise DataContractError(
            "找不到富集度或分组横轴列 (x_val)。支持的列名示例：GeneRatio / RichFactor / FoldEnrichment / enrichment_ratio / NES / log2OR / "
            f"Cluster / cell_type / id。当前表头：{headers}。请在 col_x 中手动指定。"
        )
    used.add(cx)

    # 3. color_val (p.adjust / FDR / qvalue / neg_log10_p / avg.exp.scaled / NES / pvalue)
    color_kind = "score"
    ccolor = col_color
    if ccolor:
        nc = _norm(ccolor)
        if nc in {_norm(a) for a in al["color_p_adj"]}:
            color_kind = "p_adj"
        elif nc in {_norm(a) for a in al["color_neglog10"]}:
            color_kind = "neglog10"
        elif nc in {_norm(a) for a in al["color_p_raw"]}:
            color_kind = "p_raw"
    else:
        for alias_list, k in (
            (al["color_p_adj"], "p_adj"),
            (al["color_neglog10"], "neglog10"),
            (al["color_score"], "score"),
            (al["color_p_raw"], "p_raw"),
        ):
            ccolor = _match_exact(headers, alias_list, used)
            if ccolor is not None:
                color_kind = k
                break
    if ccolor is None:
        raise DataContractError(
            "找不到显著性或颜色映射列 (color_val)。支持：p.adjust / padj / FDR / qvalue / avg.exp.scaled / NES / pvalue。"
            f"当前表头：{headers}。请在 col_color 中手动指定。"
        )
    used.add(ccolor)
    if color_kind == "p_raw":
        warnings.append(
            f"使用的是未校正原始 P 值列 '{ccolor}'（未见 p.adjust / FDR / qvalue 多重检验校正列）。"
            "富集分析涉及大量通路多重比较，发表时强烈建议使用 BH/FDR 校正后的显著性指标。"
        )

    # 4. size_val (Count / pct.exp / intersection_size / SetSize / size)
    csize = col_size if col_size else _match_exact(headers, al["size_val"], used)
    if csize is None and _norm(cx) in ("generatio", "overlap", "richfactor"):
        csize = cx
    if csize is None:
        raise DataContractError(
            "找不到气泡大小映射列 (size_val)。支持：Count / gene_count / intersection_size / pct.exp / size / SetSize。"
            f"当前表头：{headers}。请在 col_size 中手动指定。"
        )
    used.add(csize)

    # 5. optional columns (category, cluster, panel_col, label, highlight)
    optional: dict[str, str] = {}
    if col_category:
        optional["category"] = col_category
        used.add(col_category)
    else:
        ccat = _match_exact(headers, al["optional"]["category"], used)
        if ccat is not None:
            optional["category"] = ccat
            used.add(ccat)

    if col_cluster:
        optional["cluster"] = col_cluster
        used.add(col_cluster)
    else:
        ccl = _match_exact(headers, al["optional"]["cluster"], used)
        if ccl is not None:
            optional["cluster"] = ccl
            used.add(ccl)
        elif x_kind == "categorical":
            optional["cluster"] = cx

    for key in ("panel_col", "label", "highlight"):
        c = _match_exact(headers, al["optional"].get(key, []), used)
        if c is not None:
            optional[key] = c

    return {
        "term": cterm,
        "x_val": cx,
        "x_kind": x_kind,
        "color_val": ccolor,
        "color_kind": color_kind,
        "size_val": csize,
        "optional": optional,
        "warnings": warnings,
    }


def design_guardrail(design: dict | None = None, *, color_kind: str | None = None,
                     inferred_gene_count: float | None = None) -> dict:
    """Enrichment and experimental design guardrails."""
    msgs: list[str] = []
    level = "ok"

    def bump(new_lvl: str):
        nonlocal level
        order = {"ok": 0, "unknown": 1, "caution": 2, "block": 3}
        if order.get(new_lvl, 0) > order.get(level, 0):
            level = new_lvl

    d = design or {}
    # 1. Sample size check if n_group1 / n_group2 provided
    n1_raw, n2_raw = d.get("n_group1"), d.get("n_group2")
    if n1_raw is not None and n2_raw is not None:
        try:
            n1, n2 = int(n1_raw), int(n2_raw)
            if n1 > 0 and n2 > 0:
                if min(n1, n2) < 2:
                    bump("block")
                    msgs.append(
                        f"⛔ 上游差异设计为 {n1} vs {n2}（1 vs 1 无生物学重复）：组内方差无法估计，由此派生的 DEG 富集 P 值在统计上不可靠，建议改用全基因排序 GSEA Explorative 模式并在图注中声明。"
                    )
                elif min(n1, n2) < 3:
                    bump("caution")
                    msgs.append(f"⚠️ 上游设计为 {n1} vs {n2}（每组仅 2 个生物学重复）：差异基因检出功效较低，富集通路可能遗漏真实信号。")
                elif d.get("paired"):
                    msgs.append("配对实验设计：请确认上游差异分析模型已纳入配对协变量。")
        except (TypeError, ValueError):
            pass

    # 2. Gene list size < 5 check
    gl_raw = d.get("gene_list_size") if d.get("gene_list_size") is not None else d.get("n_genes")
    if gl_raw is None:
        gl_raw = d.get("query_size")
    gl_val = None
    if gl_raw is not None:
        try:
            gl_val = float(gl_raw)
        except (TypeError, ValueError):
            gl_val = None
    elif inferred_gene_count is not None:
        gl_val = float(inferred_gene_count)

    if gl_val is not None and 0 < gl_val < 5:
        bump("caution")
        msgs.append(
            f"⚠️ 输入前景基因集过小（gene list size = {int(gl_val)} < 5）：超几何检验 / Fisher 精确检验在 < 5 个基因时极易受单基因偶然重叠影响，建议放宽差异阈值或改用全转录组 GSEA。"
        )

    # 3. Raw p-value without multiple testing correction check
    use_raw = bool(d.get("use_raw_p")) or (str(d.get("p_adjust_method", "")).lower() == "none") or (color_kind == "p_raw")
    if use_raw:
        bump("caution")
        msgs.append(
            "⚠️ 当前使用未校正原始 P 值（raw pvalue）而非多重检验校正值（p.adjust / FDR / qvalue）：GO/KEGG 常同时检验上千条通路，未校正 P 值会导致高假阳性率。"
        )

    return {"level": level, "messages": msgs}


def load_and_validate_data(source, col_term: str | None = None, col_x: str | None = None,
                           col_color: str | None = None, col_size: str | None = None,
                           col_category: str | None = None, col_cluster: str | None = None,
                           design: dict | None = None) -> tuple[list[dict], dict]:
    """Read CSV/TSV text, path or bytes and validate against the enrichment_dot DataContract."""
    headers, body = _read_table(source)
    m = map_columns(headers, body, col_term, col_x, col_color, col_size, col_category, col_cluster)
    warnings = list(m.pop("warnings"))
    idx = {h: i for i, h in enumerate(headers)}
    opt = m["optional"]

    def cell(row, col):
        if col is None or col not in idx:
            return ""
        i = idx[col]
        return row[i].strip() if i < len(row) else ""

    records: list[dict] = []
    dropped = 0
    denominators: list[float] = []
    counts_seen: list[float] = []

    for n, row in enumerate(body):
        term_str = cell(row, m["term"]) or f"Term_{n + 1}"
        x_raw = cell(row, m["x_val"])
        c_raw = cell(row, m["color_val"])
        s_raw = cell(row, m["size_val"])

        c_val, _, _ = parse_ratio_or_float(c_raw)
        s_val, s_num, s_den = parse_ratio_or_float(s_raw)
        if s_num is not None and _norm(m["size_val"]) == "overlap":
            # In Enrichr Overlap '14/200', use numerator 14 as overlapping gene count for dot size
            s_val = s_num

        x_num, x_num_part, x_den_part = parse_ratio_or_float(x_raw)
        if x_den_part is not None:
            denominators.append(x_den_part)
        if x_num_part is not None:
            counts_seen.append(x_num_part)
        elif s_val is not None and _norm(m["size_val"]) in ("count", "genecount", "intersectionsize", "ngenes", "size"):
            counts_seen.append(s_val)

        if c_val is None or s_val is None:
            dropped += 1
            continue
        if m["x_kind"] == "quantitative" and x_num is None and not opt.get("cluster"):
            dropped += 1
            continue

        cl_str = cell(row, opt.get("cluster")) if opt.get("cluster") else (x_raw if x_num is None else "")
        cat_str = cell(row, opt.get("category"))
        pcol_str = cell(row, opt.get("panel_col"))

        if m["color_kind"] in ("p_adj", "p_raw"):
            pv = max(min(c_val, 1.0), 1e-300)
            neg_log10_p = -math.log10(pv)
        elif m["color_kind"] == "neglog10":
            neg_log10_p = abs(c_val)
            pv = 10.0 ** (-min(neg_log10_p, 300.0))
        else:
            pv = c_val
            neg_log10_p = c_val

        records.append({
            "term": term_str,
            "x_raw": x_raw,
            "x_num": x_num if x_num is not None else 0.0,
            "color_val": c_val,
            "p_val": pv,
            "neg_log10_p": neg_log10_p,
            "size_val": s_val,
            "category": cat_str,
            "cluster": cl_str,
            "panel_col": pcol_str,
        })

    if not records:
        raise DataContractError(
            f"列 term='{m['term']}', x='{m['x_val']}', color='{m['color_val']}', size='{m['size_val']}' 中没有有效数值行（共 {len(body)} 行）。"
        )
    if dropped:
        warnings.append(f"剔除了 {dropped} 行（存在缺失值或非数值），保留 {len(records)} 行。")

    inferred_gl = None
    if denominators:
        inferred_gl = max(denominators)
    elif counts_seen and len(records) >= 1:
        # Only infer small gene list if query_size column exists or explicitly small
        if "query_size" in idx:
            qvals = [parse_ratio_or_float(cell(r, "query_size"))[0] for r in body]
            qvals = [q for q in qvals if q is not None]
            if qvals:
                inferred_gl = max(qvals)

    guard = design_guardrail(design, color_kind=m["color_kind"], inferred_gene_count=inferred_gl)
    for msg in guard["messages"]:
        if msg not in warnings:
            warnings.append(msg)

    diag = {
        "n_input_rows": len(body),
        "n_rows": len(records),
        "n_dropped": dropped,
        "mapped_columns": {
            "term": m["term"],
            "x_val": m["x_val"],
            "color_val": m["color_val"],
            "size_val": m["size_val"],
        },
        "x_kind": m["x_kind"],
        "color_kind": m["color_kind"],
        "optional_columns": opt,
        "available_columns": headers,
        "warnings": warnings,
        "guardrail": guard["level"],
    }
    globals()["_LAST_LOAD_CONTEXT"] = {
        "source": str(source) if isinstance(source, (str, Path)) and len(str(source)) < 1024 and "\n" not in str(source) else None,
        "design": design,
    }
    return records, diag


# ---------------------------------------------------------------------------
# 3. Counts, markup helpers, colormaps, and sizing
# ---------------------------------------------------------------------------
def summarize_records(records: list[dict], p: dict) -> dict:
    terms = list(dict.fromkeys(r["term"] for r in records))
    clusters = list(dict.fromkeys(r["cluster"] for r in records if r["cluster"]))
    pcut = float(p.get("p_cutoff", 0.05))
    n_sig = sum(1 for r in records if r["p_val"] <= pcut or abs(r["color_val"]) >= 1.0)
    return {
        "n_terms": len(terms),
        "n_clusters": max(1, len(clusters)),
        "n_dots": len(records),
        "n_sig": n_sig,
    }


_PH_RE = re.compile(r"\{(n_terms|n_clusters|n_dots|n_sig|p_cutoff)\}")
_MARK_RE = re.compile(r"(\*[^*\n]+\*|_\{[^}]*\}|\^\{[^}]*\})")


def text_context(counts: dict, p: dict) -> dict:
    ctx = {k: f"{v:,}" for k, v in counts.items()}
    ctx["p_cutoff"] = f"{float(p.get('p_cutoff', 0.05)):g}"
    return ctx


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
        else:
            out.append(ch)
    return "".join(out)


def markup_to_mpl(text: str | None) -> str:
    if not text:
        return ""
    lines = []
    for line in str(text).split("\n"):
        parts = _MARK_RE.split(line)
        if len(parts) == 1:
            lines.append(line)
            continue
        buf = []
        for tok in parts:
            if not tok:
                continue
            if tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
                buf.append(r"$\mathit{" + _mt_escape(tok[1:-1]) + "}$")
            elif tok.startswith("_{") and tok.endswith("}"):
                buf.append(r"$_{\mathrm{" + _mt_escape(tok[2:-1]) + "}}$")
            elif tok.startswith("^{") and tok.endswith("}"):
                buf.append(r"$^{\mathrm{" + _mt_escape(tok[2:-1]) + "}}$")
            else:
                buf.append(tok)
        lines.append("".join(buf))
    return "\n".join(lines)


def _setup_fonts(p: dict):
    fam = p.get("font_family", "Arial")
    plt.rcParams["font.sans-serif"] = [fam, "Arial", "Helvetica", "DejaVu Sans"]
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["mathtext.fontset"] = "custom"
    plt.rcParams["mathtext.rm"] = fam
    plt.rcParams["mathtext.it"] = f"{fam}:italic"
    plt.rcParams["mathtext.bf"] = f"{fam}:bold"
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    plt.rcParams["svg.fonttype"] = "none"


def _build_cmap(p: dict) -> mcolors.Colormap:
    cols = p.get("cmap_colors")
    if not cols or len(cols) < 2:
        cols = [p.get("col_low", "#2166AC"), p.get("col_mid", "#F7F7F7"), p.get("col_high", "#B2182B")]
    return mcolors.LinearSegmentedColormap.from_list("enrichment_cmap", cols, N=256)


def _map_diameters(values: np.ndarray, p: dict, v_ref_min: float | None = None, v_ref_max: float | None = None) -> np.ndarray:
    dmin = float(p.get("size_min", 2.0))
    dmax = float(p.get("size_max", 12.5))
    brks = p.get("size_breaks")
    lo = float(v_ref_min) if v_ref_min is not None else (min(float(values.min()), float(min(brks))) if brks else float(values.min()))
    hi = float(v_ref_max) if v_ref_max is not None else (max(float(values.max()), float(max(brks))) if brks else float(values.max()))
    if hi <= lo:
        hi = lo + 1.0
    t = np.clip((values - lo) / (hi - lo), 0.0, 1.0)
    if p.get("size_invert"):
        t = 1.0 - t
    return dmin + (dmax - dmin) * np.sqrt(t)


def _style_box_or_classic(ax, p: dict):
    fr = p.get("frame", "box")
    fc = p.get("frame_color", "#222222")
    lw = float(p.get("axis_line_width", 0.8))
    if fr == "none":
        for sp in ax.spines.values():
            sp.set_visible(False)
    elif fr == "classic":
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_visible(True)
            ax.spines[s].set_color(fc)
            ax.spines[s].set_linewidth(lw)
    else:
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_color(fc)
            sp.set_linewidth(lw)
    if p.get("grid"):
        ax.grid(True, color="#E5E5E5", linewidth=0.6, zorder=0)
        ax.set_axisbelow(True)
    else:
        ax.grid(False)


# ---------------------------------------------------------------------------
# 4. Layout renderers
# ---------------------------------------------------------------------------
def _layout_ok(records: list[dict], p: dict) -> tuple[bool, str]:
    layout = p.get("layout", "matrix")
    if layout in ("matrix", "category_shape_matrix", "multi_module", "paired_clinical", "banded_matrix"):
        clusters = [r["cluster"] for r in records if r["cluster"]]
        if not clusters:
            return False, "该模板的多组矩阵版式需要 cluster 列（多组/多细胞群比较）"
    return True, ""


def _render_matrix(records: list[dict], p: dict, ctx: dict, counts: dict):
    terms = list(dict.fromkeys(r["term"] for r in records))
    max_t = int(p.get("top_n_terms", 50))
    if max_t > 0 and len(terms) > max_t:
        terms = terms[:max_t]
        records = [r for r in records if r["term"] in set(terms)]
    clusters = list(dict.fromkeys(r["cluster"] for r in records if r["cluster"]))
    if p.get("cluster_order"):
        order_c = [c for c in p["cluster_order"] if c in clusters]
        clusters = order_c + [c for c in clusters if c not in order_c]

    t_idx = {t: i for i, t in enumerate(terms)}
    c_idx = {c: i for i, c in enumerate(clusters)}

    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    has_strip = bool(p.get("right_strip"))
    leg_pos = p.get("legend", "right")
    has_row_mods = bool(p.get("row_module_boxes"))
    has_col_brks = bool(p.get("col_group_brackets"))

    if has_strip and leg_pos == "bottom":
        # Layout for enrichment_dot_3800 (top X-axis, right category strip, bottom legends)
        ax = fig.add_axes([0.19, 0.20, 0.75, 0.68])
        ax_strip = fig.add_axes([0.955, 0.20, 0.022, 0.68], sharey=ax)
    elif has_row_mods and has_col_brks:
        # Layout for enrichment_dot_105832
        ax = fig.add_axes([0.19, 0.23, 0.66, 0.73])
        ax_strip = None
    elif float(p["width"]) / float(p["height"]) > 2.0:
        # Wide horizontal layout for enrichment_dot_92510
        ax = fig.add_axes([0.10, 0.26, 0.71, 0.66])
        ax_strip = None
    elif len(terms) >= 14 and len(clusters) <= 5:
        # Classic GO compareCluster layout for enrichment_dot_61257
        ax = fig.add_axes([0.48, 0.11, 0.30, 0.84])
        ax_strip = None
    else:
        # Compact cell-type matrix for enrichment_dot_96217 and general matrices
        ax = fig.add_axes([0.23, 0.28, 0.44, 0.61])
        ax_strip = None

    _style_box_or_classic(ax, p)
    n_t, n_c = len(terms), len(clusters)
    ax.set_xlim(-0.6, n_c - 0.4)
    ax.set_ylim(n_t - 0.4, -0.6)  # top-to-bottom order

    xs = np.array([c_idx[r["cluster"]] for r in records], dtype=float)
    ys = np.array([t_idx[r["term"]] for r in records], dtype=float)
    cvals = np.array([r["color_val"] for r in records], dtype=float)
    svals = np.array([r["x_num"] if p.get("size_from_x") and r["x_num"] > 0 else r["size_val"] for r in records], dtype=float)

    vmin = float(p["vmin"]) if p.get("vmin") is not None else float(cvals.min())
    vmax = float(p["vmax"]) if p.get("vmax") is not None else float(cvals.max())
    if vmax <= vmin:
        vmax = vmin + 1.0
    cmap = _build_cmap(p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)

    diams = _map_diameters(svals, p)
    ec = p.get("point_edge_color") or "none"
    ew = float(p.get("point_edge_width") or 0.0)
    ax.scatter(xs, ys, s=diams ** 2, c=cmap(norm(cvals)), edgecolors=ec, linewidths=ew,
               alpha=float(p.get("point_alpha", 1.0)), zorder=3)

    # Axes ticks & labels
    ts = float(p.get("tick_size", 7.5))
    xpos = p.get("x_axis_pos", "bottom")
    xang = float(p.get("x_tick_angle", 45))
    ax.set_xticks(range(n_c))
    if xpos == "top":
        ax.xaxis.tick_top()
        ax.xaxis.set_label_position("top")
        ha = "left" if xang > 0 else "center"
        ax.set_xticklabels([markup_to_mpl(c) for c in clusters], rotation=xang, ha=ha, va="bottom", fontsize=ts)
    else:
        ha = "right" if 0 < xang < 85 else ("center" if xang == 0 else "center")
        ax.set_xticklabels([markup_to_mpl(c) for c in clusters], rotation=xang, ha=ha, fontsize=ts)

    col_pal = p.get("col_tick_palette") or {}
    if col_pal:
        for idx_i, lbl in enumerate(ax.get_xticklabels()):
            if str(idx_i) in col_pal:
                lbl.set_color(col_pal[str(idx_i)])

    ax.set_yticks(range(n_t))
    ytick_labels = [f"*{t}*" if p.get("y_italic") and "*" not in t else t for t in terms]
    ax.set_yticklabels([markup_to_mpl(t) for t in ytick_labels], fontsize=ts, color=p.get("y_tick_color", "#111111"))
    ax.tick_params(axis="both", length=3.2, width=float(p.get("axis_line_width", 0.8)), color=p.get("frame_color", "#222222"))

    # Titles
    ats = float(p.get("axis_title_size", 8.5))
    awt = "bold" if p.get("axis_title_bold") else "normal"
    if p.get("xlab"):
        if xpos == "top":
            ax.text(0.0, 1.09, markup_to_mpl(fill(p["xlab"], ctx)), transform=ax.transAxes, ha="left", va="bottom", fontsize=ats, fontweight=awt)
        else:
            ax.set_xlabel(markup_to_mpl(fill(p["xlab"], ctx)), fontsize=ats, fontweight=awt)
    if p.get("ylab"):
        ax.set_ylabel(markup_to_mpl(fill(p["ylab"], ctx)), fontsize=ats, fontweight=awt)
    if p.get("title"):
        ax.set_title(markup_to_mpl(fill(p["title"], ctx)), fontsize=float(p.get("title_size", 10.0)),
                     fontweight="bold" if p.get("title_bold") else "normal", pad=10)

    # Row module dashed boxes (e.g. enrichment_dot_105832 CM / EC / FB markers)
    for mb in p.get("row_module_boxes", []):
        r0, r1 = float(mb["start_idx"]) - 0.45, float(mb["end_idx"]) + 0.45
        rect = mpatches.Rectangle((-1.8, r0), n_c + 1.35, r1 - r0, fill=False, edgecolor="#111111",
                                  linewidth=0.95, linestyle=(0, (4, 3)), clip_on=False, zorder=5)
        ax.add_patch(rect)
        ax.text(-5.2, (r0 + r1) / 2.0, mb["label"], rotation=90, ha="center", va="center",
                fontsize=ts * 1.18, color=mb.get("color", "#111111"), clip_on=False)

    # Column lineage brackets below X-axis (e.g. enrichment_dot_105832 CM / EC / MC-FB)
    for cb in p.get("col_group_brackets", []):
        c0, c1 = int(cb["start_idx"]), int(cb["end_idx"])
        y_num = n_t + 5.6
        y_line = n_t + 6.3
        for k, ci in enumerate(range(c0, c1 + 1), start=1):
            ax.text(ci, y_num, str(k), ha="center", va="bottom", fontsize=ts * 0.95, color="#111111", clip_on=False)
        ax.plot([c0 - 0.4, c1 + 0.4], [y_line, y_line], color="#666666", lw=1.0, clip_on=False)
        ax.plot([c0 - 0.4, c0 - 0.4], [y_num - 0.7, y_line + 1.1], color="#666666", lw=1.0, clip_on=False)
        ax.plot([c1 + 0.4, c1 + 0.4], [y_num - 0.7, y_line + 1.1], color="#666666", lw=1.0, clip_on=False)
        ax.text((c0 + c1) / 2.0, y_line + 1.1, cb["label"], ha="center", va="top", fontsize=ts * 1.15, color="#111111", clip_on=False)

    # Right category annotation strip (e.g. enrichment_dot_3800 ZFIN GO term)
    if ax_strip is not None and has_strip:
        rs = p["right_strip"]
        pal = rs.get("palette", {})
        term_cat = {r["term"]: r["category"] for r in records if r["category"]}
        for i, t in enumerate(terms):
            cat = term_cat.get(t, "")
            col = pal.get(cat, "#CCCCCC")
            ax_strip.add_patch(mpatches.Rectangle((0, i - 0.5), 1.0, 1.0, facecolor=col, edgecolor="none"))
        ax_strip.set_xlim(0, 1)
        ax_strip.axis("off")

    # Legends
    ls = float(p.get("legend_size", 7.8))
    s_brks = p.get("size_breaks") or [round(float(np.percentile(svals, q)), 2) for q in (25, 50, 75, 95)]
    s_diams = _map_diameters(np.array(s_brks, dtype=float), p, v_ref_min=min(float(svals.min()), min(s_brks)),
                             v_ref_max=max(float(svals.max()), max(s_brks)))

    if leg_pos == "bottom" and has_strip:
        # Bottom layout for enrichment_dot_3800
        ax_leg = fig.add_axes([0.15, 0.01, 0.82, 0.17])
        ax_leg.axis("off")
        ax_leg.text(0.02, 0.80, p.get("size_title", "Per cent expressed"), ha="left", va="center", fontsize=ls * 1.08)
        x_cursor = 0.25
        for b, dm in zip(s_brks, s_diams):
            ax_leg.scatter([x_cursor], [0.80], s=dm ** 2, c="#111111", edgecolors="none", transform=ax_leg.transAxes, clip_on=False)
            ax_leg.text(x_cursor + 0.018, 0.80, f"{b:g}", ha="left", va="center", fontsize=ls * 1.05, transform=ax_leg.transAxes)
            x_cursor += 0.072
        ax_leg.text(0.60, 0.80, p.get("cbar_title", "Average expression"), ha="left", va="center", fontsize=ls * 1.08)
        cax = fig.add_axes([0.82, 0.125, 0.12, 0.022])
        cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
        if p.get("cbar_ticks"):
            cb.set_ticks(p["cbar_ticks"])
        cb.ax.tick_params(labelsize=ls, length=2, width=0.5)
        cb.outline.set_visible(False)

        # ZFIN GO term 3-column legend at bottom
        rs = p["right_strip"]
        pal = rs.get("palette", {})
        ord_cats = rs.get("legend_order") or list(pal.keys())
        ax_leg.text(0.08, 0.26, rs.get("title", "ZFIN GO term"), ha="left", va="center", fontsize=ls * 1.05)
        for idx_c, cat_name in enumerate(ord_cats):
            col_i = idx_c // 3
            row_i = idx_c % 3
            bx = 0.22 + col_i * 0.27
            by = 0.42 - row_i * 0.20
            ax_leg.add_patch(mpatches.Rectangle((bx, by - 0.06), 0.018, 0.13, facecolor=pal.get(cat_name, "#888888"),
                                                edgecolor="none", transform=ax_leg.transAxes, clip_on=False))
            ax_leg.text(bx + 0.024, by, cat_name, ha="left", va="center", fontsize=ls * 0.98, transform=ax_leg.transAxes)
    elif leg_pos != "none":
        # Right-side colorbar & size legend
        pos = ax.get_position()
        rx = pos.x1 + 0.028
        # Order: if enrichment_dot_96217 or 92510, size legend is on top and colorbar below, or vice versa
        size_on_top = p.get("cbar_title") in ("Scaled mean expression", "Average expression")
        if size_on_top:
            y_sz = pos.y1 - 0.04
            ax.figure.text(rx, y_sz, markup_to_mpl(p.get("size_title", "Count")), ha="left", va="top", fontsize=ls * 1.02)
            for k, (b, dm) in enumerate(zip(s_brks, s_diams)):
                yk = y_sz - 0.070 - k * 0.062
                ax_pt = fig.add_axes([rx + 0.01, yk - 0.015, 0.025, 0.03])
                ax_pt.set_xlim(0, 1)
                ax_pt.set_ylim(0, 1)
                ax_pt.axis("off")
                fc = "none" if p.get("size_legend_open") else "#111111"
                ax_pt.scatter([0.5], [0.5], s=dm ** 2, facecolors=fc, edgecolors="#111111", linewidths=0.9, clip_on=False)
                fmt_b = f"{b:.2f}" if isinstance(b, float) and b < 1 and b > 0 else f"{b:g}"
                fig.text(rx + 0.045, yk, fmt_b, ha="left", va="center", fontsize=ls)
            cbar_top = y_sz - 0.08 - len(s_brks) * 0.062 - 0.04
            fig.text(rx, cbar_top + 0.02, markup_to_mpl(p.get("cbar_title", "")), ha="left", va="bottom", fontsize=ls * 1.02)
            cax = fig.add_axes([rx + 0.005, max(0.10, cbar_top - 0.22), 0.026, 0.20])
        else:
            fig.text(rx, pos.y1, markup_to_mpl(p.get("cbar_title", "")), ha="left", va="top", fontsize=ls * 1.05)
            cax = fig.add_axes([rx + 0.005, pos.y1 - 0.22, 0.024, 0.17])
            y_sz = pos.y1 - 0.27
            fig.text(rx, y_sz, markup_to_mpl(p.get("size_title", "Count")), ha="left", va="top", fontsize=ls * 1.05)
            for k, (b, dm) in enumerate(zip(s_brks, s_diams)):
                yk = y_sz - 0.060 - k * 0.058
                ax_pt = fig.add_axes([rx + 0.008, yk - 0.015, 0.024, 0.03])
                ax_pt.set_xlim(0, 1)
                ax_pt.set_ylim(0, 1)
                ax_pt.axis("off")
                fc = "none" if p.get("size_legend_open") else "#111111"
                ax_pt.scatter([0.5], [0.5], s=dm ** 2, facecolors=fc, edgecolors="#111111", linewidths=1.0, clip_on=False)
                fmt_b = f"{b:.3f}" if isinstance(b, float) and b < 0.05 and b > 0 else f"{b:g}"
                fig.text(rx + 0.038, yk, fmt_b, ha="left", va="center", fontsize=ls)

        cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax)
        if p.get("cbar_ticks"):
            cb.set_ticks(p["cbar_ticks"])
        if p.get("color_invert"):
            cb.ax.invert_yaxis()
        cb.ax.tick_params(labelsize=ls * 0.95, length=2, width=0.5)
        cb.outline.set_visible(False)

    return fig, terms[:15]


def _render_category_shape_matrix(records: list[dict], p: dict, ctx: dict, counts: dict):
    """Render GO category shape + cell_type color dot matrix (enrichment_dot_52553)."""
    terms = list(dict.fromkeys(r["term"] for r in records))
    clusters = p.get("cluster_order") or list(dict.fromkeys(r["cluster"] for r in records if r["cluster"]))
    t_idx = {t: i for i, t in enumerate(terms)}
    c_idx = {c: i for i, c in enumerate(clusters)}

    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.55, 0.08, 0.16, 0.81])
    _style_box_or_classic(ax, p)

    n_t, n_c = len(terms), len(clusters)
    ax.set_xlim(-0.55, n_c - 0.45)
    ax.set_ylim(n_t - 0.4, -0.6)
    ax.set_xticks(range(n_c))
    if p.get("hide_x_ticks", True):
        ax.set_xticklabels([])
        ax.tick_params(axis="x", length=0)
    else:
        ax.set_xticklabels(clusters, rotation=45, ha="right", fontsize=float(p.get("tick_size", 8.5)))

    ts = float(p.get("tick_size", 9.0))
    ax.set_yticks(range(n_t))
    ax.set_yticklabels([markup_to_mpl(t) for t in terms], fontsize=ts)
    ax.tick_params(axis="y", length=3.0, width=0.7)

    if p.get("title"):
        ax.set_title(markup_to_mpl(fill(p["title"], ctx)), fontsize=float(p.get("title_size", 10.5)), pad=6)

    c_cols = p.get("cluster_colors") or {}
    palette = ["#426859", "#F5D156", "#47ACC8", "#F2A8B9", "#E68660", "#7E4794"]
    for i, c in enumerate(clusters):
        c_cols.setdefault(c, palette[i % len(palette)])

    smap = p.get("shape_map") or {"Biological process": "circle", "Cellular component": "triangle", "Molecular function": "square"}
    mpl_marker = {"circle": "o", "triangle": "^", "square": "s", "diamond": "D"}

    fdrs = np.array([r["color_val"] for r in records], dtype=float)
    diams = _map_diameters(fdrs, p)

    for r, dm in zip(records, diams):
        if r["cluster"] not in c_idx or r["term"] not in t_idx:
            continue
        sh_key = smap.get(r["category"], "circle")
        mk = mpl_marker.get(sh_key, "o")
        scale = 1.15 if mk == "^" else (0.95 if mk == "s" else 1.0)
        ax.scatter([c_idx[r["cluster"]]], [t_idx[r["term"]]], s=(dm * scale) ** 2, marker=mk,
                   c=c_cols.get(r["cluster"], "#426859"), edgecolors="none", zorder=4)

    # Stacked right legends: GO category -> FDR -> Cell type
    ls = float(p.get("legend_size", 8.2))
    ax_leg = fig.add_axes([0.74, 0.06, 0.25, 0.86])
    ax_leg.axis("off")

    y = 0.96
    ax_leg.text(0.0, y, p.get("shape_title", "GO category"), fontsize=ls * 1.12, va="top", ha="left")
    y -= 0.08
    for label_sh, mk_code in (("Biological process", "o"), ("Cellular component", "^"), ("Molecular function", "s")):
        ax_leg.scatter([0.07], [y], s=(ls * 1.12) ** 2, marker=mk_code, c="#000000", transform=ax_leg.transAxes, clip_on=False)
        ax_leg.text(0.18, y, label_sh, fontsize=ls * 0.96, va="center", ha="left", transform=ax_leg.transAxes)
        y -= 0.072

    y -= 0.045
    ax_leg.text(0.0, y, p.get("size_title", "FDR"), fontsize=ls * 1.12, va="top", ha="left", transform=ax_leg.transAxes)
    y -= 0.085
    brks = p.get("size_breaks") or [0.005, 0.010, 0.015]
    b_diams = _map_diameters(np.array(brks, dtype=float), p, v_ref_min=min(brks), v_ref_max=max(brks))
    for b, dm in zip(brks, b_diams):
        ax_leg.scatter([0.07], [y], s=(dm * 0.85) ** 2, c="#000000", transform=ax_leg.transAxes, clip_on=False)
        ax_leg.text(0.18, y, f"{b:.3f}", fontsize=ls * 0.96, va="center", ha="left", transform=ax_leg.transAxes)
        y -= 0.072

    y -= 0.045
    ax_leg.text(0.0, y, p.get("cluster_legend_title", "Cell type"), fontsize=ls * 1.12, va="top", ha="left", transform=ax_leg.transAxes)
    y -= 0.08
    for c in clusters:
        ax_leg.scatter([0.07], [y], s=(ls * 1.12) ** 2, marker="o", c=c_cols[c], transform=ax_leg.transAxes, clip_on=False)
        ax_leg.text(0.18, y, c, fontsize=ls * 0.96, va="center", ha="left", transform=ax_leg.transAxes)
        y -= 0.072

    return fig, terms


def _render_multi_module(records: list[dict], p: dict, ctx: dict, counts: dict):
    """Render two-column longitudinal GSEA pathway modules with vertical brackets (enrichment_dot_102883)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    clusters = list(dict.fromkeys(r["cluster"] for r in records if r["cluster"]))
    c_idx = {c: i for i, c in enumerate(clusters)}

    left_recs = [r for r in records if r.get("panel_col") != "right"]
    right_recs = [r for r in records if r.get("panel_col") == "right"]
    if not right_recs:
        # Automatically split modules across left/right if panel_col wasn't provided
        all_mods = list(dict.fromkeys(r["category"] or "Pathways" for r in records))
        half = max(1, (len(all_mods) + 1) // 2)
        left_set = set(all_mods[:half])
        left_recs = [r for r in records if (r["category"] or "Pathways") in left_set]
        right_recs = [r for r in records if (r["category"] or "Pathways") not in left_set]

    vmin = float(p.get("vmin", -3.0))
    vmax = float(p.get("vmax", 3.0))
    cmap = _build_cmap(p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    all_sizes = np.array([r["size_val"] for r in records], dtype=float)
    s_min, s_max = float(all_sizes.min()), float(all_sizes.max())

    def draw_column(col_recs: list[dict], x_left: float, y_bottom: float, height_avail: float):
        if not col_recs:
            return
        mods = list(dict.fromkeys(r["category"] or "Pathways" for r in col_recs))
        # Build row positions with module gaps
        y_pos = {}
        mod_spans = []
        cur_y = 0.0
        for m_i, mod in enumerate(mods):
            m_terms = list(dict.fromkeys(r["term"] for r in col_recs if (r["category"] or "Pathways") == mod))
            start_y = cur_y
            for t in m_terms:
                y_pos[(mod, t)] = cur_y
                cur_y += 1.0
            end_y = cur_y - 1.0
            mod_spans.append((mod, start_y, end_y, m_terms))
            cur_y += 1.35  # gap between modules

        total_units = max(cur_y - 1.35, 1.0)
        ax = fig.add_axes([x_left, y_bottom, 0.11, height_avail])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_xlim(-0.6, len(clusters) - 0.4)
        ax.set_ylim(total_units + 0.5, -0.7)
        ax.set_xticks(range(len(clusters)))
        ax.xaxis.tick_top()
        ts = float(p.get("tick_size", 5.8))
        lbls = ax.set_xticklabels(clusters, fontsize=ts * 1.35, fontweight="bold")
        for lbl in lbls:
            if len(lbl.get_text()) > 3:
                lbl.set_rotation(45)
                lbl.set_ha("left")
        ax.tick_params(axis="x", length=0, pad=2)
        ax.set_yticks([])

        xs = np.array([c_idx[r["cluster"]] for r in col_recs], dtype=float)
        ys = np.array([y_pos[(r["category"] or "Pathways", r["term"])] for r in col_recs], dtype=float)
        cs = np.array([r["color_val"] for r in col_recs], dtype=float)
        sz = np.array([r["size_val"] for r in col_recs], dtype=float)
        diams = _map_diameters(sz, p, v_ref_min=s_min, v_ref_max=s_max)
        ax.scatter(xs, ys, s=diams ** 2, c=cmap(norm(cs)), edgecolors=p.get("point_edge_color", "#333333"),
                   linewidths=float(p.get("point_edge_width", 0.45)), zorder=3)

        for mod, sy, ey, m_terms in mod_spans:
            for idx_t, t in enumerate(m_terms):
                yy = sy + idx_t
                ax.text(-0.65, yy, t, ha="right", va="center", fontsize=ts, color="#111111", clip_on=False)
            bx = len(clusters) - 0.18
            ax.plot([bx, bx], [sy - 0.25, ey + 0.25], color="#111111", lw=1.4, clip_on=False)
            ax.text(bx + 0.35, (sy + ey) / 2.0, mod, rotation=90, ha="left", va="center",
                    fontsize=ts * 1.4, color="#111111", linespacing=0.92, clip_on=False)

    draw_column(left_recs, x_left=0.33, y_bottom=0.04, height_avail=0.89)
    draw_column(right_recs, x_left=0.81, y_bottom=0.14, height_avail=0.79)

    # Bottom-right legend (Pathways normalized score colorbar + 4 open circles)
    ls = float(p.get("legend_size", 7.2))
    fig.text(0.81, 0.082, p.get("cbar_title", "Pathways normalized score"), ha="center", va="bottom", fontsize=ls * 1.15)
    cax = fig.add_axes([0.67, 0.052, 0.16, 0.020])
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
    cb.set_ticks(p.get("cbar_ticks") or [-3, 0, 3])
    cb.set_ticklabels(["-3", "0", "+3"])
    cb.ax.tick_params(labelsize=ls, length=2, width=0.5)
    cb.outline.set_visible(False)

    ax_sz = fig.add_axes([0.84, 0.042, 0.12, 0.038])
    ax_sz.axis("off")
    brks = p.get("size_breaks") or [20, 45, 65, 85]
    b_diams = _map_diameters(np.array(brks, dtype=float), p, v_ref_min=s_min, v_ref_max=s_max)
    for k, dm in enumerate(b_diams):
        ax_sz.scatter([0.10 + k * 0.26], [0.5], s=dm ** 2, facecolors="none", edgecolors="#111111",
                      linewidths=0.9, transform=ax_sz.transAxes, clip_on=False)

    terms = list(dict.fromkeys(r["term"] for r in records))
    return fig, terms[:15]


def _render_paired_clinical(records: list[dict], p: dict, ctx: dict, counts: dict):
    """Render clinical-pathological immune cell enrichment matrix with paired row legend (enrichment_dot_62683)."""
    terms = list(dict.fromkeys(r["term"] for r in records))
    clusters = list(dict.fromkeys(r["cluster"] for r in records if r["cluster"]))
    t_idx = {t: i for i, t in enumerate(terms)}
    c_idx = {c: i for i, c in enumerate(clusters)}

    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.04, 0.19, 0.60, 0.77])
    _style_box_or_classic(ax, p)

    n_t, n_c = len(terms), len(clusters)
    ax.set_xlim(-0.6, n_c - 0.4)
    ax.set_ylim(n_t - 0.4, -0.6)

    paired_rows = p.get("paired_rows") or []
    cat_color = {}
    for g1, col1, g2, col2 in paired_rows:
        cat_color[g1] = col1
        cat_color[g2] = col2

    xs = np.array([c_idx[r["cluster"]] for r in records], dtype=float)
    ys = np.array([t_idx[r["term"]] for r in records], dtype=float)
    svals = np.array([r["size_val"] for r in records], dtype=float)
    diams = _map_diameters(svals, p, v_ref_min=4.0, v_ref_max=96.0)
    cols = [cat_color.get(r["category"], "#333333") for r in records]

    ax.scatter(xs, ys, s=diams ** 2, c=cols, edgecolors=p.get("point_edge_color", "#111111"),
               linewidths=float(p.get("point_edge_width", 0.6)), zorder=3)

    # Dashed callout boxes
    ts = float(p.get("tick_size", 7.4))
    for cb in p.get("callout_boxes", []):
        x0, x1, y0, y1 = float(cb["xmin"]), float(cb["xmax"]), float(cb["ymin"]), float(cb["ymax"])
        ax.add_patch(mpatches.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor="#111111",
                                        linewidth=0.85, linestyle=(0, (3, 2.5)), zorder=5))
        ax.text(x0 - 0.12, y0 + 0.05, str(cb["label"]), ha="right", va="bottom", fontsize=ts * 1.05, zorder=6)

    ax.set_xticks(range(n_c))
    ax.set_xticklabels([markup_to_mpl(c) for c in clusters], rotation=90, ha="center", va="top", fontsize=ts)
    ax.set_yticks([])
    ax.tick_params(axis="x", length=2.5, width=0.7)

    # Right two-column paired group legend + bottom P-value size legend
    ls = float(p.get("legend_size", 7.5))
    ax_leg = fig.add_axes([0.65, 0.04, 0.34, 0.92])
    ax_leg.axis("off")

    for ri, (g1, col1, g2, col2) in enumerate(paired_rows):
        yy = 0.965 - ri * (0.76 / max(1, len(paired_rows) - 1))
        ax_leg.scatter([0.04], [yy], s=(ls * 1.15) ** 2, c=col1, edgecolors="#111111", linewidths=0.6, transform=ax_leg.transAxes, clip_on=False)
        ax_leg.text(0.085, yy, markup_to_mpl(g1), ha="left", va="center", fontsize=ls * 0.92, transform=ax_leg.transAxes)
        ax_leg.scatter([0.55], [yy], s=(ls * 1.15) ** 2, c=col2, edgecolors="#111111", linewidths=0.6, transform=ax_leg.transAxes, clip_on=False)
        ax_leg.text(0.595, yy, markup_to_mpl(g2), ha="left", va="center", fontsize=ls * 0.92, transform=ax_leg.transAxes)

    s_brks = p.get("size_breaks") or [90, 55, 28]
    s_lbls = p.get("size_labels") or ["*P* ≤ 0.001", "*P* = 0.01", "*P* = 0.05"]
    b_diams = _map_diameters(np.array(s_brks, dtype=float), p, v_ref_min=4.0, v_ref_max=96.0)
    for k, (dm, lb) in enumerate(zip(b_diams, s_lbls)):
        yy = 0.135 - k * 0.052
        ax_leg.scatter([0.05], [yy], s=dm ** 2, c="#050505", edgecolors="#111111", linewidths=0.6, transform=ax_leg.transAxes, clip_on=False)
        ax_leg.text(0.14, yy, markup_to_mpl(lb), ha="left", va="center", fontsize=ls * 0.95, transform=ax_leg.transAxes)

    return fig, terms[:15]


def _render_banded_matrix(records: list[dict], p: dict, ctx: dict, counts: dict):
    """Render SBS mutational signature dot matrix with coloured column bands (enrichment_dot_93567)."""
    terms = list(dict.fromkeys(r["term"] for r in records))
    bands = p.get("column_bands") or []
    clusters = [b["cluster"] for b in bands] if bands else list(dict.fromkeys(r["cluster"] for r in records if r["cluster"]))
    t_idx = {t: i for i, t in enumerate(terms)}
    c_idx = {c: i for i, c in enumerate(clusters)}

    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.34, 0.03, 0.62, 0.89])
    _style_box_or_classic(ax, p)

    n_t, n_c = len(terms), len(clusters)
    ax.set_xlim(-0.5, n_c - 0.5)
    ax.set_ylim(n_t - 0.5, -0.5)

    # Column pastel background bands + top solid header blocks
    for ci, b in enumerate(bands):
        ax.add_patch(mpatches.Rectangle((ci - 0.5, -0.5), 1.0, n_t, facecolor=b.get("bg", "#F5F5F5"), edgecolor="none", zorder=0))
        ax.add_patch(mpatches.Rectangle((ci - 0.48, -1.25), 0.96, 0.52, facecolor=b.get("header", "#CCCCCC"),
                                        edgecolor="none", clip_on=False, zorder=4))
        ax.text(ci, -1.45, b["cluster"], ha="center", va="bottom", fontsize=float(p.get("tick_size", 7.6)) * 1.08,
                fontweight="bold", color="#111111", clip_on=False)

    # Row separator lines
    for ri in range(n_t + 1):
        ax.axhline(ri - 0.5, color="#777777", linewidth=0.5, zorder=1)
    for ci in range(n_c + 1):
        ax.axvline(ci - 0.5, color="#777777", linewidth=0.4, zorder=1)

    cat_cols = p.get("category_colors") or {"lagging_strong": "#9B1D20", "lagging_mod": "#D25858", "leading": "#F0901A"}
    xs = np.array([c_idx[r["cluster"]] for r in records if r["cluster"] in c_idx and r["term"] in t_idx], dtype=float)
    ys = np.array([t_idx[r["term"]] for r in records if r["cluster"] in c_idx and r["term"] in t_idx], dtype=float)
    sz = np.array([r["size_val"] for r in records if r["cluster"] in c_idx and r["term"] in t_idx], dtype=float)
    cols = [cat_cols.get(r["category"], "#9B1D20") for r in records if r["cluster"] in c_idx and r["term"] in t_idx]
    diams = _map_diameters(sz, p, v_ref_min=2.0, v_ref_max=95.0)
    ax.scatter(xs, ys, s=diams ** 2, c=cols, edgecolors="none", zorder=3)

    ax.set_xticks([])
    ax.set_yticks(range(n_t))
    ax.set_yticklabels(terms, fontsize=float(p.get("tick_size", 7.6)), color="#222222")
    ax.tick_params(axis="y", length=0, pad=3)

    return fig, terms[:15]


def _render_continuous_x(records: list[dict], p: dict, ctx: dict, counts: dict):
    """Render continuous X-axis enrichment dot/lollipop plot (enrichment_dot_103241 & single-group enrichGO/KEGG/GSEA)."""
    terms = list(dict.fromkeys(r["term"] for r in records))
    max_t = int(p.get("top_n_terms", 30))
    if max_t > 0 and len(terms) > max_t:
        terms = terms[:max_t]
        records = [r for r in records if r["term"] in set(terms)]
    t_idx = {t: i for i, t in enumerate(terms)}
    n_t = len(terms)

    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.27, 0.16, 0.45, 0.71])
    _style_box_or_classic(ax, p)

    xs = np.array([r["x_num"] for r in records], dtype=float)
    ys = np.array([t_idx[r["term"]] for r in records], dtype=float)
    svals = np.array([r["size_val"] for r in records], dtype=float)

    if p.get("xlim"):
        xlim = (float(p["xlim"][0]), float(p["xlim"][1]))
    else:
        span = max(float(xs.max() - xs.min()), 0.05)
        xlim = (float(xs.min()) - 0.12 * span, float(xs.max()) + 0.15 * span)
    ax.set_xlim(xlim)
    ax.set_ylim(n_t - 0.35, -0.65)

    if p.get("row_lines", True):
        for ri in range(n_t):
            ax.axhline(ri, color="#444444", linewidth=0.65, zorder=1)
    if p.get("show_lollipop_stems"):
        base_x = 0.0 if xlim[0] <= 0 <= xlim[1] else xlim[0]
        for x_i, y_i in zip(xs, ys):
            ax.plot([base_x, x_i], [y_i, y_i], color="#666666", linewidth=0.9, zorder=2)
    if p.get("vline_at_zero") or (xlim[0] < 0 < xlim[1]):
        ax.axvline(0.0, color="#111111", linewidth=0.95, linestyle=(0, (3.5, 3)), zorder=2)

    sh = p.get("split_headers") or {}
    ts = float(p.get("tick_size", 9.5))
    if sh.get("left"):
        ax.text(xlim[0] * 0.5, -0.82, sh["left"], ha="center", va="bottom", fontsize=ts * 1.05, color="#111111", clip_on=False)
    if sh.get("right"):
        ax.text(xlim[1] * 0.5, -0.82, sh["right"], ha="center", va="bottom", fontsize=ts * 1.05, color="#111111", clip_on=False)

    brks = p.get("size_breaks") or [round(float(np.percentile(svals, q)), 1) for q in (15, 50, 80, 95)]
    v_lo = min(float(svals.min()), float(min(brks)))
    v_hi = max(float(svals.max()), float(max(brks)))
    diams = _map_diameters(svals, p, v_ref_min=v_lo, v_ref_max=v_hi)

    cmode = p.get("color_mode", "continuous")
    cat_cols = p.get("category_colors") or {}
    faint_thr = float(p.get("faint_below_size") or 0.0)

    if cmode == "category" and cat_cols:
        for r, x_i, y_i, dm in zip(records, xs, ys, diams):
            col = cat_cols.get(r["category"], "#0000FF")
            is_faint = faint_thr > 0 and r["size_val"] <= faint_thr
            al = float(p.get("ns_alpha", 0.16)) if is_faint else float(p.get("point_alpha", 1.0))
            ec = "#888888" if is_faint else (p.get("point_edge_color") or "#000000")
            ew = 0.5 if is_faint else float(p.get("point_edge_width", 1.1))
            ax.scatter([x_i], [y_i], s=dm ** 2, c=col, alpha=al, edgecolors=ec, linewidths=ew, zorder=3 if is_faint else 4)
    else:
        cvals = np.array([r["color_val"] for r in records], dtype=float)
        vmin = float(p["vmin"]) if p.get("vmin") is not None else float(cvals.min())
        vmax = float(p["vmax"]) if p.get("vmax") is not None else float(cvals.max())
        if vmax <= vmin:
            vmax = vmin + 1.0
        cmap = _build_cmap(p)
        norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
        ax.scatter(xs, ys, s=diams ** 2, c=cmap(norm(cvals)), edgecolors=p.get("point_edge_color") or "#222222",
                   linewidths=float(p.get("point_edge_width", 0.7)), alpha=float(p.get("point_alpha", 1.0)), zorder=4)

    ax.set_yticks(range(n_t))
    ax.set_yticklabels([markup_to_mpl(t) for t in terms], fontsize=ts, color=p.get("y_tick_color", "#4D4D4D"))
    ax.tick_params(axis="y", length=0, pad=2)
    xang = float(p.get("x_tick_angle", 45))
    for lbl in ax.get_xticklabels():
        lbl.set_rotation(xang)
        lbl.set_fontsize(ts * 0.92)
        lbl.set_color(p.get("y_tick_color", "#4D4D4D"))
    ax.tick_params(axis="x", length=0, pad=2)

    ats = float(p.get("axis_title_size", 10.5))
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab") or "Enrichment Ratio", ctx)), fontsize=ats, labelpad=4)
    if p.get("title"):
        fig.text(0.50, 0.94, markup_to_mpl(fill(p["title"], ctx)), ha="center", va="top",
                 fontsize=float(p.get("title_size", 11.5)))

    # Right legends
    ls = float(p.get("legend_size", 9.2))
    ax_leg = fig.add_axes([0.75, 0.14, 0.23, 0.74])
    ax_leg.axis("off")

    y = 0.94
    ax_leg.text(0.05, y, p.get("size_title", "–log10(FDR)"), ha="left", va="top", fontsize=ls * 1.08, transform=ax_leg.transAxes)
    y -= 0.11
    b_diams = _map_diameters(np.array(brks, dtype=float), p, v_ref_min=v_lo, v_ref_max=v_hi)
    for b, dm in zip(brks, b_diams):
        ax_leg.scatter([0.18], [y], s=dm ** 2, facecolors="none", edgecolors="#000000", linewidths=1.0,
                       transform=ax_leg.transAxes, clip_on=False)
        ax_leg.text(0.44, y, f"{b:g}", ha="left", va="center", fontsize=ls * 0.96, transform=ax_leg.transAxes)
        y -= 0.105

    if cmode == "category" and cat_cols:
        y -= 0.06
        ax_leg.text(0.22, y, p.get("category_legend_title", "Type"), ha="left", va="top", fontsize=ls * 1.08, transform=ax_leg.transAxes)
        y -= 0.11
        for cname, ccol in cat_cols.items():
            ax_leg.scatter([0.14], [y], s=(ls * 1.25) ** 2, c=ccol, edgecolors="none", transform=ax_leg.transAxes, clip_on=False)
            ax_leg.text(0.28, y, cname, ha="left", va="center", fontsize=ls * 0.96, transform=ax_leg.transAxes)
            y -= 0.10
    else:
        cvals = np.array([r["color_val"] for r in records], dtype=float)
        vmin = float(p["vmin"]) if p.get("vmin") is not None else float(cvals.min())
        vmax = float(p["vmax"]) if p.get("vmax") is not None else float(cvals.max())
        if vmax <= vmin:
            vmax = vmin + 1.0
        cmap = _build_cmap(p)
        norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
        fig.text(0.76, 0.42, markup_to_mpl(p.get("cbar_title", "*P*_{adj}")), ha="left", va="bottom", fontsize=ls)
        cax = fig.add_axes([0.77, 0.18, 0.028, 0.22])
        cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax)
        cb.ax.tick_params(labelsize=ls * 0.85, length=2, width=0.5)
        cb.outline.set_visible(False)

    return fig, terms


_LAYOUTS = {
    "matrix": _render_matrix,
    "category_shape_matrix": _render_category_shape_matrix,
    "multi_module": _render_multi_module,
    "paired_clinical": _render_paired_clinical,
    "banded_matrix": _render_banded_matrix,
    "continuous_x": _render_continuous_x,
}


# ---------------------------------------------------------------------------
# 5. Public render API
# ---------------------------------------------------------------------------
def render(records: list[dict], template_id: str, params: dict | None = None, fmt: str = "png", dpi: int = 300,
           demo: bool = False) -> tuple[bytes, dict]:
    tid = resolve_template_id(template_id)
    p = resolve_params(tid, params, demo=demo)
    recs = [dict(r) for r in records]
    counts = summarize_records(recs, p)
    ctx = text_context(counts, p)
    _setup_fonts(p)

    layout = p.get("layout", "matrix")
    warnings: list[str] = []
    ok, why = _layout_ok(recs, p)
    if not ok:
        warnings.append(f"{why}；检测到单组连续型横轴数据，已自动退回为单组富集气泡图版式 (continuous_x)。")
        layout = "continuous_x"
        p["layout"] = "continuous_x"
        if p.get("color_mode") == "category" and not any(r.get("category") for r in recs):
            p["color_mode"] = "continuous"

    fig, labelled = _LAYOUTS.get(layout, _render_matrix)(recs, p, ctx, counts)
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, facecolor="white")
    plt.close(fig)
    meta = {
        "template_id": tid,
        "layout": layout,
        "counts": counts,
        "labelled": labelled,
        "warnings": warnings,
        "params": p,
    }
    return buf.getvalue(), meta


def render_enrichment_dot(records: list[dict], template_id: str, params: dict | None = None,
                          out_path: str | Path = "enrichment_dot.pdf", dpi: int = 300, demo: bool = False) -> dict:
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
# 6. Reproducible script export (standalone: engine + spec are embedded)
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
# Reproducible enrichment dot plot — ds-science plot-enrichment-dot (spec {load_spec()["spec_version"]})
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
        meta = render_enrichment_dot(records, TEMPLATE_ID, PARAMS, out_path=f"enrichment_dot_{{TEMPLATE_ID}}.{{ext}}")
    print("counts:", meta["counts"], "->", f"enrichment_dot_{{TEMPLATE_ID}}.pdf/.png/.svg")
'''
    return header + _engine_source() + call


def generate_r_script(template_id: str, params: dict | None, data_path: str, mapping: dict | None = None,
                      design: dict | None = None) -> str:
    tid = resolve_template_id(template_id)
    tpl = get_template(tid)
    mapping = mapping or {}
    up = _user_params(tid, params)
    r_engine = (SKILL_DIR / "R" / "enrichment_dot_engine.R").read_text(encoding="utf-8").split(ENGINE_END_MARKER)[0]

    def rstr(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    spec_json = json.dumps(_embedded_spec(tid), ensure_ascii=False)
    alias_json = json.dumps(load_aliases(), ensure_ascii=False)
    params_json = json.dumps(up, ensure_ascii=False)
    mapping_args = ", ".join(f"{k} = {rstr(v)}" for k, v in mapping.items() if v)
    return f'''#!/usr/bin/env Rscript
# ============================================================================
# Reproducible enrichment dot plot — ds-science plot-enrichment-dot (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
{r_engine}
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
.EDOT_SPEC <- jsonlite::fromJSON({rstr(spec_json)}, simplifyVector = FALSE)
.EDOT_ALIASES <- jsonlite::fromJSON({rstr(alias_json)}, simplifyVector = FALSE)

DATA_PATH   <- {rstr(data_path)}
TEMPLATE_ID <- {rstr(tid)}
DESIGN      <- jsonlite::fromJSON({rstr(json.dumps(design or {}))}, simplifyVector = FALSE)
PARAMS      <- jsonlite::fromJSON({rstr(params_json)}, simplifyVector = FALSE)

dat <- load_enrichment_dot_data(DATA_PATH{", " + mapping_args if mapping_args else ""}, design = if (length(DESIGN)) DESIGN else NULL)
message("mapped columns: ", paste(names(dat$diag$mapped_columns), unlist(dat$diag$mapped_columns), sep = "=", collapse = ", "))
for (w in dat$diag$warnings) message("WARNING: ", w)
res <- plot_enrichment_dot(dat$data, TEMPLATE_ID, PARAMS)
for (ext in c("pdf", "png", "svg")) save_enrichment_dot(res, paste0("enrichment_dot_", TEMPLATE_ID, ".", ext))
message("counts: terms=", res$counts$n_terms, " clusters=", res$counts$n_clusters, " dots=", res$counts$n_dots)
'''


# ==== END OF ENGINE ====
# ---------------------------------------------------------------------------
# 7. Verification and CLI (not embedded in exported scripts)
# ---------------------------------------------------------------------------
def _orig_image_path(tpl: dict) -> Path:
    archive_root = SKILL_DIR.parent.parent
    if tpl.get("original_relpath"):
        p = archive_root / tpl["original_relpath"]
        if p.exists():
            return p
    for cat in ("enrichment_dot", "volcano"):
        p = archive_root / cat / f"plot_{tpl['plot_id']}" / "figure.webp"
        if p.exists():
            return p
    return archive_root / "enrichment_dot" / f"plot_{tpl['plot_id']}" / "figure.webp"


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
    rscript = shutil.which("Rscript") or ("/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None)
    results = []
    for tpl in list_templates():
        tid = tpl["id"]
        if only and tid not in only:
            continue
        records, diag = load_demo(tid)
        py_png = out_dir / f"{tid}_python.png"
        meta = render_enrichment_dot(records, tid, None, out_path=py_png, dpi=220, demo=True)
        render_enrichment_dot(records, tid, None, out_path=out_dir / f"{tid}_python.pdf", demo=True)
        paths, titles = [_orig_image_path(tpl)], [f"Original (Source figure #{tpl['plot_id']})"]
        paths.append(py_png)
        titles.append("Python engine")
        if with_r and rscript:
            r_png = out_dir / f"{tid}_R.png"
            cmd = [rscript, str(SKILL_DIR / "R" / "enrichment_dot_engine.R"), "--input", str(DATASETS_DIR / tpl["demo_dataset"]),
                   "--template", tid, "--out", str(r_png), "--demo", "--dpi", "220"]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and r_png.exists():
                paths.append(r_png)
                titles.append("R engine")
            else:
                print(f"[R FAIL] {tid}\n{proc.stderr[-1500:]}")
        _side_by_side(paths, titles, out_dir / f"{tid}_compare.png")
        print(f"[OK] rank {tpl['rank']:>2} {tid:22s} layout={meta['layout']:21s} counts={meta['counts']} warnings={meta['warnings']}")
        results.append(meta)
    return results


def main():
    ap = argparse.ArgumentParser(description="ds-science enrichment dot engine (spec v2.0.0)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--with-r", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--input")
    ap.add_argument("--template", default="enrichment_dot_61257")
    ap.add_argument("--out", "--output", dest="out", default="enrichment_dot.pdf")
    ap.add_argument("--col-term")
    ap.add_argument("--col-x")
    ap.add_argument("--col-color")
    ap.add_argument("--col-size")
    ap.add_argument("--col-category")
    ap.add_argument("--col-cluster")
    ap.add_argument("--params", help="JSON string or path with parameter overrides")
    ap.add_argument("--demo", action="store_true", help="apply the template's demo overrides")
    ap.add_argument("--gene-list-size", type=int)
    ap.add_argument("--n1", type=int)
    ap.add_argument("--n2", type=int)
    ap.add_argument("--export-py")
    ap.add_argument("--export-r")
    a = ap.parse_args()
    if a.list:
        for t in list_templates():
            print(f"{t['rank']:>2}  {t['id']:22s} likes={t['likes']:<2} views={t['views']:<4} {t['journal']} {t['year']} — {t['name']}")
        return
    if a.verify_all:
        verify_all(with_r=a.with_r, only=a.only)
        return
    if not a.input:
        ap.error("--input is required (or use --list / --verify-all)")
    params = None
    if a.params:
        params = json.loads(Path(a.params).read_text() if Path(a.params).exists() else a.params)
    design = {}
    if a.gene_list_size is not None:
        design["gene_list_size"] = a.gene_list_size
    if a.n1 and a.n2:
        design["n_group1"] = a.n1
        design["n_group2"] = a.n2
    try:
        records, diag = load_and_validate_data(
            a.input, a.col_term, a.col_x, a.col_color, a.col_size, a.col_category, a.col_cluster, design or None
        )
    except DataContractError as e:
        print("DataContractError:", e, file=sys.stderr)
        sys.exit(2)
    print("mapped:", diag["mapped_columns"], "rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    meta = render_enrichment_dot(records, a.template, params, out_path=a.out, demo=a.demo)
    if a.export_py:
        Path(a.export_py).write_text(generate_python_script(a.template, params, a.input, {}, design or None), encoding="utf-8")
    if a.export_r:
        Path(a.export_r).write_text(generate_r_script(a.template, params, a.input, {}, design or None), encoding="utf-8")
    for w in meta["warnings"]:
        print("WARNING:", w)
    print("wrote", a.out, meta["counts"])


if __name__ == "__main__":
    main()
