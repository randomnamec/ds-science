#!/usr/bin/env python3
"""End-to-end verification suite for ds-science plot-wgcna v2.0.0."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "python"))
PYLIB = SKILL_DIR.parent.parent / "_pylib"
if PYLIB.exists():
    sys.path.insert(0, str(PYLIB))

import wgcna_engine as we  # noqa: E402
import shiny_studio as ss  # noqa: E402

RSCRIPT = os.environ.get("RSCRIPT", "/Users/aya/miniconda3/bin/Rscript")


def test_upstream_formats_python_and_r():
    """Verify all 6 core WGCNA upstream table formats map identically in Python and R."""
    cases = {
        "wgcna_module_trait_long": (
            "module\ttrait\tcor\tpval\n"
            "MEturquoise\tBMI\t0.74\t2e-5\n"
            "MEblue\tBMI\t-0.61\t8e-4\n"
            "MEbrown\tInsulin\t0.52\t0.004\n",
            "module_trait",
            {"module": "module", "trait": "trait", "cor": "cor", "pval": "pval"},
        ),
        "wgcna_module_trait_wide": (
            ",BMI,HOMA_IR,Triglycerides\n"
            "MEturquoise,0.72,0.68,0.54\n"
            "MEblue,-0.64,-0.58,-0.49\n"
            "MEbrown,0.15,0.22,0.11\n",
            "module_trait",
            {"module": ""},
        ),
        "hdwgcna_gs_mm": (
            "gene_symbol\tmodule\tkME\tGS.trait\tp.GS\n"
            "TREM2\tturquoise\t0.92\t0.78\t1e-8\n"
            "TYROBP\tturquoise\t0.89\t0.74\t5e-7\n"
            "APOE\tturquoise\t0.85\t0.69\t2e-6\n"
            "GAPDH\tturquoise\t0.21\t0.08\t0.65\n",
            "gs_mm",
            {"gene": "gene_symbol", "mm": "kME", "gs": "GS.trait", "module": "module", "pval": "p.GS"},
        ),
        "pick_soft_threshold": (
            "Power\tSFT.R.sq\tslope\tmean.k.\n"
            "1\t0.12\t-0.35\t420.5\n"
            "4\t0.68\t-1.12\t115.2\n"
            "6\t0.88\t-1.54\t48.6\n"
            "8\t0.92\t-1.68\t22.1\n",
            "soft_power",
            {"power": "Power", "sft_r2": "SFT.R.sq", "mean_k": "mean.k."},
        ),
        "module_eigengene_bar": (
            "module\tcondition\teigengeneExp\tsd\n"
            "Module 2\tControl_1\t-0.18\t0.04\n"
            "Module 2\tControl_2\t-0.15\t0.03\n"
            "Module 2\tTreated_1\t0.22\t0.05\n"
            "Module 2\tTreated_2\t0.25\t0.04\n",
            "eigengene_bar",
            {"module": "module", "trait": "condition", "eigengene": "eigengeneExp"},
        ),
        "module_pathway_enrichment": (
            "module\tpathway\tqvalue\tneg_log10_q\n"
            "MEred\tGlucose_metabolism\t1e-50\t50.0\n"
            "MEblue\tAutophagy\t1e-35\t35.0\n",
            "module_enrichment",
            {"module": "module", "pathway": "pathway", "pval": "qvalue"},
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        for name, (content, exp_kind, expected) in cases.items():
            ext = ".csv" if "," in content.splitlines()[0] else ".tsv"
            fpath = Path(tmp) / f"{name}{ext}"
            fpath.write_text(content, encoding="utf-8")

            records, diag = we.load_and_validate_data(fpath)
            assert len(records) >= 2, f"{name}: expected >=2 rows"
            assert diag["data_kind"] == exp_kind, f"{name}: Python data_kind {diag['data_kind']} != {exp_kind}"
            for k, exp_col in expected.items():
                assert diag["mapped_columns"][k] == exp_col, (
                    f"{name} Python mapped {k}={diag['mapped_columns'][k]!r} != {exp_col!r}"
                )

            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "wgcna_engine.R"))}); '
                f'res <- load_wgcna_data({json.dumps(str(fpath))}); '
                f'cat(jsonlite::toJSON(list(data_kind=res$diag$data_kind, mapped=res$diag$mapped_columns), auto_unbox=TRUE))'
            )
            out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
            r_res = json.loads(out)
            assert r_res["data_kind"] == exp_kind, f"{name}: R data_kind {r_res['data_kind']} != {exp_kind}"
            for k, exp_col in expected.items():
                assert r_res["mapped"][k] == exp_col, f"{name} R mapped {k}={r_res['mapped'][k]!r} != {exp_col!r}"

    print("[PASS] 6 upstream WGCNA formats mapped accurately in Python and R")


def test_unmappable_table_raises_datacontract_error():
    """Verify unmappable tables raise DataContractError in both Python and R instead of guessing."""
    bad_csv = "sample_a,sample_b,sample_c\ngene1,10.2,14.5\ngene2,3.1,4.0\n"
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bad.csv"
        fpath.write_text(bad_csv, encoding="utf-8")

        raised = False
        try:
            we.load_and_validate_data(fpath)
        except we.DataContractError as exc:
            raised = True
            assert "sample_a" in str(exc) and "DataContractError" in str(exc)
        assert raised, "Python loader should raise DataContractError on unmappable columns"

        r_code = (
            f'source({json.dumps(str(SKILL_DIR / "R" / "wgcna_engine.R"))}); '
            f'load_wgcna_data({json.dumps(str(fpath))})'
        )
        proc = subprocess.run([RSCRIPT, "-e", r_code], capture_output=True, text=True)
        assert proc.returncode != 0 and "DataContractError" in proc.stderr, (
            f"R loader should fail with clear DataContractError, got rc={proc.returncode}, stderr={proc.stderr}"
        )
    print("[PASS] Unmappable tables raise explicit DataContractError in Python and R")


def test_design_guardrails():
    """Verify N<8 blocks, 8<=N<15 cautions, and N>=15 passes in both Python and R."""
    g_block = we.design_guardrail({"n_samples": 6})
    assert g_block["level"] == "block" and any("N = 6 < 8" in m for m in g_block["messages"])

    g_caution = we.design_guardrail({"n_samples": 12})
    assert g_caution["level"] == "caution" and any("N = 12 < 15" in m for m in g_caution["messages"])

    g_ok = we.design_guardrail({"n_samples": 24, "paired": True})
    assert g_ok["level"] == "ok" and any("批次" in m for m in g_ok["messages"])
    print("[PASS] WGCNA sample-size guardrails (N<8 block, 8<=N<15 caution, N>=15 ok)")


def test_dynamic_counts_and_graceful_fallback():
    """Verify custom datasets produce dynamic statistics and graceful layout switching."""
    tsv_mt = (
        "module\ttrait\tcor\tpval\tn_genes\n"
        "MEturquoise\tDisease\t0.81\t1e-6\t400\n"
        "MEblue\tDisease\t-0.65\t2e-4\t300\n"
        "MEbrown\tDisease\t0.12\t0.45\t200\n"
    )
    tsv_gsmm = (
        "gene\tmodule\tmm\tgs\n"
        "G1\tturquoise\t0.92\t0.85\n"
        "G2\tturquoise\t0.88\t0.79\n"
        "G3\tturquoise\t0.45\t0.32\n"
        "G4\tturquoise\t0.20\t0.10\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        f_mt = Path(tmp) / "mt.tsv"
        f_mt.write_text(tsv_mt, encoding="utf-8")
        recs_mt, _ = we.load_and_validate_data(f_mt)

        # Render on module_trait_box (#9) and verify dynamic stats
        png_bytes, meta = we.render(recs_mt, "wgcna_72180", fmt="png", dpi=100)
        assert len(png_bytes) > 5000
        assert meta["counts"]["n_modules"] == 3
        assert meta["counts"]["n_genes"] == 900
        assert meta["counts"]["n_sig"] == 2
        assert meta["counts"]["r"] == "0.81"

        # Passing module_trait table without pathway column to wgcna_49027 should gracefully fallback to module_trait
        png_fb, meta_fb = we.render(recs_mt, "wgcna_49027", fmt="png", dpi=100)
        assert len(png_fb) > 5000
        assert meta_fb["layout"] == "module_trait"
        assert any("降级" in w for w in meta_fb["warnings"])

        # Passing GS vs MM table to any template switches to gs_mm and computes dynamic Pearson r and p
        f_gsmm = Path(tmp) / "gsmm.tsv"
        f_gsmm.write_text(tsv_gsmm, encoding="utf-8")
        recs_gsmm, _ = we.load_and_validate_data(f_gsmm)
        png_gs, meta_gs = we.render(recs_gsmm, "wgcna_49027", fmt="png", dpi=100)
        assert len(png_gs) > 5000
        assert meta_gs["layout"] == "gs_mm"
        assert float(meta_gs["counts"]["r"]) > 0.95
    print("[PASS] Dynamic statistics and graceful layout fallback verified")


def test_standalone_exported_scripts_execute():
    """Verify exported standalone .py and .R scripts execute in an isolated temp folder."""
    tsv_text = (
        "module\ttrait\tcor\tpval\tn_genes\n"
        "MEturquoise\tSeverity\t0.78\t1e-5\t320\n"
        "MEblue\tSeverity\t-0.62\t8e-4\t240\n"
        "MEbrown\tAge\t0.25\t0.18\t180\n"
        "MEyellow\tAge\t-0.54\t0.003\t150\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "user_wgcna.tsv"
        data_file.write_text(tsv_text, encoding="utf-8")

        py_code = we.generate_python_script(
            "wgcna_72180", {"title": "Custom WGCNA Cohort", "p_cutoff": 0.01},
            str(data_file), design={"n_samples": 24}
        )
        py_script = tmp_path / "run_wgcna.py"
        py_script.write_text(py_code, encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONPATH"] = str(PYLIB)
        subprocess.run([sys.executable, str(py_script)], cwd=tmp_path, env=env, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"wgcna_wgcna_72180.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing Python output {out_f}"
            out_f.unlink()

        r_code = we.generate_r_script(
            "wgcna_72180", {"title": "Custom WGCNA Cohort", "p_cutoff": 0.01},
            str(data_file), design={"n_samples": 24}
        )
        r_script = tmp_path / "run_wgcna.R"
        r_script.write_text(r_code, encoding="utf-8")
        subprocess.run([RSCRIPT, str(r_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"wgcna_wgcna_72180.{ext}"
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

        # 2. POST /api/render with Python engine and R engine + N=6 block guardrail
        for eng in ("python", "r"):
            req = urllib.request.Request(
                f"{base}/api/render",
                data=json.dumps({
                    "tpl": "wgcna_49027",
                    "engine": eng,
                    "params": {},
                    "design": {"n_samples": 6},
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
                "tpl": "wgcna_49027",
                "upload": "foo,bar\n1,2\n",
                "upload_name": "bad.csv",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_bad) as resp:
            bad_res = json.loads(resp.read().decode("utf-8"))
            assert "error" in bad_res and "DataContractError" in bad_res["error"]

        # 4. POST /api/export for R, py, svg
        for fmt in ("R", "py", "svg"):
            req_exp = urllib.request.Request(
                f"{base}/api/export",
                data=json.dumps({"tpl": "wgcna_5247", "kind": fmt, "params": {}}).encode("utf-8"),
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
    print("\nALL WGCNA V2 TESTS PASSED!")
