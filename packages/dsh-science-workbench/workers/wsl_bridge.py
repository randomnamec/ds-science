"""Windows-to-Ubuntu transport. Packaged code only; JSON stdin/stdout, no shell."""
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import queue
import signal
import stat
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def emit(value):
    print(json.dumps(value, ensure_ascii=True), flush=True)


def private(path, directory=False):
    if directory:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or path.resolve() != path or path.stat().st_uid != os.getuid() or stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise ValueError("SCIENCE_WSL_PRIVATE_PATH_REQUIRED")
    return path


def write_private(path, data):
    if path.exists() or path.is_symlink():
        private(path)
        if path.read_bytes() == data:
            return
    temporary = path.with_name(path.name + "." + str(os.getpid()) + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
    os.replace(temporary, path)


def bootstrap(request):
    try:
        if os.getuid() == 0:
            raise ValueError("SCIENCE_WSL_ORDINARY_USER_REQUIRED")
        release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
        if release.get("ID", "").strip('"') != "ubuntu" or release.get("VERSION_ID", "").strip('"') != "24.04":
            raise ValueError("SCIENCE_WSL_UBUNTU_24_04_REQUIRED")
        if "microsoft" not in os.uname().release.lower() or "wsl2" not in os.uname().release.lower():
            raise ValueError("SCIENCE_WSL2_REQUIRED")
        key = bytes.fromhex(request["key"])
        if len(key) != 32 or not request["backend_id"].startswith("compute-backend-wsl-"):
            raise ValueError("SCIENCE_WSL_CONFIGURATION_INVALID")
        home = Path.home().resolve()
        # Keep credentials and execution state on ext4, outside workspace/runtime mounts.
        root = private(home / ".dsh-science-wsl", True)
        installation = private(root / hashlib.sha256(key).hexdigest()[:24], True)
        control = private(installation / request["backend_id"], True)
        snapshots = private(control / "bundles", True)
        digest = hashlib.sha256(json.dumps(request["files"], separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
        if digest != request["bundle_hash"]:
            raise ValueError("SCIENCE_WSL_BUNDLE_CHANGED")
        bundle = private(snapshots / digest, True)
        allowed = {"workers/wsl_bridge.py", "workers/workspace_bridge.py", "workers/compute/runner.py", "workers/python_defaults.py", "workers/software_probe.py", "workers/software_probe.R", "shiny/app.R", "src/workspace/theme.css", "src/workspace/studio-theme.css", "src/workspace/theme.js"}
        if set(request["files"]) != allowed:
            raise ValueError("SCIENCE_WSL_BUNDLE_INVALID")
        for name, encoded in request["files"].items():
            target = bundle / name
            private(target.parent, True)
            write_private(target, base64.b64decode(encoded, validate=True))
        secret = control / "permit.key"
        if secret.exists() and private(secret).read_bytes() != key:
            raise ValueError("SCIENCE_WSL_KEY_CHANGED")
        write_private(secret, key)
        state = private(control / "runner", True)
        workspaces = private(installation / "workspaces", True)
        policy = {"type": "local", "backend_id": request["backend_id"], "state_root": str(state), "key_path": str(secret),
                  "executables": request["executables"], "runtime_roots": request["runtime_roots"],
                  "language_executables": {"python": "/usr/bin/python3", "r": "/usr/bin/Rscript"}}
        policy_path = control / "policy.json"
        write_private(policy_path, json.dumps(policy).encode())
        emit({"protocol": "science-wsl/1", "release": "24.04", "uid": os.getuid(), "home": str(home),
              "worker": str(bundle / "workers/wsl_bridge.py"), "policy": str(policy_path), "workspace": str(workspaces)})
    except Exception as error:
        emit({"error": str(error)})


def runtime():
    uid = os.getuid()
    os.environ.clear()
    os.environ.update(PATH="/usr/local/bin:/usr/bin:/bin", LANG="C.UTF-8", HOME=str(Path.home()),
                      XDG_RUNTIME_DIR=f"/run/user/{uid}", DBUS_SESSION_BUS_ADDRESS=f"unix:path=/run/user/{uid}/bus")
    sys.path.insert(0, str(Path(__file__).parent / "compute"))
    import runner
    return runner


def workspace(policy_path, project):
    if not isinstance(project, str) or not project or len(project) > 160 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in project):
        raise ValueError("SCIENCE_WSL_PROJECT_INVALID")
    return private(policy_path.parent.parent / "workspaces" / project, True)


def anchor(runner, policy):
    lock = open(Path(policy["state_root"]) / "anchor.lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    idle = time.monotonic()
    while True:
        active = False
        for job in Path(policy["state_root"]).glob("compute-job-*"):
            if not job.is_dir() or job.is_symlink() or (job / "completion-verified.json").exists() or (job / "stop-verified.json").exists():
                continue
            try:
                owner = json.loads((job / "owner.json").read_text())
                result = runner.status_one(policy, {"id": job.name, **owner})
                active = active or not result.get("termination_confirmed", False)
            except Exception:
                active = True  # Preserve lifetime when supervision cannot be proved.
        if active:
            idle = time.monotonic()
        elif time.monotonic() - idle > 60:
            return
        time.sleep(2)


def ui(policy_path):
    request = json.loads(sys.stdin.buffer.readline(1048576))
    secret = request["secret"]
    if len(secret) != 64 or any(c not in "0123456789abcdef" for c in secret):
        raise ValueError("SCIENCE_WSL_UI_SECRET_INVALID")
    replies, lock, sequence = {}, threading.Lock(), [0]

    class Control(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.headers.get("X-Science-Control") != secret:
                self.send_error(401)
                return
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 1048576:
                self.send_error(413)
                return
            body = json.loads(self.rfile.read(size) or b"{}")
            with lock:
                sequence[0] += 1
                ident = sequence[0]
                answer = replies[ident] = queue.Queue(maxsize=1)
                emit({"type": "control", "id": ident, "path": self.path, "body": body})
            try:
                value = answer.get(timeout=30)
                data = json.dumps(value.get("value", {"error": value.get("error")})).encode()
                self.send_response(400 if "error" in value else 200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except queue.Empty:
                self.send_error(504)
            finally:
                with lock:
                    replies.pop(ident, None)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Control)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    import socket
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    environment = {k: v for k, v in request.get("environment", {}).items() if k in ("R_LIBS_USER", "R_LIBS") and isinstance(v, str)}
    environment.update(os.environ)
    environment.update(SCIENCE_SHINY_PORT=str(port), SCIENCE_CONTROL_PORT=str(server.server_address[1]), SCIENCE_SHINY_SECRET=secret,
                       R_PROFILE_USER="/dev/null", R_ENVIRON_USER="/dev/null")
    app = Path(__file__).parent.parent / "shiny/app.R"
    # The UI uses its own selected R context, separate from scientific jobs.
    executable = request["executable"]
    runner = runtime()
    runner.environment_probe(runner.load_policy(policy_path), "r", ["jsonlite", "shiny", "httpuv", "curl"], executable=executable,
                             overrides={k: v for k, v in environment.items() if k in ("R_LIBS_USER", "R_LIBS")})
    process = subprocess.Popen([executable, "--vanilla", str(app)], cwd=policy_path.parent, env=environment,
                               stdin=subprocess.DEVNULL, stdout=sys.stderr, stderr=sys.stderr, start_new_session=True)

    def read_replies():
        try:
            for line in sys.stdin.buffer:
                value = json.loads(line)
                with lock:
                    target = replies.get(value.get("id"))
                if target:
                    target.put_nowait(value)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                threading.Timer(3, lambda: process.poll() is None and os.killpg(process.pid, signal.SIGKILL)).start()

    threading.Thread(target=read_replies, daemon=True).start()
    emit({"type": "started", "port": port})
    try:
        return process.wait()
    finally:
        server.shutdown()
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def main():
    mode, policy_path = sys.argv[1], private(Path(sys.argv[2]))
    runner = runtime()
    policy = runner.load_policy(policy_path)
    if mode == "anchor":
        return anchor(runner, policy)
    if mode == "ui":
        return ui(policy_path)
    if mode != "rpc":
        raise ValueError("SCIENCE_WSL_OPERATION_INVALID")
    request = json.loads(sys.stdin.buffer.readline(48 * 1048576))
    if request["action"] == "software":
        args = request["request"]
        if args.get("mode") not in ("imports", "versions", "compare", "python-compatibility", "cli"):
            raise ValueError("SCIENCE_WSL_SOFTWARE_MODE_INVALID")
        result = subprocess.run(["/usr/bin/python3", "-I", str(Path(__file__).parent / "software_probe.py"), json.dumps(args)], capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise ValueError("SCIENCE_WSL_SOFTWARE_PROBE_FAILED:" + result.stderr[-500:])
        value = json.loads(result.stdout)
    elif request["action"] == "workspace":
        value = {"root": str(workspace(policy_path, request["project"]))}
    elif request["action"] == "file":
        sys.path.insert(0, str(Path(__file__).parent))
        from workspace_bridge import file_rpc
        value = file_rpc(request["request"])
    elif request["action"] == "environment":
        value = runner.environment_probe(policy, request["language"], request.get("packages", []), executable=request.get("executable"), overrides=request.get("overrides"))
    else:
        value = runner.handle(policy, request, policy_path)
    emit(value)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        emit({"error": str(error)})
        raise SystemExit(1)
