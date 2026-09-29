---
name: science-remote-compute-ssh
description: "SSH / Slurm 科研计算：提交、续查、取消和输出校验。"
---

# SSH / Slurm 科研计算

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `remote-compute-ssh`.

## Runtime prerequisites

User-configured SSH alias, remote workspace, optional Slurm. Availability must be checked in the current environment. Model weights and remote accounts are not bundled.

## Method

Use the existing SSH host alias and known-host policy. Capture remote hostname, environment and scheduler availability without exposing credentials. Prepare a batch script with resources, time limit, seed and unique output directory. Submit once, persist Slurm/job PID and submission output with science_remote_job; reconnect using that ID. Use scheduler status/accounting to distinguish completed, failed, pending and unknown. Fetch outputs and verify hashes. Request remote cancellation explicitly when needed and collect confirmation.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Batch script, remote identifier, scheduler state/accounting, stdout/stderr, environment and artifact checksums. A lost SSH connection does not mean the job stopped.

Read the [upstream documentation](https://slurm.schedmd.com/documentation.html) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
