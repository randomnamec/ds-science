"""Owned runner protocol tests; no SSH, accounts, scheduler or private data."""
import base64
import copy
import hashlib
import hmac
import importlib.util
import pathlib
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("owned_compute_runner", ROOT / "packages/dsh-science-workbench/workers/compute/runner.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RunnerProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="owned-runner-policy-")
        self.root = pathlib.Path(self.temporary.name)
        self.key = b"controlled-synthetic-test-signing-key"
        (self.root / "key").write_bytes(self.key)
        (self.root / "key").chmod(0o600)
        self.policy = {"type": "local", "backend_id": "compute-backend-owned", "state_root": str(self.root), "key_path": str(self.root / "key"), "executables": ["/usr/bin/python3"]}
        code = "print('owned synthetic protocol')"
        job = {"runner_version": "compute-runner/3", "project": "owned", "job_kind": "analysis", "runtime_mode": "unbounded", "wall_time_seconds": None, "code": code, "code_hash": runner.digest(code.encode()), "resources": {"cpus": 1, "memory_mb": 128, "gpus": 0, "disk_mb": 16}, "output_paths": ["result.json"], "environment": {"executable": "/usr/bin/python3", "executable_hash": runner.digest(pathlib.Path("/usr/bin/python3").read_bytes())}, "inputs": [], "health_interval_seconds": 60}
        permit = {"job_id": "compute-job-00000000-0000-0000-0000-000000000001", "backend_id": self.policy["backend_id"], "project": job["project"], "spec_hash": runner.digest(runner.canonical(job)), "grant_id": "owned-grant", "admit_until": time.time() + 60, "resources": job["resources"], "output_paths": job["output_paths"], "data_labels": ["SYNTHETIC"], "unbounded_analysis": True}
        self.request = {"spec": job, "permit": self.sign(permit)}

    def tearDown(self):
        self.temporary.cleanup()

    def sign(self, permit):
        unsigned = {k: v for k, v in permit.items() if k != "signature"}
        return {**unsigned, "signature": hmac.new(self.key, runner.canonical(unsigned), hashlib.sha256).hexdigest()}

    def resign(self, request):
        request["permit"]["spec_hash"] = runner.digest(runner.canonical(request["spec"]))
        request["permit"] = self.sign(request["permit"])
        return request

    def test_valid_permit_binds_explicit_unbounded_analysis(self):
        runner.verify_request(self.policy, self.request)

    def test_absence_only_releases_after_signed_persistent_admission_closure(self):
        request = {"id": self.request["permit"]["job_id"], "spec_hash": self.request["permit"]["spec_hash"]}
        self.assertFalse(runner.reconcile(self.policy, request)["verified_absence"])
        unsigned = {"action": "CLOSE_ADMISSION", "backend_id": self.policy["backend_id"], "project": "owned", "job_id": request["id"], "spec_hash": request["spec_hash"]}
        closure = self.sign(unsigned)
        with self.assertRaisesRegex(ValueError, "CLOSURE_SIGNATURE"):
            runner.reconcile(self.policy, {**request, "closure": {**closure, "signature": "0" * 64}})
        result = runner.reconcile(self.policy, {**request, "closure": closure})
        self.assertTrue(result["admission_closed"])
        self.assertEqual(result, runner.reconcile(self.policy, {**request, "closure": closure}))
        with mock.patch.object(runner, "command") as command:
            with self.assertRaisesRegex(ValueError, "ADMISSION_CLOSED"):
                runner.submit(self.policy, self.request, self.root / "policy")
            command.assert_not_called()
        self.assertFalse(runner.job_path(self.policy, request["id"]).exists())

    def test_existing_submission_without_owner_remains_unknown_after_closure_request(self):
        request = {"id": self.request["permit"]["job_id"], "spec_hash": self.request["permit"]["spec_hash"]}
        closure = self.sign({"action": "CLOSE_ADMISSION", "backend_id": self.policy["backend_id"], "project": "owned", "job_id": request["id"], "spec_hash": request["spec_hash"]})
        path = runner.job_path(self.policy, request["id"])
        path.mkdir(mode=0o700)
        runner.atomic_json(path / "request.json", self.request)
        result = runner.reconcile(self.policy, {**request, "closure": closure})
        self.assertEqual(result["status"], "SUBMISSION_UNKNOWN")
        self.assertFalse(result["verified_absence"])
        self.assertFalse((self.root / "admissions" / (request["id"] + ".closed.json")).exists())
        (path / "request.json").unlink()
        self.assertEqual(runner.reconcile(self.policy, {**request, "closure": closure})["status"], "SUBMISSION_UNKNOWN")

    def test_tampered_spec_and_fake_approval_start_no_subprocess_or_job_directory(self):
        request = copy.deepcopy(self.request)
        request["spec"]["code"] = "print('changed')"
        request["approved"] = True
        before = set(self.root.iterdir())
        with mock.patch.object(runner, "command") as command:
            with self.assertRaisesRegex(ValueError, "PERMIT_SPEC_MISMATCH"):
                runner.submit(self.policy, request, self.root / "policy")
            command.assert_not_called()
        self.assertEqual(before, set(self.root.iterdir()))

    def test_untrusted_signature_and_backend_mismatch_are_rejected(self):
        request = copy.deepcopy(self.request)
        request["permit"]["signature"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "INVALID_EXECUTION_PERMIT"):
            runner.verify_request(self.policy, request)
        with self.assertRaisesRegex(ValueError, "BACKEND_PROJECT"):
            runner.verify_request({**self.policy, "backend_id": "different"}, self.request)

    def test_revocation_and_admission_expiry_are_distinct_from_runtime_duration(self):
        with self.assertRaisesRegex(ValueError, "GRANT_REVOKED"):
            runner.verify_request({**self.policy, "revoked_grants": ["owned-grant"]}, self.request)
        request = copy.deepcopy(self.request)
        request["permit"]["admit_until"] = 0
        request["permit"] = self.sign(request["permit"])
        with self.assertRaisesRegex(ValueError, "ADMISSION_EXPIRED"):
            runner.verify_request(self.policy, request)

    def test_signed_but_invalid_plot_or_disabled_monitoring_is_rejected(self):
        for seconds in [None, 0, -1, 3601]:
            request = copy.deepcopy(self.request)
            request["spec"].update({"job_kind": "plot", "runtime_mode": "bounded", "wall_time_seconds": seconds})
            with self.assertRaisesRegex(ValueError, "PLOT_RUNTIME"):
                runner.verify_request(self.policy, self.resign(request))
        request = copy.deepcopy(self.request)
        request["spec"]["health_interval_seconds"] = 0
        with self.assertRaisesRegex(ValueError, "MONITORING_INTERVAL"):
            runner.verify_request(self.policy, self.resign(request))

    def test_signed_input_hash_and_output_scope_are_checked_before_start(self):
        request = copy.deepcopy(self.request)
        request["spec"]["inputs"] = [{"id": "owned", "label": "SYNTHETIC", "sha256": "0" * 64, "base64": base64.b64encode(b"controlled").decode()}]
        with self.assertRaisesRegex(ValueError, "INPUT_HASH"):
            runner.verify_request(self.policy, self.resign(request))

        request = copy.deepcopy(self.request)
        request["spec"]["output_paths"] = ["../outside"]
        request["permit"]["output_paths"] = ["../outside"]
        with self.assertRaisesRegex(ValueError, "UNSAFE_OUTPUT"):
            runner.verify_request(self.policy, self.resign(request))

    def test_remote_admission_requires_complete_payload_upload_even_with_no_inputs(self):
        policy = {**self.policy, "type": "ssh"}
        with self.assertRaisesRegex(ValueError, "COMPLETE_PAYLOAD_UPLOAD"):
            runner.verify_request(policy, self.request)
        request = copy.deepcopy(self.request)
        request["permit"].update({"outbound_payload_hash": request["permit"]["spec_hash"], "outbound_payload_label": "SYNTHETIC", "upload_grant_id": "owned-upload"})
        request["permit"] = self.sign(request["permit"])
        runner.verify_request(policy, request)

    def test_signed_project_revocation_is_persistent_idempotent_and_checked_without_policy_reload(self):
        revocation = self.sign({"backend_id": self.policy["backend_id"], "project": "owned", "grant_id": "owned-grant", "action": "REVOKE", "nonce": "owned-revocation"})
        invalid = {**revocation, "signature": "0" * 64}
        with self.assertRaisesRegex(ValueError, "REVOCATION_SIGNATURE"):
            runner.revoke(self.policy, invalid)
        self.assertFalse((self.root / "revocations.json").exists())
        runner.revoke(self.policy, revocation)
        runner.revoke(self.policy, revocation)
        self.assertEqual((self.root / "revocations.json").stat().st_mode & 0o077, 0)
        with self.assertRaisesRegex(ValueError, "GRANT_REVOKED"):
            runner.verify_request(self.policy, self.request)
        with self.assertRaisesRegex(ValueError, "PROJECT_CONFLICT"):
            runner.revoke(self.policy, self.sign({**revocation, "project": "other"}))

    def test_dispatch_rechecks_fixed_bytes_packages_and_revocation_but_not_admission_ttl(self):
        request = copy.deepcopy(self.request)
        request["spec"].update({"language": "python", "fixed_files": {"request.json": '{"synthetic":true}'}})
        environment = {"version": "owned-test", "packages": [{"name": "owned", "ecosystem": "pypi", "version": "1"}]}
        request["spec"]["environment"]["locked"] = environment
        request["permit"]["admit_until"] = 0
        request = self.resign(request)
        path = self.root / request["permit"]["job_id"]
        (path / "inputs").mkdir(parents=True)
        (path / "inputs/code.py").write_text(request["spec"]["code"])
        fixed = path / "inputs/request.json"
        fixed.write_text(request["spec"]["fixed_files"]["request.json"])
        with mock.patch.object(runner, "environment_probe", return_value=environment):
            runner.verify_dispatch(self.policy, path, request)
            fixed.write_text('{"synthetic":false}')
            with self.assertRaisesRegex(ValueError, "FIXED_INPUT_CHANGED"):
                runner.verify_dispatch(self.policy, path, request)
            fixed.write_text(request["spec"]["fixed_files"]["request.json"])
        changed = {**environment, "packages": [{"name": "owned", "ecosystem": "pypi", "version": "2"}]}
        with mock.patch.object(runner, "environment_probe", return_value=changed):
            with self.assertRaisesRegex(ValueError, "ENVIRONMENT_CHANGED:packages"):
                runner.verify_dispatch(self.policy, path, request)
        runner.revoke(self.policy, self.sign({"backend_id": self.policy["backend_id"], "project": "owned", "grant_id": "owned-grant", "action": "REVOKE", "nonce": "owned-revocation"}))
        with mock.patch.object(runner, "environment_probe") as probe:
            with self.assertRaisesRegex(ValueError, "REVOKED_BEFORE_DISPATCH"):
                runner.verify_dispatch(self.policy, path, request)
            probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
