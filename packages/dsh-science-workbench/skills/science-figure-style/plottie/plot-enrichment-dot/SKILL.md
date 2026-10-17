---
name: plot-enrichment-dot
description: >
  Publication-grade Enrichment Dot / Bubble Plot skill (Spec v2.0.0) with 10 audited journal templates
  from Nature, Nature Genetics, Nature Communications, Cell, Cell Reports, Cell Reports Methods,
  Immunity, and Genome Biology. Includes a single source-of-truth spec (`spec/templates.json`),
  shared column-alias auto-mapping (`spec/column_aliases.json`) across clusterProfiler, gprofiler2,
  Metascape, DAVID, Enrichr, fgsea, and Seurat DotPlot tables (including automatic fraction parsing
  like `15/120`), statistical guardrails, dual 1:1 Python + R engines, and interactive adjustment studios.
---

# `plot-enrichment-dot` — Publication-Grade Enrichment Dot / Bubble Plot Skill (v2.0.0)

## 1. Architecture Overview (Single Source of Truth)

```text
plot-enrichment-dot/
├── SKILL.md                              # Skill documentation & CLI/API usage guide
├── spec/
│   ├── templates.json                    # Single source of truth for 10 templates + provenance + defaults
│   └── column_aliases.json               # Shared column auto-mapper & guardrail thresholds (Python + R)
├── schemas/
│   └── enrichment_dot_data_contract.json # Formal JSON Schema for input tables & style overrides
├── datasets/
│   └── enrichment_dot_<id>.tsv           # 10 reconstructed pathway/marker dot-plot datasets
├── python/
│   ├── enrichment_dot_engine.py          # Pure-numpy/matplotlib engine + standalone .py/.R generator
│   └── shiny_studio.py                   # Interactive Web Studio with Python ↔ R engine toggle
├── R/
│   ├── enrichment_dot_engine.R           # ggplot2 + ggtext + patchwork + ragg 1:1 engine
│   └── app.R                             # Native R Shiny + bslib adjustment studio
├── previews/
│   ├── enrichment_dot_<id>.png|.pdf|.svg # Python engine renders
│   ├── enrichment_dot_<id>_r.png         # R engine renders
│   └── enrichment_dot_<id>_compare.png   # 3-way visual audit (Original | Python | R)
└── tests/
    └── test_enrichment_dot_v2.py         # End-to-end automated test suite (Python + R + Studio API)
```

---

## 2. The 10 Audited Journal Templates (`spec/templates.json`)

> **Visual Audit Rule**: All reference figure `enrichment_dot` entries (plus `#52553`, a GO enrichment dot plot mis-filed under `volcano`) were visually audited. Non-enrichment-dot figures (`#79631` correlation matrix, `#103482` nanophotonics scatter, `#76511` 2D scatter, `#7350`/`#7362` clonal rank waterfalls, `#23492` schematic, `#14586` joint marginal scatter, `#60739` WNN UMAP, `#63532` world map) and duplicate-paper panels (`#6379`, `#102882`, `#62687`) were excluded and documented in `spec/templates.json -> selection_rule`.

| Template ID | Rank | 参考图编号 | Journal & Source Panel | Layout Mode | Visual Signature |
| :--- | :---: | :---: | :--- | :---: | :--- |
| `enrichment_dot_105832` | 1 | #105832 (18❤ / 1025👁) | *Nature Genetics* (2025) Fig 2c | `matrix` | Single-cell lineage marker dot matrix with dashed module boxes & cluster brackets |
| `enrichment_dot_52553` | 2 | #52553 (2❤ / 27👁) | *Cell Reports Methods* (2025) Fig 3f | `category_shape_matrix` | Multi-cell-type GO enrichment dot plot with BP/CC/MF shapes & FDR sizing |
| `enrichment_dot_3800` | 3 | #3800 (1❤ / 643👁) | *Nature* (2025) Fig 1f | `matrix` | Top-axis inhibitory cluster dot matrix with ZFIN GO functional category sidebar |
| `enrichment_dot_92510` | 4 | #92510 (1❤ / 17👁) | *Cell* (2023) Fig 6i | `matrix` | Horizontal oligodendrocyte subcluster × gene dot plot with black-outlined red gradient |
| `enrichment_dot_96217` | 5 | #96217 (0❤ / 24👁) | *Nature* (2023) Fig 4g | `matrix` | Airway cell-type × osmosensory ion channel diverging dot plot with italic gene labels |
| `enrichment_dot_102883` | 6 | #102883 (0❤ / 20👁) | *Immunity* (2025) Fig 4a | `multi_module` | Two-column longitudinal GSEA pathway dot plot grouped by functional modules |
| `enrichment_dot_62683` | 7 | #62683 (0❤ / 17👁) | *Nature* (2023) Fig 2b | `paired_clinical` | Clinical-pathological immune enrichment matrix with paired discrete colours & callouts |
| `enrichment_dot_103241` | 8 | #103241 (0❤ / 11👁) | *Nature Communications* (2025) Fig 3g | `continuous_x` | Genomic annotation Log Odds Ratio lollipop-dot plot with Depleted/Enriched split |
| `enrichment_dot_93567` | 9 | #93567 (0❤ / 9👁) | *Cell Reports* (2023) Fig 1b | `banded_matrix` | Mutational signature strand-asymmetry dot plot with COSMIC 6-class coloured column bands |
| `enrichment_dot_61257` | 10 | #61257 (0❤ / 7👁) | *Genome Biology* (2023) Fig 5d | `matrix` | Classic `clusterProfiler::compareCluster` GO enrichment dot plot (`qvalue` & `GeneRatio`) |

---

## 3. Data Contract & Upstream Pipeline Auto-Mapping

Both `python/enrichment_dot_engine.py` and `R/enrichment_dot_engine.R` read `spec/column_aliases.json` and auto-detect outputs from:
- **`clusterProfiler` (`enrichGO`, `enrichKEGG`, `compareCluster`)**: `Description`, `GeneRatio` (automatically parses fractions like `"15/120"` into `0.125`), `p.adjust` / `qvalue`, `Count`, `ONTOLOGY`, `Cluster`
- **`gprofiler2` / `Metascape` / `DAVID` / `Enrichr`**: `term_name` / `Term`, `RichFactor` / `FoldEnrichment`, `p_value` / `FDR`, `intersection_size`
- **`fgsea` / `GSEA`**: `pathway`, `NES`, `padj`, `size`
- **`Seurat::DotPlot` / `Scanpy` dot matrix**: `features.plot` / `gene`, `id` / `cluster`, `avg.exp.scaled`, `pct.exp`

### Strict Validation & Statistical Guardrails
1. **No Positional Column Guessing**: Raises `DataContractError` if `term` or required coordinate/color/size columns cannot be mapped.
2. **Fraction & $-\log_{10}(P)$ Parsing**: Automatically parses string ratios (`"18/150" -> 0.12`) and converts raw/adjusted P-values when needed.
3. **Sample-Size & Statistical Guardrails (`design_guardrail`)**:
   - Warns when raw unadjusted `pvalue` is plotted without multiple-testing correction (`p.adjust`/`FDR`), or when the input gene set has `< 5` genes.

---

## 4. Quick Start & CLI Usage

### 4.1 Render with Python Engine
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/enrichment_dot_engine.py \
  --input datasets/enrichment_dot_105832.tsv \
  --template enrichment_dot_105832 \
  --output-prefix my_enrichment_dot \
  --export-script my_enrichment_dot.R
```

### 4.2 Render with R Engine (`ggplot2` + `ragg`)
```bash
/Users/aya/miniconda3/bin/Rscript R/enrichment_dot_engine.R \
  --input datasets/enrichment_dot_105832.tsv \
  --template enrichment_dot_105832 \
  --output-prefix my_enrichment_dot_r
```

### 4.3 Verify All 10 Templates (3-Way Original | Python | R Comparison)
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/enrichment_dot_engine.py --verify-all --with-r
```

### 4.4 Launch Interactive Web Studio (Python + R Engine Toggle)
```bash
PYTHONPATH="/Volumes/Elements/SynologyDrive/SynologyDrive/codex/ds_sci/plottie_archive/_pylib" \
  /opt/homebrew/bin/python3 python/shiny_studio.py --port 8769
```
