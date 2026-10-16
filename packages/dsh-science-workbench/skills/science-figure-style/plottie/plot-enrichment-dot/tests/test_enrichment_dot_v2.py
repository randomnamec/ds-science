#!/usr/bin/env python3
"""End-to-end verification suite for ds-science plot-enrichment-dot v2.0.0."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "python"))
PYLIB = SKILL_DIR.parent.parent / "_pylib"
if PYLIB.exists():
    sys.path.insert(0, str(PYLIB))

import enrichment_dot_engine as ede
import shiny_studio as ss

RSCRIPT = os.environ.get("RSCRIPT", "/Users/aya/miniconda3/bin/Rscript")


def test_upstream_formats_python_and_r():
    """Verify all 7 upstream enrichment & dotplot formats map identically in Python and R, including fraction strings."""
    cases = {
        "clusterprofiler_enrichgo": (
            'ID\tDescription\tGeneRatio\tBgRatio\tpvalue\tp.adjust\tqvalue\tgeneID\tCount\n'
            'GO:0006955\timmune response\t15/120\t450/18000\t1e-12\t1e-9\t8e-10\tG1/G2\t15\n'
            'GO:0002376\timmune system process\t24/120\t600/18000\t1e-10\t1e-8\t9e-9\tG1/G3\t24\n',
            {"term": "Description", "x_val": "GeneRatio", "color_val": "p.adjust", "size_val": "Count"},
        ),
        "clusterprofiler_comparecluster": (
            'Cluster\tID\tDescription\tGeneRatio\tBgRatio\tpvalue\tp.adjust\tqvalue\tCount\n'
            'C1\tGO:0001\tmitotic cell cycle\t18/150\t300/18000\t1e-11\t1e-8\t1e-8\t18\n'
            'C2\tGO:0002\tDNA replication\t12/120\t210/18000\t1e-9\t1e-7\t1e-7\t12\n',
            {"term": "Description", "x_val": "GeneRatio", "color_val": "p.adjust", "size_val": "Count"},
        ),
        "gprofiler2_gost": (
            'source\tterm_id\tterm_name\tp_value\tterm_size\tquery_size\tintersection_size\trecall\n'
            'GO:BP\tGO:0006954\tinflammatory response\t1e-14\t420\t95\t28\t0.0667\n'
            'REAC\tREAC:R-HSA-168256\tImmune System\t1e-9\t1100\t95\t42\t0.0382\n',
            {"term": "term_name", "x_val": "recall", "color_val": "p_value", "size_val": "intersection_size"},
        ),
        "david_chart": (
            'Category\tTerm\tCount\t%\tPValue\tFold Enrichment\tBonferroni\tBenjamini\tFDR\n'
            'GOTERM_BP_DIRECT\tGO:0006915~apoptotic process\t19\t12.5\t1e-8\t4.2\t1e-5\t1e-6\t1e-6\n'
            'KEGG_PATHWAY\thsa04210:Apoptosis\t14\t9.2\t1e-6\t5.1\t1e-3\t1e-4\t1e-4\n',
            {"term": "Term", "x_val": "Fold Enrichment", "color_val": "FDR", "size_val": "Count"},
        ),
        "enrichr_table": (
            'Term\tOverlap\tP-value\tAdjusted P-value\tOdds Ratio\tCombined Score\n'
            'TNF-alpha Signaling via NF-kB\t14/200\t1e-11\t1e-8\t8.4\t192.5\n'
            'Interferon Gamma Response\t18/200\t1e-13\t1e-10\t11.2\t285.1\n',
            {"term": "Term", "x_val": "Odds Ratio", "color_val": "Adjusted P-value", "size_val": "Overlap"},
        ),
        "fgsea_table": (
            'pathway\tpval\tpadj\tlog2err\tES\tNES\tsize\n'
            'HALLMARK_MYC_TARGETS_V1\t1e-15\t1e-12\t0.85\t0.72\t2.65\t195\n'
            'HALLMARK_OXIDATIVE_PHOSPHORYLATION\t1e-10\t1e-8\t0.65\t-0.61\t-2.18\t182\n',
            {"term": "pathway", "x_val": "NES", "color_val": "padj", "size_val": "size"},
        ),
        "seurat_dotplot": (
            'features.plot\tid\tavg.exp\tpct.exp\tavg.exp.scaled\n'
            'CD3D\tT_cell\t4.5\t88.2\t1.95\n'
            'MS4A1\tB_cell\t5.1\t92.0\t2.15\n',
            {"term": "features.plot", "x_val": "id", "color_val": "avg.exp.scaled", "size_val": "pct.exp"},
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        for name, (content, expected) in cases.items():
            fpath = Path(tmp) / f"{name}.tsv"
            fpath.write_text(content, encoding="utf-8")

            records, diag = ede.load_and_validate_data(fpath)
            assert len(records) >= 2, f"{name}: expected >=2 rows"
            for k, exp_col in expected.items():
                assert diag["mapped_columns"][k] == exp_col, (
                    f"{name} Python mapped {k}={diag['mapped_columns'][k]!r} != {exp_col!r}"
                )
            if name == "clusterprofiler_enrichgo":
                assert abs(records[0]["x_num"] - 15.0 / 120.0) < 1e-6, "Fraction string 15/120 must parse to 0.125"
            if name == "enrichr_table":
                assert abs(records[0]["x_num"] - 8.4) < 1e-6, "Odds Ratio x_num must parse to 8.4"
                assert abs(records[0]["size_val"] - 14.0) < 1e-6, "Overlap 14/200 size_val must extract numerator 14"

            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "enrichment_dot_engine.R"))}); '
                f'res <- load_enrichment_dot_data({json.dumps(str(fpath))}); '
                f'cat(jsonlite::toJSON(res$diag$mapped_columns, auto_unbox=TRUE))'
            )
            out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
            r_map = json.loads(out)
            for k, exp_col in expected.items():
                assert r_map[k] == exp_col, f"{name} R mapped {k}={r_map[k]!r} != {exp_col!r}"

    print("[PASS] All 7 upstream enrichment & dot-plot formats mapped accurately in Python and R")


def test_unmappable_table_raises_datacontract_error():
    """Verify unmappable tables raise DataContractError in both Python and R instead of guessing."""
    bad_csv = "sample_a,sample_b,sample_c\nfoo,10.2,14.5\nbar,3.1,4.0\n"
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bad.csv"
        fpath.write_text(bad_csv, encoding="utf-8")

        raised = False
        try:
            ede.load_and_validate_data(fpath)
        except ede.DataContractError as exc:
            raised = True
            assert "sample_a" in str(exc) and "term" in str(exc)
        assert raised, "Python loader should raise DataContractError on unmappable columns"

        r_code = (
            f'source({json.dumps(str(SKILL_DIR / "R" / "enrichment_dot_engine.R"))}); '
            f'load_enrichment_dot_data({json.dumps(str(fpath))})'
        )
        proc = subprocess.run([RSCRIPT, "-e", r_code], capture_output=True, text=True)
        assert proc.returncode != 0 and "DataContractError" in proc.stderr, (
            f"R loader should fail with clear DataContractError, got rc={proc.returncode}, stderr={proc.stderr}"
        )
    print("[PASS] Unmappable tables raise explicit DataContractError in Python and R")


def test_design_guardrails():
    """Verify gene_list_size < 5 caution, raw pvalue caution, and 1v1 block in both Python and R."""
    g_small = ede.design_guardrail({"gene_list_size": 3})
    assert g_small["level"] == "caution" and any("< 5" in m for m in g_small["messages"])

    g_raw = ede.design_guardrail({}, color_kind="p_raw")
    assert g_raw["level"] == "caution" and any("raw pvalue" in m for m in g_raw["messages"])

    g_1v1 = ede.design_guardrail({"n_group1": 1, "n_group2": 1})
    assert g_1v1["level"] == "block" and any("1 vs 1" in m for m in g_1v1["messages"])

    r_code = (
        f'source({json.dumps(str(SKILL_DIR / "R" / "enrichment_dot_engine.R"))}); '
        f'g1 <- design_guardrail(list(gene_list_size = 3)); '
        f'g2 <- design_guardrail(list(), color_kind = "p_raw"); '
        f'g3 <- design_guardrail(list(n_group1 = 1, n_group2 = 1)); '
        f'cat(jsonlite::toJSON(list(l1=g1$level, l2=g2$level, l3=g3$level), auto_unbox=TRUE))'
    )
    out = json.loads(subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip())
    assert out == {"l1": "caution", "l2": "caution", "l3": "block"}
    print("[PASS] Enrichment & experimental design guardrails (gene_list_size < 5, raw pvalue, 1v1 block) verified in Python & R")


def test_single_group_fallback_and_dynamic_counts():
    """Verify a single-group enrichGO table passed to a matrix template gracefully falls back to continuous_x."""
    tsv = (
        "Description\tGeneRatio\tp.adjust\tCount\n"
        "mitotic nuclear division\t18/120\t1e-10\t18\n"
        "chromosome segregation\t15/120\t1e-8\t15\n"
        "DNA replication\t12/120\t1e-6\t12\n"
        "spindle organization\t9/120\t1e-4\t9\n"
        "cell cycle checkpoint\t6/120\t0.02\t6\n"
        "ribosome biogenesis\t3/120\t0.25\t3\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "single_enrichgo.tsv"
        fpath.write_text(tsv, encoding="utf-8")
        records, _ = ede.load_and_validate_data(fpath)

        png_bytes, meta = ede.render(records, "enrichment_dot_61257", fmt="png", dpi=120, demo=False)
        assert len(png_bytes) > 5000
        assert meta["layout"] == "continuous_x"
        assert meta["counts"]["n_terms"] == 6 and meta["counts"]["n_sig"] == 5
        assert any("continuous_x" in w for w in meta["warnings"])

    print("[PASS] Single-group enrichGO table gracefully falls back to continuous_x with dynamic counts")


def test_standalone_exported_scripts_execute():
    """Verify exported standalone .py and .R scripts execute in an isolated temp folder."""
    tsv = (
        "Cluster\tDescription\tGeneRatio\tp.adjust\tCount\n"
        "C1\tCytokinin signaling\t12/100\t0.002\t12\n"
        "C1\tEmbryo sac development\t10/100\t0.008\t10\n"
        "C2\tStem cell maintenance\t14/110\t0.001\t14\n"
        "C2\tCell wall biogenesis\t8/110\t0.025\t8\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "custom_comparecluster.tsv"
        data_file.write_text(tsv, encoding="utf-8")

        py_code = ede.generate_python_script(
            "enrichment_dot_61257", {"title": "Custom GO Cohort"}, str(data_file),
            design={"gene_list_size": 100}
        )
        py_script = tmp_path / "run_edot.py"
        py_script.write_text(py_code, encoding="utf-8")
        env = dict(os.environ)
        if PYLIB.exists():
            env["PYTHONPATH"] = str(PYLIB) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        subprocess.run([sys.executable, str(py_script)], cwd=tmp_path, env=env, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"enrichment_dot_enrichment_dot_61257.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing Python output {out_f}"
            out_f.unlink()

        r_code = ede.generate_r_script(
            "enrichment_dot_61257", {"title": "Custom GO Cohort"}, str(data_file),
            design={"gene_list_size": 100}
        )
        r_script = tmp_path / "run_edot.R"
        r_script.write_text(r_code, encoding="utf-8")
        subprocess.run([RSCRIPT, str(r_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"enrichment_dot_enrichment_dot_61257.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing R output {out_f}"
    print("[PASS] Standalone exported .py and .R scripts execute and produce PDF/PNG/SVG")


def test_shiny_studio_http_api():
    """Verify shiny_studio.py HTTP endpoints for Python & R engines, original images, guardrails, and exports."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    srv = ss.ThreadingHTTPServer(("127.0.0.1", port), ss.H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"

    try:
        with urllib.request.urlopen(f"{base}/api/templates") as resp:
            tpl_data = json.loads(resp.read().decode("utf-8"))
            assert len(tpl_data["templates"]) == 10
            assert tpl_data["r_available"] is True

        # Verify /api/original works for all 10 templates (including #52553 in volcano/)
        for tpl in tpl_data["templates"]:
            with urllib.request.urlopen(f"{base}/api/original?tpl={tpl['id']}") as resp:
                img = resp.read()
                assert len(img) > 1000, f"Original image missing for {tpl['id']}"

        # Render with both Python and R engines
        for eng in ("python", "r"):
            req = urllib.request.Request(
                f"{base}/api/render",
                data=json.dumps({
                    "tpl": "enrichment_dot_61257",
                    "engine": eng,
                    "params": {},
                    "design": {"gene_list_size": 3},
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                assert res.get("png") and len(res["png"]) > 1000
                assert res["guardrail"] == "caution"

        # Export PDF, py, and R
        for kind in ("pdf", "py", "R"):
            req = urllib.request.Request(
                f"{base}/api/export",
                data=json.dumps({"tpl": "enrichment_dot_103241", "engine": "python", "kind": kind}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                blob = resp.read()
                assert len(blob) > 500
    finally:
        srv.shutdown()
        srv.server_close()
    print("[PASS] shiny_studio.py HTTP endpoints (templates, originals, Python/R render, guardrails, exports) verified")


if __name__ == "__main__":
    test_upstream_formats_python_and_r()
    test_unmappable_table_raises_datacontract_error()
    test_design_guardrails()
    test_single_group_fallback_and_dynamic_counts()
    test_standalone_exported_scripts_execute()
    test_shiny_studio_http_api()
    print("\nALL 6 TEST SUITES PASSED.")
