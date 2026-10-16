#!/usr/bin/env python3
"""End-to-end verification suite for ds-science plot-pca v2.0.0."""
from __future__ import annotations

import json
import math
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

import pca_engine as pe
import shiny_studio as ss

RSCRIPT = os.environ.get("RSCRIPT", "/Users/aya/miniconda3/bin/Rscript")


def test_upstream_coordinate_formats_python_and_r():
    """Verify Mode A: 7 upstream PCA/MDS/PCoA/Harmony coordinate table formats map identically in Python and R."""
    cases = {
        "deseq2_plotpca_write_csv": (
            '"","PC1","PC2","group","name"\n'
            '"WT_1",-12.4,4.2,"WT","WT_1"\n'
            '"WT_2",-11.1,3.8,"WT","WT_2"\n'
            '"KO_1",14.2,-3.5,"KO","KO_1"\n',
            {"sample_id": "name", "pc1": "PC1", "pc2": "PC2"},
        ),
        "seurat_embeddings": (
            "cell_barcode\tPC_1\tPC_2\tcell_type\tbatch\n"
            "AAACCTG-1\t-4.2\t1.8\tT_cell\tBatch1\n"
            "AAACCTH-1\t-3.9\t2.1\tT_cell\tBatch1\n"
            "AAACCTT-1\t5.1\t-2.4\tB_cell\tBatch2\n",
            {"sample_id": "cell_barcode", "pc1": "PC_1", "pc2": "PC_2"},
        ),
        "factominer_fviz_pca": (
            "sample_id\tDim.1\tDim.2\tcondition\n"
            "S1\t-2.5\t1.1\tCtrl\n"
            "S2\t-2.1\t0.9\tCtrl\n"
            "S3\t2.8\t-1.4\tTreat\n",
            {"sample_id": "sample_id", "pc1": "Dim.1", "pc2": "Dim.2"},
        ),
        "qiime2_vegan_pcoa": (
            "SampleID\tPCoA1\tPCoA2\tcohort\tshannon_score\n"
            "Donor_01\t-0.24\t0.12\tHealthy\t4.2\n"
            "Donor_02\t-0.19\t0.08\tHealthy\t4.0\n"
            "Donor_03\t0.31\t-0.15\tIBD\t2.5\n",
            {"sample_id": "SampleID", "pc1": "PCoA1", "pc2": "PCoA2"},
        ),
        "limma_plotmds": (
            "sample\tMDS1\tMDS2\tsubtype\n"
            "Ast_1\t-1.8\t2.1\tGLS\n"
            "Ast_2\t-0.5\t-0.4\tWM\n"
            "Ast_3\t0.6\t0.1\tGM\n",
            {"sample_id": "sample", "pc1": "MDS1", "pc2": "MDS2"},
        ),
        "harmony_integration": (
            "barcode\tHARMONY_1\tHARMONY_2\tcluster\tpanel\n"
            "Cell_1\t-6.1\t2.3\tC1\tClusters|HARMONY\n"
            "Cell_2\t-5.8\t1.9\tC1\tClusters|HARMONY\n"
            "Cell_3\t4.4\t-3.1\tC2\tClusters|HARMONY\n",
            {"sample_id": "barcode", "pc1": "HARMONY_1", "pc2": "HARMONY_2"},
        ),
        "pc1_pc3_biplot": (
            "plot_id\tPC1\tPC3\tgroup\tscore\n"
            "P1\t-1.2\t3.4\tCore plots\t1200\n"
            "P2\t0.8\t-1.1\tCore plots\t1850\n"
            "P3\t2.1\t0.5\tSeasonal plots\t940\n",
            {"sample_id": "plot_id", "pc1": "PC1", "pc2": "PC3"},
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        for name, (content, expected) in cases.items():
            ext = ".csv" if "," in content.splitlines()[0] else ".tsv"
            fpath = Path(tmp) / f"{name}{ext}"
            fpath.write_text(content, encoding="utf-8")

            records, diag = pe.load_and_validate_data(fpath)
            assert diag["input_mode"] == "coordinates_table"
            assert len(records) == 3, f"{name}: expected 3 rows"
            for k, exp_col in expected.items():
                assert diag["mapped_columns"][k] == exp_col, (
                    f"{name} Python mapped {k}={diag['mapped_columns'][k]!r} != {exp_col!r}"
                )

            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "pca_engine.R"))}); '
                f'res <- load_pca_data({json.dumps(str(fpath))}); '
                f'cat(jsonlite::toJSON(res$diag$mapped_columns, auto_unbox=TRUE))'
            )
            out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
            r_map = json.loads(out)
            for k, exp_col in expected.items():
                assert r_map[k] == exp_col, f"{name} R mapped {k}={r_map[k]!r} != {exp_col!r}"

    print("[PASS] 7 upstream ordination coordinate formats mapped identically in Python and R")


def test_matrix_mode_svd_parity_python_and_r():
    """Verify Mode B (Features x Samples and Samples x Features) SVD in Python and R produce identical PC1/PC2 scores and variance %."""
    fxs_tsv = (
        "gene_id\tWT_rep1\tWT_rep2\tWT_rep3\tKO_rep1\tKO_rep2\tKO_rep3\n"
        "GeneA\t10.2\t10.5\t9.9\t2.1\t2.4\t1.9\n"
        "GeneB\t8.4\t8.1\t8.6\t1.5\t1.8\t1.2\n"
        "GeneC\t1.2\t1.5\t1.1\t9.4\t9.1\t9.7\n"
        "GeneD\t3.0\t4.8\t2.1\t3.2\t5.1\t2.0\n"
        "GeneE\t5.5\t3.2\t6.8\t5.4\t3.0\t6.9\n"
    )
    sxf_tsv = (
        "sample_id\tgroup\tGeneA\tGeneB\tGeneC\tGeneD\tGeneE\n"
        "WT_rep1\tWT\t10.2\t8.4\t1.2\t3.0\t5.5\n"
        "WT_rep2\tWT\t10.5\t8.1\t1.5\t4.8\t3.2\n"
        "WT_rep3\tWT\t9.9\t8.6\t1.1\t2.1\t6.8\n"
        "KO_rep1\tKO\t2.1\t1.5\t9.4\t3.2\t5.4\n"
        "KO_rep2\tKO\t2.4\t1.8\t9.1\t5.1\t3.0\n"
        "KO_rep3\tKO\t1.9\t1.2\t9.7\t2.0\t6.9\n"
    )

    with tempfile.TemporaryDirectory() as tmp:
        f_fxs = Path(tmp) / "expr_fxs.tsv"
        f_sxf = Path(tmp) / "expr_sxf.tsv"
        f_fxs.write_text(fxs_tsv, encoding="utf-8")
        f_sxf.write_text(sxf_tsv, encoding="utf-8")

        rec_fxs, diag_fxs = pe.load_and_validate_data(f_fxs)
        rec_sxf, diag_sxf = pe.load_and_validate_data(f_sxf)
        assert diag_fxs["input_mode"] == "matrix_features_x_samples"
        assert diag_sxf["input_mode"] == "matrix_samples_x_features"
        assert len(rec_fxs) == 6 and len(rec_sxf) == 6
        assert diag_fxs["pc1_var"] == diag_sxf["pc1_var"]
        assert diag_fxs["pc2_var"] == diag_sxf["pc2_var"]
        assert [r["group"] for r in rec_fxs] == ["WT", "WT", "WT", "KO", "KO", "KO"]

        # Compare Python SVD against R prcomp on the exact same Features x Samples matrix
        r_code = (
            f'source({json.dumps(str(SKILL_DIR / "R" / "pca_engine.R"))}); '
            f'res <- load_pca_data({json.dumps(str(f_fxs))}); '
            f'cat(jsonlite::toJSON(list(pc1=res$data$pc1, pc2=res$data$pc2, v1=res$diag$pc1_var, v2=res$diag$pc2_var), auto_unbox=TRUE, digits=8))'
        )
        out = subprocess.check_output([RSCRIPT, "-e", r_code], text=True).strip()
        r_res = json.loads(out)
        assert abs(r_res["v1"] - diag_fxs["pc1_var"]) < 1e-6
        assert abs(r_res["v2"] - diag_fxs["pc2_var"]) < 1e-6
        for i in range(6):
            assert abs(r_res["pc1"][i] - rec_fxs[i]["pc1"]) < 1e-5, f"PC1 mismatch at sample {i}"
            assert abs(r_res["pc2"][i] - rec_fxs[i]["pc2"]) < 1e-5, f"PC2 mismatch at sample {i}"

    print("[PASS] Mode B (Features x Samples & Samples x Features) SVD parity between Python and R verified")


def test_unmappable_table_raises_datacontract_error():
    """Verify unmappable or DEG volcano tables raise DataContractError in both Python and R."""
    bad_tables = [
        ("deg_table.csv", "gene,log2FoldChange,padj\nTP53,2.4,1e-8\nMYC,-1.9,1e-5\nEGFR,1.2,0.01\n"),
        ("two_col.csv", "sample_a,sample_b\ngene1,10.2\ngene2,3.1\n"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for fname, content in bad_tables:
            fpath = Path(tmp) / fname
            fpath.write_text(content, encoding="utf-8")

            raised = False
            try:
                pe.load_and_validate_data(fpath)
            except pe.DataContractError as exc:
                raised = True
                assert "主成分横轴坐标列" in str(exc)
            assert raised, f"Python loader should raise DataContractError on {fname}"

            r_code = (
                f'source({json.dumps(str(SKILL_DIR / "R" / "pca_engine.R"))}); '
                f'load_pca_data({json.dumps(str(fpath))})'
            )
            proc = subprocess.run([RSCRIPT, "-e", r_code], capture_output=True, text=True)
            assert proc.returncode != 0 and "找不到主成分横轴坐标列" in proc.stderr, (
                f"R loader should fail with clear error on {fname}, got rc={proc.returncode}, stderr={proc.stderr}"
            )
    print("[PASS] Unmappable and DEG tables raise explicit DataContractError in Python and R")


def test_design_guardrails_and_ellipse_safety():
    """Verify <3 total samples block, <3 replicates per group caution + ellipse skip, and >=3 ok."""
    g_block = pe.design_guardrail({"n_samples": 2})
    assert g_block["level"] == "block" and any("< 3" in m for m in g_block["messages"])

    g_caution = pe.design_guardrail({"n_samples": 6, "min_group_n": 2}, show_ellipse=True)
    assert g_caution["level"] == "caution" and any("置信椭圆" in m for m in g_caution["messages"])

    g_ok = pe.design_guardrail({"n_samples": 9, "min_group_n": 3}, show_ellipse=True)
    assert g_ok["level"] == "ok"

    # Also test rendering an ellipse template when a group has only 2 samples: must not crash and must emit warning
    small_grp_tsv = (
        "sample_id\tPC1\tPC2\tgroup\tpc1_var\tpc2_var\n"
        "A1\t-10\t-5\tGroupA\t64.2\t21.8\n"
        "A2\t-12\t-4\tGroupA\t64.2\t21.8\n"
        "B1\t10\t5\tGroupB\t64.2\t21.8\n"
        "B2\t12\t6\tGroupB\t64.2\t21.8\n"
        "B3\t11\t4\tGroupB\t64.2\t21.8\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "small_grp.tsv"
        fpath.write_text(small_grp_tsv, encoding="utf-8")
        records, diag = pe.load_and_validate_data(fpath)
        png_bytes, meta = pe.render(records, "pca_1858", fmt="png", dpi=120, demo=False)
        assert len(png_bytes) > 5000
        assert any("GroupA" in w and "n=2 < 3" in w for w in meta["warnings"])

    print("[PASS] Experimental design guardrails and n<3 confidence ellipse safety verified")


def test_dynamic_variance_and_graceful_fallback():
    """Verify dynamic {pc1_var}/{pc2_var} context and graceful layout fallback when facet/score is missing."""
    tsv_text = (
        "sample_id\tPC1\tPC2\tgroup\tpc1_var\tpc2_var\n"
        "S1\t-15.0\t-4.0\tCtrl\t61.4\t19.8\n"
        "S2\t-13.5\t-2.5\tCtrl\t61.4\t19.8\n"
        "S3\t-14.2\t-3.1\tCtrl\t61.4\t19.8\n"
        "S4\t14.0\t3.5\tTreat\t61.4\t19.8\n"
        "S5\t15.2\t4.1\tTreat\t61.4\t19.8\n"
        "S6\t13.8\t2.9\tTreat\t61.4\t19.8\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "custom_pca.tsv"
        fpath.write_text(tsv_text, encoding="utf-8")
        records, _ = pe.load_and_validate_data(fpath)

        for tid in ("pca_11267", "pca_1858", "pca_102206"):
            png_bytes, meta = pe.render(records, tid, fmt="png", dpi=120, demo=False)
            assert len(png_bytes) > 5000
            assert meta["counts"]["pc1_var"] == 61.4 and meta["counts"]["pc2_var"] == 19.8
            assert meta["counts"]["n_samples"] == 6 and meta["counts"]["n_groups"] == 2

        # Faceted continuous template pca_105838 on data without facet/score should fallback gracefully to ellipse
        png_bytes, meta = pe.render(records, "pca_105838", fmt="png", dpi=120, demo=False)
        assert len(png_bytes) > 5000
        assert meta["layout"] == "ellipse"
        assert any("facet" in w or "score" in w for w in meta["warnings"])

    print("[PASS] Dynamic variance placeholders and graceful layout fallback verified")


def test_standalone_exported_scripts_execute():
    """Verify exported standalone .py and .R scripts execute in an isolated temp folder."""
    tsv_text = (
        "sample_id\tPC1\tPC2\tgroup\tpc1_var\tpc2_var\n"
        "WT_1\t-22.0\t-8.0\tiAECs\t68.0\t19.0\n"
        "WT_2\t-24.5\t-6.5\tiAECs\t68.0\t19.0\n"
        "WT_3\t-20.1\t-9.2\tiAECs\t68.0\t19.0\n"
        "RA_1\t18.0\t22.0\tiVECs-RA\t68.0\t19.0\n"
        "RA_2\t21.5\t24.5\tiVECs-RA\t68.0\t19.0\n"
        "RA_3\t19.2\t20.1\tiVECs-RA\t68.0\t19.0\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        data_file = tmp_path / "user_pca.tsv"
        data_file.write_text(tsv_text, encoding="utf-8")

        py_code = pe.generate_python_script(
            "pca_1858", {"title": "Custom Bulk Cohort", "show_ellipse": True},
            str(data_file), design={"n_samples": 6, "min_group_n": 3}
        )
        py_script = tmp_path / "run_pca.py"
        py_script.write_text(py_code, encoding="utf-8")
        subprocess.run([sys.executable, str(py_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"pca_pca_1858.{ext}"
            assert out_f.exists() and out_f.stat().st_size > 1000, f"Missing Python output {out_f}"
            out_f.unlink()

        r_code = pe.generate_r_script(
            "pca_1858", {"title": "Custom Bulk Cohort", "show_ellipse": True},
            str(data_file), design={"n_samples": 6, "min_group_n": 3}
        )
        r_script = tmp_path / "run_pca.R"
        r_script.write_text(r_code, encoding="utf-8")
        subprocess.run([RSCRIPT, str(r_script)], cwd=tmp_path, check=True)
        for ext in ("pdf", "png", "svg"):
            out_f = tmp_path / f"pca_pca_1858.{ext}"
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

        # 2. POST /api/render with Python engine and R engine + guardrail check
        for eng in ("python", "r"):
            req = urllib.request.Request(
                f"{base}/api/render",
                data=json.dumps({
                    "tpl": "pca_11267",
                    "engine": eng,
                    "params": {},
                    "design": {"n_samples": 2, "min_group_n": 1},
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
                "tpl": "pca_11267",
                "upload": "gene,log2FoldChange,padj\nTP53,2.1,0.001\n",
                "upload_name": "deg.csv",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_bad) as resp:
            bad_res = json.loads(resp.read().decode("utf-8"))
            assert "error" in bad_res and "找不到主成分横轴坐标列" in bad_res["error"]

        # 4. POST /api/export for R, py, svg
        for fmt in ("R", "py", "svg"):
            req_exp = urllib.request.Request(
                f"{base}/api/export",
                data=json.dumps({"tpl": "pca_1858", "kind": fmt, "params": {}}).encode("utf-8"),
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
    test_upstream_coordinate_formats_python_and_r()
    test_matrix_mode_svd_parity_python_and_r()
    test_unmappable_table_raises_datacontract_error()
    test_design_guardrails_and_ellipse_safety()
    test_dynamic_variance_and_graceful_fallback()
    test_standalone_exported_scripts_execute()
    test_shiny_studio_http_api()
    print("\nALL PCA V2 TESTS PASSED!")
