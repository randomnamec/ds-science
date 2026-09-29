---
name: science-self-awareness
description: "科研任务自检：证据、假设、待验证项和能力边界。"
---

# 科研任务自检

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `self-awareness`.

## Runtime prerequisites

Current project records. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Before presenting a conclusion, separate what was requested, inferred, executed and independently checked. Inspect actual run/error records and source availability. Mark fixture results, unrun models, binary artifacts not inspected and missing controls explicitly. If a method or environment is unavailable, show the exact missing prerequisite and proceed with useful independent work. Keep the researcher's scope and existing authorization; do not turn every uncertainty into an approval gate.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

A concise evidence-bounded status with completed outputs and the next unresolved scientific decision.

Read the [upstream documentation](https://github.com/deepseek-ai/deepseek-harness) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
