#!/usr/bin/env python3
"""
ds-science publication enrichment bar engine (Python / matplotlib) — spec v2.0.0
================================================================================

Single source of truth:  ../spec/templates.json  and  ../spec/column_aliases.json
(the R engine ../R/enrichment_bar_engine.R reads the same two files, so both renderers
draw the same template from the same parameters).

Public API
----------
load_and_validate_data(source, col_term=None, col_x=None, col_p=None, x_kind=None, design=None)
    -> (records, diagnostics)          raises DataContractError on anything ambiguous
list_templates() / get_template(id) / resolve_params(id, params, demo=False)
render(records, template_id, params=None, fmt="png", dpi=300, demo=False) -> (bytes, meta)
render_enrichment_bar(records, template_id, params=None, out_path=..., dpi=300, demo=False) -> meta
generate_python_script(...) / generate_r_script(...)   standalone, reproducible scripts

CLI:  python enrichment_bar_engine.py --list
      python enrichment_bar_engine.py --input enrich.tsv --template enrichment_bar_105687 --out fig.pdf
      python enrichment_bar_engine.py --verify-all [--with-r]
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
    """Raised when an input table cannot be mapped to the enrichment_bar DataContract unambiguously."""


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
        if v is None or (isinstance(v, str) and v == "" and k not in ("title", "subtitle", "xlab", "ylab", "footnote", "legend_title")):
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


def _is_number(s: str) -> bool:
    try:
        v = float(s)
        return not math.isnan(v)
    except (TypeError, ValueError):
        return False


def map_columns(
    headers: list[str],
    body: list[list[str]] | None = None,
    col_term: str | None = None,
    col_x: str | None = None,
    col_p: str | None = None,
    x_kind: str | None = None,
) -> dict:
    al = load_aliases()
    for name, col in (("col_term", col_term), ("col_x", col_x), ("col_p", col_p)):
        if col and col not in headers:
            raise DataContractError(f"{name}={col!r} 不在表头中。可用列：{headers}")
    used: set[str] = set()
    info: dict = {"warnings": []}

    # 1. term (required)
    if col_term:
        ct = col_term
    else:
        ct = _match_exact(headers, al["term"], used)
    if ct is None:
        raise DataContractError(
            "找不到富集通路/条目名称列 (term)。支持的列名示例：Description (clusterProfiler/Metascape) / "
            "Term (Enrichr/DAVID) / pathway (fgsea/PROGENy) / Ingenuity Canonical Pathways (IPA) / ID / GO_term / geneset / name。"
            f"当前表头：{headers}。请在 col_term 中手动指定。"
        )
    used.add(ct)

    # 2. p_val (optional if x_val is present, or used to derive -log10(P) when x_val is absent)
    p_kind = None
    cp = col_p
    if cp:
        n = _norm(cp)
        p_kind = "neglog10" if "log" in n else "p_adj"
    else:
        for aliases, k in ((al["p_adjusted"], "p_adj"), (al["neg_log10_p"], "neglog10"), (al["p_raw"], "p_raw")):
            cp = _match_exact(headers, aliases, used)
            if cp is not None:
                p_kind = k
                break

    # 3. x_val (required; falls back to p_val with automatic -log10(P) conversion if only p_val is provided)
    if col_x:
        cx = col_x
    else:
        cx = _match_exact(headers, al["x_val"], used)
        if cx is None and cp is not None:
            cx = cp

    if cx is None:
        raise DataContractError(
            "找不到富集分数/效应量（横轴）列 (x_val 或 p_val)。支持的列名示例：neg_log10_p / -log10(padj) / "
            "NES (fgsea) / FoldEnrichment (DAVID) / RichFactor / Count / Combined.Score (Enrichr) / zscore (IPA/PROGENy) / "
            f"p.adjust / padj / FDR / pvalue。当前表头：{headers}。请在 col_x 中手动指定。"
        )

    neg_norm = {_norm(a) for a in al["neg_log10_p"]}
    padj_norm = {_norm(a) for a in al["p_adjusted"]}
    praw_norm = {_norm(a) for a in al["p_raw"]}
    cx_norm = _norm(cx)

    if x_kind:
        xk = x_kind
    elif cx_norm in neg_norm:
        xk = "neglog10"
    elif cx_norm in padj_norm or cx_norm in praw_norm or (cx == cp and p_kind in ("p_adj", "p_raw")):
        xk = "p_to_neglog10"
        if cx_norm in praw_norm and p_kind is None:
            p_kind = "p_raw"
            cp = cx
        elif cx_norm in padj_norm and p_kind is None:
            p_kind = "p_adj"
            cp = cx
    elif cx_norm in ("count", "genecount"):
        xk = "count"
    else:
        xk = "score"

    if cp is None and xk == "neglog10":
        cp = cx
        p_kind = "neglog10"

    # Optional columns
    optional: dict[str, str] = {}
    excl_opt = {ct, cx} | ({cp} if cp else set())
    c_cnt = _match_exact(headers, al["optional"]["count"], {ct} | ({cp} if cp else set()))
    if c_cnt is not None:
        optional["count"] = c_cnt
    c_grp = _match_exact(headers, al["optional"]["group"], excl_opt)
    if c_grp is not None:
        optional["group"] = c_grp
    c_cat = _match_exact(headers, al["optional"]["category"], excl_opt | ({c_grp} if c_grp else set()))
    if c_cat is not None:
        optional["category"] = c_cat
    c_gen = _match_exact(headers, al["optional"]["genes"], excl_opt)
    if c_gen is not None:
        optional["genes"] = c_gen
    c_lab = _match_exact(headers, al["optional"]["label"], excl_opt)
    if c_lab is not None:
        optional["label"] = c_lab

    info.update({
        "term": ct,
        "x_val": cx,
        "p_val": cp,
        "x_kind": xk,
        "p_kind": p_kind or ("neglog10" if xk == "neglog10" else "none"),
        "optional": optional,
    })
    return info


def design_guardrail(design: dict | None = None, n_terms: int | None = None, p_kind: str | None = None) -> dict:
    """Enrichment bar guardrails: warn on raw unadjusted P-values, <3 terms, or 1v1 upstream design."""
    d = design or {}
    msgs: list[str] = []
    level = "ok"

    # 1. Check raw unadjusted P-values
    raw_p = (p_kind == "p_raw") or bool(d.get("raw_p")) or (d.get("p_adjusted") is False)
    if raw_p:
        msgs.append(
            "⚠️ 当前使用的是未进行多重检验校正的原始 P 值 (raw P-value, 无 FDR/BH 校正)。"
            "富集分析涉及成百上千条通路检验，发表时强烈建议使用 padj / FDR / qvalue。"
        )
        level = "caution"

    # 2. Check fewer than 3 terms
    nt = n_terms if n_terms is not None else d.get("n_terms")
    if nt is not None:
        try:
            nt_val = int(nt)
            if nt_val < 3:
                msgs.append(
                    f"⚠️ 富集条目数少于 3 条（当前仅 {nt_val} 条），条形图信息量过少，建议放宽显著性阈值或检查上游输入基因集。"
                )
                level = "caution"
        except (TypeError, ValueError):
            pass

    # 3. Optional upstream sample-size check if n_group1 / n_group2 supplied
    if d.get("n_group1") is not None and d.get("n_group2") is not None:
        try:
            n1, n2 = int(d["n_group1"]), int(d["n_group2"])
            if min(n1, n2) < 2:
                msgs.append(
                    f"⛔ 上游差异分析设计为 {n1} vs {n2}（无生物学重复），基于无重复 P 值的富集结果不可靠。"
                )
                level = "block"
            elif min(n1, n2) < 3 and level == "ok":
                msgs.append(f"⚠️ 上游设计为 {n1} vs {n2}（每组仅 2 个重复），统计功效偏低。")
                level = "caution"
        except (TypeError, ValueError):
            pass

    return {"level": level, "messages": msgs}


def load_and_validate_data(
    source,
    col_term: str | None = None,
    col_x: str | None = None,
    col_p: str | None = None,
    x_kind: str | None = None,
    design: dict | None = None,
) -> tuple[list[dict], dict]:
    """Read CSV/TSV text, path or bytes and map it onto the Enrichment Bar DataContract."""
    headers, body = _read_table(source)
    m = map_columns(headers, body, col_term, col_x, col_p, x_kind)
    warnings = list(m.pop("warnings"))
    idx = {h: i for i, h in enumerate(headers)}

    def cell(row, col):
        if col is None or col not in idx:
            return ""
        i = idx[col]
        return row[i].strip() if i < len(row) else ""

    records, dropped = [], 0
    opt = m["optional"]
    for n, row in enumerate(body):
        term_raw = cell(row, m["term"]).replace("\\n", "\n")
        xs = cell(row, m["x_val"])
        if not term_raw or not _is_number(xs):
            dropped += 1
            continue
        xv = float(xs)
        if math.isnan(xv) or math.isinf(xv):
            dropped += 1
            continue
        ps = cell(row, m["p_val"]) if m["p_val"] else ""
        pv = float(ps) if _is_number(ps) else None
        cnt_raw = cell(row, opt.get("count"))
        cnt_val = float(cnt_raw) if _is_number(cnt_raw) else (xv if m["x_kind"] == "count" else None)
        records.append({
            "term": term_raw,
            "x_input": xv,
            "p_input": pv,
            "group": cell(row, opt.get("group")).replace("\\n", "\n"),
            "category": cell(row, opt.get("category")).replace("\\n", "\n"),
            "count": cnt_val,
            "genes": cell(row, opt.get("genes")),
            "label": cell(row, opt.get("label")).replace("\\n", "\n"),
            "x_is_count": m["x_kind"] == "count",
        })

    if not records:
        raise DataContractError(
            f"列 term='{m['term']}', x_val='{m['x_val']}' 中没有任何有效行（共 {len(body)} 行）。请检查列映射。"
        )
    if dropped:
        warnings.append(f"剔除了 {dropped} 行（term 或数值为空 / NA），保留 {len(records)} 行。")

    # Process p_val -> neg_log10_p
    p_kind = m["p_kind"]
    p_inputs = [r["p_input"] for r in records if r["p_input"] is not None]
    if p_inputs:
        parr = np.array(p_inputs, dtype=float)
        if p_kind in ("p_adj", "p_raw"):
            if parr.min() < 0 or parr.max() > 1.0:
                # Already -log10(P) or LogP
                p_kind = "neglog10"
            else:
                pos = parr[parr > 0]
                floor = float(pos.min() * 0.1) if pos.size else 1e-300
                for r in records:
                    if r["p_input"] is not None:
                        pv = max(float(r["p_input"]), floor)
                        r["p_val"] = pv
                        r["neg_log10_p"] = -math.log10(pv)
                    else:
                        r["p_val"] = None
                        r["neg_log10_p"] = None
        if p_kind == "neglog10":
            negate = parr.max() <= 0 and parr.min() < 0
            if negate:
                warnings.append(f"列 '{m['p_val']}' 全为负数（如 Metascape LogP/Log(q-value)），已自动取相反数转为正值 -log10(P)。")
            for r in records:
                if r["p_input"] is not None:
                    val = -float(r["p_input"]) if negate else float(r["p_input"])
                    r["neg_log10_p"] = val
                    r["p_val"] = 10.0 ** (-min(max(val, 0.0), 300.0))
                else:
                    r["neg_log10_p"] = None
                    r["p_val"] = None
    else:
        for r in records:
            r["p_val"] = None
            r["neg_log10_p"] = None

    # Process x_val
    xk = m["x_kind"]
    xarr = np.array([r["x_input"] for r in records], dtype=float)
    if xk == "p_to_neglog10":
        if xarr.min() < 0:
            # Negative logP like Metascape
            for r in records:
                r["x_val"] = -r["x_input"]
                if r["neg_log10_p"] is None:
                    r["neg_log10_p"] = r["x_val"]
        elif xarr.max() <= 1.0:
            pos = xarr[xarr > 0]
            floor = float(pos.min() * 0.1) if pos.size else 1e-300
            for r in records:
                pv = max(r["x_input"], floor)
                r["x_val"] = -math.log10(pv)
                if r["neg_log10_p"] is None:
                    r["neg_log10_p"] = r["x_val"]
                if r["p_val"] is None:
                    r["p_val"] = pv
        else:
            for r in records:
                r["x_val"] = r["x_input"]
                if r["neg_log10_p"] is None:
                    r["neg_log10_p"] = r["x_val"]
    elif xk == "neglog10":
        negate_x = xarr.max() <= 0 and xarr.min() < 0
        for r in records:
            r["x_val"] = -r["x_input"] if negate_x else r["x_input"]
            if r["neg_log10_p"] is None:
                r["neg_log10_p"] = r["x_val"]
    else:
        for r in records:
            r["x_val"] = r["x_input"]
            if r["neg_log10_p"] is None and r["x_val"] >= 0:
                r["neg_log10_p"] = r["x_val"]

    guard = design_guardrail(design, n_terms=len(records), p_kind=m["p_kind"])
    warnings.extend(guard["messages"])

    diag = {
        "n_input_rows": len(body),
        "n_rows": len(records),
        "n_dropped": dropped,
        "mapped_columns": {
            "term": m["term"],
            "x_val": m["x_val"],
            "p_val": m["p_val"],
            "group": opt.get("group"),
            "count": opt.get("count"),
            "genes": opt.get("genes"),
        },
        "x_kind": xk,
        "p_kind": m["p_kind"],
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
# 3. Markup, classification & helpers
# ---------------------------------------------------------------------------
def _effective_x(r: dict, p: dict) -> float:
    metric = p.get("x_metric", "neg_log10_p")
    if metric == "count" and r.get("count") is not None:
        return float(r["count"])
    if metric == "neg_log10_p" and r.get("x_is_count") and r.get("neg_log10_p") is not None:
        return float(r["neg_log10_p"])
    return float(r["x_val"])


def classify(records: list[dict], p: dict) -> dict:
    xc = float(p.get("x_cutoff") or 0.0)
    n_up = n_down = n_ns = 0
    for r in records:
        xv = _effective_x(r, p)
        r["plot_x"] = xv
        if xv < 0:
            if abs(xv) >= xc:
                r["dir"] = "down"
                n_down += 1
            else:
                r["dir"] = "ns"
                n_ns += 1
        else:
            if xv >= xc:
                r["dir"] = "up"
                n_up += 1
            else:
                r["dir"] = "ns"
                n_ns += 1
    return {
        "n_up": n_up,
        "n_down": n_down,
        "n_ns": n_ns,
        "n_total": len(records),
        "n_sig": n_up + n_down,
    }


def text_context(counts: dict, p: dict) -> dict:
    ctx = {k: f"{v:,}" for k, v in counts.items()}
    ctx["x_cutoff"] = f"{float(p.get('x_cutoff') or 0):g}"
    return ctx


def fill(text: str | None, ctx: dict) -> str:
    if not text:
        return ""
    out = str(text)
    for k, v in ctx.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def markup_to_mpl(text: str | None) -> str:
    if not text:
        return ""
    s = str(text)
    s = re.sub(r"\*([^*\n]+)\*", r"$\\mathit{\1}$", s)
    s = re.sub(r"_\{([^}]+)\}", r"$_{\\mathrm{\1}}$", s)
    s = re.sub(r"\^\{([^}]+)\}", r"$^{\\mathrm{\1}}$", s)
    return s


def _setup_fonts(p: dict):
    fam = p.get("font_family", "Arial")
    plt.rcParams["font.sans-serif"] = [fam, "Arial", "Helvetica", "DejaVu Sans"]
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    plt.rcParams["mathtext.fontset"] = "custom"
    plt.rcParams["mathtext.rm"] = fam
    plt.rcParams["mathtext.it"] = f"{fam}:italic"
    plt.rcParams["mathtext.bf"] = f"{fam}:bold"


def _linetype(name: str | None):
    return {
        "dashed": (0, (4, 3)),
        "longdash": (0, (7, 4)),
        "dotted": (0, (1.2, 2.2)),
        "solid": "solid",
    }.get(name or "dashed", (0, (4, 3)))


def _apply_frame(ax, p: dict):
    frame = p.get("frame", "classic")
    fc = p.get("frame_color", "#111111")
    lw = float(p.get("axis_line_width", 0.7))
    if frame == "box":
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_color(fc)
            sp.set_linewidth(lw)
    elif frame == "bottom_only":
        for k, sp in ax.spines.items():
            sp.set_visible(k == "bottom")
            sp.set_color(fc)
            sp.set_linewidth(lw)
    elif frame == "none":
        for sp in ax.spines.values():
            sp.set_visible(False)
    else:  # classic
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_visible(True)
        ax.spines["bottom"].set_visible(True)
        ax.spines["left"].set_color(fc)
        ax.spines["bottom"].set_color(fc)
        ax.spines["left"].set_linewidth(lw)
        ax.spines["bottom"].set_linewidth(lw)

    yt = bool(p.get("y_ticks", True))
    ax.tick_params(
        axis="x",
        labelsize=float(p.get("tick_size", 7.5)),
        colors="#111111",
        width=lw if frame != "none" else 0.0,
        length=3.0 if frame != "none" else 0.0,
    )
    ax.tick_params(
        axis="y",
        labelsize=float(p.get("label_size", 7.5)),
        colors=p.get("label_color", "#111111"),
        width=lw if yt else 0.0,
        length=3.0 if yt else 0.0,
    )


def _layout_ok(records: list[dict], p: dict) -> tuple[bool, str]:
    reqs = p.get("requires") or []
    if "group" in reqs:
        groups = [r["group"] for r in records if r.get("group")]
        if len(set(groups)) < 2:
            return False, "该模板的多分组/分面版式需要 group 列（至少 2 个分组）"
    return True, ""


# ---------------------------------------------------------------------------
# 4. Layout renderers (10 templates)
# ---------------------------------------------------------------------------
def _render_single(records: list[dict], p: dict, ctx: dict, counts: dict):
    """Single-panel horizontal bar plot (#1234 and universal fallback), supporting inline/sub-bar genes & counts."""
    top_n = int(p.get("top_n_terms") or 30)
    recs = records[:top_n]
    n = len(recs)
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    fig.subplots_adjust(left=0.44, right=0.95, top=0.86 if p.get("title") else 0.93, bottom=0.20)

    ys = np.arange(n)[::-1]
    xs = [r["plot_x"] for r in recs]
    bh = float(p.get("bar_height", 0.68))
    xc = float(p.get("x_cutoff") or 0.0)
    colors = []
    for r in recs:
        if r["plot_x"] < 0:
            colors.append(p.get("col_down", "#377EB8"))
        elif xc > 0 and r["plot_x"] < xc:
            colors.append(p.get("col_ns", "#BDBDBD"))
        else:
            colors.append(p.get("col_up", "#1F78B4"))

    ec = p.get("bar_edge_color")
    ew = float(p.get("bar_edge_width") or 0.0)
    ax.barh(ys, xs, height=bh, color=colors, alpha=float(p.get("bar_alpha", 1.0)),
            edgecolor=ec if ec else "none", linewidth=ew, zorder=3)

    if p.get("show_vline") and xc > 0:
        ax.axvline(xc, linestyle=_linetype(p.get("cutoff_linetype")), color=p.get("cutoff_color", "#666666"),
                   linewidth=float(p.get("cutoff_width", 0.7)), zorder=4)
    if p.get("vline_at_zero"):
        ax.axvline(0, color=p.get("frame_color", "#111111"), linewidth=float(p.get("axis_line_width", 0.7)), zorder=4)

    if p.get("inline_label"):
        ax.set_yticks([])
        xmax = max(xs) if xs else 1.0
        for y, r in zip(ys, recs):
            txt = r["label"] or r["term"]
            if p.get("show_genes") and r.get("genes"):
                txt = f"{txt} ({r['genes']})"
            ax.text(xmax * 0.02, y, markup_to_mpl(txt), va="center", ha="left",
                    fontsize=float(p.get("label_size", 7.5)), color=p.get("label_color", "#111111"), zorder=5)
    else:
        ax.set_yticks(ys)
        ax.set_yticklabels([markup_to_mpl(r["label"] or r["term"]) for r in recs],
                           fontsize=float(p.get("label_size", 8.0)),
                           fontweight="bold" if p.get("label_bold") else "normal",
                           fontstyle="italic" if p.get("label_italic") else "normal")
        if p.get("show_genes"):
            xmax = max(xs) if xs else 1.0
            for y, r in zip(ys, recs):
                if r.get("genes"):
                    ax.text(xmax * 0.02, y, r["genes"], va="center", ha="left",
                            fontsize=max(5.5, float(p.get("label_size", 7.5)) - 1.2),
                            color="#FFFFFF" if p.get("col_up", "#000000").lower() in ("#000000", "#111111", "#362f99") else "#111111",
                            zorder=5)

    if p.get("show_counts"):
        xmax = max(xs) if xs else 1.0
        for y, r in zip(ys, recs):
            if r.get("count") is not None:
                ax.text(max(r["plot_x"], 0) + xmax * 0.018, y, f"{int(round(r['count']))}",
                        va="center", ha="left", fontsize=float(p.get("tick_size", 7.5)), fontweight="bold", color="#111111")

    ax.set_ylim(-0.65, n - 0.35)
    if p.get("xlim"):
        ax.set_xlim(float(p["xlim"][0]), float(p["xlim"][1]))
    else:
        xmin = min(0.0, min(xs) * 1.12) if xs else 0.0
        xmax = max(xs) * 1.15 if xs else 1.0
        ax.set_xlim(xmin, xmax)
    if p.get("x_tick_step"):
        lo, hi = ax.get_xlim()
        step = float(p["x_tick_step"])
        start = math.ceil(lo / step) * step
        ax.set_xticks(np.arange(start, hi + 1e-6, step))

    _apply_frame(ax, p)
    xlab = fill(p.get("xlab"), ctx)
    if xlab:
        ax.set_xlabel(markup_to_mpl(xlab), fontsize=float(p.get("axis_title_size", 8.5)),
                      fontweight="bold" if p.get("axis_title_bold") else "normal")
    ylab = fill(p.get("ylab"), ctx)
    if ylab:
        ax.set_ylabel(markup_to_mpl(ylab), fontsize=float(p.get("axis_title_size", 8.5)),
                      fontweight="bold" if p.get("axis_title_bold") else "normal")
    title = fill(p.get("title"), ctx)
    if title:
        ax.set_title(markup_to_mpl(title), fontsize=float(p.get("title_size", 9.5)),
                     fontweight="bold" if p.get("title_bold") else "normal",
                     color=p.get("title_color", "#111111"), pad=8)
    return fig, recs


def _render_cluster_bands(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#01 enrichment_bar_105687: 3-cluster horizontal bars with full-width colored background bands & rotated dose strips."""
    cstyles = p.get("cluster_styles") or []
    seen_groups = []
    for r in records:
        g = r.get("group") or "Cluster 1"
        if g not in seen_groups:
            seen_groups.append(g)
    pal_bar = [p.get("col_up", "#E59A0C"), p.get("col_down", "#5AB4E5"), p.get("col_mid", "#069E73"), "#CC79A7"]
    pal_bg = ["#F9EBD2", "#E1F2FB", "#D8EFE8", "#F6E4F0"]
    style_map = {cs["group"]: cs for cs in cstyles}
    ordered_groups = [cs["group"] for cs in cstyles if cs["group"] in seen_groups] + [g for g in seen_groups if g not in style_map]

    grouped_recs: list[tuple[str, dict, dict]] = []
    for idx_g, g in enumerate(ordered_groups):
        cs = style_map.get(g, {
            "group": g,
            "strip_label": g,
            "bar_color": pal_bar[idx_g % len(pal_bar)],
            "bg_color": pal_bg[idx_g % len(pal_bg)],
            "text_color": pal_bar[idx_g % len(pal_bar)],
        })
        for r in [r for r in records if (r.get("group") or "Cluster 1") == g]:
            grouped_recs.append((g, cs, r))

    n = len(grouped_recs)
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    left_ax = 0.635
    right_ax = 0.975
    top_ax = 0.955
    bot_ax = 0.135
    fig.subplots_adjust(left=left_ax, right=right_ax, top=top_ax, bottom=bot_ax)

    ys = np.arange(n)[::-1]
    bh = float(p.get("bar_height", 0.66))
    xmax = float(p["xlim"][1]) if p.get("xlim") else max([r["plot_x"] for _, _, r in grouped_recs] + [1.0]) * 1.08
    ax.set_xlim(0, xmax)
    ax.set_ylim(-0.5, n - 0.5)

    # Draw full-width background bands spanning from figure x=0.02 to right_ax
    trans_band = mtransforms.blended_transform_factory(fig.transFigure, ax.transData)
    cur_g = None
    band_spans = []
    start_idx = 0
    for i, (g, cs, _) in enumerate(grouped_recs):
        if g != cur_g:
            if cur_g is not None:
                band_spans.append((cur_g, prev_cs, start_idx, i - 1))
            cur_g = g
            prev_cs = cs
            start_idx = i
    if cur_g is not None:
        band_spans.append((cur_g, prev_cs, start_idx, n - 1))

    for g, cs, i0, i1 in band_spans:
        y_top = ys[i0] + 0.5
        y_bot = ys[i1] - 0.5
        rect = mpatches.Rectangle(
            (0.018, y_bot), right_ax - 0.018, y_top - y_bot,
            transform=trans_band, facecolor=cs["bg_color"], edgecolor="white", linewidth=1.2, clip_on=False, zorder=0
        )
        ax.add_patch(rect)
        ymid = 0.5 * (y_top + y_bot)
        ax.text(
            0.056, ymid, markup_to_mpl(cs.get("strip_label", g)),
            transform=trans_band, rotation=90, va="center", ha="center",
            fontsize=float(p.get("axis_title_size", 9.0)), color=cs.get("text_color", cs["bar_color"]),
            linespacing=1.05, clip_on=False, zorder=4
        )

    for y, (_, cs, r) in zip(ys, grouped_recs):
        ax.barh(y, r["plot_x"], height=bh, color=cs["bar_color"], edgecolor="none", zorder=3)
        if p.get("show_genes") and r.get("genes"):
            ax.text(r["plot_x"] + xmax * 0.015, y, r["genes"], va="center", ha="left",
                    fontsize=max(5.5, float(p.get("label_size", 7.5)) - 1.5), color="#333333", zorder=5)

    if p.get("show_vline") and float(p.get("x_cutoff") or 0) > 0:
        ax.axvline(float(p["x_cutoff"]), linestyle=_linetype(p.get("cutoff_linetype")),
                   color=p.get("cutoff_color", "#8E979E"), linewidth=float(p.get("cutoff_width", 0.75)), zorder=4)

    ax.set_yticks(ys)
    ax.set_yticklabels([markup_to_mpl(r["label"] or r["term"]) for _, _, r in grouped_recs],
                       fontsize=float(p.get("label_size", 7.5)), color="#111111")
    ax.patch.set_alpha(0.0)
    if p.get("x_tick_step"):
        step = float(p["x_tick_step"])
        ax.set_xticks(np.arange(0, xmax + 1e-6, step))
    _apply_frame(ax, p)
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab"), ctx)), fontsize=float(p.get("axis_title_size", 9.2)), labelpad=4)
    if p.get("title"):
        ax.set_title(markup_to_mpl(fill(p.get("title"), ctx)), fontsize=float(p.get("title_size", 9.5)),
                     fontweight="bold" if p.get("title_bold") else "normal")
    return fig, [r for _, _, r in grouped_recs]


def _render_gradient_bar(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#02 enrichment_bar_324: Gene-count bars colored by continuous -log10(p value) gradient with inset colorbar."""
    top_n = int(p.get("top_n_terms") or 30)
    recs = records[:top_n]
    n = len(recs)
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    fig.subplots_adjust(left=0.49, right=0.97, top=0.87, bottom=0.18)

    ys = np.arange(n)[::-1]
    xs = [r["plot_x"] for r in recs]
    cvals = [float(r["neg_log10_p"]) if r.get("neg_log10_p") is not None else float(r["x_val"]) for r in recs]
    glim = p.get("gradient_limits") or [min(cvals), max(cvals)]
    vmin, vmax = float(glim[0]), float(glim[1])
    if vmax <= vmin:
        vmax = vmin + 1.0

    cmap = mcolors.LinearSegmentedColormap.from_list(
        "enrichment_grad",
        [p.get("col_down", "#FC8DA1"), p.get("col_mid", "#A982AF"), p.get("col_up", "#0076B6")],
    )
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    bar_cols = [cmap(norm(v)) for v in cvals]

    ax.barh(ys, xs, height=float(p.get("bar_height", 0.78)), color=bar_cols, edgecolor="none", zorder=3)
    ax.set_yticks(ys)
    ax.set_yticklabels([markup_to_mpl(r["label"] or r["term"]) for r in recs],
                       fontsize=float(p.get("label_size", 8.8)), color="#111111")
    ax.set_ylim(-0.6, n - 0.4)
    xmax = float(p["xlim"][1]) if p.get("xlim") else max(xs + [1.0]) * 1.06
    ax.set_xlim(0, xmax)
    if p.get("x_tick_step"):
        step = float(p["x_tick_step"])
        ax.set_xticks(np.arange(0, xmax + 1e-6, step))
    _apply_frame(ax, p)
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab"), ctx)), fontsize=float(p.get("axis_title_size", 9.2)), labelpad=4)
    title = fill(p.get("title"), ctx)
    if title:
        fig.text(0.58, 0.92, markup_to_mpl(title), ha="center", va="center",
                 fontsize=float(p.get("title_size", 10.5)), fontweight="bold" if p.get("title_bold") else "normal")

    # Inset colorbar at bottom right
    if p.get("legend", "inset_bottomright") != "none":
        cax = fig.add_axes([0.835, 0.22, 0.024, 0.23])
        grad = np.linspace(vmin, vmax, 128).reshape(128, 1)
        cax.imshow(grad, aspect="auto", origin="lower", cmap=cmap, vmin=vmin, vmax=vmax, extent=[0, 1, vmin, vmax])
        cax.set_xticks([])
        cax.yaxis.tick_right()
        breaks = p.get("gradient_breaks") or [round(vmin, 1), round(vmax, 1)]
        cax.set_yticks(breaks)
        cax.tick_params(axis="y", labelsize=float(p.get("legend_size", 8.5)), length=2, width=0.5, pad=2)
        for sp in cax.spines.values():
            sp.set_visible(False)
        leg_title = fill(p.get("legend_title") or "-log10(*p* value)", ctx)
        fig.text(0.848, 0.475, markup_to_mpl(leg_title), ha="center", va="bottom",
                 fontsize=float(p.get("legend_size", 8.5)))
    return fig, recs


def _render_grouped_bar(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#03 enrichment_bar_101767: Paired/grouped GSEA NES horizontal bars with vertical dashed reference line."""
    terms = []
    for r in records:
        if r["term"] not in terms:
            terms.append(r["term"])
    g_order = p.get("group_order") or []
    for r in records:
        if r.get("group") and r["group"] not in g_order:
            g_order.append(r["group"])
    if not g_order:
        g_order = ["Group 1"]
    g_colors = dict(p.get("group_colors") or {})
    fallback_pal = [p.get("col_up", "#00BFC4"), p.get("col_down", "#F8766D"), p.get("col_mid", "#7CAE00"), "#C77CFF"]
    for i, g in enumerate(g_order):
        g_colors.setdefault(g, fallback_pal[i % len(fallback_pal)])

    lookup = {(r["term"], r.get("group") or g_order[0]): r["plot_x"] for r in records}
    n_t = len(terms)
    n_g = len(g_order)
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    fig.subplots_adjust(left=0.46, right=0.97, top=0.88 if p.get("title") else 0.94, bottom=0.15)

    ys = np.arange(n_t)[::-1]
    total_h = float(p.get("bar_height", 0.78))
    sub_h = total_h / n_g

    for gi, g in enumerate(g_order):
        offset = (n_g - 1) / 2.0 - gi
        y_pos = ys + offset * sub_h
        vals = [lookup.get((t, g), 0.0) for t in terms]
        ax.barh(y_pos, vals, height=sub_h * 0.96, color=g_colors[g], edgecolor="none", label=g, zorder=3)

    if p.get("show_vline"):
        ax.axvline(float(p.get("x_cutoff", 1.0)), linestyle=_linetype(p.get("cutoff_linetype")),
                   color=p.get("cutoff_color", "#111111"), linewidth=float(p.get("cutoff_width", 0.7)), zorder=4)

    ax.set_yticks(ys)
    ax.set_yticklabels([markup_to_mpl(t) for t in terms], fontsize=float(p.get("label_size", 8.0)), color="#111111")
    ax.set_ylim(-0.6, n_t - 0.4)
    xmax = float(p["xlim"][1]) if p.get("xlim") else max([r["plot_x"] for r in records] + [1.0]) * 1.08
    ax.set_xlim(0, xmax)
    if p.get("x_tick_step"):
        step = float(p["x_tick_step"])
        ax.set_xticks(np.arange(0, xmax + 1e-6, step))
    _apply_frame(ax, p)
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab"), ctx)), fontsize=float(p.get("axis_title_size", 9.2)), labelpad=3)
    title = fill(p.get("title"), ctx)
    if title:
        ax.set_title(markup_to_mpl(title), fontsize=float(p.get("title_size", 11.0)),
                     fontweight="bold" if p.get("title_bold", True) else "normal", loc="left", x=-0.03, pad=6)
    if p.get("legend", "none") != "none":
        ax.legend(frameon=False, fontsize=float(p.get("legend_size", 7.5)), loc="lower right")
    return fig, records


def _render_stacked_panels(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#04 enrichment_bar_8108: Two-panel vertically stacked horizontal GO bar plot (cyan top, gold bottom)."""
    pgroups = p.get("panel_groups") or []
    seen = []
    for r in records:
        g = r.get("group") or "Panel 1"
        if g not in seen:
            seen.append(g)
    pal = [p.get("col_up", "#00C8FF"), p.get("col_down", "#F2B000"), p.get("col_mid", "#4DAF4A")]
    gmap = {pg["group"]: pg["color"] for pg in pgroups}
    panels = []
    for i, g in enumerate([pg["group"] for pg in pgroups if pg["group"] in seen] + [g for g in seen if g not in gmap]):
        sub = [r for r in records if (r.get("group") or "Panel 1") == g]
        if sub:
            panels.append((g, gmap.get(g, pal[i % len(pal)]), sub))

    ratios = [max(len(sub), 2) for _, _, sub in panels]
    fig, axes = plt.subplots(
        len(panels), 1,
        figsize=(float(p["width"]), float(p["height"])),
        gridspec_kw={"height_ratios": ratios, "hspace": 0.18},
    )
    if len(panels) == 1:
        axes = [axes]
    fig.subplots_adjust(left=0.76, right=0.96, top=0.96, bottom=0.09)

    xmax = float(p["xlim"][1]) if p.get("xlim") else max([r["plot_x"] for r in records] + [1.0]) * 1.12
    bh = float(p.get("bar_height", 0.78))

    for idx_p, (ax, (g, col, sub)) in enumerate(zip(axes, panels)):
        n = len(sub)
        ys = np.arange(n)[::-1]
        xs = [r["plot_x"] for r in sub]
        ax.barh(ys, xs, height=bh, color=col, edgecolor="none", zorder=3)
        ax.set_yticks(ys)
        ax.set_yticklabels([markup_to_mpl(r["label"] or r["term"]) for r in sub],
                           fontsize=float(p.get("label_size", 7.6)), color="#111111")
        ax.set_ylim(-0.55, n - 0.45)
        ax.set_xlim(0, xmax)
        if p.get("x_tick_step"):
            step = float(p["x_tick_step"])
            ax.set_xticks(np.arange(0, xmax + 1e-6, step))
        _apply_frame(ax, p)
        if idx_p == len(panels) - 1:
            ax.set_xlabel(markup_to_mpl(fill(p.get("xlab"), ctx)), fontsize=float(p.get("axis_title_size", 8.6)), labelpad=4)
    return fig, records


def _render_inline_facet(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#05 enrichment_bar_83488: 2x2 faceted horizontal bar plots with inline term/gene text inside bars."""
    fstyles = p.get("facet_styles") or []
    seen = []
    for r in records:
        g = r.get("group") or "MG-M1"
        if g not in seen:
            seen.append(g)
    smap = {fs["group"]: fs for fs in fstyles}
    pal = [p.get("col_up", "#E57D5C"), p.get("col_down", "#4799BD"), p.get("col_mid", "#68C29B"), "#F8C478"]
    order = [fs["group"] for fs in fstyles if fs["group"] in seen] + [g for g in seen if g not in smap]

    n_panels = len(order)
    ncol = 2 if n_panels > 1 else 1
    nrow = math.ceil(n_panels / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(float(p["width"]), float(p["height"])))
    axes_flat = np.array(axes).reshape(-1)
    fig.subplots_adjust(left=0.05, right=0.97, top=0.92, bottom=0.10, wspace=0.12, hspace=0.26)

    bh = float(p.get("bar_height", 0.82))
    for i, ax in enumerate(axes_flat):
        if i >= n_panels:
            ax.axis("off")
            continue
        g = order[i]
        fs = smap.get(g, {
            "group": g,
            "bar_color": pal[i % len(pal)],
            "title_color": pal[i % len(pal)],
            "strip_bg": "#EAEAEA",
        })
        sub = [r for r in records if (r.get("group") or "MG-M1") == g]
        n = len(sub)
        ys = np.arange(n)[::-1]
        xs = [r["plot_x"] for r in sub]
        xmax = float(fs["xlim"][1]) if fs.get("xlim") else (float(p["xlim"][1]) if p.get("xlim") else max(xs + [1.0]) * 1.04)

        ax.barh(ys, xs, height=bh, color=fs["bar_color"], edgecolor="none", zorder=2)
        for y, r in zip(ys, sub):
            txt = r["label"] or r["term"]
            if p.get("show_genes") and r.get("genes"):
                txt = f"{txt} [{r['genes']}]"
            ax.text(xmax * 0.022, y, markup_to_mpl(txt), va="center", ha="left",
                    fontsize=float(p.get("label_size", 7.5)), color="#000000", linespacing=1.02, zorder=4)

        ax.set_yticks([])
        ax.set_ylim(-0.55, n - 0.45)
        ax.set_xlim(0, xmax)
        step = fs.get("x_tick_step") or p.get("x_tick_step")
        if step:
            ax.set_xticks(np.arange(0, xmax + 1e-6, float(step)))
        _apply_frame(ax, p)

        # Facet header strip box above subplot
        strip_rect = mpatches.Rectangle(
            (0.0, 1.02), 1.0, 0.085, transform=ax.transAxes,
            facecolor=fs.get("strip_bg", "#EAEAEA"), edgecolor="none", clip_on=False, zorder=3
        )
        ax.add_patch(strip_rect)
        ax.text(0.5, 1.062, g, transform=ax.transAxes, ha="center", va="center",
                fontsize=float(p.get("title_size", 9.2)), fontweight="bold",
                color=fs.get("title_color", fs["bar_color"]), clip_on=False, zorder=4)

    xlab = fill(p.get("xlab"), ctx)
    if xlab:
        fig.text(0.52, 0.025, markup_to_mpl(xlab), ha="center", va="center",
                 fontsize=float(p.get("axis_title_size", 9.5)))
    return fig, records


def _render_grouped_counts(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#07 enrichment_bar_53567: 3-cohort grouped KEGG bars with bar-tip gene counts & significance alpha fading."""
    terms = []
    for r in records:
        if r["term"] not in terms:
            terms.append(r["term"])
    g_order = list(p.get("group_order") or [])
    for r in records:
        if r.get("group") and r["group"] not in g_order:
            g_order.append(r["group"])
    if not g_order:
        g_order = ["Cohort 1"]

    g_cols = dict(p.get("group_colors") or {})
    g_ns_cols = dict(p.get("group_ns_colors") or {})
    pal_sig = [p.get("col_up", "#362F99"), p.get("col_mid", "#FCA873"), p.get("col_down", "#AE2825")]
    pal_ns = ["#C1BFE0", "#FDE0CA", "#E5BDBD"]
    for i, g in enumerate(g_order):
        g_cols.setdefault(g, pal_sig[i % len(pal_sig)])
        g_ns_cols.setdefault(g, pal_ns[i % len(pal_ns)])

    lookup = {(r["term"], r.get("group") or g_order[0]): r for r in records}
    n_t = len(terms)
    n_g = len(g_order)
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    fig.subplots_adjust(left=0.52, right=0.95, top=0.96, bottom=0.24)

    ys = np.arange(n_t)[::-1]
    total_h = float(p.get("bar_height", 0.78))
    sub_h = total_h / n_g
    xc = float(p.get("x_cutoff", 1.301))
    xmax = float(p["xlim"][1]) if p.get("xlim") else max([r["plot_x"] for r in records] + [1.0]) * 1.15

    for gi, g in enumerate(g_order):
        offset = (n_g - 1) / 2.0 - gi
        for ti, t in enumerate(terms):
            r = lookup.get((t, g))
            if not r:
                continue
            y = ys[ti] + offset * sub_h
            xv = r["plot_x"]
            sig = xv >= xc
            c = g_cols[g] if sig else g_ns_cols[g]
            ax.barh(y, xv, height=sub_h * 0.94, color=c, edgecolor="none", zorder=3)
            cnt = r.get("count")
            if cnt is not None and p.get("show_counts", True):
                ax.text(xv + xmax * 0.015, y, f"{int(round(cnt))}", va="center", ha="left",
                        fontsize=float(p.get("label_size", 7.8)) * 0.92, fontweight="bold",
                        color="#111111" if sig else "#9A9A9A", zorder=4)

    if p.get("show_vline") and xc > 0:
        ax.axvline(xc, linestyle=_linetype(p.get("cutoff_linetype")),
                   color=p.get("cutoff_color", "#111111"), linewidth=float(p.get("cutoff_width", 0.65)), zorder=4)
        ax.text(xc, -0.82, "*", ha="center", va="top", fontsize=10, fontweight="bold", color="#333333", clip_on=False)

    ax.set_yticks(ys)
    ax.set_yticklabels([markup_to_mpl(t) for t in terms], fontsize=float(p.get("label_size", 8.0)),
                       fontweight="bold", color="#3F3F3F")
    ax.set_ylim(-0.6, n_t - 0.4)
    ax.set_xlim(0, xmax)
    if p.get("x_tick_step"):
        step = float(p["x_tick_step"])
        ax.set_xticks(np.arange(0, xmax + 1e-6, step))
    _apply_frame(ax, p)
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab"), ctx)), fontsize=float(p.get("axis_title_size", 9.2)),
                  fontweight="bold", labelpad=5)
    if p.get("ylab"):
        fig.text(0.06, 0.60, markup_to_mpl(fill(p.get("ylab"), ctx)), rotation=90, va="center", ha="center",
                 fontsize=float(p.get("axis_title_size", 9.2)), fontweight="bold")

    # Custom dual-shade legend below X-axis
    if p.get("legend", "bottom") != "none":
        y0 = 0.115
        dy = 0.036
        for gi, g in enumerate(g_order):
            yy = y0 - gi * dy
            fig.patches.append(mpatches.Rectangle((0.46, yy - 0.012), 0.024, 0.028, transform=fig.transFigure,
                                                  facecolor=g_ns_cols[g], edgecolor="none"))
            fig.patches.append(mpatches.Rectangle((0.486, yy - 0.012), 0.024, 0.028, transform=fig.transFigure,
                                                  facecolor=g_cols[g], edgecolor="none"))
            fig.text(0.518, yy, g, va="center", ha="left", fontsize=float(p.get("legend_size", 7.6)), fontweight="bold")
        fig.text(0.485, y0 - len(g_order) * dy - 0.002, "*", ha="center", va="center", fontsize=10, fontweight="bold")
    return fig, records


def _render_category_strips(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#08 enrichment_bar_81815: 4-cluster bars with left category strip badges & category-colored pathway labels."""
    terms = []
    term_cat = {}
    for r in records:
        t = r["term"]
        if t not in terms:
            terms.append(t)
            term_cat[t] = r.get("category") or r.get("group") or "Signaling"

    g_order = list(p.get("group_order") or [])
    for r in records:
        if r.get("group") and r["group"] not in g_order:
            g_order.append(r["group"])
    if not g_order:
        g_order = ["C3", "C6", "C10", "C16"]
    g_cols = dict(p.get("group_colors") or {})
    pal_g = [p.get("col_up", "#B85D00"), p.get("col_down", "#00A838"), p.get("col_mid", "#2EB5F0"), "#F02E8A"]
    for i, g in enumerate(g_order):
        g_cols.setdefault(g, pal_g[i % len(pal_g)])

    cat_cols = dict(p.get("category_colors") or {})
    pal_c = ["#EE0000", "#00B2BF", "#7A0080", "#C9A818", "#00A359"]
    seen_cats = []
    for t in terms:
        c = term_cat[t]
        if c not in seen_cats:
            seen_cats.append(c)
    for i, c in enumerate(seen_cats):
        cat_cols.setdefault(c, pal_c[i % len(pal_c)])

    # Piece-wise compress x > 5.5 so broken-axis range [0..5 // 10..20] matches original Fig 4g
    def tx(v: float) -> float:
        return v if v <= 5.5 else 5.8 + (v - 5.5) * 0.16

    lookup = {(r["term"], r.get("group") or g_order[0]): r["plot_x"] for r in records}
    n_t = len(terms)
    n_g = len(g_order)

    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    fig.subplots_adjust(left=0.68, right=0.97, top=0.90, bottom=0.12)

    ys = np.arange(n_t)[::-1]
    total_h = float(p.get("bar_height", 0.78))
    sub_h = total_h / n_g

    for gi, g in enumerate(g_order):
        offset = (n_g - 1) / 2.0 - gi
        y_pos = ys + offset * sub_h
        vals = [tx(lookup.get((t, g), 0.0)) for t in terms]
        ax.barh(y_pos, vals, height=sub_h * 0.92, color=g_cols[g], edgecolor="none", label=g, zorder=3)

    ax.set_yticks(ys)
    ax.set_yticklabels([markup_to_mpl(t) for t in terms], fontsize=float(p.get("label_size", 8.0)))

    # Left colored category strip badges
    trans_strip = mtransforms.blended_transform_factory(fig.transFigure, ax.transData)
    cat_spans = []
    cur_c, i0 = None, 0
    for i, t in enumerate(terms):
        c = term_cat[t]
        if c != cur_c:
            if cur_c is not None:
                cat_spans.append((cur_c, i0, i - 1))
            cur_c, i0 = c, i
    if cur_c is not None:
        cat_spans.append((cur_c, i0, n_t - 1))

    for c, idx0, idx1 in cat_spans:
        ymid = 0.5 * (ys[idx0] + ys[idx1])
        ax.text(
            0.035, ymid, c, transform=trans_strip, va="center", ha="left",
            fontsize=float(p.get("label_size", 8.0)), color="white", linespacing=1.05,
            bbox=dict(boxstyle="square,pad=0.25", facecolor=cat_cols[c], edgecolor="none"),
            clip_on=False, zorder=4
        )

    ax.set_ylim(-0.6, n_t - 0.4)
    ax.set_xlim(0, 8.2)
    ax.set_xticks([0.0, 2.5, 5.0, 6.52, 8.12])
    ax.set_xticklabels(["0.0", "2.5", "5.0", "10", "20"])
    _apply_frame(ax, p)
    for tick_lbl, t in zip(ax.get_yticklabels(), terms):
        tick_lbl.set_color(cat_cols[term_cat[t]])

    # Axis break slash marks on bottom spine
    for bx in (5.55, 5.95):
        ax.plot([bx - 0.14, bx + 0.14], [-0.03, 0.03], transform=ax.get_xaxis_transform(),
                color="#111111", linewidth=1.0, clip_on=False, zorder=5)

    xlab = fill(p.get("xlab"), ctx)
    if xlab:
        ax.text(0.58, 1.02, markup_to_mpl(xlab), transform=ax.transAxes, ha="center", va="bottom",
                fontsize=float(p.get("axis_title_size", 9.8)))

    if p.get("legend", "topright") != "none":
        ax.legend(frameon=False, fontsize=float(p.get("legend_size", 8.5)), loc="upper right",
                  handlelength=1.2, handletextpad=0.3, labelspacing=0.2)
    return fig, records


def _render_diverging(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#09 enrichment_bar_93929: Bidirectional butterfly GSEA NES diverging bar plot (crimson right, sky-blue left)."""
    top_n = int(p.get("top_n_terms") or 30)
    recs = records[:top_n]
    n = len(recs)
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    fig.subplots_adjust(left=0.45, right=0.96, top=0.90, bottom=0.18)

    ys = np.arange(n)[::-1]
    xs = [r["plot_x"] for r in recs]
    cols = [p.get("col_up", "#990000") if v >= 0 else p.get("col_down", "#8FBFFF") for v in xs]
    ax.barh(ys, xs, height=float(p.get("bar_height", 0.80)), color=cols, edgecolor="none", zorder=3)

    ax.set_yticks(ys)
    ax.set_yticklabels([markup_to_mpl(r["label"] or r["term"]) for r in recs],
                       fontsize=float(p.get("label_size", 7.6)), color="#111111")
    ax.set_ylim(-0.65, n - 0.35)
    if p.get("xlim"):
        ax.set_xlim(float(p["xlim"][0]), float(p["xlim"][1]))
    else:
        m = max([abs(v) for v in xs] + [1.0]) * 1.15
        ax.set_xlim(-m, m)
    if p.get("x_tick_step"):
        lo, hi = ax.get_xlim()
        step = float(p["x_tick_step"])
        start = math.ceil(lo / step) * step
        ax.set_xticks(np.arange(start, hi + 1e-6, step))

    _apply_frame(ax, p)
    xlab = fill(p.get("xlab"), ctx)
    sub = fill(p.get("subtitle"), ctx)
    if xlab and sub:
        ax.set_xlabel(f"{markup_to_mpl(xlab)}\n\n{markup_to_mpl(sub)}",
                      fontsize=float(p.get("axis_title_size", 8.8)), labelpad=4)
    elif xlab:
        ax.set_xlabel(markup_to_mpl(xlab), fontsize=float(p.get("axis_title_size", 8.8)), labelpad=4)

    title = fill(p.get("title"), ctx)
    if title:
        ax.text(0.0, n - 0.15, markup_to_mpl(title), ha="center", va="bottom",
                fontsize=float(p.get("title_size", 10.5)),
                fontweight="bold" if p.get("title_bold") else "normal")
    return fig, recs


def _render_diverging_spine(records: list[dict], p: dict, ctx: dict, counts: dict):
    """#10 enrichment_bar_23542: Centered spine diverging GSEA bar plot with black-edged bars & classic L-frame."""
    top_n = int(p.get("top_n_terms") or 30)
    recs = records[:top_n]
    n = len(recs)
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    fig.subplots_adjust(left=0.49, right=0.96, top=0.95, bottom=0.14)

    ys = np.arange(n)[::-1]
    xs = [r["plot_x"] for r in recs]
    cols = [p.get("col_up", "#4C78B8") if v >= 0 else p.get("col_down", "#4C78B8") for v in xs]
    ec = p.get("bar_edge_color") or "#111111"
    ew = float(p.get("bar_edge_width") or 0.65)
    ax.barh(ys, xs, height=float(p.get("bar_height", 0.78)), color=cols, edgecolor=ec, linewidth=ew, zorder=3)

    if p.get("vline_at_zero", True):
        ax.axvline(0.0, color="#111111", linewidth=float(p.get("axis_line_width", 0.65)), zorder=4)

    ax.set_yticks(ys)
    ax.set_yticklabels([markup_to_mpl(r["label"] or r["term"]) for r in recs],
                       fontsize=float(p.get("label_size", 8.2)), color="#111111")
    ax.set_ylim(-0.65, n - 0.35)
    if p.get("xlim"):
        ax.set_xlim(float(p["xlim"][0]), float(p["xlim"][1]))
    else:
        lo = min(xs + [-1.0]) * 1.18
        hi = max(xs + [1.0]) * 1.12
        ax.set_xlim(lo, hi)
    if p.get("x_tick_step"):
        lo, hi = ax.get_xlim()
        step = float(p["x_tick_step"])
        start = math.ceil(lo / step) * step
        ax.set_xticks(np.arange(start, hi + 1e-6, step))

    _apply_frame(ax, p)
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab"), ctx)), fontsize=float(p.get("axis_title_size", 8.8)), labelpad=5)
    title = fill(p.get("title"), ctx)
    if title:
        ax.set_title(markup_to_mpl(title), fontsize=float(p.get("title_size", 9.5)),
                     fontweight="bold" if p.get("title_bold") else "normal")
    return fig, recs


_LAYOUTS = {
    "single": _render_single,
    "cluster_bands": _render_cluster_bands,
    "gradient_bar": _render_gradient_bar,
    "grouped_bar": _render_grouped_bar,
    "stacked_panels": _render_stacked_panels,
    "inline_facet": _render_inline_facet,
    "grouped_counts": _render_grouped_counts,
    "category_strips": _render_category_strips,
    "diverging": _render_diverging,
    "diverging_spine": _render_diverging_spine,
}


# ---------------------------------------------------------------------------
# 5. Public render API
# ---------------------------------------------------------------------------
def render(
    records: list[dict],
    template_id: str,
    params: dict | None = None,
    fmt: str = "png",
    dpi: int = 300,
    demo: bool = False,
) -> tuple[bytes, dict]:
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
        warnings.append(f"{why}；已自动降级为通用单面板富集条形图。")
        layout = "diverging" if any(r["plot_x"] < 0 for r in recs) else "single"
        p["layout"] = layout
    fig, shown = _LAYOUTS[layout](recs, p, ctx, counts)
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, facecolor="white")
    plt.close(fig)
    meta = {
        "template_id": tid,
        "layout": layout,
        "counts": counts,
        "labelled": [r["term"] for r in shown],
        "warnings": warnings,
        "params": p,
    }
    return buf.getvalue(), meta


def render_enrichment_bar(
    records: list[dict],
    template_id: str,
    params: dict | None = None,
    out_path: str | Path = "enrichment_bar.pdf",
    dpi: int = 300,
    demo: bool = False,
) -> dict:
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


def generate_python_script(
    template_id: str,
    params: dict | None,
    data_path: str,
    mapping: dict | None = None,
    design: dict | None = None,
) -> str:
    tid = resolve_template_id(template_id)
    tpl = get_template(tid)
    mapping = mapping or {}
    up = _user_params(tid, params)
    header = f'''#!/usr/bin/env python3
# ============================================================================
# Reproducible enrichment bar plot — ds-science plot-enrichment-bar (spec {load_spec()["spec_version"]})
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
        meta = render_enrichment_bar(records, TEMPLATE_ID, PARAMS, out_path=f"enrichment_bar_{{TEMPLATE_ID}}.{{ext}}")
    print("counts:", meta["counts"], "->", f"enrichment_bar_{{TEMPLATE_ID}}.pdf/.png/.svg")
'''
    return header + _engine_source() + call


def generate_r_script(
    template_id: str,
    params: dict | None,
    data_path: str,
    mapping: dict | None = None,
    design: dict | None = None,
) -> str:
    tid = resolve_template_id(template_id)
    tpl = get_template(tid)
    mapping = mapping or {}
    up = _user_params(tid, params)
    r_engine = (SKILL_DIR / "R" / "enrichment_bar_engine.R").read_text(encoding="utf-8").split(ENGINE_END_MARKER)[0]

    def rstr(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    spec_json = json.dumps(_embedded_spec(tid), ensure_ascii=False)
    alias_json = json.dumps(load_aliases(), ensure_ascii=False)
    params_json = json.dumps(up, ensure_ascii=False)
    mapping_args = ", ".join(f"{k} = {rstr(v)}" for k, v in mapping.items() if v)
    return f'''#!/usr/bin/env Rscript
# ============================================================================
# Reproducible enrichment bar plot — ds-science plot-enrichment-bar (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : R>=4.1, ggplot2, ggtext, jsonlite, patchwork (svg export: base svg())
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
{r_engine}
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
.EB_SPEC <- jsonlite::fromJSON({rstr(spec_json)}, simplifyVector = FALSE)
.EB_ALIASES <- jsonlite::fromJSON({rstr(alias_json)}, simplifyVector = FALSE)

DATA_PATH   <- {rstr(data_path)}
TEMPLATE_ID <- {rstr(tid)}
DESIGN      <- jsonlite::fromJSON({rstr(json.dumps(design or {}))}, simplifyVector = FALSE)
PARAMS      <- jsonlite::fromJSON({rstr(params_json)}, simplifyVector = FALSE)

dat <- load_enrichment_bar_data(DATA_PATH{", " + mapping_args if mapping_args else ""}, design = if (length(DESIGN)) DESIGN else NULL)
message("mapped columns: ", paste(names(dat$diag$mapped_columns), unlist(dat$diag$mapped_columns), sep = "=", collapse = ", "))
for (w in dat$diag$warnings) message("WARNING: ", w)
res <- plot_enrichment_bar(dat$data, TEMPLATE_ID, PARAMS)
for (ext in c("pdf", "png", "svg")) save_enrichment_bar(res, paste0("enrichment_bar_", TEMPLATE_ID, ".", ext))
message("counts: up=", res$counts$n_up, " down=", res$counts$n_down, " ns=", res$counts$n_ns)
'''


# ---------------------------------------------------------------------------
# 7. Verification and CLI (not embedded in exported scripts)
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
    archive = SKILL_DIR.parent.parent / "enrichment_bar"
    rscript = shutil.which("Rscript") or ("/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None)
    results = []
    for tpl in list_templates():
        tid = tpl["id"]
        if only and tid not in only:
            continue
        records, diag = load_demo(tid)
        py_png = out_dir / f"{tid}_python.png"
        meta = render_enrichment_bar(records, tid, None, out_path=py_png, dpi=220, demo=True)
        render_enrichment_bar(records, tid, None, out_path=out_dir / f"{tid}_python.pdf", demo=True)
        paths, titles = [archive / f"plot_{tpl['plot_id']}" / "figure.webp"], [f"Original (Source figure #{tpl['plot_id']})"]
        paths.append(py_png)
        titles.append("Python engine")
        if with_r and rscript:
            r_png = out_dir / f"{tid}_R.png"
            cmd = [
                rscript,
                str(SKILL_DIR / "R" / "enrichment_bar_engine.R"),
                "--input", str(DATASETS_DIR / tpl["demo_dataset"]),
                "--template", tid,
                "--out", str(r_png),
                "--demo",
                "--dpi", "220",
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and r_png.exists():
                paths.append(r_png)
                titles.append("R engine")
            else:
                print(f"[R FAIL] {tid}\n{proc.stderr[-1500:]}")
        _side_by_side(paths, titles, out_dir / f"{tid}_compare.png")
        print(f"[OK] rank {tpl['rank']:>2} {tid:22s} layout={meta['layout']:15s} counts={meta['counts']} warnings={meta['warnings']}")
        results.append(meta)
    return results


def main():
    ap = argparse.ArgumentParser(description="ds-science enrichment bar engine (spec v2.0.0)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--with-r", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--input")
    ap.add_argument("--template", default="enrichment_bar_105687")
    ap.add_argument("--out", "--output", dest="out", default="enrichment_bar.pdf")
    ap.add_argument("--col-term")
    ap.add_argument("--col-x")
    ap.add_argument("--col-p")
    ap.add_argument("--x-kind", choices=["neglog10", "p_to_neglog10", "count", "score"])
    ap.add_argument("--params", help="JSON string or path with parameter overrides")
    ap.add_argument("--demo", action="store_true", help="apply the template's demo axis overrides")
    ap.add_argument("--n1", type=int)
    ap.add_argument("--n2", type=int)
    ap.add_argument("--export-py", help="Export standalone Python script to path")
    ap.add_argument("--export-r", help="Export standalone R script to path")
    a = ap.parse_args()
    if a.list:
        for t in list_templates():
            print(f"{t['rank']:>2}  {t['id']:22s} likes={t['likes']} views={t['views']:<4} {t['journal']} {t['year']} — {t['name']}")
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
    mapping = {"col_term": a.col_term, "col_x": a.col_x, "col_p": a.col_p, "x_kind": a.x_kind}
    try:
        records, diag = load_and_validate_data(a.input, a.col_term, a.col_x, a.col_p, a.x_kind, design)
    except DataContractError as e:
        print("DataContractError:", e, file=sys.stderr)
        sys.exit(2)
    print("mapped:", diag["mapped_columns"], "rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    meta = render_enrichment_bar(records, a.template, params, out_path=a.out, demo=a.demo)
    for w in meta["warnings"]:
        print("WARNING:", w)
    if a.export_py:
        Path(a.export_py).write_text(generate_python_script(a.template, params, a.input, mapping, design), encoding="utf-8")
    if a.export_r:
        Path(a.export_r).write_text(generate_r_script(a.template, params, a.input, mapping, design), encoding="utf-8")
    print("wrote", a.out, meta["counts"])


if __name__ == "__main__":
    main()
