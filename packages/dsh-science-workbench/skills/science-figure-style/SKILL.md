---
name: science-figure-style
description: "科研作图风格：颜色、字体、误差线、单位与可读性。"
---

# 科研作图风格

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `figure-style`.

## Runtime prerequisites

Matplotlib or R graphics. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Use the target journal or researcher's conventions when supplied. Define a small style configuration for fonts, line weights, colorblind-readable colors and physical dimensions. Display raw biological replicates where feasible; explicitly define error bars and n. Use logarithmic axes only with interpretable zero handling. Keep statistical annotations linked to the recorded test and multiple-testing correction. Verify labels and accessibility in the rendered export.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Reusable style settings, editable plot source, data table and rendered preview. Styling must not hide outliers or alter the underlying analysis.

Read the [upstream documentation](https://matplotlib.org/stable/users/explain/customizing.html) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
