#!/usr/bin/env python3
"""Synthetic demo table for template volcano_65487 (BMC Medicine 2023 Fig 5a).

Written in raw edgeR topTags format (genes / logFC / logCPM / PValue / FDR) on purpose,
so the demo also exercises the upstream-format path of the DataContract loader.
Point counts / ranges approximate the published panel (no author data available).
"""
from pathlib import Path
import numpy as np

rng = np.random.default_rng(65487)
rows = []

def add(n, side):
    for _ in range(n):
        if side == "ns":
            x = rng.normal(0, 0.28)
            y = abs(rng.normal(0, 0.45))
        else:
            mag = 0.6 + rng.gamma(1.8, 0.55)
            if rng.random() < 0.025:
                mag = rng.uniform(4.0, 9.8)
            x = mag if side == "up" else -mag
            base = 1.4 + rng.gamma(1.3, 9.0) * (0.55 + 0.18 * min(mag, 4))
            if rng.random() < 0.012:
                base = rng.uniform(70, 208)
            y = min(base, 209)
        rows.append((x, y))

add(1450, "up")
add(1050, "down")
add(2600, "ns")

out = Path(__file__).with_name("plot65487.tsv")
with out.open("w") as fh:
    fh.write("genes\tlogFC\tlogCPM\tPValue\tFDR\n")
    for i, (x, y) in enumerate(rows):
        fdr = 10 ** (-y)
        p = max(fdr / 3.0, 1e-300)
        fh.write(f"GENE{i+1:05d}\t{x:.4f}\t{rng.uniform(1, 9):.3f}\t{p:.4e}\t{min(fdr, 1.0):.4e}\n")
print("wrote", out, len(rows), "rows")
