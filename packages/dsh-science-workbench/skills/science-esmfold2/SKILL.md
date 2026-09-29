---
name: science-esmfold2
description: "Biohub ESMFold2 多分子结构预测；勿与 fair-esm 的旧 ESMFold 混用。"
---

# Biohub ESMFold2 多分子结构预测；勿与 fair-esm 的旧 ESMFold 混用。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `esmfold2`.

## Runtime prerequisites

Compatible Biohub esm/transformers, GPU and ESMFold2 weights. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Inspect the installed Biohub API and weight identifiers before preparing typed entities. Keep this environment separate from fair-esm2 because the import namespace may overlap. Validate sequences and ligand inputs, select full/fast mode only when supported by the installed release, and record MSA/template choices. Preserve each diffusion sample and its confidence arrays. Compare chain-level and interface confidence rather than using one aggregate score.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Input entities, weight revision, structure ensemble, pLDDT/PAE/interface metrics and environment manifest. If the upstream implementation is unavailable, report NOT_RUN and use another explicitly selected predictor.

Read the [upstream documentation](https://github.com/Biohub/esm) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
