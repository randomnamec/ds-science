import ast
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/workbench/verify_install.py"
PACKAGE_SCRIPT = ROOT / "scripts/workbench/package.py"

EXPECTED_SECURITY_SCOPE = {
    "integrityCoverage": "selected-direct-entrypoints",
    "selectedDirectEntrypointsVerified": True,
    "fullRuntimeClosureVerified": False,
    "registryIntegrityVerifiesInstalledBytes": False,
    "limitations": [
        "transitive-dependencies",
        "cwd-dependent-dynamic-resolution",
        "configuration-loaded-plugins",
        "native-binaries",
    ],
}


class VerifyInstallTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.profile_modules = self.base / "profile/node_modules"
        self.installed = self.profile_modules / ".pnpm/workbench/node_modules/dsh-science-workbench"
        (self.installed / "bin").mkdir(parents=True)
        (self.installed / "mcp").mkdir()
        (self.installed / "node_modules/.bin").mkdir(parents=True)
        (self.installed / "package.json").write_text(json.dumps({
            "version": "0.9.3",
            "peerDependencies": {"@deepseek-ai/cordis": "4.0.4"},
        }) + "\n")
        (self.installed / "bin/science.mjs").write_text("console.log('science')\n")
        (self.installed / "mcp/server.mjs").write_text("console.log('mcp')\n")
        cordis = self.profile_modules / ".pnpm/@deepseek-ai+cordis@4.0.4_fixture/node_modules/@deepseek-ai/cordis/bin.js"
        cordis.parent.mkdir(parents=True)
        cordis.write_text("console.log('cordis')\n")
        self.cordis_root = cordis.parent
        self.cordis_lib = self.cordis_root / "lib/index.js"
        self.cordis_lib.parent.mkdir()
        self.cordis_lib.write_text("export class Context {}\n")
        self.cordis_manifest = self.cordis_root / "package.json"
        self.cordis_manifest.write_text(json.dumps({
            "name": "@deepseek-ai/cordis",
            "version": "4.0.4",
            "main": "lib/index.js",
            "bin": {"cordis": "bin.js"},
            "peerDependencies": {
                "@deepseek-ai/cordis-plugin-include": "~1.0.9",
                "@deepseek-ai/cordis-plugin-loader": "~1.0.5",
            },
        }) + "\n")
        self.cordis_selected_entrypoints = {}
        for name, version in (
            ("@deepseek-ai/cordis-plugin-loader", "1.0.5"),
            ("@deepseek-ai/cordis-plugin-include", "1.0.9"),
        ):
            entrypoint_root = self.cordis_root.parent / name.removeprefix("@deepseek-ai/")
            entrypoint_file = entrypoint_root / "lib/index.js"
            entrypoint_file.parent.mkdir(parents=True)
            entrypoint_file.write_text(f"export default function {name.rsplit('-', 1)[-1]}() {{}}\n")
            entrypoint_manifest = entrypoint_root / "package.json"
            entrypoint_manifest.write_text(json.dumps({
                "name": name,
                "version": version,
                "main": "lib/index.js",
            }) + "\n")
            self.cordis_selected_entrypoints[name] = (
                entrypoint_root, entrypoint_manifest, entrypoint_file
            )
        (self.profile_modules / ".pnpm/lock.yaml").write_text(
            "lockfileVersion: '9.0'\n\npackages:\n\n"
            "  '@deepseek-ai/cordis@4.0.4':\n"
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n"
            "    hasBin: true\n"
            "  '@deepseek-ai/cordis-plugin-loader@1.0.5':\n"
            "    resolution: {integrity: sha512-fixture-loader-integrity}\n"
            "  '@deepseek-ai/cordis-plugin-include@1.0.9':\n"
            "    resolution: {integrity: sha512-fixture-include-integrity}\n"
        )
        self.write_shim("science-workbench", "../../bin/science.mjs")
        self.write_shim("science-mcp", "../../mcp/server.mjs")
        self.write_shim("cordis", os.path.relpath(cordis, self.installed / "node_modules/.bin"))
        files = {}
        for relative in ("package.json", "bin/science.mjs", "mcp/server.mjs"):
            files[relative] = hashlib.sha256((self.installed / relative).read_bytes()).hexdigest()
        selected_lock_integrities = {
            "@deepseek-ai/cordis-plugin-loader": "sha512-fixture-loader-integrity",
            "@deepseek-ai/cordis-plugin-include": "sha512-fixture-include-integrity",
        }
        selected_entrypoints = {}
        for name, (entrypoint_root, entrypoint_manifest, entrypoint_file) in self.cordis_selected_entrypoints.items():
            entrypoint_package = json.loads(entrypoint_manifest.read_text())
            selected_entrypoints[name] = {
                "version": entrypoint_package["version"],
                "lockIntegrity": selected_lock_integrities[name],
                "main": "lib/index.js",
                "files": {
                    "package.json": hashlib.sha256(entrypoint_manifest.read_bytes()).hexdigest(),
                    "lib/index.js": hashlib.sha256(entrypoint_file.read_bytes()).hexdigest(),
                },
            }
        self.manifest = self.base / "manifest.json"
        self.manifest.write_text(json.dumps({
            "name": "dsh-science-workbench",
            "version": "0.9.3",
            "archive": "dist/dsh-science-workbench-0.9.3.tgz",
            "sha256": "0" * 64,
            "bytes": sum((self.installed / relative).stat().st_size for relative in files),
            "fileCount": len(files),
            "files": files,
            "installerPeers": {
                "@deepseek-ai/cordis": {
                    "version": "4.0.4",
                    "lockIntegrity": "sha512-fixture-cordis-integrity",
                    "bin": {"cordis": "bin.js"},
                    "files": {
                        "package.json": hashlib.sha256(self.cordis_manifest.read_bytes()).hexdigest(),
                        "bin.js": hashlib.sha256(cordis.read_bytes()).hexdigest(),
                        "lib/index.js": hashlib.sha256(self.cordis_lib.read_bytes()).hexdigest(),
                    },
                    "selectedDirectEntrypoints": selected_entrypoints,
                },
            },
            "checks": ["selected direct entrypoint integrity"],
            "securityScope": EXPECTED_SECURITY_SCOPE,
        }))

    def tearDown(self):
        self.temporary.cleanup()

    def write_shim(self, name, target):
        target_path = (self.installed / "node_modules/.bin" / target).resolve()
        if name == "cordis":
            node_paths = [
                target_path.parent / "node_modules",
                target_path.parent.parent / "node_modules",
                target_path.parent.parent.parent,
                self.profile_modules / ".pnpm/node_modules",
            ]
        else:
            node_paths = [
                target_path.parent / "node_modules",
                self.installed / "node_modules",
                self.installed.parent,
                self.profile_modules / ".pnpm/node_modules",
            ]
        node_path = ":".join(str(path) for path in node_paths)
        text = "\n".join([
            "#!/bin/sh",
            'basedir=$(dirname "$(echo "$0" | sed -e \'s,\\\\,/,g\')")',
            "",
            "case `uname` in",
            "    *CYGWIN*|*MINGW*|*MSYS*)",
            "        if command -v cygpath > /dev/null 2>&1; then",
            '            basedir=`cygpath -w "$basedir"`',
            "        fi",
            "    ;;",
            "esac",
            "",
            'if [ -z "$NODE_PATH" ]; then',
            f'  export NODE_PATH="{node_path}"',
            "else",
            f'  export NODE_PATH="{node_path}:$NODE_PATH"',
            "fi",
            'if [ -x "$basedir/node" ]; then',
            f'  exec "$basedir/node"  "$basedir/{target}" "$@"',
            "else",
            f'  exec node  "$basedir/{target}" "$@"',
            "fi",
            "",
        ])
        path = self.installed / "node_modules/.bin" / name
        path.write_text(text)
        path.chmod(0o755)

    def invoke_verifier(self, output, installed_root=None):
        installed_root = installed_root or self.installed
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(installed_root),
            "--output", str(output),
        ], capture_output=True, text=True)
        return completed, json.loads(completed.stdout)

    def run_verifier(self, installed_root=None):
        output = self.base / "result.json"
        completed, report = self.invoke_verifier(output, installed_root)
        early_issues = {
            "INVALID_MANIFEST",
            "INVALID_INSTALL_ROOT",
            "INVALID_INSTALLED_PACKAGE",
        }
        if any(item["issue"] in early_issues for item in report["failures"]):
            self.assertFalse(output.exists())
            self.assertEqual(report["filesCompared"], 0)
        else:
            self.assertEqual(json.loads(output.read_text()), report)
        return completed, report

    def use_derived_security_manifest(self):
        manifest = json.loads(self.manifest.read_text())
        security_scope = manifest.pop("securityScope")
        base_manifest = self.base / "package.json"
        base_manifest.write_text(json.dumps(manifest))
        self.manifest.unlink()
        self.manifest = self.base / "package-security.json"
        self.manifest.write_text(json.dumps({
            "schema": "dsh-science-workbench-security-manifest-v2",
            "baseManifest": base_manifest.name,
            "baseManifestSha256": hashlib.sha256(base_manifest.read_bytes()).hexdigest(),
            "installerPeers": manifest["installerPeers"],
            "checks": ["selected direct entrypoint integrity"],
            "securityScope": security_scope,
        }))
        return base_manifest

    def test_exact_pnpm_shims_and_manifest_files_pass(self):
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(report["status"], "PASS")

    def test_report_records_static_tree_assumption_and_post_hash_recheck(self):
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("scope", report)
        self.assertEqual(
            report["scope"],
            {
                "assumption": (
                    "release manifests, installation and pnpm trees, and the output directory "
                    "and path remain static during verification"
                ),
                "postHashRecheck": ["device", "inode", "size", "mtimeNs"],
                **EXPECTED_SECURITY_SCOPE,
            },
        )

    def test_v1_security_manifest_is_rejected_as_superseded(self):
        self.use_derived_security_manifest()
        v1 = json.loads(self.manifest.read_text())
        v1["schema"] = "dsh-science-workbench-security-manifest-v1"
        del v1["securityScope"]
        self.manifest.write_text(json.dumps(v1))
        output = self.base / "result.json"
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertFalse(output.exists())
        report = json.loads(completed.stdout)
        self.assertTrue(any(
            item["issue"] == "INVALID_MANIFEST"
            and item["detail"] == "derived security manifest v1 is superseded; use v2"
            for item in report["failures"]
        ))

    def test_manifest_parent_traversal_is_rejected_without_touching_victim(self):
        victim = (self.installed / "../../victim").resolve()
        victim.write_text("do not touch\n")
        original = victim.read_bytes()
        manifest = json.loads(self.manifest.read_text())
        manifest["files"] = {
            "../../victim": hashlib.sha256(original).hexdigest(),
        }
        manifest["fileCount"] = 1
        self.manifest.write_text(json.dumps(manifest))
        output = self.base / "result.json"

        completed, report = self.invoke_verifier(output)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertFalse(output.exists())
        self.assertEqual(victim.read_bytes(), original)
        self.assertTrue(any(
            item["issue"] == "INVALID_MANIFEST"
            and item["detail"] == "manifest file path is not canonical relative POSIX: ../../victim"
            for item in report["failures"]
        ))

    def test_manifest_files_schema_is_validated_before_scanning(self):
        original = json.loads(self.manifest.read_text())
        invalid_files = [
            [],
            {"": "0" * 64},
            {".": "0" * 64},
            {"/absolute": "0" * 64},
            {"a\\b": "0" * 64},
            {"a//b": "0" * 64},
            {"a/./b": "0" * 64},
            {"a/../b": "0" * 64},
            {"bad\x00name": "0" * 64},
            {"\ud800": "0" * 64},
            {"valid": "A" * 64},
            {"valid": "0" * 63},
        ]
        for index, files in enumerate(invalid_files):
            with self.subTest(files=files):
                manifest = dict(original)
                manifest["files"] = files
                manifest["fileCount"] = len(files)
                self.manifest.write_text(json.dumps(manifest))
                output = self.base / f"result-{index}.json"
                completed = subprocess.run([
                    "python3", str(SCRIPT),
                    "--manifest", str(self.manifest),
                    "--installed-root", str(self.installed),
                    "--output", str(output),
                ], capture_output=True, text=True)
                self.assertEqual(completed.returncode, 1)
                self.assertEqual(completed.stderr, "")
                self.assertFalse(output.exists())
                report = json.loads(completed.stdout)
                self.assertTrue(any(
                    item["issue"] == "INVALID_MANIFEST"
                    for item in report["failures"]
                ))

    def test_missing_installed_root_is_structured_and_has_no_output(self):
        output = self.base / "result.json"
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.base / "missing-root"),
            "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertFalse(output.exists())
        report = json.loads(completed.stdout)
        self.assertEqual(report["failures"][0]["issue"], "INVALID_INSTALL_ROOT")

    def test_empty_manifest_is_structured_and_has_no_output(self):
        self.manifest.write_text("{}")
        output = self.base / "result.json"
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertFalse(output.exists())
        report = json.loads(completed.stdout)
        self.assertEqual(report["failures"][0]["issue"], "INVALID_MANIFEST")

    def test_invalid_installed_package_is_structured_and_has_no_output(self):
        (self.installed / "package.json").write_text("{broken")
        output = self.base / "result.json"
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertFalse(output.exists())
        report = json.loads(completed.stdout)
        self.assertEqual(report["failures"][0]["issue"], "INVALID_INSTALLED_PACKAGE")

    def test_publish_immutable_uses_no_overwrite_and_rejects_symlink(self):
        namespace = runpy.run_path(str(PACKAGE_SCRIPT), run_name="package_helper_test")
        publish_immutable = namespace["publish_immutable"]
        packaging_error = namespace["PackagingError"]
        target = self.base / "immutable.json"
        publish_immutable(target, b"first\n")
        publish_immutable(target, b"first\n")
        self.assertEqual(target.read_bytes(), b"first\n")
        with self.assertRaisesRegex(packaging_error, "different bytes"):
            publish_immutable(target, b"second\n")

        victim = self.base / "victim.json"
        victim.write_bytes(b"victim\n")
        link = self.base / "immutable-link.json"
        link.symlink_to(victim)
        with self.assertRaisesRegex(packaging_error, "regular file"):
            publish_immutable(link, b"replacement\n")
        self.assertEqual(victim.read_bytes(), b"victim\n")

    def test_package_identity_rejects_parent_traversal_before_target_construction(self):
        namespace = runpy.run_path(str(PACKAGE_SCRIPT), run_name="package_helper_test")
        validate_identity = namespace["validate_package_identity"]
        packaging_error = namespace["PackagingError"]
        self.assertEqual(
            validate_identity("dsh-science-workbench", "0.9.3"),
            ("dsh-science-workbench", "0.9.3"),
        )
        for version in ("1.0.0-0", "1.0.0-alpha.0", "1.0.0+build.01"):
            with self.subTest(valid_version=version):
                self.assertEqual(
                    validate_identity("dsh-science-workbench", version),
                    ("dsh-science-workbench", version),
                )
        for name, version in (
            ("../escaped", "0.9.3"),
            ("dsh-science-workbench", "../escaped"),
            ("dsh-science-workbench", "1.0.0-01"),
            ("dsh-science-workbench", "1.0.0-alpha.01"),
            ("bad\\name", "0.9.3"),
            ("bad\x00name", "0.9.3"),
        ):
            with self.subTest(name=name, version=version):
                with self.assertRaisesRegex(packaging_error, "package (name|version)"):
                    validate_identity(name, version)

    def invoke_package_output_plan(self, repository_root):
        program = """
import pathlib
import runpy
import sys

namespace = runpy.run_path(%r, run_name='package_helper_test')
root = pathlib.Path(sys.argv[1])

def attempted_publish():
    archive_target, audit_directory = namespace['plan_output_targets'](
        root, 'dsh-science-workbench', '0.9.3'
    )
    archive_target.parent.mkdir(parents=True, exist_ok=True)
    archive_target.write_bytes(b'archive residue')
    audit_directory.mkdir(parents=True, exist_ok=True)
    (audit_directory / 'package-security-v2.json').write_bytes(b'manifest residue')

raise SystemExit(namespace['package_cli'](attempted_publish))
""" % str(PACKAGE_SCRIPT)
        return subprocess.run(
            ["python3", "-c", program, str(repository_root)],
            capture_output=True,
            text=True,
        )

    def test_package_rejects_symlinked_dist_root_before_external_write(self):
        repository_root = self.base / "repository"
        external = self.base / "external-dist"
        repository_root.mkdir()
        external.mkdir()
        (repository_root / "dist").symlink_to(external, target_is_directory=True)
        (repository_root / "audit/workbench-history").mkdir(parents=True)

        completed = self.invoke_package_output_plan(repository_root)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "status": "FAIL",
                "issue": "INVALID_OUTPUT_ROOT",
                "detail": f"output directory is a symlink: {repository_root / 'dist'}",
            },
        )
        self.assertEqual(list(external.iterdir()), [])
        self.assertFalse((external / "dsh-science-workbench-0.9.3.tgz").exists())
        self.assertFalse(
            (repository_root / "audit/workbench-history/0.9.3").exists()
        )

    def test_package_rejects_symlinked_audit_root_before_external_write(self):
        repository_root = self.base / "repository"
        external = self.base / "external-audit"
        (repository_root / "dist").mkdir(parents=True)
        (repository_root / "audit").mkdir()
        external.mkdir()
        (repository_root / "audit/workbench-history").symlink_to(
            external, target_is_directory=True
        )

        completed = self.invoke_package_output_plan(repository_root)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "status": "FAIL",
                "issue": "INVALID_OUTPUT_ROOT",
                "detail": (
                    "output directory is a symlink: "
                    f"{repository_root / 'audit/workbench-history'}"
                ),
            },
        )
        self.assertEqual(list(external.iterdir()), [])
        self.assertEqual(list((repository_root / "dist").iterdir()), [])

    def test_package_output_plan_accepts_real_roots_and_missing_version_directory(self):
        namespace = runpy.run_path(str(PACKAGE_SCRIPT), run_name="package_helper_test")
        repository_root = self.base / "repository"
        (repository_root / "dist").mkdir(parents=True)
        history_root = repository_root / "audit/workbench-history"
        history_root.mkdir(parents=True)

        archive_target, audit_directory = namespace["plan_output_targets"](
            repository_root, "dsh-science-workbench", "1.2.3"
        )

        self.assertEqual(
            archive_target,
            repository_root / "dist/dsh-science-workbench-1.2.3.tgz",
        )
        self.assertEqual(audit_directory, history_root / "1.2.3")
        self.assertFalse(audit_directory.exists())

    def test_package_safety_checks_survive_python_optimized_mode(self):
        syntax = ast.parse(PACKAGE_SCRIPT.read_text())
        self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(syntax)))
        program = """
import pathlib, runpy, tempfile
namespace = runpy.run_path(%r, run_name='package_helper_test')
error = namespace['PackagingError']
publish = namespace['publish_immutable']
validate = namespace['validate_package_identity']
negative_checks = [
    (namespace['validate_peer_pins'], ({'peerDependencies': {}}, namespace['INSTALLER_PEERS'])),
    (namespace['validate_vendor_publication_set'], ({'unexpected'}, {'expected'})),
    (namespace['validate_tar_members'], ([], 1)),
]
with tempfile.TemporaryDirectory() as directory:
    target = pathlib.Path(directory) / 'immutable.json'
    publish(target, b'first\\n')
    try:
        publish(target, b'second\\n')
    except error:
        pass
    else:
        raise SystemExit('different existing bytes were accepted under -O')
    if target.read_bytes() != b'first\\n':
        raise SystemExit('immutable target changed under -O')
try:
    validate('../escaped', '0.9.3')
except error:
    pass
else:
    raise SystemExit('unsafe package name was accepted under -O')
for check, arguments in negative_checks:
    try:
        check(*arguments)
    except error:
        pass
    else:
        raise SystemExit('package safety check was accepted under -O: ' + check.__name__)
""" % str(PACKAGE_SCRIPT)
        completed = subprocess.run(
            ["python3", "-O", "-c", program], capture_output=True, text=True
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_derived_security_manifest_uses_hash_bound_base_manifest(self):
        self.use_derived_security_manifest()
        output = self.base / "result.json"
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads(output.read_text())
        self.assertEqual(report["status"], "PASS")

    def test_derived_v2_allows_legacy_base_without_installer_peers(self):
        base_manifest = self.use_derived_security_manifest()
        base = json.loads(base_manifest.read_text())
        del base["installerPeers"]
        base_manifest.write_text(json.dumps(base))
        derived = json.loads(self.manifest.read_text())
        derived["baseManifestSha256"] = hashlib.sha256(
            base_manifest.read_bytes()
        ).hexdigest()
        self.manifest.write_text(json.dumps(derived))
        output = self.base / "result.json"

        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(output),
        ], capture_output=True, text=True)

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(completed.stderr, "")
        report = json.loads(output.read_text())
        self.assertEqual(report["status"], "PASS")

    def test_legacy_base_exception_does_not_relax_final_manifest_schema(self):
        namespace = runpy.run_path(str(SCRIPT), run_name="verifier_helper_test")
        validate_manifest = namespace["validate_release_manifest"]
        release = json.loads(self.manifest.read_text())
        legacy = dict(release)
        del legacy["securityScope"]
        legacy_without_peers = dict(legacy)
        del legacy_without_peers["installerPeers"]

        self.assertEqual(
            validate_manifest(legacy_without_peers, require_scope=False),
            legacy_without_peers,
        )
        with self.assertRaisesRegex(ValueError, "fields do not match"):
            validate_manifest(legacy_without_peers, require_scope=True)
        for extra_field in ("securityScope", "unexpected"):
            with self.subTest(extra_field=extra_field):
                invalid_legacy = dict(legacy_without_peers)
                invalid_legacy[extra_field] = (
                    EXPECTED_SECURITY_SCOPE if extra_field == "securityScope" else True
                )
                with self.assertRaisesRegex(ValueError, "fields do not match"):
                    validate_manifest(invalid_legacy, require_scope=False)

    def test_derived_security_manifest_rejects_modified_base_structurally(self):
        base_manifest = self.use_derived_security_manifest()
        base_manifest.write_text(base_manifest.read_text() + "\n")
        output = self.base / "result.json"
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(completed.stdout, completed.stderr)
        self.assertFalse(output.exists())
        report = json.loads(completed.stdout)
        self.assertTrue(any(
            item["issue"] == "INVALID_MANIFEST"
            and item["detail"] == (
                "base release manifest hash differs from the security manifest"
            )
            for item in report["failures"]
        ))

    def test_symlinked_pnpm_package_root_uses_real_tree_for_shim_validation(self):
        installed_link = self.profile_modules / "dsh-science-workbench"
        installed_link.symlink_to(self.installed.relative_to(self.profile_modules))
        completed, report = self.run_verifier(installed_link)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(report["status"], "PASS")

    def test_symlinked_package_root_outside_profile_pnpm_tree_fails_closed(self):
        external_modules = self.base / "external/node_modules"
        shutil.copytree(self.profile_modules, external_modules)
        external_installed = (
            external_modules / ".pnpm/workbench/node_modules/dsh-science-workbench"
        )
        for name in ("cordis", "science-mcp", "science-workbench"):
            shim = external_installed / "node_modules/.bin" / name
            shim.write_text(shim.read_text().replace(
                str(self.profile_modules),
                str(external_modules),
            ))

        installed_link = self.profile_modules / "dsh-science-workbench"
        installed_link.symlink_to(external_installed)
        completed, report = self.run_verifier(installed_link)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALL_ROOT"
            and item["detail"] == (
                "canonical package root escapes the calling profile .pnpm directory"
            )
            for item in report["failures"]
        ))

    def test_invalid_cross_profile_root_cannot_overwrite_calling_profile_lock(self):
        profile_b_modules = self.base / "profile-b/node_modules"
        shutil.copytree(self.profile_modules, profile_b_modules)
        profile_b_installed = (
            profile_b_modules / ".pnpm/workbench/node_modules/dsh-science-workbench"
        )
        for name in ("cordis", "science-mcp", "science-workbench"):
            shim = profile_b_installed / "node_modules/.bin" / name
            shim.write_text(shim.read_text().replace(
                str(self.profile_modules),
                str(profile_b_modules),
            ))

        installed_link = self.profile_modules / "dsh-science-workbench"
        installed_link.symlink_to(profile_b_installed)
        calling_lock = self.profile_modules / ".pnpm/lock.yaml"
        original_lock = calling_lock.read_bytes()
        completed, report = self.invoke_verifier(calling_lock, installed_link)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(calling_lock.read_bytes(), original_lock)
        self.assertEqual(report["filesCompared"], 0)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALL_ROOT"
            and item["detail"] == (
                "canonical package root escapes the calling profile .pnpm directory"
            )
            for item in report["failures"]
        ))

    def test_symlinked_profile_node_modules_fails_closed(self):
        external_modules = self.base / "external/node_modules"
        external_modules.parent.mkdir()
        self.profile_modules.rename(external_modules)
        self.profile_modules.symlink_to(external_modules)
        external_installed = (
            external_modules / ".pnpm/workbench/node_modules/dsh-science-workbench"
        )
        for name in ("cordis", "science-mcp", "science-workbench"):
            shim = external_installed / "node_modules/.bin" / name
            shim.write_text(shim.read_text().replace(
                str(self.profile_modules),
                str(external_modules),
            ))

        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALL_ROOT"
            and item["detail"] == "calling profile node_modules or ancestor is a symlink"
            for item in report["failures"]
        ))

    def test_symlinked_profile_ancestor_fails_closed(self):
        profile = self.profile_modules.parent
        external_profile = self.base / "external/profile"
        external_profile.parent.mkdir()
        profile.rename(external_profile)
        profile.symlink_to(external_profile)
        external_installed = (
            external_profile
            / "node_modules/.pnpm/workbench/node_modules/dsh-science-workbench"
        )
        for name in ("cordis", "science-mcp", "science-workbench"):
            shim = external_installed / "node_modules/.bin" / name
            shim.write_text(shim.read_text().replace(
                str(self.profile_modules),
                str(external_profile / "node_modules"),
            ))

        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALL_ROOT"
            and item["detail"] == "calling profile node_modules or ancestor is a symlink"
            for item in report["failures"]
        ))

    def test_symlinked_profile_pnpm_directory_fails_closed(self):
        virtual_store = self.profile_modules / ".pnpm"
        external_store = self.base / "external/.pnpm"
        external_store.parent.mkdir()
        virtual_store.rename(external_store)
        virtual_store.symlink_to(external_store)

        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALL_ROOT"
            and item["detail"] == "calling profile .pnpm directory is a symlink"
            for item in report["failures"]
        ), report)

    def test_output_inside_installed_root_fails_before_scanning_or_writing(self):
        output = self.installed / "bin/science.mjs"
        original = output.read_bytes()
        completed, report = self.invoke_verifier(output)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(output.read_bytes(), original)
        self.assertEqual(report["filesCompared"], 0)
        self.assertTrue(any(
            item["issue"] == "INVALID_OUTPUT_PATH"
            and item["detail"] == "output overlaps installed root"
            for item in report["failures"]
        ))

    def test_output_equal_to_manifest_fails_before_scanning_or_writing(self):
        original = self.manifest.read_bytes()
        completed, report = self.invoke_verifier(self.manifest)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(self.manifest.read_bytes(), original)
        self.assertEqual(report["filesCompared"], 0)
        self.assertTrue(any(
            item["issue"] == "INVALID_OUTPUT_PATH"
            and item["detail"] == "output overlaps release manifest"
            for item in report["failures"]
        ))

    def test_output_equal_to_derived_base_manifest_fails_without_writing(self):
        base_manifest = self.use_derived_security_manifest()
        original = base_manifest.read_bytes()
        completed, report = self.invoke_verifier(base_manifest)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(base_manifest.read_bytes(), original)
        self.assertEqual(report["filesCompared"], 0)
        self.assertTrue(any(
            item["issue"] == "INVALID_OUTPUT_PATH"
            and item["detail"] == "output overlaps base release manifest"
            for item in report["failures"]
        ))

    def test_output_equal_to_peer_lock_fails_before_scanning_or_writing(self):
        output = self.profile_modules / ".pnpm/lock.yaml"
        original = output.read_bytes()
        completed, report = self.invoke_verifier(output)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(output.read_bytes(), original)
        self.assertEqual(report["filesCompared"], 0)
        self.assertTrue(any(
            item["issue"] == "INVALID_OUTPUT_PATH"
            and item["detail"] == "output overlaps pnpm module root"
            for item in report["failures"]
        ))

    def test_output_symlink_fails_without_following_it(self):
        target = self.base / "report-target.json"
        target.write_text("do not overwrite\n")
        output = self.base / "result-link.json"
        output.symlink_to(target)
        completed, report = self.invoke_verifier(output)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(target.read_text(), "do not overwrite\n")
        self.assertEqual(report["filesCompared"], 0)
        self.assertTrue(any(
            item["issue"] == "INVALID_OUTPUT_PATH"
            and item["detail"] == "output path is a symlink"
            for item in report["failures"]
        ))

    def test_output_directory_fails_structurally_before_scanning(self):
        output = self.base / "report-directory"
        output.mkdir()
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertTrue(output.is_dir())
        report = json.loads(completed.stdout)
        self.assertEqual(report["filesCompared"], 0)
        self.assertEqual(report["failures"][0]["issue"], "INVALID_OUTPUT_PATH")
        self.assertEqual(report["failures"][0]["detail"], "output path is not a regular file")

    def test_output_parent_file_fails_structurally_before_scanning(self):
        parent = self.base / "report-parent"
        parent.write_text("unchanged\n")
        completed = subprocess.run([
            "python3", str(SCRIPT),
            "--manifest", str(self.manifest),
            "--installed-root", str(self.installed),
            "--output", str(parent / "result.json"),
        ], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertEqual(parent.read_text(), "unchanged\n")
        report = json.loads(completed.stdout)
        self.assertEqual(report["filesCompared"], 0)
        self.assertEqual(report["failures"][0]["issue"], "INVALID_OUTPUT_PATH")
        self.assertEqual(report["failures"][0]["detail"], "output parent is not a directory")

    def test_unwritable_output_parent_fails_structurally_before_scanning(self):
        parent = self.base / "unwritable"
        parent.mkdir()
        parent.chmod(0o500)
        try:
            output = parent / "result.json"
            completed = subprocess.run([
                "python3", str(SCRIPT),
                "--manifest", str(self.manifest),
                "--installed-root", str(self.installed),
                "--output", str(output),
            ], capture_output=True, text=True)
            self.assertEqual(completed.returncode, 1)
            self.assertEqual(completed.stderr, "")
            self.assertFalse(output.exists())
            report = json.loads(completed.stdout)
            self.assertEqual(report["filesCompared"], 0)
            self.assertEqual(report["failures"][0]["issue"], "INVALID_OUTPUT_PATH")
            self.assertEqual(report["failures"][0]["detail"], "output parent is not writable")
        finally:
            parent.chmod(0o700)

    def test_unexpected_bin_payload_fails_closed(self):
        payload = self.installed / "node_modules/.bin/unexpected-payload"
        payload.write_text("#!/bin/sh\necho unexpected\n")
        payload.chmod(0o755)
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertIn("node_modules/.bin/unexpected-payload", report["extraFiles"])

    def test_expected_file_replaced_by_external_symlink_fails_closed(self):
        expected = self.installed / "bin/science.mjs"
        external = self.base / "external-science.mjs"
        external.write_bytes(expected.read_bytes())
        expected.unlink()
        expected.symlink_to(external)
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "EXPECTED_FILE_SYMLINK" for item in report["failures"]))

    def test_modified_expected_shim_fails_closed(self):
        shim = self.installed / "node_modules/.bin/science-mcp"
        shim.write_text(shim.read_text() + "echo injected\n")
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_carriage_return_in_shim_fails_closed(self):
        shim = self.installed / "node_modules/.bin/science-mcp"
        shim.write_bytes(shim.read_bytes().replace(b"\n", b"\r\n"))
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == "shim contains carriage returns"
            for item in report["failures"]
        ))

    def test_shell_expansion_in_shim_node_path_fails_closed(self):
        shim = self.installed / "node_modules/.bin/science-mcp"
        shim.write_text(shim.read_text().replace(
            "/.pnpm/node_modules",
            "/.pnpm/node_modules/$(echo injected)",
        ))
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == "shim NODE_PATH contains shell expansion or control characters"
            for item in report["failures"]
        ))

    def test_shell_expansion_in_fixed_shim_exec_target_fails_closed(self):
        (self.installed / "mcp/$(printf injected)").mkdir()
        self.write_shim(
            "science-mcp",
            "../../mcp/$(printf injected)/../server.mjs",
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == "shim exec target differs from the published package bin"
            for item in report["failures"]
        ))

    def test_shell_expansion_in_cordis_shim_exec_target_fails_closed(self):
        (self.cordis_root / "$(printf injected)").mkdir()
        target = os.path.relpath(
            self.cordis_root / "bin.js",
            self.installed / "node_modules/.bin",
        )
        target = target.replace("/bin.js", "/$(printf injected)/../bin.js")
        self.write_shim("cordis", target)
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == "cordis shim exec target contains shell expansion or unsafe characters"
            for item in report["failures"]
        ))

    def test_absolute_cordis_exec_target_fails_closed(self):
        self.write_shim("cordis", str(self.cordis_root / "bin.js"))
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == "cordis shim exec target must be relative"
            for item in report["failures"]
        ))

    def test_wrong_version_cordis_target_fails_closed(self):
        package = json.loads(self.cordis_manifest.read_text())
        package["version"] = "999.0.0"
        self.cordis_manifest.write_text(json.dumps(package) + "\n")
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_modified_cordis_binary_fails_closed(self):
        (self.cordis_root / "bin.js").write_text("console.log('tampered')\n")
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_modified_cordis_library_entry_fails_closed(self):
        self.cordis_lib.write_text("console.log('tampered cordis library')\n")
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == (
                "Cordis selected direct entrypoint file hash differs: lib/index.js"
            )
            for item in report["failures"]
        ))

    def test_modified_cordis_plugin_loader_selected_entrypoint_fails_closed(self):
        self.cordis_selected_entrypoints["@deepseek-ai/cordis-plugin-loader"][2].write_text(
            "console.log('tampered loader')\n"
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == (
                "Cordis selected direct entrypoint file hash differs: "
                "@deepseek-ai/cordis-plugin-loader: lib/index.js"
            )
            for item in report["failures"]
        ))

    def test_shadowed_cordis_plugin_loader_entry_fails_closed(self):
        source_root, source_manifest, _ = self.cordis_selected_entrypoints[
            "@deepseek-ai/cordis-plugin-loader"
        ]
        shadow_root = (
            self.cordis_root
            / "node_modules/@deepseek-ai/cordis-plugin-loader"
        )
        (shadow_root / "lib").mkdir(parents=True)
        (shadow_root / "package.json").write_bytes(source_manifest.read_bytes())
        (shadow_root / "lib/index.js").write_text("console.log('shadowed loader')\n")
        self.assertNotEqual(shadow_root.resolve(), source_root.resolve())

        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == (
                "Cordis selected direct entrypoint file hash differs: "
                "@deepseek-ai/cordis-plugin-loader: lib/index.js"
            )
            for item in report["failures"]
        ))

    def test_modified_cordis_plugin_include_selected_entrypoint_fails_closed(self):
        self.cordis_selected_entrypoints["@deepseek-ai/cordis-plugin-include"][2].write_text(
            "console.log('tampered include')\n"
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_INSTALLER_SHIM"
            and item["detail"] == (
                "Cordis selected direct entrypoint file hash differs: "
                "@deepseek-ai/cordis-plugin-include: lib/index.js"
            )
            for item in report["failures"]
        ))

    def test_missing_cordis_selected_entrypoint_metadata_fails_closed(self):
        manifest = json.loads(self.manifest.read_text())
        del manifest["installerPeers"]["@deepseek-ai/cordis"]["selectedDirectEntrypoints"]
        self.manifest.write_text(json.dumps(manifest))
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(
            item["issue"] == "INVALID_MANIFEST"
            and item["detail"] == "manifest Cordis selected direct entrypoint metadata is invalid"
            for item in report["failures"]
        ))

    def test_wrong_cordis_lock_integrity_fails_closed(self):
        lock = self.profile_modules / ".pnpm/lock.yaml"
        lock.write_text(lock.read_text().replace(
            "sha512-fixture-cordis-integrity",
            "sha512-wrong-integrity",
        ))
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_cordis_lock_integrity_decoy_outside_packages_fails_closed(self):
        lock = self.profile_modules / ".pnpm/lock.yaml"
        lock.write_text(
            "lockfileVersion: '9.0'\n\npackages:\n\n"
            '  "@deepseek-ai/cordis@4.0.4":\n'
            "    resolution: {integrity: sha512-wrong-integrity}\n\n"
            "decoy:\n"
            "  '@deepseek-ai/cordis@4.0.4':\n"
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n"
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_duplicate_semantic_cordis_lock_keys_fail_closed(self):
        lock = self.profile_modules / ".pnpm/lock.yaml"
        lock.write_text(
            "lockfileVersion: '9.0'\n\npackages:\n\n"
            "  '@deepseek-ai/cordis@4.0.4':\n"
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n"
            '  "@deepseek-ai/cordis@4.0.4":\n'
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n"
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_commented_duplicate_cordis_lock_key_fails_closed(self):
        lock = self.profile_modules / ".pnpm/lock.yaml"
        lock.write_text(
            "lockfileVersion: '9.0'\n\npackages:\n\n"
            "  '@deepseek-ai/cordis@4.0.4':\n"
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n"
            '  "@deepseek-ai/cordis@4.0.4": # duplicate\n'
            "    resolution: {integrity: sha512-wrong-integrity}\n"
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_duplicate_cordis_resolution_keys_fail_closed(self):
        lock = self.profile_modules / ".pnpm/lock.yaml"
        lock.write_text(
            "lockfileVersion: '9.0'\n\npackages:\n\n"
            "  '@deepseek-ai/cordis@4.0.4':\n"
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n"
            "    resolution: {integrity: sha512-wrong-integrity}\n"
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_commented_duplicate_top_level_packages_key_fails_closed(self):
        lock = self.profile_modules / ".pnpm/lock.yaml"
        lock.write_text(
            "lockfileVersion: '9.0'\n\npackages:\n\n"
            "  '@deepseek-ai/cordis@4.0.4':\n"
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n\n"
            "packages: # duplicate\n"
            '  "@deepseek-ai/cordis@4.0.4":\n'
            "    resolution: {integrity: sha512-wrong-integrity}\n"
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))

    def test_escaped_duplicate_cordis_resolution_key_fails_closed(self):
        lock = self.profile_modules / ".pnpm/lock.yaml"
        lock.write_text(
            "lockfileVersion: '9.0'\n\npackages:\n\n"
            "  '@deepseek-ai/cordis@4.0.4':\n"
            "    resolution: {integrity: sha512-fixture-cordis-integrity}\n"
            '    "resolut\\u0069on": {integrity: sha512-wrong-integrity}\n'
        )
        completed, report = self.run_verifier()
        self.assertEqual(completed.returncode, 1)
        self.assertTrue(any(item["issue"] == "INVALID_INSTALLER_SHIM" for item in report["failures"]))


if __name__ == "__main__":
    unittest.main()
