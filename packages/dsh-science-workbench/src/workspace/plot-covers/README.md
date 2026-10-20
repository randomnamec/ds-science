# 图形调参封面

七张图片按图形类型 ID 命名，供 DSH 面板和独立 Shiny 首页使用。图片是手绘风格的图形示意，不能作为分析结果。使用指南的 `help-covers` 保留原图。

2026-10-20 使用内置 imagegen 生成。风格参考：`../help-covers/rnaseq.png`，只参考纸色、线条和配色。每张图片单独生成。

## Prompt set

Shared style: square scientific plot card cover. The input is a style reference only. Replace biological objects with the specified chart. Warm off-white paper, fine irregular charcoal ink contours, muted sage-green and gray fills, flat hand-drawn editorial style, generous whitespace. One centered chart; no title, watermark, DNA, cells or workflow icons. Scientific chart geometry must be immediately recognizable.

- `plot-volcano.png`: Volcano scatter plot, faint gray dots around zero near the bottom, significant sage and charcoal dots forming rising left/right arms. Dashed horizontal significance threshold, two dashed vertical fold-change thresholds. Axes `log2FC` and `-log10(p)`.
- `plot-pca.png`: PCA score plot, PC1/PC2 axes, three separated sample groups in sage, charcoal and gray-green. Equal-sized round sample dots and one dashed confidence ellipse per group. No connecting lines.
- `plot-heatmap.png`: Clustered expression heatmap with coherent blocks of sage, off-white, gray and charcoal square tiles. Hierarchical dendrograms above and left; slim column annotation strip and vertical color legend.
- `plot-gsea.png`: Three aligned GSEA panels: running enrichment curve starts at zero, peaks in the first third, then returns to zero; gene-hit barcode densely concentrated left; signed ranked-metric silhouette below. Fine axes and dashed zero baseline.
- `plot-enrichment-dot.png`: Enrichment dot plot with six categorical pathway rows A–F and Gene ratio horizontal axis. One bubble per row, varying radius and sage-to-charcoal color, with a three-circle size legend.
- `plot-enrichment-bar.png`: Six separated horizontal sage pathway bars A–F, aligned at zero, descending in length from top to bottom. Slightly irregular charcoal outlines, bottom axis `-log10(p)`.
- `plot-wgcna.png`: Gene co-expression network with three modules in sage, gray-green and charcoal. Small circular nodes, dense within-module edges, sparse between-module links and a larger hub node per module. No axes or labels.
