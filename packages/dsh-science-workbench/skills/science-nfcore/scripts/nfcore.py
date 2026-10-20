#!/usr/bin/env python3
"""Pinned nf-core preparation and supervised invocation. No third-party imports."""
import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

LIMIT = 2 * 1024 * 1024
PIPELINE = re.compile(r"nf-core/[a-z][a-z0-9-]{1,63}\Z")
REVISION = re.compile(r"(?:[0-9a-f]{40}|v?\d+\.\d+(?:\.\d+)?(?:[-+][a-zA-Z0-9.-]+)?)\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
REMOTE = re.compile(r"(?:https|s3|gs|az|ftp)://")
HERE = Path(__file__).resolve().parent


def fail(code):
    raise ValueError("SCIENCE_NFCORE_" + code)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_small(path, limit=LIMIT):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        fail("FILE_LIMIT")
    return data


def read_json(path):
    return json.loads(read_small(path))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    with temp.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    os.replace(temp, path)


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def new_directory(path):
    target = Path(path).expanduser().absolute()
    if target.exists() or target.is_symlink():
        fail("NEW_DIRECTORY_REQUIRED")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.mkdir(mode=0o700)
    return target.resolve()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fail("METADATA_REDIRECT_DENIED")


def fetch(url):
    if not (url.startswith("https://api.github.com/repos/nf-core/") or
            url.startswith("https://raw.githubusercontent.com/nf-core/")):
        fail("SOURCE_ORIGIN_DENIED")
    request = urllib.request.Request(url, headers={"User-Agent": "science-nfcore/1", "Accept": "application/vnd.github+json"})
    with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        fail("METADATA_LIMIT")
    return data


def inspect_pipeline(pipeline, revision, out):
    if not PIPELINE.fullmatch(pipeline) or not REVISION.fullmatch(revision):
        fail("RELEASE_OR_COMMIT_REQUIRED")
    commit_url = f"https://api.github.com/repos/{pipeline}/commits/{revision}"
    commit = json.loads(fetch(commit_url)).get("sha", "")
    if not SHA.fullmatch(commit) or (SHA.fullmatch(revision) and revision != commit):
        fail("COMMIT_RESOLUTION_FAILED")
    directory = new_directory(out)
    files, missing = {}, []
    for name in ["nextflow_schema.json", "nextflow.config", "docs/usage.md", "docs/output.md", "assets/schema_input.json"]:
        url = f"https://raw.githubusercontent.com/{pipeline}/{commit}/{name}"
        try:
            data = fetch(url)
        except urllib.error.HTTPError as error:
            if error.code == 404 and name not in ["nextflow_schema.json", "nextflow.config"]:
                missing.append(name)
                continue
            raise
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        files[name] = {"sha256": digest(data), "url": url}
    result = {"format": "science-nfcore-inspection/1", "pipeline": pipeline, "requestedRevision": revision,
              "commit": commit, "resolvedFrom": commit_url, "retrievedAt": now(), "files": files,
              "optionalFilesMissing": missing, "pipelineExecution": "NOT_RUN"}
    save(directory / "inspection.json", result)
    return {**result, "directory": str(directory)}


def probe(executable, args):
    path = shutil.which(executable)
    if not path:
        return {"status": "MISSING"}
    try:
        result = subprocess.run([path, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=15, check=False)
        return {"path": path, "status": "VERSION_OBSERVED" if result.returncode == 0 else "PROBE_FAILED",
                "exitCode": result.returncode, "version": result.stdout.decode(errors="replace")[:1500]}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"path": path, "status": "PROBE_FAILED", "error": type(error).__name__}


def nfcore_python(executable):
    # The nf-core Python environment already supplies jsonschema. Do not install it into the host helper environment.
    with Path(executable).open("rb") as stream:
        line = stream.readline(2048).decode("utf-8", errors="replace").strip()
    if not line.startswith("#!"):
        fail("NFCORE_PYTHON_ENTRYPOINT_REQUIRED_USE_DOCKER_RUNTIME")
    words = shlex.split(line[2:])
    if words and Path(words[0]).name == "env":
        words = words[1:]
    if len(words) != 1 or not Path(words[0]).name.startswith("python"):
        fail("NFCORE_PYTHON_ENTRYPOINT_REQUIRED_USE_DOCKER_RUNTIME")
    interpreter = shutil.which(words[0])
    if not interpreter:
        fail("NFCORE_PYTHON_NOT_FOUND")
    return interpreter


def doctor():
    tools = {"nextflow": probe("nextflow", ["-version"]), "nf-core": probe("nf-core", ["--version"])}
    available = all(item["status"] == "VERSION_OBSERVED" for item in tools.values())
    return {"status": "CLI_PRESENT_EXECUTOR_NOT_CHECKED" if available else "RUNTIME_NOT_READY", "tools": tools,
            "runtimePaths": {name: shutil.which(name) for name in ["java", "docker", "apptainer", "singularity", "podman", "sbatch"]},
            "platform": platform.platform(), "python": platform.python_version(), "pipelineExecution": "NOT_RUN",
            "note": "Presence/version checks do not test container daemon, Java compatibility, executor, quota, data mounts or network."}


def local_identity(value, base, allow_remote=False):
    if REMOTE.match(value):
        if not allow_remote:
            fail("REMOTE_INPUT_REQUIRES_EXPLICIT_SCOPE")
        return value, {"uri": value, "verification": "REMOTE_CONTENT_NOT_CHECKED"}
    path = Path(value).expanduser()
    path = (base / path).resolve() if not path.is_absolute() else path.resolve()
    if not path.is_file() or path.stat().st_size == 0:
        fail("INPUT_MISSING_OR_EMPTY:" + str(path))
    stat = path.stat()
    return str(path), {"path": str(path), "bytes": stat.st_size, "mtimeNs": stat.st_mtime_ns,
                       "verification": "SIZE_MTIME_ONLY_NOT_CONTENT_HASHED"}


def samplesheet(path, required=(), path_columns=(), delimiter=",", allow_remote=False):
    path = Path(path).resolve()
    text = read_small(path).decode("utf-8-sig")
    reader = csv.DictReader(text.splitlines(keepends=True), delimiter=delimiter, strict=True)
    columns = reader.fieldnames or []
    if not columns or any(not c or c != c.strip() for c in columns) or len(set(columns)) != len(columns):
        fail("SAMPLESHEET_HEADER_INVALID")
    if set(required) - set(columns) or set(path_columns) - set(columns):
        fail("SAMPLESHEET_COLUMNS_MISSING")
    rows, identities, seen = [], {}, set()
    for number, row in enumerate(reader, 2):
        if None in row or any(value is None for value in row.values()):
            fail("SAMPLESHEET_WIDTH_INVALID:" + str(number))
        values = tuple(row[c] for c in columns)
        if values in seen:
            fail("DUPLICATE_COMPLETE_ROW:" + str(number))
        seen.add(values)
        for column in required:
            if not row[column].strip():
                fail("REQUIRED_VALUE_EMPTY:" + column)
        row_paths = []
        for column in path_columns:
            if not row[column].strip():  # Optional mates are interpreted by the release's schema/design.
                continue
            normal, identity = local_identity(row[column], path.parent, allow_remote)
            row[column] = normal
            identities[normal] = identity
            row_paths.append(normal)
        if len(row_paths) != len(set(row_paths)):
            fail("SAME_FILE_IN_MULTIPLE_READ_COLUMNS:" + str(number))
        rows.append(row)
    if not rows:
        fail("SAMPLESHEET_EMPTY")
    return {"status": "STRUCTURAL_CHECKS_PASS_SCHEMA_AND_DESIGN_NOT_VALIDATED", "columns": columns,
            "rows": rows, "identities": list(identities.values()), "sampleCountNotInferred": True}


def safe_relative(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or "\\" in value:
        fail("RELATIVE_OUTPUT_PATTERN_REQUIRED")
    return value


def prepare(args):
    import version_policy
    source = Path(args.inspection).resolve()
    inspection = read_json(source)
    if inspection.get("format") != "science-nfcore-inspection/1" or not PIPELINE.fullmatch(inspection.get("pipeline", "")) or not SHA.fullmatch(inspection.get("commit", "")):
        fail("PINNED_INSPECTION_REQUIRED")
    schema = read_small(source.parent / "nextflow_schema.json")
    if digest(schema) != inspection["files"]["nextflow_schema.json"]["sha256"]:
        fail("INSPECTION_SCHEMA_CHANGED")
    params_source = Path(args.params).resolve()
    params = read_json(params_source)
    if not isinstance(params, dict):
        fail("PARAMS_OBJECT_REQUIRED")
    profiles = args.profile.split(",")
    if not profiles or any(not re.fullmatch(r"[a-zA-Z0-9_-]+", item) for item in profiles):
        fail("PROFILE_INVALID")
    container_runtime = json.loads(os.environ.get("SCIENCE_NFCORE_CONTAINER", "null"))
    if container_runtime and "docker" not in profiles:
        fail("CONTAINER_RUNTIME_REQUIRES_DOCKER_PROFILE")
    if not 1 <= args.timeout_seconds <= 604800 or not 1 <= args.max_attempts <= 20:
        fail("EXECUTION_LIMIT_INVALID")
    expected = [safe_relative(value) for value in args.expect]
    if not expected:
        fail("EXPECTED_OUTPUT_REQUIRED")
    sheet = samplesheet(args.samplesheet, args.required_columns, args.path_columns, args.delimiter, args.allow_remote_inputs) if args.samplesheet else None
    identities = [] if sheet is None else sheet["identities"]
    for key in args.path_param:
        if key not in params or not isinstance(params[key], str):
            fail("PATH_PARAMETER_MISSING:" + key)
        params[key], identity = local_identity(params[key], params_source.parent, args.allow_remote_inputs)
        identities.append(identity)
    if not args.samplesheet and "input" in params and "input" not in args.path_param:
        fail("DECLARE_INPUT_PATH_PARAMETER_OR_SAMPLESHEET")
    # Read and check all config inputs before creating the new plan directory.
    configs = [read_small(path) for path in args.config]
    if configs and "," in str(Path(args.run_dir).absolute()):
        fail("CONFIG_DIRECTORY_CANNOT_CONTAIN_COMMA")
    versions = version_policy.check(inspection["pipeline"], inspection["requestedRevision"])
    if getattr(args,"version_receipt",None):
        versions=read_json(args.version_receipt)
        version_policy.verify(versions,inspection["pipeline"],inspection["requestedRevision"])
    directory = new_directory(args.run_dir)
    params["outdir"] = str(directory / "results")
    if sheet:
        sheet_name = "samplesheet.tsv" if args.delimiter == "\t" else "samplesheet.csv"
        with (directory / sheet_name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=sheet["columns"], delimiter=args.delimiter)
            writer.writeheader()
            writer.writerows(sheet["rows"])
        params["input"] = str(directory / sheet_name)
    save(directory / "params.json", params)
    (directory / "nextflow_schema.json").write_bytes(schema)
    save(directory / "inspection.json", inspection)
    config_names = []
    for index, data in enumerate(configs):
        name = f"infrastructure-{index}.config"
        (directory / name).write_bytes(data)
        config_names.append(name)
    # Capture the executable helper itself; later package updates do not silently change this plan.
    (directory / "nfcore-helper.py").write_bytes(Path(__file__).read_bytes())
    (directory / "version_policy.py").write_bytes((HERE / "version_policy.py").read_bytes())
    (directory / "run_monitor.py").write_bytes((HERE / "run_monitor.py").read_bytes())
    save(directory / "software-check.json",versions)
    frozen = {file.name: digest(file.read_bytes()) for file in directory.iterdir() if file.is_file()}
    plan = {"format": "science-nfcore-plan/1", "preparedAt": now(), "runDirectory": str(directory),
            "pipeline": inspection["pipeline"], "revision": inspection["commit"], "requestedRevision": inspection["requestedRevision"],
            "profiles": profiles, "configs": config_names, "softwareCheck":versions, "frozenFiles": frozen, "inputIdentities": identities,
            "expectedOutputs": expected, "timeoutSeconds": args.timeout_seconds, "maxAttempts": args.max_attempts,
            "parameterValidation": "NOT_RUN", "pipelineExecution": "NOT_RUN", "scientificValidation": "NOT_RUN",
            "dependencyCapture": "DECLARED_FILES_AND_CONFIG_BYTES_ONLY; ambient config, remote includes and raw content not fully locked"}
    if container_runtime:
        plan["dockerRuntime"] = container_runtime
    save(directory / "plan.json", plan)
    return {"status": "PREPARED_NOT_RUN" if versions["status"]=="READY" else "AWAITING_VERSION_DECISION", "softwareCheck":versions, "runDirectory": str(directory), "planSha256": digest(read_small(directory / "plan.json")),
            "argvPreview": command(plan, directory / "attempts" / "PREVIEW", "nfcore_preview"), "validationRequired": True}


def verify_plan(directory, expected_hash):
    directory = Path(directory).resolve()
    raw = read_small(directory / "plan.json")
    if digest(raw) != expected_hash:
        fail("PLAN_HASH_MISMATCH")
    plan = json.loads(raw)
    if plan.get("format") != "science-nfcore-plan/1" or plan.get("runDirectory") != str(directory):
        fail("PLAN_LOCATION_CHANGED")
    if not PIPELINE.fullmatch(plan.get("pipeline", "")) or not SHA.fullmatch(plan.get("revision", "")):
        fail("PINNED_PIPELINE_REQUIRED")
    if plan.get("dockerRuntime") and json.loads(os.environ.get("SCIENCE_NFCORE_CONTAINER", "null")) != plan["dockerRuntime"]:
        fail("DOCKER_RUNTIME_CHANGED_USE_RECORDED_IMAGE_AND_MOUNTS")
    for name, expected in plan["frozenFiles"].items():
        if "/" in name or "\\" in name or name in [".", ".."]:
            fail("FROZEN_FILE_PATH_INVALID")
        if digest(read_small(directory / name)) != expected:
            fail("FROZEN_FILE_CHANGED:" + name)
    if digest(Path(__file__).read_bytes()) != plan["frozenFiles"]["nfcore-helper.py"]:
        fail("HELPER_VERSION_CHANGED_USE_PLAN_COPY")
    for identity in plan["inputIdentities"]:
        if "path" not in identity:
            continue
        path = Path(identity["path"])
        if not path.is_file():
            fail("INPUT_DISAPPEARED")
        stat = path.stat()
        if stat.st_size != identity["bytes"] or stat.st_mtime_ns != identity["mtimeNs"]:
            fail("INPUT_CHANGED_PREPARE_NEW_PLAN")
    return plan


def command(plan, attempt, name, resume=None, executable="nextflow"):
    directory = Path(plan["runDirectory"])
    argv = [executable, "-log", str(attempt / "nextflow.log")]
    if plan["configs"]:
        argv += ["-c", ",".join(str(directory / config) for config in plan["configs"])]
    argv += ["run", plan["pipeline"], "-r", plan["revision"], "-profile", ",".join(plan["profiles"]),
             "-params-file", str(directory / "params.json"), "-work-dir", str(directory / "work"),
             "-name", name, "-with-report", str(attempt / "report.html"), "-with-trace", str(attempt / "trace.tsv"),
             "-with-timeline", str(attempt / "timeline.html")]
    if resume:
        argv += ["-resume", resume]
    return argv


def trace_summary(path):
    if not Path(path).is_file():
        return {"status": "MISSING", "tasks": 0}
    # Trace files can be much larger than parameters; bound parsing separately.
    text = read_small(path, 32 * LIMIT).decode("utf-8-sig")
    reader = csv.DictReader(text.splitlines(), delimiter="\t")
    if not reader.fieldnames or "status" not in reader.fieldnames:
        return {"status": "UNRECOGNIZED_TRACE", "tasks": 0}
    counts, failures, tasks = Counter(), [], 0
    for row in reader:
        tasks += 1
        counts[row.get("status", "UNKNOWN")] += 1
        if row.get("status") in ["FAILED", "ABORTED"] and len(failures) < 20:
            failures.append({key: row.get(key) for key in ["task_id", "name", "status", "exit", "native_id", "attempt"]})
    return {"status": "OBSERVED", "tasks": tasks, "attemptStatusCounts": dict(counts), "failedAttemptPreview": failures,
            "note": "Failed attempts can precede successful retries; this is not the final workflow verdict."}


def outputs(plan):
    directory = Path(plan["runDirectory"]) / "results"
    result = []
    for pattern in plan["expectedOutputs"]:
        safe_relative(pattern)
        matches = []
        total = 0
        for path in directory.glob(pattern):
            if path.is_file() and path.stat().st_size > 0:
                total += 1
                if len(matches) < 30:
                    matches.append({"path": str(path.relative_to(directory)), "bytes": path.stat().st_size})
        result.append({"pattern": pattern, "count": total, "matches": matches, "truncated": total > 30})
    return result


def launch(args):
    if not args.execute:
        fail("EXPLICIT_EXECUTE_REQUIRED")
    directory = Path(args.run_dir).resolve()
    plan = verify_plan(directory, args.expected_plan_sha256)
    import version_policy
    if "softwareCheck" not in plan:fail("LEGACY_PLAN_REQUIRES_RECORDED_EXECUTOR_VERSION_RECEIPT")
    version_policy.verify(plan["softwareCheck"],plan["pipeline"],plan["requestedRevision"])
    nextflow, nfcore = shutil.which("nextflow"), shutil.which("nf-core")
    if not nextflow or not nfcore:
        fail("RUNTIME_NOT_READY")
    lock = directory / "run.lock"
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        fail("RUN_LOCK_PRESENT_INSPECT_OWNER_AND_EXECUTOR")
    token = uuid.uuid4().hex
    with os.fdopen(descriptor, "w") as stream:
        json.dump({"pid": os.getpid(), "host": socket.gethostname(), "token": token, "created": now()}, stream)
    child, stop_requested, timed_out = None, False, False
    attempt, result = None, None
    old_handlers = {}

    def stop(signum, _frame):
        nonlocal stop_requested
        stop_requested = True
        if child is not None and child.poll() is None:
            child.terminate()

    for sig in [signal.SIGINT, signal.SIGTERM]:
        old_handlers[sig] = signal.signal(sig, stop)
    try:
        # Admission is repeated under the exclusive directory lock, not before it.
        history = sorted((directory / "attempts").glob("*/result.json"))
        if len(history) >= plan["maxAttempts"]:
            fail("ATTEMPT_LIMIT_EXHAUSTED")
        prior_observation = None
        if args.from_run:
            previous = [read_json(path) for path in history if read_json(path).get("runName") == args.from_run]
            if not previous or not previous[-1].get("nextflowStarted"):
                fail("EXACT_RECORDED_RUN_REQUIRED")
            if previous[-1].get("state") in ["RUNNING", "STOP_REQUESTED_STATE_UNKNOWN", "SUPERVISOR_FAILED_STATE_UNKNOWN"]:
                if not args.prior_stop_evidence:
                    fail("PRIOR_EXECUTOR_STATE_REQUIRES_VERIFICATION")
                proof = read_small(args.prior_stop_evidence)
                if not proof.strip():
                    fail("PRIOR_STOP_EVIDENCE_EMPTY")
                prior_observation = {"sha256": digest(proof), "verification": "USER_OR_AGENT_REPORTED_NOT_INDEPENDENTLY_CHECKED"}
            if not (directory / ".nextflow/cache").is_dir() or not (directory / "work").is_dir():
                fail("RESUME_CACHE_AND_WORK_REQUIRED")
        elif history:
            fail("EXISTING_ATTEMPT_USE_EXPLICIT_RESUME_OR_NEW_PLAN")
        attempt = directory / "attempts" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + token[:8])
        attempt.mkdir(parents=True)
        name = "science_nf_" + token[:12]
        argv = command(plan, attempt, name, args.from_run, nextflow)
        result = {"state": "VALIDATING", "runName": name, "resumeFrom": args.from_run, "started": now(),
                  "planSha256": args.expected_plan_sha256, "cwd": str(directory), "argv": argv,
                  "versions": {"nextflow": probe("nextflow", ["-version"]), "nf-core": probe("nf-core", ["--version"])},
                  "nextflowStarted": False, "scientificValidation": "NOT_RUN", "rawInputs": "NOT_BUNDLED"}
        if prior_observation:
            (attempt / "prior-stop-evidence.txt").write_bytes(proof)
            result["priorStopObservation"] = prior_observation
        save(attempt / "result.json", result)
        save(directory / "current.json", {"attempt": str(attempt.relative_to(directory)), "runName": name})
        import run_monitor
        monitor_project = Path.cwd() if directory.is_relative_to(Path.cwd()) else directory.parent
        run_monitor.register(monitor_project, directory)
        validation_argv = [nfcore, "pipelines", "schema", "validate", str(directory / "nextflow_schema.json"), str(directory / "params.json")]
        # nf-core/tools 4.1 can log invalid parameters but return zero. Require a separate JSON Schema result.
        schema_argv = [nfcore_python(nfcore), "-c",
                       "import json,sys,jsonschema; schema=json.load(open(sys.argv[1])); params=json.load(open(sys.argv[2])); jsonschema.validate(params,schema); print('JSON_SCHEMA_VALIDATION_PASS')",
                       str(directory / "nextflow_schema.json"), str(directory / "params.json")]
        schema_exit = None
        with (attempt / "schema-validation.log").open("wb") as log:
            validation = subprocess.run(validation_argv, cwd=directory, stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=120, check=False)
            if validation.returncode == 0 and not stop_requested:
                schema_check = subprocess.run(schema_argv, cwd=directory, stdin=subprocess.DEVNULL, stdout=log,
                                              stderr=subprocess.STDOUT, timeout=30, check=False)
                schema_exit = schema_check.returncode
        validation_exit = validation.returncode or schema_exit
        result["validation"] = {"argv": validation_argv, "exitCode": validation_exit, "cliExitCode": validation.returncode,
                                "schemaArgv": schema_argv, "schemaExitCode": schema_exit}
        if validation_exit or stop_requested:
            result.update(state="PARAMETER_VALIDATION_FAILED" if validation_exit else "STOP_REQUESTED_STATE_UNKNOWN", ended=now())
            save(attempt / "result.json", result)
            return {**result, "attemptDirectory": str(attempt)}
        result.update(state="RUNNING", nextflowStarted=True)
        save(attempt / "result.json", result)
        with (attempt / "console.log").open("wb") as log:
            child = subprocess.Popen(argv, cwd=directory, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            result["launcherPid"] = child.pid
            save(attempt / "result.json", result)
            deadline = time.monotonic() + plan["timeoutSeconds"]
            stop_at = None
            while child.poll() is None:
                if time.monotonic() >= deadline:
                    timed_out = True
                    stop(signal.SIGTERM, None)
                if stop_requested:
                    stop_at = stop_at or time.monotonic()
                    if time.monotonic() - stop_at > 10:
                        child.kill()
                time.sleep(0.1)
        output = outputs(plan)
        trace = trace_summary(attempt / "trace.tsv")
        reports = {name: (attempt / name).is_file() and (attempt / name).stat().st_size > 0 for name in ["report.html", "trace.tsv", "timeline.html"]}
        state = ("STOP_REQUESTED_STATE_UNKNOWN" if stop_requested else "EXECUTION_FAILED" if child.returncode else
                 "OUTPUTS_INCOMPLETE" if not all(item["count"] for item in output) else
                 "EXECUTION_EVIDENCE_INCOMPLETE" if not all(reports.values()) or not trace["tasks"] else "EXECUTION_COMPLETED_OUTPUTS_PRESENT")
        result.update(state=state, ended=now(), exitCode=child.returncode, timedOut=timed_out, expectedOutputs=output, trace=trace, reports=reports)
        save(attempt / "result.json", result)
        return {**result, "attemptDirectory": str(attempt)}
    except BaseException as error:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=10)
        if attempt is not None and result is not None:
            result.update(state="SUPERVISOR_FAILED_STATE_UNKNOWN", ended=now(), error=type(error).__name__)
            save(attempt / "result.json", result)
        raise
    finally:
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
        if lock.exists() and read_json(lock).get("token") == token:
            lock.unlink()


def status(directory):
    directory = Path(directory).resolve()
    plan = read_json(directory / "plan.json")
    current = read_json(directory / "current.json") if (directory / "current.json").exists() else None
    value = read_json(directory / current["attempt"] / "result.json") if current else None
    return {"runDirectory": str(directory), "pipeline": plan["pipeline"], "revision": plan["revision"],
            "planSha256": digest(read_small(directory / "plan.json")), "recordedState": value["state"] if value else "PREPARED_NOT_RUN",
            "owner": read_json(directory / "run.lock") if (directory / "run.lock").exists() else None,
            "latestAttempt": current, "result": value, "liveExecutorStatus": "NOT_QUERIED", "scientificValidation": "NOT_RUN"}


def csv_list(text):
    return [item.strip() for item in text.split(",") if item.strip()]


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("catalog", help="Curated routing entries, not the complete live nf-core catalogue")
    commands.add_parser("doctor", help="Observe installed CLI versions; install nothing")
    commands.add_parser("list", help="Invoke the installed nf-core live pipeline catalogue")
    docker = commands.add_parser("docker", help="Run the tools inside the bundled Docker runtime")
    docker.add_argument("docker_args", nargs=argparse.REMAINDER)
    remote = commands.add_parser("remote", help="Use an existing SSH alias for server-side Docker workflows and verified result recovery")
    remote.add_argument("remote_args", nargs=argparse.REMAINDER)
    versions = commands.add_parser("versions")
    versions.add_argument("--pipeline",required=True)
    versions.add_argument("--revision",required=True)
    versions.add_argument("--out",required=True)
    decide = commands.add_parser("choose-versions")
    decide.add_argument("--receipt",required=True)
    decide.add_argument("--out",required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--pipeline", required=True)
    inspect.add_argument("--revision", required=True)
    inspect.add_argument("--out", required=True)
    for command_name in ["sheet", "prepare"]:
        sub = commands.add_parser(command_name)
        sub.add_argument("--samplesheet", required=command_name == "sheet")
        sub.add_argument("--required-columns", type=csv_list, default=[])
        sub.add_argument("--path-columns", type=csv_list, default=[])
        sub.add_argument("--delimiter", choices=[",", "tab"], default=",")
        sub.add_argument("--allow-remote-inputs", action="store_true")
        if command_name == "prepare":
            sub.add_argument("--version-receipt")
            sub.add_argument("--inspection", required=True)
            sub.add_argument("--params", required=True)
            sub.add_argument("--run-dir", required=True)
            sub.add_argument("--profile", default="docker")
            sub.add_argument("--config", action="append", default=[])
            sub.add_argument("--path-param", action="append", default=[])
            sub.add_argument("--expect", action="append", required=True)
            sub.add_argument("--timeout-seconds", type=int, default=3600)
            sub.add_argument("--max-attempts", type=int, default=2)
    for command_name in ["launch", "resume"]:
        sub = commands.add_parser(command_name)
        sub.add_argument("--run-dir", required=True)
        sub.add_argument("--expected-plan-sha256", required=True)
        sub.add_argument("--execute", action="store_true")
        sub.add_argument("--from-run", required=command_name == "resume")
        sub.add_argument("--prior-stop-evidence", help="Recorded external verification that prior launcher and executor tasks stopped; not independently verified by this helper")
    sub = commands.add_parser("status")
    sub.add_argument("--run-dir", required=True)
    return root


def main():
    args = parser().parse_args()
    if args.command == "docker":
        from docker_runtime import main as docker_main
        return docker_main(args.docker_args)
    if args.command == "remote":
        from remote import main as remote_main
        return remote_main(args.remote_args)
    if getattr(args, "delimiter", None) == "tab":
        args.delimiter = "\t"
    if args.command == "catalog":
        value = read_json(HERE.parent / "references/catalog.json")
    elif args.command == "doctor":
        value = doctor()
    elif args.command == "list":
        executable = shutil.which("nf-core")
        if not executable:
            fail("NF_CORE_TOOLS_MISSING_USE_OFFICIAL_CATALOGUE")
        return subprocess.run([executable, "pipelines", "list", "--json"], check=False, timeout=90).returncode
    elif args.command == "inspect":
        value = inspect_pipeline(args.pipeline, args.revision, args.out)
    elif args.command == "sheet":
        sheet = samplesheet(args.samplesheet, args.required_columns, args.path_columns, args.delimiter, args.allow_remote_inputs)
        value = {**sheet, "rows": len(sheet["rows"]), "identities": sheet["identities"][:30], "identitiesTruncated": len(sheet["identities"]) > 30}
    elif args.command=="versions":
        import version_policy
        value=version_policy.check(args.pipeline,args.revision);save(args.out,value)
    elif args.command=="choose-versions":
        import version_policy
        value=version_policy.choose(read_json(args.receipt));save(args.out,value)
    elif args.command == "prepare":
        value = prepare(args)
    elif args.command in ["launch", "resume"]:
        value = launch(args)
    else:
        value = status(args.run_dir)
    emit(value)
    return 0 if args.command not in ["launch", "resume"] or value["state"] == "EXECUTION_COMPLETED_OUTPUTS_PRESENT" else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError, csv.Error, KeyError) as error:
        emit({"status": "ERROR", "error": str(error)[:1500], "pipelineSuccess": "NOT_ESTABLISHED"})
        sys.exit(1)
