---
name: science-solublempnn
description: "SolubleMPNN 可溶蛋白背景下的序列设计与溶解性假设。"
---

# SolubleMPNN 可溶蛋白背景下的序列设计与溶解性假设。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `solublempnn`.

## Runtime prerequisites

ProteinMPNN soluble weights and validated structure. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Decide whether the target is a soluble domain or a membrane/complex-dependent protein before selecting soluble weights. Prepare backbone and fixed catalytic/interface positions. Record the exact soluble checkpoint, seeds and sampling temperature. Evaluate constraints, composition, hydrophobic patches and candidate diversity, then fold a shortlist when appropriate. Compare to the starting sequence and controls; use a validated assay plan for expression/solubility claims.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Backbone, fixed-position mask, candidate FASTA, sequence-quality checks and selected soluble checkpoint. The weight choice does not guarantee expression, solubility or activity.

Read the [upstream documentation](https://github.com/dauparas/ProteinMPNN) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
