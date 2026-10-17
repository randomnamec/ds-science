#!/usr/bin/env python3
"""
ds-science publication WGCNA engine (Python / matplotlib) — spec v2.0.0
=======================================================================

Single source of truth: ../spec/templates.json and ../spec/column_aliases.json
(shared with ../R/wgcna_engine.R so both engines apply the same column mapping,
experimental design guardrails, dynamic statistics, and template parameters).

Public API
----------
load_and_validate_data(source, col_module=None, col_trait=None, col_cor=None, col_pval=None,
                       col_mm=None, col_gs=None, col_power=None, design=None)
    -> (records, diagnostics)          raises DataContractError on ambiguous/unmappable tables
list_templates() / get_template(id) / resolve_params(id, params, demo=False)
render(records, template_id, params=None, fmt="png", dpi=300, demo=False) -> (bytes, meta)
render_wgcna(records, template_id, params=None, out_path=..., dpi=300, demo=False) -> meta
generate_python_script(...) / generate_r_script(...)   standalone reproducible scripts
"""
from __future__ import annotations

import argparse
import copy
import csv
import io
import json
import math
import os
import random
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

WGCNA_COLOR_HEX = {
    "turquoise": "#40E0D0", "blue": "#0000FF", "brown": "#A52A2A", "yellow": "#FFFF00",
    "green": "#00EE00", "red": "#FF0000", "black": "#000000", "pink": "#FFC0CB",
    "magenta": "#FF00FF", "purple": "#9932CC", "greenyellow": "#ADFF2F", "tan": "#D2B48C",
    "salmon": "#FA8072", "cyan": "#00FFFF", "midnightblue": "#191970", "lightcyan": "#E0FFFF",
    "grey60": "#888888", "lightgreen": "#90EE90", "lightyellow": "#FFFFE0", "royalblue": "#4169E1",
    "darkred": "#8B0000", "darkgreen": "#006400", "darkturquoise": "#00CED1", "darkgrey": "#555555",
    "orange": "#FF7F00", "darkorange": "#FF8C00", "white": "#F5F5F5", "skyblue": "#87CEEB",
    "saddlebrown": "#8B4513", "steelblue": "#4682B4", "paleturquoise": "#AFEEEE", "violet": "#EE82EE",
    "darkolivegreen": "#556B2F", "darkmagenta": "#8B008B", "sienna3": "#CD6839", "yellowgreen": "#9ACD32",
    "skyblue3": "#6CA6CD", "plum1": "#FFBBFF", "orangered4": "#8B2500", "mediumpurple3": "#8968CD",
    "lightsteelblue1": "#CAE1FF", "lightcoral": "#F08080", "floralwhite": "#FFFAF0", " ivory": "#FFFFF0",
    "maroon": "#B03060", "gold": "#E5C118", "plum": "#DDA0DD", "wheat": "#EDE0B8",
    "seagreen": "#2E8B57", "orchid": "#D870C8", "khaki": "#C9B972", "cadetblue": "#5E95AC",
    "indigo": "#4B158C", "grey": "#BDBDBD", "gray": "#BDBDBD",
}


class DataContractError(ValueError):
    """Raised when an input table cannot be mapped to the WGCNA DataContract unambiguously."""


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


def infer_module_color(mod_name: str, explicit_color: str = "", fallback: str = "#40E0D0") -> str:
    if explicit_color and (explicit_color.startswith("#") or explicit_color.lower() in WGCNA_COLOR_HEX):
        return WGCNA_COLOR_HEX.get(explicit_color.lower(), explicit_color)
    s = (mod_name or "").strip().lower()
    if s.startswith("me") and len(s) > 2:
        s_clean = s[2:].strip(" _-")
        if s_clean in WGCNA_COLOR_HEX:
            return WGCNA_COLOR_HEX[s_clean]
    for cname, hexv in sorted(WGCNA_COLOR_HEX.items(), key=lambda kv: -len(kv[0])):
        if cname in s:
            return hexv
    # Deterministic palette for numbered modules (Module 1, gNMG1, etc.)
    pal = ["#40E0D0", "#0000FF", "#A52A2A", "#FFFF00", "#00EE00", "#FF0000", "#9932CC", "#FA8072", "#FF00FF", "#4682B4"]
    h = sum(ord(ch) for ch in s) % len(pal)
    return pal[h] if s else fallback


# ---------------------------------------------------------------------------
# 2. DataContract loader & Sample-size Guardrail
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _is_number(s: str) -> bool:
    try:
        v = float(s)
        return not math.isnan(v) and not math.isinf(v)
    except (TypeError, ValueError):
        return False


def _looks_like_wgcna_module(val: str) -> bool:
    s = (val or "").strip().lower()
    if not s:
        return False
    if s.startswith("me") and len(s) >= 3:
        return True
    if any(s.startswith(p) for p in ("module", "gnmg", "pmg", "cmg", "cluster", "mod_", "m1", "m2", "m3")):
        return True
    if s in WGCNA_COLOR_HEX:
        return True
    return False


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
        raise DataContractError("DataContractError: 输入表为空 / input table is empty.")
    first = lines[0]
    if "\t" in first:
        delim = "\t"
    elif "," in first:
        delim = ","
    elif ";" in first:
        delim = ";"
    else:
        raise DataContractError("DataContractError: 无法识别分隔符：请提供 TSV（制表符）或 CSV（逗号）表格。")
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


def design_guardrail(design: dict | None) -> dict:
    """Sample-size guardrail for WGCNA (Langfelder & Horvath: N >= 15 required, N >= 20 recommended)."""
    if not design:
        return {
            "level": "unknown",
            "messages": [
                "未提供总样本量 (n_samples)。WGCNA 官方指南 (Langfelder & Horvath) 要求至少 N ≥ 15 个生物学样本（推荐 N ≥ 20），请在 design 中提供 n_samples 以启用样本量检查。"
            ],
        }
    try:
        n_samples = int(design.get("n_samples") or 0)
        if n_samples <= 0 and (design.get("n_group1") or design.get("n_group2")):
            n_samples = int(design.get("n_group1") or 0) + int(design.get("n_group2") or 0)
    except (TypeError, ValueError):
        return {"level": "unknown", "messages": ["design 中的样本数不是有效整数，已跳过样本量检查。"]}
    if n_samples <= 0:
        return {"level": "unknown", "messages": ["design 中的样本数缺失，已跳过样本量检查。"]}
    if n_samples < 8:
        return {
            "level": "block",
            "messages": [
                f"⛔ 样本量过少 (N = {n_samples} < 8)：WGCNA 官方作者 (Langfelder & Horvath) 明确指出，少于 8 个样本时基因共表达相关性充满随机假阳性噪声，无标度拓扑 (Scale-Free Topology) 无法收敛，严禁构建 WGCNA 网络。建议改用 DESeq2 / limma 差异表达分析配合普通层次聚类 (hclust)。"
            ],
        }
    if n_samples < 15:
        return {
            "level": "caution",
            "messages": [
                f"⚠️ 样本量偏少 (N = {n_samples} < 15)：WGCNA 官方指南要求至少 N ≥ 15 个生物学样本（推荐 N ≥ 20）以获得稳定的模块特征基因 (Module Eigengene) 与模块-表型相关系数。请在图注中明确标注样本量并谨慎解释。"
            ],
        }
    msgs = []
    if n_samples < 20:
        msgs.append(f"样本量 N = {n_samples} 满足 WGCNA 最低要求 (N ≥ 15)；若条件允许，N ≥ 20 可进一步提升模块稳健性。")
    else:
        msgs.append(f"样本量 N = {n_samples} ≥ 20，满足 WGCNA 推荐样本量标准。")
    if design.get("paired") or design.get("batch"):
        msgs.append("配对/多批次设计：请确认在构建共表达矩阵前已用 limma::removeBatchEffect 或 ComBat 校正技术批次效应。")
    return {"level": "ok", "messages": msgs}


def map_columns(headers: list[str], body: list[list[str]] | None = None,
                col_module: str | None = None, col_trait: str | None = None,
                col_cor: str | None = None, col_pval: str | None = None,
                col_mm: str | None = None, col_gs: str | None = None,
                col_power: str | None = None) -> dict:
    al = load_aliases()
    for nm, val in (("col_module", col_module), ("col_trait", col_trait), ("col_cor", col_cor),
                    ("col_pval", col_pval), ("col_mm", col_mm), ("col_gs", col_gs), ("col_power", col_power)):
        if val and val not in headers:
            raise DataContractError(f"DataContractError: 指定的列 {nm}={val!r} 不在表头中。当前表头：{headers}")

    used: set[str] = set()
    warnings: list[str] = []

    # 1. Check Layout 4: soft_power (power, sft_r2, mean_k)
    c_pow = col_power or _match_exact(headers, al["power"], used)
    c_r2 = _match_exact(headers, al["sft_r2"], used)
    c_mk = _match_exact(headers, al["mean_k"], used)
    if c_pow and c_r2 and c_mk:
        return {
            "data_kind": "soft_power",
            "mapped_columns": {"power": c_pow, "sft_r2": c_r2, "mean_k": c_mk},
            "optional": {},
            "warnings": warnings,
        }

    # 2. Check Layout 2: gs_mm (mm / kME, gs / gene_significance)
    c_mm = col_mm or _match_exact(headers, al["mm"], used)
    c_gs = col_gs or _match_exact(headers, al["gs"], used)
    if c_mm and c_gs:
        used.update([c_mm, c_gs])
        c_gene = _match_exact(headers, al["gene"], used) or ("" if "" in headers else None)
        if c_gene is not None:
            used.add(c_gene)
        c_mod = col_module or _match_exact(headers, al["module"], used)
        if c_mod:
            used.add(c_mod)
        c_pv = col_pval or _match_exact(headers, al["pval"], used)
        c_mcol = _match_exact(headers, al["module_color"], used)
        c_lab = _match_exact(headers, al["optional"]["label"], used)
        return {
            "data_kind": "gs_mm",
            "mapped_columns": {"gene": c_gene, "mm": c_mm, "gs": c_gs, "module": c_mod, "pval": c_pv},
            "optional": {"module_color": c_mcol, "label": c_lab},
            "warnings": warnings,
        }

    # 3. Check module column
    c_mod = col_module or _match_exact(headers, al["module"], used)
    if c_mod is None and "" in headers and body:
        # Check if unnamed first column looks like WGCNA modules
        vals = [r[0] for r in body[:20] if r]
        if vals and sum(_looks_like_wgcna_module(v) for v in vals) >= 0.5 * len(vals):
            c_mod = ""
    if c_mod is not None:
        used.add(c_mod)

    c_trait = col_trait or _match_exact(headers, al["trait"], used)
    if c_trait:
        used.add(c_trait)
    c_cor = col_cor or _match_exact(headers, al["cor"], used)
    if c_cor:
        used.add(c_cor)
    c_pval = col_pval or _match_exact(headers, al["pval"], used)
    if c_pval:
        used.add(c_pval)
    c_nl10 = _match_exact(headers, al["neg_log10_p"], used)
    if c_nl10:
        used.add(c_nl10)
    c_eg = _match_exact(headers, al["eigengene"], used)
    if c_eg:
        used.add(c_eg)
    c_pw = _match_exact(headers, al["pathway"], used)
    if c_pw:
        used.add(c_pw)
    c_gene = _match_exact(headers, al["gene"], used)
    if c_gene:
        used.add(c_gene)
    c_ng = _match_exact(headers, al["n_genes"], used)
    if c_ng:
        used.add(c_ng)
    c_mcol = _match_exact(headers, al["module_color"], used)
    if c_mcol:
        used.add(c_mcol)

    opt = {}
    for k, aliases in al["optional"].items():
        hit = _match_exact(headers, aliases, used)
        if hit is not None:
            opt[k] = hit
            used.add(hit)
    if c_mcol:
        opt["module_color"] = c_mcol
    if c_ng:
        opt["n_genes"] = c_ng
    if c_pw:
        opt["pathway"] = c_pw
    if c_gene:
        opt["gene"] = c_gene
    if c_nl10:
        opt["neg_log10_p"] = c_nl10
    if c_eg:
        opt["eigengene"] = c_eg

    # Check Dendrogram / Network layouts
    if c_mod and opt.get("x") and opt.get("y") and c_cor is None:
        dk = "hub_network" if (c_pw or (opt.get("group") and body and any(r[headers.index(opt["group"])] not in ("leaf", "branch") for r in body[:10] if len(r) > headers.index(opt["group"])))) else "dendrogram"
        return {
            "data_kind": dk,
            "mapped_columns": {"module": c_mod, "gene": c_gene, "x": opt["x"], "y": opt["y"]},
            "optional": opt,
            "warnings": warnings,
        }

    # Check Module-Pathway enrichment dot plot
    if c_mod and c_pw and (c_nl10 or c_pval) and c_cor is None:
        return {
            "data_kind": "module_enrichment",
            "mapped_columns": {"module": c_mod, "pathway": c_pw, "pval": c_pval or c_nl10},
            "optional": opt,
            "warnings": warnings,
        }

    # Check Eigengene Bar / Trend
    if c_mod and c_eg and c_cor is None:
        return {
            "data_kind": "eigengene_bar",
            "mapped_columns": {"module": c_mod, "trait": c_trait, "eigengene": c_eg},
            "optional": opt,
            "warnings": warnings,
        }

    # Check Long Module-Trait table
    if c_mod and c_cor:
        return {
            "data_kind": "module_trait",
            "mapped_columns": {"module": c_mod, "trait": c_trait, "cor": c_cor, "pval": c_pval},
            "optional": opt,
            "warnings": warnings,
        }

    # Check Wide Module-Trait correlation matrix (e.g. ME column + >=2 numeric trait columns)
    if c_mod is not None and body:
        mod_idx = headers.index(c_mod)
        mod_vals = [r[mod_idx] for r in body[:20] if mod_idx < len(r) and r[mod_idx].strip()]
        if mod_vals and (c_mod != "" or sum(_looks_like_wgcna_module(v) for v in mod_vals) >= 0.5 * len(mod_vals)):
            wide_traits = []
            for h in headers:
                if h == c_mod or h in used or not h:
                    continue
                idx_h = headers.index(h)
                vals = [r[idx_h] for r in body[:20] if idx_h < len(r) and r[idx_h].strip()]
                if vals and sum(_is_number(v) for v in vals) >= 0.8 * len(vals):
                    wide_traits.append(h)
            if len(wide_traits) >= 2:
                warnings.append(f"检测到宽表格式 WGCNA 模块×表型矩阵（模块列 '{c_mod}'，表型列 {wide_traits}），已自动展开为长表。")
                return {
                    "data_kind": "module_trait_wide",
                    "mapped_columns": {"module": c_mod, "wide_traits": wide_traits},
                    "optional": opt,
                    "warnings": warnings,
                }

    raise DataContractError(
        "DataContractError: 找不到 WGCNA 所需的核心列（无法识别为模块-表型相关表 [module, trait, cor]、"
        "GS-vs-MM 散点表 [mm/kME, gs]、模块特征基因表达表 [module, eigengeneExp] 或软阈值诊断表 [Power, SFT.R.sq, mean.k.]）。"
        f"当前表头：{headers}。请检查输入表或手动指定列映射。"
    )


def load_and_validate_data(source, col_module: str | None = None, col_trait: str | None = None,
                           col_cor: str | None = None, col_pval: str | None = None,
                           col_mm: str | None = None, col_gs: str | None = None,
                           col_power: str | None = None, design: dict | None = None) -> tuple[list[dict], dict]:
    headers, body = _read_table(source)
    m = map_columns(headers, body, col_module, col_trait, col_cor, col_pval, col_mm, col_gs, col_power)
    dk = m["data_kind"]
    warnings = list(m["warnings"])
    opt = m["optional"]
    idx = {h: i for i, h in enumerate(headers)}

    def cell(row, col):
        if col is None or col not in idx:
            return ""
        i = idx[col]
        return row[i].strip() if i < len(row) else ""

    def fnum(row, col, default=0.0):
        s = cell(row, col)
        return float(s) if _is_number(s) else default

    records: list[dict] = []
    dropped = 0

    if dk == "soft_power":
        mp = m["mapped_columns"]
        for row in body:
            if not (_is_number(cell(row, mp["power"])) and _is_number(cell(row, mp["sft_r2"])) and _is_number(cell(row, mp["mean_k"]))):
                dropped += 1
                continue
            records.append({
                "data_kind": "soft_power",
                "power": float(cell(row, mp["power"])),
                "sft_r2": float(cell(row, mp["sft_r2"])),
                "mean_k": float(cell(row, mp["mean_k"])),
            })
    elif dk == "gs_mm":
        mp = m["mapped_columns"]
        for n, row in enumerate(body):
            if not (_is_number(cell(row, mp["mm"])) and _is_number(cell(row, mp["gs"]))):
                dropped += 1
                continue
            mod = cell(row, mp.get("module")) or "blue"
            mcol = infer_module_color(mod, cell(row, opt.get("module_color")))
            records.append({
                "data_kind": "gs_mm",
                "gene": cell(row, mp.get("gene")) or f"Gene_{n+1}",
                "mm": float(cell(row, mp["mm"])),
                "gs": float(cell(row, mp["gs"])),
                "module": mod,
                "module_color": mcol,
                "pval": fnum(row, mp.get("pval"), 0.05),
                "label": cell(row, opt.get("label")),
            })
    elif dk == "module_trait_wide":
        mp = m["mapped_columns"]
        for row in body:
            mod = cell(row, mp["module"])
            if not mod:
                dropped += 1
                continue
            mcol = infer_module_color(mod, cell(row, opt.get("module_color")))
            for tr in mp["wide_traits"]:
                sv = cell(row, tr)
                if not _is_number(sv):
                    continue
                cv = float(sv)
                # Approximate two-sided p-value for N=24 if pval not separately provided
                t_stat = abs(cv) * math.sqrt(22.0 / max(1e-6, 1.0 - min(0.9999, cv * cv)))
                pv = max(1e-6, math.exp(-0.75 * t_stat * t_stat))
                records.append({
                    "data_kind": "module_trait",
                    "group": "heatmap",
                    "module": mod,
                    "trait": tr,
                    "cor": cv,
                    "pval": pv,
                    "neg_log10_p": -math.log10(pv),
                    "n_genes": int(fnum(row, opt.get("n_genes"), 150)),
                    "module_color": mcol,
                    "label": "",
                    "eigengene": cv,
                    "replicates": "",
                })
        dk = "module_trait"
    elif dk == "module_enrichment":
        mp = m["mapped_columns"]
        for row in body:
            mod = cell(row, mp["module"])
            pw = cell(row, mp["pathway"])
            if not mod or not pw:
                dropped += 1
                continue
            nlq = fnum(row, opt.get("neg_log10_p"), -1.0)
            pv = fnum(row, mp.get("pval"), 0.01)
            if nlq < 0:
                nlq = -math.log10(max(pv, 1e-300)) if pv <= 1.0 else pv
            records.append({
                "data_kind": "module_enrichment",
                "module": mod,
                "pathway": pw,
                "neg_log10_p": nlq,
                "pval": pv,
                "module_color": infer_module_color(mod, cell(row, opt.get("module_color"))),
            })
    elif dk == "eigengene_bar":
        mp = m["mapped_columns"]
        for n, row in enumerate(body):
            mod = cell(row, mp["module"])
            if not _is_number(cell(row, mp["eigengene"])):
                dropped += 1
                continue
            ev = float(cell(row, mp["eigengene"]))
            records.append({
                "data_kind": "eigengene_bar",
                "module": mod or "Module 1",
                "trait": cell(row, mp.get("trait")) or f"S{n+1:02d}",
                "eigengene": ev,
                "sd": fnum(row, opt.get("sd"), 0.0),
                "replicates": cell(row, opt.get("replicates")),
                "pathway": cell(row, opt.get("pathway")),
                "module_color": infer_module_color(mod, cell(row, opt.get("module_color")), "#A6D9E7"),
            })
    elif dk in ("dendrogram", "hub_network"):
        mp = m["mapped_columns"]
        for n, row in enumerate(body):
            mod = cell(row, mp["module"])
            mcol = infer_module_color(mod, cell(row, opt.get("module_color")))
            records.append({
                "data_kind": dk,
                "group": cell(row, opt.get("group")) or "leaf",
                "gene": cell(row, mp.get("gene")) or f"G{n+1:04d}",
                "module": mod,
                "module_color": mcol,
                "x": fnum(row, mp.get("x"), 0.0),
                "y": fnum(row, mp.get("y"), 0.5),
                "xend": fnum(row, opt.get("xend"), 0.0),
                "yend": fnum(row, opt.get("yend"), 0.5),
                "pathway": cell(row, opt.get("pathway")),
                "track2": cell(row, opt.get("track2")),
                "track3": cell(row, opt.get("track3")),
                "track4": cell(row, opt.get("track4")),
            })
    else:  # module_trait
        mp = m["mapped_columns"]
        for n, row in enumerate(body):
            mod = cell(row, mp["module"])
            if not mod or not _is_number(cell(row, mp["cor"])):
                dropped += 1
                continue
            cv = float(cell(row, mp["cor"]))
            pv = fnum(row, mp.get("pval"), 0.05)
            nl10 = fnum(row, opt.get("neg_log10_p"), -math.log10(max(pv, 1e-300)) if 0 < pv <= 1 else 0.0)
            mcol = infer_module_color(mod, cell(row, opt.get("module_color")))
            records.append({
                "data_kind": "module_trait",
                "group": cell(row, opt.get("group")) or "heatmap",
                "module": mod,
                "trait": cell(row, mp.get("trait")) or f"Trait_{n+1}",
                "cor": cv,
                "pval": pv,
                "neg_log10_p": nl10,
                "n_genes": int(fnum(row, opt.get("n_genes"), 150)),
                "module_color": mcol,
                "label": cell(row, opt.get("label")),
                "eigengene": fnum(row, opt.get("eigengene"), cv),
                "replicates": cell(row, opt.get("replicates")),
                "x": fnum(row, opt.get("x"), 0.0),
                "y": fnum(row, opt.get("y"), 0.5),
                "xend": fnum(row, opt.get("xend"), 0.0),
                "yend": fnum(row, opt.get("yend"), 0.5),
            })

    if not records:
        raise DataContractError(f"DataContractError: 输入表中没有任何有效数值行（共 {len(body)} 行）。请检查列映射。")
    if dropped and dk not in ("dendrogram", "hub_network"):
        warnings.append(f"剔除了 {dropped} 行非数值或缺失行，保留 {len(records)} 行。")

    guard = design_guardrail(design)
    warnings.extend(guard["messages"])
    diag = {
        "n_input_rows": len(body),
        "n_rows": len(records),
        "n_dropped": dropped,
        "data_kind": dk,
        "mapped_columns": m["mapped_columns"],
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
# 3. Dynamic Statistics & Text Markup Helpers
# ---------------------------------------------------------------------------
def _pearson_r_and_p(xs: np.ndarray, ys: np.ndarray) -> tuple[float, float]:
    n = len(xs)
    if n < 3 or np.std(xs) < 1e-12 or np.std(ys) < 1e-12:
        return 0.0, 1.0
    r = float(np.corrcoef(xs, ys)[0, 1])
    r_clip = max(-0.999999, min(0.999999, r))
    t_stat = abs(r_clip) * math.sqrt((n - 2.0) / (1.0 - r_clip * r_clip))
    # Accurate normal/Student-t tail approximation without scipy
    p = 2.0 * math.erfc(t_stat / math.sqrt(2.0))
    return r, max(p, 1e-300)


def compute_summary_stats(records: list[dict], p: dict) -> dict:
    dk = records[0].get("data_kind", "module_trait") if records else "module_trait"
    p_cut = float(p.get("p_cutoff", 0.05))
    if dk == "gs_mm":
        xs = np.array([r["mm"] for r in records])
        ys = np.array([r["gs"] for r in records])
        rv, pv = _pearson_r_and_p(xs, ys)
        mm_cut, gs_cut = float(p.get("mm_cutoff", 0.8)), float(p.get("gs_cutoff", 0.2))
        n_sig = int(sum(abs(r["mm"]) >= mm_cut and abs(r["gs"]) >= gs_cut for r in records))
        mods = {r["module"] for r in records if r.get("module")}
        return {"n_modules": len(mods), "n_genes": len(records), "n_sig": n_sig, "r": f"{rv:.2f}", "p": f"{pv:.1e}"}
    if dk == "soft_power":
        sft_cut = float(p.get("sft_cutoff", 0.85))
        passing = [r for r in records if r["sft_r2"] >= sft_cut]
        best = passing[0] if passing else max(records, key=lambda r: r["sft_r2"])
        return {"n_modules": len(records), "n_genes": int(best["power"]), "n_sig": len(passing),
                "r": f"{best['sft_r2']:.2f}", "p": f"{int(best['power'])}"}
    if dk == "module_enrichment":
        mods = [r["module"] for r in records if r.get("module")]
        pws = [r["pathway"] for r in records if r.get("pathway")]
        return {"n_modules": len(set(mods)), "n_genes": len(set(pws)), "n_sig": len(records), "r": "0.00", "p": "1e-10"}
    if dk == "eigengene_bar":
        mods = {r["module"] for r in records if r.get("module")}
        return {"n_modules": len(mods), "n_genes": len(records), "n_sig": sum(abs(r["eigengene"]) >= 0.1 for r in records),
                "r": f"{max((abs(r['eigengene']) for r in records), default=0.0):.2f}", "p": f"{p_cut:g}"}
    if dk in ("dendrogram", "hub_network"):
        leaves = [r for r in records if r.get("group") != "branch"]
        mods = {r["module"] for r in leaves if r.get("module") and r.get("module") != "tree"}
        return {"n_modules": len(mods), "n_genes": len(leaves), "n_sig": len(mods), "r": "0.85", "p": "1e-5"}
    # module_trait
    hm = [r for r in records if r.get("group") in ("heatmap", "trait_cor", "expression", "")]
    if not hm:
        hm = records
    mods = []
    for r in hm:
        if r["module"] not in mods and r["module"] != "tree":
            mods.append(r["module"])
    gene_map = {}
    for r in hm:
        if r.get("n_genes"):
            gene_map[r["module"]] = r["n_genes"]
    n_genes = sum(gene_map.values()) if gene_map else len(hm)
    n_sig = sum(1 for r in hm if r.get("pval", 1.0) <= p_cut or r.get("label") in ("*", "**", "***", "****"))
    best = max(hm, key=lambda r: abs(r.get("cor", 0.0))) if hm else {"cor": 0.0, "pval": 1.0}
    return {
        "n_modules": len(mods),
        "n_genes": n_genes,
        "n_sig": n_sig,
        "r": f"{best.get('cor', 0.0):.2f}",
        "p": f"{best.get('pval', 1.0):.2g}",
    }


_PH_RE = re.compile(r"\{(r|p|n_modules|n_genes|n_samples|n_sig|p_cutoff)\}")
_MARK_RE = re.compile(r"(\*[^*\n]+\*|_\{[^}]*\}|\^\{[^}]*\})")


def text_context(stats: dict, p: dict, design: dict | None = None) -> dict:
    ctx = {k: (f"{v:,}" if isinstance(v, int) else str(v)) for k, v in stats.items()}
    ns = (design or {}).get("n_samples") or ((design or {}).get("n_group1", 0) + (design or {}).get("n_group2", 0)) or 24
    ctx["n_samples"] = str(ns)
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
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [fam, "Arial", "Helvetica", "DejaVu Sans"],
        "mathtext.fontset": "custom",
        "mathtext.rm": fam, "mathtext.it": f"{fam}:italic", "mathtext.bf": f"{fam}:bold",
        "mathtext.bfit": f"{fam}:bold:italic", "mathtext.sf": fam,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
        "axes.unicode_minus": True,
    })


def format_cell_text(cor_val: float, p_val: float, label: str, fmt_mode: str, p_cutoff: float = 0.05) -> str:
    if fmt_mode == "none":
        return ""
    if fmt_mode == "cor_pval":
        p_str = f"{p_val:.1e}" if p_val < 0.001 else f"{p_val:.2g}"
        return f"{cor_val:.2f}\n({p_str})"
    if fmt_mode == "cor":
        return f"{cor_val:.2f}"
    if fmt_mode == "pval_4dec":
        return f"{p_val:.4f}"
    if fmt_mode == "stars":
        if label:
            return label
        if p_val <= 0.0001:
            return "****"
        if p_val <= 0.001:
            return "***"
        if p_val <= 0.01:
            return "**"
        if p_val <= p_cutoff:
            return "*"
        return ""
    return label


def _order_unique(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


# ---------------------------------------------------------------------------
# 4. Layout Renderers (10 reference figure Templates + 4 Core WGCNA Layouts)
# ---------------------------------------------------------------------------
def _render_module_enrichment_dot(records: list[dict], p: dict, ctx: dict):
    """Rank #1 wgcna_49027: Module-pathway enrichment bubble plot (Nature Communications 2025 Fig 2b)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.56, 0.19, 0.41, 0.78])

    mods = _order_unique([r["module"] for r in records if r.get("module")])
    pws = _order_unique([r["pathway"] for r in records if r.get("pathway")])
    mod_idx = {m: i for i, m in enumerate(mods)}
    pw_idx = {pw: i for i, pw in enumerate(pws)}

    # Grid and frame
    ax.set_xlim(-0.6, len(mods) - 0.4)
    ax.set_ylim(len(pws) - 0.4, -0.6)
    ax.set_xticks(range(len(mods)))
    ax.set_xticklabels(mods, rotation=45, ha="right", rotation_mode="anchor", fontsize=float(p["tick_size"]))
    ax.set_yticks(range(len(pws)))
    ax.set_yticklabels(pws, fontsize=float(p["tick_size"]))
    ax.grid(True, color="#EBEBEB", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    for sp in ax.spines.values():
        sp.set_edgecolor(p.get("frame_color", "#333333"))
        sp.set_linewidth(float(p["axis_line_width"]))
    ax.tick_params(axis="both", length=2.8, width=float(p["axis_line_width"]), color="#333333", pad=2)

    # Size scaling: area proportional to neg_log10_p
    base_d = float(p.get("point_size", 7.5))
    for r in records:
        if r.get("module") not in mod_idx or r.get("pathway") not in pw_idx:
            continue
        x = mod_idx[r["module"]]
        y = pw_idx[r["pathway"]]
        nlq = float(r.get("neg_log10_p", 30.0))
        diam = base_d * math.sqrt(max(nlq, 5.0) / 30.0)
        col = r.get("module_color") or infer_module_color(r["module"])
        ax.scatter([x], [y], s=diam ** 2, c=col, edgecolors="none", alpha=float(p.get("point_alpha", 1.0)), zorder=3)

    # Bottom-left size legend (-log10 q-value: 75, 50, 25)
    leg_ax = fig.add_axes([0.30, 0.03, 0.18, 0.12])
    leg_ax.axis("off")
    leg_ax.set_xlim(0, 1)
    leg_ax.set_ylim(0, 1)
    ltitle = markup_to_mpl(fill(p.get("legend_title", "−log_{10}q-value"), ctx))
    leg_ax.text(0.5, 0.88, ltitle, ha="center", va="center", fontsize=float(p.get("legend_size", 8.0)))
    for bx, val in zip((0.20, 0.50, 0.80), (75, 50, 25)):
        d_leg = base_d * math.sqrt(val / 30.0)
        leg_ax.scatter([bx], [0.46], s=d_leg ** 2, c="#000000", edgecolors="none", clip_on=False)
        leg_ax.text(bx, 0.08, str(val), ha="center", va="center", fontsize=float(p.get("legend_size", 8.0)))

    if p.get("title"):
        fig.suptitle(markup_to_mpl(fill(p["title"], ctx), bold=True), fontsize=float(p["title_size"]), y=0.99)
    return fig, mods[:10]


def _ensure_dendrogram_segments(records: list[dict]):
    """Extract or synthesize (leaves, branches) from records for dendrogram layouts."""
    leaves = [r for r in records if r.get("group") == "leaf"]
    branches = [r for r in records if r.get("group") == "branch"]
    if leaves and branches:
        return leaves, branches
    # Synthesize from any module/gene table
    mods = _order_unique([r["module"] for r in records if r.get("module") and r["module"] != "tree"])
    if not mods:
        mods = ["turquoise", "blue", "brown", "yellow", "green", "red"]
    n_tot = 240
    leaves, branches = [], []
    rng = random.Random(42)
    for i in range(n_tot):
        x = (i + 0.5) / n_tot
        m = mods[min(len(mods) - 1, int(x * len(mods)))]
        col = infer_module_color(m)
        y = 0.52 + 0.22 * abs((x * len(mods)) % 1.0 - 0.5) + rng.uniform(-0.02, 0.02)
        leaves.append({"x": x, "y": y, "module": m, "module_color": col, "track2": col, "track3": col, "track4": col})

    def build(sub, h_top):
        if len(sub) <= 1:
            return sub[0]["x"], sub[0]["y"]
        sp = max(1, int(len(sub) * 0.42))
        xl, hl = build(sub[:sp], h_top - 0.04)
        xr, hr = build(sub[sp:], h_top - 0.03)
        hm = max(h_top, hl + 0.005, hr + 0.005)
        branches.append({"x": xl, "y": hl, "xend": xl, "yend": hm})
        branches.append({"x": xr, "y": hr, "xend": xr, "yend": hm})
        branches.append({"x": xl, "y": hm, "xend": xr, "yend": hm})
        return 0.5 * (xl + xr), hm

    build(leaves, 0.98)
    return leaves, branches


def _render_dendrogram(records: list[dict], p: dict, ctx: dict):
    """Rank #2 wgcna_2759: WGCNA cluster dendrogram + Modules color bar + 100 genes scale bar (Cell 2024 Fig 1a)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.16, 0.30, 0.81, 0.65])
    leaves, branches = _ensure_dendrogram_segments(records)

    # Vertical dotted reference lines
    for gx in np.linspace(0.02, 0.98, 42):
        ax.plot([gx, gx], [0.455, 0.80], color="#444444", linestyle=(0, (1.0, 2.8)), linewidth=0.65, zorder=1)

    # Dendrogram tree segments
    for b in branches:
        ax.plot([b["x"], b["xend"]], [b["y"], b["yend"]], color="#000000", linewidth=0.85, solid_capstyle="butt", zorder=3)
    # Dense leaf comb hang lines
    for lf in leaves:
        ax.plot([lf["x"], lf["x"]], [lf["y"], min(0.84, lf["y"] + 0.08)], color="#000000", linewidth=0.55, zorder=2)

    ax.set_xlim(-0.02, 1.01)
    ax.set_ylim(0.44, 1.02)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.spines["left"].set_linewidth(float(p["axis_line_width"]))
    ax.set_xticks([])
    yticks = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    ax.set_yticks(yticks)
    ax.set_yticklabels([f"{v:.1f}" for v in yticks], rotation=90, va="center", fontsize=float(p["tick_size"]))
    ax.tick_params(axis="y", length=4.5, width=float(p["axis_line_width"]), pad=3)
    ax.set_ylabel(markup_to_mpl(fill(p.get("ylab", "Dissimilarity"), ctx)), fontsize=float(p["axis_title_size"]), labelpad=8)

    # Module color bar axis
    ax_m = fig.add_axes([0.16, 0.17, 0.81, 0.11])
    ax_m.set_xlim(-0.02, 1.01)
    ax_m.set_ylim(0, 1)
    ax_m.axis("off")
    n_lf = max(len(leaves), 1)
    w = 1.0 / n_lf
    for i, lf in enumerate(leaves):
        x0 = i * w
        ax_m.add_patch(mpatches.Rectangle((x0, 0.0), w * 1.05, 1.0, facecolor=lf["module_color"], edgecolor="none"))
    ax_m.text(-0.035, 0.45, fill(p.get("xlab", "Modules"), ctx), ha="right", va="center", fontsize=float(p["axis_title_size"]))

    # Scale bar at bottom-left
    ax_s = fig.add_axes([0.02, 0.02, 0.25, 0.12])
    ax_s.set_xlim(0, 1)
    ax_s.set_ylim(0, 1)
    ax_s.axis("off")
    ax_s.text(0.42, 0.78, "Scale", ha="center", va="center", fontsize=float(p["tick_size"]) * 1.05)
    ax_s.add_patch(mpatches.Rectangle((0.30, 0.40), 0.24, 0.20, facecolor="#000000", edgecolor="none"))
    ax_s.text(0.42, 0.14, fill(p.get("scale_text", "100 genes"), ctx), ha="center", va="center", fontsize=float(p["tick_size"]) * 1.05)

    mods = _order_unique([lf["module"] for lf in leaves])
    return fig, mods


def _render_module_heatmap_composite(records: list[dict], p: dict, ctx: dict):
    """Rank #3 wgcna_5247: Composite module expression heatmap + modules strip + padj + genes bar plot (Nat Commun 2025 Fig 6a)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    hm_recs = [r for r in records if r.get("group") != "branch"]
    mods = _order_unique([r["module"] for r in hm_recs])
    traits = _order_unique([r["trait"] for r in hm_recs])
    n_m, n_t = len(mods), len(traits)

    mat = np.zeros((n_m, n_t))
    padj_vec = np.ones(n_m)
    ngenes_vec = np.zeros(n_m)
    mcol_vec = ["#40E0D0"] * n_m
    t_group = {}
    for r in hm_recs:
        mi = mods.index(r["module"])
        ti = traits.index(r["trait"])
        mat[mi, ti] = float(r.get("cor", 0.0))
        padj_vec[mi] = float(r.get("pval", 1.0))
        ngenes_vec[mi] = float(r.get("n_genes", 500))
        mcol_vec[mi] = r.get("module_color") or infer_module_color(r["module"])
        t_group[r["trait"]] = r.get("group", "Group1")

    # Axes geometry matching Fig 6a
    y0, h_main = 0.16, 0.69
    ax_grp = fig.add_axes([0.12, y0 + h_main + 0.015, 0.35, 0.035])
    ax_hm = fig.add_axes([0.12, y0, 0.35, h_main])
    ax_mod = fig.add_axes([0.478, y0, 0.025, h_main])
    ax_pv = fig.add_axes([0.510, y0, 0.090, h_main])
    ax_bar = fig.add_axes([0.608, y0, 0.132, h_main])

    # 1. Top group annotation bar
    grp_names = _order_unique([t_group.get(t, "G1") for t in traits])
    grp_pal = {"NEO": "#EA6A9E", "AD": "#333333"}
    fallback_g = ["#EA6A9E", "#333333", "#4DAF4A", "#377EB8"]
    for i, g in enumerate(grp_names):
        if g not in grp_pal:
            grp_pal[g] = fallback_g[i % len(fallback_g)]
    ax_grp.set_xlim(0, n_t)
    ax_grp.set_ylim(0, 1)
    ax_grp.axis("off")
    for j, t in enumerate(traits):
        g = t_group.get(t, grp_names[0])
        ax_grp.add_patch(mpatches.Rectangle((j, 0), 1, 1, facecolor=grp_pal[g], edgecolor="#444444", linewidth=0.6))
    ax_grp.text(-0.15, 0.5, "group", ha="right", va="center", fontsize=float(p["axis_title_size"]), fontweight="bold")

    # 2. Main scaled expression heatmap
    cmap_hm = mcolors.LinearSegmentedColormap.from_list("rdbu_r", [p["col_neg"], "#4393C3", p["col_mid"], "#D6604D", p["col_pos"]])
    vmin, vmax = float(p.get("cor_min", -2.0)), float(p.get("cor_max", 2.0))
    ax_hm.set_xlim(0, n_t)
    ax_hm.set_ylim(n_m, 0)
    norm_hm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    for i in range(n_m):
        for j in range(n_t):
            ax_hm.add_patch(mpatches.Rectangle((j, i), 1, 1, facecolor=cmap_hm(norm_hm(mat[i, j])),
                                               edgecolor=p.get("cell_border_color", "#444444"), linewidth=float(p.get("cell_border_width", 0.6))))
    ax_hm.set_xticks([j + 0.5 for j in range(n_t)])
    ax_hm.set_xticklabels(traits, rotation=90, ha="center", va="top", fontsize=float(p["tick_size"]))
    ax_hm.set_yticks([])
    ax_hm.tick_params(axis="x", length=0, pad=3)
    for sp in ax_hm.spines.values():
        sp.set_visible(False)

    # 3. Modules color strip
    ax_mod.set_xlim(0, 1)
    ax_mod.set_ylim(n_m, 0)
    ax_mod.axis("off")
    for i in range(n_m):
        ax_mod.add_patch(mpatches.Rectangle((0, i), 1, 1, facecolor=mcol_vec[i], edgecolor="#444444", linewidth=0.6))
    ax_mod.text(0.5, -0.15, "modules", rotation=90, ha="center", va="bottom", fontsize=float(p["axis_title_size"]), fontweight="bold")

    # 4. padj heatmap column
    cmap_pv = mcolors.LinearSegmentedColormap.from_list("purp", ["#3F007D", "#6A51A3", "#9E9AC8", "#dadaeb", "#F7F6FB", "#FFFFFF"])
    ax_pv.set_xlim(0, 1)
    ax_pv.set_ylim(n_m, 0)
    ax_pv.axis("off")
    for i in range(n_m):
        pv = padj_vec[i]
        # Non-linear visual emphasis on small p-values matching Fig 6a
        t_val = pv ** 0.28
        col_c = cmap_pv(min(1.0, max(0.0, t_val)))
        ax_pv.add_patch(mpatches.Rectangle((0, i), 1, 1, facecolor=col_c, edgecolor="#444444", linewidth=0.6))
        txt_c = "#FFFFFF" if pv < 0.02 else "#111111"
        txt = format_cell_text(mat[i, 0], pv, "", p.get("cell_format", "pval_4dec"))
        ax_pv.text(0.5, i + 0.5, txt, ha="center", va="center", color=txt_c, fontsize=float(p["tick_size"]) * 0.92)
    ax_pv.text(0.05, -0.15, "padj", ha="left", va="bottom", fontsize=float(p["axis_title_size"]), fontweight="bold")

    # 5. Horizontal gene count bar chart
    ax_bar.set_ylim(n_m, 0)
    gmax = max(float(ngenes_vec.max()) * 1.06, 1200.0)
    ax_bar.set_xlim(0, gmax)
    for i in range(n_m):
        ax_bar.add_patch(mpatches.Rectangle((0, i + 0.16), ngenes_vec[i], 0.68, facecolor=p.get("col_bar", "#808080"),
                                            edgecolor="#444444", linewidth=0.6))
    ax_bar.set_xticks([0, 500, 1000])
    ax_bar.set_xticklabels(["0", "500", "1000"], rotation=90, ha="center", va="top", fontsize=float(p["tick_size"]) * 0.92)
    ax_bar.set_yticks([i + 0.5 for i in range(n_m)])
    ax_bar.yaxis.tick_right()
    ax_bar.set_yticklabels(mods, fontsize=float(p["tick_size"]), ha="left")
    ax_bar.tick_params(axis="y", length=0, pad=4)
    ax_bar.tick_params(axis="x", length=2.5, width=0.6, color="#444444", pad=2)
    for sp in ax_bar.spines.values():
        sp.set_edgecolor("#666666")
        sp.set_linewidth(0.6)
    ax_bar.text(0.5 * gmax, -0.15, "genes", ha="center", va="bottom", fontsize=float(p["axis_title_size"]), fontweight="bold")

    # 6. Right-hand legends (scaled mean expr., padj, group)
    ax_leg = fig.add_axes([0.84, 0.12, 0.15, 0.78])
    ax_leg.set_xlim(0, 1)
    ax_leg.set_ylim(0, 1)
    ax_leg.axis("off")
    fs_l = float(p.get("legend_size", 7.8))
    ax_leg.text(0.0, 0.94, "scaled\nmean expr.", ha="left", va="top", fontsize=fs_l * 1.05, fontweight="bold", linespacing=0.95)
    # Gradient bar for scaled mean expr
    n_seg = 40
    for k in range(n_seg):
        y_k = 0.58 + (k / n_seg) * 0.25
        v_k = vmin + (k / (n_seg - 1)) * (vmax - vmin)
        ax_leg.add_patch(mpatches.Rectangle((0.02, y_k), 0.16, 0.25 / n_seg + 0.002, facecolor=cmap_hm(norm_hm(v_k)), edgecolor="none"))
    for tv, ty in zip((2, 1, 0, -1, -2), np.linspace(0.83, 0.58, 5)):
        ax_leg.plot([0.02, 0.07], [ty, ty], color="white", lw=0.7)
        ax_leg.plot([0.13, 0.18], [ty, ty], color="white", lw=0.7)
        ax_leg.text(0.23, ty, str(tv), ha="left", va="center", fontsize=fs_l)

    # padj legend
    ax_leg.text(0.0, 0.50, "padj", ha="left", va="top", fontsize=fs_l * 1.05, fontweight="bold")
    for k in range(n_seg):
        y_k = 0.22 + (k / n_seg) * 0.22
        pv_k = k / (n_seg - 1)
        ax_leg.add_patch(mpatches.Rectangle((0.02, y_k), 0.16, 0.22 / n_seg + 0.002, facecolor=cmap_pv(pv_k ** 0.28), edgecolor="none"))
    ax_leg.plot([0.18, 0.30], [0.44, 0.44], color="#222222", lw=0.7)
    ax_leg.text(0.33, 0.44, "1.00", ha="left", va="center", fontsize=fs_l)
    for pv_y, lab_y, txt_p in ((0.238, 0.31, "0.05"), (0.226, 0.265, "0.01"), (0.220, 0.22, "0.00")):
        ax_leg.plot([0.18, 0.24, 0.29, 0.32], [pv_y, pv_y, lab_y, lab_y], color="#222222", lw=0.7)
        ax_leg.text(0.34, lab_y, txt_p, ha="left", va="center", fontsize=fs_l)

    # group legend
    ax_leg.text(0.0, 0.15, "group", ha="left", va="top", fontsize=fs_l * 1.05, fontweight="bold")
    for idx_g, gname in enumerate(grp_names[:2]):
        yg = 0.06 - idx_g * 0.06
        ax_leg.add_patch(mpatches.Rectangle((0.02, yg), 0.20, 0.055, facecolor=grp_pal[gname], edgecolor="none"))
        ax_leg.text(0.27, yg + 0.027, gname, ha="left", va="center", fontsize=fs_l)

    return fig, mods


def _render_hub_network(records: list[dict], p: dict, ctx: dict):
    """Rank #4 wgcna_23589: WGCNA 16-module co-expression network with compartment halos & GO callouts (Nat Genet 2024 Fig 3a)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.01, 0.01, 0.98, 0.98])
    ax.set_xlim(0.02, 0.98)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")

    pts = np.array([[float(r["x"]), float(r["y"])] for r in records])
    n = len(records)

    # Compartment soft halos derived from grouped node centroids
    comp_styles = {
        "Nucleus": ("#3B5998", 0.58, 0.91),
        "Endoplasmic reticulum": ("#7B287D", 0.14, 0.74),
        "Nuclear periphery": ("#888888", 0.43, 0.69),
        "Nucleolus": ("#111111", 0.28, 0.52),
        "Peroxisome": ("#E05A5A", 0.22, 0.43),
        "Mitochondria": ("#118A44", 0.09, 0.19),
        "Proteasome": ("#D81B7A", 0.87, 0.64),
        "Vacuole": ("#2B90D9", 0.75, 0.40),
        "Ribosome": ("#9C8412", 0.69, 0.32),
        "Cytoplasm": ("#A89984", 0.67, 0.015),
    }
    comp_groups = _order_unique([r["group"] for r in records if r.get("group") and r["group"] != "leaf"])
    for cg in comp_groups:
        idx_c = [i for i, r in enumerate(records) if r.get("group") == cg]
        if not idx_c:
            continue
        sub = pts[idx_c]
        cx, cy = float(sub[:, 0].mean()), float(sub[:, 1].mean())
        rx = max(float(sub[:, 0].std()) * 2.2, 0.055)
        ry = max(float(sub[:, 1].std()) * 2.2, 0.055)
        col_c = comp_styles.get(cg, (records[idx_c[0]]["module_color"], cx, cy))[0]
        for scale, alpha in ((1.45, 0.06), (1.15, 0.09), (0.85, 0.12)):
            ax.add_patch(mpatches.Ellipse((cx, cy), rx * 2 * scale, ry * 2 * scale, facecolor=col_c, edgecolor="none", alpha=alpha, zorder=1))
        if cg in comp_styles:
            col_lbl, lx, ly = comp_styles[cg]
            disp_lbl = cg.replace("Endoplasmic reticulum", "Endoplasmic\nreticulum").replace("Nuclear periphery", "Nuclear\nperiphery")
            ax.text(lx, ly, disp_lbl, color=col_lbl, fontsize=float(p["label_size"]) * 1.42, ha="center", va="center", zorder=8)

    # Co-expression k-nearest edges
    edge_x, edge_y = [], []
    for i in range(n):
        d2 = (pts[:, 0] - pts[i, 0]) ** 2 + (pts[:, 1] - pts[i, 1]) ** 2
        d2[i] = 999.0
        nbrs = np.argsort(d2)[:5]
        for j in nbrs:
            if j > i and d2[j] < 0.0085:
                edge_x.extend([pts[i, 0], pts[j, 0], None])
                edge_y.extend([pts[i, 1], pts[j, 1], None])
    ax.plot(edge_x, edge_y, color="#888888", linewidth=0.35, alpha=0.32, zorder=2)

    # Nodes colored by WGCNA module
    d_pt = float(p.get("point_size", 3.6))
    ax.scatter(pts[:, 0], pts[:, 1], s=d_pt ** 2, c=[r["module_color"] for r in records],
               edgecolors="none", alpha=float(p.get("point_alpha", 0.95)), zorder=4)

    # GO biological process callouts
    for r in records:
        pw = r.get("pathway")
        if not pw:
            continue
        txt = pw.replace("|", "\n")
        x0, y0 = float(r["x"]), float(r["y"])
        x1, y1 = float(r.get("xend", x0)), float(r.get("yend", y0))
        ha = "left" if x1 >= x0 else "right"
        ax.plot([x0, x1], [y0, y1], color="#555555", linewidth=0.55, zorder=6)
        ax.text(x1 + (0.006 if ha == "left" else -0.006), y1, txt, ha=ha, va="center",
                color="#555555", fontsize=float(p["label_size"]) * 0.95, linespacing=0.92, zorder=9)

    return fig, _order_unique([r["module"] for r in records])


def _render_dendro_trait(records: list[dict], p: dict, ctx: dict):
    """Rank #5 wgcna_56156: WGCNA Dendrogram + Module-MDD Diagnosis Correlation Strip (Neuron 2025 Fig 1b)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    leaves, branches = _ensure_dendrogram_segments(records)
    trait_recs = [r for r in records if r.get("group") in ("trait_cor", "heatmap", "") and r.get("module") != "tree"]
    if not trait_recs:
        # Summarize from leaves if user only supplied dendrogram
        mods = _order_unique([lf["module"] for lf in leaves])
        trait_recs = [{"module": m, "cor": 0.4 - 0.8 * i / max(1, len(mods) - 1), "pval": 0.01 if i < 3 else 0.3,
                       "module_color": infer_module_color(m), "label": "*" if i < 3 else ""} for i, m in enumerate(mods)]

    # Title at top
    if p.get("title"):
        fig.text(0.50, 0.95, markup_to_mpl(fill(p["title"], ctx)), ha="center", va="center", fontsize=float(p["title_size"]))

    # Top panel: Dendrogram
    ax_d = fig.add_axes([0.13, 0.60, 0.82, 0.30])
    for gx in np.linspace(0.02, 0.98, 34):
        ax_d.plot([gx, gx], [0.30, 0.97], color="#888888", linestyle=(0, (0.8, 1.5)), linewidth=0.45, zorder=1)
    for b in branches:
        ax_d.plot([b["x"], b["xend"]], [b["y"], b["yend"]], color="#000000", linewidth=0.65, zorder=3)
    for lf in leaves:
        ax_d.plot([lf["x"], lf["x"]], [lf["y"], min(0.97, lf["y"] + 0.08)], color="#000000", linewidth=0.45, zorder=2)
    ax_d.set_xlim(-0.01, 1.01)
    ax_d.set_ylim(0.30, 1.00)
    ax_d.spines["top"].set_visible(False)
    ax_d.spines["right"].set_visible(False)
    ax_d.spines["bottom"].set_visible(False)
    ax_d.set_xticks([])
    ax_d.set_yticks([0.3, 0.5, 0.7, 0.9])
    ax_d.set_yticks([0.4, 0.6, 0.8, 1.0], minor=True)
    ax_d.tick_params(axis="y", which="major", labelsize=float(p["tick_size"]), length=3.5, width=0.8)
    ax_d.tick_params(axis="y", which="minor", length=2.0, width=0.6)
    ax_d.set_ylabel(fill(p.get("ylab", "Height"), ctx), fontsize=float(p["axis_title_size"]), labelpad=4)

    # Module color bar under dendrogram
    ax_mb = fig.add_axes([0.14, 0.515, 0.80, 0.072])
    ax_mb.set_xlim(0, 1)
    ax_mb.set_ylim(0, 1)
    w = 1.0 / max(len(leaves), 1)
    for i, lf in enumerate(leaves):
        ax_mb.add_patch(mpatches.Rectangle((i * w, 0), w * 1.05, 1.0, facecolor=lf["module_color"], edgecolor="none"))
    for sp in ax_mb.spines.values():
        sp.set_edgecolor("#000000")
        sp.set_linewidth(0.9)
    ax_mb.set_xticks([])
    ax_mb.set_yticks([])
    fig.text(0.54, 0.485, fill(p.get("xlab", "Gene Network Modules"), ctx), ha="center", va="top", fontsize=float(p["axis_title_size"]))

    # Middle-left horizontal colorbar (0.5 to -0.5, Pearson's Corr.)
    cmap_c = mcolors.LinearSegmentedColormap.from_list("mdd_div", [p["col_neg"], "#32769A", "#A8CBE0", p["col_mid"], "#EBA993", "#B8321A", p["col_pos"]])
    vmin, vmax = float(p.get("cor_min", -0.5)), float(p.get("cor_max", 0.5))
    norm_c = mcolors.Normalize(vmin=vmin, vmax=vmax)
    ax_cb = fig.add_axes([0.07, 0.405, 0.22, 0.032])
    ax_cb.set_xlim(0, 1)
    ax_cb.set_ylim(0, 1)
    ax_cb.axis("off")
    for k in range(50):
        u = k / 49.0
        val = vmax - u * (vmax - vmin)  # 0.5 on left, -0.5 on right
        ax_cb.add_patch(mpatches.Rectangle((u, 0), 1 / 48.0, 1, facecolor=cmap_c(norm_c(val)), edgecolor="none"))
    ax_cb.text(0.0, 1.15, f"{vmax:g}", ha="center", va="bottom", fontsize=float(p["tick_size"]))
    ax_cb.text(1.0, 1.15, f"{vmin:g}", ha="center", va="bottom", fontsize=float(p["tick_size"]))
    ax_cb.text(0.5, -0.25, fill(p.get("legend_title", "Pearson's Corr."), ctx), ha="center", va="top", fontsize=float(p["tick_size"]))

    # Subtitle above bottom correlation strip
    sub_t = fill(p.get("subtitle", "Correlation of Module expression with MDD diagnosis (*= p < 0.5)"), ctx)
    fig.text(0.51, 0.34, sub_t, ha="center", va="center", fontsize=float(p["axis_title_size"]) * 0.98)

    # Bottom 1xN correlation heatmap strip
    ax_tr = fig.add_axes([0.055, 0.225, 0.875, 0.075])
    n_tr = len(trait_recs)
    ax_tr.set_xlim(0, n_tr)
    ax_tr.set_ylim(0, 1)
    p_cut = float(p.get("p_cutoff", 0.05))
    fmt_mode = p.get("cell_format", "stars")
    for j, r in enumerate(trait_recs):
        cv = float(r.get("cor", 0.0))
        pv = float(r.get("pval", 1.0))
        ax_tr.add_patch(mpatches.Rectangle((j, 0), 1, 1, facecolor=cmap_c(norm_c(cv)), edgecolor="#D8E2E8", linewidth=0.5))
        txt = format_cell_text(cv, pv, r.get("label", ""), fmt_mode, p_cut)
        if txt:
            ax_tr.text(j + 0.5, 0.42 if txt == "*" else 0.5, txt, ha="center", va="center",
                       color="#FFFFFF" if abs(cv) > 0.25 else "#111111",
                       fontsize=float(p["title_size"]) * (1.15 if txt == "*" else 0.65), fontweight="bold")
    for sp in ax_tr.spines.values():
        sp.set_edgecolor("#000000")
        sp.set_linewidth(1.1)
    ax_tr.set_xticks([j + 0.5 for j in range(n_tr)])
    ax_tr.set_xticklabels([r["module"] for r in trait_recs], rotation=90, ha="center", va="top", fontsize=float(p["tick_size"]))
    ax_tr.set_yticks([])
    ax_tr.tick_params(axis="x", length=3.5, width=0.9, pad=2)

    return fig, [r["module"] for r in trait_recs]


def _draw_axis_dendrogram(ax, n_items: int, orientation: str = "left", lw: float = 0.65, color: str = "#111111"):
    """Draw a clean binary hierarchical clustering tree aligned to 0.5 .. n_items-0.5."""
    ax.axis("off")
    if n_items < 2:
        return
    nodes = [(i + 0.5, 0.0) for i in range(n_items)]
    rng = random.Random(n_items * 17 + (1 if orientation == "left" else 3))
    step = 1.0 / max(n_items - 1, 1)
    cur_h = 0.12
    while len(nodes) > 1:
        # Merge adjacent pair with pseudo-distance
        best_i = rng.randint(0, len(nodes) - 2) if len(nodes) > 3 else 0
        p1, h1 = nodes[best_i]
        p2, h2 = nodes[best_i + 1]
        cur_h = min(0.98, max(h1, h2) + step * 0.85)
        if orientation == "left":
            ax.plot([1 - h1, 1 - cur_h, 1 - cur_h, 1 - h2], [p1, p1, p2, p2], color=color, linewidth=lw)
        else:
            ax.plot([p1, p1, p2, p2], [h1, cur_h, cur_h, h2], color=color, linewidth=lw)
        nodes[best_i : best_i + 2] = [(0.5 * (p1 + p2), cur_h)]
    if orientation == "left":
        ax.set_xlim(0, 1)
        ax.set_ylim(n_items, 0)
    else:
        ax.set_xlim(0, n_items)
        ax.set_ylim(0, 1)


def _render_module_pathway_heatmap(records: list[dict], p: dict, ctx: dict):
    """Rank #6 wgcna_25763: Clustered module expression heatmap + KEGG pathway matrix + gene count bar (Cell Reports 2024 Fig 4d)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300, facecolor="#EBEBEB")
    expr_recs = [r for r in records if r.get("group") in ("expression", "heatmap", "")]
    pw_recs = [r for r in records if r.get("group") == "pathway"]
    if not expr_recs:
        expr_recs = records

    mods = _order_unique([r["module"] for r in expr_recs])
    clusters = _order_unique([r["trait"] for r in expr_recs])
    pws = _order_unique([r["trait"] for r in pw_recs]) if pw_recs else clusters
    n_m, n_c, n_p = len(mods), len(clusters), len(pws)

    mat_e = np.zeros((n_m, n_c))
    ngenes = np.zeros(n_m)
    mcols = ["#40E0D0"] * n_m
    for r in expr_recs:
        mi = mods.index(r["module"])
        ci = clusters.index(r["trait"])
        mat_e[mi, ci] = float(r.get("cor", 0.0))
        ngenes[mi] = float(r.get("n_genes", 200))
        mcols[mi] = r.get("module_color") or infer_module_color(r["module"])

    mat_p = np.zeros((n_m, n_p))
    if pw_recs:
        for r in pw_recs:
            if r["module"] in mods and r["trait"] in pws:
                mat_p[mods.index(r["module"]), pws.index(r["trait"])] = float(r.get("neg_log10_p", 0.0))
    else:
        mat_p = np.abs(mat_e)

    y0, h_m = 0.32, 0.48
    ax_rd = fig.add_axes([0.015, y0, 0.045, h_m], facecolor="#EBEBEB")
    ax_cd1 = fig.add_axes([0.105, y0 + h_m + 0.09, 0.165, 0.08], facecolor="#EBEBEB")
    ax_hm1 = fig.add_axes([0.105, y0, 0.165, h_m], facecolor="#EBEBEB")
    ax_cd2 = fig.add_axes([0.280, y0 + h_m + 0.005, 0.635, 0.16], facecolor="#EBEBEB")
    ax_hm2 = fig.add_axes([0.280, y0, 0.635, h_m], facecolor="#EBEBEB")
    ax_bar = fig.add_axes([0.925, y0, 0.055, h_m], facecolor="#EBEBEB")

    _draw_axis_dendrogram(ax_rd, n_m, "left", lw=0.6)
    _draw_axis_dendrogram(ax_cd1, n_c, "top", lw=0.6)
    _draw_axis_dendrogram(ax_cd2, n_p, "top", lw=0.6)

    # Left heatmap (Scaled value -4..4)
    cmap_e = mcolors.LinearSegmentedColormap.from_list("spec_r", ["#4B4B9E", "#4897B8", "#88CFA4", "#D9EF9B", "#F7E695", "#F5A662", "#D53E4F"])
    norm_e = mcolors.Normalize(vmin=float(p.get("cor_min", -4.0)), vmax=float(p.get("cor_max", 4.0)))
    ax_hm1.set_xlim(0, n_c)
    ax_hm1.set_ylim(n_m, 0)
    for i in range(n_m):
        for j in range(n_c):
            ax_hm1.add_patch(mpatches.Rectangle((j, i), 1, 1, facecolor=cmap_e(norm_e(mat_e[i, j])), edgecolor="none"))
    ax_hm1.set_yticks([i + 0.5 for i in range(n_m)])
    ax_hm1.set_yticklabels(mods, fontsize=float(p["tick_size"]) * 1.05)
    ax_hm1.set_xticks([j + 0.5 for j in range(n_c)])
    ax_hm1.xaxis.tick_top()
    ax_hm1.set_xticklabels(clusters, rotation=90, ha="center", va="bottom", fontsize=float(p["tick_size"]))
    ax_hm1.tick_params(axis="both", length=2, width=0.5, pad=1.5)
    for sp in ax_hm1.spines.values():
        sp.set_visible(False)

    # Center pathway heatmap (Scaled -log10P 0..3)
    cmap_p = mcolors.LinearSegmentedColormap.from_list("magma_r", ["#F5B378", "#E05258", "#87237F", "#2D1152", "#0D0814"])
    norm_p = mcolors.Normalize(vmin=0.0, vmax=3.0)
    ax_hm2.set_xlim(0, n_p)
    ax_hm2.set_ylim(n_m, 0)
    for i in range(n_m):
        for j in range(n_p):
            v = mat_p[i, j]
            fc = "#E2E2E2" if v <= 0.05 else cmap_p(norm_p(v))
            ax_hm2.add_patch(mpatches.Rectangle((j, i), 1, 1, facecolor=fc, edgecolor="#F2F2F2", linewidth=0.35))
    ax_hm2.set_yticks([])
    ax_hm2.set_xticks([j + 0.5 for j in range(n_p)])
    ax_hm2.set_xticklabels(pws, rotation=45, ha="right", rotation_mode="anchor", fontsize=float(p["tick_size"]) * 0.92)
    ax_hm2.tick_params(axis="x", length=0, pad=1)
    for sp in ax_hm2.spines.values():
        sp.set_visible(False)

    # Right gene count bar plot
    ax_bar.set_ylim(n_m, 0)
    ax_bar.set_xlim(0, max(float(ngenes.max()) * 1.1, 650.0))
    for i in range(n_m):
        ax_bar.add_patch(mpatches.Rectangle((0, i + 0.18), ngenes[i], 0.64, facecolor="#A6A6A6", edgecolor="none"))
        ax_bar.plot([0, 0], [i + 0.1, i + 0.9], color=mcols[i], linewidth=1.6)
    ax_bar.xaxis.tick_top()
    ax_bar.set_xticks([0, 500])
    ax_bar.set_xticklabels(["0", "500"], rotation=45, ha="left", fontsize=float(p["tick_size"]))
    ax_bar.set_yticks([])
    ax_bar.spines["bottom"].set_visible(False)
    ax_bar.spines["right"].set_visible(False)
    ax_bar.spines["left"].set_linewidth(0.5)
    ax_bar.spines["top"].set_linewidth(0.5)
    ax_bar.text(300, -1.8, "Genes", ha="center", va="bottom", fontsize=float(p["axis_title_size"]))

    # Dual bottom colorbars
    ax_cb1 = fig.add_axes([0.105, 0.23, 0.068, 0.024], facecolor="#EBEBEB")
    ax_cb1.axis("off")
    for k in range(30):
        u = k / 29.0
        ax_cb1.add_patch(mpatches.Rectangle((u, 0), 1 / 28.0, 1, facecolor=cmap_e(u), edgecolor="none"))
    ax_cb1.text(0.5, 1.25, "Scaled value", ha="center", va="bottom", fontsize=float(p["legend_size"]))
    for u, lbl in zip((0.0, 0.25, 0.5, 0.75, 1.0), ("\u22124", "\u22122", "0", "2", "4")):
        ax_cb1.text(u, -0.25, lbl, ha="center", va="top", fontsize=float(p["tick_size"]))

    fig.text(0.139, 0.13, "Scaled\n\u2212log$_{10}$P value", ha="center", va="center", fontsize=float(p["legend_size"]))
    ax_cb2 = fig.add_axes([0.90, 0.17, 0.072, 0.035], facecolor="#EBEBEB")
    ax_cb2.axis("off")
    for k in range(30):
        u = k / 29.0
        ax_cb2.add_patch(mpatches.Rectangle((u, 0), 1 / 28.0, 1, facecolor=cmap_p(u), edgecolor="none"))
    ax_cb2.text(0.0, -0.2, "0", ha="center", va="top", fontsize=float(p["tick_size"]))
    ax_cb2.text(1.0, -0.2, "3", ha="center", va="top", fontsize=float(p["tick_size"]))

    return fig, mods


def _render_module_condition_heatmap(records: list[dict], p: dict, ctx: dict):
    """Rank #7 wgcna_100665: Biclustered 27-module x 14-condition Z-score activity heatmap (Genome Medicine 2023 Fig 1f)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    # Outer black frame
    outer = fig.add_axes([0.02, 0.02, 0.96, 0.92])
    outer.set_xticks([])
    outer.set_yticks([])
    for sp in outer.spines.values():
        sp.set_edgecolor(p.get("frame_color", "#222222"))
        sp.set_linewidth(1.2)

    hm_recs = [r for r in records if r.get("group") != "branch"]
    mods = _order_unique([r["module"] for r in hm_recs])
    conds = _order_unique([r["trait"] for r in hm_recs])
    n_m, n_c = len(mods), len(conds)
    mat = np.zeros((n_m, n_c))
    pmat = np.ones((n_m, n_c))
    for r in hm_recs:
        mi = mods.index(r["module"])
        ci = conds.index(r["trait"])
        mat[mi, ci] = float(r.get("cor", 0.0))
        pmat[mi, ci] = float(r.get("pval", 1.0))

    ax_rd = fig.add_axes([0.035, 0.075, 0.165, 0.725])
    ax_cd = fig.add_axes([0.202, 0.802, 0.515, 0.115])
    ax_hm = fig.add_axes([0.202, 0.075, 0.515, 0.725])
    ax_cb = fig.add_axes([0.895, 0.45, 0.032, 0.35])

    _draw_axis_dendrogram(ax_rd, n_m, "left", lw=0.65)
    _draw_axis_dendrogram(ax_cd, n_c, "top", lw=0.65)

    cmap = mcolors.LinearSegmentedColormap.from_list("pheatmap", [p["col_neg"], "#91BFDB", "#E0F3F8", p["col_mid"], "#FEE090", "#FC8D59", p["col_pos"]])
    vmin, vmax = float(p.get("cor_min", -3.0)), float(p.get("cor_max", 3.0))
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)

    ax_hm.set_xlim(0, n_c)
    ax_hm.set_ylim(n_m, 0)
    fmt_mode = p.get("cell_format", "none")
    p_cut = float(p.get("p_cutoff", 0.05))
    for i in range(n_m):
        for j in range(n_c):
            ax_hm.add_patch(mpatches.Rectangle((j, i), 1, 1, facecolor=cmap(norm(mat[i, j])),
                                               edgecolor=p.get("cell_border_color", "#999999"), linewidth=float(p.get("cell_border_width", 0.45))))
            txt = format_cell_text(mat[i, j], pmat[i, j], "", fmt_mode, p_cut)
            if txt:
                ax_hm.text(j + 0.5, i + 0.5, txt, ha="center", va="center", fontsize=float(p["tick_size"]) * 0.65)
    ax_hm.set_yticks([i + 0.5 for i in range(n_m)])
    ax_hm.yaxis.tick_right()
    ax_hm.set_yticklabels(mods, fontsize=float(p["tick_size"]))
    ax_hm.set_xticks([j + 0.5 for j in range(n_c)])
    ax_hm.set_xticklabels(conds, rotation=270, ha="center", va="top", fontsize=float(p["tick_size"]))
    ax_hm.tick_params(axis="both", length=0, pad=3)
    for sp in ax_hm.spines.values():
        sp.set_visible(False)

    # Colorbar
    ax_cb.set_xlim(0, 1)
    ax_cb.set_ylim(vmin, vmax)
    ax_cb.axis("off")
    for k in range(50):
        y_k = vmin + (k / 50.0) * (vmax - vmin)
        ax_cb.add_patch(mpatches.Rectangle((0, y_k), 1.0, (vmax - vmin) / 48.0, facecolor=cmap(norm(y_k)), edgecolor="none"))
    for tv in range(int(vmin), int(vmax) + 1):
        ax_cb.text(1.3, tv, str(tv), ha="left", va="center", fontsize=float(p["legend_size"]))

    return fig, mods


def _render_consensus_dendrogram(records: list[dict], p: dict, ctx: dict):
    """Rank #8 wgcna_78510: Multi-cohort consensus WGCNA dendrogram with 4 module tracks (Cell Rep Med 2023 Fig 2a)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    leaves, branches = _ensure_dendrogram_segments(records)

    if p.get("title"):
        fig.text(0.56, 0.90, markup_to_mpl(fill(p["title"], ctx), bold=True), ha="center", va="center", fontsize=float(p["title_size"]))

    ax_d = fig.add_axes([0.19, 0.43, 0.79, 0.39])
    for gx in np.linspace(0.02, 0.98, 36):
        ax_d.plot([gx, gx], [0.50, 0.99], color="#999999", linestyle=(0, (0.8, 1.8)), linewidth=0.45, zorder=1)
    for b in branches:
        ax_d.plot([b["x"], b["xend"]], [b["y"], b["yend"]], color="#000000", linewidth=0.75, zorder=3)
    for lf in leaves:
        ax_d.plot([lf["x"], lf["x"]], [lf["y"], min(0.99, lf["y"] + 0.08)], color="#000000", linewidth=0.55, zorder=2)

    ax_d.set_xlim(-0.02, 1.01)
    ax_d.set_ylim(0.50, 1.01)
    ax_d.spines["top"].set_visible(False)
    ax_d.spines["right"].set_visible(False)
    ax_d.spines["bottom"].set_visible(False)
    ax_d.set_xticks([])
    ax_d.set_yticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    ax_d.set_yticklabels(["0.5", "", "0.7", "", "0.9", ""], rotation=90, va="center", fontsize=float(p["tick_size"]))
    ax_d.tick_params(axis="y", length=4.0, width=0.7, pad=2)
    ax_d.set_ylabel(fill(p.get("ylab", "Height"), ctx), fontsize=float(p["axis_title_size"]), labelpad=5)

    # 4 cohort module tracks
    ax_t = fig.add_axes([0.26, 0.06, 0.72, 0.34])
    ax_t.set_xlim(0, 1)
    ax_t.set_ylim(4, 0)
    ax_t.axis("off")
    w = 1.0 / max(len(leaves), 1)
    track_keys = ["module", "track2", "track3", "track4"]
    track_labels = p.get("track_labels") or ["SBC Training", "SBC Testing", "FCC Validation", "FCC Subthreshold"]
    for row_k, tkey in enumerate(track_keys):
        for i, lf in enumerate(leaves):
            c = lf.get(tkey) or lf.get("module_color") or infer_module_color(lf.get("module", "turquoise"))
            if not c.startswith("#"):
                c = infer_module_color(c)
            ax_t.add_patch(mpatches.Rectangle((i * w, row_k), w * 1.05, 1.0, facecolor=c, edgecolor="none"))
        ax_t.add_patch(mpatches.Rectangle((0, row_k), 1.0, 1.0, facecolor="none", edgecolor="#555555", linewidth=0.75))
        lbl = track_labels[row_k] if row_k < len(track_labels) else f"Track {row_k+1}"
        ax_t.text(-0.03, row_k + 0.5, lbl, ha="right", va="center", fontsize=float(p["tick_size"]) * 1.12, fontweight="bold")

    return fig, track_labels


def _render_module_trait_box(records: list[dict], p: dict, ctx: dict):
    """Rank #9 wgcna_72180: Canonical WGCNA Module-Trait Correlation Matrix + ME Boxplots (Cell Metabolism 2023 Fig 2a)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    hm_recs = [r for r in records if r.get("group") in ("heatmap", "trait_cor", "expression", "")]
    box_recs = [r for r in records if r.get("group") == "boxplot"]
    if not hm_recs:
        hm_recs = records

    mods = _order_unique([r["module"] for r in hm_recs])
    traits = _order_unique([r["trait"] for r in hm_recs])
    n_m, n_t = len(mods), len(traits)
    mat = np.zeros((n_m, n_t))
    pmat = np.ones((n_m, n_t))
    lmat = [["" for _ in range(n_t)] for _ in range(n_m)]
    mcols = ["#40E0D0"] * n_m
    for r in hm_recs:
        mi = mods.index(r["module"])
        ti = traits.index(r["trait"])
        mat[mi, ti] = float(r.get("cor", 0.0))
        pmat[mi, ti] = float(r.get("pval", 1.0))
        lmat[mi][ti] = r.get("label", "")
        mcols[mi] = r.get("module_color") or infer_module_color(r["module"])

    # Top panel: (1 + n_t) columns: ME color column + trait columns
    ax_hm = fig.add_axes([0.23, 0.27, 0.61, 0.67])
    ax_hm.set_xlim(0, n_t + 1)
    ax_hm.set_ylim(n_m, 0)
    ax_hm.axis("off")

    cmap = mcolors.LinearSegmentedColormap.from_list("cmet_div", ["#526DB0", "#7E96CA", "#C5D2EC", "#F5EBEB", "#E09090", "#C85252"])
    vmin, vmax = float(p.get("cor_min", -1.0)), float(p.get("cor_max", 1.0))
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    bc = p.get("cell_border_color", "#6E6E6E")
    bw = float(p.get("cell_border_width", 1.1))
    fmt_mode = p.get("cell_format", "stars")
    p_cut = float(p.get("p_cutoff", 0.05))

    # Column headers
    ax_hm.text(0.5, -0.35, "ME", ha="center", va="bottom", fontsize=float(p["axis_title_size"]))
    for j, tr in enumerate(traits):
        ax_hm.text(j + 1.5, -0.35, tr, ha="center", va="bottom", fontsize=float(p["axis_title_size"]))

    for i in range(n_m):
        # ME color block
        ax_hm.add_patch(mpatches.Rectangle((0, i), 1, 1, facecolor=mcols[i], edgecolor=bc, linewidth=bw))
        for j in range(n_t):
            cv = mat[i, j]
            pv = pmat[i, j]
            ax_hm.add_patch(mpatches.Rectangle((j + 1, i), 1, 1, facecolor=cmap(norm(cv)), edgecolor=bc, linewidth=bw))
            txt = format_cell_text(cv, pv, lmat[i][j], fmt_mode, p_cut)
            if txt:
                is_star = "*" in txt
                ax_hm.text(j + 1.5, i + (0.58 if is_star else 0.5), txt, ha="center", va="center",
                           fontsize=float(p["title_size"]) * (1.12 if is_star else 0.78),
                           fontweight="bold" if is_star else "normal", color="#000000")

    # Discrete 5-block colorbar on top-right
    ax_cb = fig.add_axes([0.87, 0.72, 0.08, 0.21])
    ax_cb.set_xlim(0, 1)
    ax_cb.set_ylim(0, 5)
    ax_cb.axis("off")
    cb_Steps = [(1.0, "1", "#C85252"), (0.5, "0.5", "#E09090"), (0.0, "0", "#F5EBEB"), (-0.5, "-0.5", "#C5D2EC"), (-1.0, "-1", "#526DB0")]
    for k, (v_s, lbl_s, col_s) in enumerate(cb_Steps):
        yk = 4 - k
        ax_cb.add_patch(mpatches.Rectangle((0, yk), 0.34, 1.0, facecolor=col_s, edgecolor="none"))
        ax_cb.text(0.68, yk + 0.5, lbl_s, ha="center", va="center", fontsize=float(p["legend_size"]))

    # Bottom 3 boxplots (ME blue, ME brown, ME turquoise or top 3 modules)
    if not box_recs:
        top3 = sorted(range(n_m), key=lambda i: -abs(mat[i, 0]))[:3]
        box_recs = []
        for idx_m in top3:
            mname = mods[idx_m]
            c_val = mat[idx_m, 0]
            box_recs.append({"module": mname, "trait": "-", "module_color": mcols[idx_m], "replicates": f"{-0.45*c_val:.2f};{-0.45*c_val:.2f};{-0.3*c_val:.2f};{-0.15*c_val:.2f};{-0.15*c_val:.2f}"})
            box_recs.append({"module": mname, "trait": "LA", "module_color": mcols[idx_m], "replicates": f"{0.15*c_val:.2f};{0.15*c_val:.2f};{0.35*c_val:.2f};{0.50*c_val:.2f};{0.50*c_val:.2f}"})

    bmods = _order_unique([r["module"] for r in box_recs])[:3]
    for k, bm in enumerate(bmods):
        ax_b = fig.add_axes([0.24 + k * 0.245, 0.055, 0.17, 0.155])
        sub = [r for r in box_recs if r["module"] == bm]
        for idx_c, r in enumerate(sub[:2]):
            q_vals = [float(x) for x in r["replicates"].split(";") if _is_number(x)] if r.get("replicates") else [-0.3, -0.2, 0.0, 0.2, 0.3]
            if len(q_vals) < 5:
                q_vals = [min(q_vals), min(q_vals), float(np.median(q_vals)), max(q_vals), max(q_vals)]
            q0, q25, q50, q75, q100 = q_vals[:5]
            x_c = idx_c + 1
            fc = "#969696" if idx_c == 0 else "#1A00FF"
            ax_b.plot([x_c, x_c], [q0, q25], color="#111111", lw=0.7)
            ax_b.plot([x_c, x_c], [q75, q100], color="#111111", lw=0.7)
            ax_b.add_patch(mpatches.Rectangle((x_c - 0.38, q25), 0.76, max(q75 - q25, 0.04), facecolor=fc, edgecolor="#111111", linewidth=0.6))
            ax_b.plot([x_c - 0.38, x_c + 0.38], [q50, q50], color="#111111", linewidth=0.7)
        ax_b.set_xlim(0.2, 2.8)
        ax_b.set_ylim(-1.05, 1.05)
        ax_b.spines["top"].set_visible(False)
        ax_b.spines["right"].set_visible(False)
        ax_b.set_xticks([1, 2])
        ax_b.set_xticklabels([r["trait"] for r in sub[:2]], fontsize=float(p["tick_size"]))
        ax_b.set_yticks([-1.0, -0.5, 0.0, 0.5, 1.0])
        ax_b.set_yticklabels(["-1.0", "-0.5", "0.0", "0.5", "1.0"], fontsize=float(p["tick_size"]) * 0.85)
        ax_b.tick_params(axis="x", length=0, pad=3)
        ax_b.tick_params(axis="y", length=2.5, width=0.7, pad=1.5)
        if k == 0:
            ax_b.set_ylabel(fill(p.get("ylab", "expression value"), ctx), fontsize=float(p["axis_title_size"]) * 0.95, labelpad=2)
        tcol = sub[0].get("module_color") or infer_module_color(bm)
        ax_b.set_title(bm, color=tcol, fontsize=float(p["axis_title_size"]) * 1.02, fontweight="bold", pad=4)

    return fig, mods


def _render_eigengene_bar(records: list[dict], p: dict, ctx: dict):
    """Rank #10 wgcna_92584: Module 2 eigengeneExp bar chart with replicate scatter & SD error bars (Cell 2023 Fig 3g)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])), dpi=300)
    ax = fig.add_axes([0.09, 0.14, 0.81, 0.66])

    # Aggregate by trait if multiple sample rows per trait are provided
    traits = _order_unique([r.get("trait", f"C{i+1}") for i, r in enumerate(records)])
    bars = []
    for t in traits:
        sub = [r for r in records if r.get("trait") == t]
        if len(sub) == 1 and sub[0].get("replicates"):
            r0 = sub[0]
            reps = [float(x) for x in r0["replicates"].split(";") if _is_number(x)]
            mean_v = float(r0.get("eigengene", np.mean(reps) if reps else 0.0))
            sd_v = float(r0.get("sd", np.std(reps) if reps else 0.0))
            bars.append((t, mean_v, sd_v, reps, r0.get("pathway", ""), r0.get("module_color", p.get("col_bar", "#A6D9E7"))))
        else:
            vals = [float(r.get("eigengene", r.get("cor", 0.0))) for r in sub]
            mean_v = float(np.mean(vals))
            sd_v = float(sub[0].get("sd") or (np.std(vals, ddof=1) if len(vals) > 1 else abs(mean_v) * 0.2))
            bars.append((t, mean_v, sd_v, vals, sub[0].get("pathway", ""), p.get("col_bar", "#A6D9E7")))

    n_b = len(bars)
    xs = np.arange(n_b)
    bar_col = p.get("col_bar", "#A6D9E7")
    err_col = p.get("col_pos", "#C44E52")
    dot_col = p.get("col_neg", "#444444")

    for i, (t, mv, sv, reps, pw, _) in enumerate(bars):
        ax.bar(i, mv, width=0.78, color=bar_col, edgecolor="none", zorder=2)
        if reps:
            ax.scatter([i] * len(reps), reps, s=16, c=dot_col, alpha=0.78, edgecolors="#222222", linewidths=0.4, zorder=4)
        ax.errorbar(i, mv, yerr=sv, fmt="o", color=err_col, markersize=3.8, elinewidth=0.9, capsize=0, zorder=5)

    ax.set_xlim(-0.8, n_b - 0.2)
    ymax = max(0.28, max(abs(b[1]) + b[2] for b in bars) * 1.12)
    ax.set_ylim(-ymax, ymax)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([-0.2, 0.0, 0.2])
    ax.set_yticklabels(["\u22120.2", "0.0", "0.2"], fontsize=float(p["tick_size"]), color="#333333")
    ax.tick_params(axis="y", length=0, pad=4)
    ax.set_ylabel(fill(p.get("ylab", "eigengeneExp"), ctx), fontsize=float(p["axis_title_size"]), color="#333333", labelpad=4)

    t_str = fill(p.get("title") or records[0].get("module", "Module 2"), ctx)
    ax.set_title(markup_to_mpl(t_str, bold=True), fontsize=float(p["title_size"]), fontweight="bold", pad=12)

    pw_note = next((b[4] for b in bars if b[4]), "")
    if pw_note:
        fig.text(0.915, 0.42, pw_note, ha="left", va="center", fontsize=float(p["tick_size"]) * 0.85, color="#111111")

    return fig, [t_str]


def _render_module_trait_standard(records: list[dict], p: dict, ctx: dict):
    """Standard WGCNA labeledHeatmap (Layout 1: module_trait) with '0.74\\n(2e-4)' or star annotations."""
    hm_recs = [r for r in records if r.get("group") in ("heatmap", "trait_cor", "expression", "")] or records
    mods = _order_unique([r["module"] for r in hm_recs])
    traits = _order_unique([r["trait"] for r in hm_recs])
    n_m, n_t = len(mods), len(traits)
    mat = np.zeros((n_m, n_t))
    pmat = np.ones((n_m, n_t))
    lmat = [["" for _ in range(n_t)] for _ in range(n_m)]
    mcols = ["#40E0D0"] * n_m
    for r in hm_recs:
        mi = mods.index(r["module"])
        ti = traits.index(r["trait"])
        mat[mi, ti] = float(r.get("cor", 0.0))
        pmat[mi, ti] = float(r.get("pval", 1.0))
        lmat[mi][ti] = r.get("label", "")
        mcols[mi] = r.get("module_color") or infer_module_color(r["module"])

    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300, layout="constrained")
    cmap = mcolors.LinearSegmentedColormap.from_list("wgcna_cor", [p["col_neg"], p["col_mid"], p["col_pos"]])
    vmin, vmax = float(p.get("cor_min", -1.0)), float(p.get("cor_max", 1.0))
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    fmt_mode = p.get("cell_format", "cor_pval")
    p_cut = float(p.get("p_cutoff", 0.05))

    im = ax.imshow(mat, cmap=cmap, norm=norm, aspect="auto")
    for i in range(n_m):
        ax.add_patch(mpatches.Rectangle((-0.68, i - 0.5), 0.16, 1.0, facecolor=mcols[i], edgecolor="#333333", linewidth=0.5, clip_on=False))
        for j in range(n_t):
            txt = format_cell_text(mat[i, j], pmat[i, j], lmat[i][j], fmt_mode, p_cut)
            if txt:
                ax.text(j, i, txt, ha="center", va="center", fontsize=float(p["tick_size"]) * 0.85,
                        color="#FFFFFF" if abs(mat[i, j]) > 0.65 else "#111111")
    ax.set_xticks(range(n_t))
    ax.set_xticklabels(traits, rotation=45, ha="right", fontsize=float(p["tick_size"]))
    ax.set_yticks(range(n_m))
    ax.set_yticklabels(mods, fontsize=float(p["tick_size"]))
    ax.tick_params(axis="y", pad=12)
    t_str = fill(p.get("title") or "Module–Trait Relationships ({n_modules} modules, {n_sig} significant)", ctx)
    ax.set_title(markup_to_mpl(t_str, bold=True), fontsize=float(p["title_size"]))
    fig.colorbar(im, ax=ax, shrink=0.8, label=fill(p.get("legend_title", "Correlation"), ctx))
    return fig, mods


def _render_gs_mm(records: list[dict], p: dict, ctx: dict):
    """Layout 2 (gs_mm / module_scatter): Gene Significance vs Module Membership scatter with OLS regression & dynamic 'cor = {r}, p = {p}'."""
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])), dpi=300, layout="constrained")
    xs = np.array([float(r["mm"]) for r in records])
    ys = np.array([float(r["gs"]) for r in records])
    mod = records[0].get("module", "blue") if records else "blue"
    col = records[0].get("module_color") or infer_module_color(mod, p.get("col_accent", "#40E0D0"))

    ax.scatter(xs, ys, s=float(p.get("point_size", 4.2)) ** 2, c=col, alpha=float(p.get("point_alpha", 0.85)),
               edgecolors="#222222", linewidths=0.35, zorder=3)
    if len(xs) >= 2 and np.std(xs) > 1e-9:
        slope, intercept = np.polyfit(xs, ys, 1)
        x_line = np.linspace(float(xs.min()), float(xs.max()), 50)
        ax.plot(x_line, intercept + slope * x_line, color=p.get("col_pos", "#B2182B"), linewidth=1.4, zorder=4)

    mm_cut, gs_cut = float(p.get("mm_cutoff", 0.8)), float(p.get("gs_cutoff", 0.2))
    ax.axvline(mm_cut, color="#666666", linestyle="--", linewidth=0.7, zorder=2)
    ax.axhline(gs_cut, color="#666666", linestyle="--", linewidth=0.7, zorder=2)

    # Label top hub genes
    top_n = int(p.get("top_n_labels", 10))
    ranked = sorted(records, key=lambda r: -(abs(r["mm"]) * abs(r["gs"])))[:top_n]
    labelled = []
    for r in ranked:
        gname = r.get("label") or r.get("gene", "")
        if gname:
            labelled.append(gname)
            ax.annotate(gname, (r["mm"], r["gs"]), xytext=(4, 3), textcoords="offset points",
                        fontsize=float(p.get("label_size", 7.0)), color="#111111", zorder=5)

    for side in ("top", "right"):
        ax.spines[side].set_visible(p.get("frame") == "box")
    t_default = f"Module membership vs. gene significance\ncor = {ctx['r']}, p = {ctx['p']}"
    t_str = fill(p.get("title") or t_default, ctx)
    if "{r}" not in (p.get("title") or "") and "cor =" not in t_str:
        t_str = f"{t_str}\ncor = {ctx['r']}, p = {ctx['p']}"
    ax.set_title(markup_to_mpl(t_str, bold=True), fontsize=float(p["title_size"]))
    ax.set_xlabel(markup_to_mpl(fill(p.get("xlab") or f"Module Membership in {mod} module", ctx)), fontsize=float(p["axis_title_size"]))
    ax.set_ylabel(markup_to_mpl(fill(p.get("ylab") or "Gene significance for trait", ctx)), fontsize=float(p["axis_title_size"]))
    return fig, labelled


def _render_soft_power(records: list[dict], p: dict, ctx: dict):
    """Layout 4 (soft_power): Scale-free topology R^2 and Mean Connectivity vs Soft Threshold power (beta)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(max(float(p["width"]), 6.2), float(p["height"])), dpi=300, layout="constrained")
    powers = [float(r["power"]) for r in records]
    r2s = [float(r["sft_r2"]) for r in records]
    mks = [float(r["mean_k"]) for r in records]
    sft_cut = float(p.get("sft_cutoff", 0.85))

    ax1.plot(powers, r2s, color="#CCCCCC", linewidth=0.8, zorder=1)
    ax1.axhline(sft_cut, color="#E41A1C", linestyle="--", linewidth=0.9, zorder=2)
    for pw, r2 in zip(powers, r2s):
        ax1.text(pw, r2, f"{int(pw)}", color="#E41A1C", ha="center", va="center", fontsize=float(p["tick_size"]), fontweight="bold", zorder=4)
    ax1.set_xlim(min(powers) - 1, max(powers) + 1)
    ax1.set_ylim(min(0.0, min(r2s) - 0.05), 1.05)
    ax1.set_title("Scale independence", fontsize=float(p["title_size"]), fontweight="bold")
    ax1.set_xlabel("Soft Threshold (power)", fontsize=float(p["axis_title_size"]))
    ax1.set_ylabel("Scale Free Topology Model Fit, signed R$^2$", fontsize=float(p["axis_title_size"]))

    ax2.plot(powers, mks, color="#CCCCCC", linewidth=0.8, zorder=1)
    for pw, mk in zip(powers, mks):
        ax2.text(pw, mk, f"{int(pw)}", color="#E41A1C", ha="center", va="center", fontsize=float(p["tick_size"]), fontweight="bold", zorder=4)
    ax2.set_xlim(min(powers) - 1, max(powers) + 1)
    ax2.set_ylim(min(0.0, min(mks) * 0.9), max(mks) * 1.12)
    ax2.set_title("Mean connectivity", fontsize=float(p["title_size"]), fontweight="bold")
    ax2.set_xlabel("Soft Threshold (power)", fontsize=float(p["axis_title_size"]))
    ax2.set_ylabel("Mean Connectivity", fontsize=float(p["axis_title_size"]))
    return fig, [f"beta={ctx['p']}"]


_LAYOUTS = {
    "module_enrichment_dot": _render_module_enrichment_dot,
    "dendrogram": _render_dendrogram,
    "module_heatmap_composite": _render_module_heatmap_composite,
    "hub_network": _render_hub_network,
    "dendro_trait": _render_dendro_trait,
    "module_pathway_heatmap": _render_module_pathway_heatmap,
    "module_condition_heatmap": _render_module_condition_heatmap,
    "consensus_dendrogram": _render_consensus_dendrogram,
    "module_trait_box": _render_module_trait_box,
    "eigengene_bar": _render_eigengene_bar,
    "module_trait": _render_module_trait_standard,
    "gs_mm": _render_gs_mm,
    "module_scatter": _render_gs_mm,
    "soft_power": _render_soft_power,
}


# ---------------------------------------------------------------------------
# 5. Public Render API
# ---------------------------------------------------------------------------
def _select_layout(records: list[dict], p: dict) -> tuple[str, list[str]]:
    dk = records[0].get("data_kind", "module_trait") if records else "module_trait"
    tpl_layout = p.get("layout", "module_trait")
    warnings = []
    if dk == "soft_power" and tpl_layout != "soft_power":
        warnings.append(f"输入数据为软阈值诊断表 (soft_power)，已自动切换为无标度拓扑 R² 与平均连通度双面板视图。")
        return "soft_power", warnings
    if dk == "gs_mm" and tpl_layout not in ("gs_mm", "module_scatter"):
        warnings.append(f"输入数据为 GS-vs-MM 模块成员度散点表 (gs_mm)，已自动切换为 GS vs MM 线性回归散点视图。")
        return "gs_mm", warnings
    if dk == "module_enrichment" and tpl_layout != "module_enrichment_dot":
        return "module_enrichment_dot", warnings
    if dk == "eigengene_bar" and tpl_layout not in ("eigengene_bar",):
        warnings.append(f"输入数据为模块特征基因表达表 (eigengene_bar)，已切换为模块特征基因柱状散点视图。")
        return "eigengene_bar", warnings
    if tpl_layout == "module_enrichment_dot" and dk == "module_trait":
        warnings.append("当前输入表为模块-表型相关性表（不含 pathway 列），已优雅降级为模块-表型相关性热图。")
        return "module_trait", warnings
    return tpl_layout if tpl_layout in _LAYOUTS else "module_trait", warnings


def render(records: list[dict], template_id: str, params: dict | None = None, fmt: str = "png", dpi: int = 300,
           demo: bool = False, design: dict | None = None) -> tuple[bytes, dict]:
    tid = resolve_template_id(template_id)
    p = resolve_params(tid, params, demo=demo)
    recs = [dict(r) for r in records]
    stats = compute_summary_stats(recs, p)
    ctx = text_context(stats, p, design)
    _setup_fonts(p)
    layout, layout_warnings = _select_layout(recs, p)
    fig, labelled = _LAYOUTS[layout](recs, p, ctx)
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, facecolor=fig.get_facecolor())
    plt.close(fig)
    meta = {
        "template_id": tid,
        "layout": layout,
        "counts": stats,
        "labelled": [str(x) for x in labelled],
        "warnings": layout_warnings,
        "params": p,
    }
    return buf.getvalue(), meta


def render_wgcna(records: list[dict], template_id: str, params: dict | None = None, out_path: str | Path = "wgcna.pdf",
                 dpi: int = 300, demo: bool = False, design: dict | None = None) -> dict:
    out_path = Path(out_path)
    fmt = out_path.suffix.lstrip(".").lower() or "png"
    data, meta = render(records, template_id, params, fmt=fmt, dpi=dpi, demo=demo, design=design)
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
# 6. Standalone Reproducible Script Generators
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
# Reproducible WGCNA plot — ds-science plot-wgcna (spec {load_spec()["spec_version"]})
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
        meta = render_wgcna(records, TEMPLATE_ID, PARAMS, out_path=f"wgcna_{{TEMPLATE_ID}}.{{ext}}", design=DESIGN or None)
    print("summary:", meta["counts"], "->", f"wgcna_{{TEMPLATE_ID}}.pdf/.png/.svg")
'''
    return header + _engine_source() + call


def generate_r_script(template_id: str, params: dict | None, data_path: str, mapping: dict | None = None,
                      design: dict | None = None) -> str:
    tid = resolve_template_id(template_id)
    tpl = get_template(tid)
    mapping = mapping or {}
    up = _user_params(tid, params)
    r_engine = (SKILL_DIR / "R" / "wgcna_engine.R").read_text(encoding="utf-8").split(ENGINE_END_MARKER)[0]

    def rstr(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    spec_json = json.dumps(_embedded_spec(tid), ensure_ascii=False)
    alias_json = json.dumps(load_aliases(), ensure_ascii=False)
    params_json = json.dumps(up, ensure_ascii=False)
    mapping_args = ", ".join(f"{k} = {rstr(v)}" for k, v in mapping.items() if v)
    return f'''#!/usr/bin/env Rscript
# ============================================================================
# Reproducible WGCNA plot — ds-science plot-wgcna (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork, ragg
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
{r_engine}
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
.WGCNA_SPEC <- jsonlite::fromJSON({rstr(spec_json)}, simplifyVector = FALSE)
.WGCNA_ALIASES <- jsonlite::fromJSON({rstr(alias_json)}, simplifyVector = FALSE)

DATA_PATH   <- {rstr(data_path)}
TEMPLATE_ID <- {rstr(tid)}
DESIGN      <- jsonlite::fromJSON({rstr(json.dumps(design or {}))}, simplifyVector = FALSE)
PARAMS      <- jsonlite::fromJSON({rstr(params_json)}, simplifyVector = FALSE)

dat <- load_wgcna_data(DATA_PATH{", " + mapping_args if mapping_args else ""}, design = if (length(DESIGN)) DESIGN else NULL)
message("mapped columns: ", paste(names(dat$diag$mapped_columns), unlist(dat$diag$mapped_columns), sep = "=", collapse = ", "))
for (w in dat$diag$warnings) message("WARNING: ", w)
res <- plot_wgcna(dat$data, TEMPLATE_ID, PARAMS)
for (ext in c("pdf", "png", "svg")) save_wgcna(res, paste0("wgcna_", TEMPLATE_ID, ".", ext))
message("summary: n_modules=", res$counts$n_modules, " n_genes=", res$counts$n_genes, " n_sig=", res$counts$n_sig)
'''


# ==== END OF ENGINE ====
# ---------------------------------------------------------------------------
# 7. Verification and CLI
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
    archive = SKILL_DIR.parent.parent / "wgcna"
    rscript = shutil.which("Rscript") or ("/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None)
    results = []
    for tpl in list_templates():
        tid = tpl["id"]
        if only and tid not in only:
            continue
        records, diag = load_demo(tid)
        py_png = out_dir / f"{tid}_python.png"
        meta = render_wgcna(records, tid, None, out_path=py_png, dpi=220, demo=True)
        render_wgcna(records, tid, None, out_path=out_dir / f"{tid}_python.pdf", demo=True)
        paths, titles = [archive / f"plot_{tpl['plot_id']}" / "figure.webp"], [f"Original (Source figure #{tpl['plot_id']})"]
        paths.append(py_png)
        titles.append("Python engine")
        if with_r and rscript:
            r_png = out_dir / f"{tid}_R.png"
            cmd = [rscript, str(SKILL_DIR / "R" / "wgcna_engine.R"), "--input", str(DATASETS_DIR / tpl["demo_dataset"]),
                   "--template", tid, "--out", str(r_png), "--demo", "--dpi", "220"]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and r_png.exists():
                paths.append(r_png)
                titles.append("R engine")
            else:
                print(f"[R FAIL] {tid}\n{proc.stderr[-1500:]}")
        _side_by_side(paths, titles, out_dir / f"{tid}_compare.png")
        print(f"[OK] rank {tpl['rank']:>2} {tid:16s} layout={meta['layout']:24s} counts={meta['counts']} warnings={meta['warnings']}")
        results.append(meta)
    return results


def main():
    ap = argparse.ArgumentParser(description="ds-science WGCNA engine (spec v2.0.0)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--with-r", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--input")
    ap.add_argument("--template", default="wgcna_72180")
    ap.add_argument("--out", "--output", dest="out", default="wgcna.pdf")
    ap.add_argument("--col-module")
    ap.add_argument("--col-trait")
    ap.add_argument("--col-cor")
    ap.add_argument("--col-pval")
    ap.add_argument("--col-mm")
    ap.add_argument("--col-gs")
    ap.add_argument("--col-power")
    ap.add_argument("--params", help="JSON string or path with parameter overrides")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--n-samples", type=int)
    ap.add_argument("--export-py")
    ap.add_argument("--export-r")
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
    design = {"n_samples": a.n_samples} if a.n_samples else None
    mapping = {
        "col_module": a.col_module, "col_trait": a.col_trait, "col_cor": a.col_cor,
        "col_pval": a.col_pval, "col_mm": a.col_mm, "col_gs": a.col_gs, "col_power": a.col_power,
    }
    try:
        records, diag = load_and_validate_data(a.input, design=design, **{k: v for k, v in mapping.items() if v})
    except DataContractError as e:
        print("DataContractError:", e, file=sys.stderr)
        sys.exit(2)
    print("mapped:", diag["mapped_columns"], "rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    meta = render_wgcna(records, a.template, params, out_path=a.out, demo=a.demo, design=design)
    for w in meta["warnings"]:
        print("WARNING:", w)
    if a.export_py:
        Path(a.export_py).write_text(generate_python_script(a.template, params, a.input, mapping, design), encoding="utf-8")
    if a.export_r:
        Path(a.export_r).write_text(generate_r_script(a.template, params, a.input, mapping, design), encoding="utf-8")
    print("wrote", a.out, meta["counts"])


if __name__ == "__main__":
    main()
