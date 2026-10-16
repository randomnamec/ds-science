#!/usr/bin/env python3
"""End-to-end verification suite for ds-science plot-gsea v2.0.0."""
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

import gsea_engine as ge  # noqa: E402
import shiny_studio as ss  # noqa: E402

RSCRIPT = os.environ.get("RSCRIPT", "/Users/aya/miniconda3/bin/Rscript")


def test_upstream_formats_python_and_r():
    """Verify Format A (running curve) & Format B (fgsea, clusterProfiler, gseapy, Broad GSEA, msigdbr) map identically in Python and R."""
    cases = {
        "fgsea_table": (
            "pathway\tpval\tpadj\tlog2err\tES\tNES\tsize\tleadingEdge\n"
            "HALLMARK_MYC_TARGETS_V1\t1e-6\t1e-4\t0.45\t0.68\t2.45\t195\tMYC/NPM1/NCL\n"
            "HALLMARK_HYPOXIA\t2e-4\t0.008\t0.32\t-0.54\t-1.92\t188\tVEGFA/LDHA/ENO1\n",
            "summary",
            {"pathway": "pathway", "nes": "NES", "fdr": "padj"},
        ),
        "clusterprofiler_gsea": (
            "ID\tDescription\tsetSize\tenrichmentScore\tNES\tpvalue\tp.adjust\tqvalue\trank\tcore_enrichment\n"
            "GO:0006325\tchromatin organization\t142\t-0.61\t-2.18\t1e-7\t1e-5\t8e-6\t1840\tEZH2/SUZ12/EED\n"
            "GO:0006281\tDNA repair\t165\t0.58\t2.05\t2e-5\t0.001\t9e-4\t1420\tBRCA1/RAD51/ATM\n",
            "summary",
            {"pathway": "Description", "nes": "NES", "fdr": "p.adjust"},
        ),
        "gseapy_prerank": (
            "Term,ES,NES,NOM p-val,FDR q-val,FWER p-val,Tag %,Gene %,Lead_genes\n"
            "KEGG_CELL_CYCLE,0.64,2.31,0.0001,0.002,0.005,45/124,14.2%,CDK1;CCNB1;CDC20\n"
            "KEGG_RIBOSOME,-0.71,-2.60,0.0001,0.0005,0.001,62/88,11.0%,RPL11;RPS6;RPL5\n",
            "summary",
            {"pathway": "Term", "nes": "NES", "fdr": "FDR q-val"},
        ),
        "broad_gsea_report": (
            "NAME\tSIZE\tES\tNES\tNOM p-val\tFDR q-val\tFWER p-val\tRANK AT MAX\n"
            "HALLMARK_INTERFERON_GAMMA_RESPONSE\t198\t0.72\t2.64\t0.000\t0.0001\t0.001\t1310\n"
            "HALLMARK_ADIPOGENESIS\t192\t-0.48\t-1.75\t0.004\t0.025\t0.080\t2100\n",
            "summary",
            {"pathway": "NAME", "nes": "NES", "fdr": "FDR q-val"},
        ),
        "running_curve_format_a": (
            "rank\trunning_es\thit\tmetric\tpathway\tNES\tpvalue\tpadj\n"
            "1\t0.02\t1\t3.5\tM2900_KRAS\t1.95\t0.0001\t0.04\n"
            "500\t0.28\t1\t2.1\tM2900_KRAS\t1.95\t0.0001\t0.04\n"
            "1500\t0.51\t1\t1.2\tM2900_KRAS\t1.95\t0.0001\t0.04\n"
            "5000\t0.18\t0\t-0.4\tM2900_KRAS\t1.95\t0.0001\t0.04\n"
            "10000\t0.00\t0\t-3.1\tM2900_KRAS\t1.95\t0.0001\t0.04\n",
            "running",
            {"rank": "rank", "running_es": "running_es"},
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        for name, (content, exp_fmt, expected) in cases.items():
            ext = ".csv" if "," in content.splitlines()[0] else ".tsv"
            fpath = Path(tmp) / f"{name}{ext}"
            fpath.write_text(content, encoding="utf-8")

            records, diag = ge.load_and_validate_data(fpath)
            assert len(records) >= 2, f"{name}: expected >=2 rows"
            assert diag["format"] == exp_fmt, f"{name}: Python format {diag['format']} != {exp_fmt}"
            for k, exp_col in expected.items():
                assert diag["mapped_columns"][k] == exp_col, (
                    f"{name} Python mapped {k}={diag['mapped_columns'][k]!r} != {exp_col!r}"
                )

            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "gsea_engine.R"))}); '
                f'res <- load_gsea_data({json.dumps(str(fpath))}); '
                f'cat(jsonlite::toJSON(list(format=res$diag$format, mapped=res$diag$mapped_columns), auto_unbox=TRUE))'
            )
            out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
            r_info = json.loads(out)
            assert r_info["format"] == exp_fmt, f"{name}: R format {r_info['format']} != {exp_fmt}"
            for k, exp_col in expected.items():
                assert r_info["mapped"][k] == exp_col, (
                    f"{name} R mapped {k}={r_info['mapped'][k]!r} != {exp_col!r}"
                )

    print("[PASS] 5 upstream GSEA formats (Format A & Format B) mapped identically in Python and R")


def test_unmappable_table_raises_datacontract_error():
    """Verify unmappable tables raise DataContractError in both Python and R instead of guessing."""
    bad_csv = "sample_a,sample_b,sample_c\ngene1,10.2,14.5\ngene2,3.1,4.0\n"
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bad.csv"
        fpath.write_text(bad_csv, encoding="utf-8")

        raised = False
        try:
            ge.load_and_validate_data(fpath)
        except ge.DataContractError as exc:
            raised = True
            assert "sample_a" in str(exc) and "NES" in str(exc)
        assert raised, "Python loader should raise DataContractError on unmappable columns"

        r_code = (
            f'source({json.dumps(str(SKILL_DIR / "R" / "gsea_engine.R"))}); '
            f'load_gsea_data({json.dumps(str(fpath))})'
        )
        proc = subprocess.run([RSCRIPT, "-e", r_code], capture_output=True, text=True)
        assert proc.returncode != 0 and "DataContractError" in proc.stderr, (
            f"R loader should fail with DataContractError, got rc={proc.returncode}, stderr={proc.stderr}"
        )
    print("[PASS] Unmappable tables raise explicit DataContractError in Python and R")


def test_design_guardrails():
    """Verify GSEA statistical guardrails (n_genes_ranked < 100 block, < 1000 caution, FDR > 0.25 caution)."""
    g_block = ge.design_guardrail({"n_genes_ranked": 45})
    assert g_block["level"] == "block" and any("ORA" in m or "100" in m for m in g_block["messages"])

    g_small = ge.design_guardrail({"n_genes_ranked": 500})
    assert g_small["level"] == "caution" and any("500" in m for m in g_small["messages"])

    g_fdr = ge.design_guardrail({"n_genes_ranked": 15000}, records=[{"fdr": 0.42, "nes": 1.4}])
    assert g_fdr["level"] == "caution" and any("0.25" in m for m in g_fdr["messages"])

    g_ok = ge.design_guardrail({"n_genes_ranked": 16000}, records=[{"fdr": 0.005, "nes": 2.2}])
    assert g_ok["level"] == "ok"

    # Also test R guardrail
    r_code = (
        f'source({json.dumps(str(SKILL_DIR / "R" / "gsea_engine.R"))}); '
        f'g1 <- design_guardrail(list(n_genes_ranked = 45)); '
        f'g2 <- design_guardrail(list(n_genes_ranked = 15000), fdr_values = c(0.42)); '
        f'cat(jsonlite::toJSON(list(l1=g1$level, l2=g2$level), auto_unbox=TRUE))'
    )
    out = json.loads(subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip())
    assert out["l1"] == "block" and out["l2"] == "caution"
    print("[PASS] GSEA statistical guardrails verified in Python and R")


def test_cross_format_synthesis_and_dynamic_annotations():
    """Verify Format B <-> Format A cross-conversion and dynamic {nes}/{pval}/{fdr} replacement."""
    summary_tsv = (
        "pathway\tNES\tpadj\tpvalue\tsetSize\tcore_enrichment\n"
        "HALLMARK_MYC_TARGETS_V1\t2.62\t0.0012\t0.0001\t190\tMYC/NPM1/NCL/CDK4\n"
        "HALLMARK_OXIDATIVE_PHOSPHORYLATION\t2.15\t0.0045\t0.0005\t185\tNDUFA1/COX5A/ATP5F1A\n"
        "HALLMARK_APOPTOSIS\t-1.98\t0.015\t0.002\t160\tBAX/BAK1/CASP3\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "summary.tsv"
        fpath.write_text(summary_tsv, encoding="utf-8")
        records, diag = ge.load_and_validate_data(fpath)
        assert diag["format"] == "summary"

        # 1. Render Format B summary on Format B template (gsea_2381 lollipop) -> dynamic counts
        png_b, meta_b = ge.render(records, "gsea_2381", fmt="png", dpi=100, demo=False)
        assert len(png_b) > 5000
        assert meta_b["counts"] == {"n_up": 2, "n_down": 1, "n_ns": 0, "n_total": 3, "n_sig": 3}

        # 2. Render Format B summary on Format A running-curve template (gsea_44807 classic_running) -> auto-synthesizes curve!
        png_a, meta_a = ge.render(records, "gsea_44807", fmt="png", dpi=100, demo=False)
        assert len(png_a) > 5000
        assert any("合成" in w or "Format B" in w for w in meta_a["warnings"])
        assert meta_a["labelled"] == ["HALLMARK_MYC_TARGETS_V1"]

        # 3. Render Format A running curve on Format B template (gsea_10763 diverging_bar) -> auto-aggregates pathways!
        run_records, run_diag = ge.load_demo("gsea_44807")
        assert run_diag["format"] == "running"
        png_ab, meta_ab = ge.render(run_records, "gsea_10763", fmt="png", dpi=100, demo=False)
        assert len(png_ab) > 5000
        assert any("聚合" in w or "Format A" in w for w in meta_ab["warnings"])

    print("[PASS] Cross-format synthesis (Format B <-> Format A) and dynamic counts verified")


def test_standalone_exported_scripts_execute():
    """Verify exported standalone .py and .R scripts execute in an isolated temp folder and produce PDF/PNG/SVG."""
    tsv_text = (
        "pathway\tNES\tpadj\tpvalue\tsetSize\n"
        "HALLMARK_E2F_TARGETS\t2.54\t0.0005\t0.00001\t195\n"
        "HALLMARK_G2M_CHECKPOINT\t2.21\t0.0020\t0.0001\t190\n"
        "HALLMARK_P53_PATHWAY\t-2.08\t0.0040\t0.0003\t180\n"
        "HALLMARK_MYOGENESIS\t-2.42\t0.0010\t0.00005\t175\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "user_gsea.tsv"
        data_file.write_text(tsv_text, encoding="utf-8")

        py_code = ge.generate_python_script(
            "gsea_2381",
            {"title": "Standalone Export Cohort", "fdr_cutoff": 0.05},
            str(data_file),
            design={"n_genes_ranked": 15000},
        )
        py_script = tmp_path / "run_gsea.py"
        py_script.write_text(py_code, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(PYLIB) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        subprocess.run([sys.executable, str(py_script)], cwd=tmp_path, env=env, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"gsea_gsea_2381.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing Python output {out_f}"
            out_f.unlink()

        r_code = ge.generate_r_script(
            "gsea_2381",
            {"title": "Standalone Export Cohort", "fdr_cutoff": 0.05},
            str(data_file),
            design={"n_genes_ranked": 15000},
        )
        r_script = tmp_path / "run_gsea.R"
        r_script.write_text(r_code, encoding="utf-8")
        subprocess.run([RSCRIPT, str(r_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"gsea_gsea_2381.{ext}"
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

        # 2. POST /api/render with Python engine and R engine + guardrail block check
        for eng in ("python", "r"):
            req = urllib.request.Request(
                f"{base}/api/render",
                data=json.dumps(
                    {
                        "tpl": "gsea_2381",
                        "engine": eng,
                        "params": {},
                        "design": {"n_genes_ranked": 50},
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                assert res.get("png") and len(res["png"]) > 1000
                assert res["guardrail"] == "block"

        # 3. POST /api/export for pdf, py, R
        for kind in ("pdf", "py", "R"):
            req = urllib.request.Request(
                f"{base}/api/export",
                data=json.dumps({"tpl": "gsea_44807", "engine": "python", "kind": kind}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                blob = resp.read()
                assert len(blob) > 500
    finally:
        srv.shutdown()
        srv.server_close()

    print("[PASS] shiny_studio.py HTTP API verified (Python & R engines, guardrail, PDF/py/R export)")


if __name__ == "__main__":
    test_upstream_formats_python_and_r()
    test_unmappable_table_raises_datacontract_error()
    test_design_guardrails()
    test_cross_format_synthesis_and_dynamic_annotations()
    test_standalone_exported_scripts_execute()
    test_shiny_studio_http_api()
    print("\nALL PLOT-GSEA V2 TESTS PASSED.")
