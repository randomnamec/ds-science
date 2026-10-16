#!/usr/bin/env python3
"""End-to-end verification suite for ds-science plot-volcano v2.0.0."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "python"))

import volcano_engine as ve
import shiny_studio as ss

RSCRIPT = os.environ.get("RSCRIPT", "/Users/aya/miniconda3/bin/Rscript")


def test_upstream_formats_python_and_r():
    """Verify all 8 upstream table formats map identically in Python and R."""
    cases = {
        "deseq2_write_csv": (
            '"","baseMean","log2FoldChange","lfcSE","stat","pvalue","padj"\n'
            '"ENSG01",120.5,2.4,0.3,8.0,1e-12,1e-10\n'
            '"ENSG02",85.1,-1.8,0.4,-4.5,1e-6,1e-4\n'
            '"ENSG03",40.0,0.2,0.2,1.0,0.31,0.55\n',
            {"feature_id": "", "x_val": "log2FoldChange", "y_val": "padj"},
        ),
        "nfcore_differentialabundance": (
            "gene_id\tgene_symbol\tlogFC\tAveExpr\tt\tP.Value\tadj.P.Val\n"
            "G1\tTP53\t1.9\t6.2\t5.1\t1e-6\t1e-4\n"
            "G2\tMYC\t-2.1\t7.0\t-6.0\t1e-8\t1e-6\n",
            {"feature_id": "gene_symbol", "x_val": "logFC", "y_val": "adj.P.Val"},
        ),
        "edger_toptags": (
            "genes\tlogFC\tlogCPM\tF\tPValue\tFDR\n"
            "Il1b\t3.1\t5.4\t45.2\t1e-9\t1e-7\n"
            "Tnf\t-1.5\t4.2\t18.1\t1e-4\t1e-3\n",
            {"feature_id": "genes", "x_val": "logFC", "y_val": "FDR"},
        ),
        "limma_toptable": (
            "ID\tlogFC\tAveExpr\tt\tP.Value\tadj.P.Val\tB\n"
            "PROBE1\t2.0\t8.1\t6.3\t1e-7\t1e-5\t4.5\n"
            "PROBE2\t-0.3\t5.0\t-0.9\t0.38\t0.62\t-3.1\n",
            {"feature_id": "ID", "x_val": "logFC", "y_val": "adj.P.Val"},
        ),
        "seurat_findmarkers": (
            ",p_val,avg_log2FC,pct.1,pct.2,p_val_adj\n"
            "CD3D,1e-40,2.8,0.85,0.12,1e-36\n"
            "MS4A1,1e-25,-2.2,0.08,0.79,1e-21\n",
            {"feature_id": "", "x_val": "avg_log2FC", "y_val": "p_val_adj"},
        ),
        "tobias_bindetect": (
            "motif_id\tname\tchange\tpvalue\n"
            "MA0102.4\tCEBPA\t-0.42\t1e-120\n"
            "MA0002.2\tRUNX1\t0.31\t1e-95\n",
            {"feature_id": "name", "x_val": "change", "y_val": "pvalue"},
        ),
        "perseus_proteomics": (
            "Protein.Names\tGene.Names\tlog2_ratio\tq_value\tcomplex_annotation\n"
            "P1\tATP5F1A\t-2.4\t1e-6\tATP synthase\n"
            "P2\tMICOS10\t-1.8\t1e-4\tMICOS complex\n",
            {"feature_id": "Gene.Names", "x_val": "log2_ratio", "y_val": "q_value"},
        ),
        "clinical_cox": (
            "biomarker\tlog10_HR\tlogrank_p\tcox_p_lt_0.05\tsig_group\n"
            "IL6\t0.35\t0.001\tTRUE\tCox+logR\n"
            "ALB\t-0.12\t0.25\tFALSE\tNA\n",
            {"feature_id": "biomarker", "x_val": "log10_HR", "y_val": "logrank_p"},
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        for name, (content, expected) in cases.items():
            ext = ".csv" if "," in content.splitlines()[0] else ".tsv"
            fpath = Path(tmp) / f"{name}{ext}"
            fpath.write_text(content, encoding="utf-8")

            records, diag = ve.load_and_validate_data(fpath)
            assert len(records) >= 2, f"{name}: expected >=2 rows"
            for k, exp_col in expected.items():
                assert diag["mapped_columns"][k] == exp_col, (
                    f"{name} Python mapped {k}={diag['mapped_columns'][k]!r} != {exp_col!r}"
                )

            # Check R loader mapping on the same file
            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "volcano_engine.R"))}); '
                f'res <- load_volcano_data({json.dumps(str(fpath))}); '
                f'cat(jsonlite::toJSON(res$diag$mapped_columns, auto_unbox=TRUE))'
            )
            out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
            r_map = json.loads(out)
            for k, exp_col in expected.items():
                assert r_map[k] == exp_col, f"{name} R mapped {k}={r_map[k]!r} != {exp_col!r}"

    print("[PASS] 8 upstream formats mapped accurately in Python and R")


def test_unmappable_table_raises_datacontract_error():
    """Verify unmappable tables raise DataContractError in both Python and R instead of guessing."""
    bad_csv = "sample_a,sample_b,sample_c\ngene1,10.2,14.5\ngene2,3.1,4.0\n"
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bad.csv"
        fpath.write_text(bad_csv, encoding="utf-8")

        raised = False
        try:
            ve.load_and_validate_data(fpath)
        except ve.DataContractError as exc:
            raised = True
            assert "sample_a" in str(exc) and "效应量" in str(exc)
        assert raised, "Python loader should raise DataContractError on unmappable columns"

        r_code = (
            f'source({json.dumps(str(SKILL_DIR / "R" / "volcano_engine.R"))}); '
            f'load_volcano_data({json.dumps(str(fpath))})'
        )
        proc = subprocess.run([RSCRIPT, "-e", r_code], capture_output=True, text=True)
        assert proc.returncode != 0 and "找不到效应量" in proc.stderr, (
            f"R loader should fail with clear error, got rc={proc.returncode}, stderr={proc.stderr}"
        )
    print("[PASS] Unmappable tables raise explicit DataContractError in Python and R")


def test_design_guardrails():
    """Verify 1v1 blocks and 2v2 cautions in both Python and R."""
    g_1v1 = ve.design_guardrail({"n_group1": 1, "n_group2": 1})
    assert g_1v1["level"] == "block" and any("1 vs 1" in m for m in g_1v1["messages"])

    g_2v2 = ve.design_guardrail({"n_group1": 2, "n_group2": 2})
    assert g_2v2["level"] == "caution" and any("2 vs 2" in m for m in g_2v2["messages"])

    g_ok = ve.design_guardrail({"n_group1": 3, "n_group2": 3, "paired": True})
    assert g_ok["level"] == "ok" and any("配对" in m for m in g_ok["messages"])
    print("[PASS] Experimental design guardrails (1v1 block, 2v2 caution, paired design check)")


def test_dynamic_counts_and_graceful_fallback():
    """Verify custom datasets produce dynamic counts (no hardcoded paper counts) and graceful layout fallback."""
    csv_text = "gene,log2FoldChange,padj\n"
    for i in range(10):
        csv_text += f"UP_{i},{2.0 + i*0.1},1e-6\n"
    for i in range(6):
        csv_text += f"DN_{i},{-2.0 - i*0.1},1e-5\n"
    for i in range(14):
        csv_text += f"NS_{i},0.1,0.8\n"

    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "custom_deseq2.csv"
        fpath.write_text(csv_text, encoding="utf-8")
        records, _ = ve.load_and_validate_data(fpath)

        for tid in ("volcano_667", "volcano_128", "volcano_65487", "volcano_821"):
            png_bytes, meta = ve.render(records, tid, fmt="png", dpi=120, demo=False)
            assert len(png_bytes) > 5000
            assert meta["counts"] == {"n_up": 10, "n_down": 6, "n_ns": 14, "n_total": 30, "n_sig": 16}, (
                f"{tid} counts mismatch: {meta['counts']}"
            )

        # Multi-contrast template volcano_37292 on single-contrast table should fallback gracefully with warning
        png_bytes, meta = ve.render(records, "volcano_37292", fmt="png", dpi=120, demo=False)
        assert len(png_bytes) > 5000
        assert any("contrast" in w for w in meta["warnings"]), (
            f"Expected missing contrast warning for volcano_37292, got {meta['warnings']}"
        )
    print("[PASS] Dynamic counts and graceful single-panel fallback verified")


def test_standalone_exported_scripts_execute():
    """Verify exported standalone .py and .R scripts execute in an isolated temp folder."""
    csv_text = (
        "gene_symbol,log2FoldChange,padj\n"
        "IFNG,3.2,1e-12\n"
        "CXCL10,2.5,1e-9\n"
        "IL10,-2.1,1e-7\n"
        "GAPDH,0.05,0.92\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "user_degs.csv"
        data_file.write_text(csv_text, encoding="utf-8")

        py_code = ve.generate_python_script(
            "volcano_667", {"title": "Custom Test Cohort", "x_cutoff": 1.0, "p_cutoff": 0.01},
            str(data_file), design={"n_group1": 3, "n_group2": 3}
        )
        py_script = tmp_path / "run_volcano.py"
        py_script.write_text(py_code, encoding="utf-8")
        subprocess.run([sys.executable, str(py_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"volcano_volcano_667.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing Python output {out_f}"
            out_f.unlink()

        r_code = ve.generate_r_script(
            "volcano_667", {"title": "Custom Test Cohort", "x_cutoff": 1.0, "p_cutoff": 0.01},
            str(data_file), design={"n_group1": 3, "n_group2": 3}
        )
        r_script = tmp_path / "run_volcano.R"
        r_script.write_text(r_code, encoding="utf-8")
        subprocess.run([RSCRIPT, str(r_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"volcano_volcano_667.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing R output {out_f}"
    print("[PASS] Standalone exported .py and .R scripts execute and produce PDF/PNG/SVG")


def test_shiny_studio_http_api():
    """Verify shiny_studio.py HTTP endpoints for Python & R engines, guardrails, and exports."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    srv = ss.ThreadingHTTPServer(("127.0.0.1", port), ss.H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"

    try:
        # 1. GET /api/templates
        with urllib.request.urlopen(f"{base}/api/templates") as resp:
            tpl_data = json.loads(resp.read().decode("utf-8"))
            assert len(tpl_data["templates"]) == 12
            assert tpl_data["r_available"] is True

        # 2. POST /api/render with Python engine and R engine
        for eng in ("python", "r"):
            req = urllib.request.Request(
                f"{base}/api/render",
                data=json.dumps({
                    "tpl": "volcano_91558",
                    "engine": eng,
                    "params": {},
                    "design": {"n_group1": 1, "n_group2": 1},
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                assert res.get("png") and len(res["png"]) > 1000
                assert res["guardrail"] == "block"
                assert f"引擎={eng}" in res["diag"]

        # 3. POST /api/render with invalid CSV returns explicit error message
        req_bad = urllib.request.Request(
            f"{base}/api/render",
            data=json.dumps({
                "tpl": "volcano_667",
                "upload": "foo,bar\n1,2\n",
                "upload_name": "bad.csv",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_bad) as resp:
            bad_res = json.loads(resp.read().decode("utf-8"))
            assert "error" in bad_res and "找不到效应量" in bad_res["error"]

        # 4. POST /api/export for R, py, svg
        for fmt in ("R", "py", "svg"):
            req_exp = urllib.request.Request(
                f"{base}/api/export",
                data=json.dumps({"tpl": "volcano_65487", "kind": fmt, "params": {}}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_exp) as resp:
                body = resp.read()
                assert len(body) > 500
    finally:
        srv.shutdown()
        srv.server_close()
    print("[PASS] shiny_studio.py HTTP API verified (Python & R render, guardrails, error surface, exports)")


if __name__ == "__main__":
    test_upstream_formats_python_and_r()
    test_unmappable_table_raises_datacontract_error()
    test_design_guardrails()
    test_dynamic_counts_and_graceful_fallback()
    test_standalone_exported_scripts_execute()
    test_shiny_studio_http_api()
    print("\nALL VOLCANO V2 TESTS PASSED!")
