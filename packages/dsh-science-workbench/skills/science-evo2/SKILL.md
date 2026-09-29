---
name: science-evo2
description: "Evo 2 DNA 语言模型打分、嵌入与序列比较。"
---

# Evo 2 DNA 语言模型打分、嵌入与序列比较。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `evo2`.

## Runtime prerequisites

Compatible GPU, Evo 2 package and explicit weight variant. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Define the biological question before scoring: sequence likelihood, variant contrast or embedding. Record organism, reference assembly, strand, tokenization and sequence window. Ensure reference and alternative examples differ only at the intended change and account for length-dependent likelihood. Batch by actual context/memory limits; probe a short sequence first. Record precision, checkpoint, seed and aggregation. Use a matched background and holdout design before claiming biological discrimination.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Sequence manifest, per-token/sequence scores with aggregation, matched controls and checkpoint. Likelihood is not pathogenicity, fitness or experimental function.

Read the [upstream documentation](https://github.com/ArcInstitute/evo2) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
