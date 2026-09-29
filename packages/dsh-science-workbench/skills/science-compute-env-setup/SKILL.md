---
name: science-compute-env-setup
description: "科研 Python/R 环境诊断、依赖隔离和运行环境记录。"
---

# 科研 Python/R 环境诊断、依赖隔离和运行环境记录。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `compute-env-setup`.

## Runtime prerequisites

Local Python/R; optional isolated environment manager. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Start with science_status and science-workbench doctor. Check executable paths, package versions, architecture and GPU visibility. Run minimal import/serialization probes before loading data. Use an isolated environment for incompatible model stacks; preserve the existing project environment. Set python/r executable paths in the bundle service config, then reset the kernel. Record resolved dependencies and hardware with the run; never put credentials in commands or environment snapshots.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Environment manifest, successful minimal probe, dependency lock where available and explicit unavailable components. An import test does not establish model accuracy.

Read the [upstream documentation](https://docs.python.org/3/library/venv.html) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
