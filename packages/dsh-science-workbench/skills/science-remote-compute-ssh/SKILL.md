---
name: science-remote-compute-ssh
description: "SSH / Slurm 科研计算：提交、续查、取消和输出校验。"
---

# SSH / Slurm 科研计算

This procedure is an original adaptation for DeepSeek Harness. Source capability label: `remote-compute-ssh`.

## Runtime prerequisites

An existing local SSH alias (for example `PI`), a known host key, and an ordinary Linux account with Python >=3.9. Supervised SSH execution needs Bubblewrap, user systemd, lingering and delegated CPU/memory controls. Other hosts remain unavailable until these capabilities are configured. Slurm uses a separately configured site policy.

## Method

Start with `science_compute_backend_list`. If no matching backend exists, call `science_compute_backend_register` with the exact existing local alias. Do not rename `PI` to `pi-ssh` or assume a lowercased alias is equivalent. Return the workbench link. The authenticated Science setup card imports nonsecret configuration references, preserves strict known-host checks, connects through local OpenSSH, deploys the packaged runner in the remote user's private directory, and grants one hour of connect/probe access. The plugin never needs the SSH private key body. This reuses local credentials; it does not copy them into a model runtime.

The operator can also run `science-workbench compute-ssh-setup --alias PI --state-root /absolute/private/science-state --project-root /absolute/project --connect-and-install` when that state directory is not owned by a running host. Never open a second writer against the desktop's live Store. Retry failed setup through the same request; its backend and permit key are retained.

Use `science_compute_grant_request` for the exact project, input/output scope, resources and operations; setup does not grant execution. Use the remote backend ID in `science_software_check`, `science_run` or `science_compute_job_plan`. The trusted user reviews exact outgoing payload classification/upload and fixed code versions. Preserve software version decisions and fail honestly on missing enforcement. Submit once with `science_compute_job_submit`, persist its returned ID, then use the managed status/logs/cancel/collect/reconcile tools. Cancellation must be confirmed and collected bytes must match hashes. `science_remote_job` is only a historical record, not an executor or a substitute for an admitted job.

Use native skills for method discovery, `science_artifact` to pin inputs, `science_run` for Python/R cells, and native jobs to collect long computation. Record a plan when work has multiple dependent stages or meaningful compute cost. Keep exact code and parameters with output versions.

## Deliverable and interpretation

Batch script, remote identifier, scheduler state/accounting, stdout/stderr, environment and artifact checksums. A lost SSH connection does not mean the job stopped.

Read the [upstream documentation](https://slurm.schedmd.com/documentation.html) for the installed version before using a changing model/CLI interface. Capture the actual version and command in the run record; never present this guide as evidence that inference has run.
