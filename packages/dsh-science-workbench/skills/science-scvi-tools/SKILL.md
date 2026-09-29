---
name: science-scvi-tools
description: "scVI/scANVI 单细胞建模、批次校正与标签转移。"
---

# scVI/scANVI 单细胞建模、批次校正与标签转移。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `scvi-tools`.

## Runtime prerequisites

scvi-tools, AnnData/Scanpy; counts and batch metadata. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Verify integer raw counts, unique feature IDs and sample/donor fields; do not train a count model on log-normalized values. Preserve raw counts and register the selected layer explicitly. Define batch covariates without regressing away the biology of interest. Split evaluation by donor or study, record seeds and training settings, and inspect convergence. Compare biological conservation, batch mixing and label uncertainty. Use biological replicates for downstream differential analyses.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Saved model, AnnData with latent representation, preprocessing/train config, convergence plots and replicate-aware validation. Integration quality is a tradeoff, not a single UMAP judgment.

Read the [upstream documentation](https://docs.scvi-tools.org/) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
