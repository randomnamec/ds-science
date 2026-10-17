#!/usr/bin/env python3
"""
Generate Standardized Demo & Author Datasets for all 12 Ranked reference figure Volcano Templates
=========================================================================================
All datasets conform strictly to `schemas/volcano_data_contract.json`:
Columns:
  feature_id, x_val, y_val, neg_log10_y, group, size_val, shape_flag, label_text, contrast, exclusive_side
"""

import csv
import math
from pathlib import Path
import numpy as np

OUT_DIR = Path(__file__).resolve().parent
ARCH_DIR = Path("/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/volcano")


def write_tsv(path: Path, rows: list[dict]):
    fieldnames = [
        "feature_id",
        "x_val",
        "y_val",
        "neg_log10_y",
        "group",
        "size_val",
        "shape_flag",
        "label_text",
        "contrast",
        "exclusive_side",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
        w.writeheader()
        for r in rows:
            out = {k: r.get(k, "") for k in fieldnames}
            w.writerow(out)


def gen_rank01_plot37292():
    """Immunity 2024 (Fig 3e): 2x2 Multi-contrast Treg tissue residency volcano."""
    rng = np.random.default_rng(37292)
    contrasts = [
        (
            "All tissues except Blood|Blood",
            45.0,
            [
                ("Ccr8", -4.7, 45.2, "normal"),
                ("Pdcd1", -3.8, 39.0, "normal"),
                ("Bhlhe40", -4.8, 34.8, "normal"),
                ("Penk", -3.8, 32.8, "normal"),
                ("Tnfsf11", -3.4, 30.2, "normal"),
                ("Ier5l", -7.5, 29.2, "normal"),
                ("Tnfrsf9", -2.7, 28.8, "normal"),
                ("Lag3", -4.6, 26.8, "normal"),
                ("Tox2", -4.8, 25.4, "normal"),
                ("Il1r2", -5.0, 24.1, "normal"),
                ("Egr1", -3.1, 23.6, "normal"),
                ("Asb2", -4.9, 22.8, "normal"),
                ("Il10", -5.8, 20.5, "normal"),
                ("Nr4a2", -5.5, 18.6, "normal"),
                ("Areg", -6.2, 16.5, "normal"),
                ("Utf1", -4.2, 15.8, "normal"),
                ("Trf", -6.4, 14.2, "normal"),
                ("Cc2d2a", -6.8, 12.6, "normal"),
                ("Gjb2", -5.9, 10.8, "normal"),
                ("Atf3", -6.1, 7.8, "normal"),
                ("Perp", -7.2, 5.2, "normal"),
                ("Acod1", -7.5, 2.5, "normal"),
                ("Gatm", -11.8, 23.2, "left_only"),
                ("Spint1", -11.8, 21.0, "left_only"),
                ("Sema6b", -11.8, 19.2, "left_only"),
                ("Olfm1", -11.8, 17.5, "left_only"),
                ("Lgr4", -11.8, 15.2, "left_only"),
                ("Slc7a8", -11.8, 13.4, "left_only"),
                ("Lif", -11.8, 10.6, "left_only"),
                ("Gas6", -11.8, 9.8, "left_only"),
                ("Lypd8", -11.8, 8.2, "left_only"),
                ("Ccl4", -11.8, 6.2, "left_only"),
                ("Xcl1", -11.8, 4.5, "left_only"),
                ("Il23r", -11.8, 3.0, "left_only"),
                ("Myo6", 2.3, 10.5, "normal"),
                ("Ly6c1", 3.1, 7.2, "normal"),
                ("Xkrx", 2.5, 4.6, "normal"),
                ("Iglc2", 4.1, 5.1, "normal"),
                ("Hba-a1", 4.6, 3.8, "normal"),
                ("Iglc1", 6.2, 2.8, "normal"),
            ],
        ),
        (
            "Kidney, Lung, Liver, Pancreas|IEL, LPL",
            100.0,
            [
                ("Itgb1", -3.8, 95.5, "normal"),
                ("Ass1", -2.1, 89.2, "normal"),
                ("Atp1b3", -2.2, 78.5, "normal"),
                ("AB124611", -3.8, 65.5, "normal"),
                ("Mcub", -6.8, 43.2, "normal"),
                ("Ramp1", -5.2, 40.5, "normal"),
                ("S100a4", -4.8, 35.0, "normal"),
                ("Anxa1", -4.6, 29.2, "normal"),
                ("Lyz2", -8.0, 21.0, "normal"),
                ("Tktl1", -5.5, 20.5, "normal"),
                ("Csf1r", -7.8, 15.5, "normal"),
                ("Pla2g7", -11.2, 11.2, "normal"),
                ("Aldh1a2", -10.5, 5.2, "normal"),
                ("Mmp10", -9.5, 3.2, "normal"),
                ("Cd200r3", -21.0, 18.0, "left_only"),
                ("Adgre1", -21.0, 14.5, "left_only"),
                ("Clec7a", -21.0, 8.5, "left_only"),
                ("Igf1", -21.0, 3.8, "left_only"),
                ("Ccr9", 6.2, 96.2, "normal"),
                ("4930503L19Rik", 3.4, 90.0, "normal"),
                ("Cd160", 4.3, 84.0, "normal"),
                ("Gzmb", 6.6, 64.2, "normal"),
                ("Abi3", 2.5, 59.0, "normal"),
                ("Itgae", 3.6, 44.5, "normal"),
                ("Gpr55", 4.2, 38.0, "normal"),
                ("Asb2", 4.8, 32.0, "normal"),
                ("Gzma", 6.8, 28.5, "normal"),
                ("Ptprv", 5.5, 22.0, "normal"),
                ("Ccdc102a", 6.0, 19.5, "normal"),
                ("Ahrr", 10.2, 15.0, "normal"),
                ("Cps1", 10.6, 11.5, "normal"),
                ("Ighg2b", 15.2, 9.2, "normal"),
                ("Rasgrf1", 11.5, 3.5, "normal"),
                ("Clca3b", 15.8, 2.8, "normal"),
                ("Npc1l1", 21.0, 6.8, "right_only"),
            ],
        ),
        (
            "IEL, LPL|Spleen, LN, PP",
            72.0,
            [
                ("Ccr9", -5.5, 72.8, "normal"),
                ("4930503L19Rik", -3.1, 67.5, "normal"),
                ("Ppp1r10", -2.2, 57.5, "normal"),
                ("Gzmb", -5.8, 54.5, "normal"),
                ("Acot11", -2.9, 53.0, "normal"),
                ("Hic1", -3.8, 45.5, "normal"),
                ("Il10", -5.2, 41.2, "normal"),
                ("Ehd1", -2.4, 39.5, "normal"),
                ("Itgae", -3.2, 36.8, "normal"),
                ("Gadd45b", -5.6, 35.8, "normal"),
                ("Gzma", -6.8, 32.2, "normal"),
                ("Cdkn1a", -5.2, 30.0, "normal"),
                ("Olfm1", -11.8, 27.5, "normal"),
                ("Lilr4b", -5.1, 24.5, "normal"),
                ("Rasd1", -13.2, 21.8, "normal"),
                ("Dmbt1", -8.8, 19.5, "normal"),
                ("Ppp1r1b", -14.8, 16.5, "normal"),
                ("Lypd8", -10.2, 13.8, "normal"),
                ("Ppp1r3d", -11.5, 11.2, "normal"),
                ("Hnf4a", -14.2, 6.2, "normal"),
                ("Npc1l1", -21.0, 10.5, "left_only"),
                ("Wipi1", -21.0, 7.2, "left_only"),
                ("Slc44a3", -21.0, 3.8, "left_only"),
                ("Clca3b", -21.0, 2.5, "left_only"),
                ("Ms4a4b", 2.2, 54.0, "normal"),
                ("AB124611", 2.1, 46.8, "normal"),
                ("Ms4a4c", 3.2, 43.8, "normal"),
                ("Mcub", 4.6, 36.5, "normal"),
                ("Itgb1", 2.4, 30.2, "normal"),
                ("1110032F04Rik", 3.1, 28.5, "normal"),
                ("Ramp1", 3.5, 25.0, "normal"),
                ("Gm42809", 3.2, 21.5, "normal"),
                ("Abca1", 3.0, 18.2, "normal"),
                ("2900005J15Rik", 4.2, 13.2, "normal"),
                ("Tktl1", 5.2, 10.0, "normal"),
                ("Pla2g7", 11.2, 10.2, "normal"),
                ("Wnt10a", 6.2, 6.5, "normal"),
                ("Aldh1a2", 11.0, 3.5, "normal"),
                ("Cd200r3", 21.0, 11.0, "right_only"),
                ("Kcnj15", 21.0, 7.5, "right_only"),
                ("Adgre1", 21.0, 3.2, "right_only"),
            ],
        ),
        (
            "Kidney, Lung, Liver, Pancreas|Spleen, LN, PP",
            40.0,
            [
                ("Olfm1", -12.8, 39.8, "normal"),
                ("Myadm", -3.9, 34.0, "normal"),
                ("Lmna", -2.9, 33.8, "normal"),
                ("Il1rl1", -2.8, 23.5, "normal"),
                ("Trp53inp2", -2.8, 20.5, "normal"),
                ("Crip2", -2.1, 19.0, "normal"),
                ("Anxa1", -3.2, 17.0, "normal"),
                ("Fosb", -5.2, 15.2, "normal"),
                ("Trpc1", -6.8, 12.8, "normal"),
                ("Ccr10", -4.8, 11.5, "normal"),
                ("Dusp8", -8.8, 10.8, "normal"),
                ("Cyp4b1", -11.2, 8.2, "normal"),
                ("Esm1", -8.2, 7.8, "normal"),
                ("Ppp1r1b", -11.8, 6.2, "normal"),
                ("Lgr4", -9.2, 5.8, "normal"),
                ("Mmp10", -11.5, 4.2, "normal"),
                ("Ppp1r3d", -7.8, 2.8, "normal"),
                ("Slc44a3", -21.0, 8.2, "left_only"),
                ("Wipi1", -21.0, 4.8, "left_only"),
                ("Egr2", 2.2, 12.5, "normal"),
                ("Trgc4", 2.9, 11.2, "normal"),
                ("Slc7a10", 4.1, 8.5, "normal"),
                ("Reep1", 4.0, 7.0, "normal"),
                ("Sema6b", 6.2, 5.2, "normal"),
                ("Ltbp3", 8.2, 3.2, "normal"),
                ("Anxa3", 5.2, 2.2, "normal"),
                ("Ighg2b", 16.5, 8.8, "normal"),
            ],
        ),
    ]
    rows = []
    for cname, ymax, labeled in contrasts:
        for name, x, y, side in labeled:
            rows.append({
                "feature_id": name,
                "x_val": round(x, 3),
                "y_val": max(1e-99, 10 ** (-y)),
                "neg_log10_y": round(y, 3),
                "group": "Sig",
                "size_val": 18,
                "shape_flag": "labeled",
                "label_text": name,
                "contrast": cname,
                "exclusive_side": side,
            })
        # Background cloud: non-sig and moderate sig
        for i in range(650):
            if i < 480:
                x = rng.normal(0, 1.4)
                y = abs(rng.exponential(1.2))
                if abs(x) < 2.0 and rng.random() < 0.25:
                    y = rng.uniform(1.5, ymax * 0.42)
            else:
                side_s = -1 if rng.random() < 0.62 else 1
                x = side_s * (2.0 + abs(rng.exponential(2.2)))
                y = 2.0 + abs(rng.exponential(ymax * 0.14))
                y = min(y, ymax * 0.65)
            sig = "Sig" if (abs(x) >= 2.0 and y >= 2.0) else "Other"
            rows.append({
                "feature_id": f"Gene_{cname[:3]}_{i}",
                "x_val": round(float(x), 3),
                "y_val": max(1e-99, 10 ** (-float(y))),
                "neg_log10_y": round(float(y), 3),
                "group": sig,
                "size_val": 12,
                "shape_flag": "bg",
                "label_text": "",
                "contrast": cname,
                "exclusive_side": "normal",
            })
    write_tsv(OUT_DIR / "rank01_plot37292.tsv", rows)


def gen_rank02_plot102499():
    """Nature Medicine 2023 (Fig 4m): MFS Cox HR vs Log-rank volcano."""
    pts = [
        # Labeled Cox+logR (magenta triangles)
        ("CCL3", 10.2, 2.24, "Cox+logR", "True", "CCL3"),
        ("Gal-9", 9.9, 2.18, "Cox+logR", "True", "Gal-9"),
        ("CASP-8", 9.5, 2.07, "Cox+logR", "True", "CASP-8"),
        ("TNFSF14", 5.2, 1.71, "Cox+logR", "True", "TNFSF14"),
        ("EGF", 4.9, 1.63, "Cox+logR", "True", "EGF"),
        ("LAG3", 4.8, 1.56, "Cox+logR", "True", "LAG3"),
        ("Biomarker_7", 4.7, 1.53, "Cox+logR", "True", ""),
        # Orange logR only (circles)
        ("Biomarker_8", 4.6, 1.49, "logR", "False", ""),
        ("Biomarker_9", 4.5, 1.45, "logR", "False", ""),
        ("Biomarker_10", 4.4, 1.42, "logR", "False", ""),
        ("Biomarker_11", 4.3, 1.38, "logR", "False", ""),
        ("Biomarker_12", 4.25, 1.35, "logR", "False", ""),
        # Gray NA (circles along the V-curve)
        ("Biomarker_13", 4.1, 1.29, "NA", "False", ""),
        ("Biomarker_14", 4.0, 1.25, "NA", "False", ""),
        ("Biomarker_15", 2.7, 0.89, "NA", "False", ""),
        ("Biomarker_16", 2.65, 0.84, "NA", "False", ""),
        ("Biomarker_17", 2.55, 0.79, "NA", "False", ""),
        ("Biomarker_18", 2.5, 0.76, "NA", "False", ""),
        ("Biomarker_19", 2.4, 0.72, "NA", "False", ""),
        ("Biomarker_20", 1.85, 0.47, "NA", "False", ""),
        ("Biomarker_21", 1.67, 0.38, "NA", "False", ""),
        ("Biomarker_22", 1.62, 0.35, "NA", "False", ""),
        ("Biomarker_23", 1.58, 0.32, "NA", "False", ""),
        ("Biomarker_24", 1.52, 0.29, "NA", "False", ""),
        ("Biomarker_25", 1.48, 0.27, "NA", "False", ""),
        ("Biomarker_26", 1.12, 0.07, "NA", "False", ""),
        ("Biomarker_27", 1.08, 0.05, "NA", "False", ""),
        ("Biomarker_28", 1.04, 0.03, "NA", "False", ""),
        ("Biomarker_29", 1.00, 0.005, "NA", "False", ""),
        ("Biomarker_30", 0.95, 0.03, "NA", "False", ""),
        ("Biomarker_31", 0.91, 0.06, "NA", "False", ""),
        ("Biomarker_32", 0.65, 0.31, "NA", "False", ""),
        ("Biomarker_33", 0.62, 0.35, "NA", "False", ""),
        ("Biomarker_34", 0.42, 0.72, "NA", "False", ""),
    ]
    rows = []
    for fid, hr, negp, grp, cox_flag, lbl in pts:
        rows.append({
            "feature_id": fid,
            "x_val": round(math.log10(hr), 4),
            "y_val": round(10 ** (-negp), 6),
            "neg_log10_y": negp,
            "group": grp,
            "size_val": 48,
            "shape_flag": cox_flag,
            "label_text": lbl,
            "contrast": "MFS restaging urine proteins",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank02_plot102499.tsv", rows)


def gen_rank03_plot667():
    """Cell Metabolism 2025 (Fig 1l): PDL50-Exos vs PDL50-PBS boxed volcano."""
    rng = np.random.default_rng(667)
    labeled = [
        ("Mcm5", -7.1, 263.0, "Sig_Down (997)"),
        ("Ccnb1", -4.8, 245.0, "Sig_Down (997)"),
        ("Mki67", -5.6, 223.0, "Sig_Down (997)"),
        ("Bub1", -6.9, 86.0, "Sig_Down (997)"),
        ("Cdk1", -8.4, 46.0, "Sig_Down (997)"),
        ("Top2a", -6.5, 32.0, "Sig_Down (997)"),
        ("Pcna", -7.2, 16.0, "Sig_Down (997)"),
        ("Tp53", 5.0, 265.0, "Sig_Up (654)"),
        ("IL6", 4.0, 211.0, "Sig_Up (654)"),
        ("IL1a", 4.2, 155.0, "Sig_Up (654)"),
        ("Cdkn2a", 4.6, 106.0, "Sig_Up (654)"),
        ("S100a10", 4.1, 61.0, "Sig_Up (654)"),
        ("Cdkn1a", 5.8, 58.0, "Sig_Up (654)"),
        ("Ccng2", 7.6, 50.0, "Sig_Up (654)"),
    ]
    rows = []
    for fid, x, y, grp in labeled:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-min(y, 99)),
            "neg_log10_y": y,
            "group": grp,
            "size_val": 32,
            "shape_flag": "target_ring",
            "label_text": fid,
            "contrast": "PDL50-Exos vs PDL50-PBS",
            "exclusive_side": "normal",
        })
    # Generate dense volcano arms matching Fig 1l
    for i in range(1400):
        x = rng.normal(0, 1.95)
        base_y = (abs(x) ** 1.75) * rng.gamma(1.6, 12.0)
        y = min(305.0, max(0.05, base_y * rng.uniform(0.05, 1.35)))
        if abs(x) < 1.55:
            y = min(y, 225.0 * (abs(x) / 1.55) ** 2.2)
            grp = "NoDiff (12713)"
        elif y < 2.0:
            grp = "NoDiff (12713)"
        elif x <= -1.55:
            grp = "Sig_Down (997)"
        else:
            grp = "Sig_Up (654)"
        rows.append({
            "feature_id": f"Gene_{i}",
            "x_val": round(float(x), 3),
            "y_val": 10 ** (-min(float(y), 99)),
            "neg_log10_y": round(float(y), 3),
            "group": grp,
            "size_val": 20,
            "shape_flag": "normal",
            "label_text": "",
            "contrast": "PDL50-Exos vs PDL50-PBS",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank03_plot667.tsv", rows)


def gen_rank04_plot104632():
    """Molecular Cell 2025 (Fig 5f): AIFM1 interactome proteomics volcano."""
    rng = np.random.default_rng(104632)
    pts = [
        # MICOS complex (black)
        ("MIC60", -4.85, 1.26, "MICOS complex", ""),
        ("MIC19", -4.08, 1.20, "MICOS complex", ""),
        ("MIC25", -2.86, 0.93, "MICOS complex", ""),
        ("MIC27", -1.21, 0.85, "MICOS complex", ""),
        # SLC25 family and IMM transporter (pink)
        ("SLC25A10", -5.23, 2.52, "SLC25 family and IMM transporter", ""),
        ("SLC25A13", -5.16, 2.53, "SLC25 family and IMM transporter", ""),
        ("SLC25A1", -4.09, 1.94, "SLC25 family and IMM transporter", ""),
        ("SLC25A24", -3.93, 1.56, "SLC25 family and IMM transporter", ""),
        ("SLC25A5", -3.16, 1.47, "SLC25 family and IMM transporter", ""),
        ("SLC25A20", -2.99, 1.57, "SLC25 family and IMM transporter", ""),
        ("SLC25A6", -2.84, 1.44, "SLC25 family and IMM transporter", ""),
        ("SLC25A3", -3.06, 1.30, "SLC25 family and IMM transporter", ""),
        ("SLC25A15", -3.70, 1.27, "SLC25 family and IMM transporter", ""),
        ("SLC25A11", -4.11, 1.14, "SLC25 family and IMM transporter", ""),
        ("SLC25A12", -2.63, 1.13, "SLC25 family and IMM transporter", ""),
        ("SCP2", -2.68, 1.05, "SLC25 family and IMM transporter", ""),
        ("AK2", -1.94, 0.70, "SLC25 family and IMM transporter", "AK2"),
        # ATP synthase (purple)
        ("ATP5O", -2.51, 1.50, "ATP synthase", ""),
        ("ATP5L", -2.72, 1.48, "ATP synthase", ""),
        ("ATP5C1", -2.70, 1.37, "ATP synthase", ""),
        ("ATP5A1", -2.86, 1.22, "ATP synthase", ""),
        ("ATP5B", -1.67, 1.07, "ATP synthase", ""),
        ("ATP5F1", -4.06, 1.00, "ATP synthase", ""),
        ("ATP5H", -1.65, 0.87, "ATP synthase", ""),
        # Special labeled controls
        ("AIFM1", -0.11, 0.04, "Bait_AIFM1", "AIFM1"),
        ("MIA40", 1.71, 0.26, "Control_MIA40", "MIA40"),
    ]
    # Add other IMM hits (grey)
    grey_coords = [
        (-4.26, 2.83), (-4.16, 2.60), (-5.69, 1.44), (-3.82, 1.89), (-3.67, 1.84),
        (-3.50, 1.77), (-3.35, 1.74), (-2.79, 1.70), (-2.19, 1.69), (-3.97, 1.63),
        (-3.65, 1.47), (-3.59, 1.47), (-3.36, 1.34), (-3.15, 1.36), (-2.99, 1.36),
        (-2.22, 1.43), (-3.82, 1.38), (-3.42, 1.39), (-3.32, 1.23), (-3.07, 1.21),
        (-2.83, 1.25), (-2.55, 1.26), (-2.30, 1.22), (-1.88, 1.28), (-1.94, 1.18),
        (-3.63, 1.17), (-3.42, 1.02), (-3.30, 1.14), (-3.14, 0.96), (-3.19, 0.91),
        (-3.26, 0.85), (-2.93, 1.03), (-2.85, 1.04), (-2.70, 0.76), (-2.62, 0.94),
        (-2.60, 1.02), (-2.42, 0.97), (-2.38, 1.06), (-2.14, 1.05), (-1.66, 0.75),
        (-5.00, 0.70),
    ]
    for idx, (gx, gy) in enumerate(grey_coords):
        pts.append((f"IMM_hit_{idx+1}", gx, gy, "other IMM hits", ""))

    rows = []
    for fid, x, y, grp, lbl in pts:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": round(10 ** (-y), 5),
            "neg_log10_y": y,
            "group": grp,
            "size_val": 42,
            "shape_flag": "labeled" if lbl else "normal",
            "label_text": lbl,
            "contrast": "native interactome soluble vs membrane AIFM1",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank04_plot104632.tsv", rows)


def gen_rank05_plot128():
    """Nature 2025 (Fig 2b): T_pex vs T_mpc scRNA-seq volcano."""
    rng = np.random.default_rng(128)
    labeled = [
        ("Cdk1", -1.95, 92.0, "T_pex"),
        ("Clspn", -1.92, 88.5, "T_pex"),
        ("Fbxo5", -1.85, 81.0, "T_pex"),
        ("Cdkn2c", -1.32, 43.0, "T_pex"),
        ("Pdcd1", -1.02, 18.5, "T_pex"),
        ("Ikzf2", -0.82, 13.0, "T_pex"),
        ("Tox", -0.68, 8.8, "T_pex"),
        ("Ifit1bl1", 1.45, 31.5, "T_mpc"),
        ("Il7r", 1.15, 18.0, "T_mpc"),
        ("Id2", 0.82, 15.2, "T_mpc"),
        ("Ccr2", 0.68, 7.8, "T_mpc"),
        ("Sell", 0.74, 7.5, "T_mpc"),
    ]
    rows = []
    for fid, x, y, grp in labeled:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-min(y, 99)),
            "neg_log10_y": y,
            "group": grp,
            "size_val": 18,
            "shape_flag": "callout_box",
            "label_text": fid,
            "contrast": "T_mpc vs T_pex",
            "exclusive_side": "normal",
        })
    for i in range(1350):
        # Asymmetric U-shaped scRNA volcano curve matching Fig 2b
        if rng.random() < 0.58:
            x = -abs(rng.gamma(1.6, 0.52))
            y = (abs(x) ** 2.15) * rng.uniform(16.0, 34.0) + rng.exponential(2.5)
        else:
            x = abs(rng.gamma(1.3, 0.35))
            y = (abs(x) ** 2.25) * rng.uniform(14.0, 42.0) + rng.exponential(1.8)
        x = max(-2.85, min(2.4, float(x)))
        y = min(120.0, max(0.05, float(y)))
        if abs(x) < 0.585 or y < 1.3:
            grp = "NS"
            if abs(x) < 0.585:
                y = min(y, 23.0 * (abs(x) / 0.585) ** 1.9 + rng.uniform(0, 1.5))
        elif x <= -0.585:
            grp = "T_pex"
        else:
            grp = "T_mpc"
        rows.append({
            "feature_id": f"Gene_{i}",
            "x_val": round(x, 3),
            "y_val": 10 ** (-min(y, 99)),
            "neg_log10_y": round(y, 3),
            "group": grp,
            "size_val": 14,
            "shape_flag": "normal",
            "label_text": "",
            "contrast": "T_mpc vs T_pex",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank05_plot128.tsv", rows)


def gen_rank06_plot65267():
    """Microbiome 2023 (Fig 4d): Naive vs gd-/- Microbiota diamond marker volcano."""
    rng = np.random.default_rng(65267)
    diamonds = [
        ("Casp3", -1.98, 5.32, "Down_Diamond"),
        ("Phlpp1", -1.46, 4.72, "Down_Diamond"),
        ("Cfi", -3.12, 3.44, "Down_Diamond"),
        ("Cd4", -1.92, 3.58, "Down_Diamond"),
        ("H2-Eb1", -1.07, 3.33, "Down_Diamond"),
        ("Clec4a4", -2.58, 2.71, "Down_Diamond"),
        ("Ceacam1", 4.28, 6.68, "Up_Diamond"),
        ("Abcb1a", 4.82, 6.38, "Up_Diamond"),
        ("C2", 3.01, 4.85, "Up_Diamond"),
        ("Stat3", 0.95, 3.70, "Up_Diamond"),
        ("Rorc", 1.69, 3.98, "Up_Diamond"),
        ("Irf7", 3.25, 4.22, "Up_Diamond"),
        ("Nox1", 4.54, 4.35, "Up_Diamond"),
        ("Cd55", 2.88, 3.56, "Up_Diamond"),
        ("Btnl1", 1.60, 1.88, "Up_Diamond"),
        ("Cfd", 5.42, 2.33, "Up_Diamond"),
    ]
    rows = []
    for fid, x, y, grp in diamonds:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-y),
            "neg_log10_y": y,
            "group": grp,
            "size_val": 52,
            "shape_flag": "diamond",
            "label_text": fid,
            "contrast": "Navie vs. γδ-/- Microbiota",
            "exclusive_side": "normal",
        })
    for i in range(380):
        x = rng.normal(0.05, 0.95)
        y = (abs(x) ** 1.35) * rng.uniform(0.3, 2.4) + rng.exponential(0.35)
        y = min(6.1, max(0.02, float(y)))
        if y < 1.301:
            grp = "NS"
        elif x < 0:
            grp = "Down"
        else:
            grp = "Up"
        rows.append({
            "feature_id": f"NanoGene_{i}",
            "x_val": round(float(x), 3),
            "y_val": 10 ** (-y),
            "neg_log10_y": round(y, 3),
            "group": grp,
            "size_val": 22,
            "shape_flag": "circle",
            "label_text": "",
            "contrast": "Navie vs. γδ-/- Microbiota",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank06_plot65267.tsv", rows)


def gen_rank07_plot821():
    """Cancer Cell 2025 (Fig 2b): Classic EnhancedVolcano grid style (20285 variables)."""
    rng = np.random.default_rng(821)
    labeled = [
        ("Nek2", -0.63, 2.72, "down", 48),
        ("Ncaph", -0.54, 2.54, "down", 45),
        ("D17H6S56E-5", -0.50, 2.38, "down", 42),
        ("Cenpf", -0.57, 2.12, "down", 44),
        ("Adcyap1", -0.45, 2.02, "down", 42),
        ("Ccna2", -0.54, 1.88, "down", 42),
        ("Aspm", -0.61, 1.71, "down", 44),
        ("Cpa1", -0.42, 1.35, "down", 38),
        ("Amy2a5", -2.37, 0.74, "ns", 45),
        ("Amy2b", -1.18, 0.89, "ns", 45),
        ("Penk", 0.73, 2.13, "up", 46),
        ("Lypd8l", 0.67, 1.93, "up", 44),
        ("Adipoq", 1.02, 1.72, "up", 46),
        ("Scg2", 0.56, 1.68, "up", 40),
        ("Ifit1", 0.62, 1.56, "up", 40),
        ("Ptpro", 0.42, 1.34, "up", 36),
        ("Car3", 0.58, 1.15, "ns", 42),
        ("Il1a", 1.18, 0.76, "ns", 45),
        ("Ccl3", 1.51, 0.65, "ns", 45),
    ]
    rows = []
    for fid, x, y, grp, sz in labeled:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-y),
            "neg_log10_y": y,
            "group": grp,
            "size_val": sz,
            "shape_flag": "labeled",
            "label_text": fid,
            "contrast": "Colon treatment DEGs",
            "exclusive_side": "normal",
        })
    for i in range(1500):
        x = rng.normal(0, 0.24)
        y = (abs(x) ** 1.5) * rng.uniform(0.5, 4.2) + rng.exponential(0.28)
        y = min(2.4, max(0.01, float(y)))
        if y >= 1.301 and x <= -0.25:
            grp = "down"
        elif y >= 1.301 and x >= 0.25:
            grp = "up"
        else:
            grp = "ns"
        rows.append({
            "feature_id": f"Var_{i}",
            "x_val": round(float(x), 4),
            "y_val": 10 ** (-y),
            "neg_log10_y": round(y, 4),
            "group": grp,
            "size_val": 16,
            "shape_flag": "bg",
            "label_text": "",
            "contrast": "Colon treatment DEGs",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank07_plot821.tsv", rows)


def gen_rank08_plot20695():
    """Cell Reports 2024 (Fig 5c): Real author RNA-seq dataset from mazmanianlab/Griffiths_Yoo_et_al."""
    raw_path = ARCH_DIR / "plot_20695/author_TH_SI_volcano_data.tsv"
    highlight_genes = {"Hbegf", "Socs3", "Mcl1", "Klf2", "Rgs1", "Cebpb"}
    rows = []
    with raw_path.open("r", encoding="utf-8") as f:
        lines = [ln.rstrip("\r\n") for ln in f if ln.strip()]
    for ln in lines[1:]:
        parts = ln.split("\t")
        if len(parts) < 3:
            continue
        gene = parts[0].strip()
        try:
            lfc = float(parts[1])
            neg_log10_p = float(parts[2])
        except ValueError:
            continue
        is_sig = abs(lfc) >= 0.585 and neg_log10_p >= 1.30103
        if gene in highlight_genes:
            grp = "Highlight_IEG"
            lbl = gene
            shp = "highlight"
        elif is_sig:
            grp = "Significant_DEG"
            lbl = ""
            shp = "sig"
        else:
            grp = "NS"
            lbl = ""
            shp = "ns"
        rows.append({
            "feature_id": gene,
            "x_val": round(lfc, 5),
            "y_val": max(1e-99, 10 ** (-neg_log10_p)),
            "neg_log10_y": round(neg_log10_p, 5),
            "group": grp,
            "size_val": 36 if gene in highlight_genes else 24,
            "shape_flag": shp,
            "label_text": lbl,
            "contrast": "TH+ SI",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank08_plot20695.tsv", rows)


def gen_rank09_plot4246():
    """Nature Genetics 2025 (Fig 4a): Somatic mutation Bubble Volcano (ImmuneLENS)."""
    rng = np.random.default_rng(4246)
    labeled = [
        ("PIK3CA", -1.95, 12.3, 4200, "PIK3CA"),
        ("MAP3K1", -2.90, 7.65, 2200, "MAP3K1"),
        ("PTEN", -2.02, 6.20, 3100, "PTEN"),
        ("CDH1", -2.65, 5.02, 2100, "CDH1"),
        ("CBFB", -4.28, 4.92, 1600, "CBFB"),
        ("MUC16", 0.92, 6.32, 4800, "MUC16"),
        ("BAP1", 2.68, 5.05, 1800, "BAP1"),
        ("B2M", 3.38, 5.38, 1600, "B2M"),
        ("TP53_syn", -0.35, 3.30, 9500, ""),
        ("TTN_syn", -0.60, 2.15, 5200, ""),
    ]
    rows = []
    for fid, x, y, sz, lbl in labeled:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-y),
            "neg_log10_y": y,
            "group": "Cold" if x < 0 else "Hot",
            "size_val": sz,
            "shape_flag": "labeled" if lbl else "bubble",
            "label_text": lbl,
            "contrast": "Tumor infiltrating TCRA T cell fraction",
            "exclusive_side": "normal",
        })
    for i in range(165):
        x = rng.normal(0.0, 1.85)
        x = max(-5.95, min(5.1, float(x)))
        y = abs(rng.exponential(0.95)) + (0.35 if abs(x) > 1.5 else 0.0)
        y = min(3.85, max(0.05, float(y)))
        sz = int(rng.lognormal(6.8, 0.65))
        sz = max(450, min(4600, sz))
        rows.append({
            "feature_id": f"MutGene_{i}",
            "x_val": round(x, 3),
            "y_val": 10 ** (-y),
            "neg_log10_y": round(y, 3),
            "group": "Cold" if x < 0 else "Hot",
            "size_val": sz,
            "shape_flag": "bubble",
            "label_text": "",
            "contrast": "Tumor infiltrating TCRA T cell fraction",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank09_plot4246.tsv", rows)


def gen_rank10_plot91558():
    """Nature Genetics 2023 (Fig 4f): TOBIAS TF differential binding motif volcano."""
    rng = np.random.default_rng(91558)
    highlighted = [
        ("Cebp", -0.94, 205.0, "Lost", "Cebp"),
        ("Cebp-AP1", -0.67, 201.0, "Lost", "Cebp-AP1"),
        ("Nfil3", -0.73, 191.0, "Lost", "Nfil3"),
        ("Atf4", -0.68, 188.0, "Lost", "Atf4"),
        ("Lost_5", -0.61, 190.0, "Lost", ""),
        ("Lost_6", -0.69, 176.0, "Lost", ""),
        ("Lost_7", -0.26, 182.0, "Lost", ""),
        ("Lost_8", -0.26, 155.0, "Lost", ""),
        ("Lost_9", -0.16, 161.0, "Lost", ""),
        ("Lost_10", -0.15, 154.0, "Lost", ""),
        ("Lost_11", -0.13, 152.0, "Lost", ""),
        ("Lost_12", -0.13, 149.0, "Lost", ""),
        ("Lost_13", -0.16, 136.0, "Lost", ""),
        ("Lost_14", -0.11, 122.0, "Lost", ""),
        ("Lost_15", -0.13, 117.0, "Lost", ""),
        ("Lost_16", -0.12, 115.0, "Lost", ""),
        ("Lost_17", -0.14, 111.0, "Lost", ""),
        ("Lost_18", -0.12, 108.0, "Lost", ""),
        ("Lost_19", -0.13, 105.0, "Lost", ""),
        ("Lost_20", -0.11, 103.0, "Lost", ""),
        ("Runx", 0.25, 166.0, "Gained", "Runx"),
        ("Gata2", 0.30, 155.0, "Gained", "Gata2"),
        ("Gained_3", 0.23, 172.0, "Gained", ""),
        ("Gained_4", 0.24, 170.0, "Gained", ""),
        ("Gained_5", 0.22, 168.0, "Gained", ""),
        ("Gained_6", 0.20, 163.0, "Gained", ""),
        ("Gained_7", 0.30, 161.0, "Gained", ""),
        ("Gained_8", 0.26, 157.0, "Gained", ""),
        ("Gained_9", 0.17, 153.0, "Gained", ""),
        ("Gained_10", 0.24, 150.0, "Gained", ""),
        ("Gained_11", 0.21, 147.0, "Gained", ""),
        ("Gained_12", 0.19, 146.0, "Gained", ""),
        ("Gained_13", 0.20, 145.0, "Gained", ""),
        ("Gained_14", 0.17, 123.0, "Gained", ""),
        ("Gained_15", 0.16, 122.0, "Gained", ""),
        ("Gained_16", 0.18, 113.0, "Gained", ""),
        ("Gained_17", 0.18, 111.0, "Gained", ""),
        ("Gained_18", 0.18, 97.0, "Gained", ""),
        ("Gained_19", 0.17, 90.0, "Gained", ""),
    ]
    rows = []
    for fid, x, y, grp, lbl in highlighted:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-min(y, 99)),
            "neg_log10_y": y,
            "group": grp,
            "size_val": 52,
            "shape_flag": "highlight",
            "label_text": lbl,
            "contrast": "Brd9 knockout versus control",
            "exclusive_side": "normal",
        })
    # Narrow V-shaped background of ~280 motifs
    for i in range(280):
        side = -1 if rng.random() < 0.48 else 1
        y = rng.uniform(1.0, 142.0)
        x = side * ((y / 140.0) ** 1.35) * rng.uniform(0.05, 0.13) + rng.normal(0, 0.008)
        rows.append({
            "feature_id": f"Motif_{i}",
            "x_val": round(float(x), 4),
            "y_val": 10 ** (-min(float(y), 99)),
            "neg_log10_y": round(float(y), 3),
            "group": "Background",
            "size_val": 8,
            "shape_flag": "bg",
            "label_text": "",
            "contrast": "Brd9 knockout versus control",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank10_plot91558.tsv", rows)


def gen_rank11_plot102937():
    """Nature Communications 2025 (Fig 1a): q-HSC vs MLin-HSC DGE volcano."""
    rng = np.random.default_rng(102937)
    labeled = [
        ("Hlf", -1.45, 208.0, "q-HSC"),
        ("Kit", -0.58, 52.0, "q-HSC"),
        ("Procr", -0.05, 36.0, "NS"),
        ("Neo1", -0.22, 18.0, "NS"),
        ("Hoxb5", 0.08, 12.0, "NS"),
        ("Pdzk1ip1", -0.18, 2.5, "NS"),
        ("Cd244a", 0.15, 2.0, "NS"),
        ("Ly9", 0.02, 1.5, "NS"),
    ]
    rows = []
    for fid, x, y, grp in labeled:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-min(y, 99)),
            "neg_log10_y": y,
            "group": grp,
            "size_val": 24,
            "shape_flag": "labeled",
            "label_text": fid,
            "contrast": "q-HSC vs MLin-HSC",
            "exclusive_side": "normal",
        })
    for i in range(600):
        x = rng.normal(0, 0.55)
        x = max(-1.65, min(1.65, float(x)))
        y = (abs(x) ** 1.85) * rng.uniform(45.0, 135.0) + rng.exponential(4.0)
        y = min(232.0, max(0.2, float(y)))
        if y >= 32.0 and x <= -0.38:
            grp = "q-HSC"
        elif y >= 32.0 and x >= 0.38:
            grp = "MLin-HSC"
        else:
            grp = "NS"
        rows.append({
            "feature_id": f"HSC_Gene_{i}",
            "x_val": round(x, 3),
            "y_val": 10 ** (-min(y, 99)),
            "neg_log10_y": round(y, 3),
            "group": grp,
            "size_val": 20,
            "shape_flag": "normal",
            "label_text": "",
            "contrast": "q-HSC vs MLin-HSC",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank11_plot102937.tsv", rows)


def gen_rank12_plot28968_orftag():
    """Nature Methods 2024 (vloubiere/ORFtag_2024 volcanos_screens.R): ORFtag screen volcano."""
    rng = np.random.default_rng(28968)
    validated = [
        ("Kdm5b", 4.8, 265.0),
        ("Carm1", 4.1, 210.0),
        ("Zfp574", 3.6, 175.0),
        ("Smarcc1", 3.2, 138.0),
        ("Trim28", 2.7, 96.0),
        ("Dnmt1", 2.3, 62.0),
    ]
    rows = []
    for fid, x, y in validated:
        rows.append({
            "feature_id": fid,
            "x_val": x,
            "y_val": 10 ** (-min(y, 99)),
            "neg_log10_y": y,
            "group": "Validated",
            "size_val": 28,
            "shape_flag": "validated",
            "label_text": fid,
            "contrast": "Activator Screen",
            "exclusive_side": "normal",
        })
    for i in range(500):
        x = rng.normal(0.2, 1.35)
        y = (max(0.0, x) ** 2.1) * rng.uniform(5.0, 22.0) + rng.exponential(2.0)
        y = min(290.0, max(0.05, float(y)))
        grp = "Hit" if (x >= 1.0 and y >= 15.0) else "Background"
        rows.append({
            "feature_id": f"ORF_{i}",
            "x_val": round(float(x), 3),
            "y_val": 10 ** (-min(float(y), 99)),
            "neg_log10_y": round(float(y), 3),
            "group": grp,
            "size_val": 20,
            "shape_flag": "normal",
            "label_text": "",
            "contrast": "Activator Screen",
            "exclusive_side": "normal",
        })
    write_tsv(OUT_DIR / "rank12_plot28968_orftag.tsv", rows)


if __name__ == "__main__":
    gen_rank01_plot37292()
    gen_rank02_plot102499()
    gen_rank03_plot667()
    gen_rank04_plot104632()
    gen_rank05_plot128()
    gen_rank06_plot65267()
    gen_rank07_plot821()
    gen_rank08_plot20695()
    gen_rank09_plot4246()
    gen_rank10_plot91558()
    gen_rank11_plot102937()
    gen_rank12_plot28968_orftag()
    print("Generated all 12 standardized TSV datasets in", OUT_DIR)
