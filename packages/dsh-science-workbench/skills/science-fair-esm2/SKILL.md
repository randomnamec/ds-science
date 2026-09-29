---
name: science-fair-esm2
description: "Meta fair-esm ESM-2 蛋白嵌入与掩码突变打分。"
---

# Meta fair-esm ESM-2 蛋白嵌入与掩码突变打分。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `fair-esm2`.

## Runtime prerequisites

fair-esm, PyTorch; CPU/GPU selected for checkpoint size. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Confirm the imported esm package is Meta fair-esm, not an incompatible namespace. Validate canonical protein sequences and position numbering. Select a checkpoint that fits memory. Preserve batch conversion, special-token handling and pooling rules. For mutation effects compare mutant versus wild-type logits at the masked position; distinguish masked-marginal and unmasked approximations. Keep train/test proteins or homolog clusters separate in downstream evaluation.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

FASTA identifiers, token/sequence embeddings or mutation table, pooling definition, checkpoint and control comparisons. Scores require task-specific calibration.

Read the [upstream documentation](https://github.com/facebookresearch/esm) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
