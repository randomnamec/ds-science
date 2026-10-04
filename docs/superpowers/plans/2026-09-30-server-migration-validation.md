# Science Workbench Server Migration and Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the Science Workbench 0.9.2 native-host baseline portable to this Linux server, establish isolated server evidence, and progress through the 0.9.3 server-fix candidate, real Docker/nf-core and scientific validation without overwriting historical records or invoking a paid model without an explicit budget and data scope.

**Architecture:** Replace the Mac layout import with an explicit `native_host.py init` boundary that validates absolute runtime paths and writes a local ignored layout. Native test programs consume an explicit layout for Python, audit output, and fixtures; server evidence lives below a unique `audit/server/<UTC>/` directory while immutable historical audit records remain untouched. Build the exact pinned DSH commit outside the repository, first verify immutable 0.9.2, then install the version-bumped immutable 0.9.3 server fix into a credential-free loopback profile. The final isolated runtime is on `/var/tmp` because the Media disk was under unrelated heavy I/O and `/tmp` is hidden by the worker sandbox.

The launcher uses a credential allowlist and npm offline mode during execution; it does **not** claim OS-level egress blocking. A test requiring guaranteed no network must add and verify a separate host/container network policy. The generated layout records this boundary as `CREDENTIAL_ENV_AND_NPM_OFFLINE_ONLY`.

**Tech Stack:** Python 3.12 `argparse`/`unittest`, Node.js 24 test runner, pnpm 11.7, DeepSeek Harness 0.1.7-rc.2, R 4.5, Docker Engine 25, Nextflow/nf-core in the project runtime image.

---

### Task 1: Preserve the Linux server baseline

**Files:**
- Create locally (ignored): `audit/server/20260930T010321Z/*.log`
- Create locally (ignored): `audit/server/20260930T010321Z/checks.tsv`

- [x] **Step 1: Record repository, package, OS, CPU, memory, disk/inode, runtime, Docker, CA, and outbound probe facts**

Run the commands specified by `docs/SERVER_HANDOFF.zh-CN.md`; suppress proxy values and credentials. Expected: commit `ece9782...`, package SHA-256 `42bdff...a68`, Linux x86_64, and a distinct server Docker daemon ID.

- [x] **Step 2: Run the five no-model baseline checks**

Run the release hash assertion, 23 Node tests, skill verification, 16 nf-core helper contracts, and 9 Docker adapter contracts. Expected: exit 0 for all five; classify contract-only runs as engineering or mock evidence, not scientific validation.

- [x] **Step 3: Run both read-only doctors**

Expected: Python/R and 195 skills are observed; Docker reports its actual image readiness and does not claim a pipeline ran.

### Task 2: Make the native-host layout portable using TDD

**Files:**
- Create: `tests/workbench/native_host_test.py`
- Modify: `scripts/workbench/native_host.py`

- [x] **Step 1: Write failing tests for explicit initialization**

Tests must invoke `native_host.py init` with temporary absolute paths and assert that the generated layout contains `area`, `node`, `cli`, `python`, `r`, `pnpm`, `auditRoot`, `port`, and `externalModel: DISABLED`. Add rejection cases for relative paths, missing executables, a non-loopback host, and an existing non-empty area.

- [x] **Step 2: Run the test and verify RED**

Run: `python3 tests/workbench/native_host_test.py -v`

Expected: FAIL because the current module imports `.phase4/layout.json` before handling `init`.

- [x] **Step 3: Implement the minimal portable CLI**

Use `argparse` subcommands `init`, `install`, `install-release`, `start`, `stop`, and `status`. `init` must accept explicit `--area`, `--layout`, `--node`, `--cli`, `--python`, `--r`, `--pnpm`, `--audit-root`, and loopback `--port`; resolve and validate them before creating the isolated profile. Environment construction must use only layout values and a minimal allowlist, never `.phase4` or `/Volumes/d`.

- [x] **Step 4: Run the new test and verify GREEN**

Run: `python3 tests/workbench/native_host_test.py -v`

Expected: all portable-layout tests PASS.

- [x] **Step 5: Run portable-path and existing baseline regressions**

Run: `rg -n '/Volumes/d|\.phase4' scripts/workbench/native_host.py` plus a separate review of any matches in `tests/workbench/native_host_test.py`, then the five baseline checks. Expected: no match in the migrated launcher; test-file matches are limited to negative regression assertions; all baseline checks still pass.

### Task 3: Route native-test evidence and runtime paths through the generated layout

**Files:**
- Modify: `tests/workbench/native.mjs`
- Modify: `tests/workbench/kdense-native.mjs`
- Modify: `tests/workbench/nfcore-native.mjs`
- Modify: `tests/workbench/nfcore-docker-native.mjs`
- Modify: `scripts/workbench/native_host.py`
- Test: `tests/workbench/native_host_test.py`

- [x] **Step 1: Add failing source-contract tests**

Assert that native tests use `layout.auditRoot`, that replay uses `layout.python`, and that nf-core fixtures come from explicit layout fields rather than repository-local untracked paths.

- [x] **Step 2: Run the focused test and verify RED**

Run: `python3 tests/workbench/native_host_test.py -v`

Expected: FAIL on existing hard-coded audit, Python, and nf-core fixture paths.

- [x] **Step 3: Apply the minimal layout plumbing**

Add `auditRoot`, `nfcoreInspection`, `dockerReadiness`, and `dockerBuild` layout fields. Each native test writes its result/failure JSON under the unique server audit root. Keep `/science-test` in the test-only bundle, loopback-only; do not install it into a normal research profile.

- [x] **Step 4: Verify GREEN and scan for historical-output writes**

Run the focused tests and `rg` checks. Expected: migrated native tests contain no direct writes to legacy `audit/kdense`, `audit/nfcore`, `audit/nfcore-docker`, or `audit/workbench` result files.

### Task 4: Build and install the exact pinned DSH host

**Files:**
- Create outside Git: `/home/crafy/media/sdb/dsh/runtime/deepseek-harness/`
- Create locally (ignored): `.science-workbench-test.json`
- Create locally (ignored): `/home/crafy/media/sdb/dsh/runtime/workbench-server/`
- Create locally (ignored): `audit/server/<UTC>/host-build/`

- [x] **Step 1: Clone and verify upstream identity**

Checkout `477b4f420553e8a52c2fbccc464d7561b239c443`, confirm a clean tree and package version `0.1.7-rc.2`, and compare the locked pnpm metadata before installing.

- [x] **Step 2: Build with Node 24 and pnpm 11.7**

Run the documented frozen install/build. Expected: CLI exists, reports `0.1.7-rc.2`, and build logs are saved without secrets.

- [x] **Step 3: Initialize the server isolation layout**

Use explicit Linux paths, an unused loopback port, the current Python and R executables, and `audit/server/<UTC>/native-host` as the output root. Expected: generated layout contains no Mac path and `externalModel` remains `DISABLED`.

- [x] **Step 4: Install the immutable release and test driver**

Run `install-release`. Expected: the tgz hash remains `42bdff...a68`, the isolated profile install succeeds, and normal user profiles are unchanged.

The historical 0.9.2 package remained unchanged. Published MultiQC recognition/docs were fixed in version 0.9.3; its immutable package hash is `bf65385d...02a24bc`, and 1,962/1,962 installed files were subsequently verified in a separate versioned audit directory.

On 2026-10-04, the current strict verifier exposed a symlink/canonical-path false negative against real pnpm package roots. A red regression test reproduced the two shim failures, the package root was canonicalized, and all 15 fail-closed tests plus two formal 1,962-file installation checks passed. Historical failures remain intact; see `audit/workbench-history/0.9.3/install-verifier-addendum-20261004.json`.

### Task 5: Verify native DSH behavior on Linux

**Files:**
- Create locally (ignored): `audit/server/<UTC>/native-host/*.json`
- Create locally (ignored): `audit/server/<UTC>/native-host/*.log`

- [x] **Step 1: Start the owned loopback host and wait on readiness**

Use the PID record and exact CLI/port match. Expected: only the fixture provider is present; no external model call is possible.

- [x] **Step 2: Run core and K-Dense native suites**

Run `tests/workbench/native.mjs` and `tests/workbench/kdense-native.mjs`. Expected: native tools/MCP, Python/R persistence, artifacts, authorization, cancellation, reviewer protocol fixture, replay, 195 discovery, 162 body loads, and synthetic upstream script evidence all pass on Linux.

- [x] **Step 3: Regenerate pinned nf-core inspection metadata and run native preparation**

Inspect the explicitly selected rnaseq release/commit into the server audit directory, record source URLs and hashes, point the layout to it, and run `tests/workbench/nfcore-native.mjs`. Expected: preparation succeeds but pipeline execution remains `NOT_RUN`.

- [x] **Step 4: Stop only the owned host and verify cleanup**

Expected: PID is no longer running, loopback port is closed, owner lock is released, and no unrelated server process/container was changed.

### Task 6: Validate real Docker and selected nf-core execution

**Files:**
- Create locally (ignored): `audit/server/<UTC>/nfcore-docker/`
- Create locally (ignored): `/home/crafy/media/sdb/dsh/runtime/nfcore-project/`

- [x] **Step 1: Build the x86_64 runtime image**

Run `science.mjs nfcore docker build --execute`. Expected: final image ID/digest, daemon ID, architecture, tool versions, command, exit code, and elapsed resources are recorded; do not reuse the old ARM64 image ID.

- [x] **Step 2: Run the real Docker smoke and resume check**

Expected: real output bytes are verified and the resumed task reports a cache hit. Preserve any failure attempt before retrying. This generated-input smoke is infrastructure evidence only and is not accepted as the requested real-data small task.

- [x] **Step 3: Run native Docker schema rejection**

Point the layout at the server-generated readiness/build/inspection files and run `nfcore-docker-native.mjs`. Expected: invalid params are rejected independently before Nextflow starts.

- [x] **Step 4: Run a real-data nf-core task (superseded by later user choice of local Media FASTQ)**

Use public, non-sensitive NCBI SRA reads and the matching pinned NCBI reference, not generated reads or the pipeline's synthetic test fixture. Start with a documented bounded subset for operational validation, then use an adequately replicated public dataset for scientific validation. Keep the version-pinned rnaseq release/commit, bounded CPU/memory/disk configuration, and the existing `inspect → validate → prepare → plan hash → launch → status` order. Before any large transfer, verify that FlClash selects `DIRECT` for the exact NCBI/CDN and container-registry domains, or stage data/images through a local server/NAS. Expected: complete logs, trace/report/timeline, result manifest, accession/reference/input hashes, measured transfer, and a scientifically scoped result check; cancellation/resume is exercised only against the exact retained cache/run identity.

Later user instructions explicitly replaced the NCBI transfer with an existing local Media FASTQ project. The six observed provider sample labels completed the full pinned nf-core/rnaseq STAR/Salmon workflow: 215 tasks, 77 cached, 138 completed, 0 failed, exit 0. Raw FASTQ MD5 was freshly verified 12/12; downstream DESeq2, sensitivity analysis, clean rerun and five-round integrity review are preserved under `/home/crafy/media/sdb/dsh/runtime/local-czc-20260930T061138Z/`. SKOV3, 0/60 uM grouping and biological-replicate independence remain candidate interpretations rather than primary-metadata facts. This is real local study data, not a generated fixture; source authenticity and incomplete experimental metadata remain disclosed limitations.

### Task 7: Gate the real DeepSeek research workflow and close the round

**Files:**
- Create locally (ignored): `audit/server/<UTC>/round-summary.md`
- Modify only after authorization: server-local DSH provider/profile configuration outside Git

- [x] **Step 1: Record unresolved authorization inputs once**

Obtain the chosen research scenario/data, provider/model, total model budget, allowed data/summary egress, compute ceiling, and named independent result reviewer. Do not print or commit credentials.

Recorded state: scenario and local data are selected; a local DeepSeek credential/configuration exists but no credential value was read or exposed. Total model budget, allowed data/summary egress, compute ceiling, and named independent reviewer remain unspecified, so the live workflow below is `BLOCKED` and was not invoked.

An offline protocol gate was completed on 2026-10-04 using the pinned host's official DeepSeek adapter against a loopback mock. It exercised separate author and tool-free reviewer requests, artifact registration, review completion and SQLite persistence with zero external requests or cost. This is explicitly not the live workflow or scientific acceptance; evidence is `/home/crafy/media/sdb/dsh/runtime/deepseek-loopback-20261004/evidence/loopback-integration.json`.

- [ ] **Step 2: Run a small complete live workflow only after those inputs are explicit**

Expected: DeepSeek itself selects skills/tools, reads registered input, computes, records artifacts/code/method, submits independent review, revises findings, and emits a traceable Chinese report. Preserve failed attempts and actual provider/model/call/cost evidence.

- [x] **Step 3: Write the continuation record**

Record branch/commit/version/hash; OS/DSH/Node/Python/R/Docker/image; completed checks and evidence; incomplete items by cause; running task identities and stop/query instructions; provider/model/calls/cost; and the next concrete action. Use only `PASS`, `PARTIAL`, `BLOCKED`, `MOCK_PASS`, `LIVE_PASS`, `NOT_RUN`, `UNVERIFIED`, or `UNKNOWN` with scope.

- [x] **Step 4: Run final verification before any completion claim**

Re-run all changed-file tests, the offline baseline, package hash, native suites completed in this round, `git diff --check`, and `git status`. Expected: evidence supports each stated result and the historical audit files are byte-identical to `ece9782`.
