"""Recommend supported plot inputs without inventing statistics or rendering figures."""
from __future__ import annotations

import csv
import importlib
import io
import json
import math
import secrets
import sys
import threading
import time
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 500
MAX_COLUMNS = 256
SKILLS = {
    "plot-volcano": ("volcano", "火山图", "Volcano", "效应值与 P/FDR 列", "effect size and P/FDR columns"),
    "plot-pca": ("pca", "PCA 降维", "PCA", "主成分坐标或至少 3×3 的表达矩阵", "coordinates or a numeric expression matrix of at least 3×3"),
    "plot-heatmap": ("heatmap", "聚类热图", "Heatmap", "表达矩阵，或行标识、列标识、数值列", "an expression matrix, or row/column identifiers and values"),
    "plot-gsea": ("gsea", "GSEA 富集", "GSEA", "rank 与 running_ES，或通路、NES、P/FDR", "rank and running ES, or pathway, NES and P/FDR"),
    "plot-enrichment-dot": ("enrichment_dot", "富集气泡", "Enrichment dot", "通路与富集指标，或基因、分组与表达/比例列", "pathways and enrichment values, or genes, groups and expression/proportion"),
    "plot-enrichment-bar": ("enrichment_bar", "富集条形", "Enrichment bar", "通路名称与富集指标或 P/FDR", "pathway names and enrichment values or P/FDR"),
    "plot-wgcna": ("wgcna", "WGCNA", "WGCNA", "模块-性状结果、模块网络、GS/MM 或软阈值诊断表", "module/trait results, module networks, GS/MM or soft-power diagnostics"),
}


def norm(value):
    return "".join(c for c in value.lower() if c.isalnum())


@lru_cache(maxsize=7)
def aliases(skill):
    return json.loads((ROOT / skill / "spec/column_aliases.json").read_text())


@lru_cache(maxsize=7)
def engine(skill):
    sys.path.insert(0, str(ROOT / skill / "python"))
    return importlib.import_module(SKILLS[skill][0] + "_engine")


def parse_table(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("请选择包含表头和数据行的 CSV / TSV 表格。")
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("表格超过 8 MiB，请先选择较小的结果表。")
    if "\0" in text:
        raise ValueError("当前文件不是可读取的文本表格。")
    text = text.lstrip("\ufeff")
    first = text.splitlines()[0]
    delimiter = "\t" if "\t" in first else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    headers = next(reader)
    if len(headers) < 2 or len(headers) > MAX_COLUMNS:
        raise ValueError("需要 2–256 列的 CSV / TSV 表格。")
    named = [norm(h) for h in headers if h.strip()]
    if len(named) != len(set(named)):
        raise ValueError("表格中存在重复列名，请先区分这些列。")
    rows = []
    sampled = False
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(headers):
            raise ValueError("数据行与表头列数不一致，请检查分隔符和引号。")
        if len(rows) == MAX_ROWS:
            sampled = True
            break
        rows.append(row)
    if not rows:
        raise ValueError("表格只有列名，没有数据行。")
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    return headers, rows, out.getvalue(), sampled


def analyze(text, name="data.tsv"):
    headers, rows, sample, sampled = parse_table(text)
    lookup = {norm(h): h for h in headers}

    def match(names):
        return next((lookup[norm(a)] for a in names if norm(a) in lookup), None)

    def numeric(column):
        if column is None:
            return False
        values = [r[headers.index(column)].strip() for r in rows]
        try:
            return bool(values) and all(v and math.isfinite(float(v)) for v in values)
        except ValueError:
            return False

    pa, ha = aliases("plot-pca"), aliases("plot-heatmap")
    matrix_ids = pa["feature_id_matrix"] + ["sample", "samples", "sample_id", "sample_name", "cell_id", "barcode"]
    first_id = norm(headers[0]) in {norm(a) for a in matrix_ids} or headers[0] == ""
    start = 2 if len(headers) > 4 and match(pa["optional"]["group"]) == headers[1] and not numeric(headers[1]) else 1
    matrix = first_id and len(rows) >= 3 and len(headers) - start >= 3 and all(numeric(h) for h in headers[start:])
    result_markers = {"padj", "pvalue", "pval", "fdr", "qvalue", "log2foldchange", "log2fc", "logfc", "nes", "mm", "kme", "gs", "sftr2"}
    matrix = matrix and not bool(set(lookup) & result_markers)
    term = match(["description", "term", "pathway", "pathway_name", "go_term", "go_id", "kegg_id", "geneset", "gene_set", "signature"])
    candidates = {}
    va = aliases("plot-volcano")
    x = match(va["x_val"]) or next((h for h in headers if any(h.lower().endswith(s) for s in va["x_val_suffix"])), None)
    y = match(va["neg_log10_y"] + va["y_adjusted"] + va["y_raw"]) or next((h for h in headers if any(h.lower().endswith(s) for s in va["y_adjusted_suffix"] + va["y_raw_suffix"])), None)
    candidates["plot-volcano"] = bool(x and y and x != y)
    candidates["plot-pca"] = bool(match(pa["pc1"]) and match(pa["pc2"] + pa["pc2_fallback"])) or matrix
    hr, hc, hv = match(ha["row_id"]), match(ha["col_id"]), match(ha["value"])
    long_heatmap = len({hr, hc, hv} - {None}) == 3
    candidates["plot-heatmap"] = matrix or long_heatmap
    ga = aliases("plot-gsea")
    running = match(ga["format_a_running"]["rank"]) and match(ga["format_a_running"]["running_es"])
    summary = term and match(ga["format_b_summary"]["nes"]) and match(ga["format_b_summary"]["fdr"] + ga["format_b_summary"]["pval"])
    candidates["plot-gsea"] = bool(running or summary)
    da = aliases("plot-enrichment-dot")
    gene_dot = match(["gene", "gene_symbol", "features.plot"]) and match(da["x_categorical"]) and match(da["size_val"]) and match(da["color_score"])
    candidates["plot-enrichment-dot"] = bool(term or gene_dot)
    candidates["plot-enrichment-bar"] = bool(term)
    wa = aliases("plot-wgcna")
    candidates["plot-wgcna"] = bool(match(wa["module"]) or (match(wa["mm"]) and match(wa["gs"])) or (match(wa["power"]) and match(wa["sft_r2"])))

    recommendations, unavailable = [], []
    for skill, (_, zh, en, need, need_en) in SKILLS.items():
        missing = {"skill_id": skill, "label": zh, "label_en": en, "reason": "需要" + need + "。", "reason_en": "Requires " + need_en + "."}
        if not candidates[skill]:
            unavailable.append(missing)
            continue
        try:
            mod = engine(skill)
            records, diag = mod.load_and_validate_data(sample)
            if not records or diag.get("guardrail") == "block":
                raise ValueError("数据校验未通过。" + "；".join(diag.get("warnings", [])))
            kind = diag.get("data_kind") or diag.get("input_mode") or diag.get("format") or records[0].get("format", "")
            layout = None
            if skill == "plot-gsea":
                layout = "classic_running" if records[0].get("format") == "running" else "lollipop"
            elif skill == "plot-heatmap":
                layout = "tile"
            elif skill == "plot-wgcna":
                layout = {"module_trait_wide": "module_trait", "module_enrichment": "module_enrichment_dot", "gene_network": "hub_network", "gene_dendrogram": "dendrogram"}.get(kind, kind)
            templates = mod.list_templates()
            fallback = next((t for t in templates if t.get("style", {}).get("layout") == "module_heatmap_composite"), templates[0]) if skill == "plot-wgcna" and layout == "module_trait" else templates[0]
            tpl = next((t for t in templates if t.get("style", {}).get("layout") == layout), fallback)
            mapping = diag.get("mapped_columns", {})
            evidence = list(dict.fromkeys(str(v) for v in mapping.values() if isinstance(v, str) and v in headers))
            warnings = list(diag.get("warnings", []))
            if matrix and skill in ("plot-pca", "plot-heatmap"):
                warnings.append("请确认表达值已做适当归一化；样本分组需要核对。")
            recommendations.append({"skill_id": skill, "label": zh, "label_en": en, "template_id": tpl["id"],
                                    "params": {"layout": layout} if layout else {}, "input_kind": kind,
                                    "reason": "已识别列：" + "、".join(evidence) if evidence else "已识别可用于绘图的数值矩阵。",
                                    "reason_en": "Matched columns: " + ", ".join(evidence) if evidence else "Recognized a numeric matrix suitable for this plot.",
                                    "warnings": warnings[:6], "checked_rows": diag.get("n_rows", len(records))})
        except Exception as exc:
            missing["reason"] = str(exc)[:600]
            missing["reason_en"] = "The table did not pass this plot's data checks. Check its column mapping and values."
            unavailable.append(missing)
    return {"name": Path(str(name).replace("\\", "/")).name[:180], "columns": headers, "checked_rows": len(rows), "sampled": sampled,
            "recommendations": recommendations, "unavailable": unavailable,
            "note": "按列名与前 500 行检查可用图形；生成时仍会校验完整数据。"}


_datasets = OrderedDict()
_lock = threading.RLock()


def register(text, name="data.tsv"):
    report = analyze(text, name)
    dataset_id = secrets.token_hex(24)
    with _lock:
        now = time.time()
        for key in list(_datasets):
            if now - _datasets[key]["created"] > 3600:
                del _datasets[key]
        while _datasets and (len(_datasets) >= 8 or sum(d["bytes"] for d in _datasets.values()) + len(text.encode()) > 32 * 1024 * 1024):
            _datasets.popitem(last=False)
        _datasets[dataset_id] = {"created": now, "text": text.lstrip("\ufeff"), "report": report, "bytes": len(text.encode())}
    return {**report, "dataset_id": dataset_id}


def dataset(dataset_id, skill=None):
    with _lock:
        item = _datasets.get(dataset_id)
        if not item or time.time() - item["created"] > 3600:
            _datasets.pop(dataset_id, None)
            raise ValueError("当前数据已过期，请重新选择表格。")
        report = {**item["report"], "dataset_id": dataset_id}
        if skill is None:
            return report
        rec = next((r for r in report["recommendations"] if r["skill_id"] == skill), None)
        if not rec:
            raise ValueError("当前表格未通过该图形的输入检查，请选择推荐图形。")
        return {"render": {"skill_id": skill, "template_id": rec["template_id"], "params": rec["params"],
                           "upload_text": item["text"], "input_name": report["name"]}}


def handle_request(handler):
    parsed = urlparse(handler.path)
    if parsed.path not in ("/api/recommendations", "/api/recommendation-data"):
        return False
    try:
        origin = handler.headers.get("Origin")
        if origin and origin not in ("http://" + handler.headers.get("Host", ""), "https://" + handler.headers.get("Host", "")):
            raise ValueError("请求来源与当前工作台不一致。")
        if handler.command == "POST" and parsed.path == "/api/recommendations":
            length = int(handler.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BYTES * 2 + 4096:
                raise ValueError("请求过大或没有包含表格。")
            body = json.loads(handler.rfile.read(length))
            result = register(body.get("text"), body.get("name", "data.tsv"))
        elif handler.command == "GET":
            query = parse_qs(parsed.query)
            key = query.get("dataset", [""])[0]
            skill = query.get("skill", [""])[0] if parsed.path == "/api/recommendation-data" else None
            result = dataset(key, skill)
        else:
            raise ValueError("不支持的请求方式。")
        code = 200
    except Exception as exc:
        code, result = 400, {"error": str(exc)}
    payload = json.dumps(result, ensure_ascii=False).encode()
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(payload)))
    handler.end_headers()
    handler.wfile.write(payload)
    return True


if __name__ == "__main__":
    try:
        request = json.load(sys.stdin)
        if "tables" in request:
            results = []
            for table in request["tables"][:6]:
                try:
                    results.append(analyze(table.get("text"), table.get("name", "data.tsv")))
                except Exception as exc:
                    results.append({"error": str(exc), "recommendations": []})
            print(json.dumps(results, ensure_ascii=False))
        else:
            print(json.dumps(analyze(request.get("text"), request.get("name", "data.tsv")), ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        sys.exit(1)
