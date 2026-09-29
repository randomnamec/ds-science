---
name: science-scgpt
description: "scGPT 单细胞基础模型：词表、预处理、嵌入和外推检查。"
---

# scGPT 单细胞基础模型

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `scgpt`.

## Runtime prerequisites

scGPT runtime, matching vocabulary and permitted checkpoint. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Record assay, species, count source, gene identifiers and batch/biological replicate fields. Match gene symbols to the checkpoint vocabulary and report coverage before inference. Use checkpoint-compatible normalization, binning and token rules; retain raw counts in a separate layer. Separate training, reference and evaluation donors to prevent leakage. Compare embeddings/annotations with a simpler baseline and known markers. Assess rare populations and batch effects independently.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

AnnData input/version, vocabulary coverage, preprocessing config, embeddings/predictions, donor-level evaluation and checkpoint conditions. Embedding separation alone is not biological validation.

Read the [upstream documentation](https://github.com/bowang-lab/scGPT) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
