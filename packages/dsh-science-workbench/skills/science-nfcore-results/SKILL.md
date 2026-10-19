---
name: science-nfcore-results
description: "解读 nf-core / Nextflow 的 MultiQC、trace、pipeline_info 与分析产物；识别失败/部分完成、样本排除和统计限制，形成有证据的生信报告。"
---

# Interpret nf-core results against the question

Recover the original objective, design table, exact pipeline commit, parameters, profile/config, reference versions and execution attempt. Use the recorded run directory, not a guessed latest folder. The helper's `status` output is an inventory and execution summary; it does not validate biological claims. Load only the relevant output guide from the pinned pipeline inspection.

Recover server results with the verified `nfcore remote collect` command into a new local project directory. Check `transfer-receipt.json` is VERIFIED and tie it to `transfer-manifest.json`, the original SSH alias/run directory, frozen plan hash and per-file SHA-256. Register the actual local files with their execution provenance for downstream analysis. A successful copy of partial outputs or a synthetic fixture does not make the upstream workflow complete. Retain remote work/cache unless the user separately requests cleanup.

For Docker runs also recover the plan's runtime image ID, architecture, mounts and the controller dispatch record. A successful infrastructure smoke test only proves its tiny Nextflow task, schema call, mounting and cache reuse; it does not validate the selected scientific pipeline, all of its container images, or the user's dataset.

Separate four questions:

1. **Did the intended execution finish?** Check the helper result, Nextflow log, trace and actual executor/accounting evidence. An absent result after a lost connection is UNKNOWN. Distinguish cached tasks, retries, failed final tasks, skipped branches and incomplete publication. Empty trace or missing required reports/outputs cannot support complete acceptance.
2. **Are the delivered files the intended outputs?** Match filenames, count matrices/VCFs/peaks/alignments, sample identifiers and reference versions to the selected pipeline's output contract. Check headers, row/column counts and sample coverage. Record exclusions and missing outputs. Retain editable tables and source data; do not substitute screenshots for machine-readable results.
3. **Is the data quality adequate for the proposed inference?** Inspect MultiQC and assay-specific measures in context: sequencing/mapping/duplication and strandedness for RNA; barcodes/UMIs, cell quality, ambient signal and doublets for single-cell; enrichment, library complexity, TSS/fragment profiles and replicate consistency for chromatin assays; callable regions, coverage and normal/tumour relationships for variants. Choose justified thresholds for the design instead of a universal pass/fail cutoff. If a requested metric is not emitted by that release, report it missing rather than fabricate it.
4. **Does the analysis answer the scientific question?** Verify biological replication, pairing, batch/condition identifiability, covariates, multiple testing, effect sizes and uncertainty. Do not use normalized abundance as raw counts without a justified method. Cells, lanes or repeated libraries are not independent subjects. A generated count matrix may need a separate differential-expression model; calling variants does not establish pathogenicity; a peak does not prove regulation or binding causality.

Produce a concise methods-and-results report with an evidence table: claim, pinned file/version, concrete location or metric, interpretation and limitation. Register report/table/figure versions in Science and connect input artifact IDs. Use `science_artifact_context` for provenance, `science_annotate` for localized issues and the existing independent review lifecycle when requested. A repair claim remains pending until checked against the replacement version.

State COMPLETED, PARTIAL, FAILED, UNKNOWN and NOT_RUN according to observed evidence. A test-profile dataset or a stub execution validates a technical path only. End with the specific next scientific decision or justified rerun, including the smallest changed input/config and why it matters; do not launch a new expensive run merely because interpretation revealed an uncertainty.
