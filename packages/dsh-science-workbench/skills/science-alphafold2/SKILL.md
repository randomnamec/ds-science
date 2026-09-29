---
name: science-alphafold2
description: "AlphaFold2 / ColabFold 蛋白结构预测；单体、多聚体和 MSA 质量核查。"
---

# AlphaFold2 / ColabFold 蛋白结构预测；单体、多聚体和 MSA 质量核查。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `alphafold2`.

## Runtime prerequisites

GPU, ColabFold, locally permitted sequence/MSA service. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Validate FASTA alphabet, chain boundaries, residue counts and known domains. Record whether sequences may leave the machine for an MSA service. Prefer an experimental structure from structures_interactions before predicting one. Select monomer/multimer deliberately, preserve MSA, template cutoff, model variant, seed and relaxation settings. Run a small representative sequence before a batch. Inspect per-residue pLDDT and inter-chain PAE; distinguish local fold confidence from interface confidence.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

FASTA, MSA manifest, PDB/mmCIF, PAE and pLDDT arrays, model/weights identifiers, exact command and comparison to experiment. Do not infer binding or function from a confident fold.

Read the [upstream documentation](https://github.com/sokrypton/ColabFold) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
