#!/usr/bin/env python3
"""Hash the bounded, shareable Phase 2 deliverables; no runtime/private state reads."""
import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SELF = "audit/phase2/EVIDENCE_MANIFEST.json"
ROOT_INDEX = "audit/EVIDENCE_MANIFEST.json"


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read(p):
    return json.loads((ROOT / p).read_text())


paths = set()
for name in ["audit/phase2", "packages/dsh-lab-science", "scripts/phase2", "tests/phase2"]:
    for p in (ROOT / name).rglob("*"):
        if p.is_file() and not p.is_symlink() and not set(p.parts) & {"__pycache__", "node_modules", ".git", "cache"} and p.suffix != ".pyc":
            paths.add(p.relative_to(ROOT).as_posix())
for pattern in ["docs/PHASE2*", "docs/ADR-02*", "dist/*phase2*", "dist/dsh-host-0.1.7-rc.2-477b4f4-osx-arm64*", "locks/science-osx-arm64*", "schemas/science-execution-v2.schema.json"]:
    paths.update(p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern) if p.is_file())
paths.update(["PHASE2_AUTHORIZATION.md", "PROJECT_STATE.json", "README.md", "package.json", "docs/UPSTREAM_LOCK.json", "docs/COMPATIBILITY.md", "docs/DECISION_LOG.md", "docs/IMPLEMENTATION_BACKLOG.md"])
paths.discard(SELF)
paths.discard(ROOT_INDEX)


def category(path):
    if path.startswith("audit/phase2/history/") or path.startswith("audit/phase2/baseline/"):
        return "PRESERVED_HISTORICAL_BYTES"
    if path.startswith("audit/phase2/example-artifacts/") or path.startswith("audit/phase2/snapshots/"):
        return "EXPORT_OF_OWNED_REAL_SYNTHETIC_SCIENTIFIC_FACTS"
    if path.startswith("audit/phase2/browser/"):
        return "REAL_BROWSER_TEST_EVIDENCE_INCLUDING_FAILURES"
    if path.startswith("audit/phase2/runtime-evidence/"):
        return "OWNED_HOST_EVENTS_AND_REDACTED_RUNTIME_LOGS"
    if path.startswith("audit/phase2/runs/") or path.startswith("audit/phase2/logs/"):
        return "TEST_COMMAND_OR_RESULT_INCLUDING_FAILURES_AND_RETESTS"
    if path.startswith("packages/"):
        return "PRODUCT_SOURCE_OR_BUNDLED_RUNTIME_RESOURCE"
    if path.startswith(("scripts/", "tests/")):
        return "DEVELOPMENT_TEST_OR_EVIDENCE_SCRIPT"
    if path.startswith("dist/") or path.endswith(".tgz"):
        return "LOCAL_BUILD_ARTIFACT_NOT_PUBLISHED"
    if path.startswith("locks/"):
        return "PINNED_DEPENDENCY_LOCK"
    return "LOCAL_DOCUMENT_OR_STRUCTURED_AUDIT_RECORD"


files = [{"path": p, "bytes": (ROOT / p).stat().st_size, "sha256": digest(ROOT / p), "evidence_category": category(p)} for p in sorted(paths)]
upstream = read("docs/UPSTREAM_LOCK.json")
results = read("docs/PHASE2_TEST_RESULTS.json")
inspection = read("audit/phase2/final-inspection.json")
assert read("audit/phase2/delivery-validation.json")["status"] == "PASS"
pin = upstream["commit"]
base = f"https://github.com/deepseek-ai/deepseek-harness/blob/{pin}/"
findings = []


def finding(id, conclusion, evidence, limits, source_path=None):
    for p in evidence:
        assert (ROOT / p).exists(), p
    findings.append({
        "id": id, "conclusion": conclusion, "evidence_category": "LOCAL_REAL_EXECUTION_WITH_RECORDED_LIMITS",
        "evidence_paths": evidence, "url": base + source_path if source_path else None,
        "url_availability": "PINNED_PUBLIC_UPSTREAM" if source_path else "LOCAL_PRIVATE_PROJECT_EVIDENCE_NOT_PUBLISHED",
        "commit": pin if source_path else None,
        "commit_scope": "DSH_UPSTREAM_ONLY" if source_path else "PRODUCT_DIRECTORY_NOT_A_GIT_REPOSITORY; FILE_SHA256_IDENTIFIES_EVIDENCE",
        "limitations": limits,
    })


finding("P2-F01", "Same pinned 0.1.7-rc.2 source-build CLI; 591-package external host closure, exact CLI hash and clean upstream confirmed", ["docs/UPSTREAM_LOCK.json", "audit/phase2/host-closure.json", "audit/phase2/final-inspection.json"], ["macOS arm64 / Node 26.5.0 only", "Production and same-version npm artifact compatibility NOT_RUN"], "apps/cli/package.json")
finding("P2-F02", "Root manifest preserved: real denied-read policy causes 139 imports to fail; declared literal manifest read fixes same host, and both CWDs work from external installation", ["docs/ADR-021-MODULE-RESOLUTION.md", "audit/phase2/module-resolution-runtime.json", "audit/phase2/portability-release14-final-dev.json", "audit/phase2/portability-release14-unrelated.json"], ["No upstream edits, NODE_PATH or compatibility exemptions", "Not a universal resolver change for other versions"], "packages/boot/app-boot/src/profile-resolution/resolver.ts")
finding("P2-F03", "Real Python 3.12.14 / R 4.4.3 persistent kernels with project/agent/environment/language scope; same-kernel state survives and scopes do not share writable state", [results["selected_current_suites"]["host"], results["selected_current_suites"]["cross_scope"], results["selected_current_suites"]["queue"], "packages/dsh-lab-science/worker/kernels.py"], ["Reviewed synthetic catalog code only", "Scripted provider is the only model double; not a live DeepSeek test"])
finding("P2-F04", "Request-level success requires correlated reply/idle, no error and committed required outputs; live kernel exit null; legacy schemas/records retained", ["docs/ADR-020-PERSISTENT-RECEIPTS.md", "schemas/science-execution-v2.schema.json", results["selected_current_suites"]["schema"], "audit/phase2/example-artifacts/index.json"], ["Schema constraints alone are not proof of execution", "Subprocess schema compatibility is tested with fixtures, backend not exposed"])
finding("P2-F05", "Frozen input/code bytes and SQLite facts/revisions with seal/commit/reconcile; independent artifact versions and tamper detection", ["packages/dsh-lab-science/worker/store.py", results["selected_current_suites"]["storage"], results["selected_current_suites"]["integrity"]], ["Single ordinary quiescent input; no arbitrary multi-file atomic snapshot", "Product API immutability, not administrator-proof storage", "Crash hooks explicitly synthetic; real SQLite and filesystem used"])
finding("P2-F06", "Each language actually computes n=6 per group, means 100 and 70, difference -30 and emits summary/plotdata/PNG; fresh kernels replay with frozen tolerances", ["audit/phase2/latest-examples.json", "audit/phase2/second-examples.json", "audit/phase2/example-artifacts/index.json", "docs/PHASE2_TEST_PLAN.json"], ["Synthetic numerical oracle only; no scientific causality or LLM reviewer", "PNG decoding/structure and numeric plotting-data comparison, no pixel/byte equality"])
finding("P2-F07", "Dirty hidden-variable recipes fail real clean replay in both languages; repaired code produces a new version without overwriting prior failure", [results["selected_current_suites"]["host"], "packages/dsh-lab-science/examples/python-dirty.py", "packages/dsh-lab-science/examples/r-dirty.R"], ["Explicit reviewed negative fixtures, not arbitrary user notebook reconstruction"])
finding("P2-F08", "Second independent prefix reconstructed by installed bootstrap using exact 193-package lock; same-project real environment transition and both-language execution verified", ["audit/phase2/logs/20260926T154355.269499Z-packaged-bootstrap-env2.json", "audit/phase2/environment-rebuild-comparison.json", "audit/phase2/environment-transition.json", "audit/phase2/second-examples.json", "locks/science-osx-arm64-lock.json", "audit/phase2/environment-lifecycle-review.json"], ["Same platform and locked versions; no upgrades/cross-platform claim", "Initial unused env2 installation is not counted as packaged bootstrap", "Archive hashes and installed metadata compared; not every installed binary rehashed"])
finding("P2-F09", "Real Python/R errors, cancellations, deadlines, output limits and process exits do not become success; host/worker crash recovers unfinished runs UNKNOWN without automatic execution", [results["selected_current_suites"]["host"], "audit/phase2/recovery-prepare-host.json", "audit/phase2/recovery-verify-host.json", "audit/phase2/recovery-prepare-worker.json", "audit/phase2/recovery-verify-worker.json"], ["Hard memory NOT_ENFORCED / OOM NOT_RUN; SIGKILL is not OOM", "Local owned processes only; remote recovery and arbitrary exactly-once semantics not claimed"])
finding("P2-F10", "Native browser displays real both-language results/errors/cancellation/plots/reproduction; restart/moved-work replay is readonly; old cards remain after uninstall", [results["selected_current_suites"]["browser"][k] for k in ("call", "replay", "uninstalled")] + ["audit/phase2/replay-work-move.json"], ["Generic native cards plus minimal safe local viewer", "Authentication secrets used only in browser memory, not evidence"])
finding("P2-F11", "Final native disposal/removal stops broker and both kernels, deletes socket/connection files, preserves scientific facts; explicit reinstall/resume works", ["audit/phase2/lifecycle-disable.json", "audit/phase2/lifecycle-reinstalled.json", "audit/phase2/final-inspection.json"], ["Owned profile lifecycle only; no production config comparison by content"])
finding("P2-F12", "Bounded environment, egress, canary, output and archive checks pass for reviewed synthetic runtime", ["audit/phase2/contracts-privacy-current.json", "audit/phase2/final-inspection.json", "docs/PHASE2_RUNTIME_AND_CONTRACTS.md"], ["SYNTHETIC_DEV_ONLY; trusted broker is not a general same-UID malicious-code sandbox", "Pattern scans are not comprehensive credential assurance", "No actual research data/credentials read or external model calls"])
finding("P2-F13", "All 24 mandatory Phase2 categories pass within frozen scope; original 34 retained with 11 current PASS and 23 NOT_RUN", ["docs/PHASE2_TEST_RESULTS.json", "docs/PHASE2_TEST_PLAN.json", "audit/phase2/frozen-plan.sha256", "PROJECT_STATE.json"], ["24 is not a total case count; 181 command records include failures", "Conditional OOM separately NOT_RUN; partial coverage cannot upgrade parents"])
finding("P2-F14", "Historical failures retained; one system-Python readonly SQLite helper transient failure has UNKNOWN root cause, pinned product SQLite and identical retry pass", ["audit/phase2/FAILURES_AND_RETESTS.md", "audit/phase2/replay-read-note.json"], ["Unknown cause not silently reclassified as product compatibility PASS", "Original failed command remains in history"])
finding("P2-F15", "Both owned test instances stopped; all 239 checked kernel identities stopped, ports closed; selected production metadata unchanged", ["audit/phase2/final-inspection.json"], ["Selected lstat/readlink metadata only, not a full global byte comparison", "Preserved synthetic authority backups are not private/user chat-history copies"])

manifest = {
    "schema_version": "2.0", "kind": "PHASE2_BOUNDED_IMPLEMENTATION_AND_REAL_TEST_EVIDENCE",
    "project": "dsh-lab-science", "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "phase": 2, "status": "PASS", "scope": results["scope"],
    "test_mode": "REAL_HOST_SCRIPTED_PROVIDER_REAL_PYTHON_R", "MODEL_LIVE_TEST": "NOT_RUN", "NEXT_PHASE_AUTHORIZED": "NO",
    "authorization": read("audit/phase2/authorization.json"),
    "upstream": {k: upstream[k] for k in ["source", "commit", "version", "actual_cli", "cli_sha256", "source_dirty", "production_version", "production_compatibility"]},
    "product_identity": {"package": results["package"]["file"], "sha256": results["package"]["sha256"], "source_commit": None, "source_commit_reason": "Project directory is not a Git repository; product file hashes recorded below"},
    "phase1_history_manifest": {"path": "audit/phase1/EVIDENCE_MANIFEST.json", "sha256": digest(ROOT / "audit/phase1/EVIDENCE_MANIFEST.json"), "changed": False},
    "scope_freeze": {"plan": "docs/PHASE2_TEST_PLAN.json", "sha256": results["frozen_plan_sha256"], "frozen_at": read("docs/PHASE2_TEST_PLAN.json")["frozen_at"], "markdown_reading_copy": "docs/PHASE2_TEST_PLAN.md", "markdown_copy_timing": "Generated at closure from pre-implementation frozen JSON; no claim of an earlier Markdown timestamp"},
    "source_references": [
        {"url": base + "packages/boot/app-boot/src/profile-resolution/resolver.ts", "commit": pin, "local_path": ".phase1/upstream/packages/boot/app-boot/src/profile-resolution/resolver.ts", "category": "PINNED_PUBLIC_SOURCE_STATIC_ANALYSIS_PLUS_REAL_AB_TEST", "limitations": "Exact fixed revision only"},
        {"url": base + "docs/architecture.md", "commit": pin, "local_path": ".phase1/upstream/docs/architecture.md", "category": "PINNED_UPSTREAM_DESIGN_REFERENCE", "limitations": "Documentation is not runtime proof"},
        {"url": base + "SAFETY.md", "commit": pin, "local_path": ".phase1/upstream/SAFETY.md", "category": "PINNED_UPSTREAM_BOUNDARY_REFERENCE", "limitations": "Does not certify this plugin's isolation"},
        {"url": "https://jupyter-client.readthedocs.io/en/stable/messaging.html", "commit": None, "version_used": "jupyter_client 8.6.3", "local_evidence": "packages/dsh-lab-science/worker/kernels.py", "category": "PROTOCOL_DESIGN_REFERENCE_WITH_LOCKED_IMPLEMENTATION_TESTS", "limitations": "Stable documentation URL floats; runtime version comes from exact lock, not current web page"},
        {"url": "https://irkernel.github.io/installation/", "commit": None, "version_used": "IRkernel 1.3.2", "local_evidence": "locks/science-osx-arm64-lock.json", "category": "INSTALLATION_DESIGN_REFERENCE", "limitations": "Actual R handshake/computation evidence separately linked"},
        {"url": "https://www.sqlite.org/wal.html", "commit": None, "local_evidence": "packages/dsh-lab-science/worker/store.py", "category": "STORAGE_DESIGN_REFERENCE", "limitations": "Actual APFS probe and real transaction/crash tests separately recorded"},
        {"url": "https://conda.anaconda.org/conda-forge/", "commit": None, "exact_urls_sha256_builds_licenses": "locks/science-osx-arm64-lock.json", "category": "REVIEWED_PUBLIC_DEPENDENCY_ARCHIVES", "limitations": "193 specific archives only; not global supply-chain certification"},
    ],
    "findings": findings,
    "test_results": "docs/PHASE2_TEST_RESULTS.json", "selected_current_suites": results["selected_current_suites"],
    "original_parent_results": results["original_parent_results"],
    "command_records": {"count": len(results["command_runs"]), "path": "docs/PHASE2_TEST_RESULTS.json", "field": "command_runs", "note": "Includes original failures and retests; counts are not case totals"},
    "closedown": {"inspection": "audit/phase2/final-inspection.json", "instances_stopped": True, "owned_kernel_identities_checked": inspection["owned_kernel_identities_checked"], "product_and_test_driver_removed": True, "ports": inspection["ports"]},
    "excluded_from_read_or_export": ["real credentials/cookies/private user sessions/research data", "Jupyter connection files and private DSH auth state", "unrelated user caches/conda environments/global libraries", "node_modules and complete .phase1/.phase2 runtime trees (reviewed own host archive is an explicit build artifact)", "large unrelated data"],
    "hash_scope": "Explicit project deliverables and bounded owned Phase2 evidence only. No symlink following; caches/pyc excluded. Hash validity does not imply runtime PASS.",
    "self_reference_policy": "This manifest and audit/EVIDENCE_MANIFEST.json excluded from files to avoid circular hashes; root index holds this manifest SHA256.",
    "files": files,
}
(ROOT / SELF).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
index = read(ROOT_INDEX)
old = read("audit/phase2/baseline/EVIDENCE_MANIFEST.json")
for k, v in old.items():
    assert index[k] == v, f"historical root field unexpectedly changed: {k}"
index["phase2"] = {
    "manifest": SELF, "sha256": digest(ROOT / SELF), "status": "PASS", "scope": results["scope"],
    "model_live_test": "NOT_RUN", "next_phase_authorized": False,
    "historical_header_note": "Existing Phase0 root keys and Phase1 child are preserved as historical snapshots; current state lives in Phase2 child and PROJECT_STATE.json. Old historical hashes of mutable summary/state files are not current-file hashes.",
}
(ROOT / ROOT_INDEX).write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"status": "PASS", "files": len(files), "bytes": sum(x["bytes"] for x in files), "findings": len(findings), "manifest_sha256": index["phase2"]["sha256"]}))
