#!/usr/bin/env python3
"""
ds-science publication heatmap engine (Python / matplotlib + numpy) — spec v2.0.0
=================================================================================

Single source of truth: ../spec/templates.json and ../spec/column_aliases.json
(shared 1:1 with ../R/heatmap_engine.R).

Supports:
  - Format A (Wide Matrix CSV/TSV): row_id + >=2 numeric sample columns (+ optional row_group, right_label, #col_group row)
  - Format B (Tidy Long Table CSV/TSV): row_id, col_id, value (+ optional size, sig_label, row_group, col_group, right_label, cell_geom)
  - Pure-numpy row/col Z-score scaling (with <3-column caution guardrail & zero-variance row protection)
  - Pure-numpy hierarchical clustering (Euclidean distance, average linkage, within-group ordering)
  - All 10 reference figure top-liked heatmap templates (tile, annotated_tile, split_blocks, dot_matrix, dot_grouped,
    faceted_time_profile, composite_cor, cor_stars, circular_pathway, cnv_chrom)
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


class DataContractError(ValueError):
    """Raised when an input table cannot be mapped to the heatmap DataContract unambiguously."""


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
        if v is None or (isinstance(v, str) and v == "" and k not in ("title", "xlab", "ylab", "legend_title", "size_legend_title")):
            continue
        if isinstance(v, dict) and isinstance(p.get(k), dict):
            merged = dict(p[k])
            merged.update({kk: vv for kk, vv in v.items() if vv is not None})
            p[k] = merged
        else:
            p[k] = v
    # If user overrode col_low / col_mid / col_high explicitly in params, sync palette_hex
    if params and any(k in params for k in ("col_low", "col_mid", "col_high")) and "palette_hex" not in (params or {}):
        p["palette_hex"] = [p["col_low"], p["col_mid"], p["col_high"]]
    return p


# ---------------------------------------------------------------------------
# 2. DataContract loader (Format A: Wide Matrix & Format B: Tidy Long Table)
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


def design_guardrail(design: dict | None = None, n_cols: int | None = None, scale: str = "none") -> dict:
    """Statistical and sample-size guardrails for heatmaps."""
    msgs: list[str] = []
    level = "ok"
    if str(scale).lower() == "row" and n_cols is not None and n_cols < 3:
        level = "caution"
        msgs.append(
            f"⚠️ 行方向 Z-score 标准化 (scale='row') 在列数 < 3（当前仅 {n_cols} 列）时会退化为 ±0.707 或 ±1，完全丢失差异幅度信息；"
            "建议改用 scale='none' 直接展示原始表达量或 log2FC。"
        )
    if design:
        try:
            n1 = int(design.get("n_group1") or 0)
            n2 = int(design.get("n_group2") or 0)
        except (TypeError, ValueError):
            n1, n2 = 0, 0
        if n1 > 0 and n2 > 0:
            n = min(n1, n2)
            if n < 2:
                level = "block"
                msgs.append(
                    f"⛔ 设计为 {n1} vs {n2}，无生物学重复：组内方差无法估计，热图单元格显著性星号 (* / **) 在统计上不成立。"
                )
            elif n < 3:
                if level != "block":
                    level = "caution"
                msgs.append(f"⚠️ 设计为 {n1} vs {n2}：每组仅 2 个生物学重复，统计功效较低，请在图注中注明样本量。")
            elif design.get("paired"):
                msgs.append("配对设计：请确认上游检验或相关性模型已纳入配对协变量。")
    elif level == "ok":
        level = "unknown"
    return {"level": level, "messages": msgs}


def _pval_to_stars(val_str: str, is_pval_col: bool) -> str:
    s = (val_str or "").strip()
    if not s or s.upper() == "NA":
        return ""
    if is_pval_col and _is_number(s):
        pv = float(s)
        if 0.0 <= pv <= 1.0:
            if pv < 0.001:
                return "***"
            if pv < 0.01:
                return "**"
            if pv < 0.05:
                return "*"
            return ""
    return s


def load_and_validate_data(
    source,
    col_row: str | None = None,
    col_col: str | None = None,
    col_value: str | None = None,
    col_size: str | None = None,
    col_sig: str | None = None,
    col_row_group: str | None = None,
    col_col_group: str | None = None,
    scale: str = "none",
    design: dict | None = None,
) -> tuple[list[dict], dict]:
    """Load and validate either Format A (Wide Matrix) or Format B (Tidy Long Table).

    Raises DataContractError if columns cannot be mapped unambiguously.
    """
    headers, body = _read_table(source)
    if not body:
        raise DataContractError(f"输入表没有数据行。当前表头：{headers}")
    al = load_aliases()
    for name, c in (
        ("col_row", col_row),
        ("col_col", col_col),
        ("col_value", col_value),
        ("col_size", col_size),
        ("col_sig", col_sig),
        ("col_row_group", col_row_group),
        ("col_col_group", col_col_group),
    ):
        if c and c not in headers:
            raise DataContractError(f"{name}={c!r} 不在表头中。可用列：{headers}")

    used: set[str] = set()
    warnings: list[str] = []

    # Check if this is Format B (Tidy Long Table)
    cand_row = col_row or _match_exact(headers, al["row_id"], set())
    cand_col = col_col or _match_exact(headers, al["col_id"], {cand_row} if cand_row else set())
    cand_val = col_value or _match_exact(headers, al["value"], {x for x in (cand_row, cand_col) if x})

    is_long = bool(col_col or col_value or (cand_col is not None and cand_val is not None))

    idx = {h: i for i, h in enumerate(headers)}

    def cell(row: list[str], col: str | None) -> str:
        if col is None or col not in idx:
            return ""
        i = idx[col]
        return row[i].strip() if i < len(row) else ""

    records: list[dict] = []
    row_order: list[str] = []
    col_order: list[str] = []
    seen_rows: set[str] = set()
    seen_cols: set[str] = set()
    col_callouts: dict[str, str] = {}

    if is_long:
        if cand_row is None:
            if "" in headers:
                cand_row = ""
            else:
                cand_row = headers[0]
                warnings.append(f"长表未匹配到标准 row_id 列名，已使用首列 '{cand_row}' 作为行标识。")
        if cand_col is None:
            raise DataContractError(f"长表模式缺少列标识 (col_id / sample / condition / cluster)。当前表头：{headers}")
        if cand_val is None:
            raise DataContractError(f"长表模式缺少数值列 (value / zscore / log2FC / cor)。当前表头：{headers}")
        used.update({cand_row, cand_col, cand_val})

        c_size = col_size or _match_exact(headers, al["optional"]["size"], used)
        if c_size:
            used.add(c_size)
        c_sig = col_sig or _match_exact(headers, al["optional"]["sig_label"], used)
        if c_sig:
            used.add(c_sig)
        c_rg = col_row_group or _match_exact(headers, al["optional"]["row_group"], used)
        if c_rg:
            used.add(c_rg)
        c_cg = col_col_group or _match_exact(headers, al["optional"]["col_group"], used)
        if c_cg:
            used.add(c_cg)
        c_rl = _match_exact(headers, al["optional"]["right_label"], used)
        if c_rl:
            used.add(c_rl)
        c_geom = _match_exact(headers, al["optional"]["cell_geom"], used)
        if c_geom:
            used.add(c_geom)

        pval_norms = {_norm(x) for x in al.get("p_value_columns", [])}
        is_pval_sig = bool(c_sig and _norm(c_sig) in pval_norms)

        dropped = 0
        for r_idx, row in enumerate(body):
            rid = cell(row, cand_row) or f"Row_{r_idx + 1}"
            cid = cell(row, cand_col)
            vs = cell(row, cand_val)
            if not cid or not _is_number(vs):
                dropped += 1
                continue
            v = float(vs)
            sz_s = cell(row, c_size)
            sz = float(sz_s) if _is_number(sz_s) else None
            sig_s = _pval_to_stars(cell(row, c_sig), is_pval_sig) if c_sig else ""
            rg_s = cell(row, c_rg)
            cg_s = cell(row, c_cg)
            rl_s = cell(row, c_rl)
            gm_s = cell(row, c_geom)
            if rid not in seen_rows:
                seen_rows.add(rid)
                row_order.append(rid)
            if cid not in seen_cols:
                seen_cols.add(cid)
                col_order.append(cid)
            records.append({
                "row_id": rid,
                "col_id": cid,
                "value": v,
                "size": sz,
                "sig_label": sig_s,
                "row_group": rg_s,
                "col_group": cg_s,
                "right_label": rl_s,
                "cell_geom": gm_s,
                "col_callout": "",
            })
        if not records:
            raise DataContractError(
                f"长表列 row_id='{cand_row}', col_id='{cand_col}', value='{cand_val}' 中没有有效数值行。当前表头：{headers}"
            )
        if dropped:
            warnings.append(f"长表已跳过 {dropped} 行缺失或非数值记录，保留 {len(records)} 个有效单元格。")
        mapped_columns = {"format": "long", "row_id": cand_row, "col_id": cand_col, "value": cand_val}
        opt_cols = {
            k: v
            for k, v in (
                ("size", c_size),
                ("sig_label", c_sig),
                ("row_group", c_rg),
                ("col_group", c_cg),
                ("right_label", c_rl),
                ("cell_geom", c_geom),
            )
            if v is not None
        }
    else:
        # Format A: Wide Matrix
        if cand_row is None:
            if "" in headers:
                cand_row = ""
            else:
                for h in headers:
                    i = idx[h]
                    vals = [r[i].strip() for r in body[:50] if i < len(r) and r[i].strip()]
                    if vals and sum(_is_number(v) for v in vals) < 0.5 * len(vals):
                        cand_row = h
                        break
        if cand_row is None:
            cand_row = headers[0]
            warnings.append(f"宽矩阵未找到明确的基因/特征标识列，已将首列 '{cand_row}' 作为 row_id。")
        used.add(cand_row)

        c_rg = col_row_group or _match_exact(headers, al["optional"]["row_group"], used)
        if c_rg:
            used.add(c_rg)
        c_rl = _match_exact(headers, al["optional"]["right_label"], used)
        if c_rl:
            used.add(c_rl)

        # Separate metadata rows (#col_group, #col_callout) from data rows
        cg_keys = {_norm(k) for k in al["wide_meta_row_keys"]["col_group"]}
        cc_keys = {_norm(k) for k in al["wide_meta_row_keys"]["col_callout"]}
        meta_col_groups: dict[str, str] = {}
        data_rows: list[list[str]] = []
        for row in body:
            rkey = _norm(cell(row, cand_row))
            if rkey in cg_keys or cell(row, cand_row).startswith("#col_group"):
                for h in headers:
                    if h not in used:
                        meta_col_groups[h] = cell(row, h)
            elif rkey in cc_keys or cell(row, cand_row).startswith("#col_callout"):
                for h in headers:
                    if h not in used and cell(row, h):
                        col_callouts[h] = cell(row, h)
            else:
                data_rows.append(row)

        if not data_rows:
            raise DataContractError(f"宽表除去元数据行后没有有效数据行。当前表头：{headers}")

        # Candidate numeric sample columns
        val_cols: list[str] = []
        for h in headers:
            if h in used or not h:
                continue
            i = idx[h]
            vals = [r[i].strip() for r in data_rows[:60] if i < len(r) and r[i].strip() and r[i].strip().upper() != "NA"]
            if vals and sum(_is_number(v) for v in vals) >= 0.6 * len(vals):
                val_cols.append(h)

        if len(val_cols) < 2:
            raise DataContractError(
                f"无法将该表识别为有效的热图数据（既不是包含 row_id/col_id/value 的长表，也不是包含 >=2 个数值样本列的宽矩阵；"
                f"当前识别到的数值列仅有 {val_cols}）。当前表头：{headers}。"
            )

        col_order = list(val_cols)
        dropped = 0
        for r_idx, row in enumerate(data_rows):
            rid = cell(row, cand_row) or f"Row_{r_idx + 1}"
            if rid in seen_rows:
                rid = f"{rid}_{r_idx + 1}"
            rg_s = cell(row, c_rg) if c_rg else ""
            rl_s = cell(row, c_rl) if c_rl else ""
            row_cells = []
            for cid in val_cols:
                vs = cell(row, cid)
                if _is_number(vs):
                    row_cells.append((cid, float(vs)))
            if not row_cells:
                dropped += 1
                continue
            seen_rows.add(rid)
            row_order.append(rid)
            for cid, v in row_cells:
                records.append({
                    "row_id": rid,
                    "col_id": cid,
                    "value": v,
                    "size": None,
                    "sig_label": "",
                    "row_group": rg_s,
                    "col_group": meta_col_groups.get(cid, ""),
                    "right_label": rl_s,
                    "cell_geom": "tile",
                    "col_callout": col_callouts.get(cid, ""),
                })
        mapped_columns = {"format": "wide", "row_id": cand_row, "value_columns": val_cols}
        opt_cols = {k: v for k, v in (("row_group", c_rg), ("right_label", c_rl)) if v is not None}
        if meta_col_groups:
            opt_cols["col_group"] = "#col_group"
        if col_callouts:
            opt_cols["col_callout"] = "#col_callout"

    # Apply scaling if requested at load time or check zero-variance rows
    records, scale_warns = apply_scaling(records, row_order, col_order, scale=scale)
    warnings.extend(scale_warns)

    guard = design_guardrail(design, n_cols=len(col_order), scale=scale)
    warnings.extend(guard["messages"])

    diag = {
        "input_format": mapped_columns["format"],
        "n_input_rows": len(body),
        "n_rows": len(row_order),
        "n_cols": len(col_order),
        "n_cells": len(records),
        "row_order": row_order,
        "col_order": col_order,
        "mapped_columns": mapped_columns,
        "optional_columns": opt_cols,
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
# 3. Scaling (Z-score) & Hierarchical Clustering in pure NumPy
# ---------------------------------------------------------------------------
def apply_scaling(records: list[dict], row_order: list[str] | None = None, col_order: list[str] | None = None, scale: str = "none") -> tuple[list[dict], list[str]]:
    """Apply row or column Z-score normalization safely (setting zero-variance rows/cols to 0.0 with a warning)."""
    mode = str(scale or "none").lower()
    recs = [dict(r) for r in records]
    for r in recs:
        r.setdefault("raw_value", r["value"])
    if mode not in ("row", "col"):
        return recs, []

    if row_order is None:
        row_order = list(dict.fromkeys(r["row_id"] for r in recs))
    if col_order is None:
        col_order = list(dict.fromkeys(r["col_id"] for r in recs))
    r_idx = {rid: i for i, rid in enumerate(row_order)}
    c_idx = {cid: j for j, cid in enumerate(col_order)}
    mat = np.full((len(row_order), len(col_order)), np.nan, dtype=float)
    for r in recs:
        mat[r_idx[r["row_id"]], c_idx[r["col_id"]]] = float(r["raw_value"])

    warns: list[str] = []
    zero_ids: list[str] = []
    if mode == "row":
        for i, rid in enumerate(row_order):
            row_v = mat[i, :]
            valid = ~np.isnan(row_v)
            nv = int(valid.sum())
            if nv < 2:
                mat[i, valid] = 0.0
                zero_ids.append(rid)
            else:
                mu = float(np.mean(row_v[valid]))
                sd = float(np.std(row_v[valid], ddof=1))
                if sd <= 1e-12 or math.isnan(sd):
                    mat[i, valid] = 0.0
                    zero_ids.append(rid)
                else:
                    mat[i, valid] = (row_v[valid] - mu) / sd
        if zero_ids:
            warns.append(
                f"检测到 {len(zero_ids)} 行方差为 0（如 {', '.join(zero_ids[:3])}），行 Z-score 已安全置为 0.0（避免产生 NaN）。"
            )
    elif mode == "col":
        for j, cid in enumerate(col_order):
            col_v = mat[:, j]
            valid = ~np.isnan(col_v)
            nv = int(valid.sum())
            if nv < 2:
                mat[valid, j] = 0.0
                zero_ids.append(cid)
            else:
                mu = float(np.mean(col_v[valid]))
                sd = float(np.std(col_v[valid], ddof=1))
                if sd <= 1e-12 or math.isnan(sd):
                    mat[valid, j] = 0.0
                    zero_ids.append(cid)
                else:
                    mat[valid, j] = (col_v[valid] - mu) / sd
        if zero_ids:
            warns.append(
                f"检测到 {len(zero_ids)} 列方差为 0（如 {', '.join(zero_ids[:3])}），列 Z-score 已安全置为 0.0（避免产生 NaN）。"
            )

    for r in recs:
        v = mat[r_idx[r["row_id"]], c_idx[r["col_id"]]]
        r["value"] = float(0.0 if np.isnan(v) else v)
    return recs, warns


def _agglomerative_order(mat: np.ndarray) -> list[int]:
    """Pure-numpy average-linkage (UPGMA) hierarchical clustering leaf order."""
    n = mat.shape[0]
    if n <= 2:
        return list(range(n))
    clean = np.where(np.isnan(mat), 0.0, mat)
    diff = clean[:, None, :] - clean[None, :, :]
    dist = np.sqrt(np.sum(diff * diff, axis=-1))
    np.fill_diagonal(dist, np.inf)

    clusters: dict[int, list[int]] = {i: [i] for i in range(n)}
    sizes: dict[int, int] = {i: 1 for i in range(n)}
    active = list(range(n))
    dmat = dist.copy()

    for _ in range(n - 1):
        # Find pair with minimum distance among active clusters
        sub_idx = np.ix_(active, active)
        sub = dmat[sub_idx]
        flat_min = int(np.argmin(sub))
        ia, ib = divmod(flat_min, len(active))
        if ia == ib:
            ib = (ia + 1) % len(active)
        if ia > ib:
            ia, ib = ib, ia
        ca, cb = active[ia], active[ib]
        na, nb = sizes[ca], sizes[cb]
        # Update UPGMA distances to ca
        for ck in active:
            if ck in (ca, cb):
                continue
            d_new = (na * dmat[ca, ck] + nb * dmat[cb, ck]) / (na + nb)
            dmat[ca, ck] = dmat[ck, ca] = d_new
        clusters[ca] = clusters[ca] + clusters[cb]
        sizes[ca] = na + nb
        active.pop(ib)

    return clusters[active[0]]


def _build_matrix(records: list[dict], p: dict) -> tuple[list[str], list[str], np.ndarray, dict, list[str]]:
    """Construct ordered (row_ids, col_ids, val_mat, aux_dict, warnings) with scaling & clustering."""
    row_order = list(dict.fromkeys(r["row_id"] for r in records))
    col_order = list(dict.fromkeys(r["col_id"] for r in records))
    warnings: list[str] = []

    scale_mode = str(p.get("scale") or "none").lower()
    if scale_mode in ("row", "col"):
        records, sw = apply_scaling(records, row_order, col_order, scale=scale_mode)
        warnings.extend(sw)
        g = design_guardrail(None, n_cols=len(col_order), scale=scale_mode)
        warnings.extend(g["messages"])

    r_idx = {rid: i for i, rid in enumerate(row_order)}
    c_idx = {cid: j for j, cid in enumerate(col_order)}
    R, C = len(row_order), len(col_order)
    val_mat = np.full((R, C), np.nan, dtype=float)
    size_mat = np.full((R, C), np.nan, dtype=float)
    sig_mat = [["" for _ in range(C)] for _ in range(R)]
    geom_mat = [["tile" for _ in range(C)] for _ in range(R)]
    row_groups = ["" for _ in range(R)]
    right_labels = ["" for _ in range(R)]
    col_groups = ["" for _ in range(C)]
    col_callouts = ["" for _ in range(C)]

    for r in records:
        i, j = r_idx[r["row_id"]], c_idx[r["col_id"]]
        val_mat[i, j] = float(r["value"])
        if r.get("size") is not None:
            size_mat[i, j] = float(r["size"])
        if r.get("sig_label"):
            sig_mat[i][j] = str(r["sig_label"])
        if r.get("cell_geom"):
            geom_mat[i][j] = str(r["cell_geom"])
        if r.get("row_group") and not row_groups[i]:
            row_groups[i] = str(r["row_group"])
        if r.get("right_label") and not right_labels[i]:
            right_labels[i] = str(r["right_label"])
        if r.get("col_group") and not col_groups[j]:
            col_groups[j] = str(r["col_group"])
        if r.get("col_callout") and not col_callouts[j]:
            col_callouts[j] = str(r["col_callout"])

    # Row clustering (within row_group blocks if row_groups present)
    if p.get("cluster_rows") and R > 2:
        if any(row_groups):
            new_r_order: list[int] = []
            seen_g: list[str] = list(dict.fromkeys(row_groups))
            for g in seen_g:
                idxs = [i for i, rg in enumerate(row_groups) if rg == g]
                if len(idxs) > 2:
                    sub_ord = _agglomerative_order(val_mat[idxs, :])
                    new_r_order.extend(idxs[k] for k in sub_ord)
                else:
                    new_r_order.extend(idxs)
        else:
            new_r_order = _agglomerative_order(val_mat)
        row_order = [row_order[i] for i in new_r_order]
        val_mat = val_mat[new_r_order, :]
        size_mat = size_mat[new_r_order, :]
        sig_mat = [sig_mat[i] for i in new_r_order]
        geom_mat = [geom_mat[i] for i in new_r_order]
        row_groups = [row_groups[i] for i in new_r_order]
        right_labels = [right_labels[i] for i in new_r_order]

    # Column clustering (within col_group blocks if col_groups present)
    if p.get("cluster_cols") and C > 2:
        if any(col_groups):
            new_c_order: list[int] = []
            seen_cg: list[str] = list(dict.fromkeys(col_groups))
            for g in seen_cg:
                idxs = [j for j, cg in enumerate(col_groups) if cg == g]
                if len(idxs) > 2:
                    sub_ord = _agglomerative_order(val_mat[:, idxs].T)
                    new_c_order.extend(idxs[k] for k in sub_ord)
                else:
                    new_c_order.extend(idxs)
        else:
            new_c_order = _agglomerative_order(val_mat.T)
        col_order = [col_order[j] for j in new_c_order]
        val_mat = val_mat[:, new_c_order]
        size_mat = size_mat[:, new_c_order]
        sig_mat = [[row[j] for j in new_c_order] for row in sig_mat]
        geom_mat = [[row[j] for j in new_c_order] for row in geom_mat]
        col_groups = [col_groups[j] for j in new_c_order]
        col_callouts = [col_callouts[j] for j in new_c_order]

    aux = {
        "size_mat": size_mat,
        "sig_mat": sig_mat,
        "geom_mat": geom_mat,
        "row_groups": row_groups,
        "right_labels": right_labels,
        "col_groups": col_groups,
        "col_callouts": col_callouts,
    }
    return row_order, col_order, val_mat, aux, warnings


# ---------------------------------------------------------------------------
# 4. Shared typography, markup, and colormap helpers
# ---------------------------------------------------------------------------
_MARK_RE = re.compile(r"(\*[^*\n]+\*|_\{[^}]*\}|\^\{[^}]*\})")


def _mt_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch == " ":
            out.append(r"\ ")
        elif ch in "{}_#%&$":
            out.append("\\" + ch)
        elif ch == "^":
            out.append(r"\^{}")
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
                cmd = r"\mathbf" if bold else r"\mathrm"
                out.append("$" + part[0] + "{" + cmd + "{" + _mt_escape(part[2:-1]) + "}}$")
            else:
                out.append(part.replace("$", r"\$"))
        lines.append("".join(out))
    return "\n".join(lines)


def _setup_fonts(p: dict):
    fam = p.get("font_family") or "Arial"
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = [fam, "Arial", "Helvetica", "DejaVu Sans"]
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    plt.rcParams["svg.fonttype"] = "none"


def _make_cmap(p: dict) -> mcolors.LinearSegmentedColormap:
    pal = p.get("palette_hex") or [p.get("col_low", "#2166AC"), p.get("col_mid", "#F7F7F7"), p.get("col_high", "#B2182B")]
    return mcolors.LinearSegmentedColormap.from_list("plottie_hm", list(pal), N=256)


def _get_vlim(val_mat: np.ndarray, p: dict) -> tuple[float, float]:
    valid = val_mat[~np.isnan(val_mat)]
    if valid.size == 0:
        return -1.0, 1.0
    vmin = p.get("vmin")
    vmax = p.get("vmax")
    if vmin is None or vmax is None:
        lo, hi = float(np.min(valid)), float(np.max(valid))
        if lo < 0 < hi:
            m = max(abs(lo), abs(hi))
            vmin = -m if vmin is None else float(vmin)
            vmax = m if vmax is None else float(vmax)
        else:
            vmin = lo if vmin is None else float(vmin)
            vmax = (hi if hi > lo else lo + 1.0) if vmax is None else float(vmax)
    return float(vmin), float(vmax)


def _layout_ok(records: list[dict], p: dict) -> tuple[bool, str]:
    need = p.get("requires", [])
    for req in need:
        if req == "size" and not any(r.get("size") is not None for r in records):
            return False, "该模板的点阵版式需要 size 列（如表达细胞比例 pct_exp）"
        if req == "row_group" and len({r.get("row_group") for r in records if r.get("row_group")}) < 2:
            return False, "该模板的分块版式需要 row_group 列（至少 2 个行分组）"
        if req == "col_group" and len({r.get("col_group") for r in records if r.get("col_group")}) < 2:
            return False, "该模板需要 col_group 列（至少 2 个列分组）"
    return True, ""


# ---------------------------------------------------------------------------
# 5. Layout Renderers (10 reference figure Templates)
# ---------------------------------------------------------------------------
def _draw_colorbar(fig, rect: list[float], cmap, norm, title: str = "", horizontal: bool = False,
                   fs: float = 7.5, ticks: list[float] | None = None, tick_labels: list[str] | None = None,
                   outline: bool = False, title_pos: str = "top"):
    cax = fig.add_axes(rect)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cb = fig.colorbar(sm, cax=cax, orientation="horizontal" if horizontal else "vertical")
    if ticks is not None:
        cb.set_ticks(ticks)
    if tick_labels is not None:
        cb.set_ticklabels(tick_labels)
    cb.ax.tick_params(labelsize=fs, length=2.5, width=0.5, pad=2)
    for sp in cb.ax.spines.values():
        sp.set_visible(outline)
        if outline:
            sp.set_linewidth(0.7)
            sp.set_edgecolor("#111111")
    if title:
        if title_pos == "top":
            cb.ax.set_title(title, fontsize=fs * 1.05, pad=4, loc="center")
        elif title_pos == "right_rot":
            cb.ax.set_ylabel(title, fontsize=fs * 1.05, rotation=90, labelpad=6)
    return cb


def _render_tile(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Standard & anatomical brain-region Z-score tile heatmap (e.g. heatmap_6423)."""
    R, C = len(row_ids), len(col_ids)
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    has_top_group = any(aux["col_groups"])
    top_y = 0.80 if has_top_group else (0.84 if p.get("title") else 0.86)
    bot_y = 0.28 if p.get("show_col_names", True) else 0.10
    left_x = 0.14 if (p.get("show_row_names", True) and C > 20) else (0.22 if p.get("show_row_names", True) else 0.08)
    right_x = 0.88 if p.get("legend_position", "right") == "right" else 0.94

    ax = fig.add_axes([left_x, bot_y, right_x - left_x, top_y - bot_y])
    ax.set_xlim(0, C)
    ax.set_ylim(R, 0)

    bcol = p.get("cell_border_color")
    bw = float(p.get("cell_border_width") or 0.0)
    use_border = bcol and str(bcol).lower() != "none" and bw > 0
    show_txt = bool(p.get("show_cell_text"))
    fs_txt = float(p.get("cell_text_size", 7.0))

    for i in range(R):
        for j in range(C):
            v = val_mat[i, j]
            fc = "#EAEAEA" if np.isnan(v) else cmap(norm(v))
            rect = mpatches.Rectangle(
                (j, i), 1.0, 1.0,
                facecolor=fc,
                edgecolor=bcol if use_border else fc,
                linewidth=bw if use_border else 0.0,
            )
            ax.add_patch(rect)
            st = aux["sig_mat"][i][j]
            if show_txt and st:
                ax.text(j + 0.5, i + 0.52, st, ha="center", va="center", fontsize=fs_txt, color=p.get("cell_text_color", "#111111"))

    obcol = p.get("outer_border_color")
    obw = float(p.get("outer_border_width") or 0.0)
    for sp in ax.spines.values():
        if obcol and str(obcol).lower() != "none" and obw > 0:
            sp.set_visible(True)
            sp.set_edgecolor(obcol)
            sp.set_linewidth(obw)
        else:
            sp.set_visible(False)

    if p.get("show_row_names", True):
        ax.set_yticks(np.arange(R) + 0.5)
        fstyle = "italic" if p.get("row_italic") else "normal"
        ax.set_yticklabels(row_ids, fontsize=float(p.get("row_label_size", 8.0)), fontstyle=fstyle)
    else:
        ax.set_yticks([])

    if p.get("show_col_names", True):
        ax.set_xticks(np.arange(C) + 0.5)
        ang = float(p.get("col_names_angle", 45))
        ha = "right" if 0 < ang < 90 else "center"
        ax.set_xticklabels(col_ids, fontsize=float(p.get("col_label_size", 7.2)), rotation=ang, ha=ha, rotation_mode="anchor")
    else:
        ax.set_xticks([])
    ax.tick_params(axis="both", length=0, pad=3)

    if p.get("title"):
        fig.text((left_x + right_x) / 2, top_y + 0.05, markup_to_mpl(p["title"], bold=bool(p.get("title_bold"))),
                 ha="center", va="bottom", fontsize=float(p.get("title_size", 9.5)))

    # Colorbar on the right
    fs_leg = float(p.get("legend_size", 7.5))
    ltitle = p.get("legend_title", "")
    if p.get("legend_position", "right") == "right":
        cax_rect = [right_x + 0.015, bot_y, 0.014, top_y - bot_y]
        ticks = [vmin, 0.0, 1.0, vmax] if (vmin == -1.0 and vmax == 2.0) else [vmin, (vmin + vmax) / 2, vmax]
        _draw_colorbar(fig, cax_rect, cmap, norm, title="", horizontal=False, fs=fs_leg, ticks=ticks)
        if ltitle:
            fig.text(right_x + 0.02, top_y + 0.025, ltitle, ha="center", va="bottom", fontsize=fs_leg * 1.02)
    return fig


def _render_annotated_tile(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Tile heatmap with top sample-group color bar and italic row names (e.g. heatmap_103372)."""
    R, C = len(row_ids), len(col_ids)
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    left_x, right_x = 0.27, 0.83
    bot_y, top_y = 0.05, 0.85
    ax = fig.add_axes([left_x, bot_y, right_x - left_x, top_y - bot_y])
    ax.set_xlim(0, C)
    ax.set_ylim(R, 0)

    for i in range(R):
        for j in range(C):
            v = val_mat[i, j]
            fc = "#111111" if np.isnan(v) else cmap(norm(v))
            ax.add_patch(mpatches.Rectangle((j, i), 1.0, 1.0, facecolor=fc, edgecolor=fc, linewidth=0.0))

    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor(p.get("outer_border_color") or "#111111")
        sp.set_linewidth(float(p.get("outer_border_width") or 0.9))

    ax.set_yticks(np.arange(R) + 0.5)
    ax.set_yticklabels(row_ids, fontsize=float(p.get("row_label_size", 9.8)),
                       fontstyle="italic" if p.get("row_italic", True) else "normal")
    if p.get("show_col_names"):
        ax.set_xticks(np.arange(C) + 0.5)
        ax.set_xticklabels(col_ids, fontsize=float(p.get("col_label_size", 8.0)), rotation=45, ha="right")
    else:
        ax.set_xticks([])
    ax.tick_params(axis="both", length=0, pad=4)

    # Top annotation bar
    cgroups = aux["col_groups"]
    if any(cgroups):
        ax_top = fig.add_axes([left_x, top_y + 0.018, right_x - left_x, 0.022])
        ax_top.set_xlim(0, C)
        ax_top.set_ylim(0, 1)
        ax_top.axis("off")
        gpal = p.get("top_group_palette") or {}
        default_cols = ["#8ECAE6", "#CC6677", "#88CCEE", "#DDCC77", "#117733"]
        uniq_g = list(dict.fromkeys(g for g in cgroups if g))
        for idx_g, g in enumerate(uniq_g):
            gpal.setdefault(g, default_cols[idx_g % len(default_cols)])
        for j, cg in enumerate(cgroups):
            if cg:
                ax_top.add_patch(mpatches.Rectangle((j, 0), 1.0, 1.0, facecolor=gpal[cg], edgecolor="none"))
        for g in uniq_g:
            js = [j for j, cg in enumerate(cgroups) if cg == g]
            mid_j = (min(js) + max(js) + 1.0) / 2.0
            ax_top.text(mid_j, 1.45, g, ha="center", va="bottom", fontsize=float(p.get("col_label_size", 10.5)))

    # Right colorbar
    _draw_colorbar(
        fig, [right_x + 0.03, bot_y + 0.25, 0.055, 0.26], cmap, norm,
        title=p.get("legend_title", ""), horizontal=False,
        fs=float(p.get("legend_size", 7.2)), ticks=[-1, 0, 1, 2]
    )
    return fig


def _render_split_blocks(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Vertically split multi-block Z-score heatmap (e.g. heatmap_103354)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    rgroups = aux["row_groups"]
    block_order = p.get("block_order") or list(dict.fromkeys(g for g in rgroups if g))
    if not block_order:
        block_order = ["All"]
        rgroups = ["All"] * len(row_ids)

    blocks = []
    for bname in block_order:
        idxs = [i for i, rg in enumerate(rgroups) if rg == bname]
        if idxs:
            blocks.append((bname, idxs))

    n_blocks = len(blocks)
    C = len(col_ids)
    left_x, right_x = 0.16, 0.96
    top_start = 0.93
    bot_end = 0.11
    gap = 0.045
    avail_h = (top_start - bot_end) - gap * (n_blocks - 1)
    total_rows = sum(len(idxs) for _, idxs in blocks)

    cgroups = aux["col_groups"]
    gpal = dict(p.get("top_group_palette") or {})
    default_cols = ["#8ECAE6", "#CC6677", "#88CCEE", "#DDCC77"]
    uniq_cg = list(dict.fromkeys(g for g in cgroups if g))
    for idx_g, g in enumerate(uniq_cg):
        gpal.setdefault(g, default_cols[idx_g % len(default_cols)])

    cur_top = top_start
    for b_idx, (bname, idxs) in enumerate(blocks):
        bh = avail_h * (len(idxs) / max(total_rows, 1))
        bar_h = 0.008
        hm_h = bh - bar_h - 0.004
        y0 = cur_top - bh

        # Top sample-group color bar above each block
        if any(cgroups):
            ax_bar = fig.add_axes([left_x, y0 + hm_h + 0.004, right_x - left_x, bar_h])
            ax_bar.set_xlim(0, C)
            ax_bar.set_ylim(0, 1)
            ax_bar.axis("off")
            for j, cg in enumerate(cgroups):
                if cg:
                    ax_bar.add_patch(mpatches.Rectangle((j, 0), 1.0, 1.0, facecolor=gpal[cg], edgecolor="none"))
            if b_idx == 0:
                for g in uniq_cg:
                    js = [j for j, cg in enumerate(cgroups) if cg == g]
                    mid_j = (min(js) + max(js) + 1.0) / 2.0
                    ax_bar.text(mid_j, 1.6, g, ha="center", va="bottom", fontsize=float(p.get("col_label_size", 10.0)))

        ax = fig.add_axes([left_x, y0, right_x - left_x, hm_h])
        sub_mat = val_mat[idxs, :]
        nb = len(idxs)
        ax.set_xlim(0, C)
        ax.set_ylim(nb, 0)
        for i in range(nb):
            for j in range(C):
                v = sub_mat[i, j]
                fc = "#111111" if np.isnan(v) else cmap(norm(v))
                ax.add_patch(mpatches.Rectangle((j, i), 1.0, 1.0, facecolor=fc, edgecolor="#1A1A1A", linewidth=0.12))
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.text(-0.06, 0.5, bname, transform=ax.transAxes, rotation=90, ha="right", va="center",
                fontsize=float(p.get("row_label_size", 10.0)))
        cur_top = y0 - gap

    # Bottom horizontal colorbar with inner white ticks
    cax = fig.add_axes([left_x + 0.05, 0.042, (right_x - left_x) - 0.10, 0.032])
    grad = np.linspace(vmin, vmax, 256).reshape(1, -1)
    cax.imshow(grad, aspect="auto", cmap=cmap, norm=norm, extent=[vmin, vmax, 0, 1])
    for sp in cax.spines.values():
        sp.set_visible(False)
    cax.set_yticks([])
    cax.set_xticks([-2, -1, 0, 1, 2])
    cax.tick_params(axis="x", labelsize=float(p.get("legend_size", 9.5)), length=4, direction="in", color="white", pad=3)
    return fig


def _render_dot_matrix(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Single-cell lineage marker dot-heatmap with dashed group boxes & cluster brackets (heatmap_105832)."""
    R, C = len(row_ids), len(col_ids)
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    left_x, right_x = 0.18, 0.87
    bot_y, top_y = 0.24, 0.96
    ax = fig.add_axes([left_x, bot_y, right_x - left_x, top_y - bot_y])
    ax.set_xlim(-0.6, C - 0.4)
    ax.set_ylim(R - 0.4, -0.6)

    size_mat = aux["size_mat"]
    valid_sz = size_mat[~np.isnan(size_mat)]
    smax = float(np.max(valid_sz)) if valid_sz.size else 100.0
    smax = max(smax, 75.0)
    dmin = float(p.get("dot_min_size", 1.4))
    dmax = float(p.get("dot_max_size", 8.6))

    xs, ys, ss, cs = [], [], [], []
    for i in range(R):
        for j in range(C):
            v = val_mat[i, j]
            if np.isnan(v):
                continue
            sz = size_mat[i, j]
            if np.isnan(sz):
                sz = 25.0
            diam = dmin + (dmax - dmin) * math.sqrt(max(sz, 0.0) / smax)
            xs.append(j)
            ys.append(i)
            ss.append(diam ** 2)
            cs.append(cmap(norm(v)))

    ax.scatter(xs, ys, s=ss, c=cs, edgecolors="none", zorder=3)

    # Classic L-frame (left & bottom spines)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(0.8)
    ax.spines["bottom"].set_linewidth(0.8)

    ax.set_yticks(np.arange(R))
    ax.set_yticklabels(row_ids, fontsize=float(p.get("row_label_size", 7.2)))
    ax.set_xticks(np.arange(C))
    col_labels = [markup_to_mpl(c) for c in col_ids]
    ax.set_xticklabels(col_labels, fontsize=float(p.get("col_label_size", 7.0)), rotation=90, ha="center", va="top")
    ax.tick_params(axis="both", length=3, width=0.7, pad=2)

    # Color X tick labels by lineage cluster group
    col_palette = {
        "CM": "#9E3B6E",
        "TMSB10": "#7B4EA3",
        "EC": "#3A6899",
        "MC-FB": "#2E7278",
    }
    tail_cols = ["#D4BE46", "#A3A83B", "#7B8B35", "#6E3572", "#8C569B", "#9E6EB2", "#B8734B", "#C88A5A"]
    tail_idx = 0
    for j, tick_lbl in enumerate(ax.get_xticklabels()):
        cg = aux["col_groups"][j]
        if cg in col_palette:
            if cg == "CM" and j < 2:
                tick_lbl.set_color("#D85A98")
            elif cg == "EC" and j < 11:
                tick_lbl.set_color("#6B9AD0")
            elif cg == "MC-FB" and j == 15:
                tick_lbl.set_color("#76B7B2")
            else:
                tick_lbl.set_color(col_palette[cg])
        else:
            tick_lbl.set_color(tail_cols[tail_idx % len(tail_cols)])
            tail_idx += 1

    # Dashed group boxes around CM, EC, FB marker rows
    for box in p.get("dashed_row_boxes") or []:
        gname = box["group"]
        r_idxs = [i for i, rg in enumerate(aux["row_groups"]) if rg == gname]
        if not r_idxs:
            continue
        r0, r1 = min(r_idxs) - 0.48, max(r_idxs) + 0.48
        rect = mpatches.Rectangle(
            (-4.2, r0), C + 3.75, r1 - r0,
            fill=False, edgecolor="#111111", linestyle=(0, (4, 3)), linewidth=0.9, clip_on=False, zorder=5
        )
        ax.add_patch(rect)
        ax.text(-4.55, (r0 + r1) / 2.0, box["label"], rotation=90, ha="right", va="center",
                fontsize=float(p.get("row_label_size", 7.2)) * 1.18, color=box.get("color", "#333333"), clip_on=False)

    # Bottom lineage brackets (CM 1..7, EC 1..6, MC-FB 1..8)
    y_num = R + 5.8
    y_line = R + 6.4
    y_cap = R + 7.2
    for brk in p.get("bottom_col_brackets") or []:
        gname = brk["group"]
        c_idxs = [j for j, cg in enumerate(aux["col_groups"]) if cg == gname]
        if not c_idxs:
            continue
        c0, c1 = min(c_idxs), max(c_idxs)
        for k, cj in enumerate(c_idxs, 1):
            ax.text(cj, y_num, str(k), ha="center", va="bottom", fontsize=6.5, clip_on=False)
        ax.plot([c0 - 0.35, c1 + 0.35], [y_line, y_line], color="#666666", lw=1.0, clip_on=False)
        ax.plot([c0 - 0.35, c0 - 0.35], [y_num - 0.7, y_cap + 0.6], color="#666666", lw=1.0, clip_on=False)
        ax.plot([c1 + 0.35, c1 + 0.35], [y_num - 0.7, y_cap + 0.6], color="#666666", lw=1.0, clip_on=False)
        ax.text((c0 + c1) / 2.0, y_cap + 0.1, brk["label"], ha="center", va="top",
                fontsize=float(p.get("row_label_size", 7.2)) * 1.15, clip_on=False)

    # Right legends: Avg. exp. colorbar + Pct. exp. dot size legend
    fs_leg = float(p.get("legend_size", 7.8))
    fig.text(0.885, 0.945, p.get("legend_title", "Avg. exp."), ha="left", va="top", fontsize=fs_leg * 1.08)
    _draw_colorbar(fig, [0.89, 0.83, 0.022, 0.095], cmap, norm, horizontal=False, fs=fs_leg, ticks=[-1, 0, 1, 2])

    fig.text(0.885, 0.80, p.get("size_legend_title", "Pct. exp."), ha="left", va="top", fontsize=fs_leg * 1.08)
    ax_sz = fig.add_axes([0.885, 0.69, 0.09, 0.095])
    ax_sz.set_xlim(0, 1)
    ax_sz.set_ylim(0, 4)
    ax_sz.axis("off")
    for idx_b, bval in enumerate([0, 25, 50, 75]):
        yy = 3.4 - idx_b * 0.95
        diam = dmin if bval == 0 else dmin + (dmax - dmin) * math.sqrt(bval / smax)
        ax_sz.scatter([0.18], [yy], s=[diam ** 2], c="#111111", edgecolors="none", clip_on=False)
        ax_sz.text(0.42, yy, str(bval), ha="left", va="center", fontsize=fs_leg)
    return fig


def _render_faceted_time_profile(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Four-group temporal expression pattern heatmap with mean trajectory line panels (heatmap_102348)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    pal = p.get("palette_hex") or ["#FB8085", "#FA5B60", "#F8363B", "#E30B13", "#9E0B0F"]
    cmap = mcolors.ListedColormap(pal)
    bounds = [-1.25, -0.75, -0.25, 0.25, 0.75, 1.25]
    norm = mcolors.BoundaryNorm(bounds, cmap.N)

    rgroups = aux["row_groups"]
    uniq_g = list(dict.fromkeys(g for g in rgroups if g))
    if not uniq_g:
        uniq_g = ["Group 1"]
        rgroups = ["Group 1"] * len(row_ids)

    n_panels = len(uniq_g)
    C = len(col_ids)
    left_start = 0.145
    right_end = 0.98
    gap = 0.048
    pw = (right_end - left_start - gap * (n_panels - 1)) / n_panels

    if p.get("title"):
        fig.text(0.56, 0.93, markup_to_mpl(p["title"]), ha="center", va="bottom", fontsize=float(p.get("title_size", 10.5)))

    if p.get("ylab"):
        fig.text(0.045, 0.72, markup_to_mpl(p["ylab"]), ha="center", va="center", fontsize=float(p.get("title_size", 10.5)))

    # Discrete 5-level colorbar on the left
    fig.text(0.048, 0.50, p.get("legend_title", "Normalized\nFPKM"), ha="center", va="center", fontsize=float(p.get("legend_size", 8.0)))
    ax_cb = fig.add_axes([0.045, 0.20, 0.022, 0.23])
    ax_cb.set_xlim(0, 1)
    ax_cb.set_ylim(0, 5)
    ax_cb.axis("off")
    lvl_labels = ["1", "0.5", "0", "\u22120.5", "\u22121"]
    for k in range(5):
        col_k = pal[4 - k]
        ax_cb.add_patch(mpatches.Rectangle((0, 4 - k), 1.0, 1.0, facecolor=col_k, edgecolor="none"))
        ax_cb.text(-0.25, 4 - k + 0.5, lvl_labels[k], ha="right", va="center", fontsize=float(p.get("legend_size", 8.0)))

    for p_idx, g_raw in enumerate(uniq_g):
        parts = g_raw.split("|")
        g_title = parts[0].strip()
        idxs = [i for i, rg in enumerate(rgroups) if rg == g_raw]
        g_sub = parts[1].strip() if len(parts) > 1 else f"{len(idxs)} accessions"
        sub_mat = val_mat[idxs, :]
        nb = len(idxs)
        x0 = left_start + p_idx * (pw + gap)

        # Top mean line plot
        ax_top = fig.add_axes([x0, 0.58, pw, 0.24])
        means = np.nanmean(sub_mat, axis=0)
        xs = np.arange(C)
        ax_top.plot(xs, means, color="#111111", lw=1.1, zorder=3)
        ax_top.scatter(xs, means, color="#111111", s=12, zorder=4)
        peak_j = int(np.nanargmax(means))
        peak_y = float(means[peak_j])
        ax_top.annotate(
            "", xy=(peak_j, peak_y + 0.14), xytext=(peak_j, peak_y + 0.72),
            arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.2", lw=0.9, color="#2C3E50"),
            annotation_clip=False
        )
        ax_top.set_xlim(-0.5, C - 0.5)
        ax_top.set_ylim(-1.45, 1.65)
        ax_top.spines["top"].set_visible(False)
        ax_top.spines["right"].set_visible(False)
        ax_top.spines["left"].set_linewidth(0.6)
        ax_top.spines["bottom"].set_linewidth(0.6)
        ax_top.set_yticks([-1, 0, 1])
        ax_top.set_yticklabels(["\u22121", "0", "1"], fontsize=float(p.get("col_label_size", 8.0)))
        ax_top.set_xticks(xs)
        ax_top.set_xticklabels([])
        ax_top.tick_params(axis="both", length=2.5, width=0.6, pad=2)
        ax_top.text(0.05, 0.06, g_title, transform=ax_top.transAxes, ha="left", va="bottom",
                    fontsize=float(p.get("row_label_size", 8.8)) * 1.05)

        # Bottom heatmap panel
        ax_hm = fig.add_axes([x0, 0.16, pw, 0.39])
        ax_hm.imshow(sub_mat, aspect="auto", cmap=cmap, norm=norm, interpolation="nearest", extent=[0, C, nb, 0])
        for sp in ax_hm.spines.values():
            sp.set_visible(True)
            sp.set_edgecolor("#444444")
            sp.set_linewidth(0.6)
        ax_hm.set_yticks([])
        ax_hm.set_xticks(np.arange(C) + 0.5)
        ax_hm.set_xticklabels(col_ids, fontsize=float(p.get("col_label_size", 8.0)), rotation=45, ha="right", rotation_mode="anchor")
        ax_hm.tick_params(axis="x", length=0, pad=2)
        ax_hm.text(-0.06, 0.5, g_sub, transform=ax_hm.transAxes, rotation=90, ha="right", va="center",
                   fontsize=float(p.get("row_label_size", 8.5)))

    return fig


def _render_composite_cor(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Composite Spearman correlation bubble matrix + clinical plaque beta tile heatmap (heatmap_79631)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    R = len(row_ids)
    cgroups = aux["col_groups"]
    ko_cols = [j for j, cg in enumerate(cgroups) if cg == "KO_self"]
    sp_cols = [j for j, cg in enumerate(cgroups) if cg == "Species"]
    pl_cols = [j for j, cg in enumerate(cgroups) if cg == "Plaque"]
    if not ko_cols:
        ko_cols = list(range(len(col_ids)))

    bot_y, top_y = 0.04, 0.64
    cell_w = 0.031
    w1 = len(ko_cols) * cell_w
    x1 = 0.055
    ax1 = fig.add_axes([x1, bot_y, w1, top_y - bot_y])
    n1 = len(ko_cols)
    ax1.set_xlim(0, n1)
    ax1.set_ylim(R, 0)
    ax1.axis("off")

    for i in range(R):
        for k, j in enumerate(ko_cols):
            # Lower triangular + diagonal cells (plus faint top row border)
            if i >= k or i == 0:
                ax1.add_patch(mpatches.Rectangle((k, i), 1.0, 1.0, facecolor="white", edgecolor="#CFCFCF", linewidth=0.55))
            if i >= k:
                v = val_mat[i, j]
                sz = aux["size_mat"][i, j]
                if not np.isnan(v) and abs(v) > 0.05:
                    r_rad = 0.42 * math.sqrt(min(max(abs(sz if not np.isnan(sz) else v), 0.12), 1.0))
                    circ = mpatches.Circle((k + 0.5, i + 0.5), radius=r_rad, facecolor=cmap(norm(v)), edgecolor="none", zorder=3)
                    ax1.add_patch(circ)
        # Staircase row label just to the left of diagonal or at column 0
        lbl_x = max(0, i - 1) if i > 1 else 0
        if i <= 1:
            ax1.text(-0.15, i + 0.5, row_ids[i], ha="right", va="center", fontsize=float(p.get("row_label_size", 6.5)))
        else:
            ax1.text(i - 0.15, i + 0.5, row_ids[i], ha="right", va="center", fontsize=float(p.get("row_label_size", 6.5)))

    for k, j in enumerate(ko_cols):
        ax1.text(k + 0.5, -0.18, col_ids[j], rotation=90, ha="center", va="bottom", fontsize=float(p.get("col_label_size", 6.8)))

    # Block 2: Species correlation matrix
    x2 = x1 + w1 + 0.022
    w2 = max(len(sp_cols), 1) * cell_w
    if sp_cols:
        ax2 = fig.add_axes([x2, bot_y, w2, top_y - bot_y])
        n2 = len(sp_cols)
        ax2.set_xlim(0, n2)
        ax2.set_ylim(R, 0)
        ax2.axis("off")
        for i in range(R):
            for k, j in enumerate(sp_cols):
                ax2.add_patch(mpatches.Rectangle((k, i), 1.0, 1.0, facecolor="white", edgecolor="#9E9E9E", linewidth=0.6))
                v = val_mat[i, j]
                if not np.isnan(v) and abs(v) > 0.05:
                    r_rad = 0.38 * math.sqrt(min(max(abs(v), 0.15), 1.0))
                    ax2.add_patch(mpatches.Circle((k + 0.5, i + 0.5), radius=r_rad, facecolor=cmap(norm(v)), edgecolor="none", zorder=3))
        for k, j in enumerate(sp_cols):
            ax2.text(k + 0.5, -0.22, col_ids[j], rotation=90, ha="center", va="bottom", fontsize=float(p.get("col_label_size", 7.2)))

    # Block 3: Plaque Beta coefficient tile column + right EC labels
    x3 = x2 + w2 + 0.024
    w3 = 0.072
    if pl_cols:
        ax3 = fig.add_axes([x3, bot_y, w3, top_y - bot_y])
        n3 = len(pl_cols)
        ax3.set_xlim(0, n3)
        ax3.set_ylim(R, 0)
        ax3.axis("off")
        for i in range(R):
            for k, j in enumerate(pl_cols):
                v = val_mat[i, j]
                fc = cmap(norm(v)) if not np.isnan(v) else "#F7F7F7"
                ax3.add_patch(mpatches.Rectangle((k, i), 1.0, 1.0, facecolor=fc, edgecolor="#BDBDBD", linewidth=0.55))
                st = aux["sig_mat"][i][j]
                if st:
                    ax3.text(k + 0.5, i + 0.55, st, ha="center", va="center", fontsize=11.0, fontweight="bold", color="#111111")
            rl = aux["right_labels"][i]
            if rl:
                ax3.text(n3 + 0.14, i + 0.5, rl, ha="left", va="center", fontsize=float(p.get("col_label_size", 7.2)))
        for k, j in enumerate(pl_cols):
            ax3.text(k + 0.5, -0.35, col_ids[j], rotation=90, ha="center", va="bottom", fontsize=float(p.get("col_label_size", 7.5)))

    # Bottom-left Spearman r colorbar
    fs_leg = float(p.get("legend_size", 7.2))
    fig.text(0.015, 0.28, p.get("legend_title", "Spearman r"), ha="left", va="bottom", fontsize=fs_leg, fontweight="bold")
    _draw_colorbar(fig, [0.028, 0.05, 0.016, 0.20], cmap, norm, horizontal=False, fs=fs_leg * 0.92,
                   ticks=[-1, -0.5, 0, 0.5, 1], tick_labels=["-1", "-0.5", "0", "0.5", "1"])

    # Top-right Beta coefficient colorbar
    fig.text(0.81, 0.90, p.get("second_legend_title", "Beta coefficient"), ha="left", va="bottom", fontsize=fs_leg * 1.1, fontweight="bold")
    _draw_colorbar(fig, [0.815, 0.68, 0.016, 0.19], cmap, norm, horizontal=False, fs=fs_leg * 0.95,
                   ticks=[-0.9, 0.0, 0.9], tick_labels=["Lower", "0", "Higher"])
    fig.text(0.89, 0.69, "* P<0.05", ha="left", va="center", fontsize=fs_leg)
    return fig


def _render_dot_grouped(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Grouped condition dot-heatmap with black-outlined circles & feature UMAPs (heatmap_6379)."""
    R, C = len(row_ids), len(col_ids)
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    has_umap = bool(p.get("companion_umap_genes")) and R <= 8
    top_y = 0.92
    bot_y = 0.67 if has_umap else 0.32
    left_x, right_x = 0.22, 0.93
    ax = fig.add_axes([left_x, bot_y, right_x - left_x, top_y - bot_y])
    ax.set_xlim(-0.6, C - 0.4)
    ax.set_ylim(R - 0.4, -0.6)

    size_mat = aux["size_mat"]
    valid_sz = size_mat[~np.isnan(size_mat)]
    smax = float(np.max(valid_sz)) if valid_sz.size else 100.0
    dmin = float(p.get("dot_min_size", 2.5))
    dmax = float(p.get("dot_max_size", 14.5))

    xs, ys, ss, cs = [], [], [], []
    for i in range(R):
        for j in range(C):
            v = val_mat[i, j]
            if np.isnan(v):
                continue
            sz = size_mat[i, j] if not np.isnan(size_mat[i, j]) else 50.0
            diam = dmin + (dmax - dmin) * math.sqrt(max(sz - 15.0, 2.0) / max(smax - 15.0, 1.0))
            xs.append(j)
            ys.append(i)
            ss.append(diam ** 2)
            cs.append(cmap(norm(v)))

    ax.scatter(xs, ys, s=ss, c=cs, edgecolors=p.get("dot_edge_color", "#111111"),
               linewidths=float(p.get("dot_edge_width", 0.9)), zorder=3)
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#111111")
        sp.set_linewidth(0.8)

    disp_rows = [r.split("_")[-1] if "_" in r else r for r in row_ids]
    ax.set_yticks(np.arange(R))
    ax.set_yticklabels(disp_rows, fontsize=float(p.get("row_label_size", 9.5)))
    ax.set_xticks(np.arange(C))
    ax.set_xticklabels(col_ids, fontsize=float(p.get("col_label_size", 9.2)), rotation=45, ha="right", rotation_mode="anchor")
    ax.tick_params(axis="both", length=2.5, width=0.7, pad=2)

    if p.get("title"):
        ax.set_title(p["title"], fontsize=float(p.get("title_size", 10.5)), pad=5)

    # Left group vertical lines & labels (Mur. / End.)
    rgroups = aux["row_groups"]
    for gname in list(dict.fromkeys(g for g in rgroups if g)):
        idxs = [i for i, rg in enumerate(rgroups) if rg == gname]
        r0, r1 = min(idxs) - 0.35, max(idxs) + 0.35
        ax.plot([-1.95, -1.95], [r0, r1], color="#111111", lw=1.2, clip_on=False)
        ax.text(-2.15, (r0 + r1) / 2.0, gname, rotation=90, ha="right", va="center",
                fontsize=float(p.get("row_label_size", 9.5)), clip_on=False)

    # Middle horizontal legends: Scaled expression + Proportion cell expr. (%)
    fs_leg = float(p.get("legend_size", 8.5))
    ly = bot_y - 0.19
    fig.text(0.31, ly + 0.045, p.get("legend_title", "Scaled expression"), ha="center", va="bottom", fontsize=fs_leg * 1.05)
    cax = fig.add_axes([0.21, ly, 0.20, 0.032])
    grad = np.linspace(vmin, vmax, 256).reshape(1, -1)
    cax.imshow(grad, aspect="auto", cmap=cmap, norm=norm, extent=[0, 1, 0, 1])
    for sp in cax.spines.values():
        sp.set_visible(False)
    cax.set_xticks([])
    cax.set_yticks([])
    cax.text(-0.06, 0.5, "Min", transform=cax.transAxes, ha="right", va="center", fontsize=fs_leg)
    cax.text(1.06, 0.5, "Max", transform=cax.transAxes, ha="left", va="center", fontsize=fs_leg)

    fig.text(0.74, ly + 0.045, p.get("size_legend_title", "Proportion cell expr. (%)"), ha="center", va="bottom", fontsize=fs_leg * 1.05)
    ax_sz = fig.add_axes([0.59, ly - 0.01, 0.30, 0.05])
    ax_sz.set_xlim(0, 1)
    ax_sz.set_ylim(0, 1)
    ax_sz.axis("off")
    ax_sz.text(0.15, 0.5, "25", ha="right", va="center", fontsize=fs_leg)
    for k, bsz in enumerate([25, 50, 75, 100]):
        diam = dmin + (dmax - dmin) * math.sqrt((bsz - 15.0) / (100.0 - 15.0))
        ax_sz.scatter([0.23 + k * 0.14], [0.5], s=[diam ** 2], c="#111111", edgecolors="none", clip_on=False)
    ax_sz.text(0.76, 0.5, "100", ha="left", va="center", fontsize=fs_leg)

    # Companion UMAP feature plots at bottom (IGFBP5 & ACTA2)
    if has_umap:
        rng_u = np.random.default_rng(6379)
        n_pts = 950
        # Two-lobe organoid UMAP shape
        t1 = rng_u.normal(0, 1.0, size=(n_pts // 2, 2)) * np.array([0.85, 0.95]) + np.array([-0.8, -0.3])
        t2 = rng_u.normal(0, 1.0, size=(n_pts // 2, 2)) * np.array([1.05, 0.45]) + np.array([0.6, 0.45])
        xy = np.vstack([t1, t2])
        u_cmap = mcolors.LinearSegmentedColormap.from_list("umap_bl", ["#E5E7EB", "#9ECAE1", "#3182BD", "#08519C"])
        for u_idx, gname in enumerate(p["companion_umap_genes"][:2]):
            ux0 = 0.06 + u_idx * 0.41
            ax_u = fig.add_axes([ux0, 0.04, 0.38, 0.36])
            if u_idx == 0:
                expr = np.clip(0.55 - 0.35 * xy[:, 0] - 0.25 * xy[:, 1] + rng_u.normal(0, 0.22, n_pts), 0, 1)
            else:
                expr = np.clip(0.45 - 0.32 * xy[:, 0] + 0.15 * xy[:, 1] + rng_u.normal(0, 0.24, n_pts), 0, 1)
            order = np.argsort(expr)
            ax_u.scatter(xy[order, 0], xy[order, 1], c=expr[order], cmap=u_cmap, vmin=0, vmax=1, s=3.5, edgecolors="none")
            ax_u.axis("off")
            ax_u.text(0.66, 0.04, gname, transform=ax_u.transAxes, ha="center", va="bottom", fontsize=fs_leg * 1.15)
        cax_u = fig.add_axes([0.92, 0.08, 0.032, 0.20])
        u_norm = mcolors.Normalize(0, 1)
        _draw_colorbar(fig, [0.92, 0.08, 0.032, 0.20], u_cmap, u_norm, horizontal=False, fs=fs_leg, ticks=[])
        cax_u.set_xticks([])
        cax_u.set_yticks([])
        fig.text(0.936, 0.29, "Max", ha="center", va="bottom", fontsize=fs_leg * 1.05)
        fig.text(0.936, 0.065, "0", ha="center", va="top", fontsize=fs_leg * 1.05)
        fig.text(0.895, 0.18, "Expression", rotation=90, ha="center", va="center", fontsize=fs_leg * 1.08)

    return fig


def _render_cor_stars(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Square 22x22 immune cell correlation heatmap with significance asterisks (heatmap_80024)."""
    R, C = len(row_ids), len(col_ids)
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    left_x, right_x = 0.28, 0.86
    bot_y, top_y = 0.04, 0.72
    ax = fig.add_axes([left_x, bot_y, right_x - left_x, top_y - bot_y])
    ax.set_xlim(0, C)
    ax.set_ylim(R, 0)

    bcol = p.get("cell_border_color", "#FFFFFF")
    bw = float(p.get("cell_border_width", 0.8))
    fs_txt = float(p.get("cell_text_size", 7.5))

    for i in range(R):
        for j in range(C):
            v = val_mat[i, j]
            fc = "#F7F7F7" if np.isnan(v) else cmap(norm(v))
            ax.add_patch(mpatches.Rectangle((j, i), 1.0, 1.0, facecolor=fc, edgecolor=bcol, linewidth=bw))
            st = aux["sig_mat"][i][j]
            if st and p.get("show_cell_text", True):
                ax.text(j + 0.5, i + 0.58, st, ha="center", va="center", fontsize=fs_txt, fontweight="bold", color="#111111")

    for sp in ax.spines.values():
        sp.set_visible(False)

    ax.set_yticks(np.arange(R) + 0.5)
    ax.set_yticklabels(row_ids, fontsize=float(p.get("row_label_size", 7.2)))
    ax.set_xticks(np.arange(C) + 0.5)
    ax.xaxis.tick_top()
    ax.set_xticklabels(col_ids, fontsize=float(p.get("col_label_size", 7.2)), rotation=45, ha="left", rotation_mode="anchor")
    ax.tick_params(axis="both", length=0, pad=2)

    # Right significance legend + colorbar
    fs_leg = float(p.get("legend_size", 7.5))
    for k, sline in enumerate(p.get("sig_legend_lines") or ["*  p < 0.05", "** p < 0.01"]):
        fig.text(0.875, 0.55 - k * 0.06, sline, ha="left", va="center", fontsize=fs_leg * 1.05)

    fig.text(0.875, 0.43, p.get("legend_title", "Correlation"), ha="left", va="bottom", fontsize=fs_leg * 1.05)
    _draw_colorbar(fig, [0.878, 0.16, 0.020, 0.25], cmap, norm, horizontal=False, fs=fs_leg * 0.95,
                   ticks=[-1.0, -0.5, 0.0, 0.5, 1.0])
    return fig


def _render_circular_pathway(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Pathway-grouped circular concentric-ring heatmap with central colorbar (heatmap_20907)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    ax = fig.add_axes([0.02, 0.02, 0.96, 0.96])
    ax.set_xlim(-1.18, 1.18)
    ax.set_ylim(-1.15, 1.15)
    ax.set_aspect("equal")
    ax.axis("off")

    rgroups = aux["row_groups"]
    sectors = p.get("sector_order") or list(dict.fromkeys(g for g in rgroups if g))
    if not sectors:
        sectors = ["All"]
        rgroups = ["All"] * len(row_ids)

    sec_items = []
    for sname in sectors:
        idxs = [i for i, rg in enumerate(rgroups) if rg == sname]
        if idxs:
            sec_items.append((sname, idxs))

    total_genes = sum(len(idxs) for _, idxs in sec_items)
    # Clockwise from 90 deg (top) around to 122 deg (leaving a 32-deg gap at top-left 122..90 for condition labels)
    total_span_deg = 328.0
    small_gap_deg = 3.2
    usable_deg = total_span_deg - small_gap_deg * (len(sec_items) - 1)
    step_deg = usable_deg / max(total_genes, 1)

    C = len(col_ids)
    r_outer = 0.80
    r_inner = 0.51
    ring_dr = (r_outer - r_inner) / max(C, 1)

    cur_ang = 90.0  # top (12 o'clock), going clockwise (decreasing angle)
    for s_idx, (sname, idxs) in enumerate(sec_items):
        sec_start = cur_ang
        for i in idxs:
            a0 = cur_ang
            a1 = cur_ang - step_deg
            # Draw concentric ring wedges (col 0 = outer ring Met-EV, col C-1 = inner ring PBS)
            for j in range(C):
                rj_out = r_outer - j * ring_dr
                rj_in = rj_out - ring_dr
                v = val_mat[i, j]
                fc = "#F7F7F7" if np.isnan(v) else cmap(norm(v))
                wedge = mpatches.Wedge(
                    (0, 0), rj_out, a1, a0, width=ring_dr,
                    facecolor=fc, edgecolor="white", linewidth=float(p.get("cell_border_width", 0.8))
                )
                ax.add_patch(wedge)
            # Outer gene label
            mid_a = (a0 + a1) / 2.0
            rad = math.radians(mid_a)
            lx = (r_outer + 0.03) * math.cos(rad)
            ly = (r_outer + 0.03) * math.sin(rad)
            norm_a = mid_a % 360.0
            if 90.0 < norm_a < 270.0:
                rot = norm_a - 180.0
                ha = "right"
            else:
                rot = norm_a
                ha = "left"
            ax.text(lx, ly, row_ids[i], rotation=rot, rotation_mode="anchor", ha=ha, va="center",
                    fontsize=float(p.get("row_label_size", 7.8)))
            cur_ang = a1
        sec_end = cur_ang

        # Inner black radial tick marks at sector boundaries + pathway name inside
        for b_ang in (sec_start, sec_end):
            brad = math.radians(b_ang)
            ax.plot([0.44 * math.cos(brad), 0.50 * math.cos(brad)],
                    [0.44 * math.sin(brad), 0.50 * math.sin(brad)], color="#111111", lw=1.3)
        mid_sec = (sec_start + sec_end) / 2.0
        srad = math.radians(mid_sec)
        tx = 0.34 * math.cos(srad)
        ty = 0.34 * math.sin(srad)
        snorm = mid_sec % 360.0
        srot = snorm - 90.0
        if 180.0 < snorm < 360.0:
            srot += 180.0
        disp_s = sname.replace("Cell senescence", "Cell\nsenescence").replace("Inflammation", "Inflamm-\nation")
        ax.text(tx, ty, disp_s, rotation=srot, ha="center", va="center",
                fontsize=float(p.get("col_label_size", 8.2)), linespacing=0.92)
        cur_ang -= small_gap_deg

    # Condition labels (Met-EV, EV, PBS) in the top-left opening adjacent to the 90 deg edge
    for j, cname in enumerate(col_ids):
        rj_mid = r_outer - (j + 0.5) * ring_dr
        ax.text(-0.04, rj_mid, cname, ha="right", va="center", fontsize=float(p.get("col_label_size", 8.2)))

    # Central colorbar inside the ring
    _draw_colorbar(fig, [0.465, 0.445, 0.024, 0.11], cmap, norm, horizontal=False,
                   fs=float(p.get("legend_size", 7.8)), ticks=[-2, -1, 0, 1, 2])
    return fig


def _render_cnv_chrom(row_ids: list[str], col_ids: list[str], val_mat: np.ndarray, aux: dict, p: dict):
    """Genome-wide CNV heatmap with ploidy strip, chromosome bar, consensus & gene callouts (heatmap_103429)."""
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = _make_cmap(p)
    vmin, vmax = _get_vlim(val_mat, p)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax, clip=True)

    rgroups = aux["row_groups"]
    main_idxs = [i for i, rg in enumerate(rgroups) if not str(rg).startswith("Consensus")]
    cons_idxs = [i for i, rg in enumerate(rgroups) if str(rg).startswith("Consensus")]
    if not main_idxs:
        main_idxs = list(range(len(row_ids)))

    C = len(col_ids)
    left_x, right_x = 0.085, 0.81
    top_y, mid_y = 0.88, 0.23
    cons_top, cons_bot = 0.19, 0.12

    # 1. Top alternating black/grey chromosome bar
    cgroups = aux["col_groups"]
    ax_chr = fig.add_axes([left_x, top_y + 0.006, right_x - left_x, 0.024])
    ax_chr.set_xlim(0, C)
    ax_chr.set_ylim(0, 1)
    ax_chr.axis("off")
    uniq_chrs = list(dict.fromkeys(c for c in cgroups if c))
    for k, ch in enumerate(uniq_chrs):
        js = [j for j, cg in enumerate(cgroups) if cg == ch]
        j0, j1 = min(js), max(js) + 1
        col_c = "#080808" if k % 2 == 0 else "#7F7F7F"
        ax_chr.add_patch(mpatches.Rectangle((j0, 0), j1 - j0, 1.0, facecolor=col_c, edgecolor="none"))
        if ch in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "X"):
            ax_chr.text((j0 + j1) / 2.0, 1.35, ch, ha="center", va="bottom", fontsize=float(p.get("col_label_size", 8.5)))
        elif ch == "16":
            ax_chr.text((j0 + j1) / 2.0, 1.35, "...", ha="center", va="bottom", fontsize=float(p.get("col_label_size", 8.5)))

    # 2. Main CNV heatmap + Left ploidy color bar
    ax_main = fig.add_axes([left_x, mid_y, right_x - left_x, top_y - mid_y])
    n_main = len(main_idxs)
    ax_main.imshow(val_mat[main_idxs, :], aspect="auto", cmap=cmap, norm=norm, interpolation="nearest", extent=[0, C, n_main, 0])
    ax_main.axis("off")

    ax_lbar = fig.add_axes([left_x - 0.022, mid_y, 0.018, top_y - mid_y])
    ax_lbar.set_xlim(0, 1)
    ax_lbar.set_ylim(n_main, 0)
    ax_lbar.axis("off")
    lpal = p.get("left_group_palette") or {"Aneuploid": "#1F77B4", "Diploid": "#FF7F0E"}
    main_rgs = [rgroups[i] for i in main_idxs]
    for g in list(dict.fromkeys(main_rgs)):
        ks = [k for k, rg in enumerate(main_rgs) if rg == g]
        k0, k1 = min(ks), max(ks) + 1
        ax_lbar.add_patch(mpatches.Rectangle((0, k0), 1.0, k1 - k0, facecolor=lpal.get(g, "#1F77B4"), edgecolor="none"))
        ax_lbar.text(-0.35, (k0 + k1) / 2.0, g, rotation=90, ha="right", va="center", fontsize=float(p.get("row_label_size", 8.5)))

    # 3. Bottom Consensus track + Gene callout leader lines
    if cons_idxs:
        ax_cons = fig.add_axes([left_x, cons_bot, right_x - left_x, cons_top - cons_bot])
        n_cons = len(cons_idxs)
        ax_cons.imshow(val_mat[cons_idxs, :], aspect="auto", cmap=cmap, norm=norm, interpolation="nearest", extent=[0, C, n_cons, 0])
        ax_cons.axis("off")

        ax_cbar_l = fig.add_axes([left_x - 0.022, cons_bot, 0.018, cons_top - cons_bot])
        ax_cbar_l.set_xlim(0, 1)
        ax_cbar_l.set_ylim(n_cons, 0)
        ax_cbar_l.axis("off")
        for k, ci in enumerate(cons_idxs):
            g = rgroups[ci]
            ax_cbar_l.add_patch(mpatches.Rectangle((0, k), 1.0, 1.0, facecolor=lpal.get(g, "#1F77B4"), edgecolor="white", linewidth=0.6))
        ax_cbar_l.text(-0.35, n_cons / 2.0, "Consensus", rotation=90, ha="right", va="center", fontsize=float(p.get("row_label_size", 8.0)))

        # Callout genes below Consensus
        callouts = [(j, lbl) for j, lbl in enumerate(aux["col_callouts"]) if lbl]
        if callouts:
            slots = np.linspace(4.0, C - 4.0, len(callouts))
            for s_x, (j, lbl) in zip(slots, callouts):
                ax_cons.plot([j + 0.5, s_x], [n_cons, n_cons + 1.45], color="#111111", lw=0.7, clip_on=False)
                ax_cons.text(s_x, n_cons + 1.6, lbl, ha="center", va="top", fontsize=float(p.get("row_label_size", 8.0)) * 0.92, clip_on=False)

    # 4. Right colorbar (Gain / log (CN ratio) / Loss)
    fs_leg = float(p.get("legend_size", 8.0))
    cax = _draw_colorbar(fig, [0.84, 0.21, 0.018, 0.18], cmap, norm, horizontal=False, fs=fs_leg,
                         ticks=[], outline=True)
    fig.text(0.868, 0.375, "Gain", ha="left", va="center", fontsize=fs_leg * 1.05)
    fig.text(0.868, 0.30, p.get("legend_title", "log (CN ratio)"), ha="left", va="center", fontsize=fs_leg * 1.05)
    fig.text(0.868, 0.225, "Loss", ha="left", va="center", fontsize=fs_leg * 1.05)
    return fig


_LAYOUTS = {
    "tile": _render_tile,
    "annotated_tile": _render_annotated_tile,
    "split_blocks": _render_split_blocks,
    "dot_matrix": _render_dot_matrix,
    "dot_grouped": _render_dot_grouped,
    "faceted_time_profile": _render_faceted_time_profile,
    "composite_cor": _render_composite_cor,
    "cor_stars": _render_cor_stars,
    "circular_pathway": _render_circular_pathway,
    "cnv_chrom": _render_cnv_chrom,
}


# ---------------------------------------------------------------------------
# 6. Public Render API
# ---------------------------------------------------------------------------
def render(records: list[dict], template_id: str, params: dict | None = None, fmt: str = "png", dpi: int = 300,
           demo: bool = False) -> tuple[bytes, dict]:
    tid = resolve_template_id(template_id)
    p = resolve_params(tid, params, demo=demo)
    _setup_fonts(p)
    layout = p.get("layout", "tile")
    warnings: list[str] = []
    ok, why = _layout_ok(records, p)
    if not ok:
        warnings.append(f"{why}；已退回为通用标准热图版式 (tile)。")
        layout = "tile"
        p["layout"] = "tile"

    row_ids, col_ids, val_mat, aux, mat_warns = _build_matrix(records, p)
    warnings.extend(mat_warns)

    fig = _LAYOUTS.get(layout, _render_tile)(row_ids, col_ids, val_mat, aux, p)
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, facecolor="white")
    plt.close(fig)

    valid_vals = val_mat[~np.isnan(val_mat)]
    n_starred = sum(1 for row in aux["sig_mat"] for s in row if s)
    summary = {
        "n_rows": len(row_ids),
        "n_cols": len(col_ids),
        "n_cells": int(valid_vals.size),
        "n_starred": n_starred,
        "val_min": round(float(np.min(valid_vals)), 3) if valid_vals.size else 0.0,
        "val_max": round(float(np.max(valid_vals)), 3) if valid_vals.size else 0.0,
    }
    meta = {
        "template_id": tid,
        "layout": layout,
        "summary": summary,
        "counts": summary,
        "row_ids": row_ids,
        "col_ids": col_ids,
        "warnings": warnings,
        "params": p,
    }
    return buf.getvalue(), meta


def render_heatmap(records: list[dict], template_id: str, params: dict | None = None, out_path: str | Path = "heatmap.pdf",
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
# 7. Reproducible script export (standalone: engine + spec are embedded)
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
# Reproducible heatmap — ds-science plot-heatmap (spec {load_spec()["spec_version"]})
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
COLUMN_MAPPING = { {k: v for k, v in mapping.items() if v}!r}
DESIGN = {(design or {})!r}
PARAMS = json.loads(r"""{json.dumps(up, ensure_ascii=False, indent=4)}""")

if __name__ == "__main__":
    records, diag = load_and_validate_data(DATA_PATH, scale=PARAMS.get("scale", "none"), design=DESIGN or None, **COLUMN_MAPPING)
    print("mapped columns:", diag["mapped_columns"], "| shape:", diag["n_rows"], "x", diag["n_cols"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    for ext in ("pdf", "png", "svg"):
        meta = render_heatmap(records, TEMPLATE_ID, PARAMS, out_path=f"heatmap_{{TEMPLATE_ID}}.{{ext}}")
    print("summary:", meta["summary"], "->", f"heatmap_{{TEMPLATE_ID}}.pdf/.png/.svg")
'''
    return header + _engine_source() + call


def generate_r_script(template_id: str, params: dict | None, data_path: str, mapping: dict | None = None,
                      design: dict | None = None) -> str:
    tid = resolve_template_id(template_id)
    tpl = get_template(tid)
    mapping = mapping or {}
    up = _user_params(tid, params)
    r_engine = (SKILL_DIR / "R" / "heatmap_engine.R").read_text(encoding="utf-8").split(ENGINE_END_MARKER)[0]

    def rstr(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    spec_json = json.dumps(_embedded_spec(tid), ensure_ascii=False)
    alias_json = json.dumps(load_aliases(), ensure_ascii=False)
    params_json = json.dumps(up, ensure_ascii=False)
    mapping_args = ", ".join(f"{k} = {rstr(v)}" for k, v in mapping.items() if v)
    return f'''#!/usr/bin/env Rscript
# ============================================================================
# Reproducible heatmap — ds-science plot-heatmap (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : R>=4.1, ggplot2, ggtext, jsonlite, patchwork
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
{r_engine}
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
.HEATMAP_SPEC <- jsonlite::fromJSON({rstr(spec_json)}, simplifyVector = FALSE)
.HEATMAP_ALIASES <- jsonlite::fromJSON({rstr(alias_json)}, simplifyVector = FALSE)

DATA_PATH   <- {rstr(data_path)}
TEMPLATE_ID <- {rstr(tid)}
DESIGN      <- jsonlite::fromJSON({rstr(json.dumps(design or {}))}, simplifyVector = FALSE)
PARAMS      <- jsonlite::fromJSON({rstr(params_json)}, simplifyVector = FALSE)

dat <- load_heatmap_data(DATA_PATH{", " + mapping_args if mapping_args else ""}, scale = PARAMS$scale %||% "none", design = if (length(DESIGN)) DESIGN else NULL)
for (w in dat$diag$warnings) message("WARNING: ", w)
res <- plot_heatmap(dat$data, TEMPLATE_ID, PARAMS)
for (ext in c("pdf", "png", "svg")) save_heatmap(res, paste0("heatmap_", TEMPLATE_ID, ".", ext))
message("summary: rows=", res$summary$n_rows, " cols=", res$summary$n_cols)
'''


# ==== END OF ENGINE ====
# ---------------------------------------------------------------------------
# 8. Verification and CLI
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
    archive = SKILL_DIR.parent.parent / "heatmap"
    rscript = shutil.which("Rscript") or ("/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None)
    results = []
    for tpl in list_templates():
        tid = tpl["id"]
        if only and tid not in only:
            continue
        records, diag = load_demo(tid)
        py_png = out_dir / f"{tid}_python.png"
        meta = render_heatmap(records, tid, None, out_path=py_png, dpi=220, demo=True)
        render_heatmap(records, tid, None, out_path=out_dir / f"{tid}_python.pdf", demo=True)
        paths, titles = [archive / f"plot_{tpl['plot_id']}" / "figure.webp"], [f"Original (Source figure #{tpl['plot_id']})"]
        paths.append(py_png)
        titles.append("Python engine")
        if with_r and rscript:
            r_png = out_dir / f"{tid}_R.png"
            cmd = [
                rscript, str(SKILL_DIR / "R" / "heatmap_engine.R"),
                "--input", str(DATASETS_DIR / tpl["demo_dataset"]),
                "--template", tid, "--out", str(r_png), "--demo", "--dpi", "220"
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and r_png.exists():
                paths.append(r_png)
                titles.append("R engine")
            else:
                print(f"[R FAIL] {tid}\n{proc.stderr[-1500:]}")
        _side_by_side(paths, titles, out_dir / f"{tid}_compare.png")
        print(f"[OK] rank {tpl['rank']:>2} {tid:16s} fmt={diag['input_format']:4s} layout={meta['layout']:20s} shape={meta['summary']['n_rows']}x{meta['summary']['n_cols']}")
        results.append(meta)
    return results


def main():
    ap = argparse.ArgumentParser(description="ds-science heatmap engine (spec v2.0.0)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--with-r", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--input")
    ap.add_argument("--template", default="heatmap_6423")
    ap.add_argument("--out", "--output", dest="out", default="heatmap.pdf")
    ap.add_argument("--col-row")
    ap.add_argument("--col-col")
    ap.add_argument("--col-value")
    ap.add_argument("--col-size")
    ap.add_argument("--col-sig")
    ap.add_argument("--col-row-group")
    ap.add_argument("--col-col-group")
    ap.add_argument("--scale", choices=["none", "row", "col"], default=None)
    ap.add_argument("--params", help="JSON string or path with parameter overrides")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--n1", type=int)
    ap.add_argument("--n2", type=int)
    ap.add_argument("--export-py", help="Write standalone reproducible Python script")
    ap.add_argument("--export-r", help="Write standalone reproducible R script")
    a = ap.parse_args()
    if a.list:
        for t in list_templates():
            print(f"{t['rank']:>2}  {t['id']:16s} likes={t['likes']:<2} views={t['views']:<4} {t['journal']} {t['year']} — {t['name']}")
        return
    if a.verify_all:
        verify_all(with_r=a.with_r, only=a.only)
        return
    if not a.input:
        ap.error("--input is required (or use --list / --verify-all)")
    params = {}
    if a.params:
        params = json.loads(Path(a.params).read_text(encoding="utf-8") if Path(a.params).exists() else a.params)
    if a.scale:
        params["scale"] = a.scale
    design = {"n_group1": a.n1, "n_group2": a.n2} if a.n1 and a.n2 else None
    mapping = {
        "col_row": a.col_row,
        "col_col": a.col_col,
        "col_value": a.col_value,
        "col_size": a.col_size,
        "col_sig": a.col_sig,
        "col_row_group": a.col_row_group,
        "col_col_group": a.col_col_group,
    }
    try:
        records, diag = load_and_validate_data(a.input, scale=params.get("scale", "none"), design=design, **mapping)
    except DataContractError as e:
        print("DataContractError:", e, file=sys.stderr)
        sys.exit(2)
    print("mapped:", diag["mapped_columns"], "shape:", diag["n_rows"], "x", diag["n_cols"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    meta = render_heatmap(records, a.template, params, out_path=a.out, demo=a.demo)
    for w in meta["warnings"]:
        print("WARNING:", w)
    if a.export_py:
        Path(a.export_py).write_text(generate_python_script(a.template, params, a.input, mapping, design), encoding="utf-8")
    if a.export_r:
        Path(a.export_r).write_text(generate_r_script(a.template, params, a.input, mapping, design), encoding="utf-8")
    print("wrote", a.out, meta["summary"])


if __name__ == "__main__":
    main()
