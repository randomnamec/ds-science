---
name: science-remote-compute-modal
description: "Modal 云端 GPU 运行、费用边界、产物回收与停止。"
---

# Modal 云端 GPU 运行、费用边界、产物回收与停止。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `remote-compute-modal`.

## Runtime prerequisites

User-owned Modal account/CLI; approved compute plan. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Prepare an explicit job script, pinned environment/image, GPU type, timeout and output volume before submission. Use an approved science_plan for chargeable work. Prefer detached execution with a persisted call ID. Record it with science_remote_job and store submission/status logs as artifacts. Poll the existing call rather than submitting duplicates. Download outputs and compare checksums. Cancellation must reach the remote platform and be confirmed by its status; stopping a local tool is insufficient.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Remote call ID, image/config, status evidence, usage evidence when available and collected output artifacts. The workbench ledger records observations; Modal controls the remote process.

Read the [upstream documentation](https://modal.com/docs/guide) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
