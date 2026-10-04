#!/usr/bin/env python3
"""Verify an installed Science Workbench tree against a release manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile

try:
    import yaml
except ModuleNotFoundError:
    yaml = None


EXPECTED_SHIMS = {
    "cordis": None,
    "science-mcp": "../../mcp/server.mjs",
    "science-workbench": "../../bin/science.mjs",
}
SECURITY_SCOPE = {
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
REPORT_SCOPE = {
    "assumption": (
        "release manifests, installation and pnpm trees, and the output directory "
        "and path remain static during verification"
    ),
    "postHashRecheck": ["device", "inode", "size", "mtimeNs"],
    **SECURITY_SCOPE,
}
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


def file_identity(stat_result: os.stat_result) -> tuple[int, int, int, int]:
    return (
        stat_result.st_dev,
        stat_result.st_ino,
        stat_result.st_size,
        stat_result.st_mtime_ns,
    )


def sha256(path: Path) -> tuple[str, bool]:
    digest = hashlib.sha256()
    try:
        before = os.stat(path, follow_symlinks=False)
        with path.open("rb") as handle:
            opened_before = os.fstat(handle.fileno())
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
            opened_after = os.fstat(handle.fileno())
        after = os.stat(path, follow_symlinks=False)
    except OSError:
        return digest.hexdigest(), False
    identities = {
        file_identity(before),
        file_identity(opened_before),
        file_identity(opened_after),
        file_identity(after),
    }
    return digest.hexdigest(), len(identities) == 1


def profile_node_modules(installed_root: Path) -> Path:
    for parent in installed_root.parents:
        if parent.name == "node_modules" and (parent / ".pnpm").is_dir():
            return parent.resolve()
    raise ValueError("installed root is not inside a pnpm node_modules tree")


def validate_install_root(lexical_root: Path, canonical_root: Path) -> str | None:
    for parent in lexical_root.parents:
        if parent.name != "node_modules":
            continue
        virtual_store = parent / ".pnpm"
        if virtual_store.is_symlink():
            return "calling profile .pnpm directory is a symlink"
        if not virtual_store.is_dir():
            continue
        if any(candidate.is_symlink() for candidate in (parent, *parent.parents)):
            return "calling profile node_modules or ancestor is a symlink"
        try:
            canonical_virtual_store = virtual_store.resolve(strict=True)
        except (FileNotFoundError, RuntimeError, OSError):
            return "calling profile .pnpm directory does not resolve"
        if not canonical_root.is_relative_to(canonical_virtual_store):
            return "canonical package root escapes the calling profile .pnpm directory"
        return None
    return "installed root is not called through a pnpm node_modules tree"


def paths_overlap(first: Path, second: Path) -> bool:
    return first == second or first.is_relative_to(second) or second.is_relative_to(first)


def validate_output_path(
    output: Path,
    manifests: tuple[tuple[Path, str], ...],
    installed_root: Path,
    module_root: Path,
) -> str | None:
    try:
        if output.is_symlink():
            return "output path is a symlink"
        if output.exists() and not output.is_file():
            return "output path is not a regular file"
        if not output.parent.is_dir():
            return "output parent is not a directory"
        parent_mode = output.parent.stat().st_mode
        if not parent_mode & 0o222 or not parent_mode & 0o111:
            return "output parent is not writable"
        canonical_output = output.parent.resolve(strict=True) / output.name
    except (OSError, UnicodeError) as error:
        return f"output path cannot be inspected: {error}"
    protected = (
        *((path.resolve(strict=True), label) for path, label in manifests),
        (installed_root, "installed root"),
        (module_root, "pnpm module root"),
    )
    for path, label in protected:
        if paths_overlap(canonical_output, path):
            return f"output overlaps {label}"
    return None


def validate_relative_posix(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or "\\" in value
        or any(ord(character) < 32 or ord(character) == 127 for character in value)
        or any(0xD800 <= ord(character) <= 0xDFFF for character in value)
    ):
        raise ValueError(f"{label} is not canonical relative POSIX: {value}")
    try:
        os.fsencode(value)
    except UnicodeError as error:
        raise ValueError(f"{label} cannot be represented by the filesystem: {value}") from error
    parsed = PurePosixPath(value)
    if (
        parsed.is_absolute()
        or value == "."
        or any(part in {".", ".."} for part in parsed.parts)
        or str(parsed) != value
    ):
        raise ValueError(f"{label} is not canonical relative POSIX: {value}")
    return value


def validate_file_hashes(files: object) -> dict[str, str]:
    if not isinstance(files, dict):
        raise ValueError("manifest files must be an object")
    for relative, expected_hash in files.items():
        validate_relative_posix(relative, "manifest file path")
        if not isinstance(expected_hash, str) or not SHA256_PATTERN.fullmatch(expected_hash):
            raise ValueError(f"manifest file hash is not lowercase SHA-256: {relative}")
    return files


def validate_installer_peers(peers: object) -> dict[str, object]:
    if not isinstance(peers, dict) or set(peers) != {"@deepseek-ai/cordis"}:
        raise ValueError("manifest installerPeers must contain only the Cordis peer")
    cordis = peers["@deepseek-ai/cordis"]
    selected_names = {
        "@deepseek-ai/cordis-plugin-loader",
        "@deepseek-ai/cordis-plugin-include",
    }
    if (
        not isinstance(cordis, dict)
        or set(cordis) != {
            "version", "lockIntegrity", "bin", "files", "selectedDirectEntrypoints"
        }
        or not isinstance(cordis.get("version"), str)
        or not cordis["version"]
        or not isinstance(cordis.get("lockIntegrity"), str)
        or not cordis["lockIntegrity"]
        or cordis.get("bin") != {"cordis": "bin.js"}
        or not isinstance(cordis.get("files"), dict)
        or set(cordis["files"]) != {"package.json", "bin.js", "lib/index.js"}
        or any(
            not isinstance(value, str) or not SHA256_PATTERN.fullmatch(value)
            for value in cordis["files"].values()
        )
        or not isinstance(cordis.get("selectedDirectEntrypoints"), dict)
        or set(cordis["selectedDirectEntrypoints"]) != selected_names
    ):
        raise ValueError("manifest Cordis selected direct entrypoint metadata is invalid")
    for name, metadata in cordis["selectedDirectEntrypoints"].items():
        if (
            not isinstance(metadata, dict)
            or set(metadata) != {"version", "lockIntegrity", "main", "files"}
            or not isinstance(metadata.get("version"), str)
            or not metadata["version"]
            or not isinstance(metadata.get("lockIntegrity"), str)
            or not metadata["lockIntegrity"]
            or metadata.get("main") != "lib/index.js"
            or not isinstance(metadata.get("files"), dict)
            or set(metadata["files"]) != {"package.json", "lib/index.js"}
            or any(
                not isinstance(value, str) or not SHA256_PATTERN.fullmatch(value)
                for value in metadata["files"].values()
            )
        ):
            raise ValueError(f"manifest selected direct entrypoint metadata is invalid: {name}")
    return peers


def validate_release_manifest(document: object, require_scope: bool) -> dict[str, object]:
    legacy_required = {
        "name", "version", "archive", "sha256", "bytes", "fileCount", "files",
        "checks",
    }
    if require_scope:
        required = legacy_required | {"installerPeers", "securityScope"}
        valid_fields = isinstance(document, dict) and set(document) == required
    else:
        allowed = legacy_required | {"installerPeers"}
        valid_fields = (
            isinstance(document, dict)
            and legacy_required.issubset(document)
            and set(document).issubset(allowed)
        )
    if not valid_fields:
        raise ValueError("release manifest fields do not match the required schema")
    if not isinstance(document.get("name"), str) or not document["name"]:
        raise ValueError("release manifest name is invalid")
    if not isinstance(document.get("version"), str) or not document["version"]:
        raise ValueError("release manifest version is invalid")
    validate_relative_posix(document.get("archive"), "release archive path")
    if not isinstance(document.get("sha256"), str) or not SHA256_PATTERN.fullmatch(document["sha256"]):
        raise ValueError("release archive hash is not lowercase SHA-256")
    if isinstance(document.get("bytes"), bool) or not isinstance(document.get("bytes"), int) or document["bytes"] < 0:
        raise ValueError("release manifest bytes is invalid")
    files = validate_file_hashes(document.get("files"))
    if (
        isinstance(document.get("fileCount"), bool)
        or not isinstance(document.get("fileCount"), int)
        or document["fileCount"] != len(files)
    ):
        raise ValueError("release manifest fileCount does not match files")
    if "installerPeers" in document and not isinstance(document["installerPeers"], dict):
        raise ValueError("release manifest installerPeers is invalid")
    if not isinstance(document.get("checks"), list) or not all(
        isinstance(item, str) and item for item in document["checks"]
    ):
        raise ValueError("release manifest checks is invalid")
    if require_scope:
        if document.get("securityScope") != SECURITY_SCOPE:
            raise ValueError("release manifest securityScope is invalid")
        validate_installer_peers(document["installerPeers"])
    return document


def load_release_manifest(path: Path) -> tuple[dict[str, object], tuple[tuple[Path, str], ...]]:
    document = json.loads(path.read_text())
    if not isinstance(document, dict):
        raise ValueError("release manifest must be an object")
    if "baseManifest" not in document:
        return validate_release_manifest(document, require_scope=True), ((path, "release manifest"),)
    if document.get("schema") == "dsh-science-workbench-security-manifest-v1":
        raise ValueError("derived security manifest v1 is superseded; use v2")
    if set(document) != {
        "schema",
        "baseManifest",
        "baseManifestSha256",
        "installerPeers",
        "checks",
        "securityScope",
    }:
        raise ValueError("derived security manifest has unexpected fields")
    if document.get("schema") != "dsh-science-workbench-security-manifest-v2":
        raise ValueError("derived security manifest schema is unsupported")
    base_name = document.get("baseManifest")
    expected_hash = document.get("baseManifestSha256")
    if (
        not isinstance(base_name, str)
        or Path(base_name).parts != (base_name,)
        or not isinstance(expected_hash, str)
        or not re.fullmatch(r"[0-9a-f]{64}", expected_hash)
        or not isinstance(document.get("checks"), list)
        or not all(isinstance(item, str) for item in document["checks"])
        or document.get("securityScope") != SECURITY_SCOPE
    ):
        raise ValueError("derived security manifest metadata is invalid")
    base_path = path.parent / base_name
    if base_path.is_symlink() or not base_path.is_file():
        raise ValueError("base release manifest is not a regular file")
    actual_hash, stable = sha256(base_path)
    if not stable or actual_hash != expected_hash:
        raise ValueError("base release manifest hash differs from the security manifest")
    base = validate_release_manifest(json.loads(base_path.read_text()), require_scope=False)
    base["installerPeers"] = document["installerPeers"]
    base["checks"] = document["checks"]
    base["securityScope"] = document["securityScope"]
    return validate_release_manifest(base, require_scope=True), (
        (path, "release manifest"),
        (base_path, "base release manifest"),
    )


def write_report_atomic(output: Path, report: dict[str, object]) -> None:
    payload = json.dumps(report, indent=2) + "\n"
    descriptor, temporary_name = tempfile.mkstemp(
        dir=output.parent,
        prefix=f".{output.name}.",
        suffix=".tmp",
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)


def failure_report(
    args: argparse.Namespace,
    issue: str,
    detail: str,
    path: str,
    manifest: dict[str, object] | None = None,
    installed_root: Path | None = None,
) -> dict[str, object]:
    manifest = manifest or {}
    return {
        "status": "FAIL",
        "version": manifest.get("version"),
        "installedRoot": str(installed_root or args.installed_root.absolute()),
        "manifest": str(args.manifest),
        "archive": manifest.get("archive"),
        "archiveSha256": manifest.get("sha256"),
        "filesCompared": 0,
        "scope": REPORT_SCOPE,
        "failures": [{"path": path, "issue": issue, "detail": detail}],
        "extraFiles": [],
        "installerGeneratedFiles": [],
        "installSymlinks": [],
    }


def pnpm_lock_integrity(module_root: Path, package_name: str, version: str) -> str | None:
    lock = module_root / ".pnpm/lock.yaml"
    if lock.is_symlink() or not lock.is_file() or lock.stat().st_size > 16 * 1024 * 1024 or yaml is None:
        return None
    try:
        text = lock.read_text()
    except (OSError, UnicodeDecodeError):
        return None

    class UniqueKeyLoader(yaml.SafeLoader):
        pass

    def construct_unique_mapping(loader, node, deep=False):
        loader.flatten_mapping(node)
        mapping = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            try:
                duplicate = key in mapping
            except TypeError as error:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    "found an unhashable mapping key",
                    key_node.start_mark,
                ) from error
            if duplicate:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            mapping[key] = loader.construct_object(value_node, deep=deep)
        return mapping

    UniqueKeyLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
        construct_unique_mapping,
    )
    try:
        document = yaml.load(text, Loader=UniqueKeyLoader)
    except yaml.YAMLError:
        return None
    if not isinstance(document, dict):
        return None
    packages = document.get("packages")
    if not isinstance(packages, dict):
        return None
    package = packages.get(f"{package_name}@{version}")
    if not isinstance(package, dict):
        return None
    resolution = package.get("resolution")
    if not isinstance(resolution, dict):
        return None
    integrity = resolution.get("integrity")
    return integrity if isinstance(integrity, str) else None


def resolve_node_package(package_root: Path, package_name: str) -> Path | None:
    seen: set[Path] = set()
    for parent in (package_root, *package_root.parents):
        node_modules = parent if parent.name == "node_modules" else parent / "node_modules"
        candidate = node_modules / package_name
        if candidate in seen:
            continue
        seen.add(candidate)
        if not candidate.exists() and not candidate.is_symlink():
            continue
        try:
            return candidate.resolve(strict=True)
        except (FileNotFoundError, RuntimeError, OSError):
            return None
    return None


def validate_pnpm_shim(
    path: Path,
    installed_root: Path,
    name: str,
    installer_peers: dict[str, object],
    installed_package: dict[str, object],
) -> str | None:
    if path.is_symlink() or not path.is_file():
        return "shim is not a regular file"
    if not path.stat().st_mode & 0o111:
        return "shim is not executable"
    try:
        data = path.read_bytes()
    except OSError:
        return "shim is unreadable"
    if b"\r" in data:
        return "shim contains carriage returns"
    try:
        lines = data.decode("utf-8", errors="strict").splitlines()
    except UnicodeDecodeError:
        return "shim is not UTF-8 text"
    fixed = {
        0: "#!/bin/sh",
        1: 'basedir=$(dirname "$(echo "$0" | sed -e \'s,\\\\,/,g\')")',
        2: "",
        3: "case `uname` in",
        4: "    *CYGWIN*|*MINGW*|*MSYS*)",
        5: "        if command -v cygpath > /dev/null 2>&1; then",
        6: '            basedir=`cygpath -w "$basedir"`',
        7: "        fi",
        8: "    ;;",
        9: "esac",
        10: "",
        11: 'if [ -z "$NODE_PATH" ]; then',
        13: "else",
        15: "fi",
        16: 'if [ -x "$basedir/node" ]; then',
        18: "else",
        20: "fi",
    }
    if len(lines) != 21 or any(lines[index] != value for index, value in fixed.items()):
        return "shim does not match the pnpm shell-wrapper structure"

    node_path_prefix = '  export NODE_PATH="'
    if not lines[12].startswith(node_path_prefix) or not lines[12].endswith('"'):
        return "shim NODE_PATH declaration is malformed"
    node_path = lines[12][len(node_path_prefix):-1]
    if lines[14] != f'{node_path_prefix}{node_path}:$NODE_PATH"':
        return "shim NODE_PATH fallback is inconsistent"
    try:
        module_root = profile_node_modules(installed_root)
    except ValueError as error:
        return str(error)
    node_path_entries = node_path.split(":")
    for entry in node_path_entries:
        if not re.fullmatch(r"[A-Za-z0-9_@+.,=/% ~:-]+", entry):
            return "shim NODE_PATH contains shell expansion or control characters"
        candidate = Path(entry)
        if not candidate.is_absolute() or not candidate.resolve().is_relative_to(module_root):
            return "shim NODE_PATH escapes the owned pnpm tree"

    first_prefix = '  exec "$basedir/node"  "$basedir/'
    second_prefix = '  exec node  "$basedir/'
    suffix = '" "$@"'
    if not lines[17].startswith(first_prefix) or not lines[17].endswith(suffix):
        return "shim primary exec line is malformed"
    if not lines[19].startswith(second_prefix) or not lines[19].endswith(suffix):
        return "shim fallback exec line is malformed"
    first_target = lines[17][len(first_prefix):-len(suffix)]
    second_target = lines[19][len(second_prefix):-len(suffix)]
    if first_target != second_target:
        return "shim exec targets disagree"

    expected = EXPECTED_SHIMS[name]
    if expected is not None:
        if first_target != expected:
            return "shim exec target differs from the published package bin"
    else:
        if Path(first_target).is_absolute():
            return "cordis shim exec target must be relative"
        if not re.fullmatch(r"[A-Za-z0-9_@+.,=/%~:-]+", first_target):
            return "cordis shim exec target contains shell expansion or unsafe characters"
    try:
        target = (path.parent / first_target).resolve(strict=True)
    except (FileNotFoundError, RuntimeError, OSError):
        return "shim target does not resolve"

    if expected is not None:
        if target != (installed_root / expected.removeprefix("../../")).resolve():
            return "shim target differs from the published package bin"
        expected_node_path = [
            target.parent / "node_modules",
            installed_root / "node_modules",
            installed_root.parent,
            module_root / ".pnpm/node_modules",
        ]
    else:
        virtual_store = module_root / ".pnpm"
        if (
            not target.is_file()
            or target.is_symlink()
            or not target.is_relative_to(virtual_store)
            or target.name != "bin.js"
            or target.parent.name != "cordis"
            or target.parent.parent.name != "@deepseek-ai"
        ):
            return "cordis shim target is outside the pinned peer package"
        expected_peer = installer_peers.get("@deepseek-ai/cordis")
        if not isinstance(expected_peer, dict):
            return "release manifest lacks pinned cordis installer metadata"
        peer_version = expected_peer.get("version")
        peer_lock_integrity = expected_peer.get("lockIntegrity")
        peer_bin = expected_peer.get("bin")
        peer_files = expected_peer.get("files")
        selected_entrypoints = expected_peer.get("selectedDirectEntrypoints")
        expected_entrypoint_names = {
            "@deepseek-ai/cordis-plugin-loader",
            "@deepseek-ai/cordis-plugin-include",
        }
        if (
            not isinstance(peer_version, str)
            or not isinstance(peer_lock_integrity, str)
            or not isinstance(peer_bin, dict)
            or peer_bin != {"cordis": "bin.js"}
            or not isinstance(peer_files, dict)
            or set(peer_files) != {"package.json", "bin.js", "lib/index.js"}
            or not all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) for value in peer_files.values())
            or not isinstance(selected_entrypoints, dict)
            or set(selected_entrypoints) != expected_entrypoint_names
        ):
            return "release manifest has invalid Cordis selected direct entrypoint metadata"
        for entrypoint_name, entrypoint_metadata in selected_entrypoints.items():
            if not isinstance(entrypoint_metadata, dict):
                return "release manifest has invalid Cordis selected direct entrypoint metadata"
            entrypoint_files = entrypoint_metadata.get("files")
            if (
                not isinstance(entrypoint_metadata.get("version"), str)
                or not isinstance(entrypoint_metadata.get("lockIntegrity"), str)
                or entrypoint_metadata.get("main") != "lib/index.js"
                or not isinstance(entrypoint_files, dict)
                or set(entrypoint_files) != {"package.json", "lib/index.js"}
                or not all(
                    isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
                    for value in entrypoint_files.values()
                )
            ):
                return "release manifest has invalid Cordis selected direct entrypoint metadata"
        if installed_package.get("peerDependencies", {}).get("@deepseek-ai/cordis") != peer_version:
            return "cordis version differs from the published workbench peer pin"

        relative_target = target.relative_to(virtual_store)
        virtual_entry = relative_target.parts[0]
        expected_entry = f"@deepseek-ai+cordis@{peer_version}"
        if virtual_entry != expected_entry and not virtual_entry.startswith(expected_entry + "_"):
            return "cordis target virtual-store key differs from the pinned peer version"
        peer_root = virtual_store / virtual_entry / "node_modules/@deepseek-ai/cordis"
        if target != (peer_root / "bin.js").resolve():
            return "cordis shim target differs from the pinned package bin"
        canonical_relative_target = os.path.relpath(
            (peer_root / "bin.js").resolve(),
            path.parent.resolve(),
        )
        if first_target != canonical_relative_target:
            return "cordis shim exec target is not the canonical relative path"
        for relative, expected_hash in peer_files.items():
            candidate = peer_root / relative
            if candidate.is_symlink() or not candidate.is_file():
                return f"Cordis selected direct entrypoint file is not regular: {relative}"
            actual_hash, stable = sha256(candidate)
            if not stable:
                return f"Cordis selected direct entrypoint file changed during verification: {relative}"
            if actual_hash != expected_hash:
                return f"Cordis selected direct entrypoint file hash differs: {relative}"
        try:
            peer_package = json.loads((peer_root / "package.json").read_text())
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return "cordis package manifest is unreadable"
        if (
            peer_package.get("name") != "@deepseek-ai/cordis"
            or peer_package.get("version") != peer_version
            or peer_package.get("bin") != peer_bin
            or peer_package.get("main") != "lib/index.js"
            or peer_package.get("peerDependencies") != {
                name: f"~{metadata['version']}"
                for name, metadata in selected_entrypoints.items()
            }
        ):
            return "cordis package manifest differs from selected direct entrypoint metadata"
        if pnpm_lock_integrity(module_root, "@deepseek-ai/cordis", peer_version) != peer_lock_integrity:
            return "cordis pnpm lock integrity metadata differs"
        for entrypoint_name, entrypoint_metadata in selected_entrypoints.items():
            entrypoint_root = resolve_node_package(peer_root, entrypoint_name)
            if entrypoint_root is None or not entrypoint_root.is_relative_to(virtual_store):
                return f"Cordis selected direct entrypoint resolves outside the owned pnpm tree: {entrypoint_name}"
            entrypoint_version = entrypoint_metadata["version"]
            if pnpm_lock_integrity(module_root, entrypoint_name, entrypoint_version) != entrypoint_metadata["lockIntegrity"]:
                return f"Cordis selected direct entrypoint lock metadata differs: {entrypoint_name}"
            entrypoint_files = entrypoint_metadata["files"]
            for relative, expected_hash in entrypoint_files.items():
                candidate = entrypoint_root / relative
                if candidate.is_symlink() or not candidate.is_file():
                    return f"Cordis selected direct entrypoint file is not regular: {entrypoint_name}: {relative}"
                actual_hash, stable = sha256(candidate)
                if not stable:
                    return f"Cordis selected direct entrypoint file changed during verification: {entrypoint_name}: {relative}"
                if actual_hash != expected_hash:
                    return f"Cordis selected direct entrypoint file hash differs: {entrypoint_name}: {relative}"
            try:
                entrypoint_package = json.loads((entrypoint_root / "package.json").read_text())
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                return f"Cordis selected direct entrypoint manifest is unreadable: {entrypoint_name}"
            if (
                entrypoint_package.get("name") != entrypoint_name
                or entrypoint_package.get("version") != entrypoint_version
                or entrypoint_package.get("main") != entrypoint_metadata["main"]
            ):
                return f"Cordis selected direct entrypoint manifest differs: {entrypoint_name}"
        expected_node_path = [
            target.parent / "node_modules",
            target.parent.parent / "node_modules",
            target.parent.parent.parent,
            module_root / ".pnpm/node_modules",
        ]
    if node_path_entries != [str(item) for item in expected_node_path]:
        return "shim NODE_PATH differs from the target-derived pnpm search path"
    return None


def run_verifier(args: argparse.Namespace) -> int:
    try:
        manifest, manifest_inputs = load_release_manifest(args.manifest)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as error:
        report = failure_report(
            args, "INVALID_MANIFEST", str(error), str(args.manifest)
        )
        print(json.dumps(report))
        return 1
    lexical_root = args.installed_root.absolute()
    try:
        installed_root = lexical_root.resolve(strict=True)
    except (FileNotFoundError, RuntimeError, OSError) as error:
        report = failure_report(
            args,
            "INVALID_INSTALL_ROOT",
            f"installed root does not resolve: {error}",
            ".",
            manifest,
        )
        print(json.dumps(report))
        return 1
    expected = manifest["files"]
    installer_peers = manifest.get("installerPeers", {})
    failures: list[dict[str, str]] = []
    install_root_issue = validate_install_root(lexical_root, installed_root)
    if install_root_issue:
        report = failure_report(
            args, "INVALID_INSTALL_ROOT", install_root_issue, ".", manifest, installed_root
        )
        print(json.dumps(report))
        return 1
    installed_package_path = installed_root / "package.json"
    try:
        if installed_package_path.is_symlink() or not installed_package_path.is_file():
            raise ValueError("installed package.json is not a regular file")
        if not installed_package_path.resolve(strict=True).is_relative_to(installed_root):
            raise ValueError("installed package.json resolves outside installed root")
        installed_package = json.loads(installed_package_path.read_text())
        if (
            not isinstance(installed_package, dict)
            or not isinstance(installed_package.get("version"), str)
            or not isinstance(installed_package.get("peerDependencies"), dict)
        ):
            raise ValueError("installed package.json schema is invalid")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, RuntimeError, ValueError) as error:
        report = failure_report(
            args,
            "INVALID_INSTALLED_PACKAGE",
            str(error),
            "package.json",
            manifest,
            installed_root,
        )
        print(json.dumps(report))
        return 1
    try:
        module_root = profile_node_modules(installed_root)
    except ValueError:
        module_root = installed_root
    output = args.output.absolute()
    output_issue = validate_output_path(
        output,
        manifest_inputs,
        installed_root,
        module_root,
    )
    if output_issue:
        report = failure_report(
            args,
            "INVALID_OUTPUT_PATH",
            output_issue,
            str(output),
            manifest,
            installed_root,
        )
        print(json.dumps(report))
        return 1
    for relative, expected_hash in expected.items():
        installed = installed_root / relative
        if installed.is_symlink():
            failures.append({"path": relative, "issue": "EXPECTED_FILE_SYMLINK"})
            continue
        try:
            resolved_installed = installed.resolve(strict=False)
        except (RuntimeError, OSError):
            failures.append({"path": relative, "issue": "EXPECTED_FILE_ESCAPE"})
            continue
        if not resolved_installed.is_relative_to(installed_root):
            failures.append({"path": relative, "issue": "EXPECTED_FILE_ESCAPE"})
            continue
        if not installed.is_file():
            failures.append({"path": relative, "issue": "MISSING"})
            continue
        actual_hash, stable = sha256(installed)
        if not stable:
            failures.append({"path": relative, "issue": "FILE_CHANGED_DURING_VERIFICATION"})
            continue
        if actual_hash != expected_hash:
            failures.append({"path": relative, "issue": "HASH_MISMATCH", "actual": actual_hash})

    actual = {
        str(path.relative_to(installed_root))
        for path in installed_root.rglob("*")
        if path.is_file() and not path.is_symlink()
    }
    shim_directory = installed_root / "node_modules/.bin"
    present_shims = {
        path.name
        for path in shim_directory.iterdir()
        if path.is_file() or path.is_symlink()
    } if shim_directory.is_dir() else set()
    for name in sorted(set(EXPECTED_SHIMS) - present_shims):
        failures.append({"path": f"node_modules/.bin/{name}", "issue": "MISSING_INSTALLER_SHIM"})
    installer_files = sorted(f"node_modules/.bin/{name}" for name in set(EXPECTED_SHIMS) & present_shims)
    for relative in installer_files:
        issue = validate_pnpm_shim(
            installed_root / relative,
            installed_root,
            Path(relative).name,
            installer_peers,
            installed_package,
        )
        if issue:
            failures.append({"path": relative, "issue": "INVALID_INSTALLER_SHIM", "detail": issue})
    extra = sorted(actual - set(expected) - set(installer_files))
    install_symlinks = sorted(
        str(path.relative_to(installed_root))
        for path in installed_root.rglob("*")
        if path.is_symlink()
    )
    for relative in install_symlinks:
        failures.append({"path": relative, "issue": "UNEXPECTED_SYMLINK"})
    installed_version = installed_package["version"]
    if installed_version != manifest["version"]:
        failures.append({"path": "package.json", "issue": "VERSION_MISMATCH", "actual": installed_version})

    report = {
        "status": "PASS" if not failures and not extra else "FAIL",
        "version": manifest["version"],
        "installedRoot": str(installed_root),
        "manifest": str(args.manifest),
        "archive": manifest["archive"],
        "archiveSha256": manifest["sha256"],
        "filesCompared": len(expected),
        "scope": REPORT_SCOPE,
        "failures": failures,
        "extraFiles": extra,
        "installerGeneratedFiles": installer_files,
        "installSymlinks": install_symlinks,
    }
    try:
        write_report_atomic(output, report)
    except (OSError, UnicodeError) as error:
        output_report = failure_report(
            args,
            "INVALID_OUTPUT_PATH",
            f"output could not be written atomically: {error}",
            str(output),
            manifest,
            installed_root,
        )
        print(json.dumps(output_report))
        return 1
    print(json.dumps(report))
    return 0 if report["status"] == "PASS" else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--installed-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        return run_verifier(args)
    except (OSError, UnicodeError) as error:
        report = failure_report(
            args,
            "INSTALL_SCAN_ERROR",
            f"installation scan failed: {error}",
            ".",
        )
        print(json.dumps(report))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
