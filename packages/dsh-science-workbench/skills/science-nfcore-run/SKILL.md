---
name: science-nfcore-run
description: "调用 Nextflow 执行固定版本的 nf-core 流程，保存实际命令与日志，监测本地/HPC 任务，并在核对缓存和任务状态后精确 resume。"
---

# Execute and recover nf-core work

Server upstream work defaults to nf-core with Docker. Use the [foreground remote entry point](../../docs/NFCORE_REMOTE.zh-CN.md) for an explicitly user-authorized nf-core/Docker workflow through DSH's permission-checked native terminal/jobs and the existing exact SSH alias. Preserve the authorized project, data destination and resource/cost scope; a prepared plan or `--execute` flag alone grants no permission. Missing native permission blocks launch. Do not use unrestricted shell/SSH/MCP to evade that restriction.

This standalone Docker route preserves frozen plans, signed software choices and controller/task evidence. It does not implement the Python/R ComputeService grant/permit or aggregate hard resource, filesystem or network isolation contract. If the project requires those hard guarantees and they cannot be demonstrated, report that affected execution UNSUPPORTED and retain the prepared files. Python/R jobs continue through ComputeService. Do not silently downgrade required enforcement because a Docker daemon is reachable.

Use the frozen run directory from `science-nfcore-prepare`. For existing runs, recover their directory, Nextflow run name/session, executor and task IDs before making a new plan. Read [commands and state handling](../science-nfcore/references/commands.md). The invocation helper is the `scripts/nfcore.py` resource of `science-nfcore`.

## Before submitting

Check Nextflow, nf-core/tools, the version-compatible Java runtime, selected container engine and actual executor. A binary's presence is not proof the Docker daemon or cluster account works. Use the pinned release's documentation for ARM64/container compatibility and resources. Record CPU/memory/time/storage limits and any institution profile/config revisions. Parameter schema validation is part of the helper's launch path and must pass before Nextflow is started.

With the [bundled Docker route](../../docs/NFCORE_DOCKER.zh-CN.md), these CLIs run in the versioned image; missing host installations are not a blocker when the container readiness check passes. Invoke `docker run --project PROJECT -- launch ... --execute` or the corresponding `resume`. The launcher reuses the plan's exact image ID and declared mounts, preserving directory paths. A different image, daemon, user or mount set needs a new plan. Do not auto-pull a mutable runtime tag during a recorded run. Keep Nextflow task/container requirements distinct from the controller image's architecture.

Confirm that the frozen plan and permitted data destination remain within the user's existing scope. `--expected-plan-sha256` prevents accidental execution of changed plan bytes; it is not an authorization token or proof of user approval. The helper does not replace DSH permissions or the project's budget controls. Its process timeout is not a cluster resource cap; the reviewed executor configuration must supply those limits.

## Submit once and retain ownership

Call `launch --run-dir DIR --expected-plan-sha256 HASH --execute` through a native terminal/background job in the general Science preset. Retain its host job ID and stable directory. The helper launches an argv array without a shell, fixes `-r` to the inspected commit, uses `-params-file` for parameters, and writes separate attempt-specific Nextflow logs, trace, report and timeline. Do not also submit the displayed command: that would duplicate the run. Do not use `nohup`, detached Python `Popen`, or Nextflow `-bg` to hide the workflow from its owner job.

For SSH/Slurm, prepare and validate paths on the execution host, using user-managed credentials. Track the launcher and scheduler IDs through native jobs plus `science_remote_job` when its approved scope applies. A local PID is not a Slurm job ID. The helper cannot authoritatively cancel, reconnect to or verify remote tasks on its own.

For SSH, use `nfcore remote run --ssh PI --project REMOTE_PROJECT -- <helper-command>`; Docker is always the execution route and preparation defaults to `--profile docker`. Explicit read roots are resolved on the server. `remote setup --execute` uploads only content-pinned helper files; it never installs Docker or pulls runtime images. Reuse an observed compatible runtime image with `--image`, then retain its immutable image ID in the frozen plan. Runtime bootstrap and signed software choices remain explicit real-user operations.

## Monitor, stop and resume

Use `status --run-dir DIR` and bounded log/trace inspection. A trace can contain failed attempts that were successfully retried; interpret the final process result and latest task outcomes separately from historical failures. If input data or frozen files changed, create a new prepared plan rather than quietly amending the old one.

For recovery, first establish whether the prior launcher or scheduler jobs are still active. An occupied/stale run lock is evidence requiring inspection, not permission to resubmit. After confirming the prior run stopped, use `resume --run-dir DIR --from-run EXACT_PRIOR_NAME --expected-plan-sha256 HASH --execute`. The helper requires a recorded prior name and retained `.nextflow/cache` plus work directory. It does not use bare `-resume` or automatically clean caches. Preserve the original launch directory; resume needs cache metadata and work products, not merely the published results folder.

Cancellation or timeout is reported as STOP_REQUESTED_STATE_UNKNOWN until actual executor state is checked. Do not imply that closing SSH or killing the controlling tool terminated remote jobs or containers. To resume such a run, supply the saved stop/accounting observation with `--prior-stop-evidence PATH` only after verifying it; the helper stores its hash and labels it as reported, not independently verified. For stale locks after a crash, verify the recorded hostname/PID and scheduler evidence before user-authorized removal of that exact lock; never delete the work/cache directories to resolve a lock.

The Docker adapter records the unique controller name in `.science-nfcore-runtime/dispatches/` and uses it as the container hostname. Cancellation requests stop only that owned controller; inspect task containers as well before claiming all work stopped. Never run global Docker cleanup to repair a single analysis, and retain the runtime image/cache needed by an unfinished plan.

## Complete the handoff

Register the frozen plan/inputs and each attempt's result JSON, trace, logs, resource reports, software-version files and selected outputs with `science_artifact`; connect their input IDs. Inspect expected outputs and invoke `science-nfcore-results`. Report execution, artifact completeness and scientific interpretation separately. This skill does not turn an exit code or nf-core's own tests into acceptance of the user's biological conclusion.

Use `nfcore remote collect --ssh PI --project REMOTE_PROJECT --run-dir RELATIVE_RUN --out NEW_LOCAL_DIRECTORY` for result recovery. It transfers published results and run metadata, dereferences only links inside the remote project, verifies every SHA-256 and writes a VERIFIED receipt only after successful SSH exit. Work/cache/raw-input directories stay remote. Use `--include results/SUBDIRECTORY` for selected outputs and `--allow-partial` only when deliberately collecting an incomplete run; partial recovery never establishes successful execution. A failed/interrupted transfer has no VERIFIED receipt and is retried into a new directory.
