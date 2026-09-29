---
name: science-boltz
description: "Boltz 结构及蛋白配体复合物预测，区分置信度和亲和力输出。"
---

# Boltz 结构及蛋白配体复合物预测，区分置信度和亲和力输出。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `boltz`.

## Runtime prerequisites

GPU, versioned Boltz package and weights. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Resolve protein chains, ligand stereochemistry/protonation, nucleic acids and covalent bonds before constructing the model input. Preserve YAML and its resolved entity table. Record MSA provenance and seeds. Use the installed version's input schema and CLI help. Compare several samples using interface confidence and clashes, retaining the full ranking. Label affinity heads, transformations and units according to the exact model version; a docking or confidence score is not a measured Kd.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Input YAML, structure ensemble, confidence tables, affinity fields if supported, model version, seed and failure log. Keep alternative poses and unresolved chemical identities visible.

Read the [upstream documentation](https://github.com/jwohlwend/boltz) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
