---
name: science-openfold3
description: "OpenFold3 生物分子复合物结构预测与方法比较。"
---

# OpenFold3 生物分子复合物结构预测与方法比较。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `openfold3`.

## Runtime prerequisites

OpenFold3-compatible runtime, GPU, weight access and matching preprocessing. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Check the official installed release, supported entity types and weight conditions before creating model inputs. Preserve sequence/ligand identity, templates, MSA and input transformations. Estimate memory using a small representative case, and select remote execution only under the user's approved plan. Keep seeds, samples and failed cases. Compare confidence, clashes and experimentally constrained regions; distinguish model agreement from independent experimental confirmation.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Versioned input, mmCIF/PDB outputs, confidence arrays, runtime manifest and comparison table. Missing runtime or weights means NOT_RUN, not a substituted prediction.

Read the [upstream documentation](https://github.com/aqlaboratory/openfold-3) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
