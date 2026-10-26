"""Install the packaged Science runner in an ordinary user's private directory.

Invoked only by the authenticated SSH setup action. No package manager, sudo,
SSH credential handling, host key acceptance, or scientific job is involved.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

FILES = {"workers/compute/runner.py", "workers/python_defaults.py",
         "workers/software_probe.py", "workers/software_probe.R"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def private_directory(path):
    require(path.is_absolute(), "SCIENCE_SSH_CONTROL_PATH_INVALID")
    for parent in reversed([path, *path.parents]):
        require(not parent.is_symlink(), "SCIENCE_SSH_CONTROL_SYMLINK_DENIED")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(path.resolve() == path and path.is_dir()
            and path.stat().st_uid == os.getuid()
            and stat.S_IMODE(path.stat().st_mode) & 0o077 == 0,
            "SCIENCE_SSH_CONTROL_PERMISSIONS_INVALID")


def immutable_file(path, data):
    private_directory(path.parent)
    require(not path.is_symlink(), "SCIENCE_SSH_CONTROL_SYMLINK_DENIED")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        require(path.is_file() and path.stat().st_uid == os.getuid()
                and stat.S_IMODE(path.stat().st_mode) & 0o077 == 0
                and path.read_bytes() == data, "SCIENCE_SSH_INSTALL_CONFLICT")
    else:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)


def install(payload):
    require(sys.platform == "linux" and os.getuid() != 0,
            "SCIENCE_SSH_ORDINARY_LINUX_USER_REQUIRED")
    require(sys.version_info >= (3, 9), "SCIENCE_SSH_PYTHON_39_REQUIRED")
    backend = payload["backend_id"]
    require(re.fullmatch(r"compute-backend-[A-Za-z0-9_-]+", backend),
            "SCIENCE_SSH_BACKEND_ID_INVALID")
    files = payload["files"]
    require(set(files) == FILES, "SCIENCE_SSH_BUNDLE_FILES_INVALID")
    encoded = json.dumps(files, separators=(",", ":"), ensure_ascii=False).encode()
    bundle_hash = hashlib.sha256(encoded).hexdigest()
    require(bundle_hash == payload["bundle_hash"], "SCIENCE_SSH_BUNDLE_HASH_INVALID")
    key = bytes.fromhex(payload["key"])
    require(len(key) == 32, "SCIENCE_SSH_PERMIT_KEY_INVALID")
    os.umask(0o077)
    root = Path.home() / ".local/share/ds-science/backends" / backend
    private_directory(root)
    release = root / "releases" / bundle_hash
    private_directory(root / "releases")
    private_directory(release)
    private_directory(release / "workers")
    for name, value in files.items():
        data = base64.b64decode(value, validate=True)
        require(len(data) <= 2 * 1048576, "SCIENCE_SSH_BUNDLE_FILE_LIMIT")
        immutable_file(release / name, data)
    private_directory(root / "jobs")
    immutable_file(root / "permit.key", key)
    executables = [str(Path(p).resolve()) for p in ("/usr/bin/python3", "/usr/bin/Rscript")
                   if Path(p).is_file()]
    policy = {"type": "ssh", "backend_id": backend, "state_root": str(root / "jobs"),
              "key_path": str(root / "permit.key"), "executables": executables,
              "language_executables": {language: str(Path(path).resolve())
                                       for language, path in (("python", "/usr/bin/python3"), ("r", "/usr/bin/Rscript"))
                                       if Path(path).is_file()},
              "runtime_roots": [], "revoked_grants": []}
    policy_path = root / "policy.json"
    immutable_file(policy_path, json.dumps(policy, sort_keys=True).encode())
    return {"protocol": "science-ssh-setup/1", "backend_id": backend,
            "bundle_hash": bundle_hash, "runner_path": str(release / "workers/compute/runner.py"),
            "policy_path": str(policy_path), "uid": os.getuid(),
            "python_version": sys.version.split()[0], "executables": executables}
