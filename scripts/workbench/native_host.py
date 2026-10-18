#!/usr/bin/env python3
"""Create and control a credential-free, loopback-only DSH integration host."""

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LAYOUT = ROOT / ".science-workbench-test.json"
LOOPBACK_HOST = "127.0.0.1"
LOCKED_RELEASE_SHA256 = {
    "0.10.0-dev.10": "db3bebaf87bc8726d9137ee57c2b016d90914cf06510756b318986dbf092d4d1",
    "0.10.0-dev.9": "711f23e5957a33b3c6967223564f159801e87bd5a61131c60581aea3ef2d7415",
    "0.10.0-dev.8": "f44ee0a264395979b660b11c46893980400c950a5c069d22226c5d5d57838232",
    "0.10.0-dev.7": "0184c7c30a067392125b52ad72186e6adfa77ffcd368e306e21b67254665d33e",
    "0.10.0-dev.6": "aec4f45f3d5a48489726287a66739f87df294405ed928b53de37bb1655f6f2e7",
    "0.10.0-dev.5": "76f6400544e9489086495ba15c95444dac9243cae210c60d760725f7c8e6c6b0",
    "0.10.0-dev.4": "092c33d4282622c94b5f3cf2d4eceda01a3885ef5dc100c1b0e71443c54c8a77",
    "0.10.0-dev.3": "028639be8ed4fd2575c69170b8a5c2ad32e9c7b7d44400c090d3870394eade5a",
    "0.10.0-dev.1": "7a20cf163dd4e1fd717515a65218ae9cf779a6d9c638d983ba6d4abd0a9ee25e",
    "0.9.6": "314d04f8d4b2adcf0fc2c87a35785f0f9d2cbabb504fb79fe9105a5c586b1832",
    "0.9.2": "42bdff652e4fb8f34d372ea0583196974836a41d524c1d658c7fca640a283a68",
    "0.9.3": "bf65385d54bb4c2c5a78e48a85686b04a8a486971767650889f16c57602a24bc",
    "0.9.4": "e03ee20ed76e010486f8b745b01f724ffd4e7e376252cd4d3c7b9f0c5ffb5120",
}


class ConfigurationError(ValueError):
    pass


def absolute_path(value, label):
    if not isinstance(value, (str, os.PathLike)):
        raise ConfigurationError(f"{label} must be an absolute path")
    path = Path(value)
    if not path.is_absolute():
        raise ConfigurationError(f"{label} must be an absolute path: {value}")
    return path.resolve(strict=False)


def executable_path(value, label):
    path = absolute_path(value, label)
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ConfigurationError(f"{label} must be an existing executable: {path}")
    return path.resolve()


def readable_file(value, label):
    path = absolute_path(value, label)
    if not path.is_file() or not os.access(path, os.R_OK):
        raise ConfigurationError(f"{label} must be an existing readable file: {path}")
    return path.resolve()


def existing_directory(value, label):
    path = absolute_path(value, label)
    if not path.is_dir():
        raise ConfigurationError(f"{label} must be an existing directory: {path}")
    return path.resolve()


def pack(source, target):
    manifest = json.loads((source / "package.json").read_text())
    files = [source / "package.json"]
    for name in manifest["files"]:
        candidate = source / name
        if not candidate.exists():
            continue
        if candidate.is_dir():
            files.extend(
                path
                for path in candidate.rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            )
        else:
            files.append(candidate)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as output, gzip.GzipFile(
        filename="", fileobj=output, mode="wb", mtime=0
    ) as compressed, tarfile.open(fileobj=compressed, mode="w") as archive:
        for path in sorted(set(files)):
            data = path.read_bytes()
            info = tarfile.TarInfo("package/" + path.relative_to(source).as_posix())
            info.size = len(data)
            info.mode = (
                0o755
                if path.stat().st_mode & 0o111
                or path.parent.name == "bin"
                or path.name == "server.mjs"
                else 0o644
            )
            archive.addfile(info, io.BytesIO(data))


def environment(layout, allow_network=False):
    area = Path(layout["area"])
    return {
        "PATH": str(area / "bin") + ":/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(area / "home"),
        "TMPDIR": str(area / "tmp"),
        "DSH_HOME": str(area / "dsh-home"),
        "XDG_CONFIG_HOME": str(area / "home/config"),
        "XDG_CACHE_HOME": str(area / "home/cache"),
        "XDG_DATA_HOME": str(area / "home/data"),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "R_ENVIRON_USER": "/dev/null",
        "R_PROFILE_USER": "/dev/null",
        "R_ENVIRON": "/dev/null",
        "R_PROFILE": "/dev/null",
        "R_LIBS_USER": layout.get("rLibrary", str(area / "r-library")),
        "R_LIBS_SITE": str(area / "r-site-library"),
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "TZ": "UTC",
        "LANG": "C.UTF-8",
        "CI": "1",
        "NO_COLOR": "1",
        "npm_config_ignore_scripts": "true",
        "npm_config_cache": str(area / "home/npm"),
        "npm_config_offline": "false" if allow_network else "true",
        "PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
    }


def new_log_path(root, stem):
    root.mkdir(parents=True, exist_ok=True)
    first = root / f"{stem}.log"
    if not first.exists():
        return first
    suffix = time.time_ns()
    candidate = root / f"{stem}-{suffix}.log"
    while candidate.exists():
        suffix += 1
        candidate = root / f"{stem}-{suffix}.log"
    return candidate


def verify_release(path, version):
    expected = LOCKED_RELEASE_SHA256.get(version)
    if not expected:
        raise ConfigurationError(f"no locked release hash for version {version}")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise ConfigurationError(
            f"release SHA-256 mismatch for {path}: expected {expected}, got {actual}"
        )
    return actual


def write_profile_config(layout):
    area = Path(layout["area"])
    disabled = [
        "llm-deepseek",
        "llm-deepseek-account",
        "llm-pi-ai",
        "session-log-deepseek",
        "session-telemetry-otel",
        "session-title-llm",
        "plugin-package-inventory-deepseek",
        "deepseek-account",
        "command-feedback",
        "message-feedback",
        "open-in-app",
        "directory-picker",
        "account-controller",
        "workspace-changes",
        "ui-deliverables",
    ]
    patch = [{"id": item, "disabled": True} for item in disabled]
    patch.extend(
        [
            {
                "id": "agent-default-model",
                "config": {"provider": "science-fixture", "model": "fixture"},
            },
            {"id": "agent-preset-registry", "config": {"default": "science"}},
            {
                "id": "sandbox-policy",
                "config": {
                    "mode": "workspace-write",
                    "workspaceRoot": str(area / "project"),
                },
            },
            {
                "id": "science-workbench-service",
                "config": {
                    "stateRoot": str(area / "dsh-home/science-workbench"),
                    "python": layout["python"],
                    "r": layout["r"],
                    "reviewerEnabled": True,
                    "reviewerProvider": "science-fixture",
                    "reviewerModel": "fixture",
                },
            },
            {"id": "preset-cordis", "disabled": True},
            {
                "insert": [
                    {
                        "id": "directory-picker-browse",
                        "name": "@deepseek-ai/dsh-host-directory-picker-browse",
                    },
                    {
                        "id": "ui-directory-picker-browse",
                        "name": "@deepseek-ai/dsh-client-ui-directory-picker-browse",
                    },
                ]
            },
        ]
    )
    profile = area / "dsh-home/profiles/workbench"
    profile.mkdir(parents=True, exist_ok=True)
    (profile / "cordis.patch.yml").write_text(json.dumps(patch, indent=2) + "\n")


def initialize(args):
    area = absolute_path(args.area, "area")
    layout_path = absolute_path(args.layout, "layout")
    audit_root = absolute_path(args.audit_root, "audit root")
    node = executable_path(args.node, "node")
    cli = readable_file(args.cli, "DSH CLI")
    python = executable_path(args.python, "python")
    r = executable_path(args.r, "Rscript")
    pnpm = executable_path(args.pnpm, "pnpm")
    nfcore_inspection = (
        existing_directory(args.nfcore_inspection, "nf-core inspection")
        if args.nfcore_inspection
        else None
    )
    docker_readiness = (
        readable_file(args.docker_readiness, "Docker readiness")
        if args.docker_readiness
        else None
    )
    docker_build = (
        readable_file(args.docker_build, "Docker build record")
        if args.docker_build
        else None
    )
    if args.host != LOOPBACK_HOST:
        raise ConfigurationError(f"loopback host must be {LOOPBACK_HOST}")
    if not 1 <= args.port <= 65535:
        raise ConfigurationError("port must be between 1 and 65535")
    if area.exists() and any(area.iterdir()):
        raise ConfigurationError(f"area must not be non-empty: {area}")
    if layout_path.exists():
        raise ConfigurationError(f"layout already exists: {layout_path}")

    for relative in (
        "bin",
        "home",
        "home/config",
        "home/cache",
        "home/data",
        "home/npm",
        "tmp",
        "logs",
        "releases",
        "r-library",
        "r-site-library",
        "project",
        "other-project",
        "dsh-home/profiles/workbench",
    ):
        (area / relative).mkdir(parents=True, exist_ok=True)
    audit_root.mkdir(parents=True, exist_ok=True)
    for name, target in {
        "node": node,
        "python": python,
        "python3": python,
        "Rscript": r,
        "pnpm": pnpm,
    }.items():
        (area / "bin" / name).symlink_to(target)
    (area / "project/data.csv").write_text(
        "group,value\ncontrol,1\ncontrol,2\ncontrol,3\ntreated,4\ntreated,5\ntreated,6\n"
    )
    profile_manifest = {
        "name": "science-workbench-integration-profile",
        "private": True,
        "dsh": {
            "profile": {
                "bundles": ["@deepseek-ai/dsh-base", "@deepseek-ai/dsh-web-app"]
            }
        },
    }
    (area / "dsh-home/profiles/workbench/package.json").write_text(
        json.dumps(profile_manifest, indent=2) + "\n"
    )
    layout = {
        "area": str(area),
        "cli": str(cli),
        "node": str(node),
        "python": str(python),
        "r": str(r),
        "rLibrary": str(area / "r-library"),
        "pnpm": str(pnpm),
        "auditRoot": str(audit_root),
        "host": args.host,
        "port": args.port,
        "profile": "workbench",
        "externalModel": "DISABLED",
        "networkIsolation": "CREDENTIAL_ENV_AND_NPM_OFFLINE_ONLY",
    }
    if nfcore_inspection:
        layout["nfcoreInspection"] = str(nfcore_inspection)
    if docker_readiness:
        layout["dockerReadiness"] = str(docker_readiness)
    if docker_build:
        layout["dockerBuild"] = str(docker_build)
    write_profile_config(layout)
    layout_path.parent.mkdir(parents=True, exist_ok=True)
    layout_path.write_text(json.dumps(layout, indent=2) + "\n")
    print(json.dumps(layout, indent=2))


def load_layout(value, command=None):
    path = absolute_path(value, "layout")
    if not path.is_file():
        raise ConfigurationError(f"layout does not exist: {path}")
    layout = json.loads(path.read_text())
    required = {
        "area",
        "cli",
        "node",
        "python",
        "r",
        "pnpm",
        "auditRoot",
        "host",
        "port",
        "profile",
        "externalModel",
    }
    missing = sorted(required - layout.keys())
    if missing:
        raise ConfigurationError("layout is missing fields: " + ", ".join(missing))
    area = existing_directory(layout["area"], "area")
    if area in (Path("/"), Path.home().resolve()):
        raise ConfigurationError("area must be a specific isolated directory")
    layout["area"] = str(area)
    runtime_required = command not in ("stop", "status")
    layout["auditRoot"] = str(
        existing_directory(layout["auditRoot"], "audit root")
        if runtime_required
        else absolute_path(layout["auditRoot"], "audit root")
    )
    for field, label, loader in (
        ("node", "node", executable_path),
        ("cli", "DSH CLI", readable_file),
        ("python", "python", executable_path),
        ("r", "Rscript", executable_path),
        ("pnpm", "pnpm", executable_path),
    ):
        layout[field] = str(
            loader(layout[field], label)
            if runtime_required
            else absolute_path(layout[field], label)
        )
    if layout["host"] != LOOPBACK_HOST:
        raise ConfigurationError(f"layout loopback host must be {LOOPBACK_HOST}")
    if isinstance(layout["port"], bool) or not isinstance(layout["port"], int):
        raise ConfigurationError("layout port must be an integer")
    if not 1 <= layout["port"] <= 65535:
        raise ConfigurationError("layout port must be between 1 and 65535")
    if layout["profile"] != "workbench":
        raise ConfigurationError("test layout profile must be workbench")
    if layout["externalModel"] != "DISABLED":
        raise ConfigurationError("test layout must keep external models disabled")
    if layout.get("networkIsolation", "CREDENTIAL_ENV_AND_NPM_OFFLINE_ONLY") != "CREDENTIAL_ENV_AND_NPM_OFFLINE_ONLY":
        raise ConfigurationError("test layout network isolation declaration changed")
    layout["networkIsolation"] = "CREDENTIAL_ENV_AND_NPM_OFFLINE_ONLY"
    r_library = absolute_path(
        layout.get("rLibrary", str(area / "r-library")),
        "R library",
    )
    if not r_library.is_relative_to(area):
        raise ConfigurationError("R library must remain inside the isolated area")
    if runtime_required:
        r_library.mkdir(parents=True, exist_ok=True)
        (area / "r-site-library").mkdir(parents=True, exist_ok=True)
    layout["rLibrary"] = str(r_library)
    for field, label in (
        ("nfcoreInspection", "nf-core inspection"),
        ("dockerReadiness", "Docker readiness"),
        ("dockerBuild", "Docker build record"),
    ):
        if field in layout:
            layout[field] = str(absolute_path(layout[field], label))
    return layout


def pack_snapshot(source, directory, stem):
    """Use an immutable, content-addressed spec so pnpm cannot reuse old bytes."""
    directory.mkdir(parents=True, exist_ok=True)
    temporary = directory / f"{stem}-pending-{time.time_ns()}.tgz"
    pack(source, temporary)
    digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
    target = directory / f"{stem}-{digest}.tgz"
    if target.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            temporary.unlink()
            raise ConfigurationError("cached development snapshot has changed bytes")
        temporary.unlink()
    else:
        temporary.replace(target)
    return target


def install(layout, release, allow_network=False):
    area = Path(layout["area"])
    write_profile_config(layout)
    driver = pack_snapshot(ROOT / "tests/workbench/driver", area / "releases", "driver")
    manifest = json.loads(
        (ROOT / "packages/dsh-science-workbench/package.json").read_text()
    )
    if release:
        target = ROOT / "dist" / f"{manifest['name']}-{manifest['version']}.tgz"
        if not target.is_file():
            raise ConfigurationError(f"release package does not exist: {target}")
        release_sha256 = verify_release(target, manifest["version"])
    else:
        target = pack_snapshot(ROOT / "packages/dsh-science-workbench", area / "releases", "science-development")
        release_sha256 = None
    log_path = new_log_path(
        Path(layout["auditRoot"]), "install-release" if release else "install"
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        layout["node"],
        layout["cli"],
        "plugin",
        "--profile",
        layout["profile"],
        "add",
        str(target),
        str(driver),
    ]
    with log_path.open("w") as log:
        result = subprocess.run(
            command,
            env=environment(layout, allow_network=allow_network),
            cwd=area,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    print(
        json.dumps(
            {
                "exitCode": result.returncode,
                "log": str(log_path),
                "area": str(area),
                "release": release,
                "releaseSha256": release_sha256,
                "networkDependencyPreparation": allow_network,
            }
        )
    )
    return result.returncode


def write_record(path, value):
    temporary = path.with_name(path.name + f".tmp-{os.getpid()}-{time.time_ns()}")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    os.replace(temporary, path)


def process_identity(pid):
    """Return Linux process identity fields that are stable across PID reuse."""
    try:
        raw = (Path("/proc") / str(pid) / "cmdline").read_bytes()
        argv = [item.decode(errors="surrogateescape") for item in raw.split(b"\0") if item]
        stat = (Path("/proc") / str(pid) / "stat").read_text()
        fields = stat.rsplit(")", 1)[1].split()
        return {
            "argv": argv,
            "state": fields[0],
            "startToken": fields[19],
            "processGroup": os.getpgid(pid),
            "session": os.getsid(pid),
        }
    except (FileNotFoundError, ProcessLookupError, PermissionError, IndexError, OSError):
        return None


def same_kernel_instance(record, identity):
    return bool(
        identity
        and identity["startToken"] == record.get("startToken")
        and identity["processGroup"] == record.get("processGroup")
        and identity["session"] == record.get("session")
        and identity["processGroup"] == record.get("pid")
        and identity["session"] == record.get("pid")
    )


def identity_matches(record, identity):
    return bool(
        same_kernel_instance(record, identity)
        and identity["argv"] == record.get("command")
    )


def owned_process(record):
    return identity_matches(record, process_identity(record.get("pid")))


def process_group_members(process_group):
    result = subprocess.run(
        ["/bin/ps", "-e", "-o", "pid=", "-o", "pgid=", "-o", "stat="],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise ConfigurationError("could not inspect process-group membership")
    members = []
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and int(parts[1]) == process_group and "Z" not in parts[2]:
            members.append(int(parts[0]))
    return members


def port_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


def ready(layout, readiness_nonce):
    if not isinstance(readiness_nonce, str) or not readiness_nonce:
        return False
    request = urllib.request.Request(
        f"http://{layout['host']}:{layout['port']}/science-test",
        data=b'{"op":"ready"}',
        headers={
            "content-type": "application/json",
            "x-science-test": "owned-isolated-fixture",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=0.5) as response:
            value = json.loads(response.read())
    except (OSError, urllib.error.URLError, json.JSONDecodeError):
        return False
    providers = value.get("providers") if isinstance(value, dict) else None
    return (
        isinstance(providers, list)
        and len(providers) == 1
        and providers[0].get("id") == "science-fixture"
        and value.get("readinessNonce") == readiness_nonce
    )


def terminate_owned(record, timeout=30):
    process_group = record.get("processGroup")
    session = record.get("session")
    pid = record.get("pid")
    if process_group != pid or session != pid or not isinstance(pid, int):
        raise ConfigurationError("invalid owned process-group record")
    leader = process_identity(pid)
    if leader and not identity_matches(record, leader):
        exited_original_leader = (
            same_kernel_instance(record, leader)
            and leader.get("state") == "Z"
            and leader.get("argv") == []
        )
        if not exited_original_leader:
            raise ConfigurationError("refusing to stop a reused or changed leader process")
    members = process_group_members(process_group)
    if not members:
        return
    for member in members:
        identity = process_identity(member)
        if identity is None:
            continue
        if identity["processGroup"] != process_group or identity["session"] != session:
            raise ConfigurationError("refusing to stop an unverified process-group member")
    try:
        os.killpg(process_group, signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not process_group_members(process_group):
            return
        time.sleep(0.1)
    raise ConfigurationError(
        f"owned host process group did not stop within {timeout:g} seconds"
    )


def fail_started_process(record, pid_path, process):
    """Persist a failed start and reap the leader after safe group cleanup."""
    cleanup_error = None
    try:
        terminate_owned(record)
    except ConfigurationError as error:
        cleanup_error = str(error)
    if cleanup_error is None:
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            cleanup_error = "owned host leader was not reaped after process-group cleanup"
    else:
        process.poll()
    record.update(status="START_FAILED", exitCode=process.returncode)
    if cleanup_error:
        record["cleanupError"] = cleanup_error
    write_record(pid_path, record)
    return cleanup_error


def start(layout, ready_timeout=30):
    area = Path(layout["area"])
    write_profile_config(layout)
    pid_path = area / "host-process.json"
    if not 0.1 <= ready_timeout <= 600:
        raise ConfigurationError("readiness timeout must be between 0.1 and 600 seconds")
    start_lock = area / "host-start.lock"
    try:
        lock_descriptor = os.open(start_lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ConfigurationError("host start lock exists; inspect a concurrent or interrupted start")
    with os.fdopen(lock_descriptor, "w") as stream:
        stream.write(json.dumps({"pid": os.getpid(), "created": time.time()}))
    log_path = Path(layout["auditRoot"]) / "host.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        layout["node"],
        layout["cli"],
        "--profile",
        layout["profile"],
        "--host",
        layout["host"],
        "--port",
        str(layout["port"]),
        "--no-open",
    ]
    readiness_nonce = secrets.token_urlsafe(32)
    try:
        if pid_path.exists():
            previous = json.loads(pid_path.read_text())
            previous_pid = previous.get("pid")
            if (
                not isinstance(previous_pid, int)
                or previous.get("processGroup") != previous_pid
                or previous.get("session") != previous_pid
            ):
                raise ConfigurationError("existing host ownership record is invalid")
            previous_members = process_group_members(previous_pid)
            if previous_members:
                if owned_process(previous):
                    raise ConfigurationError(
                        f"owned host is already running: {previous_pid}"
                    )
                terminate_owned(previous)
                previous["status"] = "STALE_GROUP_CLEANED"
                write_record(pid_path, previous)
        if port_open(layout["host"], layout["port"]):
            raise ConfigurationError(
                f"loopback port is already in use: {layout['host']}:{layout['port']}"
            )
        with log_path.open("a") as log:
            child_environment = environment(layout)
            child_environment["SCIENCE_TEST_NONCE"] = readiness_nonce
            process = subprocess.Popen(
                command,
                cwd=area / "project",
                env=child_environment,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        identity = None
        for _ in range(200):
            identity = process_identity(process.pid)
            if (identity and identity["argv"] == command) or process.poll() is not None:
                break
            time.sleep(0.01)
        if identity is None or identity["argv"] != command:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
            record = {
                "pid": process.pid,
                "command": command,
                "log": str(log_path),
                "status": "START_FAILED",
                "exitCode": process.returncode,
            }
            write_record(pid_path, record)
            raise ConfigurationError(
                f"could not establish an exact process identity; see {log_path}"
            )
        record = {
            "pid": process.pid,
            "command": command,
            "log": str(log_path),
            "status": "STARTING",
            "readinessNonce": readiness_nonce,
            **(identity or {}),
        }
        write_record(pid_path, record)
        deadline = time.monotonic() + ready_timeout
        while time.monotonic() < deadline:
            exit_code = process.poll()
            if exit_code is not None:
                cleanup_error = fail_started_process(record, pid_path, process)
                suffix = f"; cleanup failed: {cleanup_error}" if cleanup_error else ""
                raise ConfigurationError(
                    f"owned host exited before readiness with code {exit_code}{suffix}; see {log_path}"
                )
            current_identity = process_identity(process.pid)
            if not identity_matches(record, current_identity):
                cleanup_error = fail_started_process(record, pid_path, process)
                suffix = f"; cleanup failed: {cleanup_error}" if cleanup_error else ""
                raise ConfigurationError(
                    f"owned host identity changed before readiness{suffix}; see {log_path}"
                )
            if ready(layout, readiness_nonce):
                final_identity = process_identity(process.pid)
                if not identity_matches(record, final_identity):
                    cleanup_error = fail_started_process(record, pid_path, process)
                    suffix = f"; cleanup failed: {cleanup_error}" if cleanup_error else ""
                    raise ConfigurationError(
                        f"owned host identity changed while accepting readiness{suffix}; see {log_path}"
                    )
                record.update(final_identity)
                record["status"] = "RUNNING"
                write_record(pid_path, record)
                print(json.dumps(record))
                return
            time.sleep(0.1)
        cleanup_error = fail_started_process(record, pid_path, process)
        suffix = f"; cleanup failed: {cleanup_error}" if cleanup_error else ""
        raise ConfigurationError(f"owned host did not become ready{suffix}; see {log_path}")
    finally:
        start_lock.unlink(missing_ok=True)


def stop(layout):
    area = Path(layout["area"])
    pid_path = area / "host-process.json"
    if not pid_path.is_file():
        print(json.dumps({"status": "NOT_RUNNING"}))
        return
    record = json.loads(pid_path.read_text())
    terminate_owned(record)
    if port_open(layout["host"], layout["port"]):
        raise ConfigurationError("owned process stopped but the loopback port is still open")
    record["status"] = "STOPPED"
    write_record(pid_path, record)
    print(json.dumps({"status": "STOPPED", "pid": record["pid"]}))


def status(layout):
    pid_path = Path(layout["area"]) / "host-process.json"
    if not pid_path.is_file():
        print(json.dumps({"status": "NOT_RUNNING"}))
        return
    record = json.loads(pid_path.read_text())
    identity = process_identity(record.get("pid"))
    identity_owned = identity_matches(record, identity)
    state = (
        "RUNNING"
        if identity_owned and ready(layout, record.get("readinessNonce"))
        else "NOT_RUNNING"
    )
    exited_original_leader = (
        same_kernel_instance(record, identity)
        and identity.get("state") == "Z"
        and identity.get("argv") == []
    )
    if identity and not identity_owned and not exited_original_leader:
        state = "OWNERSHIP_MISMATCH"
    print(
        json.dumps(
            {"status": state, "pid": record["pid"], "log": record["log"]}
        )
    )


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    subcommands = result.add_subparsers(dest="command", required=True)
    init = subcommands.add_parser("init")
    init.add_argument("--area", required=True)
    init.add_argument("--layout", required=True)
    init.add_argument("--node", required=True)
    init.add_argument("--cli", required=True)
    init.add_argument("--python", required=True)
    init.add_argument("--r", required=True)
    init.add_argument("--pnpm", required=True)
    init.add_argument("--audit-root", required=True)
    init.add_argument("--nfcore-inspection")
    init.add_argument("--docker-readiness")
    init.add_argument("--docker-build")
    init.add_argument("--host", default="127.0.0.1")
    init.add_argument("--port", type=int, required=True)
    for name in ("install", "install-release", "start", "stop", "status"):
        command = subcommands.add_parser(name)
        command.add_argument("--layout", default=str(DEFAULT_LAYOUT))
        if name == "start":
            command.add_argument("--ready-timeout", type=float, default=30)
        if name in ("install", "install-release"):
            command.add_argument("--allow-network", action="store_true")
    return result


def main():
    args = parser().parse_args()
    if args.command == "init":
        initialize(args)
        return 0
    layout = load_layout(args.layout, command=args.command)
    if args.command == "install":
        return install(layout, release=False, allow_network=args.allow_network)
    if args.command == "install-release":
        return install(layout, release=True, allow_network=args.allow_network)
    if args.command == "start":
        start(layout, ready_timeout=args.ready_timeout)
    elif args.command == "stop":
        stop(layout)
    elif args.command == "status":
        status(layout)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ConfigurationError, json.JSONDecodeError, OSError, KeyError, TypeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2)
