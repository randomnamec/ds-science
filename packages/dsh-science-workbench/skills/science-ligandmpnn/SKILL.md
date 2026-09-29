---
name: science-ligandmpnn
description: "LigandMPNN 结合配体环境的蛋白序列设计。"
---

# LigandMPNN 结合配体环境的蛋白序列设计。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `ligandmpnn`.

## Runtime prerequisites

LigandMPNN implementation/weights; prepared structure. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Validate backbone, chain/residue mapping, heteroatoms and ligand coordinates before design. Explicitly mark fixed catalytic residues, allowed design positions, disulfides and symmetry constraints. Record temperature, sequence count and seed. Compare ligand-aware and baseline designs when useful. Check amino-acid composition, sequence diversity and preservation of fixed residues before folding or docking candidates. Keep model score and experimental objectives distinct.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Structure input, design mask, FASTA candidates, score table, constraint checks and shortlist rationale. Design likelihood does not establish affinity or expression.

Read the [upstream documentation](https://github.com/dauparas/LigandMPNN) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
