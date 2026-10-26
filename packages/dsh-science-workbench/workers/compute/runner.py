"""Fixed JSON RPC runner. Install/configure only through an authorized operator.

The policy, signing key, job registry and this program MUST be outside every
compute mount. No arbitrary remote command endpoint is provided. Linux uses
user systemd cgroups + Bubblewrap; Slurm scheduling never executes on login nodes.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import threading
import ctypes
import errno
import tempfile
if os.name != "nt":
    import fcntl
else:
    import msvcrt
    import win32_job
from contextlib import contextmanager


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path, target=None):
    """Hash/copy in bounded chunks, including multi-GB omics inputs."""
    value = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
            size += len(chunk)
            if target is not None:
                target.write(chunk)
    return value.hexdigest(), size


def external_path(policy, item):
    require(policy["type"] == "local", "EXTERNAL_INPUT_LOCAL_BACKEND_REQUIRED")
    reference = item["external"]
    root = Path(reference["root"])
    path = root / reference["path"]
    require(root.is_absolute() and root.resolve() == root and path.is_absolute()
            and path.resolve() == path and path.is_relative_to(root) and path != root
            and not path.is_symlink() and path.is_file(), "UNSAFE_EXTERNAL_INPUT_PATH")
    return path


def stage_input(policy, item, target):
    if "external" in item:
        with target.open("xb") as output:
            actual = file_digest(external_path(policy, item), output)
        require(actual == (item["sha256"], item["bytes"]), "INPUT_HASH_OR_SIZE_MISMATCH")
    else:
        data = base64.b64decode(item["base64"], validate=True)
        require(digest(data) == item["sha256"] and len(data) == item["bytes"], "INPUT_HASH_OR_SIZE_MISMATCH")
        target.write_bytes(data)


def python_entry():
    return (Path(__file__).resolve().parents[1] / "python_defaults.py").read_bytes()


def linux_boot_identity():
    # WSL distributions share a kernel: restarting one distro can retain the
    # kernel boot ID. Include its init start time as distro-specific evidence.
    kernel = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    init_start = Path("/proc/1/stat").read_text().rsplit(")", 1)[1].split()[19]
    return f"{kernel}:{init_start}"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(argv, timeout=15, env_extra=None):
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                          env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8",
                               "XDG_RUNTIME_DIR": f"/run/user/{os.getuid()}",
                               "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{os.getuid()}/bus", **(env_extra or {})})


def cpu_filter(stream):
    """Inherited core mask + a non-removable kernel filter prevents widening.

    CPUQuota is not claimed when a user manager lacks delegated cpu.max.
    libseccomp resolves native syscall numbers and rejects unsupported ABIs.
    """
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_export_bpf.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    context = lib.seccomp_init(0x7FFF0000)
    require(context, "CPU_SECCOMP_UNAVAILABLE")
    try:
        number = lib.seccomp_syscall_resolve_name(b"sched_setaffinity")
        require(number >= 0, "CPU_AFFINITY_SYSCALL_UNAVAILABLE")
        require(lib.seccomp_rule_add(context, 0x00050000 | errno.EPERM, number, 0) == 0, "CPU_SECCOMP_RULE_UNAVAILABLE")
        require(lib.seccomp_export_bpf(context, stream.fileno()) == 0, "CPU_SECCOMP_EXPORT_FAILED")
        stream.seek(0)
    finally:
        lib.seccomp_release(context)


def cpu_selftest():
    try:
        with tempfile.TemporaryFile() as stream:
            cpu_filter(stream)
            cpu = min(os.sched_getaffinity(0))
            program = "import os,errno; assert len(os.sched_getaffinity(0))==1;\ntry: os.sched_setaffinity(0,os.sched_getaffinity(0)); raise RuntimeError('unprotected affinity')\nexcept OSError as e: assert e.errno==errno.EPERM"
            args = ["bwrap", "--unshare-all", "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--seccomp", str(stream.fileno()), "/usr/bin/python3", "-c", program]
            r = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, pass_fds=(stream.fileno(),), preexec_fn=lambda: os.sched_setaffinity(0, {cpu}), env={"PATH": "/usr/local/bin:/usr/bin:/bin"})
            return r.returncode == 0
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def private_path(path):
    if os.name == "nt":
        win32_job.assert_private(path)
    else:
        require(path.stat().st_uid == os.getuid() and path.stat().st_mode & 0o077 == 0, "UNSAFE_PRIVATE_PERMISSIONS")


@contextmanager
def file_lock(stream):
    if os.name == "nt":
        stream.seek(0, 2)
        if not stream.tell():
            stream.write(b"0"); stream.flush()
        deadline = time.monotonic()+10
        while True:
            try:
                stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                require(time.monotonic() < deadline, "ADMISSION_LOCK_BUSY; reconciliation remains unknown")
                time.sleep(.05)
        try:
            yield
        finally:
            stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        deadline = time.monotonic()+10
        while True:
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                require(time.monotonic() < deadline, "ADMISSION_LOCK_BUSY; reconciliation remains unknown")
                time.sleep(.05)
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def atomic_json(path, data):
    fd, temporary = tempfile.mkstemp(prefix=path.name, suffix=".new", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(data))
        for attempt in range(40):
            try:
                os.replace(temporary, path)
                break
            except PermissionError as error:
                # Windows readers/antivirus can briefly deny delete sharing.
                # Keep the atomic replacement and propagate permanent failures.
                if os.name != 'nt' or getattr(error, 'winerror', None) not in (5, 32, 33) or attempt == 39:
                    raise
                time.sleep(.025)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def trusted_control_path(value):
    path = Path(value)
    require(path.is_absolute(), "UNSAFE_CONTROL_PATH")
    if os.name == "nt":
        # NTFS short (8.3) names are aliases, not junctions. Reject real reparse
        # points before canonicalizing; Node and Python expand short names differently.
        for parent in [path, *path.parents]:
            require(not parent.stat().st_file_attributes & 0x400, "UNSAFE_CONTROL_REPARSE_POINT")
        return path.resolve(strict=True)
    require(path.resolve() == path and not path.is_symlink(), "UNSAFE_CONTROL_PATH")
    return path


def load_policy(path):
    path = trusted_control_path(path)
    private_path(path)
    policy = json.loads(path.read_text(encoding="utf-8"))
    secret = trusted_control_path(policy["key_path"])
    require(secret.is_file(), "UNSAFE_PERMIT_KEY")
    private_path(secret)
    require(policy["type"] in ("local", "ssh", "slurm"), "UNSUPPORTED_BACKEND")
    allowed = {"type", "backend_id", "state_root", "key_path", "executables", "runtime_roots", "language_executables", "scheduler_policy", "verified_node_enforcement", "revoked_grants", "max_health_interval_seconds"}
    require(set(policy) <= allowed, "UNKNOWN_RUNNER_POLICY_FIELD")
    root = trusted_control_path(policy["state_root"])
    require(root.is_dir(), "UNSAFE_RUNNER_STATE; install/configure through trusted operator")
    private_path(root)
    for mount in ([] if os.name == "nt" else ["/usr"]) + policy.get("runtime_roots", []):
        mount = Path(mount).resolve()
        require(not root.is_relative_to(mount) and not secret.is_relative_to(mount) and not path.is_relative_to(mount), "POLICY_EXPOSED_BY_RUNTIME_MOUNT")
    policy["state_root"], policy["key_path"] = str(root), str(secret)
    return policy


def revocation_ledger(policy):
    path = Path(policy["state_root"]) / "revocations.json"
    if not path.exists():
        return {}
    require(not path.is_symlink(), "UNSAFE_REVOCATION_LEDGER")
    private_path(path)
    return json.loads(path.read_text(encoding="utf-8"))


def grant_revoked(policy, grant_id, project):
    return grant_id in policy.get("revoked_grants", []) or revocation_ledger(policy).get(grant_id, {}).get("project") == project


def revoke(policy, revocation):
    require(set(revocation) == {"backend_id", "project", "grant_id", "action", "nonce", "signature"}, "INVALID_REVOCATION_FIELDS")
    unsigned = {k: v for k, v in revocation.items() if k != "signature"}
    key = Path(policy["key_path"]).read_bytes()
    require(hmac.compare_digest(hmac.new(key, canonical(unsigned), hashlib.sha256).hexdigest(), revocation["signature"]), "INVALID_REVOCATION_SIGNATURE")
    require(revocation["backend_id"] == policy["backend_id"] and revocation["action"] == "REVOKE", "REVOCATION_BACKEND_MISMATCH")
    require(all(isinstance(revocation[k], str) and re.fullmatch(r"[A-Za-z0-9_-]{1,256}", revocation[k]) for k in ("project", "grant_id", "nonce")), "INVALID_REVOCATION_SCOPE")
    root = Path(policy["state_root"])
    lock = root / "revocations.lock"
    require(not lock.is_symlink(), "UNSAFE_REVOCATION_LOCK")
    with lock.open("a+b") as stream:
        lock.chmod(0o600)
        with file_lock(stream):
            return revoke_locked(policy, revocation, root)


def revoke_locked(policy, revocation, root):
    ledger = revocation_ledger(policy)
    prior = ledger.get(revocation["grant_id"])
    require(not prior or prior["project"] == revocation["project"], "REVOCATION_PROJECT_CONFLICT")
    ledger[revocation["grant_id"]] = {"project": revocation["project"], "nonce": revocation["nonce"], "at": time.time()}
    atomic_json(root / "revocations.json", ledger)
    return {"status": "REVOKED", "backend_id": policy["backend_id"], "grant_id": revocation["grant_id"]}


def job_path(policy, job_id):
    require(re.fullmatch(r"compute-job-[a-f0-9-]{36}", job_id) is not None, "INVALID_JOB_ID")
    return Path(policy["state_root"]) / job_id


@contextmanager
def admission_lock(policy, job_id):
    job_path(policy, job_id)
    root = Path(policy["state_root"]) / "admissions"
    root.mkdir(mode=0o700, exist_ok=True)
    require(not root.is_symlink(), "UNSAFE_ADMISSION_STATE")
    private_path(root)
    lock = root / (job_id + ".lock")
    require(not lock.is_symlink(), "UNSAFE_ADMISSION_LOCK")
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "r+b") as stream:
        private_path(lock)
        with file_lock(stream):
            yield root / (job_id + ".closed.json")


def validate_closure(policy, request):
    closure = request.get("closure")
    if closure is None:
        return None
    require(set(closure) == {"action", "backend_id", "project", "job_id", "spec_hash", "signature"}, "INVALID_ADMISSION_CLOSURE_FIELDS")
    unsigned = {k: v for k, v in closure.items() if k != "signature"}
    key = Path(policy["key_path"]).read_bytes()
    require(hmac.compare_digest(hmac.new(key, canonical(unsigned), hashlib.sha256).hexdigest(), closure["signature"]), "INVALID_ADMISSION_CLOSURE_SIGNATURE")
    require(closure["action"] == "CLOSE_ADMISSION" and closure["backend_id"] == policy["backend_id"] and closure["job_id"] == request["id"] and closure["spec_hash"] == request["spec_hash"], "ADMISSION_CLOSURE_SCOPE")
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,256}", closure["project"]) and re.fullmatch(r"[a-f0-9]{64}", closure["spec_hash"]), "INVALID_ADMISSION_CLOSURE_SCOPE")
    return unsigned


def systemd_properties(unit):
    r = command(["systemctl", "--user", "show", unit, "--property=LoadState,ActiveState,SubState,Result,ExecMainStatus,TasksCurrent,CPUUsageNSec,MemoryCurrent,ControlGroup,MemoryMax,CPUQuotaPerSecUSec,TasksMax,KillMode"])
    require(r.returncode == 0, "MONITORING_UNAVAILABLE")
    return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)


def probe(policy):
    scheduler = "slurm" if shutil.which("sbatch") else "pbs" if shutil.which("qsub") else "lsf" if shutil.which("bsub") else "none"
    if scheduler in ("pbs", "lsf"):
        return {"scheduler": scheduler, "capabilities": {"enforcement": {}}}
    isolated = False
    if shutil.which("bwrap"):
        r = command(["bwrap", "--unshare-all", "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "/usr/bin/true"])
        isolated = r.returncode == 0
    # Query manager only; probing does not allocate a test unit or scientific job.
    manager = command(["systemctl", "--user", "show", "--property=Version"]).returncode == 0
    persistent = True
    if policy["type"] == "ssh":
        linger = command(["loginctl", "show-user", str(os.getuid()), "--property=Linger", "--value"])
        persistent = linger.returncode == 0 and linger.stdout.strip() == "yes"
        manager = manager and persistent
    enforcement = {k: isolated and manager for k in ("filesystem", "network", "process_tree", "wall_time", "cpu", "memory", "monitoring")}
    enforcement["cpu"] = isolated and manager and cpu_selftest()
    controller_files = list(Path(f"/sys/fs/cgroup/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service").glob("cgroup.controllers"))
    enforcement["memory"] = isolated and manager and any("memory" in file.read_text(encoding="utf-8").split() for file in controller_files)
    enforcement.update({"gpu": False, "disk": False, "cost": policy["type"] == "local"})
    if policy["type"] == "slurm":
        # Node OS/cgroup capabilities require explicit site verification. A
        # login-node probe alone cannot establish them.
        enforcement = {k: bool(v) for k, v in policy.get("verified_node_enforcement", {}).items()}
    external_limits = None
    if scheduler == "slurm":
        configuration = command(["scontrol", "show", "config"])
        require(configuration.returncode == 0 and re.search(r"^AccountingStoreFlags\s*=.*\bjob_comment\b", configuration.stdout, re.MULTILINE), "POLICY_ENFORCEMENT_UNAVAILABLE: Slurm persistent job comment identity")
        r = command(["sinfo", "--noheader", "--format=%P|%l|%a|%G|%c|%m"])
        require(r.returncode == 0, "SLURM_LIMIT_PROBE_UNAVAILABLE")
        external_limits = {"source": "LIVE_SINFO", "partitions": [dict(zip(("partition", "max_time", "availability", "gres", "cpus", "memory_mb"), line.split("|"))) for line in r.stdout.splitlines()]}
    available = {"cpus": len(os.sched_getaffinity(0)), "memory_mb": os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 1048576, "gpus": 0} if policy["type"] != "slurm" else {}
    return {"scheduler": scheduler, "capabilities": {"enforcement": enforcement, "available_resources": available, "persistent_supervisor": persistent, "cpu_method": "INHERITED_CORE_MASK_AND_KERNEL_SECCOMP", "memory_method": "CGROUP_MEMORY_MAX_AND_SWAP_MAX_ZERO", "resume": False, "r": "NOT_RUN", "python": "NOT_RUN", "disk": "ADMISSION_AND_COLLECTION_LIMIT_ONLY"}, "external_limits": external_limits, "runner_version": "compute-runner/3"}


def safe_name(name):
    return isinstance(name, str) and bool(name) and not re.search(r'[\\\x00-\x1f:<>"|?*]', name) and all(p not in ("", ".", "..") and not p.endswith((".", " ")) and not re.match(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", p, re.I) for p in name.split("/"))


def verify_request(policy, request):
    spec, permit = request["spec"], request["permit"]
    require(spec.get("runner_version") == "compute-runner/3", "RUNNER_PROTOCOL_UPGRADE_REQUIRED")
    key = Path(policy["key_path"]).read_bytes()
    unsigned = {k: v for k, v in permit.items() if k != "signature"}
    require(hmac.compare_digest(hmac.new(key, canonical(unsigned), hashlib.sha256).hexdigest(), permit["signature"]), "INVALID_EXECUTION_PERMIT")
    require(permit["spec_hash"] == digest(canonical(spec)), "PERMIT_SPEC_MISMATCH")
    require(permit["backend_id"] == policy["backend_id"] and permit["project"] == spec["project"], "PERMIT_BACKEND_PROJECT_MISMATCH")
    require(time.time() <= permit["admit_until"], "PERMIT_ADMISSION_EXPIRED")
    require(not grant_revoked(policy, permit["grant_id"], permit["project"]), "GRANT_REVOKED")
    if policy["type"] != "local":
        require(permit.get("outbound_payload_hash") == permit["spec_hash"] and permit.get("outbound_payload_label") in ("PUBLIC", "SYNTHETIC") and permit.get("upload_grant_id"), "REMOTE_COMPLETE_PAYLOAD_UPLOAD_NOT_AUTHORIZED")
        require(not grant_revoked(policy, permit["upload_grant_id"], permit["project"]), "UPLOAD_GRANT_REVOKED")
    require(spec["job_kind"] in ("plot", "analysis"), "INVALID_JOB_KIND")
    if spec["job_kind"] == "plot":
        require(spec["runtime_mode"] == "bounded" and type(spec["wall_time_seconds"]) is int and 1 <= spec["wall_time_seconds"] <= 3600, "INVALID_PLOT_RUNTIME")
    elif spec["runtime_mode"] == "unbounded":
        require(spec["wall_time_seconds"] is None and permit["unbounded_analysis"], "UNBOUNDED_ANALYSIS_NOT_AUTHORIZED")
    else:
        require(type(spec["wall_time_seconds"]) is int and spec["wall_time_seconds"] > 0, "INVALID_ANALYSIS_RUNTIME")
    require(digest(spec["code"].encode()) == spec["code_hash"], "CODE_HASH_MISMATCH")
    require(spec["resources"]["gpus"] == 0, "POLICY_ENFORCEMENT_UNAVAILABLE: GPU device isolation")
    for k, v in spec["resources"].items():
        require(type(v) is int and v <= permit["resources"][k], "RESOURCE_SCOPE:" + k)
    require(spec["output_paths"] == permit["output_paths"], "OUTPUT_SCOPE")
    for path in spec["output_paths"]:
        require(safe_name(path), "UNSAFE_OUTPUT_PATH")
        require(path and not path.startswith("/") and all(p not in ("", ".", "..") for p in path.split("/")) and "\\" not in path, "UNSAFE_OUTPUT_PATH")
    require(spec["environment"]["executable"] in policy["executables"], "EXECUTABLE_NOT_AUTHORIZED")
    require(type(spec["health_interval_seconds"]) is int and 1 <= spec["health_interval_seconds"] <= policy.get("max_health_interval_seconds", 120 if policy["type"] == "slurm" else 60), "INVALID_MONITORING_INTERVAL")
    require(digest(Path(spec["environment"]["executable"]).read_bytes()) == spec["environment"]["executable_hash"], "ENVIRONMENT_EXECUTABLE_CHANGED")
    # Environment fingerprints pin the reviewed environment; package drift is
    # checked by the Workbench immediately before dispatch. No host env copied.
    for item in spec["inputs"]:
        require(safe_name(item["id"]) and "/" not in item["id"], "INVALID_INPUT_ID")
        require(item["label"] in permit["data_labels"], "DATA_SCOPE")
        if "external" in item:
            require(file_digest(external_path(policy, item)) == (item["sha256"], item["bytes"]), "INPUT_HASH_OR_SIZE_MISMATCH")
        else:
            require(digest(base64.b64decode(item["base64"], validate=True)) == item["sha256"], "INPUT_HASH_MISMATCH")


def sandbox_argv(policy, path, spec):
    argv = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/home", "--dir", "/etc"]
    for root in policy.get("runtime_roots", []):
        root = Path(root)
        require(root.is_absolute() and root.resolve() == root and not root.is_symlink(), "UNSAFE_RUNTIME_MOUNT")
        require(not str(Path(policy["state_root"])).startswith(str(root) + "/"), "POLICY_EXPOSED_BY_RUNTIME_MOUNT")
        argv += ["--ro-bind", str(root), str(root)]
    for root in ("/etc/fonts", "/etc/ld.so.cache", "/etc/R/ldpaths"):
        if Path(root).exists():
            argv += ["--ro-bind", root, root]
    public_links = list(Path("/etc/alternatives").glob("libblas.so*")) + list(Path("/etc/alternatives").glob("liblapack.so*")) + [Path("/etc/alternatives") / name for name in ("which", "awk", "pager", "editor", "vi") if (Path("/etc/alternatives") / name).exists()]
    for link in public_links:
        argv += ["--ro-bind", str(link), str(link)]
    # The installed site Renviron/Rprofile may contain credentials. Supply
    # public runtime paths and disable site/user startup files instead.
    (path / "r-environ").write_text("R_SHARE_DIR=/usr/share/R/share\nR_INCLUDE_DIR=/usr/share/R/include\nR_DOC_DIR=/usr/share/R/doc\nR_PAPERSIZE=a4\nR_PRINTCMD=lpr\nR_GZIPCMD=/usr/bin/gzip\nR_BZIPCMD=/usr/bin/bzip2\nR_UNZIPCMD=/usr/bin/unzip\nR_ZIPCMD=/usr/bin/zip\nR_BROWSER=xdg-open\nR_EDITOR=vi\nEDITOR=vi\n")
    argv += ["--ro-bind", str(path / "r-environ"), "/etc/R/Renviron"]
    # Ubuntu's mpl-data/matplotlibrc points outside /usr to /etc/matplotlibrc.
    # Use library defaults without exposing the host's site configuration.
    (path / "matplotlibrc").write_text("# Isolated Matplotlib library defaults.\n")
    argv += ["--ro-bind", str(path / "matplotlibrc"), "/etc/matplotlibrc"]
    argv += ["--ro-bind", str(path / "inputs"), "/inputs", "--bind", str(path / "outputs"), "/outputs", "--chdir", "/outputs"]
    executable = spec["environment"]["executable"]
    return argv + [executable] + (["-B"] + (["/inputs/python-entry.py"] if spec.get("python_defaults") == "matplotlib-svg/1" else []) + ["/inputs/code.py"] if spec["language"] == "python" else ["--vanilla", "/inputs/code.R"]) + spec.get("argv", [])


def slurm_args(spec, policy):
    args = ["sbatch", "--parsable", "--export=NONE", "--cpus-per-task=" + str(spec["resources"]["cpus"]), "--mem=" + str(spec["resources"]["memory_mb"]) + "M"]
    for k, v in spec.get("scheduler", {}).items():
        require(k in ("account", "partition", "qos") and re.fullmatch(r"[A-Za-z0-9_-]{1,120}", v) and v in policy.get("scheduler_policy", {}).get(k, []), "SLURM_PARAMETER_SCOPE")
        args.append("--" + k + "=" + v)
    if spec["wall_time_seconds"] is not None:
        maximum = policy.get("scheduler_policy", {}).get("max_time_seconds")
        require(not maximum or spec["wall_time_seconds"] <= maximum, "SLURM_MAXTIME")
        args.append("--time=" + str((spec["wall_time_seconds"] + 59) // 60))
    return args


def submit(policy, request, policy_path):
    verify_request(policy, request)
    with admission_lock(policy, request["permit"]["job_id"]) as closed:
        require(not closed.exists(), "ADMISSION_CLOSED; late submission denied")
        # Recheck after waiting for the same lock used by absence reconciliation.
        verify_request(policy, request)
        return submit_locked(policy, request, policy_path)


def submit_locked(policy, request, policy_path):
    path = job_path(policy, request["permit"]["job_id"])
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        prior = json.loads((path / "request.json").read_text(encoding="utf-8"))
        require(prior["permit"]["spec_hash"] == request["permit"]["spec_hash"], "IDEMPOTENCY_SPEC_CONFLICT")
        return reconcile_locked(policy, {"id": request["permit"]["job_id"], "spec_hash": request["permit"]["spec_hash"]}, None, None)
    atomic_json(path / "request.json", request)
    (path / "inputs").mkdir(mode=0o700)
    (path / "outputs").mkdir(mode=0o700)
    spec = request["spec"]
    (path / "inputs" / ("code.py" if spec["language"] == "python" else "code.R")).write_text(spec["code"], encoding="utf-8")
    if spec["language"] == "python" and spec.get("python_defaults") == "matplotlib-svg/1":
        (path / "inputs" / "python-entry.py").write_bytes(python_entry())
    for item in spec["inputs"]:
        target = path / "inputs" / item["id"]
        require(target.parent == path / "inputs", "INVALID_INPUT_ID")
        stage_input(policy, item, target)
    for name, contents in spec.get("fixed_files", {}).items():
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", name) and name not in ("code.py", "code.R", "python-entry.py"), "INVALID_FIXED_INPUT")
        (path / "inputs" / name).write_text(contents)
    execute = [sys.executable, str(Path(__file__).resolve()), "--policy", str(policy_path), "--execute", str(path)]
    if policy["type"] == "slurm":
        # Fixed script template; arguments use shlex quoting even though no
        # model-controlled shell fragment is permitted.
        import shlex
        script = path / "batch.sh"
        script.write_text("#!/bin/sh\nexec " + shlex.join(execute) + "\n")
        comment = path.name + ":" + request["permit"]["spec_hash"]
        args = slurm_args(spec, policy) + ["--job-name=ds-science-" + path.name.removeprefix("compute-job-"), "--comment=" + comment, "--output=" + str(path / "scheduler.log"), str(script)]
        r = command(args)
        require(r.returncode == 0, "SLURM_SUBMIT_UNKNOWN:" + r.stderr[-500:])
        remote = r.stdout.strip().split(";")[0]
        require(re.fullmatch(r"[0-9]+", remote), "SLURM_JOB_ID_INVALID")
    else:
        remote = "ds-science-" + path.name + ".service"
        args = ["systemd-run", "--user", "--quiet", "--unit=" + remote,
                "--property=RemainAfterExit=yes",
                "--property=KillMode=control-group", "--property=TimeoutStopSec=3",
                "--property=MemoryMax=" + str(spec["resources"]["memory_mb"] * 1048576),
                "--property=MemorySwapMax=0",
                "--property=CPUQuota=" + str(spec["resources"]["cpus"] * 100) + "%",
                "--property=TasksMax=128", "--property=CPUAccounting=yes", "--property=MemoryAccounting=yes"]
        if spec["wall_time_seconds"] is not None:
            args += ["--property=RuntimeMaxSec=" + str(spec["wall_time_seconds"]) + "s"]
        r = command(args + execute)
        require(r.returncode == 0, "SUPERVISOR_SUBMIT_UNKNOWN:" + r.stderr[-500:])
    atomic_json(path / "owner.json", {"remote_id": remote, "project": spec["project"], "spec_hash": request["permit"]["spec_hash"], "submitted": time.time(), "boot_id": linux_boot_identity()})
    return {"remote_id": remote, "status": "SUBMITTED", "supervised": True}


def owned(policy, request):
    path = job_path(policy, request["id"])
    owner = json.loads((path / "owner.json").read_text(encoding="utf-8"))
    require(owner["spec_hash"] == request["spec_hash"] and owner["remote_id"] == request["remote_id"], "JOB_OWNERSHIP_MISMATCH")
    return path, owner


def status_one(policy, request, scheduler_rows=None):
    path, owner = owned(policy, request)
    result = json.loads((path / "result.json").read_text(encoding="utf-8")) if (path / "result.json").exists() else None
    if (path / "completion-verified.json").exists():
        return {"status": "COMPLETED", "exit_code": 0, "termination_confirmed": True, "supervised": True}
    if policy["type"] != "slurm" and owner.get("boot_id") and owner["boot_id"] != linux_boot_identity():
        return {"status": "BACKEND_TERMINATED", "termination_confirmed": True, "supervised": True, "exit_code": None, "reason": "LINUX_BOOT_ID_CHANGED"}
    if policy["type"] == "slurm":
        if scheduler_rows is None:
            scheduler_rows = slurm_status_rows([owner["remote_id"]])
        rows = [x for x in scheduler_rows if x[0] == owner["remote_id"]]
        require(len(rows) == 1, "SLURM_IDENTITY_OR_ACCOUNTING_UNKNOWN")
        row = rows[0]
        require(len(row) > 6 and row[6] == path.name + ":" + owner["spec_hash"], "SLURM_JOB_NONCE_MISSING_OR_REUSED")
        import pwd
        require(row[3] == pwd.getpwuid(os.getuid()).pw_name, "SLURM_USER_MISMATCH")
        import datetime
        submitted = datetime.datetime.fromisoformat(row[4]).timestamp()
        require(abs(submitted - owner["submitted"]) < 120, "SLURM_JOB_ID_REUSED")
        state = row[1].split()[0].rstrip("+")
        if state in ("CANCELLED", "TIMEOUT") and (path / "timeout.json").exists():
            state = "TIMEOUT"
        if state == "COMPLETED" and not result:
            state = "UNKNOWN"
        return {"status": state, "exit_code": result.get("exit_code") if result else None, "termination_confirmed": state in ("COMPLETED", "FAILED", "CANCELLED", "TIMEOUT", "OUT_OF_MEMORY", "PREEMPTED"), "supervised": True, "cpu_active": False, "reason": row[5] if len(row) > 5 else None}
    p = systemd_properties(owner["remote_id"])
    if p.get("LoadState") == "not-found":
        require((path / "stop-verified.json").exists(), "MONITORING_UNAVAILABLE: supervisor disappeared")
        return {"status": "CANCELLED", "termination_confirmed": True, "supervised": True, "exit_code": None}
    group = p.get("ControlGroup")
    events = Path("/sys/fs/cgroup" + group) / "cgroup.events" if group else None
    group_empty = not group or p.get("TasksCurrent") == "0" or events.exists() and "populated 0" in events.read_text(encoding="utf-8")
    stopped = (p.get("ActiveState") in ("inactive", "failed") or p.get("SubState") == "exited") and group_empty
    state = "RUNNING"
    if stopped:
        state = "TIMEOUT" if p.get("Result") == "timeout" else "OUT_OF_MEMORY" if p.get("Result") == "oom-kill" else "CANCELLED" if (path / "cancel-requested").exists() else "COMPLETED" if result and result["exit_code"] == 0 else "FAILED"
        if state == "FAILED" and os.statvfs(path / "outputs").f_bavail == 0:
            state = "DISK_FULL"
    if state == "COMPLETED":
        atomic_json(path / "completion-verified.json", {"spec_hash": owner["spec_hash"], "exit_code": 0, "at": time.time()})
    heartbeat = json.loads((path / "health.json").read_text(encoding="utf-8")) if (path / "health.json").exists() else None
    return {"status": state, "exit_code": result.get("exit_code") if result else None, "termination_confirmed": stopped, "supervised": True, "signals": p, "heartbeat": heartbeat, "progress": result.get("ended") if result else None}


def slurm_status_rows(ids):
    require(all(re.fullmatch(r"[0-9]+", i) for i in ids), "INVALID_SLURM_IDS")
    if not ids:
        return []
    joined = ",".join(ids)
    r = command(["sacct", "--noheader", "--parsable2", "-j", joined, "--format=JobIDRaw,State,ExitCode,User,Submit,Reason,Comment%200"])
    require(r.returncode == 0, "MONITORING_UNAVAILABLE")
    rows = [x.split("|") for x in r.stdout.splitlines() if x.split("|")[0] in ids]
    missing = [i for i in ids if not any(row[0] == i for row in rows)]
    if missing:
        queued = command(["squeue", "--noheader", "--jobs=" + ",".join(missing), "--format=%i|%T||%u|%V|%r|%k"])
        require(queued.returncode == 0, "MONITORING_UNAVAILABLE")
        rows += [x.split("|") for x in queued.stdout.splitlines() if x.split("|")[0] in missing]
    return rows


def reconcile(policy, request):
    closure = validate_closure(policy, request)
    with admission_lock(policy, request["id"]) as closed:
        return reconcile_locked(policy, request, closure, closed)


def reconcile_locked(policy, request, closure, closed):
    path = job_path(policy, request["id"])
    if not path.exists():
        if closure:
            if closed.exists():
                require(not closed.is_symlink() and json.loads(closed.read_text(encoding="utf-8")) == closure, "ADMISSION_CLOSURE_CONFLICT")
            else:
                atomic_json(closed, closure)
            return {"status": "NOT_FOUND", "verified_absence": True, "admission_closed": True, "job_id": closure["job_id"], "spec_hash": closure["spec_hash"], "project": closure["project"]}
        return {"status": "NOT_FOUND", "verified_absence": False}
    if not (path / "owner.json").exists():
        # Crash between scheduler acceptance and owner persistence is ambiguous.
        return {"status": "SUBMISSION_UNKNOWN", "verified_absence": False}
    if closure:
        prior = json.loads((path / "request.json").read_text(encoding="utf-8"))
        require(prior["permit"]["project"] == closure["project"] and prior["permit"]["spec_hash"] == closure["spec_hash"], "ADMISSION_CLOSURE_PROJECT_OR_SPEC_CONFLICT")
    owner = json.loads((path / "owner.json").read_text(encoding="utf-8"))
    require(owner["spec_hash"] == request["spec_hash"], "IDEMPOTENCY_SPEC_CONFLICT")
    return {"remote_id": owner["remote_id"], **status_one(policy, {**request, "remote_id": owner["remote_id"]})}


def environment_probe(policy, language, packages, executable=None, overrides=None):
    require(language in ("python", "r"), "INVALID_LANGUAGE")
    executable = executable or policy.get("language_executables", {}).get(language)
    require(executable in policy["executables"], "REMOTE_ENVIRONMENT_NOT_CONFIGURED")
    require(len(packages) <= 100 and all(isinstance(p, str) and re.fullmatch(r"[A-Za-z0-9_.:-]+", p) for p in packages), "INVALID_PACKAGES")
    script = Path(__file__).resolve().parent.parent / ("software_probe.py" if language == "python" else "software_probe.R")
    allowed = {"R_LIBS_USER", "R_LIBS", "PYTHONPATH", "CONDA_PREFIX"}
    require(set(overrides or {}) <= allowed, "UNSAFE_COMPUTE_ENV")
    r = command([executable] + (["-B"] if language == "python" else ["--vanilla"]) + [str(script), json.dumps({"packages": packages})], timeout=30, env_extra={"PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": "", "R_ENVIRON_SITE": os.devnull, "R_PROFILE_SITE": os.devnull, "R_ENVIRON_USER": os.devnull, "R_PROFILE_USER": os.devnull, **(overrides or {})})
    require(r.returncode == 0, "REMOTE_ENVIRONMENT_PROBE_FAILED")
    env = json.loads(r.stdout)
    env["identity"]["sha256"] = digest(Path(executable).read_bytes())
    env.update({"executorPath": executable, "enforcement": "FIXED_READ_ONLY_PROBE", "language": language, "executionRole": "COMPUTE"})
    return env


def verify_dispatch(policy, path, request):
    permit, spec = request["permit"], request["spec"]
    require(spec.get("runner_version") == "compute-runner/3", "RUNNER_PROTOCOL_UPGRADE_REQUIRED")
    key = Path(policy["key_path"]).read_bytes()
    unsigned = {k: v for k, v in permit.items() if k != "signature"}
    require(hmac.compare_digest(hmac.new(key, canonical(unsigned), hashlib.sha256).hexdigest(), permit["signature"]), "INVALID_EXECUTION_PERMIT")
    require(permit["backend_id"] == policy["backend_id"] and permit["project"] == spec["project"], "DISPATCH_BACKEND_PROJECT_MISMATCH")
    require(not any(grant_revoked(policy, id, permit["project"]) for id in (permit["grant_id"], permit.get("upload_grant_id")) if id), "GRANT_REVOKED_BEFORE_DISPATCH")
    require(permit["spec_hash"] == digest(canonical(spec)), "DISPATCH_SPEC_CHANGED")
    code_path = path / "inputs" / ("code.py" if spec["language"] == "python" else "code.R")
    require(not code_path.is_symlink() and digest(code_path.read_bytes()) == spec["code_hash"], "DISPATCH_CODE_CHANGED")
    if spec["language"] == "python" and spec.get("python_defaults") == "matplotlib-svg/1":
        entry = path / "inputs" / "python-entry.py"
        require(not entry.is_symlink() and entry.read_bytes() == python_entry(), "DISPATCH_PYTHON_DEFAULTS_CHANGED")
    require(digest(Path(spec["environment"]["executable"]).read_bytes()) == spec["environment"]["executable_hash"], "DISPATCH_EXECUTABLE_CHANGED")
    for item in spec["inputs"]:
        target = path / "inputs" / item["id"]
        require(target.parent == path / "inputs" and not target.is_symlink() and file_digest(target) == (item["sha256"], item["bytes"]), "DISPATCH_INPUT_CHANGED")
    for name, contents in spec.get("fixed_files", {}).items():
        target = path / "inputs" / name
        require(target.parent == path / "inputs" and not target.is_symlink() and digest(target.read_bytes()) == digest(contents.encode()), "DISPATCH_FIXED_INPUT_CHANGED")
    locked = spec["environment"].get("locked")
    require(locked and locked.get("packages") is not None and locked.get("version"), "DISPATCH_LOCKED_ENVIRONMENT_REQUIRED")
    expected_packages = [p for p in locked["packages"] if p["ecosystem"] != "cli"]
    packages = [p.get("importName", p["name"]) for p in expected_packages]
    actual = environment_probe(policy, spec["language"], packages, spec["environment"]["executable"], spec["environment"].get("env"))
    for field in ("version", "architecture", "prefix", "bioconductorRelease", "libraryPaths", "identity"):
        if field in locked:
            require(actual.get(field) == locked[field], "DISPATCH_ENVIRONMENT_CHANGED:" + field)
    require(actual["packages"] == expected_packages, "DISPATCH_ENVIRONMENT_CHANGED:packages")
    for p in locked["packages"]:
        if p["ecosystem"] == "cli":
            require(p.get("identity") and digest(Path(p["identity"]["path"]).read_bytes()) == p["identity"]["sha256"], "DISPATCH_CLI_EXECUTABLE_CHANGED")
    require(not any(grant_revoked(policy, id, permit["project"]) for id in (permit["grant_id"], permit.get("upload_grant_id")) if id), "GRANT_REVOKED_DURING_DISPATCH_PROBE")


def execute_job(policy, path):
    request = json.loads((path / "request.json").read_text(encoding="utf-8"))
    # Admission expiration only governs submission. Delayed Slurm dispatch
    # verifies signature/spec again but does not impose token TTL on computation.
    permit = request["permit"]
    spec = request["spec"]
    verify_dispatch(policy, path, request)
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": "/tmp", "TMPDIR": "/tmp", "SCIENCE_INPUTS": "/inputs", "SCIENCE_OUTPUTS": "/outputs", "MPLBACKEND": "Agg", "MPLCONFIGDIR": "/tmp/matplotlib", "PYTHONNOUSERSITE": "1", "R_ENVIRON_SITE": "/dev/null", "R_PROFILE_SITE": "/dev/null", "R_ENVIRON_USER": "/dev/null", "R_PROFILE_USER": "/dev/null", "OPENBLAS_NUM_THREADS": str(spec["resources"]["cpus"]), "OMP_NUM_THREADS": str(spec["resources"]["cpus"])}
    for k, v in spec["environment"].get("env", {}).items():
        require(k in ("R_LIBS_USER", "R_LIBS", "PYTHONPATH", "CONDA_PREFIX"), "UNSAFE_COMPUTE_ENV")
        env[k] = v
    def drain(stream, target, limit):
        tail = b""
        # Publish short progress lines while the process is still running.
        # BufferedReader.read() can wait for a full buffer or EOF.
        for chunk in iter(lambda: stream.read1(4096), b""):
            tail = (tail + chunk)[-limit:]
            target.write_bytes(tail)

    if policy["type"] != "slurm":
        group = Path("/sys/fs/cgroup" + Path("/proc/self/cgroup").read_text(encoding="utf-8").strip().split(":")[-1])
        require((group / "memory.max").read_text(encoding="utf-8").strip() == str(spec["resources"]["memory_mb"] * 1048576), "POLICY_ENFORCEMENT_UNAVAILABLE: memory.max not applied")
        require((group / "memory.swap.max").read_text(encoding="utf-8").strip() == "0", "POLICY_ENFORCEMENT_UNAVAILABLE: swap not disabled")
    mask = set(sorted(os.sched_getaffinity(0))[:spec["resources"]["cpus"]])
    require(len(mask) == spec["resources"]["cpus"], "INSUFFICIENT_CPU_CORES")
    with tempfile.TemporaryFile() as stream:
        cpu_filter(stream)
        argv = sandbox_argv(policy, path, spec)
        argv.insert(1, "--seccomp")
        argv.insert(2, str(stream.fileno()))
        child = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, pass_fds=(stream.fileno(),), preexec_fn=lambda: os.sched_setaffinity(0, mask))
    readers = [threading.Thread(target=drain, args=(child.stdout, path / "stdout.log", 16000), daemon=True), threading.Thread(target=drain, args=(child.stderr, path / "stderr.log", 4000), daemon=True)]
    for reader in readers:
        reader.start()
    started = time.monotonic()
    deadline = started + spec["wall_time_seconds"] if policy["type"] == "slurm" and spec["wall_time_seconds"] is not None else None
    while True:
        if any(grant_revoked(policy, id, permit["project"]) for id in (permit["grant_id"], permit.get("upload_grant_id")) if id):
            owner = json.loads((path / "owner.json").read_text(encoding="utf-8"))
            (path / "cancel-requested").write_text("grant revoked")
            require(command(["scancel", owner["remote_id"]] if policy["type"] == "slurm" else ["systemctl", "--user", "stop", owner["remote_id"]]).returncode == 0, "REVOCATION_STOP_REQUEST_FAILED")
            raise ValueError("GRANT_REVOKED_STOP_REQUESTED; termination requires supervisor accounting")
        cgroup = Path("/sys/fs/cgroup" + Path("/proc/self/cgroup").read_text(encoding="utf-8").strip().split(":")[-1])
        signals = {}
        for file in ("cpu.stat", "memory.current", "io.stat"):
            try:
                signals[file] = (cgroup / file).read_text(encoding="utf-8")[:4000]
            except OSError:
                signals[file] = None
        atomic_json(path / "health.json", {"heartbeat_at": time.time(), "runner_pid": os.getpid(), "child_pid": child.pid, "signals": signals, "scientific_progress": "NOT_OBSERVED"})
        wait_for = min(spec["health_interval_seconds"], max(.01, deadline - time.monotonic())) if deadline else spec["health_interval_seconds"]
        try:
            code = child.wait(timeout=wait_for)
            break
        except subprocess.TimeoutExpired:
            if not deadline or time.monotonic() < deadline:
                continue
            # Trusted watchdog stops the owned Slurm allocation; controller
            # timeout or killing the local SSH client is never used as proof.
            owner = json.loads((path / "owner.json").read_text(encoding="utf-8"))
            require(owner["remote_id"] == os.environ.get("SLURM_JOB_ID"), "SLURM_WATCHDOG_OWNERSHIP_MISMATCH")
            atomic_json(path / "timeout.json", {"at": time.time(), "job_id": owner["remote_id"]})
            command(["scancel", owner["remote_id"]])
            child.kill()
            code = child.wait()
            break
    for reader in readers:
        reader.join(timeout=2)
    atomic_json(path / "result.json", {"exit_code": code, "ended": time.time()})
    return code


def resource_metrics(policy):
    # Slurm RPC runs on the login host, whose load is not the allocation's load.
    if policy['type'] == 'slurm':
        return {'scope': 'UNAVAILABLE', 'reason': 'SLURM_COMPUTE_NODE_METRICS_REQUIRED', 'sampledAt': time.time() * 1000}
    value = {'scope': 'HOST', 'sampledAt': time.time() * 1000, 'cpuPercent': None,
             'memoryUsed': None, 'memoryTotal': None, 'diskUsed': None, 'diskTotal': None}
    try:
        def ticks():
            row = [int(n) for n in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
            return sum(row), row[3] + row[4]
        before = ticks()
        time.sleep(0.12)
        after = ticks()
        delta = after[0] - before[0]
        if delta > 0:
            value['cpuPercent'] = max(0, min(100, 100 * (1 - (after[1] - before[1]) / delta)))
        memory = {k: int(v.split()[0]) * 1024 for k, v in (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())}
        value.update(memoryTotal=memory['MemTotal'], memoryUsed=memory['MemTotal'] - memory['MemAvailable'])
    except (OSError, ValueError, KeyError, IndexError):
        pass
    try:
        disk = shutil.disk_usage(policy['state_root'])
        value.update(diskUsed=disk.used, diskTotal=disk.total, diskPath=policy['state_root'])
    except OSError:
        pass
    return value


def handle(policy, request, policy_path):
    action = request.get("action")
    if action == "revoke":
        return revoke(policy, request["revocation"])
    if action == "probe":
        return probe(policy)
    if action == "environment":
        return environment_probe(policy, request["language"], request.get("packages", []))
    if action == "submit":
        return submit(policy, request, policy_path)
    if action == "status":
        scheduler_rows = slurm_status_rows([owned(policy, j)[1]["remote_id"] for j in request["jobs"]]) if policy["type"] == "slurm" else None
        jobs = {j["id"]: status_one(policy, j, scheduler_rows) for j in request["jobs"]}
        return {"jobs": jobs, "host_metrics": resource_metrics(policy) if jobs else None}
    if action == "reconcile":
        return reconcile(policy, request)
    path, owner = owned(policy, request)
    if action == "cancel":
        observation = status_one(policy, request)
        if observation["termination_confirmed"]:
            return observation
        (path / "cancel-requested").write_text("requested")
        group = observation.get("signals", {}).get("ControlGroup")
        args = ["scancel", owner["remote_id"]] if policy["type"] == "slurm" else ["systemctl", "--user", "stop", owner["remote_id"]]
        require(command(args).returncode == 0, "CANCEL_REQUEST_FAILED")
        if policy["type"] != "slurm":
            require(group and group.startswith("/user.slice/"), "CANCEL_GROUP_IDENTITY_UNKNOWN")
            events = Path("/sys/fs/cgroup" + group) / "cgroup.events"
            require(not events.exists() or "populated 0" in events.read_text(encoding="utf-8"), "CANCEL_RESOURCES_STILL_PRESENT")
            atomic_json(path / "stop-verified.json", {"control_group": group, "at": time.time()})
        return status_one(policy, request)
    if action == "logs":
        return {"stdout": (path / "stdout.log").read_bytes()[-16000:].decode(errors="replace") if (path / "stdout.log").exists() else "", "stderr": (path / "stderr.log").read_bytes()[-4000:].decode(errors="replace") if (path / "stderr.log").exists() else ""}
    if action == "collect":
        status = status_one(policy, request)
        require(status["status"] == "COMPLETED" and status["exit_code"] == 0 and status["termination_confirmed"], "RESULT_NOT_VERIFIED")
        spec = json.loads((path / "request.json").read_text(encoding="utf-8"))["spec"]
        items = []
        total = 0
        for name in spec["output_paths"]:
            file = path / "outputs" / name
            require(file.resolve().is_relative_to(path / "outputs") and not file.is_symlink() and file.is_file(), "OUTPUT_MISSING_OR_OUTSIDE_SCOPE")
            size = file.stat().st_size
            total += size
            require(total <= spec["resources"]["disk_mb"] * 1048576, "COLLECTION_SIZE_EXCEEDED")
            if size > 32 * 1048576 or total > 32 * 1048576:
                checksum = hashlib.sha256()
                with file.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1048576), b""):
                        checksum.update(chunk)
                items.append({"path": name, "bytes": size, "sha256": checksum.hexdigest(), "remote_ref": True, "available": True})
            else:
                data = file.read_bytes()
                items.append({"path": name, "bytes": len(data), "sha256": digest(data), "base64": base64.b64encode(data).decode()})
        return {"artifacts": items, "exit_code": 0, "termination_confirmed": True}
    raise ValueError("UNSUPPORTED_OPERATION")


def read_rpc_request(stream, max_bytes=256 * 1048576 + 65536):
    # The signed spec permits a bounded 256 MiB aggregate wire. Leave a small
    # envelope for the permit/action, and reject truncation before parsing or
    # admitting work. A per-input 32 MiB limit does not bound the aggregate.
    line = stream.readline(max_bytes + 1)
    require(len(line) <= max_bytes, "RPC_REQUEST_SIZE_EXCEEDED")
    require(line.endswith(b"\n"), "RPC_REQUEST_FRAME_INCOMPLETE")
    return json.loads(line)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", required=True)
    parser.add_argument("--execute")
    args = parser.parse_args()
    try:
        policy = load_policy(args.policy)
        if args.execute:
            return execute_job(policy, Path(args.execute))
        request = read_rpc_request(sys.stdin.buffer)
        print(json.dumps(handle(policy, request, args.policy)))
        return 0
    except Exception as error:
        print(json.dumps({"error": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
