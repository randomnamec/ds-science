---
name: science-proteinmpnn
description: "ProteinMPNN 固定骨架的蛋白序列设计。"
---

# ProteinMPNN 固定骨架的蛋白序列设计。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `proteinmpnn`.

## Runtime prerequisites

ProteinMPNN runtime and weights; validated backbone. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Check chain IDs, missing backbone atoms and residue numbering. Define designable positions, fixed motifs, chain ties and amino-acid exclusions explicitly. Record temperatures, seeds, checkpoint and number of samples. Generate a small batch first, verify fixed-position and symmetry constraints, and compute diversity/composition before selecting candidates. Fold a representative shortlist when authorized and compare to the target backbone.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Backbone, design constraints, FASTA sequences, score/diversity table and validation results. A high model score is not proof of stability or activity.

Read the [upstream documentation](https://github.com/dauparas/ProteinMPNN) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
