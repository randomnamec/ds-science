---
name: science-skill-creator
description: "把验证过的科研流程写成可发现、可复用的 DSH skill。"
---

# 把验证过的科研流程写成可发现、可复用的 DSH skill。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `skill-creator`.

## Runtime prerequisites

A concrete repeated workflow and its validation evidence. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Choose a narrow kebab-case name and a description that routes the right tasks. Write only decisions that improve execution: required data semantics, method choices, checks, failure modes and output contract. Keep the main SKILL.md short; link detailed references and tested helper scripts. Do not embed secrets or turn one study's thresholds into universal rules. Use native DSH skill discovery and register the directory; test discovery on relevant and irrelevant prompts before reuse.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

SKILL.md with name/description frontmatter, necessary resources, provenance notes and a small invocation check. A generated skill is not trusted merely because it parses.

Read the [upstream documentation](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/skill) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
