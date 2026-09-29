---
name: science-borzoi
description: "Borzoi DNA 序列到功能轨道预测与变异效应比较。"
---

# Borzoi DNA 序列到功能轨道预测与变异效应比较。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `borzoi`.

## Runtime prerequisites

GPU, Borzoi implementation, matching reference assembly and track annotation. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Fix assembly, interval convention, strand, haplotype and reference sequence checksum before inference. Validate reference allele against FASTA; do not silently lift over or swap alleles. Build matched reference/alternative windows at the model's documented length; keep padding and reverse-complement handling identical. Map output bins and tracks to genomic coordinates and experimental labels. Compare signed effects with baseline variation rather than calling an arbitrary score pathogenic.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Interval manifest, reference/alternative sequences, selected track IDs, binned predictions, delta table and coordinate mapping. A model track effect is a hypothesis for functional validation.

Read the [upstream documentation](https://github.com/calico/borzoi) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
