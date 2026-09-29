---
name: science-diffdock
description: "DiffDock 蛋白配体姿态预测、配体准备和候选姿态复核。"
---

# DiffDock 蛋白配体姿态预测、配体准备和候选姿态复核。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `diffdock`.

## Runtime prerequisites

GPU, DiffDock and matching weights; prepared receptor/ligand. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Check receptor chain, missing residues, cofactors and pocket relevance. Preserve ligand stereochemistry, protonation and input conformer source. Save PDB and SDF/SMILES as input artifacts. Run the installed DiffDock interface with recorded seed, samples and model version. Rank predicted poses with model confidence but independently check steric clashes, pocket occupancy, contacts and ligand geometry. Compare a known binder or reference pose when available.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Ranked SDF poses, confidence scores, receptor preparation record, contact/clash assessment and exact command. Confidence is not binding affinity; negative predictions do not prove absence of binding.

Read the [upstream documentation](https://github.com/gcorso/DiffDock) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
