#!/usr/bin/env python3
"""Assemble a declarative Layer 3 payload from Buildroot PPD ownership data."""

from __future__ import annotations

import base64
import csv
import fnmatch
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

SCHEMA = "ovos-layer3-payload"
SCHEMA_VERSION = 1
IMAGE_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+~_-]*\Z")
PORTABLE_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
PACKAGE_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]*\Z")


class StagingError(RuntimeError):
    """Raised when a payload declaration or its build inputs are invalid."""


@dataclass(frozen=True)
class PackageSpec:
    name: str
    record_policy: str
    exclude: tuple[str, ...]


@dataclass(frozen=True)
class AdditionalFileSpec:
    source: Path
    destination: str


@dataclass(frozen=True)
class RecordSpec:
    package: str
    site_root: str
    record_path: str
    entries: tuple[tuple[str, str, str], ...]


def fail(message: str) -> None:
    raise StagingError(message)


def validate_token(label: str, value: str, pattern: re.Pattern[str]) -> None:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        fail(f"Invalid {label}: {value!r}")


def require_mapping(value: Any, label: str, allowed: set[str], required: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        fail(f"{label} must be a JSON object")
    unknown = set(value) - allowed
    missing = required - set(value)
    if unknown:
        fail(f"Unknown {label} field(s): {', '.join(sorted(unknown))}")
    if missing:
        fail(f"Missing {label} field(s): {', '.join(sorted(missing))}")
    return value


def validate_repo_relative_path(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        fail(f"Invalid {label}: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts) or path.as_posix() != value:
        fail(f"{label} must be a normalized repository-relative path: {value!r}")
    return path.as_posix()


def resolve_repo_file(repo_root: Path, value: Any, label: str) -> Path:
    relative = validate_repo_relative_path(value, label)
    candidate = (repo_root / relative).resolve(strict=True)
    try:
        candidate.relative_to(repo_root.resolve())
    except ValueError as exc:
        raise StagingError(f"{label} resolves outside the repository: {value!r}") from exc
    if not candidate.is_file():
        fail(f"{label} is not a regular file: {candidate}")
    return candidate


def validate_payload_path(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        fail(f"Invalid {label}: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts) or path.as_posix() != value:
        fail(f"{label} must be a normalized relative path: {value!r}")
    normalized = path.as_posix()
    if not normalized.startswith("usr/"):
        fail(f"{label} must be inside the /usr payload tree: {value!r}")
    return normalized


def validate_exclude_pattern(value: Any, package: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        fail(f"Invalid exclusion pattern for {package}: {value!r}")
    pattern = PurePosixPath(value)
    if pattern.is_absolute() or ".." in pattern.parts or pattern.as_posix() != value:
        fail(f"Unsafe exclusion pattern for {package}: {value!r}")
    return value


def load_manifest(
    manifest_path: Path, repo_root: Path
) -> tuple[dict[str, tuple[str, ...]], list[AdditionalFileSpec], Path | None]:
    try:
        resolved_manifest = manifest_path.resolve(strict=True)
        resolved_manifest.relative_to(repo_root.resolve())
    except (OSError, ValueError) as exc:
        raise StagingError(f"Payload manifest is missing or outside the repository: {manifest_path}") from exc
    if not resolved_manifest.is_file():
        fail(f"Payload manifest is not a regular file: {resolved_manifest}")

    try:
        document = json.loads(resolved_manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise StagingError(f"Cannot read payload manifest {resolved_manifest}: {exc}") from exc

    document = require_mapping(
        document,
        "payload manifest",
        {"schema", "version", "package_exclusions", "files", "extension_release"},
        {"schema", "version"},
    )
    if document["schema"] != SCHEMA:
        fail(f"Unsupported payload manifest schema: {document['schema']!r}")
    if type(document["version"]) is not int or document["version"] != SCHEMA_VERSION:
        fail(f"Unsupported payload manifest version: {document['version']!r}")

    raw_exclusions = document.get("package_exclusions", {})
    if not isinstance(raw_exclusions, dict):
        fail("payload manifest 'package_exclusions' must be a JSON object")

    package_exclusions: dict[str, tuple[str, ...]] = {}
    for name, raw_patterns in raw_exclusions.items():
        validate_token("package exclusion name", name, PACKAGE_TOKEN_RE)
        if not isinstance(raw_patterns, list):
            fail(f"Package exclusions for {name} must be an array")
        patterns = tuple(validate_exclude_pattern(pattern, name) for pattern in raw_patterns)
        if len(patterns) != len(set(patterns)):
            fail(f"Duplicate exclusion pattern for {name}")
        package_exclusions[name] = patterns

    additional_files: list[AdditionalFileSpec] = []
    raw_files = document.get("files", [])
    if not isinstance(raw_files, list):
        fail("payload manifest 'files' must be an array")
    destinations: set[str] = set()
    for index, raw_file in enumerate(raw_files):
        item = require_mapping(
            raw_file,
            f"files[{index}]",
            {"source", "destination"},
            {"source", "destination"},
        )
        source = resolve_repo_file(repo_root, item["source"], f"files[{index}].source")
        destination = validate_payload_path(item["destination"], f"files[{index}].destination")
        if destination in destinations:
            fail(f"Duplicate additional-file destination: {destination}")
        destinations.add(destination)
        additional_files.append(AdditionalFileSpec(source=source, destination=destination))

    raw_extension = document.get("extension_release")
    extension_template: Path | None = None
    if raw_extension is not None:
        item = require_mapping(
            raw_extension,
            "extension_release",
            {"template"},
            {"template"},
        )
        extension_template = resolve_repo_file(
            repo_root, item["template"], "extension_release.template"
        )

    if len(destinations) != len(additional_files):
        fail("Duplicate additional-file destinations")
    return package_exclusions, additional_files, extension_template


def validate_owned_path(value: str, label: str) -> str:
    if not value or "\\" in value or "\x00" in value:
        fail(f"Invalid {label}: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        fail(f"Unsafe {label}: {value!r}")
    normalized = path.as_posix()
    if not normalized.startswith("usr/"):
        fail(f"Layer 3 package file is outside /usr: {value!r}")
    return normalized


def normalize_record_path(site_root: str, record_entry: str) -> str:
    if not record_entry or "\\" in record_entry or "\x00" in record_entry:
        fail(f"Invalid path in Python RECORD: {record_entry!r}")
    entry = PurePosixPath(record_entry)
    if entry.is_absolute():
        fail(f"Absolute path in Python RECORD is not allowed: {record_entry!r}")
    normalized = posixpath.normpath(posixpath.join(site_root, record_entry))
    if not normalized.startswith("usr/") or normalized in {"usr", ".", ".."}:
        fail(f"Python RECORD path escapes the /usr tree: {record_entry!r}")
    return normalized


def ensure_destination_parent(payload_root: Path, relative_path: str) -> Path:
    parts = PurePosixPath(relative_path).parts
    parent = payload_root
    for part in parts[:-1]:
        parent = parent / part
        if parent.is_symlink():
            fail(f"Payload parent component is a symlink: {parent}")
        if parent.exists():
            if not parent.is_dir():
                fail(f"Payload parent component is not a directory: {parent}")
        else:
            parent.mkdir()
    return payload_root.joinpath(*parts)


def validate_source_parent(source_root: Path, source: Path) -> None:
    root = source_root.resolve()
    try:
        source.parent.resolve(strict=True).relative_to(root)
    except (OSError, ValueError) as exc:
        raise StagingError(f"PPD source parent escapes its package target tree: {source}") from exc


def validate_symlink_targets(payload_root: Path) -> None:
    for path in payload_root.rglob("*"):
        if not path.is_symlink():
            continue
        target = os.readlink(path)
        if not target or "\x00" in target:
            fail(f"Invalid symbolic-link target: {path}")
        relative_link = path.relative_to(payload_root).as_posix()
        if target.startswith("/"):
            normalized = posixpath.normpath(target)
            if normalized != "/usr" and not normalized.startswith("/usr/"):
                fail(
                    f"Absolute symbolic-link target is outside /usr: {path} -> {target}"
                )
        else:
            normalized = posixpath.normpath(posixpath.join(posixpath.dirname(relative_link), target))
            if normalized == ".." or normalized.startswith("../"):
                fail(f"Symbolic link escapes the image root: {path} -> {target}")


def _buildroot_show_info(repo_root: Path, output_dir: Path) -> dict[str, Any]:
    config = output_dir / ".config"
    if not config.is_file():
        fail(f"Buildroot configuration is missing: {config}")

    buildroot_dir = repo_root / "buildroot"
    external_dir = repo_root / "buildroot.external"
    if not (buildroot_dir / "Makefile").is_file():
        fail(f"Buildroot source tree is missing: {buildroot_dir}")
    if not external_dir.is_dir():
        fail(f"Buildroot external tree is missing: {external_dir}")

    command = [
        "make", "-s", "-C", str(buildroot_dir),
        f"O={output_dir}", f"BR2_EXTERNAL={external_dir}", "show-info",
    ]
    try:
        result = subprocess.run(
            command, check=True, capture_output=True, text=True,
            env={**os.environ, "LC_ALL": "C"},
        )
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        fail(f"Buildroot show-info failed for {output_dir}: {detail}")
    except OSError as exc:
        fail(f"Cannot execute Buildroot show-info for {output_dir}: {exc}")

    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        fail(f"Buildroot show-info returned invalid JSON for {output_dir}: {exc}")
    if not isinstance(document, dict):
        fail(f"Buildroot show-info output must be a JSON object: {output_dir}")
    return document


def _target_install_packages(info: dict[str, Any], label: str) -> set[str]:
    packages: set[str] = set()
    for name, metadata in info.items():
        if not isinstance(name, str) or not PACKAGE_TOKEN_RE.fullmatch(name):
            fail(f"Invalid package name in {label} show-info: {name!r}")
        if not isinstance(metadata, dict):
            fail(f"Invalid metadata for Buildroot package {name!r} in {label} show-info")
        if metadata.get("type") != "target" or metadata.get("virtual") is not False:
            continue
        if metadata.get("install_target") is True:
            packages.add(name)
    return packages


class PayloadStager:
    def __init__(
        self,
        *,
        repo_root: Path,
        output_root: Path,
        portable_id: str,
        image_id: str,
        image_version: str,
        manifest_path: Path,
    ) -> None:
        self.repo_root = repo_root.resolve()
        self.output_root = output_root.resolve()
        validate_token("OVOS_BUILDROOT_PORTABLE", portable_id, PORTABLE_TOKEN_RE)
        validate_token("OVOS_IMAGE_ID", image_id, IMAGE_TOKEN_RE)
        validate_token("OVOS_IMAGE_VERSION", image_version, IMAGE_TOKEN_RE)
        self.portable_id = portable_id
        self.portable_slug = portable_id.replace("_", "-")
        self.image_id = image_id
        self.image_version = image_version

        portables_root = self.output_root / "portables"
        self.overlay_root = portables_root / "_overlay-workspaces" / self.portable_slug
        self.build_upper = self.overlay_root / "build/upper"
        self.ppd_upper = self.overlay_root / "per-package/upper"
        self.destination = portables_root / "_payloads" / image_id / "rootfs"
        self.layer2_output = self.output_root / "runtime"
        self.layer3_output = self.output_root / "portables" / self.portable_slug

        (
            self.package_exclusions,
            self.additional_files,
            self.extension_template,
        ) = load_manifest(manifest_path, self.repo_root)

    def _discover_packages(self) -> list[PackageSpec]:
        layer2_info = _buildroot_show_info(self.repo_root, self.layer2_output)
        layer3_info = _buildroot_show_info(self.repo_root, self.layer3_output)
        layer2_packages = _target_install_packages(layer2_info, "Layer 2")
        layer3_packages = _target_install_packages(layer3_info, "Layer 3")
        layer3_only = layer3_packages - layer2_packages

        discovered: list[PackageSpec] = []
        for package in sorted(layer3_only):
            ownership_lists = sorted(self.build_upper.glob(f"{package}-*/.files-list.txt"))
            if not ownership_lists:
                continue
            if len(ownership_lists) != 1:
                fail(
                    f"Expected exactly one ownership list for discovered package "
                    f"{package}; found {len(ownership_lists)}"
                )
            discovered.append(
                PackageSpec(
                    name=package,
                    record_policy="required" if package.startswith("python-") else "optional",
                    exclude=self.package_exclusions.get(package, ()),
                )
            )

        if not discovered:
            fail(
                "No Layer 3-only target packages with installed files were discovered; "
                "check the Layer 2/Layer 3 Buildroot configurations and ownership data"
            )
        return discovered

    def _read_ownership_list(self, package: str) -> list[str]:
        matches = sorted(self.build_upper.glob(f"{package}-*/.files-list.txt"))
        if len(matches) != 1:
            fail(f"Expected exactly one ownership list for {package}; found {len(matches)}")
        ownership_file = matches[0]
        if ownership_file.is_symlink() or not ownership_file.is_file():
            fail(f"Invalid ownership list for {package}: {ownership_file}")

        entries: list[str] = []
        for line_number, line in enumerate(ownership_file.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                owner, relative_path = line.split(",", 1)
            except ValueError:
                fail(f"Malformed ownership entry: {ownership_file}:{line_number}")
            if owner != package:
                fail(f"Unexpected owner {owner!r} in {ownership_file}:{line_number}")
            if relative_path.startswith("./"):
                relative_path = relative_path[2:]
            entries.append(validate_owned_path(relative_path, f"ownership path for {package}"))

        if len(entries) != len(set(entries)):
            fail(f"Duplicate paths in ownership list for {package}")
        return entries

    def _discover_records(
        self, package: PackageSpec, entries: list[str], source_root: Path
    ) -> list[RecordSpec]:
        records: list[RecordSpec] = []
        for relative_path in entries:
            parts = PurePosixPath(relative_path).parts
            if len(parts) < 3 or not parts[-2].endswith(".dist-info") or parts[-1] != "RECORD":
                continue

            site_root = PurePosixPath(*parts[:-2]).as_posix()
            record_source = source_root.joinpath(*parts)
            validate_source_parent(source_root, record_source)
            if record_source.is_symlink() or not record_source.is_file():
                fail(f"Python RECORD must be a regular file: {record_source}")

            try:
                with record_source.open("r", newline="", encoding="utf-8") as stream:
                    raw_rows = list(csv.reader(stream))
            except (OSError, UnicodeError, csv.Error) as exc:
                raise StagingError(f"Cannot parse Python RECORD {record_source}: {exc}") from exc

            normalized_rows: list[tuple[str, str, str]] = []
            seen_paths: set[str] = set()
            self_entries = 0
            for row_number, row in enumerate(raw_rows, 1):
                if len(row) != 3:
                    fail(f"Malformed Python RECORD row {record_source}:{row_number}: {row!r}")
                record_entry, hash_field, size_field = row
                normalized = normalize_record_path(site_root, record_entry)
                if normalized in seen_paths:
                    fail(f"Duplicate path in Python RECORD {record_source}: {record_entry!r}")
                seen_paths.add(normalized)
                if normalized not in entries:
                    fail(
                        f"Python RECORD entry is not owned by {package.name}: "
                        f"{record_entry!r} in {record_source}"
                    )
                if normalized == relative_path:
                    self_entries += 1
                    if hash_field or size_field:
                        fail(f"Python RECORD self-entry must have empty hash and size: {record_source}")
                normalized_rows.append((normalized, hash_field, size_field))

            if self_entries != 1:
                fail(f"Python RECORD must contain exactly one self-entry: {record_source}")
            records.append(
                RecordSpec(
                    package=package.name,
                    site_root=site_root,
                    record_path=relative_path,
                    entries=tuple(normalized_rows),
                )
            )

        if package.record_policy == "required" and not records:
            fail(f"Package {package.name} requires a Python .dist-info/RECORD, but none was found")
        return records

    @staticmethod
    def _is_excluded(relative_path: str, patterns: tuple[str, ...]) -> bool:
        return any(fnmatch.fnmatchcase(relative_path, pattern) for pattern in patterns)

    def _copy_file(self, source: Path, destination_root: Path, relative_path: str) -> None:
        if not source.is_file() and not source.is_symlink():
            fail(f"Missing PPD source file: {source}")
        destination = ensure_destination_parent(destination_root, relative_path)
        if destination.exists() or destination.is_symlink():
            fail(f"Payload path collision: {relative_path}")
        shutil.copy2(source, destination, follow_symlinks=False)

    def _copy_package(
        self,
        package: PackageSpec,
        destination_root: Path,
        selected_paths: set[str],
    ) -> tuple[int, int, list[RecordSpec]]:
        entries = self._read_ownership_list(package.name)
        source_root = self.ppd_upper / package.name / "target"
        if source_root.is_symlink() or not source_root.is_dir():
            fail(f"PPD target directory is missing or invalid for {package.name}: {source_root}")
        try:
            source_root.resolve(strict=True).relative_to(self.ppd_upper.resolve())
        except (OSError, ValueError) as exc:
            raise StagingError(
                f"PPD target directory escapes the PPD upper for {package.name}: {source_root}"
            ) from exc

        records = self._discover_records(package, entries, source_root)
        selected = [entry for entry in entries if not self._is_excluded(entry, package.exclude)]
        if not selected:
            fail(f"Package selection produced no files for {package.name}")

        for relative_path in selected:
            source = source_root.joinpath(*PurePosixPath(relative_path).parts)
            validate_source_parent(source_root, source)
            self._copy_file(source, destination_root, relative_path)
            selected_paths.add(relative_path)

        excluded_count = len(entries) - len(selected)
        print(
            f"{package.name}: owned={len(entries)}, selected={len(selected)}, excluded={excluded_count}"
        )
        return len(entries), len(selected), records

    def _copy_additional_file(
        self, spec: AdditionalFileSpec, destination_root: Path, selected_paths: set[str]
    ) -> None:
        if spec.destination in selected_paths:
            fail(f"Additional file collides with a package-owned payload path: {spec.destination}")
        destination = ensure_destination_parent(destination_root, spec.destination)
        if destination.exists() or destination.is_symlink():
            fail(f"Payload path collision: {spec.destination}")
        shutil.copy2(spec.source, destination)
        selected_paths.add(spec.destination)

    def _copy_extension_release(self, destination_root: Path, selected_paths: set[str]) -> str | None:
        if self.extension_template is None:
            return None
        relative = (
            PurePosixPath("usr/lib/extension-release.d")
            / f"extension-release.{self.image_id}_{self.image_version}"
        ).as_posix()
        if relative in selected_paths:
            fail(f"Extension-release file collides with another payload path: {relative}")
        destination = ensure_destination_parent(destination_root, relative)
        if destination.exists() or destination.is_symlink():
            fail(f"Payload path collision: {relative}")
        shutil.copy2(self.extension_template, destination)
        selected_paths.add(relative)
        return relative

    @staticmethod
    def _record_relative(site_root: str, payload_path: str) -> str:
        return posixpath.relpath(payload_path, site_root)

    def _regenerate_record(
        self,
        record: RecordSpec,
        payload_root: Path,
        selected_paths: set[str],
    ) -> int:
        record_file = payload_root.joinpath(*PurePosixPath(record.record_path).parts)
        if (
            record.record_path not in selected_paths
            or record_file.is_symlink()
            or not record_file.is_file()
        ):
            fail(f"Python RECORD itself was not staged as a regular file: {record.record_path}")

        rows: list[tuple[str, str, str]] = []
        for payload_path, original_hash, original_size in record.entries:
            if payload_path not in selected_paths:
                continue
            relative = self._record_relative(record.site_root, payload_path)
            staged_file = payload_root.joinpath(*PurePosixPath(payload_path).parts)
            if payload_path == record.record_path:
                rows.append((relative, "", ""))
                continue
            if staged_file.is_symlink():
                # The link is copied byte-for-byte. Its RECORD digest describes
                # the referenced file, which may be supplied by Layer 2.
                if (
                    not re.fullmatch(r"sha256=[A-Za-z0-9_-]+", original_hash)
                    or not original_size.isdigit()
                ):
                    fail(f"Python RECORD symlink entry has invalid hash/size: {relative}")
                rows.append((relative, original_hash, original_size))
            else:
                if not staged_file.is_file():
                    fail(f"Python RECORD references a missing staged file: {relative}")
                digest = hashlib.sha256(staged_file.read_bytes()).digest()
                encoded = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
                rows.append((relative, f"sha256={encoded}", str(staged_file.stat().st_size)))

        if not rows or not any(
            path == record.record_path for path, _, _ in record.entries if path in selected_paths
        ):
            fail(f"Python RECORD self-entry was lost during staging: {record.record_path}")

        rows.sort(key=lambda row: row[0])
        with record_file.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerows(rows)

        with record_file.open("r", newline="", encoding="utf-8") as stream:
            parsed = list(csv.reader(stream))
        if len(parsed) != len(rows):
            fail(f"Generated Python RECORD row count mismatch: {record.record_path}")

        self_entries = 0
        for row in parsed:
            if len(row) != 3:
                fail(f"Malformed generated Python RECORD row: {record.record_path}: {row!r}")
            relative, hash_field, size_field = row
            normalized = normalize_record_path(record.site_root, relative)
            target = payload_root.joinpath(*PurePosixPath(normalized).parts)
            if normalized not in selected_paths or (
                not target.is_file() and not target.is_symlink()
            ):
                fail(f"Generated Python RECORD references a missing file: {relative}")
            if normalized == record.record_path:
                self_entries += 1
                if hash_field or size_field:
                    fail(f"Generated Python RECORD self-entry is not empty: {record.record_path}")
            elif not target.is_symlink():
                digest = hashlib.sha256(target.read_bytes()).digest()
                encoded = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
                if hash_field != f"sha256={encoded}" or size_field != str(target.stat().st_size):
                    fail(f"Generated Python RECORD hash/size mismatch: {relative}")
        if self_entries != 1:
            fail(f"Generated Python RECORD must contain exactly one self-entry: {record.record_path}")

        print(f"{record.record_path}: regenerated and validated ({len(parsed)} entries)")
        return len(parsed)

    def _publish(self, temporary: Path) -> None:
        destination = self.destination
        backup: Path | None = None
        if destination.exists() or destination.is_symlink():
            if destination.is_symlink() or not destination.is_dir():
                fail(f"Payload destination exists but is not a directory: {destination}")
            backup = destination.with_name(f".{destination.name}.backup-{os.getpid()}")
            if backup.exists() or backup.is_symlink():
                fail(f"Payload backup path already exists; refusing to overwrite: {backup}")
            destination.rename(backup)

        try:
            temporary.rename(destination)
        except Exception:
            if backup is not None and backup.exists() and not destination.exists():
                backup.rename(destination)
                backup = None
            raise

        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)

    def run(self) -> Path:
        if not self.output_root.is_dir():
            fail(f"Layer 1 output root does not exist: {self.output_root}")

        for required in (self.build_upper, self.ppd_upper):
            if not required.is_dir() or required.is_symlink():
                fail(f"Required Layer 3 input directory is missing or invalid: {required}")

        # Do not follow symlinked output parents while creating the payload tree.
        output_directories = (
            self.output_root / "portables",
            self.output_root / "portables/_payloads",
            self.output_root / "portables/_payloads" / self.image_id,
        )
        for directory in output_directories:
            if directory.is_symlink():
                fail(f"Refusing to use a symlinked payload output directory: {directory}")
            if directory.exists() and not directory.is_dir():
                fail(f"Payload output path is not a directory: {directory}")
            directory.mkdir(exist_ok=True)

        temporary = Path(
            tempfile.mkdtemp(
                prefix=f".{self.destination.name}.payload-", dir=self.destination.parent
            )
        )
        try:
            selected_paths: set[str] = set()
            package_total = 0
            record_specs: list[RecordSpec] = []
            packages = self._discover_packages()
            print("Discovered Layer 3-only packages: " + ", ".join(p.name for p in packages))
            for package in packages:
                _, selected_count, records = self._copy_package(
                    package, temporary, selected_paths
                )
                package_total += selected_count
                record_specs.extend(records)

            for additional_file in self.additional_files:
                self._copy_additional_file(additional_file, temporary, selected_paths)

            extension_release_path = self._copy_extension_release(temporary, selected_paths)
            validate_symlink_targets(temporary)

            record_total = 0
            for record in record_specs:
                record_total += self._regenerate_record(record, temporary, selected_paths)

            all_files = [
                path for path in temporary.rglob("*")
                if path.is_file() or path.is_symlink()
            ]
            if len(all_files) != len(selected_paths):
                fail(
                    f"Payload inventory mismatch: indexed={len(selected_paths)}, "
                    f"filesystem={len(all_files)}"
                )
            total_bytes = sum(
                path.stat().st_size
                for path in all_files
                if path.is_file() and not path.is_symlink()
            )

            self._publish(temporary)
            temporary = None  # type: ignore[assignment]

            try:
                destination_label = self.destination.relative_to(self.repo_root)
            except ValueError:
                destination_label = self.destination
            print("\nLayer 3 payload assembled successfully")
            print(f"Image ID: {self.image_id}")
            print(f"Image version: {self.image_version}")
            print(f"Buildroot portable: {self.portable_id}")
            print(f"Destination: {destination_label}")
            print(f"Package files: {package_total}")
            print(f"Additional files: {len(self.additional_files)}")
            print(f"Extension-release: {1 if extension_release_path else 0}")
            print(f"Python RECORD files: {len(record_specs)} ({record_total} rows)")
            print(f"Total files: {len(all_files)}")
            print(f"Regular-file bytes: {total_bytes}")
            return self.destination
        except Exception:
            if temporary is not None:
                shutil.rmtree(temporary, ignore_errors=True)
            raise


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    output_root = Path(os.environ.get("OUTPUT_ROOT", repo_root / "buildroot.output")).resolve()
    portable_id = os.environ.get("OVOS_BUILDROOT_PORTABLE", "").strip()
    image_id = os.environ.get("OVOS_IMAGE_ID", "").strip()
    image_version = os.environ.get("OVOS_IMAGE_VERSION", "").strip()
    raw_manifest = os.environ.get("OVOS_BUILDROOT_PAYLOAD_MANIFEST", "").strip()
    if not raw_manifest:
        fail("Missing OVOS_BUILDROOT_PAYLOAD_MANIFEST")
    manifest_path = Path(raw_manifest)
    if not manifest_path.is_absolute():
        manifest_path = repo_root / manifest_path

    stager = PayloadStager(
        repo_root=repo_root,
        output_root=output_root,
        portable_id=portable_id,
        image_id=image_id,
        image_version=image_version,
        manifest_path=manifest_path,
    )
    stager.run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (StagingError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
