---
name: science-product-self-knowledge
description: "Science 插件功能、限制、任务状态及科研工作区操作。"
---

# Science 插件功能、限制、任务状态及科研工作区操作。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `product-self-knowledge`.

## Runtime prerequisites

Science preset. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Read science_status for actual policy and saved records. Core workflow: discover a skill, capture inputs, record a plan when useful, science_run, collect the native job, inspect artifacts, then review. Use /science?session=<current-session-id> through the authenticated host for versions, annotations and approvals. Run science-workbench doctor for executable readiness. Distinguish adapters, installed environments, completed computation and independent scientific validation.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

A concrete next action and accurate status. The plugin does not bundle model weights, a full molecular editor, remote infrastructure or a guarantee of biological correctness.

Read the [upstream documentation](https://github.com/deepseek-ai/deepseek-harness) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
