---
name: science-chai1
description: "Chai-1 多分子复合物建模与结构置信度检查。"
---

# Chai-1 多分子复合物建模与结构置信度检查。

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `chai1`.

## Runtime prerequisites

GPU, chai-lab, licensed weights and inputs. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Create explicit protein/DNA/RNA/ligand entity definitions with stable chain IDs and chemically valid ligand identity. Validate the installed model's schema instead of translating another predictor's schema blindly. Record templates, MSA handling, constraints and seeds. Keep multiple diffusion samples; inspect clashes, inter-chain confidence and flexible regions. Reconcile residue indices before comparing to experimental restraints.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Versioned input, mmCIF structures, sample ranking, PAE/confidence arrays and restraints comparison. Do not treat a plausible interface as experimental binding.

Read the [upstream documentation](https://github.com/chaidiscovery/chai-lab) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
