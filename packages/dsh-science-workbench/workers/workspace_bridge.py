"""User-operated file/PTY bridge. Stdlib only; Linux and macOS.

`files` is a single bounded read-only RPC over SSH stdin. `pty` wraps a
local command in a real PTY. `serve` exposes the same features to a notebook
through a user-provided HTTPS tunnel. No file content or terminal input is logged.
"""
import argparse
import base64
import collections
import fcntl
import hmac
import json
import os
import pathlib
import pty
import secrets
import select
import signal
import stat
import struct
import sys
import termios
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_READ = 32 * 1024 * 1024
MAX_INPUT = 64 * 1024
MAX_BUFFER = 1024 * 1024


def emit(value):
    print(json.dumps(value, ensure_ascii=True), flush=True)


def bounded_int(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("INVALID_INTEGER")
    return value


def open_under(root, path):
    """Walk relative to a root descriptor, rejecting symlinks at every component."""
    root = os.path.realpath(root)
    if not isinstance(path, str) or len(path) > 4096 or "\0" in path:
        raise ValueError("INVALID_PATH")
    parts = pathlib.PurePosixPath(path).parts
    if path.startswith("/") or ".." in parts:
        raise ValueError("PATH_OUTSIDE_ROOT")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for i, part in enumerate(parts):
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            if i < len(parts) - 1:
                flags |= os.O_DIRECTORY
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def file_rpc(request):
    root = os.path.realpath(request.get("root", "/"))
    path = request.get("path", "")
    fd = open_under(root, path)
    try:
        info = os.fstat(fd)
        if request["action"] == "list":
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("NOT_A_DIRECTORY")
            offset = bounded_int(request.get("offset", 0), 0, 1000000)
            entries = []
            with os.scandir(fd) as children:
                for entry in children:
                    if len(entries) >= 10000:
                        raise ValueError("DIRECTORY_TOO_LARGE")
                    meta = entry.stat(follow_symlinks=False)
                    kind = ("directory" if stat.S_ISDIR(meta.st_mode) else
                            "file" if stat.S_ISREG(meta.st_mode) else "other")
                    entries.append({"name": entry.name, "type": kind,
                                    "size": meta.st_size if kind == "file" else None})
            entries.sort(key=lambda e: (e["type"] != "directory", e["name"]))
            return {"root": root, "path": path, "entries": entries[offset:offset + 200],
                    "next": offset + 200 if len(entries) > offset + 200 else None}
        if request["action"] != "read" or not stat.S_ISREG(info.st_mode):
            raise ValueError("NOT_A_REGULAR_FILE")
        limit = bounded_int(request.get("limit", 262144), 1, MAX_READ)
        if request.get("complete") and info.st_size > limit:
            raise ValueError("FILE_TOO_LARGE")
        with os.fdopen(os.dup(fd), "rb") as stream:
            data = stream.read(limit)
        return {"base64": base64.b64encode(data).decode(), "size": info.st_size,
                "truncated": info.st_size > len(data)}
    finally:
        os.close(fd)


def resize(fd, cols, rows):
    cols = bounded_int(cols, 2, 500)
    rows = bounded_int(rows, 2, 200)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


class Terminal:
    def __init__(self, argv, cwd, cols=100, rows=24):
        self.lock = threading.RLock()
        self.input_lock = threading.Lock()
        self.lifecycle = threading.Lock()
        self.output = collections.deque()
        self.sequence = 0
        self.bytes = 0
        self.closed = False
        self.exit_code = None
        self.touched = time.monotonic()
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            try:
                os.chdir(cwd)
                os.environ["TERM"] = "xterm-256color"
                os.execvpe(argv[0], argv, os.environ)
            except BaseException:
                os._exit(127)
        resize(self.fd, cols, rows)

    def append(self, data):
        with self.lock:
            self.sequence += 1
            self.output.append((self.sequence, data))
            self.bytes += len(data)
            while self.bytes > MAX_BUFFER:
                self.bytes -= len(self.output.popleft()[1])

    def input(self, data):
        raw = base64.b64decode(data, validate=True)
        if len(raw) > MAX_INPUT or self.closed:
            raise ValueError("TERMINAL_INPUT_DENIED")
        self.touched = time.monotonic()
        # Serialize writes, and handle partial PTY writes without losing bytes.
        with self.input_lock:
            view = memoryview(raw)
            while view:
                view = view[os.write(self.fd, view):]

    def poll(self, cursor):
        bounded_int(cursor, 0, 2**53 - 1)
        with self.lock:
            self.touched = time.monotonic()
            return {"cursor": self.sequence, "base64": base64.b64encode(
                b"".join(data for seq, data in self.output if seq > cursor)).decode(),
                "lost": bool(self.output and cursor < self.output[0][0] - 1),
                "closed": self.closed, "exitCode": self.exit_code}

    def finish(self):
        with self.lifecycle:
            if self.closed:
                return
            _, status = os.waitpid(self.pid, 0)
            self.exit_code = os.waitstatus_to_exitcode(status)
            self.closed = True
            os.close(self.fd)
            # Background members of the original shell group must not outlive it.
            self.kill_group(signal.SIGKILL)

    def kill_group(self, sig):
        try:
            os.killpg(self.pid, sig)
        except ProcessLookupError:
            pass

    def close(self):
        if self.closed:
            return
        self.kill_group(signal.SIGHUP)
        time.sleep(0.05)
        self.kill_group(signal.SIGKILL)
        self.finish()

    def pump(self, callback=None):
        try:
            data = os.read(self.fd, 16384)
        except OSError:
            data = b""
        if data:
            self.append(data)
            if callback:
                callback(data)
            return True
        self.finish()
        return False


def run_pty():
    initial = json.loads(sys.stdin.readline())
    terminal = Terminal(initial["argv"], initial["cwd"], initial["cols"], initial["rows"])
    def stop(*_):
        terminal.close()
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    emit({"ready": True})
    buffer = b""
    try:
        while not terminal.closed:
            ready, _, _ = select.select([sys.stdin.fileno(), terminal.fd], [], [], 1)
            if sys.stdin.fileno() in ready:
                chunk = os.read(sys.stdin.fileno(), MAX_INPUT)
                if not chunk:
                    break
                buffer += chunk
                if len(buffer) > 2 * MAX_INPUT:
                    raise ValueError("INPUT_LIMIT")
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    message = json.loads(line)
                    if message["action"] == "input":
                        terminal.input(message["base64"])
                    elif message["action"] == "resize":
                        resize(terminal.fd, message["cols"], message["rows"])
                    elif message["action"] == "close":
                        return
            if terminal.fd in ready and not terminal.closed:
                terminal.pump(lambda data: emit({"base64": base64.b64encode(data).decode()}))
        emit({"closed": True, "exitCode": terminal.exit_code})
    finally:
        terminal.close()


class Bridge:
    def __init__(self, root, token, allow_terminal=False):
        self.root = os.path.realpath(root)
        self.token = token
        self.allow_terminal = allow_terminal
        self.terminals = {}
        self.lock = threading.RLock()

    def rpc(self, request):
        action = request["action"]
        if action in ("list", "read"):
            return file_rpc({**request, "root": self.root})
        if action == "info":
            return {"root": self.root, "terminal": self.allow_terminal, "protocol": "science-workspace/1"}
        with self.lock:
            if action == "terminal-open":
                if not self.allow_terminal:
                    raise ValueError("TERMINAL_DISABLED")
                self.sweep()
                if len(self.terminals) >= 4:
                    raise ValueError("TERMINAL_LIMIT")
                path = request.get("path", "")
                fd = open_under(self.root, path)
                os.close(fd)
                terminal = Terminal(["/bin/bash", "-l"], os.path.join(self.root, path),
                                    request.get("cols", 100), request.get("rows", 24))
                identifier = secrets.token_hex(24)
                self.terminals[identifier] = terminal
                threading.Thread(target=self.reader, args=(terminal,), daemon=True).start()
                return {"id": identifier}
            terminal = self.terminals.get(request.get("id"))
            if terminal is None:
                raise ValueError("TERMINAL_NOT_FOUND")
            if action == "terminal-poll":
                return terminal.poll(request.get("cursor", 0))
            if action == "terminal-input":
                terminal.input(request["base64"])
            elif action == "terminal-resize":
                resize(terminal.fd, request["cols"], request["rows"])
            elif action == "terminal-close":
                terminal.close()
                del self.terminals[request["id"]]
            else:
                raise ValueError("UNKNOWN_ACTION")
            return {"ok": True}

    def sweep(self):
        for identifier, terminal in list(self.terminals.items()):
            if terminal.closed or time.monotonic() - terminal.touched > 600:
                terminal.close()
                self.terminals.pop(identifier, None)

    def reader(self, terminal):
        while not terminal.closed:
            try:
                ready, _, _ = select.select([terminal.fd], [], [], 1)
            except (ValueError, OSError):
                break
            if terminal.closed:
                break
            if time.monotonic() - terminal.touched > 600:
                terminal.close()
                break
            if ready and not terminal.pump():
                break

    def close(self):
        for terminal in list(self.terminals.values()):
            terminal.close()


def make_server(root, token, port=8765, allow_terminal=False):
    if len(token) < 32:
        raise ValueError("TOKEN_MUST_HAVE_AT_LEAST_32_CHARACTERS")
    bridge = Bridge(root, token, allow_terminal)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()):
                self.send_error(401)
                return
            if self.path != "/rpc":
                self.send_error(404)
                return
            try:
                length = bounded_int(int(self.headers.get("Content-Length", "0")), 1, 128 * 1024)
                result = bridge.rpc(json.loads(self.rfile.read(length)))
                payload, status = json.dumps(result).encode(), 200
            except Exception:
                payload, status = b'{"error":"BRIDGE_REQUEST_FAILED"}', 400
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.bridge = bridge
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["files", "pty", "serve"])
    parser.add_argument("--root", default="/content")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--allow-terminal", action="store_true")
    args = parser.parse_args()
    if args.mode == "files":
        try:
            emit(file_rpc(json.loads(sys.stdin.readline(128 * 1024))))
        except Exception:
            emit({"error": "REMOTE_FILE_REQUEST_FAILED"})
            raise SystemExit(1)
    elif args.mode == "pty":
        run_pty()
    else:
        token = os.environ.get("SCIENCE_WORKSPACE_TOKEN", "")
        server = make_server(args.root, token, args.port, args.allow_terminal)
        def stop(*_):
            server.bridge.close()
            raise SystemExit(0)
        signal.signal(signal.SIGTERM, stop)
        print("Workspace bridge listening on loopback port", server.server_port, flush=True)
        try:
            server.serve_forever()
        finally:
            server.bridge.close()
            server.server_close()


if __name__ == "__main__":
    main()
