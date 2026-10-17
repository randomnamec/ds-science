#!/usr/bin/env python3
"""
ds-science publication PCA / Ordination engine (Python / matplotlib) — spec v2.0.0
==================================================================================

Single source of truth:  ../spec/templates.json  and  ../spec/column_aliases.json
(the R engine ../R/pca_engine.R reads the same two files, so both renderers
draw the same template from the same parameters).

Supports two input modes automatically:
  - Mode A (Pre-computed Coordinates Table): PC1/PC2/PC3, MDS1/MDS2, PCoA1/PCoA2, HARMONY_1/2
  - Mode B (Numeric Expression / Abundance Matrix): Features x Samples or Samples x Features,
    projected via pure numpy SVD (np.linalg.svd) with deterministic sign alignment and exact
    variance explained ({pc1_var}%, {pc2_var}%).

Public API
----------
load_and_validate_data(source, col_sample=None, col_pc1=None, col_pc2=None, col_group=None,
                       col_score=None, col_shape=None, col_facet=None, scale_features=False, design=None)
    -> (records, diagnostics)          raises DataContractError on ambiguous/invalid input
list_templates() / get_template(id) / resolve_params(id, params, demo=False)
render(records, template_id, params=None, fmt="png", dpi=300, demo=False) -> (bytes, meta)
render_pca(records, template_id, params=None, out_path=..., dpi=300, demo=False) -> meta
generate_python_script(...) / generate_r_script(...)   standalone, reproducible scripts

CLI:  python pca_engine.py --list
      python pca_engine.py --input coords.tsv --template pca_11267 --out fig.pdf
      python pca_engine.py --verify-all [--with-r]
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
import matplotlib.patheffects as mpe
import matplotlib.pyplot as plt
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


class DataContractError(ValueError):
    """Raised when an input table cannot be mapped to the PCA DataContract unambiguously."""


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


_TEXT_KEYS = ("title", "xlab", "ylab", "footnote", "legend_title", "cbar_label")


def resolve_params(template_id: str, params: dict | None = None, demo: bool = False) -> dict:
    """defaults <- template style <- (demo_overrides if demo) <- user params (None / '' ignored)."""
    tpl = get_template(template_id)
    p = copy.deepcopy(load_spec()["defaults"])
    p.update(copy.deepcopy(tpl.get("style", {})))
    if demo:
        p.update(copy.deepcopy(tpl.get("demo_overrides", {})))
    for k, v in (params or {}).items():
        if v is None or (isinstance(v, str) and v == "" and k not in _TEXT_KEYS):
            continue
        if isinstance(v, dict) and isinstance(p.get(k), dict):
            merged = dict(p[k])
            merged.update({kk: vv for kk, vv in v.items() if vv is not None})
            p[k] = merged
        else:
            p[k] = v
    return p


# ---------------------------------------------------------------------------
# 2. DataContract loader (Mode A: Coordinates Table & Mode B: Numeric Matrix SVD)
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _is_number(s: str) -> bool:
    try:
        v = float(s)
        return not math.isnan(v) and math.isfinite(v)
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
    body = [r for r in rows[1:] if any(c.strip() for c in r)]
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


def _infer_group_from_sample(sample_name: str) -> str:
    s = sample_name.strip()
    g = re.sub(r"([_.\-](?:rep|replicate|r|batch|sample|line|run)?\d+)$", "", s, flags=re.IGNORECASE)
    return g if g else s


def _compute_svd_pca(mat: np.ndarray, scale_features: bool = False) -> tuple[np.ndarray, list[float]]:
    """
    Pure numpy PCA via SVD on samples x features matrix `mat` (n_samples, n_features).
    Deterministic sign rule: largest-magnitude loading element in each component is positive.
    Returns (scores[:, :3], var_pct[:3]).
    """
    X = np.asarray(mat, dtype=float)
    n_samples, _ = X.shape
    X_c = X - np.mean(X, axis=0, keepdims=True)
    if scale_features:
        sd = np.std(X_c, axis=0, ddof=1, keepdims=True)
        sd[sd < 1e-12] = 1.0
        X_c = X_c / sd
    U, S, Vt = np.linalg.svd(X_c, full_matrices=False)
    scores = U * S
    total_ss = float(np.sum(S ** 2))
    var_pct = [round(100.0 * float(s ** 2) / total_ss, 1) if total_ss > 0 else 0.0 for s in S[:3]]
    while len(var_pct) < 3:
        var_pct.append(0.0)
    # Deterministic sign convention shared with R stats::prcomp wrapper
    for k in range(min(3, Vt.shape[0])):
        v = Vt[k, :]
        idx_max = int(np.argmax(np.abs(v)))
        if v[idx_max] < 0:
            scores[:, k] *= -1.0
    if scores.shape[1] < 2:
        pad = np.zeros((n_samples, 2 - scores.shape[1]), dtype=float)
        scores = np.hstack([scores, pad])
    return scores, var_pct


def design_guardrail(design: dict | None = None, records: list[dict] | None = None, show_ellipse: bool = False) -> dict:
    """
    Check PCA sample-size guardrails:
      - Total samples < 3 -> level = 'block' (PCA on 1-2 samples is degenerate)
      - Any group < 3 replicates when drawing confidence ellipses -> level = 'caution'
    """
    design = design or {}
    msgs: list[str] = []
    n_total = design.get("n_samples")
    if n_total is None and records is not None:
        # Count distinct samples (or rows in a single facet)
        facets = sorted({r.get("facet", "") for r in records})
        first_facet = facets[0] if facets else ""
        sub = [r for r in records if r.get("facet", "") == first_facet and r.get("layer", "sample") != "grid"]
        n_total = len(sub) if sub else len(records)
    if n_total is not None and int(n_total) < 3:
        return {
            "level": "block",
            "messages": [
                f"⛔ 样本量过少（总样本数 N = {int(n_total)} < 3）：PCA 在 1–2 个样本上退化为点或一维线段，"
                "无法进行有意义的主成分降维分析。请提供至少 3 个生物学样本。"
            ],
        }

    min_group_n = design.get("min_group_n")
    small_groups: list[str] = []
    if records is not None:
        facets = sorted({r.get("facet", "") for r in records})
        first_facet = facets[0] if facets else ""
        sub = [r for r in records if r.get("facet", "") == first_facet and r.get("layer", "sample") != "grid"]
        grp_counts: dict[str, int] = {}
        for r in sub:
            eg = r.get("ellipse_group") or r.get("group") or ""
            if eg and eg != "Reference":
                grp_counts[eg] = grp_counts.get(eg, 0) + 1
        for gname, cnt in grp_counts.items():
            if cnt < 3:
                small_groups.append(f"{gname} (n={cnt})")
        if grp_counts and min_group_n is None:
            min_group_n = min(grp_counts.values())

    check_ellipse = show_ellipse or bool(design.get("show_ellipse", False)) or ("min_group_n" in design)
    if check_ellipse and ((min_group_n is not None and int(min_group_n) < 3) or small_groups):
        detail = f"（{', '.join(small_groups)}）" if small_groups else f"（最小组样本数 n={min_group_n}）"
        msgs.append(
            f"⚠️ 分组重复数不足 3 {detail}：二维协方差 95% 置信椭圆要求每组至少 n ≥ 3 个样本；"
            "引擎已自动跳过样本数不足 3 的分组椭圆绘制。"
        )
        return {"level": "caution", "messages": msgs}

    if not design and records is None:
        return {
            "level": "unknown",
            "messages": ["未提供实验设计样本量信息；PCA 建议总样本数 ≥ 3，绘制 95% 置信椭圆建议每组 n ≥ 3。"],
        }
    if design.get("batch_confounded"):
        msgs.append("⚠️ 批次与实验条件完全混杂：建议在 PCA 中同时用颜色和形状映射 group 与 batch 以排查批次效应。")
        return {"level": "caution", "messages": msgs}
    return {"level": "ok", "messages": msgs}


def _try_load_matrix_mode(headers: list[str], body: list[list[str]], scale_features: bool = False) -> tuple[list[dict], dict] | None:
    """
    Attempt Mode B (numeric expression/abundance matrix -> SVD PCA).
    Returns None if the table is NOT a valid numeric matrix (e.g. DE table or <3 samples/features).
    """
    al = load_aliases()
    norm_headers = [_norm(h) for h in headers]
    # Reject tables that look like differential expression / volcano results
    de_markers = {"log2foldchange", "logfc", "avglog2fc", "padj", "fdr", "adjpval", "pvalue", "pval", "qvalue", "logrankp"}
    if any(nh in de_markers for nh in norm_headers):
        return None
    if len(headers) < 4 or len(body) < 3:
        return None

    first_norm = norm_headers[0]
    feat_aliases = {_norm(a) for a in al.get("feature_id_matrix", [])}
    samp_aliases = {_norm(a) for a in al.get("sample_id", [])}
    grp_aliases = {_norm(a) for a in al["optional"]["group"]}

    # Check if columns 1..end (or 2..end when col 1 is group) are numeric across rows
    def col_is_numeric(col_idx: int) -> bool:
        vals = [r[col_idx].strip() for r in body if col_idx < len(r) and r[col_idx].strip() != ""]
        return len(vals) >= 3 and all(_is_number(v) for v in vals)

    # Case 1: Samples x Features (row = sample, col 0 = sample_id, optional col 1 = group, remaining >=3 numeric feature cols)
    if first_norm in samp_aliases:
        has_grp_col = len(headers) >= 5 and (norm_headers[1] in grp_aliases) and not col_is_numeric(1)
        feat_start = 2 if has_grp_col else 1
        num_cols = [j for j in range(feat_start, len(headers)) if col_is_numeric(j)]
        if len(num_cols) >= 3 and len(num_cols) == (len(headers) - feat_start) and len(body) >= 3:
            sample_ids = [r[0].strip() or f"Sample_{i+1}" for i, r in enumerate(body)]
            groups = [r[1].strip() if has_grp_col else _infer_group_from_sample(sid) for sid, r in zip(sample_ids, body)]
            mat = np.array([[float(r[j]) for j in num_cols] for r in body], dtype=float)
            scores, var_pct = _compute_svd_pca(mat, scale_features=scale_features)
            records = []
            for i, sid in enumerate(sample_ids):
                grp = groups[i] or "Group_1"
                records.append({
                    "sample_id": sid,
                    "pc1": float(scores[i, 0]),
                    "pc2": float(scores[i, 1]),
                    "group": grp,
                    "ellipse_group": grp,
                    "shape": "",
                    "score": float("nan"),
                    "facet": "",
                    "pc1_var": var_pct[0],
                    "pc2_var": var_pct[1],
                    "label": "",
                    "layer": "sample",
                })
            diag = {
                "input_mode": "matrix_samples_x_features",
                "mapped_columns": {
                    "sample_id": headers[0],
                    "pc1": f"SVD_PC1 ({var_pct[0]}%)",
                    "pc2": f"SVD_PC2 ({var_pct[1]}%)",
                    "group": headers[1] if has_grp_col else "<inferred_from_sample_id>",
                },
                "n_input_rows": len(body),
                "n_rows": len(records),
                "n_features": len(num_cols),
                "pc1_var": var_pct[0],
                "pc2_var": var_pct[1],
                "warnings": [
                    f"检测到样本×特征数值矩阵（{len(records)} 个样本 × {len(num_cols)} 个特征），"
                    f"已自动通过 SVD 计算主成分坐标：PC1 ({var_pct[0]}%), PC2 ({var_pct[1]}%)。"
                ],
            }
            globals()["_LAST_LOAD_CONTEXT"] = {
        "source": str(source) if isinstance(source, (str, Path)) and len(str(source)) < 1024 and "\n" not in str(source) else None,
        "design": design,
    }
    return records, diag

    # Case 2: Features x Samples (row = feature/gene, col 0 = feature_id or '', cols 1..end = >=3 numeric sample columns)
    if first_norm in feat_aliases or headers[0] == "":
        num_cols = [j for j in range(1, len(headers)) if col_is_numeric(j)]
        if len(num_cols) >= 3 and len(num_cols) == (len(headers) - 1) and len(body) >= 3:
            sample_ids = [headers[j].strip() or f"Sample_{j}" for j in num_cols]
            # Feature x Sample -> transpose to Sample x Feature
            mat_fx_s = np.array([[float(r[j]) for j in num_cols] for r in body], dtype=float)
            mat = mat_fx_s.T
            scores, var_pct = _compute_svd_pca(mat, scale_features=scale_features)
            records = []
            for i, sid in enumerate(sample_ids):
                grp = _infer_group_from_sample(sid)
                records.append({
                    "sample_id": sid,
                    "pc1": float(scores[i, 0]),
                    "pc2": float(scores[i, 1]),
                    "group": grp,
                    "ellipse_group": grp,
                    "shape": "",
                    "score": float("nan"),
                    "facet": "",
                    "pc1_var": var_pct[0],
                    "pc2_var": var_pct[1],
                    "label": "",
                    "layer": "sample",
                })
            diag = {
                "input_mode": "matrix_features_x_samples",
                "mapped_columns": {
                    "sample_id": "<matrix_columns>",
                    "pc1": f"SVD_PC1 ({var_pct[0]}%)",
                    "pc2": f"SVD_PC2 ({var_pct[1]}%)",
                    "group": "<inferred_from_sample_id>",
                },
                "n_input_rows": len(body),
                "n_rows": len(records),
                "n_features": len(body),
                "pc1_var": var_pct[0],
                "pc2_var": var_pct[1],
                "warnings": [
                    f"检测到特征×样本表达矩阵（{len(body)} 个特征 × {len(records)} 个样本），"
                    f"已自动通过 SVD 计算主成分坐标：PC1 ({var_pct[0]}%), PC2 ({var_pct[1]}%)。"
                ],
            }
            return records, diag

    return None


def map_columns(
    headers: list[str],
    body: list[list[str]] | None = None,
    col_sample: str | None = None,
    col_pc1: str | None = None,
    col_pc2: str | None = None,
    col_group: str | None = None,
    col_score: str | None = None,
    col_shape: str | None = None,
    col_facet: str | None = None,
) -> dict:
    al = load_aliases()
    for name, col in (
        ("col_sample", col_sample),
        ("col_pc1", col_pc1),
        ("col_pc2", col_pc2),
        ("col_group", col_group),
        ("col_score", col_score),
        ("col_shape", col_shape),
        ("col_facet", col_facet),
    ):
        if col and col not in headers:
            raise DataContractError(f"{name}={col!r} 不在表头中。可用列：{headers}")

    used: set[str] = set()
    warnings: list[str] = []

    c_pc1 = col_pc1 or _match_exact(headers, al["pc1"], used)
    if c_pc1 is None:
        raise DataContractError(
            "找不到主成分横轴坐标列（PC1 / Dim.1 / Axis.1 / PCoA1 / MDS1 / HARMONY_1），"
            f"且输入表不是有效的表达矩阵（需 ≥3 个样本列 × ≥3 个特征行）。当前表头：{headers}。请在 col_pc1 中手动指定。"
        )
    used.add(c_pc1)

    c_pc2 = col_pc2 or _match_exact(headers, al["pc2"], used)
    if c_pc2 is None:
        c_pc2 = _match_exact(headers, al.get("pc2_fallback", []), used)
    if c_pc2 is None:
        raise DataContractError(
            "找不到主成分纵轴坐标列（PC2 / Dim.2 / Axis.2 / PCoA2 / MDS2 / PC3 / HARMONY_2）。"
            f"当前表头：{headers}。请在 col_pc2 中手动指定。"
        )
    used.add(c_pc2)

    c_sample = col_sample or _match_exact(headers, al["sample_id"], used)
    if c_sample is None and "" in headers:
        c_sample = ""
    if c_sample is None and body:
        for h in headers:
            if h in used:
                continue
            idx = headers.index(h)
            vals = [r[idx] for r in body[:50] if idx < len(r) and r[idx] != ""]
            if vals and sum(_is_number(v) for v in vals) < 0.5 * len(vals):
                c_sample = h
                break
    if c_sample is None:
        warnings.append("未找到样本 ID 列，将自动按行号命名为 Sample_1, Sample_2 ...")
    else:
        used.add(c_sample)

    optional: dict[str, str] = {}
    explicit_opt = {
        "group": col_group,
        "score": col_score,
        "shape": col_shape,
        "facet": col_facet,
    }
    for key, aliases in al["optional"].items():
        if explicit_opt.get(key):
            optional[key] = explicit_opt[key]
            used.add(explicit_opt[key])
        else:
            hit = _match_exact(headers, aliases, used)
            if hit is not None:
                optional[key] = hit
                used.add(hit)

    return {
        "sample_id": c_sample,
        "pc1": c_pc1,
        "pc2": c_pc2,
        "optional": optional,
        "warnings": warnings,
    }


def load_and_validate_data(
    source,
    col_sample: str | None = None,
    col_pc1: str | None = None,
    col_pc2: str | None = None,
    col_group: str | None = None,
    col_score: str | None = None,
    col_shape: str | None = None,
    col_facet: str | None = None,
    scale_features: bool = False,
    design: dict | None = None,
) -> tuple[list[dict], dict]:
    headers, body = _read_table(source)

    # If neither col_pc1 nor col_pc2 is explicitly provided, try Mode A first; if Mode A fails, try Mode B (matrix SVD)
    if not col_pc1 and not col_pc2:
        al = load_aliases()
        has_pc1 = _match_exact(headers, al["pc1"], set()) is not None
        has_pc2 = (
            _match_exact(headers, al["pc2"], { _match_exact(headers, al["pc1"], set()) or "" }) is not None
            or _match_exact(headers, al.get("pc2_fallback", []), { _match_exact(headers, al["pc1"], set()) or "" }) is not None
        )
        if not (has_pc1 and has_pc2):
            mat_res = _try_load_matrix_mode(headers, body, scale_features=scale_features)
            if mat_res is not None:
                records, diag = mat_res
                g = design_guardrail(design, records=records)
                diag["guardrail"] = g["level"]
                diag["warnings"].extend(g["messages"])
                return records, diag

    m = map_columns(
        headers, body,
        col_sample=col_sample, col_pc1=col_pc1, col_pc2=col_pc2,
        col_group=col_group, col_score=col_score, col_shape=col_shape, col_facet=col_facet,
    )
    idx_pc1 = headers.index(m["pc1"])
    idx_pc2 = headers.index(m["pc2"])
    idx_sample = headers.index(m["sample_id"]) if m["sample_id"] is not None else None
    opt_idx = {k: headers.index(v) for k, v in m["optional"].items()}

    def cell(row: list[str], idx: int | None) -> str:
        return row[idx].strip() if idx is not None and idx < len(row) else ""

    records: list[dict] = []
    dropped = 0
    for r_i, row in enumerate(body, 1):
        sx = cell(row, idx_pc1)
        sy = cell(row, idx_pc2)
        if not (_is_number(sx) and _is_number(sy)):
            dropped += 1
            continue
        x = float(sx)
        y = float(sy)
        sid = cell(row, idx_sample) or f"Sample_{r_i}"
        grp = cell(row, opt_idx.get("group"))
        egrp = cell(row, opt_idx.get("ellipse_group")) or grp
        shp = cell(row, opt_idx.get("shape"))
        sc_raw = cell(row, opt_idx.get("score"))
        score = float(sc_raw) if _is_number(sc_raw) else float("nan")
        facet = cell(row, opt_idx.get("facet"))
        v1_raw = cell(row, opt_idx.get("pc1_var"))
        v2_raw = cell(row, opt_idx.get("pc2_var"))
        v1 = float(v1_raw) if _is_number(v1_raw) else float("nan")
        v2 = float(v2_raw) if _is_number(v2_raw) else float("nan")
        lbl = cell(row, opt_idx.get("label"))
        layer = cell(row, opt_idx.get("layer")) or "sample"
        records.append({
            "sample_id": sid,
            "pc1": x,
            "pc2": y,
            "group": grp,
            "ellipse_group": egrp,
            "shape": shp,
            "score": score,
            "facet": facet,
            "pc1_var": v1,
            "pc2_var": v2,
            "label": lbl,
            "layer": layer,
        })

    if not records:
        raise DataContractError(
            f"列 pc1={m['pc1']!r}, pc2={m['pc2']!r} 中没有任何有效数值行（共 {len(body)} 行）。请检查列映射。"
        )

    warnings = list(m["warnings"])
    if dropped:
        warnings.append(f"已剔除 {dropped} 行（PC1 或 PC2 为空 / NA / 非数值），保留 {len(records)} 行。")

    # Resolve dataset-level pc1_var and pc2_var (from column if present, else empirical variance share)
    v1_vals = [r["pc1_var"] for r in records if not math.isnan(r["pc1_var"])]
    v2_vals = [r["pc2_var"] for r in records if not math.isnan(r["pc2_var"])]
    if v1_vals and v2_vals:
        pc1_var = v1_vals[0]
        pc2_var = v2_vals[0]
    else:
        xs = np.array([r["pc1"] for r in records], dtype=float)
        ys = np.array([r["pc2"] for r in records], dtype=float)
        vx = float(np.var(xs))
        vy = float(np.var(ys))
        tot = vx + vy
        pc1_var = round(100.0 * vx / tot, 1) if tot > 0 else 50.0
        pc2_var = round(100.0 * vy / tot, 1) if tot > 0 else 50.0
        for r in records:
            r["pc1_var"] = pc1_var
            r["pc2_var"] = pc2_var

    g = design_guardrail(design, records=records)
    warnings.extend(g["messages"])

    mapped = {
        "sample_id": m["sample_id"],
        "pc1": m["pc1"],
        "pc2": m["pc2"],
        **m["optional"],
    }
    diag = {
        "input_mode": "coordinates_table",
        "mapped_columns": mapped,
        "n_input_rows": len(body),
        "n_rows": len(records),
        "n_dropped": dropped,
        "pc1_var": pc1_var,
        "pc2_var": pc2_var,
        "guardrail": g["level"],
        "warnings": warnings,
    }
    return records, diag


# ---------------------------------------------------------------------------
# 3. Markup, Dynamic Placeholders & Statistical Helpers (95% Confidence Ellipse & KDE)
# ---------------------------------------------------------------------------
def _fmt_num(v: float) -> str:
    if math.isnan(v):
        return ""
    if abs(v - round(v)) < 1e-6 and abs(v) >= 1.0:
        return str(int(round(v)))
    return f"{v:.2f}" if abs(v) < 1.0 else f"{v:.1f}"


def _summary_context(records: list[dict], p: dict) -> tuple[dict, dict]:
    sample_recs = [r for r in records if r.get("layer", "sample") != "grid"]
    if not sample_recs:
        sample_recs = records
    facets = sorted({r.get("facet", "") for r in sample_recs})
    f0 = facets[0] if facets else ""
    sub = [r for r in sample_recs if r.get("facet", "") == f0]
    groups = sorted({r.get("group", "") for r in sub if r.get("group", "") and r.get("group") != "Reference"})
    v1 = sub[0]["pc1_var"] if sub and not math.isnan(sub[0]["pc1_var"]) else 0.0
    v2 = sub[0]["pc2_var"] if sub and not math.isnan(sub[0]["pc2_var"]) else 0.0
    counts = {
        "n_samples": len(sub),
        "n_total_rows": len(records),
        "n_groups": max(1, len(groups)),
        "pc1_var": v1,
        "pc2_var": v2,
    }
    ctx = {
        "pc1_var": _fmt_num(v1),
        "pc2_var": _fmt_num(v2),
        "n_samples": f"{len(sub):,}",
        "n_groups": str(max(1, len(groups))),
    }
    return counts, ctx


def _fill(text: str | None, ctx: dict) -> str:
    if not text:
        return ""
    out = str(text)
    for k, v in ctx.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def _mpl_text(text: str | None, ctx: dict | None = None) -> str:
    """Convert tiny markup _{sub}, ^{sup}, *italic* into matplotlib mathtext / string."""
    s = _fill(text, ctx or {})
    if not s:
        return ""
    s = s.replace("−", "-")
    # Convert *italic* to $\it{...}$ when mixed with super/subscripts, or handle line by line
    def repl_line(ln: str) -> str:
        # Handle *word*_{sub}^{sup} patterns cleanly via mathtext
        out = ln
        out = re.sub(r"\*([^*]+)\*", r"$\\mathit{\1}$", out)
        out = re.sub(r"_\{([^}]+)\}", r"$_{\\mathrm{\1}}$", out)
        out = re.sub(r"\^\{([^}]+)\}", r"$^{\\mathrm{\1}}$", out)
        # Merge adjacent math blocks $...$$...$
        out = out.replace("$$", "")
        return out
    return "\n".join(repl_line(line) for line in s.split("\n"))


def compute_confidence_ellipse(
    xs: np.ndarray,
    ys: np.ndarray,
    level: float = 0.95,
    scale: float = 1.0,
    n_pts: int = 120,
) -> np.ndarray | None:
    """
    Compute 2D confidence ellipse polygon vertices (n_pts, 2) via eigendecomposition
    of the 2x2 sample covariance matrix (ddof=1). Returns None if len(xs) < 3.
    For 2 degrees of freedom, chi2(level) = -2 * ln(1 - level) (e.g. 5.99146 for 0.95).
    """
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    if x.size < 3:
        return None
    mx, my = float(np.mean(x)), float(np.mean(y))
    cov = np.cov(np.vstack([x, y]), ddof=1)
    if not np.all(np.isfinite(cov)):
        return None
    # Regularize near-collinear triplets slightly so ellipse stays well-conditioned
    vals, vecs = np.linalg.eigh(cov)
    max_ev = max(float(np.max(vals)), 1e-6)
    vals = np.maximum(vals, max_ev * 0.14)
    lv = min(max(float(level), 0.10), 0.999)
    chi2_df2 = -2.0 * math.log(1.0 - lv)
    radius = math.sqrt(chi2_df2) * float(scale)
    theta = np.linspace(0.0, 2.0 * math.pi, n_pts)
    unit_circle = np.vstack([np.cos(theta), np.sin(theta)])
    transform = vecs @ np.diag(np.sqrt(vals) * radius)
    pts = (transform @ unit_circle).T + np.array([mx, my])
    return pts


def _gaussian_kde_1d(vals: np.ndarray, grid: np.ndarray, bw_scale: float = 1.05) -> np.ndarray:
    """Pure numpy 1D Gaussian KDE with Silverman's rule of thumb."""
    v = np.asarray(vals, dtype=float)
    n = v.size
    if n == 0:
        return np.zeros_like(grid)
    sd = float(np.std(v, ddof=1)) if n > 1 else 0.05
    iqr = float(np.percentile(v, 75) - np.percentile(v, 25)) if n > 2 else sd
    sigma = min(sd, iqr / 1.34) if iqr > 0 else sd
    if sigma <= 1e-6:
        sigma = max(sd, 0.05)
    bw = max(1.06 * sigma * (n ** (-0.2)) * bw_scale, (float(grid[-1] - grid[0]) / 60.0))
    diff = (grid[:, None] - v[None, :]) / bw
    dens = np.mean(np.exp(-0.5 * (diff ** 2)), axis=1) / (bw * math.sqrt(2.0 * math.pi))
    return dens


def _group_color_map(groups: list[str], p: dict) -> dict[str, str]:
    gc = dict(p.get("group_colors") or {})
    pal = list(p.get("palette") or ["#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD", "#8C564B"])
    out: dict[str, str] = {}
    idx = 0
    for g in groups:
        if g in gc:
            out[g] = gc[g]
        elif g == "Reference":
            out[g] = p.get("col_reference", "#D3D3D3")
        else:
            out[g] = pal[idx % len(pal)]
            idx += 1
    return out


def _ordered_groups(records: list[dict], p: dict) -> list[str]:
    present = []
    seen = set()
    for r in records:
        g = r.get("group") or ""
        if g and g not in seen:
            seen.add(g)
            present.append(g)
    pref = list(p.get("legend_order") or [])
    ordered = [g for g in pref if g in seen] + [g for g in present if g not in pref]
    return ordered


def _axis_limits(records: list[dict], p: dict, pad_frac: float = 0.10) -> tuple[tuple[float, float], tuple[float, float]]:
    xs = np.array([r["pc1"] for r in records], dtype=float)
    ys = np.array([r["pc2"] for r in records], dtype=float)
    if p.get("xlim") and len(p["xlim"]) == 2:
        xlim = (float(p["xlim"][0]), float(p["xlim"][1]))
    else:
        xmin, xmax = float(np.min(xs)), float(np.max(xs))
        span = max(xmax - xmin, 1e-3)
        xlim = (xmin - span * pad_frac, xmax + span * pad_frac)
    if p.get("ylim") and len(p["ylim"]) == 2:
        ylim = (float(p["ylim"][0]), float(p["ylim"][1]))
    else:
        ymin, ymax = float(np.min(ys)), float(np.max(ys))
        span = max(ymax - ymin, 1e-3)
        ylim = (ymin - span * pad_frac, ymax + span * pad_frac)
    return xlim, ylim


def _apply_frame_and_ticks(ax, p: dict, xlim: tuple[float, float], ylim: tuple[float, float], ctx: dict):
    ff = p.get("font_family", "Arial")
    lw = float(p.get("axis_line_width", 0.8))
    fc = p.get("frame_color", "#111111")
    frame = p.get("frame", "box")
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)

    if p.get("x_tick_step"):
        step = float(p["x_tick_step"])
        t0 = math.ceil(xlim[0] / step) * step
        ticks = np.arange(t0, xlim[1] + step * 0.01, step)
        ax.set_xticks([round(float(t), 6) for t in ticks if xlim[0] - 1e-6 <= t <= xlim[1] + 1e-6])
    if p.get("y_tick_step"):
        step = float(p["y_tick_step"])
        t0 = math.ceil(ylim[0] / step) * step
        ticks = np.arange(t0, ylim[1] + step * 0.01, step)
        ax.set_yticks([round(float(t), 6) for t in ticks if ylim[0] - 1e-6 <= t <= ylim[1] + 1e-6])

    if p.get("grid"):
        ax.grid(True, linestyle="-", linewidth=0.45, color="#E2E2E2", zorder=0)
        ax.set_axisbelow(True)

    if frame == "corner_axes":
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_xticks([])
        ax.set_yticks([])
        # Draw minimalist bottom-left L-bar axes
        x0, x1 = xlim
        y0, y1 = ylim
        dx = (x1 - x0) * 0.16
        dy = (y1 - y0) * 0.16
        bx = x0 + (x1 - x0) * 0.03
        by = y0 + (y1 - y0) * 0.04
        ax.plot([bx, bx + dx], [by, by], color="#000000", lw=lw, solid_capstyle="butt", clip_on=False, zorder=10)
        ax.plot([bx, bx], [by, by + dy], color="#000000", lw=lw, solid_capstyle="butt", clip_on=False, zorder=10)
        ax.text(
            bx + dx * 0.5, by - dy * 0.24, _mpl_text(p.get("xlab", "PC1"), ctx),
            ha="center", va="top", fontsize=float(p.get("axis_title_size", 10.0)), fontfamily=ff, color="#111111"
        )
        ax.text(
            bx - dx * 0.22, by + dy * 0.5, _mpl_text(p.get("ylab", "PC2"), ctx),
            ha="right", va="center", rotation=90, fontsize=float(p.get("axis_title_size", 10.0)), fontfamily=ff, color="#111111"
        )
        return

    for side, sp in ax.spines.items():
        if frame == "classic" and side in ("top", "right"):
            sp.set_visible(False)
        else:
            sp.set_visible(True)
            sp.set_linewidth(lw)
            sp.set_edgecolor(fc)

    show_ticks = bool(p.get("show_ticks", True))
    show_tick_labels = bool(p.get("show_tick_labels", True))
    ax.tick_params(
        axis="both",
        which="major",
        length=3.5 if show_ticks else 0.0,
        width=lw,
        color=fc,
        labelsize=float(p.get("tick_size", 8.0)),
        labelbottom=show_tick_labels,
        labelleft=show_tick_labels,
    )
    for lbl in ax.get_xticklabels() + ax.get_yticklabels():
        lbl.set_fontfamily(ff)
        if p.get("tick_bold"):
            lbl.set_fontweight("bold")

    if p.get("xlab"):
        ax.set_xlabel(
            _mpl_text(p["xlab"], ctx),
            fontsize=float(p.get("axis_title_size", 9.5)),
            fontweight="bold" if p.get("axis_title_bold") else "normal",
            fontfamily=ff,
            color="#111111",
        )
    if p.get("ylab"):
        ax.set_ylabel(
            _mpl_text(p["ylab"], ctx),
            fontsize=float(p.get("axis_title_size", 9.5)),
            fontweight="bold" if p.get("axis_title_bold") else "normal",
            fontfamily=ff,
            color="#111111",
        )


def _draw_text_annotations(ax, p: dict, ctx: dict):
    ff = p.get("font_family", "Arial")
    for ann in p.get("text_annotations") or []:
        txt = _mpl_text(ann.get("text", ""), ctx)
        ax.text(
            float(ann["x"]),
            float(ann["y"]),
            txt,
            fontsize=float(ann.get("size", p.get("label_size", 8.5))),
            fontweight="bold" if ann.get("bold") else "normal",
            fontstyle="italic" if ann.get("italic") else "normal",
            color=ann.get("color", "#111111"),
            ha=ann.get("ha", "left"),
            va=ann.get("va", "center"),
            fontfamily=ff,
            linespacing=1.15,
            zorder=8,
        )


# ---------------------------------------------------------------------------
# 4. Layout Renderers
# ---------------------------------------------------------------------------
def _render_ellipse_or_grouped(records: list[dict], p: dict, ctx: dict, counts: dict) -> tuple[plt.Figure, list[str], list[str]]:
    """Standard grouped PCA / MDS scatter with optional 95% confidence ellipses, text callouts, or trajectory arrows."""
    ff = p.get("font_family", "Arial")
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    xlim, ylim = _axis_limits(records, p, pad_frac=0.12)
    warnings: list[str] = []

    if p.get("show_zero_lines"):
        ax.axhline(0, color="#888888", lw=0.6, ls="--", zorder=1)
        ax.axvline(0, color="#888888", lw=0.6, ls="--", zorder=1)

    groups = _ordered_groups(records, p)
    if not groups:
        for r in records:
            r["group"] = "Samples"
            r["ellipse_group"] = "Samples"
        groups = ["Samples"]
    gmap = _group_color_map(groups, p)
    emap = dict(p.get("ellipse_colors") or {})

    # 1. Confidence ellipses (grouped by ellipse_group or group)
    if p.get("show_ellipse", False):
        egroups = []
        seen_e = set()
        for r in records:
            eg = r.get("ellipse_group") or r.get("group") or ""
            if eg and eg != "Reference" and eg not in seen_e:
                seen_e.add(eg)
                egroups.append(eg)
        for eg in egroups:
            sub = [r for r in records if (r.get("ellipse_group") or r.get("group")) == eg]
            if len(sub) < 3:
                warnings.append(f"分组 '{eg}' 样本数 n={len(sub)} < 3，已跳过 95% 置信椭圆绘制。")
                continue
            pts = compute_confidence_ellipse(
                np.array([r["pc1"] for r in sub]),
                np.array([r["pc2"] for r in sub]),
                level=float(p.get("ellipse_level", 0.95)),
                scale=float(p.get("ellipse_scale", 1.0)),
            )
            if pts is not None:
                c_fill = emap.get(eg) or gmap.get(eg) or "#888888"
                poly = mpatches.Polygon(
                    pts,
                    closed=True,
                    facecolor=mcolors.to_rgba(c_fill, float(p.get("ellipse_alpha", 0.16))),
                    edgecolor=mcolors.to_rgba(c_fill, 0.95) if p.get("ellipse_edge", True) else "none",
                    linewidth=float(p.get("ellipse_line_width", 1.0)) if p.get("ellipse_edge", True) else 0.0,
                    linestyle=p.get("ellipse_linetype", "solid"),
                    zorder=2,
                )
                ax.add_patch(poly)

    # 2. Points (Reference layer first if present)
    pt_diam = float(p.get("point_size", 5.5))
    pt_area = (pt_diam ** 2) * 0.85
    alpha = float(p.get("point_alpha", 0.92))
    ec = p.get("point_edge_color")
    ew = float(p.get("point_edge_width", 0.0))

    draw_order = (["Reference"] if "Reference" in groups else []) + [g for g in groups if g != "Reference"]
    for idx_g, g in enumerate(draw_order):
        sub = [r for r in records if (r.get("group") or "Samples") == g]
        if not sub:
            continue
        col = gmap.get(g, "#1F77B4")
        ax.scatter(
            [r["pc1"] for r in sub],
            [r["pc2"] for r in sub],
            s=pt_area,
            c=col,
            alpha=0.82 if g == "Reference" else alpha,
            edgecolors=ec if ec else "none",
            linewidths=ew,
            zorder=3 if g == "Reference" else 4 + idx_g * 0.1,
            label=g,
        )

    # 3. Trajectory arrows if present (e.g. pca_37080)
    for arr in p.get("trajectory_arrows") or []:
        style_str = "<|-|>" if arr.get("both") else "-|>"
        curv = float(arr.get("curvature", 0.0))
        patch = mpatches.FancyArrowPatch(
            (float(arr["x0"]), float(arr["y0"])),
            (float(arr["x1"]), float(arr["y1"])),
            connectionstyle=f"arc3,rad={curv}",
            arrowstyle=f"{style_str},head_length=7.5,head_width=4.8",
            color=arr.get("color", "#111111"),
            linewidth=float(arr.get("lw", 1.25)),
            zorder=7,
        )
        ax.add_patch(patch)

    # 4. Text annotations & sample labels
    _draw_text_annotations(ax, p, ctx)
    labelled: list[str] = []
    top_n = int(p.get("top_n_labels", 0) or 0)
    explicit_Set = set(p.get("label_samples") or [])
    cand = [r for r in records if r.get("label") or r["sample_id"] in explicit_Set]
    if top_n > 0 and len(cand) < top_n:
        rest = [r for r in records if r not in cand and r.get("group") != "Reference"]
        rest.sort(key=lambda r: -(r["pc1"] ** 2 + r["pc2"] ** 2))
        cand.extend(rest[: max(0, top_n - len(cand))])
    for r in cand:
        txt = r.get("label") or r["sample_id"]
        labelled.append(r["sample_id"])
        ax.annotate(
            txt,
            (r["pc1"], r["pc2"]),
            xytext=(4, 4),
            textcoords="offset points",
            fontsize=float(p.get("label_size", 7.5)),
            fontstyle="italic" if p.get("label_italic") else "normal",
            fontweight="bold" if p.get("label_bold") else "normal",
            color=p.get("label_color", "#111111"),
            fontfamily=ff,
            zorder=9,
        )

    _apply_frame_and_ticks(ax, p, xlim, ylim, ctx)

    if p.get("title"):
        ax.set_title(
            _mpl_text(p["title"], ctx),
            fontsize=float(p.get("title_size", 11.0)),
            fontweight="bold" if p.get("title_bold") else "normal",
            fontfamily=ff,
            color=p.get("title_color", "#111111"),
            pad=10.0,
        )

    # 5. Legend placement
    leg_mode = p.get("legend", "right")
    leg_groups = [g for g in (p.get("legend_order") or groups) if g in gmap and g != "Reference"]
    leg_labels_map = dict(p.get("legend_labels") or {})
    if leg_mode != "none" and leg_groups:
        if leg_mode == "top_left_stack":
            handles = [
                Line2D(
                    [0], [0], marker="o", linestyle="none",
                    markerfacecolor=gmap[g], markeredgecolor="#000000", markeredgewidth=1.1,
                    markersize=float(p.get("legend_size", 10.5)) * 0.92,
                    label=_mpl_text(leg_labels_map.get(g, g), ctx),
                )
                for g in leg_groups
            ]
            leg = ax.legend(
                handles=handles,
                loc="lower left",
                bbox_to_anchor=(0.0, 0.97),
                frameon=False,
                handletextpad=0.25,
                labelspacing=0.22,
                borderaxespad=0.0,
                prop={"family": ff, "size": float(p.get("legend_size", 10.5))},
            )
        elif leg_mode == "top":
            handles = [
                Line2D(
                    [0], [0], marker="o", linestyle="none",
                    markerfacecolor=gmap[g], markeredgecolor="none",
                    markersize=float(p.get("legend_size", 10.5)) * 0.85,
                    label=_mpl_text(leg_labels_map.get(g, g), ctx),
                )
                for g in leg_groups
            ]
            ax.legend(
                handles=handles,
                loc="lower center",
                bbox_to_anchor=(0.5, 1.01),
                ncol=len(leg_groups),
                frameon=False,
                handletextpad=0.25,
                columnspacing=1.2,
                prop={"family": ff, "size": float(p.get("legend_size", 10.5))},
            )
        else:
            handles = [
                Line2D(
                    [0], [0], marker="o", linestyle="none",
                    markerfacecolor=gmap[g], markeredgecolor="none",
                    markersize=float(p.get("legend_size", 9.0)) * 0.78,
                    label=_mpl_text(leg_labels_map.get(g, g), ctx),
                )
                for g in leg_groups
            ]
            leg = ax.legend(
                handles=handles,
                title=_mpl_text(p.get("legend_title", ""), ctx) or None,
                loc="center left",
                bbox_to_anchor=(1.01, 0.52),
                frameon=False,
                handletextpad=0.35,
                labelspacing=0.42,
                prop={"family": ff, "size": float(p.get("legend_size", 9.0))},
                title_fontsize=float(p.get("legend_size", 9.0)) * 1.05,
            )
            if leg and leg.get_title():
                leg.get_title().set_fontfamily(ff)

    fig.tight_layout()
    return fig, labelled, warnings


def _render_continuous(records: list[dict], p: dict, ctx: dict, counts: dict) -> tuple[plt.Figure, list[str], list[str]]:
    """Continuous colorbar PCA scatter (e.g. pca_17028 Fish EC50)."""
    ff = p.get("font_family", "Arial")
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    xlim, ylim = _axis_limits(records, p, pad_frac=0.08)

    cmap = mcolors.LinearSegmentedColormap.from_list("pca_cont", list(p.get("cmap_colors") or ["#053061", "#F7F7F7", "#67001F"]))
    scores = np.array([r["score"] if not math.isnan(r["score"]) else 0.0 for r in records], dtype=float)
    if p.get("cbar_limits") and len(p["cbar_limits"]) == 2:
        vmin, vmax = float(p["cbar_limits"][0]), float(p["cbar_limits"][1])
    else:
        vmin, vmax = float(np.min(scores)), float(np.max(scores))
        if abs(vmax - vmin) < 1e-9:
            vmax = vmin + 1.0

    pt_diam = float(p.get("point_size", 3.2))
    sc = ax.scatter(
        [r["pc1"] for r in records],
        [r["pc2"] for r in records],
        c=scores,
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        s=(pt_diam ** 2) * 0.85,
        alpha=float(p.get("point_alpha", 0.88)),
        edgecolors="none",
        zorder=3,
    )
    _apply_frame_and_ticks(ax, p, xlim, ylim, ctx)

    if p.get("title"):
        if p.get("title_inside"):
            ax.text(
                0.03, 0.98, _mpl_text(p["title"], ctx),
                transform=ax.transAxes, ha="left", va="top",
                fontsize=float(p.get("title_size", 11.0)),
                color=p.get("title_color", "#243746"),
                fontfamily=ff,
            )
        else:
            ax.set_title(_mpl_text(p["title"], ctx), fontsize=float(p.get("title_size", 11.0)), fontfamily=ff)

    cbar = fig.colorbar(sc, ax=ax, fraction=0.042, pad=0.035, aspect=18)
    cbar.outline.set_linewidth(0.6)
    cbar.outline.set_edgecolor("#333333")
    if p.get("cbar_ticks"):
        cbar.set_ticks([float(t) for t in p["cbar_ticks"]])
    if p.get("cbar_tick_labels"):
        cbar.set_ticklabels([_mpl_text(lbl, ctx) for lbl in p["cbar_tick_labels"]])
    cbar.ax.tick_params(labelsize=float(p.get("tick_size", 9.0)), length=2.5, width=0.6)
    if p.get("cbar_label"):
        cbar.ax.set_title(_mpl_text(p["cbar_label"], ctx), fontsize=float(p.get("tick_size", 9.5)), fontfamily=ff, pad=6.0)

    fig.tight_layout()
    return fig, [], []


def _render_facet_continuous(records: list[dict], p: dict, ctx: dict, counts: dict) -> tuple[plt.Figure, list[str], list[str]]:
    """Multi-panel continuous marker expression PCA grid with central differentiation arrows (pca_105838)."""
    ff = p.get("font_family", "Arial")
    present_facets = sorted({r.get("facet", "") for r in records if r.get("facet", "")})
    pref_order = list(p.get("facet_order") or [])
    facets = [f for f in pref_order if f in present_facets] + [f for f in present_facets if f not in pref_order]
    if not facets:
        return _render_continuous(records, p, ctx, counts)

    ncol = int(p.get("panel_ncol", 2))
    nrow = math.ceil(len(facets) / ncol)
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    cmap = mcolors.LinearSegmentedColormap.from_list("pca_fcont", list(p.get("cmap_colors") or ["#053061", "#F7F7F7", "#67001F"]))
    xlim, ylim = _axis_limits(records, p, pad_frac=0.08)
    vmax_map = dict(p.get("facet_vmax") or {})

    # Position panels cleanly with room in the center gutter for differentiation arrows
    has_center_arrows = bool(p.get("center_arrows")) and ncol == 2 and nrow >= 2
    for idx, f_name in enumerate(facets):
        r_idx = idx // ncol
        c_idx = idx % ncol
        sub = [r for r in records if r.get("facet") == f_name]
        if not sub:
            continue
        # Compute normalized subplot box [left, bottom, width, height]
        row_top = 0.94 - r_idx * (0.88 / nrow)
        box_h = (0.88 / nrow) * 0.72
        row_bot = row_top - box_h
        if has_center_arrows and r_idx < 2:
            left = 0.08 if c_idx == 0 else 0.59
            box_w = 0.27
        elif has_center_arrows and r_idx == 2:
            left = 0.14 if c_idx == 0 else 0.56
            box_w = 0.27
        else:
            left = 0.08 + c_idx * (0.88 / ncol)
            box_w = (0.88 / ncol) * 0.70

        ax = fig.add_axes([left, row_bot, box_w, box_h])
        scores = np.array([r["score"] if not math.isnan(r["score"]) else 0.0 for r in sub], dtype=float)
        vmax = float(vmax_map.get(f_name, max(float(np.max(scores)), 0.1)))
        # Sort so higher expression points draw on top
        order = np.argsort(scores)
        sc = ax.scatter(
            [sub[i]["pc1"] for i in order],
            [sub[i]["pc2"] for i in order],
            c=scores[order],
            cmap=cmap,
            vmin=0.0,
            vmax=vmax,
            s=(float(p.get("point_size", 2.8)) ** 2) * 0.85,
            alpha=float(p.get("point_alpha", 0.95)),
            edgecolors="none",
        )
        _apply_frame_and_ticks(ax, p, xlim, ylim, ctx)
        ax.set_title(f_name, fontsize=float(p.get("title_size", 9.5)), fontfamily=ff, pad=4.0)

        cax = fig.add_axes([left + box_w + 0.008, row_bot, 0.014, box_h])
        cb = fig.colorbar(sc, cax=cax)
        cb.outline.set_linewidth(0.6)
        cb.ax.tick_params(labelsize=float(p.get("tick_size", 7.0)), length=2.2, width=0.5)
        if p.get("cbar_label"):
            cax.text(
                0.5, -0.10, _mpl_text(p["cbar_label"], ctx),
                transform=cax.transAxes, ha="center", va="top",
                fontsize=float(p.get("tick_size", 7.0)), fontfamily=ff,
            )

    if has_center_arrows:
        ca = p["center_arrows"]
        fig.text(
            0.495, 0.335, ca.get("root_label", "Schwann cell progenitor"),
            ha="center", va="center", fontsize=8.0, fontfamily=ff, color="#111111",
        )
        # Left & right vertical upward arrows between row 1 and row 2
        for x_pos, label_txt in ((0.462, ca.get("left_label", "Glial differentiation")), (0.528, ca.get("right_label", "Neuronal differentiation"))):
            arr = mpatches.FancyArrowPatch(
                (x_pos, 0.36), (x_pos, 0.505),
                transform=fig.transFigure,
                arrowstyle="-|>,head_length=6,head_width=3.5",
                color="#000000", linewidth=1.35,
            )
            fig.patches.append(arr)
            fig.text(
                x_pos, 0.52, label_txt,
                ha="center", va="bottom", rotation=90,
                fontsize=8.2, fontfamily=ff, color="#111111",
            )

    return fig, [], []


def _render_biplot_density(records: list[dict], p: dict, ctx: dict, counts: dict) -> tuple[plt.Figure, list[str], list[str]]:
    """PCA Biplot with 2D pixel-count heatmap + sampling points + loading vectors (pca_5153)."""
    ff = p.get("font_family", "Arial")
    fig, ax = plt.subplots(figsize=(float(p["width"]), float(p["height"])))
    xlim, ylim = _axis_limits(records, p, pad_frac=0.10)

    cmap = mcolors.LinearSegmentedColormap.from_list("pca_vir", list(p.get("cmap_colors") or ["#440154", "#21918C", "#FDE725"]))
    grid_recs = [r for r in records if r.get("layer") == "grid"]
    samp_recs = [r for r in records if r.get("layer") != "grid"]

    if grid_recs:
        gx = np.array([r["pc1"] for r in grid_recs], dtype=float)
        gy = np.array([r["pc2"] for r in grid_recs], dtype=float)
        gc = np.array([r["score"] if not math.isnan(r["score"]) else 100.0 for r in grid_recs], dtype=float)
        sc = ax.scatter(
            gx, gy, c=gc, cmap=cmap, vmin=100.0, vmax=2450.0,
            marker="s", s=16.5, edgecolors="none", zorder=1,
        )
    else:
        # Compute 2D histogram on custom sample dataset
        xs = np.array([r["pc1"] for r in samp_recs], dtype=float)
        ys = np.array([r["pc2"] for r in samp_recs], dtype=float)
        H, xedges, yedges = np.histogram2d(xs, ys, bins=28, range=[xlim, ylim])
        xc = 0.5 * (xedges[:-1] + xedges[1:])
        yc = 0.5 * (yedges[:-1] + yedges[1:])
        XX, YY = np.meshgrid(xc, yc, indexing="ij")
        mask = H > 0
        sc = ax.scatter(
            XX[mask], YY[mask], c=H[mask], cmap=cmap,
            marker="s", s=36.0, edgecolors="none", zorder=1,
        )

    # Sampling points (white-ringed grey circles + colored seasonal/core plots)
    gmap = dict(p.get("group_colors") or {})
    for r in samp_recs:
        g = r.get("group", "")
        if g == "Pantropical plots" or not g:
            ax.scatter(
                [r["pc1"]], [r["pc2"]], s=18.0, facecolors="none",
                edgecolors="#FFFFFF", linewidths=0.8, alpha=0.55, zorder=3,
            )
        else:
            col = gmap.get(g, "#F18F01")
            ax.scatter(
                [r["pc1"]], [r["pc2"]], s=18.0, c=col,
                edgecolors="#FFFFFF", linewidths=0.75, zorder=4,
            )

    # Loading vectors from (0, 0) + white-haloed red labels
    for ld in p.get("loadings") or []:
        vx, vy = float(ld["x"]), float(ld["y"])
        lx, ly = float(ld.get("lx", vx * 1.18)), float(ld.get("ly", vy * 1.18))
        arr = mpatches.FancyArrowPatch(
            (0.0, 0.0), (vx, vy),
            arrowstyle="->,head_length=5.5,head_width=3.2",
            color="#29C5D6", linewidth=1.05, zorder=6,
        )
        ax.add_patch(arr)
        txt = ax.text(
            lx, ly, _mpl_text(ld["name"], ctx),
            color="#D90000", fontsize=8.8, fontweight="bold", fontfamily=ff,
            ha="center", va="center", zorder=7,
        )
        txt.set_path_effects([mpe.withStroke(linewidth=2.2, foreground="#FFFFFF")])

    _apply_frame_and_ticks(ax, p, xlim, ylim, ctx)

    # Inset vertical colorbar on bottom-right outside box
    fig.subplots_adjust(left=0.14, right=0.82, bottom=0.14, top=0.95)
    cax = fig.add_axes([0.84, 0.14, 0.048, 0.42])
    cb = fig.colorbar(sc, cax=cax)
    cb.outline.set_visible(False)
    if grid_recs:
        cb.set_ticks([500, 1000, 1500, 2000])
        cb.set_ticklabels(["500", "1,000", "1,500", "2,000"])
    cb.ax.tick_params(labelsize=8.5, length=3.0, width=0.6)
    cax.text(
        0.48, 0.50, _mpl_text(p.get("cbar_label", "Pixel count"), ctx),
        transform=cax.transAxes, rotation=90, ha="center", va="center",
        color="#FFFFFF", fontsize=9.2, fontfamily=ff,
    )
    return fig, [], []


def _render_marginal_kde(records: list[dict], p: dict, ctx: dict, counts: dict) -> tuple[plt.Figure, list[str], list[str]]:
    """Joint PCA scatter + top/right marginal KDE density plots (pca_102206)."""
    ff = p.get("font_family", "Arial")
    fig = plt.figure(figsize=(float(p["width"]), float(p["height"])))
    xlim, ylim = _axis_limits(records, p, pad_frac=0.12)

    ax_main = fig.add_axes([0.16, 0.16, 0.52, 0.61])
    ax_top = fig.add_axes([0.16, 0.79, 0.52, 0.12], sharex=ax_main)
    ax_right = fig.add_axes([0.70, 0.16, 0.10, 0.61], sharey=ax_main)

    groups = _ordered_groups(records, p)
    if not groups:
        for r in records:
            r["group"] = "Cohort 1"
        groups = ["Cohort 1"]
    gmap = _group_color_map(groups, p)

    pt_diam = float(p.get("point_size", 4.8))
    xgrid = np.linspace(xlim[0], xlim[1], 160)
    ygrid = np.linspace(ylim[0], ylim[1], 160)

    for g in groups:
        sub = [r for r in records if (r.get("group") or "Cohort 1") == g]
        if not sub:
            continue
        col = gmap[g]
        xs = np.array([r["pc1"] for r in sub], dtype=float)
        ys = np.array([r["pc2"] for r in sub], dtype=float)
        ax_main.scatter(
            xs, ys, s=(pt_diam ** 2) * 0.9, c=col,
            alpha=float(p.get("point_alpha", 0.96)),
            edgecolors=p.get("point_edge_color", "#FFFFFF"),
            linewidths=float(p.get("point_edge_width", 0.5)),
            label=g, zorder=4,
        )
        dx = _gaussian_kde_1d(xs, xgrid, bw_scale=1.05)
        dy = _gaussian_kde_1d(ys, ygrid, bw_scale=1.05)
        ax_top.fill_between(xgrid, 0, dx, color=col, alpha=0.22)
        ax_top.plot(xgrid, dx, color=col, lw=1.0)
        ax_right.fill_betweenx(ygrid, 0, dy, color=col, alpha=0.22)
        ax_right.plot(dy, ygrid, color=col, lw=1.0)

    _apply_frame_and_ticks(ax_main, p, xlim, ylim, ctx)

    for ax_m, is_top in ((ax_top, True), (ax_right, False)):
        ax_m.spines["top"].set_visible(False)
        ax_m.spines["right"].set_visible(False)
        ax_m.spines["left"].set_linewidth(0.6)
        ax_m.spines["bottom"].set_linewidth(0.6)
        if is_top:
            ax_m.set_yticks([])
            ax_m.tick_params(labelbottom=False, length=2.5, width=0.6)
            ax_m.set_ylim(bottom=0)
        else:
            ax_m.set_xticks([])
            ax_m.tick_params(labelleft=False, length=2.5, width=0.6)
            ax_m.set_xlim(left=0)

    if p.get("title"):
        fig.text(
            0.42, 0.94, _mpl_text(p["title"], ctx),
            ha="center", va="top", fontsize=float(p.get("title_size", 11.5)), fontfamily=ff,
        )
    if p.get("r2_text"):
        fig.text(
            0.74, 0.94, _mpl_text(p["r2_text"], ctx),
            ha="left", va="top", fontsize=9.8, fontfamily=ff, linespacing=1.35,
        )

    handles = [
        Line2D([0], [0], marker="o", linestyle="none", markerfacecolor=gmap[g], markeredgecolor="none", markersize=6.0, label=g)
        for g in groups
    ]
    fig.legend(
        handles=handles, loc="upper left", bbox_to_anchor=(0.76, 0.76),
        frameon=False, handletextpad=0.2, prop={"family": ff, "size": float(p.get("legend_size", 9.0))},
    )
    return fig, [], []


def _render_integration_grid(records: list[dict], p: dict, ctx: dict, counts: dict) -> tuple[plt.Figure, list[str], list[str]]:
    """3x2 unintegrated PCA vs HARMONY batch-integration grid (pca_55309)."""
    ff = p.get("font_family", "Arial")
    fig, axes = plt.subplots(3, 2, figsize=(float(p["width"]), float(p["height"])))
    gmap = dict(p.get("group_colors") or {})
    panel_order = [
        ("Technology|PCA", 0, 0), ("Technology|HARMONY", 0, 1),
        ("Unique|PCA", 1, 0), ("Unique|HARMONY", 1, 1),
        ("Clusters|PCA", 2, 0), ("Clusters|HARMONY", 2, 1),
    ]
    pt_s = (float(p.get("point_size", 1.3)) ** 2) * 0.75

    for fname, r_i, c_i in panel_order:
        ax = axes[r_i, c_i]
        sub = [r for r in records if r.get("facet") == fname]
        if not sub:
            sub = records
        # Sort so 'no' (grey) is drawn beneath 'yes' (dark red) in row 1
        if r_i == 1:
            sub = sorted(sub, key=lambda r: 0 if r.get("group") == "no" else 1)
        cols = [gmap.get(r.get("group", ""), "#3B7BBF") for r in sub]
        ax.scatter(
            [r["pc1"] for r in sub],
            [r["pc2"] for r in sub],
            c=cols, s=pt_s, alpha=float(p.get("point_alpha", 0.78)), edgecolors="none",
        )
        if c_i == 0:
            ax.set_xlim(-14.0, 11.2)
            ax.set_xticks([-10, -5, 0, 5, 10])
        else:
            ax.set_xlim(-11.0, 8.2)
            ax.set_xticks([-10, -5, 0, 5])
        ax.set_ylim(-11.0, 7.5)
        ax.set_yticks([-10, -5, 0, 5])
        for sp in ax.spines.values():
            sp.set_linewidth(0.5)
            sp.set_edgecolor("#555555")
        ax.tick_params(labelsize=float(p.get("tick_size", 8.0)), length=2.5, width=0.5)
        if r_i == 1:
            ax.set_ylabel(p.get("ylab", "PC2") if c_i == 0 else p.get("ylab_right", "HARMONY_2"), fontsize=10.5, fontfamily=ff)
        if r_i == 2:
            ax.set_xlabel(p.get("xlab", "PC1") if c_i == 0 else p.get("xlab_right", "HARMONY_1"), fontsize=10.5, fontfamily=ff)

    # Legend next to middle-right panel
    handles = [
        Line2D([0], [0], marker="o", linestyle="none", markerfacecolor="#8B0000", markeredgecolor="none", markersize=5.5, label="yes"),
        Line2D([0], [0], marker="o", linestyle="none", markerfacecolor="#CCCCCC", markeredgecolor="none", markersize=5.5, label="no"),
    ]
    axes[1, 1].legend(
        handles=handles,
        title=p.get("legend_title", "Unique\nacross\nreplicates"),
        loc="center left",
        bbox_to_anchor=(1.03, 0.5),
        frameon=False,
        handletextpad=0.25,
        prop={"family": ff, "size": 7.8},
        title_fontsize=8.2,
    )
    fig.subplots_adjust(left=0.11, right=0.82, bottom=0.10, top=0.96, wspace=0.34, hspace=0.28)
    return fig, [], []


_LAYOUTS = {
    "ellipse": _render_ellipse_or_grouped,
    "single": _render_ellipse_or_grouped,
    "reference_query": _render_ellipse_or_grouped,
    "trajectory": _render_ellipse_or_grouped,
    "continuous": _render_continuous,
    "facet_continuous": _render_facet_continuous,
    "biplot_density": _render_biplot_density,
    "marginal_kde": _render_marginal_kde,
    "integration_grid": _render_integration_grid,
}


def _layout_ok(records: list[dict], p: dict) -> tuple[bool, str]:
    reqs = p.get("requires") or []
    for req in reqs:
        if req == "facet":
            if not any(r.get("facet") for r in records):
                return False, "当前数据缺少分面列 'facet'"
        elif req == "score":
            if not any(not math.isnan(r.get("score", float("nan"))) for r in records):
                return False, "当前数据缺少连续数值列 'score'"
    return True, ""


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
    recs = copy.deepcopy(records)
    counts, ctx = _summary_context(recs, p)
    layout = p.get("layout", "ellipse")
    warnings: list[str] = []

    ok, why = _layout_ok(recs, p)
    if not ok:
        warnings.append(f"{why}；已自动退回为通用分组 PCA 散点/置信椭圆图。")
        layout = "ellipse"
        p["layout"] = "ellipse"

    renderer = _LAYOUTS.get(layout, _render_ellipse_or_grouped)
    fig, labelled, r_warns = renderer(recs, p, ctx, counts)
    warnings.extend(r_warns)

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


def render_pca(
    records: list[dict],
    template_id: str,
    params: dict | None = None,
    out_path: str | Path = "pca.pdf",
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
# 5. Reproducible script export (standalone: engine + spec are embedded)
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
# Reproducible PCA / Ordination plot — ds-science plot-pca (spec {load_spec()["spec_version"]})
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
        meta = render_pca(records, TEMPLATE_ID, PARAMS, out_path=f"pca_{{TEMPLATE_ID}}.{{ext}}")
    print("counts:", meta["counts"], "->", f"pca_{{TEMPLATE_ID}}.pdf/.png/.svg")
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
    r_engine = (SKILL_DIR / "R" / "pca_engine.R").read_text(encoding="utf-8").split(ENGINE_END_MARKER)[0]

    def rstr(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    spec_json = json.dumps(_embedded_spec(tid), ensure_ascii=False)
    alias_json = json.dumps(load_aliases(), ensure_ascii=False)
    params_json = json.dumps(up, ensure_ascii=False)
    mapping_args = ", ".join(f"{k} = {rstr(v)}" for k, v in mapping.items() if v)
    return f'''#!/usr/bin/env Rscript
# ============================================================================
# Reproducible PCA / Ordination plot — ds-science plot-pca (spec {load_spec()["spec_version"]})
# Template : {tid}  (rank {tpl["rank"]}, Source figure #{tpl["plot_id"]})
# Source   : {tpl["journal"]} {tpl["year"]} {tpl["figure_panel"]}  https://doi.org/{tpl["doi"]}
# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork
# This file is standalone: the plotting engine and template spec are embedded below.
# ============================================================================
{r_engine}
# ---------------------------------------------------------------------------
# User settings
# ---------------------------------------------------------------------------
.PCA_SPEC <- jsonlite::fromJSON({rstr(spec_json)}, simplifyVector = FALSE)
.PCA_ALIASES <- jsonlite::fromJSON({rstr(alias_json)}, simplifyVector = FALSE)

DATA_PATH   <- {rstr(data_path)}
TEMPLATE_ID <- {rstr(tid)}
DESIGN      <- jsonlite::fromJSON({rstr(json.dumps(design or {}))}, simplifyVector = FALSE)
PARAMS      <- jsonlite::fromJSON({rstr(params_json)}, simplifyVector = FALSE)

dat <- load_pca_data(DATA_PATH{", " + mapping_args if mapping_args else ""}, design = if (length(DESIGN)) DESIGN else NULL)
message("mapped columns: ", paste(names(dat$diag$mapped_columns), unlist(dat$diag$mapped_columns), sep = "=", collapse = ", "))
for (w in dat$diag$warnings) message("WARNING: ", w)
res <- plot_pca(dat$data, TEMPLATE_ID, PARAMS)
for (ext in c("pdf", "png", "svg")) save_pca(res, paste0("pca_", TEMPLATE_ID, ".", ext))
message("n_samples=", res$counts$n_samples, " n_groups=", res$counts$n_groups)
'''


# ---------------------------------------------------------------------------
# 6. Verification and CLI (not embedded in exported scripts)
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
    archive = SKILL_DIR.parent.parent / "pca"
    rscript = shutil.which("Rscript") or ("/Users/aya/miniconda3/bin/Rscript" if Path("/Users/aya/miniconda3/bin/Rscript").exists() else None)
    results = []
    for tpl in list_templates():
        tid = tpl["id"]
        if only and tid not in only:
            continue
        records, diag = load_demo(tid)
        py_png = out_dir / f"{tid}_python.png"
        meta = render_pca(records, tid, None, out_path=py_png, dpi=220, demo=True)
        render_pca(records, tid, None, out_path=out_dir / f"{tid}_python.pdf", demo=True)
        orig_p = archive / f"plot_{tpl['plot_id']}" / "figure.webp"
        paths, titles = [orig_p], [f"Original (Source figure #{tpl['plot_id']})"]
        paths.append(py_png)
        titles.append("Python engine")
        if with_r and rscript:
            r_png = out_dir / f"{tid}_R.png"
            cmd = [
                rscript, str(SKILL_DIR / "R" / "pca_engine.R"),
                "--input", str(DATASETS_DIR / tpl["demo_dataset"]),
                "--template", tid, "--out", str(r_png), "--demo", "--dpi", "220",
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
    ap = argparse.ArgumentParser(description="ds-science PCA / Ordination engine (spec v2.0.0)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--with-r", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--input")
    ap.add_argument("--template", default="pca_11267")
    ap.add_argument("--out", "--output", dest="out", default="pca.pdf")
    ap.add_argument("--col-sample")
    ap.add_argument("--col-pc1")
    ap.add_argument("--col-pc2")
    ap.add_argument("--col-group")
    ap.add_argument("--col-score")
    ap.add_argument("--col-shape")
    ap.add_argument("--col-facet")
    ap.add_argument("--scale-features", action="store_true")
    ap.add_argument("--params", help="JSON string or path with parameter overrides")
    ap.add_argument("--demo", action="store_true", help="apply the template's demo axis overrides")
    ap.add_argument("--n-samples", type=int)
    ap.add_argument("--min-group-n", type=int)
    ap.add_argument("--export-py", help="write standalone reproducible Python script to path")
    ap.add_argument("--export-r", help="write standalone reproducible R script to path")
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
    if a.n_samples is not None:
        design["n_samples"] = a.n_samples
    if a.min_group_n is not None:
        design["min_group_n"] = a.min_group_n
    try:
        records, diag = load_and_validate_data(
            a.input,
            col_sample=a.col_sample, col_pc1=a.col_pc1, col_pc2=a.col_pc2,
            col_group=a.col_group, col_score=a.col_score, col_shape=a.col_shape, col_facet=a.col_facet,
            scale_features=a.scale_features, design=design or None,
        )
    except DataContractError as e:
        print("DataContractError:", e, file=sys.stderr)
        sys.exit(2)
    print("mapped:", diag["mapped_columns"], "rows:", diag["n_rows"])
    for w in diag["warnings"]:
        print("WARNING:", w)
    meta = render_pca(records, a.template, params, out_path=a.out, demo=a.demo)
    for w in meta["warnings"]:
        print("WARNING:", w)
    if a.export_py:
        Path(a.export_py).write_text(generate_python_script(a.template, params, a.input, design=design or None), encoding="utf-8")
    if a.export_r:
        Path(a.export_r).write_text(generate_r_script(a.template, params, a.input, design=design or None), encoding="utf-8")
    print("wrote", a.out, meta["counts"])


if __name__ == "__main__":
    main()
