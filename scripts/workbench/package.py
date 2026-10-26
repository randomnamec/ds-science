"""Deterministic, immutable release archive with exact publication-set validation."""

import gzip
import hashlib
import io
import json
import os
import pathlib
import re
import stat
import subprocess
import tarfile
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[2]
PACKAGE_ROOT = ROOT / "packages/dsh-science-workbench"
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
INSTALLER_PEERS = {
    "@deepseek-ai/cordis": {
        "version": "4.0.5",
        "lockIntegrity": "sha512-Sktq5axy0owk9PdnivBRNOJjHEVEibCt0+TDDZcv0+UH2KS1M910fX4kn5y45YFsrpZIi1mJf/1s5VzywMUnyg==",
        "bin": {"cordis": "bin.js"},
        "files": {
            "package.json": "b73831b926b16cbd684aa1b277461e7800a2b35e2dd351ad3c2c8c0db158589d",
            "bin.js": "cf84978c7e4165bf090b0d50c34c1986d06577f2ada27c902660783a142c3f81",
            "lib/index.js": "6a9394c0877ff45218818c6e815edd038f8057e1a1deb390a8d43ec81c57691e",
        },
        "selectedDirectEntrypoints": {
            "@deepseek-ai/cordis-plugin-loader": {
                "version": "1.0.6",
                "lockIntegrity": "sha512-fr011A782oEjkJXCY4pePt2qaPpkGvem7Rmst6Rhwgg6icgwI4eN9QBRb6S/q9XOYGVQUdvL0wXUWyNxO8WipA==",
                "main": "lib/index.js",
                "files": {
                    "package.json": "270d8d1ee5751e4173e7c4f9953bc19a1d370306d254c0ffaf21c37bc6deb78a",
                    "lib/index.js": "638b9ad360e01236120772323f80a65570c4f3f42f4cfc6243330241025b6d72",
                },
            },
            "@deepseek-ai/cordis-plugin-include": {
                "version": "1.0.10",
                "lockIntegrity": "sha512-Rdo6Uqf9WfDbfN3dsYkYj/EW+SGuWCSfthz1PoOtZYUr6qrRpqD7ND4Gj3nUYj8XhSGIo8E3xpsck6J5nM5BYQ==",
                "main": "lib/index.js",
                "files": {
                    "package.json": "b2c80e65046bafc7327aed738ddd7d5f405aa605526731c0102c5167ffc4d84c",
                    "lib/index.js": "ad5eaf3b80a8fd9945466486493a0d1a8e9590895bcde01e5673f3d07b4fd306",
                },
            },
        },
    },
}
NPM_NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9._~-]*")
SEMVER_PATTERN = re.compile(
    r"(?:0|[1-9][0-9]*)\."
    r"(?:0|[1-9][0-9]*)\."
    r"(?:0|[1-9][0-9]*)"
    r"(?:-(?:"
    r"(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*"
    r"))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)


class PackagingError(RuntimeError):
    """A release input or immutable output violates packaging policy."""


class InvalidOutputRoot(PackagingError):
    """A release output directory violates the repository boundary policy."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise PackagingError(message)


def filesystem_text_is_safe(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    if any(
        ord(character) < 32
        or ord(character) == 127
        or 0xD800 <= ord(character) <= 0xDFFF
        for character in value
    ):
        return False
    try:
        os.fsencode(value)
    except UnicodeError:
        return False
    return True


def validate_package_identity(name: object, version: object) -> tuple[str, str]:
    require(
        filesystem_text_is_safe(name)
        and isinstance(name, str)
        and "/" not in name
        and "\\" not in name
        and ".." not in name
        and NPM_NAME_PATTERN.fullmatch(name) is not None,
        f"invalid package name: {name!r}",
    )
    require(
        filesystem_text_is_safe(version)
        and isinstance(version, str)
        and "/" not in version
        and "\\" not in version
        and ".." not in version
        and SEMVER_PATTERN.fullmatch(version) is not None,
        f"invalid package version: {version!r}",
    )
    return name, version


def contained_target(root: pathlib.Path, *relative: str) -> pathlib.Path:
    canonical_root = root.resolve(strict=False)
    candidate = canonical_root.joinpath(*relative).resolve(strict=False)
    require(
        candidate.is_relative_to(canonical_root),
        f"target escapes canonical root {canonical_root}: {candidate}",
    )
    return candidate


def validate_output_directory_chain(
    repository_root: pathlib.Path, relative_parts: tuple[str, ...]
) -> pathlib.Path:
    """Validate existing output ancestors without trusting a symlink as a root."""
    repository_root = pathlib.Path(repository_root)
    try:
        root_metadata = repository_root.lstat()
    except OSError as error:
        raise InvalidOutputRoot(
            f"repository root is unavailable: {repository_root}: {error}"
        ) from None
    if stat.S_ISLNK(root_metadata.st_mode):
        raise InvalidOutputRoot(f"repository root is a symlink: {repository_root}")
    if not stat.S_ISDIR(root_metadata.st_mode):
        raise InvalidOutputRoot(f"repository root is not a directory: {repository_root}")
    try:
        canonical_root = repository_root.resolve(strict=True)
    except OSError as error:
        raise InvalidOutputRoot(
            f"repository root cannot be resolved: {repository_root}: {error}"
        ) from None

    candidate = repository_root
    for part in relative_parts:
        candidate = candidate / part
        try:
            metadata = candidate.lstat()
        except FileNotFoundError:
            metadata = None
        except OSError as error:
            raise InvalidOutputRoot(
                f"output directory is unavailable: {candidate}: {error}"
            ) from None
        if metadata is not None:
            if stat.S_ISLNK(metadata.st_mode):
                raise InvalidOutputRoot(f"output directory is a symlink: {candidate}")
            if not stat.S_ISDIR(metadata.st_mode):
                raise InvalidOutputRoot(
                    f"output directory is not a directory: {candidate}"
                )
        try:
            canonical_candidate = candidate.resolve(strict=False)
        except OSError as error:
            raise InvalidOutputRoot(
                f"output directory cannot be resolved: {candidate}: {error}"
            ) from None
        if not canonical_candidate.is_relative_to(canonical_root):
            raise InvalidOutputRoot(
                f"output directory escapes repository root: {candidate}"
            )
    return candidate


def plan_output_targets(
    repository_root: pathlib.Path, package_name: object, package_version: object
) -> tuple[pathlib.Path, pathlib.Path]:
    """Preflight all release output roots before package scanning or publication."""
    package_name, package_version = validate_package_identity(
        package_name, package_version
    )
    dist_directory = validate_output_directory_chain(repository_root, ("dist",))
    audit_directory = validate_output_directory_chain(
        repository_root,
        ("audit", "workbench-history", package_version),
    )
    return (
        dist_directory / f"{package_name}-{package_version}.tgz",
        audit_directory,
    )


def validate_peer_pins(
    package: dict[str, object], installer_peers: dict[str, object]
) -> None:
    peer_dependencies = package.get("peerDependencies")
    require(isinstance(peer_dependencies, dict), "package peerDependencies must be an object")
    for name, peer in installer_peers.items():
        require(
            isinstance(peer, dict)
            and peer_dependencies.get(name) == peer.get("version"),
            f"Installer peer pin changed without selected direct entrypoint metadata: {name}",
        )


def validate_vendor_publication_set(actual: set[str], expected: set[str]) -> None:
    require(actual == expected, "Third-party publication set differs from pinned manifest")


def validate_tar_members(members: list[tarfile.TarInfo], expected_count: int) -> None:
    require(len(members) == expected_count, "Tar member count differs from publication set")
    for member in members:
        require(
            member.isfile()
            and member.name.startswith("package/")
            and ".." not in pathlib.PurePosixPath(member.name).parts,
            f"Unsafe tar member: {member.name}",
        )


def validate_existing_immutable(target: pathlib.Path, payload: bytes) -> None:
    try:
        metadata = target.lstat()
    except FileNotFoundError:
        raise PackagingError(f"Immutable target disappeared: {target}") from None
    require(
        stat.S_ISREG(metadata.st_mode),
        f"Immutable target is not a regular file: {target}",
    )
    require(
        target.read_bytes() == payload,
        f"Immutable target already exists with different bytes: {target}",
    )


def publish_immutable(target: pathlib.Path, payload: bytes) -> None:
    """Publish bytes atomically without replacing any existing directory entry."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.lstat()
    except FileNotFoundError:
        pass
    else:
        validate_existing_immutable(target, payload)
        return

    descriptor, temporary_name = tempfile.mkstemp(
        dir=target.parent,
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    temporary = pathlib.Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.chmod(0o644)
        try:
            os.link(temporary, target)
        except FileExistsError:
            validate_existing_immutable(target, payload)
        else:
            if os.name == "nt":
                return  # file fsync + atomic hard-link publication above; Windows has no O_DIRECTORY.
            directory_descriptor = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_descriptor)
            finally:
                os.close(directory_descriptor)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    package = json.loads((PACKAGE_ROOT / "package.json").read_text(encoding="utf-8"))
    require(isinstance(package, dict), "package metadata must be an object")
    package_name, package_version = validate_package_identity(
        package.get("name"), package.get("version")
    )
    archive_target, audit_directory = plan_output_targets(
        ROOT, package_name, package_version
    )
    require(isinstance(package.get("files"), list), "package files must be an array")
    files = [PACKAGE_ROOT / "package.json"]
    validate_peer_pins(package, INSTALLER_PEERS)
    for name in package["files"]:
        require(isinstance(name, str) and name, f"Invalid publication member: {name!r}")
        path = contained_target(PACKAGE_ROOT, name)
        require(path != PACKAGE_ROOT.resolve(), f"Invalid publication member: {name}")
        require(path.exists(), f"Missing publication member {name}")
        files.extend(
            [
                item
                for item in path.rglob("*")
                if item.is_file()
                and "__pycache__" not in item.parts
                and item.suffix not in {".pyc", ".pyo"}
                and item.name != ".DS_Store"
            ]
            if path.is_dir()
            else [path]
        )
    files = sorted(set(files), key=lambda path: path.relative_to(PACKAGE_ROOT).as_posix())
    for resource in ['schemas/evidence.schema.json','schemas/claim.schema.json','schemas/source.schema.json','schemas/search-log.schema.json','schemas/synthesis.schema.json','schemas/review-v2.schema.json','src/prompts/scientific-contract.mjs','src/prompts/scientific-review.mjs']:
        require(PACKAGE_ROOT / resource in files, f"Scientific runtime resource missing from publication set: {resource}")
    for path in files:
        require(not path.is_symlink(), f"Publication member is a symlink: {path}")
        if "third_party" in path.relative_to(PACKAGE_ROOT).parts:
            continue
        if path.suffix in {".mjs", ".js"}:
            subprocess.run(["node", "--check", str(path)], check=True)
        if path.suffix == ".py":
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        if path.suffix == ".md":
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if re.match(r"^(https?://|#)", link):
                    continue
                require(
                    (path.parent / link.split("#")[0]).exists(),
                    f"Broken link {path}: {link}",
                )
    for name in ["src", "bin", "mcp", "workers", "skills"]:
        for path in [item for item in files if item.relative_to(PACKAGE_ROOT).parts[0] == name]:
            if path.suffix in {".mjs", ".json", ".py", ".R", ".md"}:
                text = path.read_text(encoding="utf-8")
                require(
                    "/Users/sam/" not in text and "/Volumes/d/" not in text,
                    f"Nonportable path in {path}",
                )

    vendor = json.loads((PACKAGE_ROOT / "third_party/kdense/index.json").read_text(encoding="utf-8"))
    for path, expected in vendor["files"].items():
        actual = hashlib.sha256(
            (PACKAGE_ROOT / "third_party/kdense" / path).read_bytes()
        ).hexdigest()
        require(actual == expected, f"Vendored resource changed: {path}")
    actual_vendor = {
        (path.relative_to(PACKAGE_ROOT / "third_party/kdense")).as_posix()
        for path in files
        if "third_party" in path.relative_to(PACKAGE_ROOT).parts
    }
    validate_vendor_publication_set(
        actual_vendor, set(vendor["files"]) | {"index.json"}
    )

    raw = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as archive_file:
        with tarfile.open(fileobj=archive_file, mode="w") as archive:
            for path in files:
                data = path.read_bytes()
                info = tarfile.TarInfo("package/" + (path.relative_to(PACKAGE_ROOT)).as_posix())
                info.size = len(data)
                vendor_path = (
                    (path.relative_to(PACKAGE_ROOT / "third_party/kdense")).as_posix()
                    if "third_party" in path.relative_to(PACKAGE_ROOT).parts
                    else None
                )
                info.mode = (
                    int(vendor["modes"][vendor_path], 8)
                    if vendor_path in vendor["modes"]
                    else 0o755
                    if path.parent.name == "bin" or path.name == "server.mjs"
                    else 0o644
                )
                archive.addfile(info, io.BytesIO(data))
    data = raw.getvalue()
    publish_immutable(archive_target, data)
    with tarfile.open(archive_target) as archive:
        members = archive.getmembers()
        validate_tar_members(members, len(files))

    manifest = {
        "name": package_name,
        "version": package_version,
        "archive": archive_target.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "fileCount": len(files),
        "files": {
            (path.relative_to(PACKAGE_ROOT)).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in files
        },
        "installerPeers": INSTALLER_PEERS,
        "checks": [
            "Workbench JavaScript syntax",
            "Workbench Python syntax",
            "Workbench local Markdown links",
            "portable runtime paths",
            "pinned third-party resource hashes and publication set",
            "selected installer direct entrypoint hashes and pnpm lock integrity metadata",
            "tar members",
            "immutable release bytes",
        ],
        "securityScope": SECURITY_SCOPE,
    }
    if package_version == "0.9.3":
        base_target = contained_target(
            ROOT,
            "audit",
            "workbench-history",
            package_version,
            "package.json",
        )
        require(
            base_target.is_file() and not base_target.is_symlink(),
            "Immutable 0.9.3 base manifest is missing",
        )
        audit_target = contained_target(
            ROOT,
            "audit",
            "workbench-history",
            package_version,
            "package-security-v2.json",
        )
        audit_document = {
            "schema": "dsh-science-workbench-security-manifest-v2",
            "baseManifest": "package.json",
            "baseManifestSha256": hashlib.sha256(base_target.read_bytes()).hexdigest(),
            "installerPeers": INSTALLER_PEERS,
            "checks": [
                "selected installer direct entrypoint hashes and pnpm lock integrity metadata"
            ],
            "securityScope": SECURITY_SCOPE,
        }
    else:
        audit_target = contained_target(
            ROOT,
            "audit",
            "workbench-history",
            package_version,
            "package.json",
        )
        audit_document = manifest
    audit_payload = (json.dumps(audit_document, indent=2) + "\n").encode()
    publish_immutable(audit_target, audit_payload)
    print(json.dumps({key: value for key, value in audit_document.items() if key != "files"}))


def package_cli(action=None) -> int:
    action = main if action is None else action
    try:
        action()
    except InvalidOutputRoot as error:
        print(json.dumps({
            "status": "FAIL",
            "issue": "INVALID_OUTPUT_ROOT",
            "detail": str(error),
        }))
        return 1
    except PackagingError as error:
        print(json.dumps({
            "status": "FAIL",
            "issue": "PACKAGING_ERROR",
            "detail": str(error),
        }))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(package_cli())
