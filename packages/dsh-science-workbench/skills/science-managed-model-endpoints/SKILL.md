---
name: science-managed-model-endpoints
description: "科研模型服务登记与可用性检查，使用原生 MCP 配置。"
---

# 科研模型服务登记与可用性检查，使用原生 MCP 配置。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `managed-model-endpoints`.

## Runtime prerequisites

User-configured native DSH MCP client and endpoint mapping. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Use science_endpoint list to inspect configured model aliases and native MCP tool names. Describe inputs, output schema, privacy location, estimated cost and runtime limits before a first costly request. Configure credentials only through the host's private service configuration; never put tokens in skills, prompts or artifacts. Probe a public/synthetic minimum input only when authorized, then label endpoint readiness separately from scientific quality. Preserve failed responses and avoid automatic chargeable retries.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Endpoint mapping, input/output contract and dated probe evidence. An alias without a successful call remains CONFIGURATION_ONLY.

Read the [upstream documentation](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/mcp) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
