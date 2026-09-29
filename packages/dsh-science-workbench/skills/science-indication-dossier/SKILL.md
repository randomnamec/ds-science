---
name: science-indication-dossier
description: "靶点或适应证研究档案：机制、遗传、药理、临床与证据冲突。"
---

# 靶点或适应证研究档案

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `indication-dossier`.

## Runtime prerequisites

Public connectors and explicit disease/target scope. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Normalize target, disease, species and intervention class. Build separate evidence tables for human genetics, expression, perturbation, compounds and registered trials. Use genes_ontologies, human_genetics, chembl, clinical_trials and pubmed as relevant. Distinguish association from perturbational causality and trial registration from efficacy results. Record contradictory/null findings, population limits, tissue exposure and comparator context. Prioritize experiments that can falsify the proposed mechanism.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Claim-evidence matrix with source artifact IDs, unresolved gaps, development hypotheses and a bounded next-study proposal. This is research synthesis, not patient-specific treatment advice.

Read the [upstream documentation](https://platform.opentargets.org/) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
