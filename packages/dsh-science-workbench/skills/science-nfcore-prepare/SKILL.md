---
name: science-nfcore-prepare
description: "为选定 nf-core pipeline 准备样本表、参考基因组、参数和执行计划；检查技术重复、配对关系与版本 schema，生成可追溯的运行包。"
---

# Prepare a defensible nf-core run

Recover the scientific objective, source files, chosen pipeline and any existing plan before preparing new files. If no pipeline was chosen, use `science-nfcore` first. Use the helper in that skill's `scripts/nfcore.py`; its location follows the native skill resource base.

For the Docker route, use `docker run --project PROJECT -- <helper-command>` from the [Docker guide](../../docs/NFCORE_DOCKER.zh-CN.md). Prepare inside that runtime so the plan records the actual image ID, daemon, user and mounts. Choose a Docker-compatible release/profile and declare outside data/reference directories with `--read-root`; Docker cannot see arbitrary host files. Keep the runtime's project-local cache. A host-prepared 0.7.0 plan needs a new Docker preparation rather than editing its hash or provenance.

1. Resolve a deliberate release to an immutable commit with `inspect`. Read that commit's usage, parameter schema and output documentation. Use the release's Nextflow compatibility and supported executor/container profiles. Do not silently update to a branch or substitute a pipeline because an executable is missing.
2. Record an input manifest and design table: sample, subject/biological replicate, group, pairing, lane/library, batch, organism, assay and relevant covariates. Keep missing facts explicit. Preserve lane repeats with the same biological sample identifier when the selected workflow expects concatenation; never count lanes or cells as independent biological replicates.
3. Derive samplesheet columns, delimiter, allowed values and input stage from the selected release. RNA-seq, ChIP-seq, single-cell and Sarek have different contracts. Do not reuse one generic FASTQ template for all of them. Run the helper's `sheet` check with explicit required/path columns; it checks structural and local-file facts, not the complete pipeline schema or biological design. Empty optional mates can represent single-end data; decide whether this is legitimate from the assay and schema.
4. Fix reference assembly, annotation release, FASTA/GTF or indices, and relevant known-sites/blacklist files. Confirm their compatibility and capture provider checksums when available. The helper captures file size and modification time for large raw inputs; this is explicitly not a content hash. Do not upload participant data or sample tables to a public launch GUI unless the user has authorized that destination.
5. Put pipeline parameters in JSON and infrastructure/process configuration in separate Nextflow config files. Use `prepare` to normalize declared local input paths and create a new, frozen run directory containing parameter/samplesheet/config copies, their hashes, an immutable commit, chosen profiles, timeout and expected output patterns. Its command preview does not execute. Read [the helper command contract](../science-nfcore/references/commands.md) for supported inputs and limits.
6. Validate the final copied parameter file against the pinned schema using `nf-core pipelines schema validate SCHEMA_FILE PARAMS_FILE`; the helper repeats this before launch. Schema validation alone does not prove that a container engine, executor, quota, genome, file mount or samplesheet is ready. Inspect those separately. A test profile is only a smoke test using the pipeline's own data; its downloads and resources must fit the existing authorization.

Pin the design, inspection, copied samplesheet, params, configs and helper plan as Science artifacts. The plan should identify desired outputs, analysis assumptions, acceptance checks, storage/compute resources and stopping conditions. Prepare the concrete files before asking for an unresolved authorization; do not ask again for operations already authorized by the user.

Deliver the ready or blocked plan with precise remaining requirements. If the CLI/runtime is absent, keep status PREPARED / NOT_RUN. Never claim that schema validation or samplesheet linting establishes sufficient replication, batch identifiability or clinical validity.
