#!/usr/bin/env python3
"""End-to-end verification suite for ds-science plot-heatmap v2.0.0."""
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

import heatmap_engine as he
import shiny_studio as ss

RSCRIPT = os.environ.get("RSCRIPT", "/Users/aya/miniconda3/bin/Rscript")


def test_wide_and_long_formats_python_and_r():
    """Verify Format A (wide matrix) and Format B (tidy long tables) map identically in Python and R."""
    cases = {
        "wide_expression_matrix": (
            "gene_symbol\tpathway\tCtrl_1\tCtrl_2\tTreat_1\tTreat_2\n"
            "#col_group\t\tControl\tControl\tTreated\tTreated\n"
            "IFNG\tInterferon\t-1.1\t-0.9\t1.4\t1.6\n"
            "CXCL10\tInterferon\t-1.2\t-0.8\t1.5\t1.3\n"
            "MKI67\tCell cycle\t0.8\t1.1\t-0.9\t-1.0\n",
            {"format": "wide", "row_id": "gene_symbol", "n_rows": 3, "n_cols": 4},
        ),
        "wide_unnamed_rownames": (
            ",Sample_A,Sample_B,Sample_C\n"
            "TP53,2.1,1.8,-0.5\n"
            "MYC,-1.4,-1.2,1.9\n",
            {"format": "wide", "row_id": "", "n_rows": 2, "n_cols": 3},
        ),
        "long_seurat_dotplot": (
            "features.plot\tid\tavg.exp.scaled\tpct.exp\tfeature.groups\n"
            "MYH7\tMat_vCM\t2.4\t92.0\tCM markers\n"
            "MYH7\tMacroVasc_EC\t-0.8\t4.0\tCM markers\n"
            "VWF\tMat_vCM\t-0.7\t3.0\tEC markers\n"
            "VWF\tMacroVasc_EC\t2.3\t88.0\tEC markers\n",
            {"format": "long", "row_id": "features.plot", "col_id": "id", "value": "avg.exp.scaled", "n_rows": 2, "n_cols": 2},
        ),
        "long_correlation_stars": (
            "row_var\tcol_var\tcor\tpadj\n"
            "T cells CD8\tT cells CD8\t1.0\t0.0\n"
            "T cells CD8\tMacrophages M0\t-0.62\t0.002\n"
            "Macrophages M0\tT cells CD8\t-0.62\t0.002\n"
            "Macrophages M0\tMacrophages M0\t1.0\t0.0\n",
            {"format": "long", "row_id": "row_var", "col_id": "col_var", "value": "cor", "n_rows": 2, "n_cols": 2},
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        for name, (content, expected) in cases.items():
            ext = ".csv" if "," in content.splitlines()[0] else ".tsv"
            fpath = Path(tmp) / f"{name}{ext}"
            fpath.write_text(content, encoding="utf-8")

            records, diag = he.load_and_validate_data(fpath)
            assert diag["input_format"] == expected["format"], f"{name}: py format={diag['input_format']}"
            assert diag["n_rows"] == expected["n_rows"], f"{name}: py n_rows={diag['n_rows']}"
            assert diag["n_cols"] == expected["n_cols"], f"{name}: py n_cols={diag['n_cols']}"
            for k in ("row_id", "col_id", "value"):
                if k in expected:
                    assert diag["mapped_columns"][k] == expected[k], (
                        f"{name} Python mapped {k}={diag['mapped_columns'].get(k)!r} != {expected[k]!r}"
                    )

            # Check R loader on the exact same file
            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "heatmap_engine.R"))}); '
                f'res <- load_heatmap_data({json.dumps(str(fpath))}); '
                f'cat(jsonlite::toJSON(list(fmt=res$diag$input_format, nr=res$diag$n_rows, nc=res$diag$n_cols, map=res$diag$mapped_columns), auto_unbox=TRUE))'
            )
            out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
            r_info = json.loads(out)
            assert r_info["fmt"] == expected["format"], f"{name} R fmt={r_info['fmt']}"
            assert r_info["nr"] == expected["n_rows"], f"{name} R n_rows={r_info['nr']}"
            assert r_info["nc"] == expected["n_cols"], f"{name} R n_cols={r_info['nc']}"
            for k in ("row_id", "col_id", "value"):
                if k in expected:
                    assert r_info["map"][k] == expected[k], f"{name} R mapped {k}={r_info['map'].get(k)!r}"

    print("[PASS] Format A (wide matrix) and Format B (long table) mapped accurately in Python and R")


def test_unmappable_table_raises_datacontract_error():
    """Verify unmappable tables raise DataContractError in both Python and R instead of guessing."""
    bad_csv = "gene_name,description,biotype\nTP53,tumor protein p53,protein_coding\nMYC,MYC proto-oncogene,protein_coding\n"
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bad.csv"
        fpath.write_text(bad_csv, encoding="utf-8")

        raised = False
        try:
            he.load_and_validate_data(fpath)
        except he.DataContractError as exc:
            raised = True
            assert "gene_name" in str(exc)
        assert raised, "Python loader should raise DataContractError on unmappable columns"

        r_code = (
            f'source({json.dumps(str(SKILL_DIR / "R" / "heatmap_engine.R"))}); '
            f'load_heatmap_data({json.dumps(str(fpath))})'
        )
        proc = subprocess.run([RSCRIPT, "-e", r_code], capture_output=True, text=True)
        assert proc.returncode != 0 and "DataContractError" in proc.stderr, (
            f"R loader should fail with clear DataContractError, got rc={proc.returncode}, stderr={proc.stderr}"
        )
    print("[PASS] Unmappable tables raise explicit DataContractError in Python and R")


def test_design_guardrails_and_zero_variance_zscore():
    """Verify 1v1 block, 2v2 caution, <3 column row Z-score caution, and zero-variance row Z-score safety."""
    g_1v1 = he.design_guardrail({"n_group1": 1, "n_group2": 1})
    assert g_1v1["level"] == "block" and any("1 vs 1" in m for m in g_1v1["messages"])

    g_2v2 = he.design_guardrail({"n_group1": 2, "n_group2": 2})
    assert g_2v2["level"] == "caution" and any("2 vs 2" in m for m in g_2v2["messages"])

    g_row_2col = he.design_guardrail(None, n_cols=2, scale="row")
    assert g_row_2col["level"] == "caution" and any("3" in m for m in g_row_2col["messages"])

    # Constant row should Z-score to 0.0 with a clear warning instead of NaN
    csv_const = (
        "gene,S1,S2,S3,S4\n"
        "CONST_GENE,5.0,5.0,5.0,5.0\n"
        "VAR_GENE,1.0,2.0,4.0,5.0\n"
    )
    records, diag = he.load_and_validate_data(csv_const, scale="row")
    const_vals = [r["value"] for r in records if r["row_id"] == "CONST_GENE"]
    assert all(v == 0.0 for v in const_vals), f"Expected 0.0 for constant row Z-score, got {const_vals}"
    assert any("方差为 0" in w for w in diag["warnings"]), f"Expected zero-variance warning, got {diag['warnings']}"
    print("[PASS] Design guardrails and zero-variance Z-score safety verified")


def test_clustering_and_graceful_fallback():
    """Verify hierarchical clustering and graceful fallback when required columns are missing."""
    csv_plain = (
        "gene,C1,C2,T1,T2\n"
        "G1,1.0,1.2,4.5,4.8\n"
        "G2,4.2,4.6,1.1,0.9\n"
        "G3,1.1,1.3,4.4,4.7\n"
        "G4,4.0,4.5,1.2,1.0\n"
    )
    records, _ = he.load_and_validate_data(csv_plain)
    # Render with clustering enabled
    png_bytes, meta = he.render(
        records, "heatmap_6423",
        params={"cluster_rows": True, "cluster_cols": True, "scale": "row"},
        fmt="png", dpi=120, demo=False
    )
    assert len(png_bytes) > 5000
    assert meta["row_ids"][0] in ("G1", "G3") and meta["row_ids"][1] in ("G1", "G3"), (
        f"Expected G1 and G3 clustered together, got {meta['row_ids']}"
    )

    # Render dot_matrix template (heatmap_105832, requires size) on plain matrix -> should fallback to tile with warning
    png_fb, meta_fb = he.render(records, "heatmap_105832", fmt="png", dpi=120, demo=False)
    assert len(png_fb) > 5000
    assert meta_fb["layout"] == "tile"
    assert any("size" in w for w in meta_fb["warnings"]), f"Expected fallback warning, got {meta_fb['warnings']}"
    print("[PASS] Hierarchical clustering and graceful layout fallback verified")


def test_standalone_exported_scripts_execute():
    """Verify exported standalone .py and .R scripts execute in an isolated temp folder."""
    csv_text = (
        "gene_symbol,Ctrl_1,Ctrl_2,Treat_1,Treat_2\n"
        "IFNG,-1.1,-0.9,1.3,1.5\n"
        "CXCL10,-1.2,-0.8,1.4,1.2\n"
        "IL10,1.0,1.2,-1.1,-1.0\n"
        "MKI67,0.9,1.1,-0.8,-1.2\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "user_matrix.csv"
        data_file.write_text(csv_text, encoding="utf-8")

        py_code = he.generate_python_script(
            "heatmap_6423", {"title": "Custom Cohort Heatmap", "cluster_rows": True},
            str(data_file), design={"n_group1": 2, "n_group2": 2}
        )
        py_script = tmp_path / "run_heatmap.py"
        py_script.write_text(py_code, encoding="utf-8")
        subprocess.run([sys.executable, str(py_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"heatmap_heatmap_6423.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing Python output {out_f}"
            out_f.unlink()

        r_code = he.generate_r_script(
            "heatmap_6423", {"title": "Custom Cohort Heatmap", "cluster_rows": True},
            str(data_file), design={"n_group1": 2, "n_group2": 2}
        )
        r_script = tmp_path / "run_heatmap.R"
        r_script.write_text(r_code, encoding="utf-8")
        subprocess.run([RSCRIPT, str(r_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"heatmap_heatmap_6423.{ext}"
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
                    "tpl": "heatmap_6423",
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
                assert res["engine"] == eng

        # 3. POST /api/render with unmappable CSV -> returns clear error
        req_bad = urllib.request.Request(
            f"{base}/api/render",
            data=json.dumps({
                "tpl": "heatmap_6423",
                "engine": "python",
                "csv": "colA,colB\nfoo,bar\n",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_bad) as resp:
            res_bad = json.loads(resp.read().decode("utf-8"))
            assert "error" in res_bad and "colA" in res_bad["error"]

        # 4. POST /api/export for pdf, png, svg, py, r
        for fmt in ("pdf", "png", "svg", "py", "r"):
            req_exp = urllib.request.Request(
                f"{base}/api/export",
                data=json.dumps({
                    "tpl": "heatmap_6423",
                    "fmt": fmt,
                    "engine": "r" if fmt == "r" else "python",
                    "params": {"title": "Export Test"},
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_exp) as resp:
                body = resp.read()
                assert len(body) > 500, f"Export format {fmt} returned too few bytes ({len(body)})"
    finally:
        srv.shutdown()
        srv.server_close()
    print("[PASS] shiny_studio.py HTTP API verified for Python & R engines, guardrails, and all 5 export formats")


if __name__ == "__main__":
    test_wide_and_long_formats_python_and_r()
    test_unmappable_table_raises_datacontract_error()
    test_design_guardrails_and_zero_variance_zscore()
    test_clustering_and_graceful_fallback()
    test_standalone_exported_scripts_execute()
    test_shiny_studio_http_api()
    print("\nALL PLOT-HEATMAP V2.0.0 TESTS PASSED.")
