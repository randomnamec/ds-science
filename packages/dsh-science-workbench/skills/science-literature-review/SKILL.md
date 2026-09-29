---
name: science-literature-review
description: "文献检索、滚雪球追踪、证据分级与可追溯综合。"
---

# 文献检索、滚雪球追踪、证据分级与可追溯综合。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `literature-review`.

## Runtime prerequisites

Public literature connectors; full text when available. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Define question, scope, time window and inclusion/exclusion rules. Search PubMed and Europe PMC with saved exact queries; record dates and counts. Screen title/abstract separately from full text. Deduplicate DOI/PMID, retain retractions/corrections and label preprints. Follow backward/forward citations where supported and log each addition. Extract model, sample, perturbation, comparator, effect, uncertainty and limitations into a source-linked table. Do not upgrade an abstract into full-text evidence.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Search log, screening decisions, evidence table, source-linked synthesis and missing-access list. State whether the process qualifies as systematic or is an exploratory review.

Read the [upstream documentation](https://europepmc.org/RestfulWebService) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
