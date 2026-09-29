#!/usr/bin/env python3
"""Readonly deliverable consistency verification. Does not start scientific execution."""
import argparse
import csv
import datetime
import hashlib
import json
import re
import tarfile
from pathlib import Path
from urllib.parse import unquote
import jsonschema

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--manifest", action="store_true", help="Also verify final manifest; print only, do not rewrite evidence")
args = parser.parse_args()


def read(path):
    return json.loads((ROOT / path).read_text())


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


state = read("PROJECT_STATE.json")
baseline = read("audit/phase2/baseline/PROJECT_STATE.json")
for phase in ["phase0", "phase1"]:
    assert state[phase] == baseline[phase], phase
results = read("docs/PHASE2_TEST_RESULTS.json")
assert state["phase2"]["status"] == results["status"] == "PASS"
assert state["completed_phases"] == [0, 1, 2]
assert state["NEXT_PHASE_AUTHORIZED"] is False and state["phase2"]["NEXT_PHASE_AUTHORIZED"] is False
assert state["MODEL_LIVE_TEST"] == results["MODEL_LIVE_TEST"] == "NOT_RUN"
assert len(results["checks"]) == 24 and all(x["result"] == "PASS" for x in results["checks"])
assert {x["id"] for x in results["checks"]} == {f"P2-{n:02d}" for n in range(1, 25)}
assert len(results["original_parent_results"]) == 34
assert {x["id"]: x["result"] for x in results["original_parent_results"]} == state["phase2"]["original_parent_results"]
assert sum(x["result"] == "PASS" for x in results["original_parent_results"]) == 11
assert digest(ROOT / "docs/PHASE2_TEST_PLAN.json") == results["frozen_plan_sha256"]
assert read("docs/UPSTREAM_LOCK.json")["phase1_history"] == read("audit/phase2/baseline/UPSTREAM_LOCK.json")

immutable = []
for item in read("audit/phase1/EVIDENCE_MANIFEST.json")["files"]:
    p = item["path"]
    if p.startswith(("audit/phase1/", "dist/", "docs/PHASE1_")) or p in ["science-record.schema.json", "records.json", "ACCEPTANCE_POLICY (1).json", "05_ACCEPTANCE_PLAN.md", "PHASE1_AUTHORIZATION.md"]:
        assert digest(ROOT / p) == item["sha256"], p
        immutable.append(p)
assert (ROOT / "schemas/science-execution-v2.schema.json").read_bytes() == (ROOT / "packages/dsh-lab-science/schemas/science-execution-v2.schema.json").read_bytes()

package = read("audit/phase2/latest-package.json")
assert digest(ROOT / package["file"]) == package["sha256"] == state["phase2"]["package_sha256"]
members = []
with tarfile.open(ROOT / package["file"]) as tar:
    for member in tar:
        assert member.isfile() and member.name.startswith("package/")
        relative = member.name.removeprefix("package/")
        assert tar.extractfile(member).read() == (ROOT / "packages/dsh-lab-science" / relative).read_bytes(), relative
        members.append(relative)
assert len(members) == 59

receipts = {}
index = read("audit/phase2/example-artifacts/index.json")
schema = read("schemas/science-execution-v2.schema.json")
jsonschema.Draft202012Validator.check_schema(schema)
validator = jsonschema.Draft202012Validator(schema)
for entry in index["entries"]:
    folder = Path(entry["directory"])
    receipt = read(folder / "receipt.json")
    validator.validate(receipt)
    assert receipt["run_id"] == entry["run_id"]
    assert receipt["request_status"] == "succeeded" and receipt["reproduction"] == "NOT_RUN"
    assert receipt["kernel_process_exit_code"] is None
    assert receipt["completion_observed"] == {"reply_ok": True, "idle": True, "error": False}
    facts = read(folder / "registered-facts.json")
    for key in ["snapshot_id", "code_id", "recipe_id", "environment_id"]:
        assert facts[key]["id"] == receipt[key]
    for key, filename in [("snapshot_id", "data.csv"), ("code_id", "analysis.py" if entry["language"] == "python" else "analysis.R")]:
        assert digest(ROOT / folder / filename) == facts[key]["content"]["sha256"]
    for artifact in receipt["artifacts"]:
        p = ROOT / folder / artifact["name"]
        assert p.stat().st_size == artifact["bytes"] and digest(p) == artifact["sha256"]
    assert all(c["status"] == "PASS" for c in read(folder / "checks.json"))
    rows = list(csv.DictReader((ROOT / folder / "summary.csv").open()))
    assert [float(x["mean"]) for x in rows] == [100, 70]
    assert [int(x["n"]) for x in rows] == [6, 6]
    receipts[(entry["instance"], entry["language"], entry["kind"])] = receipt
    reproduction = read(folder / "reproduction.json")
    assert reproduction["status"] == "PASS" and reproduction["clean_kernel"] and reproduction["clean_working_directory"]
assert len(receipts) == 8
for instance in ["main", "second"]:
    for language in ["python", "r"]:
        first = receipts[(instance, language, "first")]
        replay = receipts[(instance, language, "clean-replay")]
        for k in ["run_id", "kernel_id", "kernel_generation", "working_directory", "msg_id"]:
            assert first[k] != replay[k], (instance, language, k)
        for k in ["snapshot_id", "code_id", "recipe_id", "parameters", "environment_spec_id"]:
            assert first[k] == replay[k], (instance, language, k)
assert receipts[("main", "python", "first")]["observed_prefix"] != receipts[("second", "python", "first")]["observed_prefix"]
assert receipts[("main", "python", "first")]["environment_spec_id"] == receipts[("second", "python", "first")]["environment_spec_id"]

docs = [ROOT / "README.md", *ROOT.glob("docs/PHASE2*.md"), *ROOT.glob("docs/ADR-02*.md"), ROOT / "docs/COMPATIBILITY.md", ROOT / "docs/DECISION_LOG.md", ROOT / "docs/IMPLEMENTATION_BACKLOG.md"]
links = []
future = {ROOT / "audit/phase2/EVIDENCE_MANIFEST.json"} if not args.manifest else set()
for path in docs:
    for target in re.findall(r"\]\(([^)]+)\)", path.read_text()):
        if target.startswith(("http:", "https:", "#")):
            continue
        target = unquote(target.split("#")[0].strip("<>"))
        resolved = (path.parent / target).resolve()
        assert resolved.exists() or resolved in future, (str(path.relative_to(ROOT)), target)
        links.append({"source": str(path.relative_to(ROOT)), "target": target})
for check in results["checks"]:
    assert all((ROOT / p).exists() for p in check["evidence"])
for command in results["command_runs"]:
    assert (ROOT / command["record"]).exists()
    if command.get("log"):
        assert (ROOT / command["log"]).exists()

json_files = set(ROOT.glob("docs/PHASE2*.json")) | {ROOT / "PROJECT_STATE.json", ROOT / "docs/UPSTREAM_LOCK.json"}
json_files |= set((ROOT / "audit/phase2").rglob("*.json"))
for p in json_files:
    json.loads(p.read_text())

manifest_count = None
if args.manifest:
    manifest = read("audit/phase2/EVIDENCE_MANIFEST.json")
    for item in manifest["files"]:
        p = ROOT / item["path"]
        assert p.stat().st_size == item["bytes"] and digest(p) == item["sha256"], item["path"]
    manifest_count = len(manifest["files"])
    root_index = read("audit/EVIDENCE_MANIFEST.json")
    assert root_index["phase2"]["sha256"] == digest(ROOT / "audit/phase2/EVIDENCE_MANIFEST.json")
    for k, v in read("audit/phase2/baseline/EVIDENCE_MANIFEST.json").items():
        assert root_index[k] == v, k

result = {"status": "PASS", "at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "mode": "READONLY_DELIVERABLE_CONSISTENCY_NOT_ADDITIONAL_RUNTIME_TEST", "package_members_exact": len(members), "example_receipts_and_fact_chains_validated": len(receipts), "historical_immutable_files_checked": len(immutable), "document_local_links_checked": len(links), "json_files_parsed": len(json_files), "parent_results": {"PASS": 11, "NOT_RUN": 23}, "manifest_files_verified": manifest_count, "MODEL_LIVE_TEST": "NOT_RUN", "NEXT_PHASE_AUTHORIZED": "NO"}
if not args.manifest:
    (ROOT / "audit/phase2/delivery-validation.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result))
