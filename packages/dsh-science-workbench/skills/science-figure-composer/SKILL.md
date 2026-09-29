---
name: science-figure-composer
description: "科研多面板图排版、源文件拼装与图注一致性核查。"
---

# 科研多面板图排版、源文件拼装与图注一致性核查。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `figure-composer`.

## Runtime prerequisites

Matplotlib/R graphics or another native editable figure tool. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Start from the target panel order, page dimensions and the scientific claim of each panel. Register source data and plot scripts. Compose panels from vector/text objects where possible; retain underlying panels independently. Align baselines, axis labels and legends, and keep scale/unit conventions explicit. Check cropped labels, panel letters, missing control groups and whether captions match the displayed statistics. Review a rendered export at intended print size.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Editable composition, panel source files, print-ready PDF/SVG or requested raster, legend and provenance. Imported raster panels remain raster and must be labeled as such.

Read the [upstream documentation](https://matplotlib.org/stable/users/explain/figure/) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
