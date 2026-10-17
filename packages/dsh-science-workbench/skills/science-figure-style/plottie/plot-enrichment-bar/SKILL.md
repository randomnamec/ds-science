---
name: plot-enrichment-bar
description: >
  Publication-grade Enrichment Bar Plot skill (Spec v2.0.0) with 10 audited journal templates
  from Nature, Nature Genetics, Nature Biotechnology, Nature Communications, Cell Reports Medicine,
  Cell Reports Methods, Cell Discovery, and Genome Biology. Includes a single source-of-truth spec
  (`spec/templates.json`), shared column-alias auto-mapping (`spec/column_aliases.json`) across
  clusterProfiler, Metascape, Enrichr, DAVID, fgsea, IPA, and PROGENy/DoRothEA tables, sample-size
  & statistical guardrails, dual 1:1 Python + R engines, and interactive Web/Shiny adjustment studios.
---

# `plot-enrichment-bar` — Publication-Grade Enrichment Bar Plot Skill (v2.0.0)

## 1. Architecture Overview (Single Source of Truth)

```text
plot-enrichment-bar/
├── SKILL.md                             # Skill documentation & CLI/API usage guide
├── spec/
│   ├── templates.json                   # Single source of truth for 10 templates + provenance + defaults
│   └── column_aliases.json              # Shared column auto-mapper & guardrail thresholds (Python + R)
├── schemas/
│   └── enrichment_bar_data_contract.json # Formal JSON Schema for input tables & style overrides
├── datasets/
│   └── enrichment_bar_<id>.tsv          # 10 reconstructed pathway/GO enrichment datasets
├── python/
│   ├── enrichment_bar_engine.py         # Pure-numpy/matplotlib engine + standalone .py/.R generator
│   └── shiny_studio.py                  # Interactive Web Studio with Python ↔ R engine toggle
├── R/
│   ├── enrichment_bar_engine.R          # ggplot2 + ggtext + patchwork + ragg 1:1 engine
│   └── app.R                            # Native R Shiny + bslib adjustment studio
├── previews/
│   ├── enrichment_bar_<id>.png|.pdf|.svg # Python engine renders
│   ├── enrichment_bar_<id>_r.png        # R engine renders
│   └── enrichment_bar_<id>_compare.png  # 3-way visual audit (Original | Python | R)
└── tests/
    └── test_enrichment_bar_v2.py        # End-to-end automated test suite (Python + R + Studio API)
```

---

## 2. The 10 Audited Journal Templates (`spec/templates.json`)

> **Visual Audit Rule**: All reference figure `enrichment_bar` entries were visually inspected. Non-bar figures (`#10956` LC-MS pipeline schematic, `#5632` circular Nightingale plot, `#90033` & `#45367` GSEA running curves, `#80131` 6-panel conceptual schematic, `#25763` WGCNA heatmap, `#57326` UpSet matrix) were excluded and documented in `spec/templates.json -> selection_rule`.

| Template ID | Rank | 参考图编号 | Journal & Source Panel | Layout Mode | Visual Signature |
| :--- | :---: | :---: | :--- | :---: | :--- |
| `enrichment_bar_105687` | 1 | #105687 (2❤ / 61👁) | *Nature Genetics* (2025) Fig 5g | `cluster_bands` | 3-cluster GO bars with full-width pastel background bands & vertical *Klf4* dose strips |
| `enrichment_bar_324` | 2 | #324 (1❤ / 24👁) | *Nature Communications* (2025) Fig 6a | `gradient_bar` | GO (BP) gene-count bars with continuous pink–purple–blue significance gradient & inset colorbar |
| `enrichment_bar_101767` | 3 | #101767 (1❤ / 17👁) | *Nature Communications* (2023) Fig 3a | `grouped_bar` | Paired GSEA NES ratio horizontal bars (cyan vs coral) with reference line at NES = 1 |
| `enrichment_bar_8108` | 4 | #8108 (0❤ / 618👁) | *Nature* (2024) Fig 2h | `stacked_panels` | Two-panel stacked GO enrichment bars (cyan Group 2 & gold Group 3 synaptic pathways) |
| `enrichment_bar_83488` | 5 | #83488 (0❤ / 25👁) | *Cell Reports Methods* (2023) Fig 6d | `inline_facet` | 2×2 faceted module GO enrichment bars (`MG-M1..M4`) with inline text labels inside bars |
| `enrichment_bar_1234` | 6 | #1234 (0❤ / 16👁) | *Nature Biotechnology* (2025) Fig 3k | `single` | Minimalist *Nature Biotechnology* monochrome horizontal GO enrichment bar plot |
| `enrichment_bar_53567` | 7 | #53567 (0❤ / 11👁) | *Genome Biology* (2025) Fig 3f | `grouped_counts` | Three-cohort KEGG pathway bars with bar-tip gene counts & significance alpha fading |
| `enrichment_bar_81815` | 8 | #81815 (0❤ / 11👁) | *Cell Discovery* (2023) Fig 4g | `category_strips` | Four-cluster grouped bars with colored left functional category strip boxes & colored terms |
| `enrichment_bar_93929` | 9 | #93929 (0❤ / 9👁) | *Cell Reports Medicine* (2023) Fig 7a | `diverging` | Bidirectional butterfly GSEA NES diverging bars (crimson DLRS-low vs sky-blue DLRS-high) |
| `enrichment_bar_23542` | 10 | #23542 (0❤ / 6👁) | *Nature Genetics* (2024) Fig 5k | `diverging_spine` | Centered spine diverging GSEA hallmark bar plot ($-\log_{10}(Q) \times \Delta\text{NES}$ with black-edged bars) |

---

## 3. Data Contract & Upstream Pipeline Auto-Mapping

Both `python/enrichment_bar_engine.py` and `R/enrichment_bar_engine.R` read `spec/column_aliases.json` and auto-detect outputs from:
- **`clusterProfiler` (`enrichGO` / `enrichKEGG` / `compareCluster`)**: `Description`, `p.adjust`, `pvalue`, `Count`, `ONTOLOGY` / `Cluster`, `geneID`
- **`Metascape` / `Enrichr` / `DAVID`**: `Term` / `Description`, `LogP` / `Adjusted.P.value` / `FDR`, `Combined.Score` / `FoldEnrichment`
- **`fgsea` / `GSEA`**: `pathway`, `NES`, `padj`, `pval`, `size`, `leadingEdge`
- **`IPA` / `PROGENy` / `DoRothEA`**: `Ingenuity Canonical Pathways` / `pathway`, `zscore` / `score`, `neg_log10_p`

### Strict Validation & Statistical Guardrails
1. **No Positional Column Guessing**: If `term` or `x_val`/`p_val` cannot be mapped, both engines raise `DataContractError` with actionable guidance.
2. **Automatic $-\log_{10}(P)$ Conversion**: When a user table provides `p.adjust`/`FDR`/`pvalue` and the selected template plots $-\log_{10}(P)$, both engines automatically compute $-\log_{10}(P)$ with underflow clamp (`1e-300`).
3. **Sample-Size & Statistical Guardrails (`design_guardrail`)**:
   - `n_group1 < 2` or `n_group2 < 2` (`1 vs 1`): **`block`** — warns that ORA/GSEA P-values from un-replicated 1v1 comparisons are invalid and recommends rank-based fold-change GSEA or MA plots.
   - `n_group1 == 2` or `n_group2 == 2`: **`caution`** — warns of low statistical power.
   - Plotting raw `pvalue` without FDR correction or `< 3` terms: emits an explicit diagnostic warning.

---

## 4. Quick Start & CLI Usage

### 4.1 Render with Python Engine
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/enrichment_bar_engine.py \
  --input datasets/enrichment_bar_105687.tsv \
  --template enrichment_bar_105687 \
  --output-prefix my_enrichment_bar \
  --export-script my_enrichment_bar.R
```

### 4.2 Render with R Engine (`ggplot2` + `ragg`)
```bash
/Users/aya/miniconda3/bin/Rscript R/enrichment_bar_engine.R \
  --input datasets/enrichment_bar_105687.tsv \
  --template enrichment_bar_105687 \
  --output-prefix my_enrichment_bar_r
```

### 4.3 Verify All 10 Templates (3-Way Original | Python | R Comparison)
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/enrichment_bar_engine.py --verify-all --with-r
```

### 4.4 Launch Interactive Web Studio (Python + R Engine Toggle)
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/shiny_studio.py --port 8768
```
