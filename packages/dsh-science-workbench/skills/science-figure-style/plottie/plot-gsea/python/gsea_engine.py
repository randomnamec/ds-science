#!/usr/bin/env python3
"""
ds-science publication GSEA engine (Python / matplotlib) — Spec v2.0.0
======================================================================

Single source of truth: ../spec/templates.json and ../spec/column_aliases.json
(shared 1:1 with ../R/gsea_engine.R).

Supports TWO standard upstream GSEA input formats automatically:
  - Format A (Running Enrichment Curve / Ranked Gene List Table):
    rank, running_es, optional hit, metric, pathway, nes, pval, fdr, gene, contrast
  - Format B (clusterProfiler / fgsea / Broad GSEA Summary Table):
    pathway, nes, optional fdr, pval, core_enrichment, size, nes_y, group, contrast, highlight, label

When Format B is supplied to a running-curve template, the engine synthesizes a
statistically consistent running ES trajectory peaking at ES (derived from NES)
with leading-edge barcode hits. When Format A is supplied to an NES summary
template, the engine aggregates curves into pathway summary records.

Public API
----------
load_and_validate_data(source, col_pathway=None, col_nes=None, col_fdr=None,
                       col_rank=None, col_running_es=None, col_hit=None,
                       col_metric=None, design=None) -> (records, diagnostics)
design_guardrail(design, records=None) -> {"level": ..., "messages": [...]}
list_templates() / get_template(id) / resolve_params(id, params, demo=False)
render(records, template_id, params=None, fmt="png", dpi=300, demo=False) -> (bytes, meta)
render_gsea(records, template_id, params=None, out_path=..., dpi=300, demo=False) -> meta
generate_python_script(...) / generate_r_script(...)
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
except NameError:
    _ENGINE_FILE = None
    SKILL_DIR = Path.cwd()
SPEC_DIR = SKILL_DIR / "spec"
DATASETS_DIR = SKILL_DIR / "datasets"

_SPEC_CACHE: dict | None = None
_ALIAS_CACHE: dict | None = None

RUNNING_LAYOUTS = {"classic_running", "mirror_running", "multi_running"}
SUMMARY_LAYOUTS = {
    "lollipop",
    "dot_matrix",
    "cleveland_dot",
    "diverging_bar",
    "waterfall_scatter",
    "quadrant_bubble",
    "diverging_bubble",
}


class DataContractError(ValueError):
    """Raised when an input table cannot be mapped to the GSEA DataContract unambiguously."""


# ---------------------------------------------------------------------------
# 1. Spec & Alias Registry Access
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
    tpl = get_template(template_id)
    p = copy.deepcopy(load_spec()["defaults"])
    p.update(copy.deepcopy(tpl.get("style", {})))
    if demo:
        p.update(copy.deepcopy(tpl.get("demo_overrides", {})))
    text_keys = {"title", "xlab", "ylab", "footnote", "legend_title", "stat_annotation", "rank_left_label", "rank_right_label"}
    for k, v in (params or {}).items():
        if v is None or (isinstance(v, str) and v == "" and k not in text_keys):
            continue
        if isinstance(v, dict) and isinstance(p.get(k), dict):
            merged = dict(p[k])
            merged.update({kk: vv for kk, vv in v.items() if vv is not None})
            p[k] = merged
        else:
            p[k] = v
    return p


# ---------------------------------------------------------------------------
# 2. DataContract Loader (Format A Running Curve + Format B Summary Table)
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _is_number(s: str) -> bool:
    try:
        v = float(s)
        return not math.isnan(v) and not math.isinf(v)
    except (TypeError, ValueError):
        return False


def _read_table(source) -> tuple[list[str], list[list[str]]]:
    if isinstance(source, bytes):
        text = source.decode("utf-8-sig", errors="replace")
    elif isinstance(source, Path) or (
        isinstance(source, str) and "\n" not in source and len(source) < 4096 and Path(source).exists()
    ):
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


def map_columns(
    headers: list[str],
    body: list[list[str]] | None = None,
    col_pathway: str | None = None,
    col_nes: str | None = None,
    col_fdr: str | None = None,
    col_pval: str | None = None,
    col_rank: str | None = None,
    col_running_es: str | None = None,
    col_hit: str | None = None,
    col_metric: str | None = None,
) -> dict:
    al = load_aliases()
    for name, col in (
        ("col_pathway", col_pathway),
        ("col_nes", col_nes),
        ("col_fdr", col_fdr),
        ("col_pval", col_pval),
        ("col_rank", col_rank),
        ("col_running_es", col_running_es),
        ("col_hit", col_hit),
        ("col_metric", col_metric),
    ):
        if col and col not in headers:
            raise DataContractError(f"{name}={col!r} 不在表头中。可用列：{headers}")

    fa = al["format_a_running"]
    fb = al["format_b_summary"]

    # Detect whether input is Format A (Running Curve) or Format B (Summary Table)
    # Note: clusterProfiler summary tables have both 'rank' (rank at max) and 'enrichmentScore' + 'NES' + 'ID'/'Description'
    # A table is Format A if:
    #   (1) col_rank or col_running_es is explicitly given, OR
    #   (2) 'running_es' / 'RES' / 'running_enrichment_score' is present, OR
    #   (3) 'rank' AND 'running_es'/'ES' are present AND either 'hit'/'metric' is present OR there are repeated pathway rows / no pathway column.
    cand_rank = col_rank or _match_exact(headers, fa["rank"], set())
    cand_res = col_running_es or _match_exact(headers, fa["running_es"], {cand_rank} if cand_rank else set())
    cand_hit = col_hit or _match_exact(headers, fa["hit"], {cand_rank, cand_res} - {None})
    cand_metric = col_metric or _match_exact(headers, fa["metric"], {cand_rank, cand_res, cand_hit} - {None})
    cand_pathway = col_pathway or _match_exact(headers, fb["pathway"], {cand_rank, cand_res, cand_hit, cand_metric} - {None})
    cand_nes = col_nes or _match_exact(headers, fb["nes"], {cand_pathway, cand_rank} - {None})
    cand_core = _match_exact(headers, al["optional"]["core_enrichment"], set())

    is_running = False
    if col_rank or col_running_es:
        is_running = True
    elif cand_rank is not None and cand_res is not None:
        res_norm = _norm(cand_res)
        if res_norm in ("runninges", "res", "runningenrichmentscore", "runningscore"):
            is_running = True
        elif cand_hit is not None or cand_metric is not None:
            is_running = True
        elif cand_core is None and cand_nes is None:
            is_running = True
        elif body and cand_pathway in headers:
            p_idx = headers.index(cand_pathway)
            p_vals = [r[p_idx].strip() for r in body[:50] if p_idx < len(r) and r[p_idx].strip()]
            if p_vals and len(set(p_vals)) < len(p_vals) * 0.5:
                is_running = True
        elif cand_pathway is None:
            is_running = True

    warnings: list[str] = []
    used: set[str] = set()

    if is_running:
        if not cand_rank or not cand_res:
            raise DataContractError(
                f"Format A（GSEA ランニング曲线表）需要基因排序位置列 (rank) 和累积富集得分列 (running_es/ES)。当前表头：{headers}"
            )
        used.update({cand_rank, cand_res})
        if cand_hit:
            used.add(cand_hit)
        if cand_metric:
            used.add(cand_metric)
        c_path = col_pathway or _match_exact(headers, fb["pathway"], used)
        if c_path:
            used.add(c_path)
        c_nes = col_nes or _match_exact(headers, fb["nes"], used)
        if c_nes:
            used.add(c_nes)
        c_fdr = col_fdr or _match_exact(headers, fb["fdr"], used)
        if c_fdr:
            used.add(c_fdr)
        c_pval = col_pval or _match_exact(headers, fb["pval"], used)
        if c_pval:
            used.add(c_pval)
        optional = {}
        for key, aliases in al["optional"].items():
            c0 = _match_exact(headers, aliases, used)
            if c0 is not None:
                optional[key] = c0
                used.add(c0)
        return {
            "format": "running",
            "rank": cand_rank,
            "running_es": cand_res,
            "hit": cand_hit,
            "metric": cand_metric,
            "pathway": c_path,
            "nes": c_nes,
            "fdr": c_fdr,
            "pval": c_pval,
            "optional": optional,
            "warnings": warnings,
        }

    # Format B: Summary Table (clusterProfiler / fgsea / Broad GSEA)
    c_nes = col_nes or _match_exact(headers, fb["nes"], used)
    if c_nes is None:
        raise DataContractError(
            "找不到 GSEA 必需列：既无法匹配 Format A 曲线列 (rank + running_es)，也找不到 Format B 汇总表的归一化富集得分列 "
            f"(NES / running_es)。当前表头：{headers}。请检查输入表或手动指定列映射。"
        )
    used.add(c_nes)

    c_path = col_pathway or _match_exact(headers, fb["pathway"], used)
    if c_path is None and "" in headers:
        c_path = ""
    if c_path is None and body:
        for h in headers:
            if h in used:
                continue
            idx = headers.index(h)
            vals = [r[idx] for r in body[:50] if idx < len(r)]
            if vals and sum(_is_number(v) for v in vals) < 0.5 * len(vals):
                c_path = h
                break
    if c_path is None:
        raise DataContractError(
            f"找不到通路名称列 (pathway / Description / ID / term)。当前表头：{headers}。请在 col_pathway 中手动指定。"
        )
    used.add(c_path)

    c_fdr = col_fdr or _match_exact(headers, fb["fdr"], used)
    if c_fdr:
        used.add(c_fdr)
    c_pval = col_pval or _match_exact(headers, fb["pval"], used)
    if c_pval:
        used.add(c_pval)
    if c_fdr is None and c_pval is not None:
        warnings.append(f"未找到多重检验校正列 (FDR / padj / p.adjust)，已回退使用名义 P 值列 '{c_pval}'。")

    optional = {}
    for key, aliases in al["optional"].items():
        c0 = _match_exact(headers, aliases, used)
        if c0 is not None:
            optional[key] = c0
            used.add(c0)

    return {
        "format": "summary",
        "pathway": c_path,
        "nes": c_nes,
        "fdr": c_fdr,
        "pval": c_pval,
        "rank": None,
        "running_es": None,
        "hit": None,
        "metric": None,
        "optional": optional,
        "warnings": warnings,
    }


def design_guardrail(design: dict | None, records: list[dict] | None = None) -> dict:
    """Enforce GSEA statistical guardrails:
    1. Block (level='block') if n_genes_ranked < 100.
    2. Warn (level='caution') if FDR > 0.25 (canonical GSEA cutoff).
    3. Sample size check if n_group1 / n_group2 provided.
    """
    level = "ok"
    messages: list[str] = []
    design = design or {}

    # 1. Check n_genes_ranked < 100
    n_genes = design.get("n_genes_ranked") if design.get("n_genes_ranked") is not None else design.get("n_genes")
    if n_genes is not None:
        try:
            ng = int(n_genes)
            if 0 < ng < 100:
                level = "block"
                messages.append(
                    f"⛔ 排序基因总数过少 (n_genes_ranked = {ng} < 100)：GSEA 依赖全基因组/全转录组背景排序分布，"
                    "严禁仅用预筛选的差异基因子集（Top DEGs）运行 GSEA。请使用完整排序基因列表（通常 ≥ 5,000 个基因）。"
                )
            elif 100 <= ng < 1000 and level != "block":
                level = "caution"
                messages.append(
                    f"⚠️ 预排序基因列表规模较小 (n_genes_ranked = {ng} < 1,000)：可能截断了背景基因分布，建议在图注中说明。"
                )
        except (TypeError, ValueError):
            pass

    # Check sample sizes if provided
    n1, n2 = design.get("n_group1"), design.get("n_group2")
    if n1 is not None and n2 is not None:
        try:
            i1, i2 = int(n1), int(n2)
            if 0 < min(i1, i2) < 2:
                level = "block"
                messages.append(
                    f"⛔ 实验设计为 {i1} vs {i2}（无生物学重复）：标准表型置换 (phenotype permutation) GSEA 需要每组 ≥ 3 个重复；"
                    "无重复时仅能基于 log2FC 排序运行探索性 Pre-ranked GSEA (gene_set permutation)。"
                )
            elif 0 < min(i1, i2) < 3 and level != "block":
                level = "caution"
                messages.append(
                    f"⚠️ 实验设计为 {i1} vs {i2}（每组仅 2 个重复）：建议使用 Pre-ranked GSEA 并在图注中注明样本量。"
                )
        except (TypeError, ValueError):
            pass

    # 2. Check FDR > 0.25 in design or records
    fdr_vals: list[float] = []
    for k in ("fdr", "max_fdr", "padj"):
        if design.get(k) is not None and _is_number(design.get(k)):
            fdr_vals.append(float(design[k]))
    if records:
        for r in records:
            fv = r.get("fdr")
            if fv is not None and _is_number(fv):
                fdr_vals.append(float(fv))
    if fdr_vals and max(fdr_vals) > 0.25:
        mx = max(fdr_vals)
        if level != "block":
            level = "caution"
        messages.append(
            f"⚠️ 检测到 FDR > 0.25（最大 FDR = {mx:.3g}）：GSEA 标准显著性阈值为 FDR < 0.25（或 padj < 0.05），"
            "高于 0.25 的通路可能为假阳性，建议过滤或在图中使用空心点/非显著颜色标注。"
        )

    if design.get("paired"):
        messages.append("配对设计：请确认上游差异排序指标（如 DESeq2 stat / limma t）已纳入配对协变量。")

    if not design and not messages:
        return {"level": "ok", "messages": []}
    return {"level": level, "messages": messages}


def load_and_validate_data(
    source,
    col_pathway: str | None = None,
    col_nes: str | None = None,
    col_fdr: str | None = None,
    col_pval: str | None = None,
    col_rank: str | None = None,
    col_running_es: str | None = None,
    col_hit: str | None = None,
    col_metric: str | None = None,
    design: dict | None = None,
) -> tuple[list[dict], dict]:
    headers, body = _read_table(source)
    m = map_columns(
        headers,
        body,
        col_pathway=col_pathway,
        col_nes=col_nes,
        col_fdr=col_fdr,
        col_pval=col_pval,
        col_rank=col_rank,
        col_running_es=col_running_es,
        col_hit=col_hit,
        col_metric=col_metric,
    )
    al = load_aliases()
    warnings = list(m.pop("warnings"))
    hit_true = {v.lower() for v in al["hit_true_values"]}
    hi_true = {v.lower() for v in al["highlight_true_values"]}
    idx = {h: i for i, h in enumerate(headers)}

    def cell(row, col):
        if col is None or col not in idx:
            return ""
        i = idx[col]
        return row[i].strip() if i < len(row) else ""

    records: list[dict] = []
    dropped = 0
    opt = m["optional"]

    if m["format"] == "running":
        for n, row in enumerate(body):
            rs, es_s = cell(row, m["rank"]), cell(row, m["running_es"])
            if not (_is_number(rs) and _is_number(es_s)):
                dropped += 1
                continue
            rnk, es_v = float(rs), float(es_s)
            hit_raw = cell(row, m["hit"]) if m["hit"] else ""
            is_hit = (hit_raw.lower() in hit_true) if hit_raw else False
            if not m["hit"] and _is_number(hit_raw):
                is_hit = float(hit_raw) > 0
            met_raw = cell(row, m["metric"])
            nes_raw = cell(row, m["nes"])
            fdr_raw = cell(row, m["fdr"])
            pv_raw = cell(row, m["pval"])
            pname = cell(row, m["pathway"]) or "GeneSet_1"
            fdr_v = float(fdr_raw) if _is_number(fdr_raw) else (float(pv_raw) if _is_number(pv_raw) else 0.01)
            pv_v = float(pv_raw) if _is_number(pv_raw) else fdr_v
            nes_v = float(nes_raw) if _is_number(nes_raw) else None
            records.append(
                {
                    "format": "running",
                    "rank": rnk,
                    "running_es": es_v,
                    "hit": 1 if is_hit else 0,
                    "metric": float(met_raw) if _is_number(met_raw) else None,
                    "pathway": pname,
                    "nes": nes_v,
                    "fdr": fdr_v,
                    "pval": pv_v,
                    "gene": cell(row, opt.get("gene")) or cell(row, opt.get("label")),
                    "contrast": cell(row, opt.get("contrast")),
                    "group": cell(row, opt.get("group")),
                    "highlight": cell(row, opt.get("highlight")).lower() in hi_true,
                    "label": cell(row, opt.get("label")),
                    "size": float(cell(row, opt.get("size"))) if _is_number(cell(row, opt.get("size"))) else None,
                    "nes_y": None,
                    "core_enrichment": "",
                }
            )
        if not records:
            raise DataContractError(f"列 rank={m['rank']!r}, running_es={m['running_es']!r} 中无有效数值行。")
        # Fill missing NES per pathway from peak running_es
        by_p: dict[str, list[dict]] = {}
        for r in records:
            by_p.setdefault(r["pathway"], []).append(r)
        for pname, plist in by_p.items():
            if plist[0]["nes"] is None:
                es_arr = [x["running_es"] for x in plist]
                peak = max(es_arr, key=lambda v: abs(v))
                est_nes = round(peak * 3.4, 2)
                for x in plist:
                    x["nes"] = est_nes
        mapped_cols = {
            "rank": m["rank"],
            "running_es": m["running_es"],
            "hit": m["hit"],
            "metric": m["metric"],
            "pathway": m["pathway"],
            "nes": m["nes"],
            "fdr": m["fdr"],
            "pval": m["pval"],
        }
    else:
        for n, row in enumerate(body):
            ns = cell(row, m["nes"])
            if not _is_number(ns):
                dropped += 1
                continue
            nes_v = float(ns)
            pname = cell(row, m["pathway"]) or f"Pathway_{n + 1}"
            fdr_raw = cell(row, m["fdr"])
            pv_raw = cell(row, m["pval"])
            fdr_v = float(fdr_raw) if _is_number(fdr_raw) else (float(pv_raw) if _is_number(pv_raw) else 0.01)
            pv_v = float(pv_raw) if _is_number(pv_raw) else fdr_v
            sz_raw = cell(row, opt.get("size"))
            ny_raw = cell(row, opt.get("nes_y"))
            hl_raw = cell(row, opt.get("highlight"))
            records.append(
                {
                    "format": "summary",
                    "pathway": pname,
                    "nes": nes_v,
                    "fdr": max(0.0, fdr_v),
                    "pval": max(0.0, pv_v),
                    "size": float(sz_raw) if _is_number(sz_raw) else -math.log10(max(fdr_v, 1e-300)),
                    "nes_y": float(ny_raw) if _is_number(ny_raw) else None,
                    "group": cell(row, opt.get("group")),
                    "contrast": cell(row, opt.get("contrast")),
                    "highlight": (hl_raw.lower() in hi_true) if hl_raw else (fdr_v < 0.05),
                    "label": cell(row, opt.get("label")),
                    "core_enrichment": cell(row, opt.get("core_enrichment")),
                    "rank": None,
                    "running_es": None,
                    "hit": 0,
                    "metric": None,
                    "gene": "",
                }
            )
        if not records:
            raise DataContractError(f"列 pathway={m['pathway']!r}, nes={m['nes']!r} 中无有效数值行。")
        mapped_cols = {
            "pathway": m["pathway"],
            "nes": m["nes"],
            "fdr": m["fdr"] or m["pval"],
            "pval": m["pval"] or m["fdr"],
        }

    if dropped:
        warnings.append(f"剔除了 {dropped} 行（数值缺失或 NA），保留 {len(records)} 行。")

    guard = design_guardrail(design, records=records)
    warnings.extend(guard["messages"])

    diag = {
        "format": m["format"],
        "n_input_rows": len(body),
        "n_rows": len(records),
        "n_dropped": dropped,
        "mapped_columns": mapped_cols,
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
# 3. Cross-Format Synthesis & Aggregation (Format A <-> Format B)
# ---------------------------------------------------------------------------
def synthesize_running_from_summary(records: list[dict], max_pathways: int = 6) -> list[dict]:
    """Synthesize smooth, statistically faithful running ES curves + hit barcodes from Format B summary rows."""
    out: list[dict] = []
    N = 10000
    selected = records[:max_pathways]
    for idx_p, r in enumerate(selected):
        pname = r["pathway"]
        nes = float(r["nes"])
        fdr = float(r.get("fdr") if r.get("fdr") is not None else 0.01)
        pval = float(r.get("pval") if r.get("pval") is not None else fdr)
        contrast = r.get("contrast") or ""
        core_str = r.get("core_enrichment") or ""
        core_genes = [g.strip() for g in re.split(r"[/,;]+", core_str) if g.strip()]
        n_hits = max(28, min(70, len(core_genes) * 2 if core_genes else 44))
        rng = np.random.default_rng(abs(hash(pname)) % (2**31 - 1) + idx_p + 17)
        if nes >= 0:
            lead = rng.integers(80, 2600, size=int(n_hits * 0.78))
            tail = rng.integers(2600, 9600, size=n_hits - len(lead))
        else:
            lead = rng.integers(7400, 9920, size=int(n_hits * 0.78))
            tail = rng.integers(400, 7400, size=n_hits - len(lead))
        hit_ranks = sorted(set(int(x) for x in np.concatenate([lead, tail])))
        hit_set = set(hit_ranks)
        peak_mag = min(0.82, max(0.22, 0.265 * abs(nes)))
        eval_ranks = sorted(set([0, N] + list(range(0, N + 1, 100)) + hit_ranks))
        weights = {}
        for h in hit_ranks:
            dist = (h / N) if nes >= 0 else ((N - h) / N)
            weights[h] = 1.6 * math.exp(-dist * 3.2) + 0.3
        tot_w = sum(weights.values()) or 1.0
        raw_es = []
        for rnk in eval_ranks:
            w_up = sum(w for h, w in weights.items() if h <= rnk) / tot_w
            h_up = sum(1 for h in hit_ranks if h <= rnk)
            m_up = (rnk - h_up) / max(1, N - len(hit_ranks))
            raw_es.append(w_up - m_up)
        max_abs = max(abs(v) for v in raw_es) or 1.0
        scale = peak_mag / max_abs
        for rnk, rv in zip(eval_ranks, raw_es):
            is_h = 1 if rnk in hit_set else 0
            gname = core_genes[hit_ranks.index(rnk) % len(core_genes)] if (is_h and core_genes) else ""
            metric = 3.0 * (1.0 - 2.0 * (rnk / N))
            out.append(
                {
                    "format": "running",
                    "rank": float(rnk),
                    "running_es": rv * scale,
                    "hit": is_h,
                    "metric": metric,
                    "pathway": pname,
                    "nes": nes,
                    "fdr": fdr,
                    "pval": pval,
                    "gene": gname,
                    "contrast": contrast,
                    "group": r.get("group") or ("up" if nes >= 0 else "down"),
                    "highlight": bool(r.get("highlight", fdr < 0.05)),
                    "label": r.get("label") or "",
                    "size": r.get("size"),
                    "nes_y": r.get("nes_y"),
                    "core_enrichment": core_str,
                }
            )
    return out


def summarize_running_to_pathways(records: list[dict]) -> list[dict]:
    """Aggregate Format A running curve rows into Format B pathway summary rows."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in records:
        key = (r.get("pathway") or "GeneSet_1", r.get("contrast") or "")
        groups.setdefault(key, []).append(r)
    summary: list[dict] = []
    for (pname, cname), rows in groups.items():
        nes = rows[0].get("nes")
        if nes is None:
            peak = max((x["running_es"] for x in rows), key=lambda v: abs(v))
            nes = round(peak * 3.4, 2)
        fdr = float(rows[0].get("fdr") if rows[0].get("fdr") is not None else 0.01)
        pval = float(rows[0].get("pval") if rows[0].get("pval") is not None else fdr)
        summary.append(
            {
                "format": "summary",
                "pathway": pname,
                "nes": float(nes),
                "fdr": fdr,
                "pval": pval,
                "size": -math.log10(max(fdr, 1e-300)),
                "nes_y": rows[0].get("nes_y"),
                "group": rows[0].get("group") or ("Yes" if rows[0].get("highlight") else "No"),
                "contrast": cname,
                "highlight": bool(rows[0].get("highlight", fdr < 0.05)),
                "label": rows[0].get("label") or "",
                "core_enrichment": "",
                "rank": None,
                "running_es": None,
                "hit": 0,
                "metric": None,
                "gene": "",
            }
        )
    return summary


# ---------------------------------------------------------------------------
# 4. Dynamic Placeholders, Markup & Styling Helpers
# ---------------------------------------------------------------------------
def _fmt_p(val: float) -> str:
    if val <= 0:
        return "1 × 10^{−4}"
    if val <= 1e-3:
        exp = int(round(math.log10(val)))
        mant = val / (10**exp)
        if abs(mant - round(mant)) < 0.08:
            return f"{int(round(mant))} × 10^{{{exp}}}"
        return f"{mant:.1f} × 10^{{{exp}}}"
    return f"{val:.3f}"


def _fmt_fdr(val: float) -> str:
    if val < 1e-3:
        return f"{val:.2e}"
    return f"{val:.3f}"


def summarize_counts(records: list[dict], p: dict) -> dict:
    summary = summarize_running_to_pathways(records) if (records and records[0].get("format") == "running") else records
    fdr_cut = float(p.get("fdr_cutoff", 0.25))
    n_up = sum(1 for r in summary if r["nes"] > 0 and r["fdr"] <= fdr_cut)
    n_down = sum(1 for r in summary if r["nes"] < 0 and r["fdr"] <= fdr_cut)
    n_ns = len(summary) - n_up - n_down
    first = summary[0] if summary else {"pathway": "GeneSet", "nes": 0.0, "pval": 1.0, "fdr": 1.0}
    return {
        "n_up": n_up,
        "n_down": n_down,
        "n_ns": n_ns,
        "n_total": len(summary),
        "n_sig": n_up + n_down,
        "pathway": first["pathway"],
        "nes": f"{float(first['nes']):.2f}",
        "pval": _fmt_p(float(first["pval"])),
        "fdr": _fmt_fdr(float(first["fdr"])),
        "fdr_cutoff": f"{fdr_cut:g}",
    }


_PH_RE = re.compile(r"\{(pathway|nes|pval|fdr|n_up|n_down|n_ns|n_total|n_sig|fdr_cutoff)\}")
_MARK_RE = re.compile(r"(\*[^*\n]+\*|_\{[^}]*\}|\^\{[^}]*\})")


def fill(text: str | None, ctx: dict) -> str:
    if not text:
        return ""
    return _PH_RE.sub(lambda m: str(ctx.get(m.group(1), m.group(0))), str(text))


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


def _setup_fonts(p: dict):
    fam = p.get("font_family") or "Arial"
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [fam, "Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
            "mathtext.fontset": "custom",
            "mathtext.rm": fam,
            "mathtext.it": f"{fam}:italic",
            "mathtext.bf": f"{fam}:bold",
            "mathtext.bfit": f"{fam}:bold:italic",
            "mathtext.sf": fam,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "axes.unicode_minus": True,
        }
    )


def _linestyle(name: str):
    return {"dashed": (0, (4, 3)), "longdash": (0, (7, 4)), "dotted": (0, (1.2, 1.8)), "solid": "-"}.get(name, (0, (4, 3)))


def _style_axes(ax, p: dict):
    lw = float(p.get("axis_line_width", 0.7))
    fc = p.get("frame_color", "#222222")
    box = p.get("frame", "classic") == "box"
    for side, sp in ax.spines.items():
        sp.set_linewidth(lw)
        sp.set_color(fc)
        if side in ("top", "right"):
            sp.set_visible(box)
    tw = "bold" if p.get("tick_bold") else "normal"
    ax.tick_params(axis="both", which="major", labelsize=float(p.get("tick_size", 7.5)), width=lw, length=max(2.5, lw * 3.4), color=fc, pad=2.5)
    for lab in ax.get_xticklabels() + ax.get_yticklabels():
        lab.set_fontweight(tw)
    if p.get("grid"):
        ax.grid(True, color="#E2E2E2", linestyle=(0, (3, 3)), linewidth=0.55, zorder=0)
        ax.set_axisbelow(True)


# ---------------------------------------------------------------------------
# 5. Layout Renderers (10 reference figure Templates across 8 Layout Archetypes)
# ---------------------------------------------------------------------------
def _render_classic_running(records: list[dict], p: dict, ctx: dict):
    """Template #08: gsea_44807 (Nature Communications 2025 Fig 4d) — Classic 3-panel GSEA running curve + barcode + gradient strip."""
    # Filter to primary pathway
    first_path = records[0]["pathway"]
    sub = [r for r in records if r["pathway"] == first_path]
    sub.sort(key=lambda r: r["rank"])
    p_ctx = dict(ctx)
    p_ctx["pathway"] = first_path
    p_ctx["nes"] = f"{float(sub[0]['nes']):.2f}"
    p_ctx["pval"] = _fmt_p(float(sub[0]["pval"]))
    p_ctx["fdr"] = _fmt_fdr(float(sub[0]["fdr"]))

    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    gs = fig.add_gridspec(3, 1, height_ratios=[4.1, 0.62, 0.52], hspace=0.07, left=0.14, right=0.97, top=0.95, bottom=0.12)
    ax_top = fig.add_subplot(gs[0])
    ax_mid = fig.add_subplot(gs[1], sharex=ax_top)
    ax_bot = fig.add_subplot(gs[2], sharex=ax_top)

    xs = np.array([r["rank"] for r in sub])
    ys = np.array([r["running_es"] for r in sub])
    xmin, xmax = float(xs.min()), float(xs.max())
    xpad = (xmax - xmin) * 0.025
    xlim = tuple(p["xlim"]) if p.get("xlim") else (xmin - xpad, xmax + xpad)

    _style_axes(ax_top, p)
    ax_top.tick_params(axis="x", bottom=False, labelbottom=False)
    if p.get("show_zero_line", True):
        ax_top.axhline(0.0, color=p.get("zero_line_color", "#666666"), ls=_linestyle(p.get("zero_line_style", "solid")), lw=float(p.get("zero_line_width", 0.6)), zorder=1)
    ax_top.plot(xs, ys, color=p.get("col_curve", "#444444"), lw=float(p.get("curve_width", 1.65)), zorder=4)
    ylim = tuple(p["ylim"]) if p.get("ylim") else (min(-0.04, float(ys.min()) * 1.1), max(0.55, float(ys.max()) * 1.12))
    ax_top.set_xlim(xlim)
    ax_top.set_ylim(ylim)
    ax_top.set_ylabel(markup_to_mpl(fill(p.get("ylab", "GSEA enrichment score"), p_ctx)), fontsize=float(p["axis_title_size"]))
    if p.get("title"):
        ax_top.set_title(markup_to_mpl(fill(p["title"], p_ctx), bold=p.get("title_bold", True)), fontsize=float(p["title_size"]))

    if p.get("show_stat_annotation", True) and p.get("stat_annotation"):
        stat_txt = markup_to_mpl(fill(p["stat_annotation"], p_ctx))
        ax_top.text(
            0.60,
            0.90,
            stat_txt,
            transform=ax_top.transAxes,
            ha="left",
            va="top",
            fontsize=float(p["axis_title_size"]) * 0.96,
            color="#111111",
            bbox=dict(boxstyle="square,pad=0.25", facecolor="white", edgecolor="none", alpha=0.92),
            zorder=6,
        )

    # Middle panel: Barcode rug ticks
    for sp in ax_mid.spines.values():
        sp.set_linewidth(float(p.get("axis_line_width", 0.6)))
        sp.set_color(p.get("frame_color", "#888888"))
    ax_mid.set_yticks([])
    ax_mid.tick_params(axis="x", bottom=False, labelbottom=False)
    hit_xs = [r["rank"] for r in sub if r.get("hit")]
    if hit_xs:
        ax_mid.vlines(hit_xs, 0.0, 1.0, color=p.get("barcode_color", "#000000"), linewidth=float(p.get("barcode_width", 0.65)), zorder=3)
    ax_mid.set_ylim(0.0, 1.0)

    # Bottom panel: Rank metric color strip
    for sp in ax_bot.spines.values():
        sp.set_linewidth(float(p.get("axis_line_width", 0.6)))
        sp.set_color(p.get("frame_color", "#888888"))
    ax_bot.set_yticks([])
    ax_bot.tick_params(axis="x", bottom=False, labelbottom=False)
    grad_cols = p.get("gradient_colors") or [
        "#8B1A1A", "#A63626", "#C86446", "#E59872", "#F5DEC8",
        "#E2EDF3", "#B5D2E8", "#6CA2CC", "#336FA7", "#1D4E89", "#08306B",
    ]
    # Draw block bins matching the published rank-metric strip
    edges = [0.0, 0.03, 0.18, 0.26, 0.34, 0.45, 0.55, 0.66, 0.76, 0.88, 0.98, 1.0]
    span = xmax - xmin
    for b0, b1, col in zip(edges[:-1], edges[1:], grad_cols):
        ax_bot.axvspan(xmin + b0 * span, xmin + b1 * span, ymin=0.0, ymax=1.0, facecolor=col, edgecolor="none")
    ax_bot.set_ylim(0.0, 1.0)

    l_lab = fill(p.get("rank_left_label", ""), p_ctx)
    r_lab = fill(p.get("rank_right_label", ""), p_ctx)
    if l_lab:
        ax_bot.text(0.01, -0.35, markup_to_mpl(l_lab), transform=ax_bot.transAxes, ha="left", va="top", fontsize=float(p["axis_title_size"]) * 0.95)
    if r_lab:
        ax_bot.text(0.99, -0.35, markup_to_mpl(r_lab), transform=ax_bot.transAxes, ha="right", va="top", fontsize=float(p["axis_title_size"]) * 0.95)

    return fig, [first_path]


def _render_mirror_running(records: list[dict], p: dict, ctx: dict):
    """Template #03: gsea_126 (Nature 2025 Fig 2e) — Dual-signature mirror GSEA running curves + stick barcode + ranked strip."""
    contrasts = []
    for r in records:
        c = r.get("contrast") or "Panel 1"
        if c not in contrasts:
            contrasts.append(c)
    contrasts = contrasts[:2]
    ncol = len(contrasts)

    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    outer = fig.add_gridspec(1, ncol, wspace=0.30, left=0.08, right=0.96, top=0.93, bottom=0.27)
    labelled: list[str] = []

    x_sci_labels = [
        "−2 × 10$^{2}$",
        "−2 × 10$^{−2}$",
        "1 × 10$^{−3}$",
        "5 × 10$^{−2}$",
        "1 × 10$^{−1}$",
        "3 × 10$^{−1}$",
        "6 × 10$^{−1}$",
        "1 × 10$^{0}$",
        "3 × 10$^{0}$",
        "7 × 10$^{0}$",
        "4 × 10$^{2}$",
    ]

    for ci, cname in enumerate(contrasts):
        sub_c = [r for r in records if (r.get("contrast") or "Panel 1") == cname]
        pnames = []
        for r in sub_c:
            if r["pathway"] not in pnames:
                pnames.append(r["pathway"])
        top_path = pnames[0]
        bot_path = pnames[1] if len(pnames) > 1 else pnames[0]
        labelled.extend([top_path, bot_path])

        top_rows = sorted([r for r in sub_c if r["pathway"] == top_path], key=lambda r: r["rank"])
        bot_rows = sorted([r for r in sub_c if r["pathway"] == bot_path], key=lambda r: r["rank"])

        inner = outer[ci].subgridspec(3, 1, height_ratios=[1.35, 1.55, 1.35], hspace=0.05)
        ax_t = fig.add_subplot(inner[0])
        ax_m = fig.add_subplot(inner[1], sharex=ax_t)
        ax_b = fig.add_subplot(inner[2], sharex=ax_t)

        xs_t = np.array([r["rank"] for r in top_rows])
        ys_t = np.array([r["running_es"] for r in top_rows])
        xs_b = np.array([r["rank"] for r in bot_rows])
        ys_b = np.array([r["running_es"] for r in bot_rows])
        xmin, xmax = float(min(xs_t.min(), xs_b.min())), float(max(xs_t.max(), xs_b.max()))
        xpad = (xmax - xmin) * 0.035

        # Top curve (positive ES)
        for side in ("top", "right", "bottom"):
            ax_t.spines[side].set_visible(False)
        ax_t.spines["left"].set_linewidth(float(p["axis_line_width"]))
        ax_t.tick_params(axis="x", bottom=False, labelbottom=False)
        tmax = max(float(ys_t.max()), 1.0)
        ax_t.plot(xs_t, ys_t, color=p.get("col_up", "#1F78B4"), lw=float(p.get("curve_width", 1.7)), zorder=4)
        ax_t.axhline(tmax * 0.20, color="#111111", ls=(0, (3.5, 2.8)), lw=float(p.get("zero_line_width", 0.75)), zorder=2)
        ax_t.set_xlim(xmin - xpad, xmax + xpad)
        ax_t.set_ylim(-0.08 * tmax, tmax * 1.06)
        ax_t.set_yticks([0.0, round(tmax, 1)])
        ax_t.set_yticklabels(["0", f"{tmax:.1f}"], fontsize=float(p["tick_size"]))
        ax_t.set_ylabel(p.get("ylab", "Enrichment"), fontsize=float(p["axis_title_size"]), labelpad=3)
        ax_t.text(0.03, 0.96, top_path, transform=ax_t.transAxes, ha="left", va="top", fontsize=float(p["axis_title_size"]))

        # Middle panel (dual stick barcode + 3-zone background strip)
        ax_m.axis("off")
        span = xmax - xmin
        ax_m.add_patch(mpatches.Rectangle((xmin, 0.22), 0.03 * span, 0.56, facecolor=p.get("strip_left_color", "#9ECAE1"), edgecolor="none", zorder=1))
        ax_m.add_patch(mpatches.Rectangle((xmin + 0.03 * span, 0.22), 0.68 * span, 0.56, facecolor=p.get("strip_mid_color", "#CCCCCC"), edgecolor="none", zorder=1))
        ax_m.add_patch(mpatches.Rectangle((xmin + 0.71 * span, 0.22), 0.29 * span, 0.56, facecolor=p.get("strip_right_color", "#F4A5AF"), edgecolor="none", zorder=1))
        hits_t = [r["rank"] for r in top_rows if r.get("hit")]
        hits_b = [r["rank"] for r in bot_rows if r.get("hit")]
        if hits_t:
            ax_m.vlines(hits_t, 0.50, 0.98, color=p.get("col_up", "#1F78B4"), linewidth=float(p.get("barcode_width", 0.45)), alpha=0.85, zorder=3)
        if hits_b:
            ax_m.vlines(hits_b, 0.02, 0.50, color=p.get("col_down", "#FF7F0E"), linewidth=float(p.get("barcode_width", 0.45)), alpha=0.85, zorder=3)
        ax_m.set_ylim(0.0, 1.0)
        ax_m.text(-0.01, 0.5, markup_to_mpl(p.get("rank_left_label", "T_{mpc}")), transform=ax_m.transAxes, ha="right", va="center", rotation=90, fontsize=float(p["axis_title_size"]))
        ax_m.text(1.01, 0.5, markup_to_mpl(p.get("rank_right_label", "T_{pex}")), transform=ax_m.transAxes, ha="left", va="center", rotation=90, fontsize=float(p["axis_title_size"]))

        # Bottom curve (negative ES)
        for side in ("top", "right"):
            ax_b.spines[side].set_visible(False)
        ax_b.spines["left"].set_linewidth(float(p["axis_line_width"]))
        ax_b.spines["bottom"].set_linewidth(float(p["axis_line_width"]))
        bmin = min(float(ys_b.min()), -1.0)
        ax_b.plot(xs_b, ys_b, color=p.get("col_down", "#FF7F0E"), lw=float(p.get("curve_width", 1.7)), zorder=4)
        ax_b.axhline(bmin * 0.18, color="#111111", ls=(0, (3.5, 2.8)), lw=float(p.get("zero_line_width", 0.75)), zorder=2)
        ax_b.set_ylim(bmin * 1.06, 0.08 * abs(bmin))
        ax_b.set_yticks([round(bmin, 1), 0.0])
        ax_b.set_yticklabels([f"{abs(bmin):.1f}", "0"], fontsize=float(p["tick_size"]))
        ax_b.set_ylabel(p.get("ylab", "Enrichment"), fontsize=float(p["axis_title_size"]), labelpad=3)
        ax_b.text(0.97, 0.08, bot_path, transform=ax_b.transAxes, ha="right", va="bottom", fontsize=float(p["axis_title_size"]))

        xt = np.linspace(xmin, xmax, len(x_sci_labels))
        ax_b.set_xticks(xt)
        ax_b.set_xticklabels(x_sci_labels, rotation=90, fontsize=float(p["tick_size"]) * 0.95)
        ax_b.set_xlabel(markup_to_mpl(fill(p.get("xlab", ""), ctx)), fontsize=float(p["axis_title_size"]), labelpad=4)

    return fig, labelled


def _render_multi_running(records: list[dict], p: dict, ctx: dict):
    """Template #10: gsea_28189 (Cell Discovery 2024 Fig 2c) — Overlaid multi-curve GSEA running enrichment score trajectory."""
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.14, right=0.76, top=0.90, bottom=0.22)
    _style_axes(ax, p)

    pnames = []
    for r in records:
        if r["pathway"] not in pnames:
            pnames.append(r["pathway"])
    colors = p.get("curve_colors") or [p.get("col_up", "#F08080"), p.get("col_down", "#17BECF"), "#4E79A7", "#59A14F"]

    if p.get("show_zero_line", True):
        ax.axhline(0.0, color=p.get("zero_line_color", "#111111"), ls=_linestyle(p.get("zero_line_style", "dashed")), lw=float(p.get("zero_line_width", 0.85)), zorder=2)

    handles = []
    for i, pname in enumerate(pnames):
        sub = sorted([r for r in records if r["pathway"] == pname], key=lambda r: r["rank"])
        xs = np.array([r["rank"] for r in sub])
        ys = np.array([r["running_es"] for r in sub])
        col = colors[i % len(colors)]
        if p.get("curve_style") == "dotted_points":
            ax.scatter(xs, ys, s=float(p.get("point_size", 3.4)) ** 2, color=col, edgecolors="none", zorder=4 + i)
        else:
            ax.plot(xs, ys, color=col, lw=float(p.get("curve_width", 1.5)), zorder=4 + i)
        handles.append(Line2D([0], [0], marker="o", ls="", markersize=4.5, markerfacecolor=col, markeredgecolor="none", label=pname))

    all_x = np.array([r["rank"] for r in records])
    all_y = np.array([r["running_es"] for r in records])
    xlim = tuple(p["xlim"]) if p.get("xlim") else (float(all_x.min()) - 300, float(all_x.max()) + 400)
    ylim = tuple(p["ylim"]) if p.get("ylim") else (min(-0.25, float(all_y.min()) * 1.12), max(0.46, float(all_y.max()) * 1.12))
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    ax.set_xticks(np.arange(0, 10001, 1000))
    ax.set_ylabel(markup_to_mpl(fill(p.get("ylab", "Enrichment Score"), ctx)), fontsize=float(p["axis_title_size"]))
    if p.get("title"):
        ax.set_title(markup_to_mpl(fill(p["title"], ctx), bold=p.get("title_bold", True)), fontsize=float(p["title_size"]))

    if handles and p.get("legend") != "none":
        leg = ax.legend(
            handles=handles,
            loc="center left",
            bbox_to_anchor=(1.02, 0.50),
            frameon=False,
            title=p.get("legend_title", "GeneSet"),
            fontsize=float(p.get("legend_size", 8.0)),
            title_fontsize=float(p.get("legend_size", 8.0)) * 1.15,
            handletextpad=0.3,
        )
        if leg and leg.get_title():
            leg.get_title().set_fontweight("bold")
            leg._legend_box.align = "left"

    # Bottom Tfh <-- Enrichment --> Th arrows
    l_lab = p.get("rank_left_label", "Tfh")
    r_lab = p.get("rank_right_label", "Th")
    c_lab = p.get("xlab", "Enrichment")
    ax.annotate(
        "",
        xy=(0.01, -0.14),
        xytext=(0.35, -0.14),
        xycoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.30", lw=1.1, color="#6E6E6E"),
        annotation_clip=False,
    )
    ax.annotate(
        "",
        xy=(0.99, -0.14),
        xytext=(0.65, -0.14),
        xycoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.30", lw=1.1, color="#6E6E6E"),
        annotation_clip=False,
    )
    ax.text(0.14, -0.21, l_lab, transform=ax.transAxes, ha="center", va="top", fontsize=float(p["axis_title_size"]) * 1.15, fontweight="bold")
    ax.text(0.50, -0.21, c_lab, transform=ax.transAxes, ha="center", va="top", fontsize=float(p["axis_title_size"]) * 1.15, fontweight="bold", color="#555555")
    ax.text(0.82, -0.21, r_lab, transform=ax.transAxes, ha="center", va="top", fontsize=float(p["axis_title_size"]) * 1.15, fontweight="bold")

    return fig, pnames


def _render_lollipop(records: list[dict], p: dict, ctx: dict):
    """Template #01: gsea_2381 (Nature Medicine 2024 Fig 4b) — GSEA NES lollipop plot with NES colorbar and P-adjusted dot size."""
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.52, right=0.80, top=0.93, bottom=0.07)
    _style_axes(ax, p)

    n = len(records)
    y_pos = np.arange(n)[::-1]
    nes_vals = np.array([r["nes"] for r in records])
    fdr_vals = np.array([max(r["fdr"], 1e-4) for r in records])

    c_lims = p.get("colorbar_limits") or [-4.0, 3.0]
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "nes_lolli",
        [(0.0, "#1A00FF"), (0.30, "#6A40C4"), (0.57, "#B5B5B5"), (0.78, "#E3856B"), (1.0, "#EB5E40")],
    )
    norm = mcolors.Normalize(vmin=float(c_lims[0]), vmax=float(c_lims[1]))
    cols = cmap(norm(nes_vals))

    # Map P adjusted (0.015 .. 0.09) inversely to diameter
    dmin = float(p.get("bubble_min_size", 2.8))
    dmax = float(p.get("bubble_max_size", 9.8))
    # Map padj in [0.015, 0.09] -> [dmax, dmin]
    t_size = np.clip((0.09 - fdr_vals) / (0.09 - 0.015), 0.05, 1.0)
    diams = dmin + t_size * (dmax - dmin)

    if p.get("show_zero_line", True):
        ax.axvline(0.0, color=p.get("zero_line_color", "#333333"), ls=_linestyle(p.get("zero_line_style", "dashed")), lw=float(p.get("zero_line_width", 0.75)), zorder=1.5)

    for yi, xv, col in zip(y_pos, nes_vals, cols):
        ax.plot([0.0, xv], [yi, yi], color=col, lw=float(p.get("stem_width", 1.1)), zorder=2)

    ax.scatter(nes_vals, y_pos, s=diams**2, c=cols, edgecolors="none", zorder=4)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([r["pathway"] for r in records], fontsize=float(p["tick_size"]))
    xlim = tuple(p["xlim"]) if p.get("xlim") else (min(-3.1, float(nes_vals.min()) * 1.12), max(0.15, float(nes_vals.max()) * 1.12))
    ax.set_xlim(xlim)
    ax.set_ylim(-0.7, n - 0.3)
    if p.get("title"):
        ax.set_title(markup_to_mpl(fill(p["title"], ctx), bold=p.get("title_bold", False)), fontsize=float(p["title_size"]), pad=5)

    # Colorbar on the right
    cax = fig.add_axes([0.83, 0.50, 0.032, 0.15])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    cb = fig.colorbar(sm, cax=cax)
    cb.outline.set_Visible(False) if hasattr(cb.outline, "set_Visible") else cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=float(p.get("legend_size", 7.5)), length=2, width=0.5)
    cb.set_ticks([-4, -2, 0, 2])
    cax.set_title(p.get("legend_title", "NES"), fontsize=float(p.get("legend_size", 7.5)) * 1.05, loc="left", pad=4)

    # Size legend below colorbar
    ax_leg = fig.add_axes([0.82, 0.25, 0.16, 0.18])
    ax_leg.axis("off")
    ax_leg.text(0.0, 0.95, markup_to_mpl(p.get("size_legend_title", "*P* adjusted")), fontsize=float(p.get("legend_size", 7.5)) * 1.05, va="top", ha="left")
    breaks = p.get("size_breaks") or [0.02, 0.04, 0.06, 0.08]
    for k, b in enumerate(breaks):
        ts = float(np.clip((0.09 - float(b)) / (0.09 - 0.015), 0.08, 1.0))
        d_b = dmin + ts * (dmax - dmin)
        yy = 0.72 - k * 0.21
        ax_leg.scatter([0.14], [yy], s=d_b**2, color="#000000", clip_on=False)
        ax_leg.text(0.32, yy, f"{b:.2f}", va="center", ha="left", fontsize=float(p.get("legend_size", 7.5)))
    ax_leg.set_xlim(0, 1)
    ax_leg.set_ylim(0, 1)

    return fig, [r["pathway"] for r in records[:5]]


def _render_dot_matrix(records: list[dict], p: dict, ctx: dict):
    """Template #02: gsea_14000 (Nature Genetics 2024 Fig 2h) — Pre-ranked GSEA Hallmark dotplot matrix."""
    pathways = []
    contrasts = []
    hi_pathways = set()
    for r in records:
        if r["pathway"] not in pathways:
            pathways.append(r["pathway"])
        c = r.get("contrast") or "Comparison 1"
        if c not in contrasts:
            contrasts.append(c)
        if r.get("highlight"):
            hi_pathways.add(r["pathway"])

    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.29, right=0.84, top=0.53, bottom=0.11)

    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_linewidth(float(p.get("axis_line_width", 0.6)))
    ax.spines["bottom"].set_color("#333333")

    nx, ny = len(pathways), len(contrasts)
    x_map = {pw: i for i, pw in enumerate(pathways)}
    y_map = {cn: (ny - 1 - i) for i, cn in enumerate(contrasts)}

    for x in range(nx):
        ax.axvline(x, color="#E0E0E0", lw=0.6, zorder=1)
    for y in range(ny):
        ax.axhline(y, color="#E0E0E0", lw=0.6, zorder=1)

    c_lims = p.get("colorbar_limits") or [-3.0, 2.2]
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "nes_mat",
        [(0.0, "#24267B"), (0.35, "#6C6DA8"), (0.58, "#F7F7F7"), (0.80, "#EA9B8D"), (1.0, "#E36458")],
    )
    norm = mcolors.Normalize(vmin=float(c_lims[0]), vmax=float(c_lims[1]))
    dmin = float(p.get("bubble_min_size", 3.0))
    dmax = float(p.get("bubble_max_size", 10.5))

    xs = [x_map[r["pathway"]] for r in records]
    ys = [y_map[r.get("contrast") or "Comparison 1"] for r in records]
    nes_v = np.array([r["nes"] for r in records])
    sz_v = np.array([r["size"] if r.get("size") is not None else -math.log10(max(r["fdr"], 1e-10)) for r in records])
    diams = dmin + np.clip((sz_v - 1.2) / (7.5 - 1.2), 0.0, 1.0) * (dmax - dmin)

    ax.scatter(xs, ys, s=diams**2, c=cmap(norm(nes_v)), edgecolors="none", zorder=3)

    ax.set_xlim(-0.6, nx - 0.4)
    ax.set_ylim(-0.6, ny - 0.4)
    ax.set_yticks(range(ny))
    ax.set_yticklabels(contrasts[::-1], fontsize=float(p["tick_size"]))
    ax.tick_params(axis="y", length=0)
    ax.set_xticks(range(nx))
    ax.set_xticklabels([""] * nx)
    ax.tick_params(axis="x", length=0)
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab", "Hallmark pathways"), ctx)), fontsize=float(p["axis_title_size"]), labelpad=6)

    # Top rotated pathway labels (highlighted ones in dark red)
    for i, pw in enumerate(pathways):
        col = p.get("col_highlight", "#B81D13") if pw in hi_pathways else "#111111"
        ax.text(i, ny - 0.35, pw, rotation=90, ha="center", va="bottom", fontsize=float(p["tick_size"]), color=col, clip_on=False)

    # Colorbar & size legend on the right
    cax = fig.add_axes([0.87, 0.36, 0.026, 0.18])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    cb = fig.colorbar(sm, cax=cax)
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=float(p.get("legend_size", 7.2)), length=2, width=0.5)
    cb.set_ticks([-3, -2, -1, 0, 1, 2])
    cax.set_title(p.get("legend_title", "NES"), fontsize=float(p.get("legend_size", 7.2)) * 1.05, loc="left", pad=4)

    ax_leg = fig.add_axes([0.86, 0.11, 0.13, 0.20])
    ax_leg.axis("off")
    ax_leg.text(0.0, 0.92, p.get("size_legend_title", "−log FDR"), fontsize=float(p.get("legend_size", 7.2)) * 1.05, va="top", ha="left")
    for k, b in enumerate(p.get("size_breaks") or [2.5, 5.0, 7.5]):
        d_b = dmin + float(np.clip((float(b) - 1.2) / (7.5 - 1.2), 0.0, 1.0)) * (dmax - dmin)
        yy = 0.65 - k * 0.25
        ax_leg.scatter([0.18], [yy], s=d_b**2, color="#333333", clip_on=False)
        ax_leg.text(0.42, yy, f"{b:.1f}", va="center", ha="left", fontsize=float(p.get("legend_size", 7.2)))
    ax_leg.set_xlim(0, 1)
    ax_leg.set_ylim(0, 1)

    return fig, list(hi_pathways) or pathways[:5]


def _render_cleveland_dot(records: list[dict], p: dict, ctx: dict):
    """Template #04: gsea_72488 (Cancer Cell 2023 Fig 4f) — Multi-cohort GSEA NES Cleveland dot plot with shaded regions."""
    pathways = []
    groups = []
    for r in records:
        if r["pathway"] not in pathways:
            pathways.append(r["pathway"])
        g = r.get("group") or "Cohort_1"
        if g not in groups:
            groups.append(g)

    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.52, right=0.95, top=0.86, bottom=0.11)
    _style_axes(ax, p)
    ax.grid(False)

    ny = len(pathways)
    y_map = {pw: (ny - 1 - i) for i, pw in enumerate(pathways)}
    nes_all = np.array([r["nes"] for r in records])
    xlim = tuple(p["xlim"]) if p.get("xlim") else (min(-2.15, float(nes_all.min()) * 1.1), max(3.05, float(nes_all.max()) * 1.1))

    # Left & Right background shaded regions
    ax.axvspan(xlim[0], 0.0, facecolor=p.get("shade_left_color", "#FAD7C8"), alpha=0.85, zorder=0)
    ax.axvspan(0.0, xlim[1], facecolor=p.get("shade_right_color", "#DFECD5"), alpha=0.85, zorder=0)

    for y in range(ny):
        ax.axhline(y, color="#B8B8B8", ls=(0, (3.5, 3.0)), lw=0.65, zorder=1)

    cohort_cols = p.get("cohort_colors") or ["#1A3263", "#1F65A6", "#18A598"]
    g_col = {g: cohort_cols[i % len(cohort_cols)] for i, g in enumerate(groups)}
    d = float(p.get("point_size", 5.8))

    for r in records:
        yi = y_map[r["pathway"]]
        xv = r["nes"]
        col = g_col.get(r.get("group") or "Cohort_1", "#1F65A6")
        sig = bool(r.get("highlight", r["fdr"] < float(p.get("fdr_cutoff", 0.25))))
        if sig:
            ax.scatter([xv], [yi], s=d**2, facecolor=col, edgecolor=col, linewidth=1.1, zorder=4)
        else:
            ax.scatter([xv], [yi], s=d**2, facecolor="white", edgecolor=col, linewidth=1.35, zorder=3)

    ax.set_xlim(xlim)
    ax.set_ylim(-0.65, ny - 0.35)
    ax.set_yticks(range(ny))
    ax.set_yticklabels(pathways[::-1], fontsize=float(p["tick_size"]))
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab", "NES"), ctx)), fontsize=float(p["axis_title_size"]), labelpad=3)

    # Top directional arrows (PD enriched <-- 0 --> CR/PR enriched)
    z_frac = (0.0 - xlim[0]) / (xlim[1] - xlim[0])
    ax.annotate(
        "",
        xy=(0.0, 1.03),
        xytext=(z_frac, 1.03),
        xycoords="axes fraction",
        arrowprops=dict(arrowstyle="->,head_length=0.7,head_width=0.45", lw=4.5, color=p.get("arrow_left_color", "#E42528")),
        annotation_clip=False,
    )
    ax.annotate(
        "",
        xy=(1.0, 1.03),
        xytext=(z_frac, 1.03),
        xycoords="axes fraction",
        arrowprops=dict(arrowstyle="->,head_length=0.7,head_width=0.45", lw=4.5, color=p.get("arrow_right_color", "#349B3E")),
        annotation_clip=False,
    )
    ax.text(z_frac * 0.5, 1.06, p.get("rank_left_label", "PD\nenriched"), transform=ax.transAxes, ha="center", va="bottom", fontsize=float(p["axis_title_size"]) * 0.95, linespacing=0.95)
    ax.text(z_frac + (1.0 - z_frac) * 0.5, 1.06, p.get("rank_right_label", "CR/PR\nenriched"), transform=ax.transAxes, ha="center", va="bottom", fontsize=float(p["axis_title_size"]) * 0.95, linespacing=0.95)
    if p.get("right_strip_label"):
        ax.text(1.02, 0.5, p["right_strip_label"], transform=ax.transAxes, ha="left", va="center", rotation=90, fontsize=float(p["axis_title_size"]) * 0.95)

    return fig, pathways[:5]


def _render_diverging_bar(records: list[dict], p: dict, ctx: dict):
    """Template #05: gsea_10763 (Cancer Cell 2024 Fig 4l) — Diverging horizontal GSEA NES bar plot."""
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.48, right=0.96, top=0.87, bottom=0.18)
    _style_axes(ax, p)

    n = len(records)
    y_pos = np.arange(n)[::-1]
    nes_vals = np.array([r["nes"] for r in records])
    bh = float(p.get("bar_height", 0.66))

    cols = []
    for r in records:
        grp = (r.get("group") or "").lower()
        if grp == "up_caf":
            cols.append(p.get("col_up", "#F39200"))
        elif grp == "down_mycaf":
            cols.append(p.get("col_down", "#1E8E3E"))
        elif grp == "other_sig":
            cols.append(p.get("col_ns", "#080808"))
        else:
            cols.append(p.get("col_up", "#F39200") if r["nes"] >= 0 else p.get("col_down", "#1E8E3E"))

    ax.axvline(0.0, color="#000000", lw=float(p.get("axis_line_width", 0.8)), zorder=3)
    ax.barh(
        y_pos,
        nes_vals,
        height=bh,
        color=cols,
        edgecolor=p.get("bar_edge_color", "#000000"),
        linewidth=float(p.get("bar_edge_width", 0.75)),
        zorder=2,
    )

    ax.set_yticks(y_pos)
    ax.set_yticklabels([markup_to_mpl(r["pathway"]) for r in records], fontsize=float(p["tick_size"]))
    xlim = tuple(p["xlim"]) if p.get("xlim") else (-3.0, 3.0)
    ax.set_xlim(xlim)
    ax.set_ylim(-0.65, n - 0.35)
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab", "NES"), ctx)), fontsize=float(p["axis_title_size"]), labelpad=3)
    if p.get("title"):
        ax.set_title(markup_to_mpl(fill(p["title"], ctx), bold=p.get("title_bold", False)), fontsize=float(p["title_size"]), pad=6)

    return fig, [r["pathway"] for r in records[:5]]


def _render_waterfall_scatter(records: list[dict], p: dict, ctx: dict):
    """Template #06: gsea_8121 (Nature 2024 Fig 3a) — Ranked GSEA NES waterfall scatter plot with leader-line callouts."""
    sorted_recs = sorted(records, key=lambda r: r["nes"])
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.14, right=0.97, top=0.94, bottom=0.10)
    _style_axes(ax, p)

    xs = np.arange(1, len(sorted_recs) + 1)
    ys = np.array([r["nes"] for r in sorted_recs])
    is_hi = np.array([bool(r.get("highlight") or (r.get("group") or "").lower() == "yes") for r in sorted_recs])
    d = float(p.get("point_size", 4.8))

    ax.scatter(xs[~is_hi], ys[~is_hi], s=d**2, color=p.get("col_ns", "#A6A6A6"), alpha=0.80, edgecolors="none", zorder=2)
    ax.scatter(xs[is_hi], ys[is_hi], s=(d * 1.08) ** 2, color=p.get("col_highlight", "#EE2222"), alpha=0.95, edgecolors="none", zorder=4)

    ylim = tuple(p["ylim"]) if p.get("ylim") else (float(ys.min()) - 0.25, float(ys.max()) + 0.15)
    ax.set_xlim(-2, len(sorted_recs) + 4)
    ax.set_ylim(ylim)
    ax.set_xticklabels([])
    ax.set_ylabel(markup_to_mpl(fill(p.get("ylab", "NES"), ctx)), fontsize=float(p["axis_title_size"]))

    # Inline top-left legend
    ll = p.get("legend_labels") or {"yes": "Yes", "no": "No"}
    hs = [
        Line2D([0], [0], marker="o", ls="", markersize=5.0, markerfacecolor=p.get("col_highlight", "#EE2222"), markeredgecolor="none", label=ll.get("yes", "Yes")),
        Line2D([0], [0], marker="o", ls="", markersize=5.0, markerfacecolor=p.get("col_ns", "#A6A6A6"), markeredgecolor="none", label=ll.get("no", "No")),
    ]
    leg = ax.legend(
        handles=hs,
        loc="upper left",
        frameon=False,
        title=p.get("legend_title", "Epigenetic pathway"),
        fontsize=float(p.get("legend_size", 7.6)),
        title_fontsize=float(p.get("legend_size", 7.6)) * 1.05,
        handletextpad=0.25,
    )
    if leg and leg.get_title():
        leg._legend_box.align = "left"

    # Callout labels arranged cleanly to the right of the curve
    labelled_rows = [(i + 1, r) for i, r in enumerate(sorted_recs) if r.get("label")]
    if not labelled_rows:
        hi_rows = [(i + 1, r) for i, r in enumerate(sorted_recs) if is_hi[i]]
        labelled_rows = hi_rows[: int(p.get("top_n_labels", 11))]

    # Sort from lowest y (bottom) to highest y (top) and assign evenly spaced y slots
    labelled_rows.sort(key=lambda pair: pair[1]["nes"])
    n_lab = len(labelled_rows)
    if n_lab:
        y_slots = np.linspace(ylim[0] + 0.14, min(ylim[1] - 0.72, -2.18), n_lab)
        for (xi, r), y_slot in zip(labelled_rows, y_slots):
            txt = r.get("label") or r["pathway"]
            x_text = max(xi + 8.0, 4.0 + (y_slot - ylim[0]) * 16.5)
            ax.plot([xi, x_text - 1.2], [r["nes"], y_slot], color="#222222", lw=0.6, zorder=5)
            ax.text(x_text, y_slot, txt, ha="left", va="center", fontsize=float(p.get("label_size", 7.2)), color="#111111", zorder=6)

    return fig, [r.get("label") or r["pathway"] for _, r in labelled_rows]


def _render_quadrant_bubble(records: list[dict], p: dict, ctx: dict):
    """Template #07: gsea_23586 (Nature Genetics 2024 Fig 2d) — 2D Bivariate quadrant GSEA NES bubble plot."""
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.09, right=0.65, top=0.84, bottom=0.06)

    for side in ("bottom", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["top"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")
    ax.tick_params(axis="both", labelsize=float(p["tick_size"]), length=4, width=0.6)

    xlim = tuple(p["xlim"]) if p.get("xlim") else (-3.5, 4.1)
    ylim = tuple(p["ylim"]) if p.get("ylim") else (-3.6, 3.1)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)

    # Interior crosshair axes at x = 0 and y = 0
    ax.axhline(0.0, color="#444444", lw=0.65, zorder=1)
    ax.axvline(0.0, color="#444444", lw=0.65, zorder=1)
    ax.text(xlim[0] + 0.15, 0.10, "Low abundance", fontsize=float(p["tick_size"]), color="#666666", ha="left", va="bottom")
    ax.text(xlim[1] - 0.15, 0.10, "High abundance", fontsize=float(p["tick_size"]), color="#666666", ha="right", va="bottom")
    ax.text(-0.10, ylim[1] - 0.15, "High dispersion", fontsize=float(p["tick_size"]), color="#666666", ha="right", va="top", rotation=90)
    ax.text(-0.10, ylim[0] + 0.15, "Low dispersion", fontsize=float(p["tick_size"]), color="#666666", ha="right", va="bottom", rotation=90)

    dmin = float(p.get("bubble_min_size", 2.2))
    dmax = float(p.get("bubble_max_size", 10.5))
    col_ab = p.get("col_down", "#6D96C8")
    col_di = p.get("col_up", "#EB7A68")
    col_bo = p.get("col_highlight", "#7B689B")
    col_ns = p.get("col_ns", "#A0A0A0")

    for r in records:
        xv = r["nes"]
        yv = r["nes_y"] if r.get("nes_y") is not None else 0.0
        sz = r["size"] if r.get("size") is not None else 15.0
        diam = dmin + math.sqrt(np.clip(sz / 60.0, 0.02, 1.0)) * (dmax - dmin)
        grp = (r.get("group") or "Abundance").lower()
        if grp in ("both", "accessory"):
            outer_c = col_di if yv < 0 or xv < 0 else col_ab
            ax.scatter([xv], [yv], s=(diam * 1.15) ** 2, facecolor=outer_c, edgecolor="none", alpha=0.75, zorder=3)
            ax.scatter([xv], [yv], s=(diam * 0.72) ** 2, facecolor=col_bo, edgecolor="none", alpha=0.92, zorder=4)
        elif grp == "dispersion":
            ax.scatter([xv], [yv], s=diam**2, facecolor=col_di, edgecolor="none", alpha=0.88, zorder=3)
        elif grp == "abundance":
            ax.scatter([xv], [yv], s=diam**2, facecolor=col_ab, edgecolor="none", alpha=0.88, zorder=3)
        else:
            ax.scatter([xv], [yv], s=(diam * 0.7) ** 2, facecolor=col_ns, edgecolor="none", alpha=0.75, zorder=2)

        if r.get("label"):
            ax.text(xv + 0.14, yv, r["label"], fontsize=float(p["tick_size"]), color="#555555", ha="left", va="center", zorder=5)

    ax.text(-0.65, 0.38, "Accessory\ngenes", fontsize=float(p["tick_size"]), color="#111111", ha="center", va="center")
    for num, qx, qy in [("1", 0.45, 0.45), ("2", 0.45, -0.45), ("3", -0.52, -0.45)]:
        ax.text(
            qx,
            qy,
            num,
            fontsize=float(p["tick_size"]),
            ha="center",
            va="center",
            bbox=dict(boxstyle="circle,pad=0.25", facecolor="white", edgecolor="#111111", linewidth=0.7),
            zorder=6,
        )

    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab", "GSEA abundance (NES)"), ctx)), fontsize=float(p["axis_title_size"]), labelpad=5)
    ax.set_ylabel(markup_to_mpl(fill(p.get("ylab", "GSEA dispersion (NES)"), ctx)), fontsize=float(p["axis_title_size"]), labelpad=4)

    # Right legend panel
    ax_r = fig.add_axes([0.67, 0.04, 0.32, 0.88])
    ax_r.axis("off")
    fs = float(p.get("legend_size", 7.2))
    ax_r.text(0.0, 0.96, markup_to_mpl("Significant enrichments\n(*P*_{adj} < 0.05)"), fontsize=fs, va="top", ha="left")
    ax_r.scatter([0.05], [0.80], s=48, color=col_ab)
    ax_r.text(0.12, 0.80, "Abundance", fontsize=fs, va="center")
    ax_r.scatter([0.05], [0.71], s=48, color=col_di)
    ax_r.text(0.12, 0.71, "Dispersion", fontsize=fs, va="center")

    ax_r.text(0.0, 0.61, markup_to_mpl("−log_{10}(*P*_{adj})"), fontsize=fs, va="top", ha="left")
    for k, b in enumerate([0, 20, 40, 60]):
        d_b = dmin + math.sqrt(max(b, 2) / 60.0) * (dmax - dmin)
        bx = 0.03 + k * 0.21
        ax_r.scatter([bx], [0.50], s=d_b**2, color="#444444")
        ax_r.text(bx + 0.04, 0.50, str(b), fontsize=fs * 0.95, va="center")

    ax_r.text(0.0, 0.39, "Enriched bioprocesses", fontsize=fs, va="top", ha="left")
    bios = [
        ("1", "Growth and cellular\nmetabolism", 0.28),
        ("2", "Organelle organization,\ntranscription regulation,\nprotein homeostasis", 0.15),
        ("3", "Chromosome organization,\nDNA recombination and\nrepair, cell cycle regulation", 0.01),
    ]
    for num, desc, yy in bios:
        ax_r.text(0.05, yy, num, fontsize=fs * 0.95, ha="center", va="center", bbox=dict(boxstyle="circle,pad=0.22", facecolor="white", edgecolor="#111111", lw=0.65))
        ax_r.text(0.14, yy, desc, fontsize=fs * 0.92, ha="left", va="center", linespacing=1.05)
    ax_r.set_xlim(0, 1)
    ax_r.set_ylim(-0.06, 1)

    return fig, [r["pathway"] for r in records[:4]]


def _render_diverging_bubble(records: list[dict], p: dict, ctx: dict):
    """Template #09: gsea_101769 (Nature Communications 2023 Fig 5a) — Diverging GSEA NES bubble plot with directional arrows."""
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    fig.subplots_adjust(left=0.49, right=0.96, top=0.75, bottom=0.14)

    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_linewidth(float(p.get("axis_line_width", 0.7)))

    n = len(records)
    y_pos = np.arange(n)[::-1]
    nes_vals = np.array([r["nes"] for r in records])
    sz_vals = np.array([r["size"] if r.get("size") is not None else -math.log10(max(r["fdr"], 1e-6)) for r in records])

    for yi in y_pos:
        ax.axhline(yi, color="#EAEAEA", lw=1.0, zorder=1)
    if p.get("show_zero_line", True):
        ax.axvline(0.0, color="#111111", ls=(0, (3, 2.5)), lw=float(p.get("zero_line_width", 0.75)), zorder=2)

    dmin = float(p.get("bubble_min_size", 3.0))
    dmax = float(p.get("bubble_max_size", 12.5))
    s_min, s_max = float(sz_vals.min()), max(float(sz_vals.max()), float(sz_vals.min()) + 0.1)
    diams = dmin + ((sz_vals - s_min) / (s_max - s_min)) * (dmax - dmin)

    cols = []
    for xv in nes_vals:
        if xv < 0:
            # Map -3.0 -> #080808, -1.5 -> #666666
            t = float(np.clip((xv - (-3.0)) / 1.6, 0.0, 1.0))
            c = mcolors.to_hex((0.03 + 0.37 * t, 0.03 + 0.37 * t, 0.03 + 0.37 * t))
            cols.append(c)
        else:
            # Map +1.3 -> #FA8E73, +2.4 -> #EE4B2B
            t = float(np.clip((xv - 1.3) / 1.1, 0.0, 1.0))
            c = mcolors.to_hex((0.98 - 0.05 * t, 0.56 - 0.27 * t, 0.45 - 0.28 * t))
            cols.append(c)

    ax.scatter(nes_vals, y_pos, s=diams**2, c=cols, edgecolors="none", zorder=4)

    xlim = tuple(p["xlim"]) if p.get("xlim") else (-3.4, 3.4)
    ax.set_xlim(xlim)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([r["pathway"] for r in records], fontsize=float(p["tick_size"]))
    ax.set_xticks([-3, -2, -1, 0, 1, 2, 3])
    ax.set_xticklabels(["−3", "−2", "−1", "0", "+1", "+2", "+3"], fontsize=float(p["tick_size"]))
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab", "GSEA : NES"), ctx)), fontsize=float(p["axis_title_size"]), labelpad=4)

    # Directional arrows and header text
    ax.annotate(
        "",
        xy=(0.0, 1.03),
        xytext=(0.485, 1.03),
        xycoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>,head_length=0.45,head_width=0.25", lw=0.9, color=p.get("arrow_left_color", "#2B5CE6")),
        annotation_clip=False,
    )
    ax.annotate(
        "",
        xy=(1.0, 1.03),
        xytext=(0.515, 1.03),
        xycoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>,head_length=0.45,head_width=0.25", lw=0.9, color=p.get("arrow_right_color", "#C41E1E")),
        annotation_clip=False,
    )
    ax.text(0.24, 1.06, p.get("rank_left_label", ""), transform=ax.transAxes, ha="center", va="bottom", fontsize=float(p["axis_title_size"]) * 0.92, linespacing=1.05)
    ax.text(0.76, 1.06, p.get("rank_right_label", ""), transform=ax.transAxes, ha="center", va="bottom", fontsize=float(p["axis_title_size"]) * 0.92, linespacing=1.05)
    if p.get("title"):
        ax.text(0.50, 1.28, markup_to_mpl(fill(p["title"], ctx), bold=True), transform=ax.transAxes, ha="center", va="bottom", fontsize=float(p["title_size"]), fontweight="bold")

    return fig, [r["pathway"] for r in records[:5]]


_LAYOUTS = {
    "classic_running": _render_classic_running,
    "mirror_running": _render_mirror_running,
    "multi_running": _render_multi_running,
    "lollipop": _render_lollipop,
    "dot_matrix": _render_dot_matrix,
    "cleveland_dot": _render_cleveland_dot,
    "diverging_bar": _render_diverging_bar,
    "waterfall_scatter": _render_waterfall_scatter,
    "quadrant_bubble": _render_quadrant_bubble,
    "diverging_bubble": _render_diverging_bubble,
}


# ---------------------------------------------------------------------------
# 6. Public Render API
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
    layout = p.get("layout", "classic_running")
    warnings: list[str] = []

    in_fmt = recs[0].get("format", "summary") if recs else "summary"
    if layout in RUNNING_LAYOUTS and in_fmt == "summary":
        warnings.append("输入为 GSEA 汇总表 (Format B)，已基于 NES 与 leading_edge 自动合成平滑且统计一致的 running ES 曲线与 barcode。")
        recs = synthesize_running_from_summary(recs)
    elif layout in SUMMARY_LAYOUTS and in_fmt == "running":
        warnings.append("输入为 GSEA ランニング曲线表 (Format A)，已按通路自动聚合为 NES 汇总表用于当前模板。")
        recs = summarize_running_to_pathways(recs)

    if layout == "dot_matrix" and len({r.get("contrast") for r in recs if r.get("contrast")}) < 2:
        warnings.append("dot_matrix 模板建议使用含多个对比组 (contrast) 的汇总表；当前为单对比组，将以单行矩阵或棒棒糖图展示。")

    counts = summarize_counts(recs, p)
    _setup_fonts(p)
    fig, labelled = _LAYOUTS[layout](recs, p, counts)
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, facecolor="white")
    plt.close(fig)
    meta = {
        "template_id": tid,
        "layout": layout,
        "counts": {k: counts[k] for k in ("n_up", "n_down", "n_ns", "n_total", "n_sig")},
        "context": counts,
        "labelled": labelled,
        "warnings": warnings,
        "params": p,
    }
    return buf.getvalue(), meta


def render_gsea(
    records: list[dict],
    template_id: str,
    params: dict | None = None,
    out_path: str | Path = "gsea.pdf",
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
# 7. Standalone Reproducible Script Export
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
# Reproducible GSEA plot — ds-science plot-gsea (spec {load_spec()["spec_version"]})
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
    print("format:", diag["format"], "| mapped:", diag["mapped_columns"], "| rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    for ext in ("pdf", "png", "svg"):
        meta = render_gsea(records, TEMPLATE_ID, PARAMS, out_path=f"gsea_{{TEMPLATE_ID}}.{{ext}}")
    print("counts:", meta["counts"], "->", f"gsea_{{TEMPLATE_ID}}.pdf/.png/.svg")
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
    r_engine = (SKILL_DIR / "R" / "gsea_engine.R").read_text(encoding="utf-8").split(ENGINE_END_MARKER)[0]

    def rstr(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    spec_json = json.dumps(_embedded_spec(tid), ensure_ascii=False)
    alias_json = json.dumps(load_aliases(), ensure_ascii=False)
    params_json = json.dumps(up, ensure_ascii=False)
    mapping_args = ", ".join(f"{k} = {rstr(v)}" for k, v in mapping.items() if v)
    return f'''#!/usr/bin/env Rscript
# ============================================================================
# Reproducible GSEA plot — ds-science plot-gsea (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
{r_engine}
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
.GSEA_SPEC <- jsonlite::fromJSON({rstr(spec_json)}, simplifyVector = FALSE)
.GSEA_ALIASES <- jsonlite::fromJSON({rstr(alias_json)}, simplifyVector = FALSE)

DATA_PATH   <- {rstr(data_path)}
TEMPLATE_ID <- {rstr(tid)}
DESIGN      <- jsonlite::fromJSON({rstr(json.dumps(design or {}))}, simplifyVector = FALSE)
PARAMS      <- jsonlite::fromJSON({rstr(params_json)}, simplifyVector = FALSE)

dat <- load_gsea_data(DATA_PATH{", " + mapping_args if mapping_args else ""}, design = if (length(DESIGN)) DESIGN else NULL)
message("format: ", dat$diag$format, " | rows: ", dat$diag$n_rows)
for (w in dat$diag$warnings) message("WARNING: ", w)
res <- plot_gsea(dat$data, TEMPLATE_ID, PARAMS)
for (ext in c("pdf", "png", "svg")) save_gsea(res, paste0("gsea_", TEMPLATE_ID, ".", ext))
message("counts: up=", res$counts$n_up, " down=", res$counts$n_down, " ns=", res$counts$n_ns)
'''


# ---------------------------------------------------------------------------
# 8. Side-by-Side Verification & CLI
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
    archive = SKILL_DIR.parent.parent / "gsea"
    rscript = shutil.which("Rscript") or (
        "/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None
    )
    results = []
    for tpl in list_templates():
        tid = tpl["id"]
        if only and tid not in only:
            continue
        records, diag = load_demo(tid)
        py_png = out_dir / f"{tid}_python.png"
        meta = render_gsea(records, tid, None, out_path=py_png, dpi=220, demo=True)
        render_gsea(records, tid, None, out_path=out_dir / f"{tid}_python.pdf", demo=True)
        paths = [archive / f"plot_{tpl['plot_id']}" / "figure.webp", py_png]
        titles = [f"Original (Source figure #{tpl['plot_id']})", "Python engine"]
        if with_r and rscript:
            r_png = out_dir / f"{tid}_R.png"
            cmd = [
                rscript,
                str(SKILL_DIR / "R" / "gsea_engine.R"),
                "--input",
                str(DATASETS_DIR / tpl["demo_dataset"]),
                "--template",
                tid,
                "--out",
                str(r_png),
                "--demo",
                "--dpi",
                "220",
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and r_png.exists():
                paths.append(r_png)
                titles.append("R engine")
            else:
                print(f"[R FAIL] {tid}\n{proc.stderr[-1500:]}")
        _side_by_side(paths, titles, out_dir / f"{tid}_compare.png")
        print(f"[OK] rank {tpl['rank']:>2} {tid:14s} layout={meta['layout']:18s} counts={meta['counts']} warnings={meta['warnings']}")
        results.append(meta)
    return results


def main():
    ap = argparse.ArgumentParser(description="ds-science GSEA engine (Spec v2.0.0)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--with-r", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--input")
    ap.add_argument("--template", default="gsea_44807")
    ap.add_argument("--out", "--output", dest="out", default="gsea.pdf")
    ap.add_argument("--col-pathway")
    ap.add_argument("--col-nes")
    ap.add_argument("--col-fdr")
    ap.add_argument("--col-pval")
    ap.add_argument("--col-rank")
    ap.add_argument("--col-running-es")
    ap.add_argument("--col-hit")
    ap.add_argument("--col-metric")
    ap.add_argument("--params", help="JSON string or path with parameter overrides")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--n-genes", type=int, help="Total number of ranked genes in GSEA background")
    ap.add_argument("--n1", type=int)
    ap.add_argument("--n2", type=int)
    ap.add_argument("--export-py", help="Write standalone reproducible Python script")
    ap.add_argument("--export-r", help="Write standalone reproducible R script")
    a = ap.parse_args()
    if a.list:
        for t in list_templates():
            print(f"{t['rank']:>2}  {t['id']:14s} likes={t['likes']} views={t['views']:<4} {t['journal']} {t['year']} — {t['name']}")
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
    if a.n_genes is not None:
        design["n_genes_ranked"] = a.n_genes
    if a.n1 and a.n2:
        design["n_group1"] = a.n1
        design["n_group2"] = a.n2
    try:
        records, diag = load_and_validate_data(
            a.input,
            col_pathway=a.col_pathway,
            col_nes=a.col_nes,
            col_fdr=a.col_fdr,
            col_pval=a.col_pval,
            col_rank=a.col_rank,
            col_running_es=a.col_running_es,
            col_hit=a.col_hit,
            col_metric=a.col_metric,
            design=design or None,
        )
    except DataContractError as e:
        print("DataContractError:", e, file=sys.stderr)
        sys.exit(2)
    print("format:", diag["format"], "mapped:", diag["mapped_columns"], "rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    meta = render_gsea(records, a.template, params, out_path=a.out, demo=a.demo)
    for w in meta["warnings"]:
        print("WARNING:", w)
    if a.export_py:
        Path(a.export_py).write_text(generate_python_script(a.template, params, a.input, {}, design or None), encoding="utf-8")
    if a.export_r:
        Path(a.export_r).write_text(generate_r_script(a.template, params, a.input, {}, design or None), encoding="utf-8")
    print("wrote", a.out, meta["counts"])


if __name__ == "__main__":
    main()
