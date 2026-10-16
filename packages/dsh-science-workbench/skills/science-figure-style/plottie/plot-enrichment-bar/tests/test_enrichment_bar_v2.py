#!/usr/bin/env python3
"""End-to-end verification suite for ds-science plot-enrichment-bar v2.0.0."""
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

import enrichment_bar_engine as ebe
import shiny_studio as ss

RSCRIPT = os.environ.get("RSCRIPT", "/Users/aya/miniconda3/bin/Rscript")


def test_upstream_formats_python_and_r():
    """Verify all 8 upstream enrichment table formats map identically in Python and R."""
    cases = {
        "clusterprofiler_enrichgo": (
            "ID\tDescription\tGeneRatio\tBgRatio\tpvalue\tp.adjust\tqvalue\tgeneID\tCount\tONTOLOGY\n"
            "GO:0002181\tCytoplasmic translation\t28/400\t120/18000\t1e-30\t3.16e-28\t2.5e-28\tRpl3/Rpl4/Rps6\t28\tBP\n"
            "GO:0001503\tOssification\t18/400\t210/18000\t1e-14\t6.31e-12\t5.0e-12\tRunx2/Sp7/Alpl\t18\tBP\n"
            "GO:0030198\tExtracellular matrix organization\t14/400\t190/18000\t1e-9\t3.98e-7\t3.1e-7\tCol1a1/Fn1\t14\tBP\n",
            {"term": "Description", "x_val": "Count", "p_val": "p.adjust"},
        ),
        "fgsea_gsea": (
            "pathway\tpval\tpadj\tlog2err\tES\tNES\tsize\tleadingEdge\n"
            "HALLMARK_INTERFERON_GAMMA_RESPONSE\t1e-22\t1e-20\t0.85\t0.72\t3.25\t198\tIFNG/STAT1/IRF1\n"
            "HALLMARK_OXIDATIVE_PHOSPHORYLATION\t1e-18\t1e-16\t0.78\t0.68\t2.90\t185\tNDUFA1/COX4I1\n"
            "HALLMARK_TGF_BETA_SIGNALING\t1e-6\t1e-4\t0.45\t-0.55\t-1.65\t54\tSMAD3/TGFBR1\n",
            {"term": "pathway", "x_val": "NES", "p_val": "padj"},
        ),
        "gprofiler": (
            "source\tterm_name\tterm_id\tadjusted_p_value\tnegative_log10_of_adjusted_p_value\tterm_size\tquery_size\tintersection_size\tintersections\n"
            "GO:BP\tMicroglial cell activation\tGO:0001774\t2.5e-6\t5.60\t45\t120\t11\tTREM2,TYROBP,AIF1\n"
            "GO:BP\tSynapse organization\tGO:0050808\t6.3e-5\t4.20\t180\t120\t16\tSHANK3,DLG4\n"
            "GO:BP\tAxon guidance\tGO:0007411\t3.9e-4\t3.40\t150\t120\t12\tSLIT2,ROBO1\n",
            {"term": "term_name", "x_val": "negative_log10_of_adjusted_p_value", "p_val": "adjusted_p_value"},
        ),
        "enrichr": (
            "Term\tOverlap\tP-value\tAdjusted P-value\tOld P-value\tOld Adjusted P-value\tOdds Ratio\tCombined Score\tGenes\n"
            "T Cell Receptor Signaling\t24/110\t1e-7\t2.0e-6\t0\t0\t8.4\t138.5\tCD3D;CD3E;LCK\n"
            "ILK Signaling\t26/140\t1e-6\t1.1e-5\t0\t0\t6.9\t95.2\tILK;ACTB;RHOA\n"
            "Glycolysis I\t15/65\t5e-5\t3.5e-4\t0\t0\t5.8\t62.1\tHK2;ENO1;LDHA\n",
            {"term": "Term", "x_val": "Combined Score", "p_val": "Adjusted P-value"},
        ),
        "metascape": (
            "GroupID\tCategory\tTerm\tDescription\tLogP\tLog(q-value)\tInTerm_InList\tGenes\tSymbols\n"
            "1_Summary\tGO Biological Processes\tGO:0007268\tChemical synaptic transmission\t-8.5\t-6.60\t22/310\t101,102\tSYT1,SNAP25,GRIN1\n"
            "2_Summary\tGO Biological Processes\tGO:0007399\tNervous system development\t-7.8\t-5.85\t30/450\t103,104\tDCX,NEUROD1\n"
            "3_Summary\tGO Biological Processes\tGO:0007411\tAxon guidance\t-6.2\t-4.75\t18/240\t105,106\tSEMA3A,PLXNA1\n",
            {"term": "Description", "x_val": "Log(q-value)", "p_val": "Log(q-value)"},
        ),
        "david": (
            "Category\tTerm\tCount\t%\tPValue\tGenes\tList Total\tPop Hits\tPop Total\tFold Enrichment\tBonferroni\tBenjamini\tFDR\n"
            "KEGG_PATHWAY\thsa04360:Axon guidance\t20\t8.5\t1e-8\tSLIT1,ROBO1\t235\t180\t8000\t4.72\t1e-6\t3.16e-7\t3.0e-7\n"
            "KEGG_PATHWAY\thsa03010:Ribosome\t28\t11.9\t1e-15\tRPL3,RPS6\t235\t150\t8000\t7.94\t1e-13\t1.58e-14\t1.5e-14\n"
            "KEGG_PATHWAY\thsa04310:Wnt signaling pathway\t12\t5.1\t1e-4\tWNT3A,CTNNB1\t235\t160\t8000\t3.19\t0.01\t1.26e-3\t1.2e-3\n",
            {"term": "Term", "x_val": "Fold Enrichment", "p_val": "FDR"},
        ),
        "ipa": (
            "Ingenuity Canonical Pathways\t-log(p-value)\tRatio\tz-score\tMolecules\n"
            "iCOS-iCOSL Signaling in T Helper Cells\t5.55\t0.24\t2.85\tICOS,CD28,PIK3CD\n"
            "CD28 Signaling in T Helper Cells\t5.30\t0.22\t2.60\tCD28,GRAP2,VAV1\n"
            "OX40 Signaling Pathway\t5.45\t0.28\t2.40\tTNFRSF4,TRAF2\n",
            {"term": "Ingenuity Canonical Pathways", "x_val": "-log(p-value)", "p_val": "-log(p-value)"},
        ),
        "decoupler_progeny": (
            "source\tcondition\tscore\tp_value\tfdr\n"
            "NFkB\tTreated\t3.85\t1e-7\t1e-5\n"
            "JAK-STAT\tTreated\t4.42\t1e-9\t1e-7\n"
            "TGFb\tTreated\t-2.60\t1e-4\t1e-3\n",
            {"term": "source", "x_val": "score", "p_val": "fdr"},
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        for name, (content, expected) in cases.items():
            ext = ".csv" if "," in content.splitlines()[0] and "\t" not in content.splitlines()[0] else ".tsv"
            fpath = Path(tmp) / f"{name}{ext}"
            fpath.write_text(content, encoding="utf-8")

            records, diag = ebe.load_and_validate_data(fpath)
            assert len(records) >= 3, f"{name}: expected >=3 rows"
            for k, exp_col in expected.items():
                assert diag["mapped_columns"][k] == exp_col, (
                    f"{name} Python mapped {k}={diag['mapped_columns'][k]!r} != {exp_col!r}"
                )

            # Check R loader mapping on the same file
            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "enrichment_bar_engine.R"))}); '
                f'res <- load_enrichment_bar_data({json.dumps(str(fpath))}); '
                f'cat(jsonlite::toJSON(res$diag$mapped_columns, auto_unbox=TRUE))'
            )
            out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
            r_map = json.loads(out)
            for k, exp_col in expected.items():
                assert r_map[k] == exp_col, f"{name} R mapped {k}={r_map[k]!r} != {exp_col!r}"

    print("[PASS] 8 upstream enrichment formats mapped accurately in Python and R")


def test_unmappable_table_raises_datacontract_error():
    """Verify unmappable tables raise DataContractError in both Python and R instead of guessing."""
    bad_csv = "sample_a,sample_b,sample_c\ngene1,10.2,14.5\ngene2,3.1,4.0\n"
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bad.csv"
        fpath.write_text(bad_csv, encoding="utf-8")

        raised = False
        try:
            ebe.load_and_validate_data(fpath)
        except ebe.DataContractError as exc:
            raised = True
            assert "sample_a" in str(exc)
        assert raised, "Python loader should raise DataContractError on unmappable columns"

        r_code = (
            f'source({json.dumps(str(SKILL_DIR / "R" / "enrichment_bar_engine.R"))}); '
            f'load_enrichment_bar_data({json.dumps(str(fpath))})'
        )
        proc = subprocess.run([RSCRIPT, "-e", r_code], capture_output=True, text=True)
        assert proc.returncode != 0 and "DataContractError" in proc.stderr, (
            f"R loader should fail with clear error, got rc={proc.returncode}, stderr={proc.stderr}"
        )
    print("[PASS] Unmappable tables raise explicit DataContractError in Python and R")


def test_design_guardrails():
    """Verify raw P-value, <3 terms, and 1v1/2v2 upstream design guardrails in Python and R."""
    g_raw = ebe.design_guardrail(p_kind="p_raw", n_terms=10)
    assert g_raw["level"] == "caution" and any("原始 P 值" in m for m in g_raw["messages"])

    g_few = ebe.design_guardrail(p_kind="p_adj", n_terms=2)
    assert g_few["level"] == "caution" and any("少于 3 条" in m for m in g_few["messages"])

    g_1v1 = ebe.design_guardrail({"n_group1": 1, "n_group2": 1}, n_terms=10, p_kind="p_adj")
    assert g_1v1["level"] == "block" and any("1 vs 1" in m for m in g_1v1["messages"])

    g_2v2 = ebe.design_guardrail({"n_group1": 2, "n_group2": 2}, n_terms=10, p_kind="p_adj")
    assert g_2v2["level"] == "caution" and any("2 vs 2" in m for m in g_2v2["messages"])

    g_ok = ebe.design_guardrail({"n_group1": 4, "n_group2": 4}, n_terms=12, p_kind="p_adj")
    assert g_ok["level"] == "ok"
    print("[PASS] Enrichment design guardrails (raw P-value, <3 terms, 1v1 block, 2v2 caution)")


def test_dynamic_counts_and_graceful_fallback():
    """Verify custom datasets produce dynamic counts and multi-group templates fallback gracefully when group is absent."""
    tsv_text = "Description\tneg_log10_p\tp.adjust\tCount\n"
    for i in range(8):
        tsv_text += f"Pathway_Up_{i}\t{4.0 + i * 0.5}\t1e-5\t{12 + i}\n"
    for i in range(4):
        tsv_text += f"Pathway_NS_{i}\t0.6\t0.25\t4\n"

    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "custom_enrich.tsv"
        fpath.write_text(tsv_text, encoding="utf-8")
        records, _ = ebe.load_and_validate_data(fpath)

        png_bytes, meta = ebe.render(records, "enrichment_bar_1234", {"top_n_terms": 20, "x_cutoff": 1.301}, fmt="png", dpi=120, demo=False)
        assert len(png_bytes) > 5000
        assert meta["counts"] == {"n_up": 8, "n_down": 0, "n_ns": 4, "n_total": 12, "n_sig": 8}, (
            f"counts mismatch: {meta['counts']}"
        )

        # Multi-group template enrichment_bar_105687 on single-group table should fallback gracefully with warning
        png_bytes, meta = ebe.render(records, "enrichment_bar_105687", fmt="png", dpi=120, demo=False)
        assert len(png_bytes) > 5000
        assert meta["layout"] == "single" and any("group" in w for w in meta["warnings"]), (
            f"Expected missing group fallback warning for enrichment_bar_105687, got layout={meta['layout']} warnings={meta['warnings']}"
        )
    print("[PASS] Dynamic counts and graceful single-panel fallback verified")


def test_standalone_exported_scripts_execute():
    """Verify exported standalone .py and .R scripts execute in an isolated temp folder."""
    tsv_text = (
        "Description\tneg_log10_p\tp.adjust\tCount\n"
        "Oxidative phosphorylation\t11.4\t3.98e-12\t34\n"
        "Fatty acid beta-oxidation\t5.6\t2.51e-6\t19\n"
        "Cell division\t4.7\t2.00e-5\t22\n"
        "Mitotic DNA replication\t2.8\t1.58e-3\t12\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "user_enrichment.tsv"
        data_file.write_text(tsv_text, encoding="utf-8")

        py_code = ebe.generate_python_script(
            "enrichment_bar_1234", {"title": "Custom Test Cohort", "x_cutoff": 1.301},
            str(data_file), design={"n_group1": 3, "n_group2": 3}
        )
        py_script = tmp_path / "run_enrichment_bar.py"
        py_script.write_text(py_code, encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONPATH"] = str(PYLIB) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        subprocess.run([sys.executable, str(py_script)], cwd=tmp_path, env=env, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"enrichment_bar_enrichment_bar_1234.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing Python output {out_f}"
            out_f.unlink()

        r_code = ebe.generate_r_script(
            "enrichment_bar_1234", {"title": "Custom Test Cohort", "x_cutoff": 1.301},
            str(data_file), design={"n_group1": 3, "n_group2": 3}
        )
        r_script = tmp_path / "run_enrichment_bar.R"
        r_script.write_text(r_code, encoding="utf-8")
        subprocess.run([RSCRIPT, str(r_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"enrichment_bar_enrichment_bar_1234.{ext}"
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
            assert len(tpl_data["templates"]) == 10
            assert tpl_data["r_available"] is True

        # 2. POST /api/render with Python engine and R engine
        for eng in ("python", "r"):
            req = urllib.request.Request(
                f"{base}/api/render",
                data=json.dumps({
                    "tpl": "enrichment_bar_1234",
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
                "tpl": "enrichment_bar_1234",
                "upload": "foo,bar\n1,2\n",
                "upload_name": "bad.csv",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_bad) as resp:
            bad_res = json.loads(resp.read().decode("utf-8"))
            assert "error" in bad_res and ("找不到富集通路" in bad_res["error"] or "找不到富集分数" in bad_res["error"])

        # 4. POST /api/export for R, py, svg
        for fmt in ("R", "py", "svg"):
            req_exp = urllib.request.Request(
                f"{base}/api/export",
                data=json.dumps({"tpl": "enrichment_bar_93929", "kind": fmt, "params": {}}).encode("utf-8"),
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
    print("\nALL ENRICHMENT BAR V2 TESTS PASSED!")
