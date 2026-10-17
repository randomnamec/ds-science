---
name: plot-gsea
description: >
  Publication-grade GSEA (Gene Set Enrichment Analysis) plotting skill (Spec v2.0.0) with 10 audited
  journal templates from Nature, Nature Medicine, Nature Genetics, Nature Communications, Cancer Cell,
  and Cell Discovery. Supports both Format A (running enrichment curve + barcode + ranked metric tables)
  and Format B (fgsea / clusterProfiler / GSEA summary tables with automatic running-curve synthesis),
  dual 1:1 Python + R engines, statistical guardrails, and interactive Web/Shiny adjustment studios.
---

# `plot-gsea` — Publication-Grade GSEA Plotting Skill (v2.0.0)

## 1. Architecture Overview (Single Source of Truth)

```text
plot-gsea/
├── SKILL.md                       # Skill documentation & CLI/API usage guide
├── spec/
│   ├── templates.json             # Single source of truth for 10 templates + provenance + defaults
│   └── column_aliases.json        # Shared column auto-mapper & guardrail thresholds (Python + R)
├── schemas/
│   └── gsea_data_contract.json    # Formal JSON Schema for input tables & style overrides
├── datasets/
│   └── gsea_<id>.tsv              # 10 reconstructed GSEA running-curve & summary datasets
├── python/
│   ├── gsea_engine.py             # Pure-numpy/matplotlib engine + standalone .py/.R generator
│   └── shiny_studio.py            # Interactive Web Studio with Python ↔ R engine toggle
├── R/
│   ├── gsea_engine.R              # ggplot2 + ggtext + patchwork + ragg 1:1 engine
│   └── app.R                      # Native R Shiny + bslib adjustment studio
├── previews/
│   ├── gsea_<id>.png|.pdf|.svg    # Python engine renders
│   ├── gsea_<id>_r.png            # R engine renders
│   └── gsea_<id>_compare.png      # 3-way visual audit (Original | Python | R)
└── tests/
    └── test_gsea_v2.py            # End-to-end automated test suite (Python + R + Studio API)
```

---

## 2. The 10 Audited Journal Templates (`spec/templates.json`)

> **Visual Audit Rule**: All reference figure `gsea` entries were visually inspected. Mis-categorized / cross-category duplicates (`#103235` Cytoscape EnrichmentMap network, `#55261` 5-panel radar chart, `#101767` grouped bar plot already in `plot-enrichment-bar`, and `#22160` EnhancedVolcano + Cox forest composite) were excluded and documented in `spec/templates.json -> selection_rule`.

| Template ID | Rank | 参考图编号 | Journal & Source Panel | Layout Mode | Visual Signature |
| :--- | :---: | :---: | :--- | :---: | :--- |
| `gsea_2381` | 1 | #2381 (1❤ / 63👁) | *Nature Medicine* (2024) Fig 4b | `lollipop` | GSEA NES lollipop plot with continuous NES color scale & $P_{\text{adj}}$ dot size |
| `gsea_14000` | 2 | #14000 (1❤ / 38👁) | *Nature Genetics* (2024) Fig 2h | `dot_matrix` | Pre-ranked GSEA Hallmark dotplot matrix across pairwise comparisons |
| `gsea_126` | 3 | #126 (1❤ / 34👁) | *Nature* (2025) Fig 2e | `mirror_running` | Dual-signature mirror GSEA running enrichment plot with stick barcode & ranked strip |
| `gsea_72488` | 4 | #72488 (1❤ / 29👁) | *Cancer Cell* (2023) Fig 4f | `cleveland_dot` | Multi-cohort GSEA NES Cleveland dot plot with PD vs CR/PR shaded regions |
| `gsea_10763` | 5 | #10763 (0❤ / 445👁) | *Cancer Cell* (2024) Fig 4l | `diverging_bar` | Diverging horizontal GSEA NES bar plot with threshold regime colors |
| `gsea_8121` | 6 | #8121 (0❤ / 390👁) | *Nature* (2024) Fig 3a | `waterfall_scatter` | Ranked GSEA NES waterfall scatter plot with epigenetic GO pathway callouts |
| `gsea_23586` | 7 | #23586 (0❤ / 61👁) | *Nature Genetics* (2024) Fig 2d | `quadrant_bubble` | Bivariate 2D quadrant GSEA NES bubble plot (abundance NES vs dispersion NES) |
| `gsea_44807` | 8 | #44807 (0❤ / 37👁) | *Nature Communications* (2025) Fig 4d | `classic_running` | Classic 3-panel GSEA running enrichment curve with barcode rug & rank gradient strip |
| `gsea_101769` | 9 | #101769 (0❤ / 27👁) | *Nature Communications* (2023) Fig 5a | `diverging_bubble` | Diverging GSEA NES bubble plot with directional phenotype arrows |
| `gsea_28189` | 10 | #28189 (0❤ / 24👁) | *Cell Discovery* (2024) Fig 2c | `multi_running` | Multi-condition overlaid GSEA running enrichment score trajectory with directional arrows |

---

## 3. Data Contract & Dual-Mode Auto-Mapping

Both `python/gsea_engine.py` and `R/gsea_engine.R` read `spec/column_aliases.json` and automatically handle two input formats:
1. **Format A (Running Enrichment Curve / Ranked Gene Table)**:
   - `rank` (`rank`, `x`, `position`, `gene_rank`), `running_es` (`running_es`, `ES`, `RES`, `enrichment_score`), `hit` (`hit`, `in_pathway`, `barcode`), `metric` (`metric`, `log2FC`, `stat`), plus optional `pathway`, `nes`, `pval`, `fdr`.
2. **Format B (`clusterProfiler` / `fgsea` / `GSEA` Summary Table)**:
   - `pathway` (`Description`, `ID`, `pathway`, `Term`, `NAME`), `nes` (`NES`), `fdr` (`p.adjust`, `padj`, `FDR`, `qvalues`, `FDR q-val`), `pval` (`pvalue`, `pval`, `NOM p-val`), optional `size` / `Count` and `core_enrichment` / `leadingEdge`.
   - **Cross-Mode Adaptability**: If a user uploads a Format B summary table (`fgsea`/`clusterProfiler`) and picks a running-curve template (`classic_running`, `mirror_running`, `multi_running`), the engine automatically synthesizes a smooth, statistically consistent running ES trajectory peaking at the pathway's ES/NES with leading-edge barcode hits. Conversely, if a Format A running table is uploaded and a summary template (`lollipop`, `diverging_bar`) is chosen, pathway-level NES/FDR summaries are extracted automatically.

### Statistical Guardrails (`design_guardrail`)
- **`block`**: If `n_genes_ranked < 100` (GSEA requires a genome-scale ranked gene list, not a pre-filtered DEG subset).
- **`caution`**: If all pathways have `FDR > 0.25` (standard GSEA significance cutoff), or if `1 vs 1` un-replicated sample design is used with phenotype-permutation GSEA instead of pre-ranked log2FC GSEA.

---

## 4. Quick Start & CLI Usage

### 4.1 Render with Python Engine
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/gsea_engine.py \
  --input datasets/gsea_44807.tsv \
  --template gsea_44807 \
  --output-prefix my_gsea \
  --export-script my_gsea.R
```

### 4.2 Render with R Engine (`ggplot2` + `patchwork` + `ragg`)
```bash
/Users/aya/miniconda3/bin/Rscript R/gsea_engine.R \
  --input datasets/gsea_44807.tsv \
  --template gsea_44807 \
  --output-prefix my_gsea_r
```

### 4.3 Verify All 10 Templates (3-Way Original | Python | R Comparison)
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/gsea_engine.py --verify-all --with-r
```

### 4.4 Launch Interactive Web Studio (Python + R Engine Toggle)
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/shiny_studio.py --port 8770
```
