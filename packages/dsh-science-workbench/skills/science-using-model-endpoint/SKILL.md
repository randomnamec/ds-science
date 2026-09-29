---
name: science-using-model-endpoint
description: "调用已配置科研模型端点并保存输入输出、费用与失败证据。"
---

# 调用已配置科研模型端点并保存输入输出、费用与失败证据。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `using-model-endpoint`.

## Runtime prerequisites

Configured science_endpoint mapping and approved plan. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Read science_endpoint list and inspect its input contract. Register each data input and confirm whether it may leave the machine. For expensive inference, prepare an approved plan with limits and stop conditions. Call the specific configured native MCP tool through science_endpoint once, retaining response/job identifiers. If asynchronous, collect the same job rather than resubmitting. Validate shape, units, sample identifiers and error fields before interpreting results.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Pinned input artifacts, endpoint/weight identity, native tool response, job/cost metadata when available and validation record. A successful transport is not a successful scientific prediction.

Read the [upstream documentation](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/mcp) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
