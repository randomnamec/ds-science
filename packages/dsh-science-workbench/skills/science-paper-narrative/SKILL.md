---
name: science-paper-narrative
description: "论文叙事：主张与图表、统计、原始证据逐项对应。"
---

# 论文叙事

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `paper-narrative`.

## Runtime prerequisites

Recorded analysis artifacts and scoped research question. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Build a claim-to-figure-to-source table before writing. Order results by the logical tests of the hypothesis, including negative and conflicting results. Link methods to exact executed analyses, report biological n and exclusions, and distinguish exploratory from prespecified analyses. Keep causal verbs proportional to the study design. Place limitations near the affected claims. Request an independent science_review of the text and underlying result tables before declaring the manuscript coherent.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Editable manuscript outline or draft, claim-evidence matrix, figure callouts and unresolved questions. Do not invent citations, experiments, ethics approvals or statistical outcomes.

Read the [upstream documentation](https://www.equator-network.org/) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
