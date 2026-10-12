import json
import importlib.util
import hashlib
import inspect
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "workbench" / "native_host.py"


def load_native_host_module():
    spec = importlib.util.spec_from_file_location("native_host_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class NativeHostConfigurationTests(unittest.TestCase):
    def test_development_snapshots_keep_old_bytes_and_verify_cached_content(self):
        module = load_native_host_module()
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "source"
            source.mkdir()
            (source / "package.json").write_text(json.dumps({"files": ["entry.js"]}))
            entry = source / "entry.js"
            entry.write_text("first")
            first = module.pack_snapshot(source, base / "snapshots", "owned")
            original = first.read_bytes()
            self.assertEqual(module.pack_snapshot(source, base / "snapshots", "owned"), first)
            entry.write_text("second")
            second = module.pack_snapshot(source, base / "snapshots", "owned")
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_bytes(), original)
            second.write_bytes(b"changed cached archive")
            with self.assertRaises(module.ConfigurationError):
                module.pack_snapshot(source, base / "snapshots", "owned")

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.executables = {}
        for name in ("node", "cli", "python", "r", "pnpm"):
            path = self.base / "tools" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("#!/bin/sh\nexit 0\n")
            path.chmod(0o755)
            self.executables[name] = path

    def tearDown(self):
        self.temporary.cleanup()

    def test_current_release_is_locked_to_the_built_archive_hash(self):
        module = load_native_host_module()
        package = json.loads((ROOT / "packages/dsh-science-workbench/package.json").read_text())
        archive = ROOT / "dist" / f"dsh-science-workbench-{package['version']}.tgz"

        self.assertTrue(archive.is_file())
        self.assertEqual(
            module.LOCKED_RELEASE_SHA256.get(package["version"]),
            hashlib.sha256(archive.read_bytes()).hexdigest(),
        )

    def command(self, extra=None, **overrides):
        values = {
            "area": self.base / "area",
            "layout": self.base / "layout.json",
            "node": self.executables["node"],
            "cli": self.executables["cli"],
            "python": self.executables["python"],
            "r": self.executables["r"],
            "pnpm": self.executables["pnpm"],
            "audit_root": self.base / "evidence",
            "host": "127.0.0.1",
            "port": "29121",
        }
        values.update(overrides)
        command = ["python3", str(SCRIPT), "init"]
        for name, value in values.items():
            command.extend(("--" + name.replace("_", "-"), str(value)))
        if extra:
            for name, value in extra.items():
                command.extend(("--" + name.replace("_", "-"), str(value)))
        return command, values

    def run_init(self, extra=None, **overrides):
        command, values = self.command(extra=extra, **overrides)
        return subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            capture_output=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        ), values

    def test_init_writes_an_explicit_credential_free_layout(self):
        result, values = self.run_init()

        self.assertEqual(result.returncode, 0, result.stderr)
        layout = json.loads(values["layout"].read_text())
        for field in (
            "area",
            "node",
            "cli",
            "python",
            "r",
            "rLibrary",
            "pnpm",
            "auditRoot",
        ):
            self.assertTrue(Path(layout[field]).is_absolute(), field)
        self.assertEqual(layout["host"], "127.0.0.1")
        self.assertEqual(layout["port"], 29121)
        self.assertEqual(layout["profile"], "workbench")
        self.assertEqual(layout["externalModel"], "DISABLED")
        self.assertNotIn("/Volumes/d", values["layout"].read_text())
        self.assertTrue((values["area"] / "dsh-home/profiles/workbench/package.json").is_file())
        self.assertTrue((values["area"] / "project/data.csv").is_file())
        self.assertTrue(Path(layout["rLibrary"]).is_dir())

    def test_init_rejects_relative_paths_before_creating_the_area(self):
        result, values = self.run_init(area=Path("relative-area"))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("absolute", result.stderr.lower())
        self.assertFalse((ROOT / "relative-area").exists())
        self.assertFalse(values["layout"].exists())

    def test_init_rejects_a_missing_runtime_executable(self):
        result, values = self.run_init(node=self.base / "missing-node")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("executable", result.stderr.lower())
        self.assertFalse(values["area"].exists())
        self.assertFalse(values["layout"].exists())

    def test_init_rejects_a_non_loopback_host(self):
        result, values = self.run_init(host="0.0.0.0")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("loopback", result.stderr.lower())
        self.assertFalse(values["area"].exists())
        self.assertFalse(values["layout"].exists())

    def test_init_rejects_loopback_names_that_native_clients_do_not_use(self):
        for host in ("localhost", "::1"):
            with self.subTest(host=host):
                result, values = self.run_init(
                    host=host,
                    area=self.base / ("area-" + host.replace(":", "v6")),
                    layout=self.base / ("layout-" + host.replace(":", "v6") + ".json"),
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("127.0.0.1", result.stderr)
                self.assertFalse(values["area"].exists())

    def test_init_refuses_to_reuse_a_nonempty_area(self):
        area = self.base / "occupied"
        area.mkdir()
        (area / "keep.txt").write_text("do not overwrite\n")

        result, values = self.run_init(area=area)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-empty", result.stderr.lower())
        self.assertEqual((area / "keep.txt").read_text(), "do not overwrite\n")
        self.assertFalse(values["layout"].exists())

    def test_init_records_explicit_nfcore_fixture_paths(self):
        inspection = self.base / "fixtures" / "inspection"
        inspection.mkdir(parents=True)
        readiness = self.base / "fixtures" / "docker-readiness.json"
        build = self.base / "fixtures" / "docker-build.json"
        readiness.write_text("{}\n")
        build.write_text("{}\n")

        result, values = self.run_init(
            extra={
                "nfcore_inspection": inspection,
                "docker_readiness": readiness,
                "docker_build": build,
            }
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        layout = json.loads(values["layout"].read_text())
        self.assertEqual(layout["nfcoreInspection"], str(inspection))
        self.assertEqual(layout["dockerReadiness"], str(readiness))
        self.assertEqual(layout["dockerBuild"], str(build))

    def test_load_layout_revalidates_mutable_paths_and_port(self):
        result, values = self.run_init()
        self.assertEqual(result.returncode, 0, result.stderr)
        module = load_native_host_module()
        layout = json.loads(values["layout"].read_text())

        for field, invalid in (("area", "relative"), ("port", 70000), ("node", str(self.base / "missing"))):
            with self.subTest(field=field):
                changed = {**layout, field: invalid}
                values["layout"].write_text(json.dumps(changed))
                with self.assertRaises(module.ConfigurationError):
                    module.load_layout(str(values["layout"]))
        values["layout"].write_text(json.dumps(layout))

    def test_start_rejects_an_immediate_child_failure_and_records_it(self):
        module = load_native_host_module()
        area = self.base / "failed-start"
        for relative in ("project", "dsh-home/profiles/workbench"):
            (area / relative).mkdir(parents=True, exist_ok=True)
        layout = {
            "area": str(area),
            "cli": str(self.executables["cli"]),
            "node": "/bin/false",
            "python": str(self.executables["python"]),
            "r": str(self.executables["r"]),
            "rLibrary": str(area / "r-library"),
            "pnpm": str(self.executables["pnpm"]),
            "auditRoot": str(self.base / "failed-start-audit"),
            "host": "127.0.0.1",
            "port": 29122,
            "profile": "workbench",
            "externalModel": "DISABLED",
        }

        with self.assertRaises(module.ConfigurationError):
            module.start(layout, ready_timeout=0.5)

        record = json.loads((area / "host-process.json").read_text())
        self.assertEqual(record["status"], "START_FAILED")
        self.assertIsNotNone(record["exitCode"])

    def test_start_accepts_a_ten_minute_timeout_for_slow_server_storage(self):
        module = load_native_host_module()
        area = self.base / "slow-storage-start"
        for relative in ("project", "dsh-home/profiles/workbench"):
            (area / relative).mkdir(parents=True, exist_ok=True)
        layout = {
            "area": str(area),
            "cli": str(self.executables["cli"]),
            "node": str(self.executables["node"]),
            "python": str(self.executables["python"]),
            "r": str(self.executables["r"]),
            "rLibrary": str(area / "r-library"),
            "pnpm": str(self.executables["pnpm"]),
            "auditRoot": str(self.base / "slow-storage-audit"),
            "host": "127.0.0.1",
            "port": 29129,
            "profile": "workbench",
            "externalModel": "DISABLED",
        }

        with mock.patch.object(module, "port_open", return_value=False), mock.patch.object(
            module.subprocess, "Popen", side_effect=RuntimeError("spawn reached")
        ):
            with self.assertRaisesRegex(RuntimeError, "spawn reached"):
                module.start(layout, ready_timeout=600)

        self.assertFalse((area / "host-start.lock").exists())
        with self.assertRaisesRegex(module.ConfigurationError, "between 0.1 and 600"):
            module.start(layout, ready_timeout=600.01)

    def test_shutdown_grace_covers_slow_server_storage_flush(self):
        module = load_native_host_module()
        timeout = inspect.signature(module.terminate_owned).parameters["timeout"].default

        self.assertEqual(timeout, 30)

    def test_start_rejects_an_occupied_port_before_spawning(self):
        module = load_native_host_module()
        area = self.base / "occupied-port"
        for relative in ("project", "dsh-home/profiles/workbench"):
            (area / relative).mkdir(parents=True, exist_ok=True)
        layout = {
            "area": str(area),
            "cli": str(self.executables["cli"]),
            "node": str(self.executables["node"]),
            "python": str(self.executables["python"]),
            "r": str(self.executables["r"]),
            "rLibrary": str(area / "r-library"),
            "pnpm": str(self.executables["pnpm"]),
            "auditRoot": str(self.base / "occupied-port-audit"),
            "host": "127.0.0.1",
            "port": 29123,
            "profile": "workbench",
            "externalModel": "DISABLED",
        }

        with mock.patch.object(module, "port_open", return_value=True), mock.patch.object(
            module.subprocess, "Popen"
        ) as popen:
            with self.assertRaises(module.ConfigurationError):
                module.start(layout, ready_timeout=0.5)
            popen.assert_not_called()
        self.assertFalse((area / "host-start.lock").exists())

    def test_start_cleans_old_orphan_group_before_overwriting_record(self):
        module = load_native_host_module()
        area = self.base / "old-orphan"
        for relative in ("project", "dsh-home/profiles/workbench"):
            (area / relative).mkdir(parents=True, exist_ok=True)
        old_record = {
            "pid": 123,
            "command": ["node", "old-cli"],
            "startToken": "42",
            "processGroup": 123,
            "session": 123,
            "status": "STARTING",
        }
        (area / "host-process.json").write_text(json.dumps(old_record))
        layout = {
            "area": str(area),
            "cli": str(self.executables["cli"]),
            "node": str(self.executables["node"]),
            "python": str(self.executables["python"]),
            "r": str(self.executables["r"]),
            "rLibrary": str(area / "r-library"),
            "pnpm": str(self.executables["pnpm"]),
            "auditRoot": str(self.base / "old-orphan-audit"),
            "host": "127.0.0.1",
            "port": 29126,
            "profile": "workbench",
            "externalModel": "DISABLED",
        }

        with mock.patch.object(
            module, "process_group_members", return_value=[456]
        ), mock.patch.object(
            module, "owned_process", return_value=False
        ), mock.patch.object(
            module,
            "terminate_owned",
            side_effect=module.ConfigurationError("old orphan cleanup attempted"),
        ) as terminate, mock.patch.object(module.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(module.ConfigurationError, "old orphan cleanup attempted"):
                module.start(layout, ready_timeout=0.5)

        terminate.assert_called_once_with(old_record)
        popen.assert_not_called()
        self.assertEqual(json.loads((area / "host-process.json").read_text()), old_record)

    def test_readiness_requires_the_nonce_owned_by_this_start(self):
        module = load_native_host_module()
        layout = {"host": "127.0.0.1", "port": 29124}

        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {
                "ready": True,
                "providers": [{"id": "science-fixture"}],
                "readinessNonce": "another-start",
            }
        ).encode()
        with mock.patch.object(module.urllib.request, "urlopen", return_value=response):
            self.assertFalse(module.ready(layout, "this-start"))

        response.__enter__.return_value.read.return_value = json.dumps(
            {
                "ready": True,
                "providers": [{"id": "science-fixture"}],
                "readinessNonce": "this-start",
            }
        ).encode()
        with mock.patch.object(module.urllib.request, "urlopen", return_value=response):
            self.assertTrue(module.ready(layout, "this-start"))

    def test_start_cleans_up_when_identity_disappears_after_readiness(self):
        module = load_native_host_module()
        area = self.base / "readiness-race"
        for relative in ("project", "dsh-home/profiles/workbench"):
            (area / relative).mkdir(parents=True, exist_ok=True)
        layout = {
            "area": str(area),
            "cli": str(self.executables["cli"]),
            "node": str(self.executables["node"]),
            "python": str(self.executables["python"]),
            "r": str(self.executables["r"]),
            "rLibrary": str(area / "r-library"),
            "pnpm": str(self.executables["pnpm"]),
            "auditRoot": str(self.base / "readiness-race-audit"),
            "host": "127.0.0.1",
            "port": 29125,
            "profile": "workbench",
            "externalModel": "DISABLED",
        }
        command = [
            layout["node"],
            layout["cli"],
            "--profile",
            "workbench",
            "--host",
            "127.0.0.1",
            "--port",
            "29125",
            "--no-open",
        ]
        identity = {
            "argv": command,
            "startToken": "42",
            "processGroup": 123,
            "session": 123,
        }
        process = mock.MagicMock()
        process.pid = 123
        process.poll.return_value = None
        process.returncode = None

        with mock.patch.object(module, "port_open", return_value=False), mock.patch.object(
            module.subprocess, "Popen", return_value=process
        ), mock.patch.object(
            module, "process_identity", side_effect=[identity, identity, None]
        ), mock.patch.object(
            module, "ready", return_value=True
        ), mock.patch.object(module, "terminate_owned") as terminate:
            with self.assertRaises(module.ConfigurationError):
                module.start(layout, ready_timeout=0.5)

        terminate.assert_called_once()
        record = json.loads((area / "host-process.json").read_text())
        self.assertEqual(record["status"], "START_FAILED")
        self.assertNotEqual(record.get("argv"), [])


class NativeTestSourceContracts(unittest.TestCase):
    def source(self, name):
        return (ROOT / "tests" / "workbench" / name).read_text()

    def test_native_suites_accept_an_explicit_isolated_layout(self):
        for name in (
            "native.mjs",
            "kdense-native.mjs",
            "nfcore-native.mjs",
            "nfcore-docker-native.mjs",
        ):
            self.assertIn("SCIENCE_WORKBENCH_TEST_LAYOUT", self.source(name), name)

    def test_native_core_uses_layout_for_evidence_and_replay_python(self):
        source = self.source("native.mjs")
        self.assertIn("layout.auditRoot", source)
        self.assertIn("layout.python", source)
        self.assertNotIn("/Volumes/d", source)
        self.assertNotIn("resolve('audit/workbench')", source)

    def test_kdense_native_uses_server_audit_root(self):
        source = self.source("kdense-native.mjs")
        self.assertIn("layout.auditRoot", source)
        self.assertNotIn("resolve('audit/kdense')", source)

    def test_nfcore_native_uses_explicit_inspection_and_audit_paths(self):
        source = self.source("nfcore-native.mjs")
        self.assertIn("layout.nfcoreInspection", source)
        self.assertIn("layout.auditRoot", source)
        self.assertNotIn("join(audit,'rnaseq-inspection')", source)
        self.assertNotIn("resolve('audit/nfcore')", source)

    def test_nfcore_docker_native_uses_explicit_server_fixtures(self):
        source = self.source("nfcore-docker-native.mjs")
        self.assertIn("layout.nfcoreInspection", source)
        self.assertIn("layout.dockerReadiness", source)
        self.assertIn("layout.dockerBuild", source)
        self.assertIn("layout.auditRoot", source)
        self.assertNotIn("audit/nfcore-docker/docker-readiness.json", source)
        self.assertNotIn("audit/nfcore-docker/image-build-final.json", source)
        self.assertLess(
            source.index("try{"), source.index("readFileSync(layout.dockerReadiness)")
        )


class NativeHostInstallBoundaryTests(unittest.TestCase):
    def test_network_is_an_explicit_install_only_environment_choice(self):
        module = load_native_host_module()
        layout = {
            "area": "/tmp/science-owned-test-area",
            "rLibrary": "/tmp/science-owned-test-area/r-library",
        }

        offline = module.environment(layout)
        online = module.environment(layout, allow_network=True)

        self.assertEqual(offline["npm_config_offline"], "true")
        self.assertEqual(online["npm_config_offline"], "false")
        self.assertEqual(offline["R_LIBS_USER"], layout["rLibrary"])
        self.assertEqual(offline["R_ENVIRON"], "/dev/null")
        self.assertEqual(offline["R_PROFILE"], "/dev/null")
        self.assertEqual(
            offline["R_LIBS_SITE"], "/tmp/science-owned-test-area/r-site-library"
        )
        self.assertNotIn("HTTP_PROXY", online)
        self.assertNotIn("HTTPS_PROXY", online)

    def test_process_identity_requires_exact_argv_start_token_and_group(self):
        module = load_native_host_module()
        record = {
            "pid": 123,
            "command": ["node", "cli", "--profile", "workbench"],
            "startToken": "42",
            "processGroup": 123,
            "session": 123,
        }
        with mock.patch.object(
            module,
            "process_identity",
            return_value={
                "argv": record["command"],
                "startToken": "42",
                "processGroup": 123,
                "session": 123,
            },
        ):
            self.assertTrue(module.owned_process(record))
        changed = {**record, "command": [*record["command"], "--port", "19031"]}
        with mock.patch.object(
            module,
            "process_identity",
            return_value={
                "argv": record["command"],
                "startToken": "42",
                "processGroup": 123,
                "session": 123,
            },
        ):
            self.assertFalse(module.owned_process(changed))

    def test_orphaned_owned_process_group_is_stopped_after_leader_exit(self):
        module = load_native_host_module()
        record = {
            "pid": 123,
            "command": ["node", "cli"],
            "startToken": "42",
            "processGroup": 123,
            "session": 123,
        }

        def identity(pid):
            if pid == 123:
                return None
            return {"argv": ["child"], "startToken": "9", "processGroup": 123, "session": 123}

        with mock.patch.object(module, "process_identity", side_effect=identity), mock.patch.object(
            module, "process_group_members", side_effect=[[456], []]
        ), mock.patch.object(module.os, "killpg") as killpg:
            module.terminate_owned(record, timeout=0.2)

        killpg.assert_called_once_with(123, module.signal.SIGTERM)

    def test_zombie_leader_with_same_kernel_identity_does_not_block_group_cleanup(self):
        module = load_native_host_module()
        record = {
            "pid": 123,
            "command": ["node", "cli"],
            "startToken": "42",
            "processGroup": 123,
            "session": 123,
        }

        def identity(pid):
            if pid == 123:
                return {
                    "argv": [],
                    "state": "Z",
                    "startToken": "42",
                    "processGroup": 123,
                    "session": 123,
                }
            return {
                "argv": ["child"],
                "state": "S",
                "startToken": "9",
                "processGroup": 123,
                "session": 123,
            }

        with mock.patch.object(module, "process_identity", side_effect=identity), mock.patch.object(
            module, "process_group_members", side_effect=[[456], []]
        ), mock.patch.object(module.os, "killpg") as killpg:
            module.terminate_owned(record, timeout=0.2)

        killpg.assert_called_once_with(123, module.signal.SIGTERM)

    def test_install_logs_are_not_reused_after_a_failure(self):
        module = load_native_host_module()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = module.new_log_path(root, "install-release")
            first.write_text("preserved failure\n")
            second = module.new_log_path(root, "install-release")

            self.assertNotEqual(first, second)
            self.assertEqual(first.read_text(), "preserved failure\n")

    def test_release_hash_verification_rejects_changed_bytes(self):
        module = load_native_host_module()
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "release.tgz"
            package.write_bytes(b"immutable release bytes")
            expected = hashlib.sha256(package.read_bytes()).hexdigest()
            with mock.patch.dict(module.LOCKED_RELEASE_SHA256, {"test": expected}):
                self.assertEqual(module.verify_release(package, "test"), expected)
                package.write_bytes(b"changed")
                with self.assertRaises(module.ConfigurationError):
                    module.verify_release(package, "test")


if __name__ == "__main__":
    unittest.main()
