#!/usr/bin/env python3
"""Generate package, filesystem and ABI manifests for the OVOS Runtime.

Run this script with Layer 2 Buildroot HOST_DIR Python from inside the
project Docker builder. Do not use Debian Python from the Docker image
or Layer 1 Buildroot HOST_DIR Python.

The output directory and defconfig default to the original Layer 2 Runtime.
They can be overridden for an isolated build, for example:
    ./scripts/enter.sh env OVOS_RUNTIME_OUTPUT=buildroot.output/runtime-ppd \
        OVOS_RUNTIME_DEFCONFIG=buildroot.external/configs/ovos_runtime_ppd_defconfig \
        /build/buildroot.output/runtime-ppd/host/bin/python3.14 \
        /build/buildroot.external/scripts/generate-runtime-manifests.py

The script reads the selected Runtime Buildroot output and writes three
artifacts into that output directory:
    <output>/packages.json
    <output>/usr-files.json
    <output>/runtime-abi.json

The ABI manifest distinguishes build-time evidence from tests that must still
run on an actual AArch64 execution target. Missing optional evidence is
reported explicitly; it is never inferred from the build host.
"""

from __future__ import annotations

import hashlib
import json
import os
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any


# This script lives in buildroot.external/scripts/.
ROOT = Path(__file__).resolve().parents[2]


def repo_path_from_env(name: str, default: Path) -> Path:
    """Resolve an optional path setting relative to the repository root."""
    value = os.environ.get(name)
    if not value:
        return default

    path = Path(value)
    return (ROOT / path).resolve() if not path.is_absolute() else path.resolve()


BUILDROOT = ROOT / "buildroot"
BR2_EXTERNAL = ROOT / "buildroot.external"
OUTPUT = repo_path_from_env("OVOS_RUNTIME_OUTPUT", ROOT / "buildroot.output/runtime")
TARGET = OUTPUT / "target"
HOST = OUTPUT / "host"

TARBALL = OUTPUT / "images/rootfs.tar"
DEFCONFIG = repo_path_from_env(
    "OVOS_RUNTIME_DEFCONFIG",
    BR2_EXTERNAL / "configs/ovos_runtime_defconfig",
)
CONFIG = OUTPUT / ".config"

FILESYSTEM_MANIFEST = OUTPUT / "usr-files.json"
PACKAGE_MANIFEST = OUTPUT / "packages.json"
ABI_MANIFEST = OUTPUT / "runtime-abi.json"

ABI_SYS_CONFIG_KEYS = (
    "SOABI",
    "EXT_SUFFIX",
    "MULTIARCH",
    "ABIFLAGS",
    "Py_ENABLE_SHARED",
    "Py_DEBUG",
    "Py_GIL_DISABLED",
    "LDLIBRARY",
    "LIBDIR",
    "INCLUDEPY",
    "CC",
    "CXX",
    "CCSHARED",
    "LDSHARED",
    "CONFIG_ARGS",
    "VERSION",
    "LDVERSION",
    "HOST_GNU_TYPE",
    "BUILD_GNU_TYPE",
    "MACHDEP",
    "SIZEOF_VOID_P",
)

SYMBOL_VERSION_PATTERNS = {
    "glibc": re.compile(r"\bGLIBC_(\d+(?:\.\d+)+)\b"),
    "glibc_private": re.compile(r"\bGLIBC_PRIVATE\b"),
    "glibcxx": re.compile(r"\bGLIBCXX_(\d+(?:\.\d+)+)\b"),
    "cxxabi": re.compile(r"\bCXXABI_(\d+(?:\.\d+)+)\b"),
    "openssl": re.compile(r"\bOPENSSL_(\d+(?:\.\d+)+)\b"),
}


def fail(message: str) -> None:
    raise RuntimeError(message)


def json_bytes(data: Any) -> bytes:
    return (json.dumps(data, indent=2, sort_keys=False) + "\n").encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def display_path(path: Path | None) -> str | None:
    """Render a path relative to the repository when possible."""
    if path is None:
        return None
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def atomic_write(path: Path, content: bytes) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary.open("wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def run_command(
    command: list[str],
    *,
    cwd: Path | None = None,
    timeout: int = 30,
) -> dict[str, Any]:
    """Run a command without raising for missing optional tooling."""
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "available": False,
            "returncode": None,
            "stdout": "",
            "error": str(exc),
        }

    return {
        "available": True,
        "returncode": result.returncode,
        "stdout": result.stdout.strip(),
        "error": None if result.returncode == 0 else "command_failed",
    }


def git_value(path: Path, *args: str, optional: bool = False) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(path), *args],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        if optional:
            return None
        fail(f"Git command failed in {path}: {' '.join(args)}")
    return result.stdout.strip()


def git_diff_sha256(path: Path) -> str:
    """Hash tracked working-tree changes relative to HEAD."""
    result = subprocess.run(
        ["git", "-C", str(path), "diff", "--binary", "HEAD"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        fail(
            f"Cannot calculate Git diff hash in {path}: "
            f"{result.stderr.decode(errors='replace')}"
        )
    return sha256_bytes(result.stdout)


def git_state(path: Path) -> dict[str, Any]:
    status = git_value(path, "status", "--porcelain", "--untracked-files=all")
    assert status is not None
    return {
        "revision": git_value(path, "rev-parse", "HEAD"),
        "branch": git_value(
            path,
            "symbolic-ref",
            "--short",
            "-q",
            "HEAD",
            optional=True,
        ),
        "dirty": bool(status),
        "status": status.splitlines(),
        "tracked_diff_sha256": git_diff_sha256(path),
    }


def tree_sha256(root: Path) -> str:
    """Hash source-tree content and relevant metadata, excluding Git/cache data."""
    digest = hashlib.sha256()
    paths = sorted(
        root.rglob("*"),
        key=lambda path: path.relative_to(root).as_posix(),
    )

    for path in paths:
        relative = path.relative_to(root)
        parts = relative.parts
        if ".git" in parts:
            continue
        if "__pycache__" in parts or path.suffix == ".pyc":
            continue

        relative_name = relative.as_posix()
        if path.is_symlink():
            entry = f"L\0{relative_name}\0{os.readlink(path)}\0"
            digest.update(entry.encode("utf-8"))
            continue

        mode = stat.S_IMODE(path.stat().st_mode)
        if path.is_dir():
            digest.update(f"D\0{relative_name}\0{mode:04o}\0".encode("utf-8"))
        elif path.is_file():
            digest.update(f"F\0{relative_name}\0{mode:04o}\0".encode("utf-8"))
            digest.update(bytes.fromhex(sha256_file(path)))
        else:
            fail(f"Unsupported filesystem object in source tree: {path}")

    return digest.hexdigest()


def parse_buildroot_config(path: Path) -> dict[str, str | bool]:
    """Parse the relevant Kconfig .config representation."""
    values: dict[str, str | bool] = {}
    unset_pattern = re.compile(r"^# ([A-Za-z0-9_]+) is not set$")

    with path.open("r", encoding="utf-8", errors="replace") as stream:
        for raw_line in stream:
            line = raw_line.rstrip("\n")
            unset_match = unset_pattern.match(line)
            if unset_match:
                values[unset_match.group(1)] = False
                continue

            if "=" not in line or line.startswith("#"):
                continue

            key, raw_value = line.split("=", 1)
            raw_value = raw_value.strip()
            if raw_value == "y":
                value: str | bool = True
            elif raw_value == "n":
                value = False
            elif raw_value.startswith('"'):
                try:
                    value = json.loads(raw_value)
                except json.JSONDecodeError:
                    value = raw_value.strip('"')
            else:
                value = raw_value
            values[key] = value

    return values


def selected_config(config: dict[str, str | bool], prefixes: tuple[str, ...]) -> dict[str, str | bool]:
    return {
        key: config[key]
        for key in sorted(config)
        if key.startswith(prefixes)
    }


def get_buildroot_packages() -> dict[str, Any]:
    """Retrieve Buildroot package metadata inside the existing Docker builder.

    This script is expected to run inside the OVOS Docker builder. `make` is
    invoked directly here; do not call `./scripts/enter.sh` recursively.
    """
    command = [
        "make",
        f"O={OUTPUT.relative_to(ROOT).as_posix()}",
        "show-info",
    ]
    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        fail(f"Buildroot show-info failed: exit {result.returncode}")

    start = result.stdout.find("{")
    if start < 0:
        fail("No JSON object found in Buildroot show-info output")

    try:
        packages, _ = json.JSONDecoder().raw_decode(result.stdout[start:])
    except json.JSONDecodeError as exc:
        fail(f"Invalid Buildroot show-info JSON: {exc}")

    if not isinstance(packages, dict) or not packages:
        fail("Buildroot show-info returned no package metadata")
    return packages


def package_record(
    packages: dict[str, Any],
    aliases: tuple[str, ...],
    *,
    expected_type: str,
) -> dict[str, Any] | None:
    """Return a Buildroot package matching both name and host/target type.

    Buildroot can report host and target variants with the same package name
    (for example, ``host-python3`` and ``python3`` both report ``python3``).
    Matching the reported name alone is therefore ambiguous. The package type
    is a required part of the lookup contract.
    """
    if expected_type not in {"host", "target"}:
        fail(f"Unsupported Buildroot package type requested: {expected_type!r}")

    wanted = {item.lower().replace("_", "-") for item in aliases}
    matches: list[tuple[str, dict[str, Any]]] = []

    for key in sorted(packages):
        value = packages[key]
        if not isinstance(value, dict) or value.get("type") != expected_type:
            continue

        reported_name = str(value.get("name") or key)
        candidates = {
            str(key).lower().replace("_", "-"),
            reported_name.lower().replace("_", "-"),
        }
        if candidates.intersection(wanted):
            matches.append((reported_name, value))

    if len(matches) > 1:
        names = ", ".join(
            f"{reported_name} ({value.get('type')})"
            for reported_name, value in matches
        )
        fail(
            "Ambiguous Buildroot package lookup for aliases "
            f"{aliases!r} with type {expected_type!r}: {names}"
        )

    if not matches:
        return None

    reported_name, value = matches[0]
    return {
        "name": reported_name,
        "version": value.get("version"),
        "type": value.get("type"),
        "source": value.get("source"),
        "download": value.get("download"),
    }


def parse_key_value_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    with path.open("r", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key] = value.strip().strip('"')
    return values


def discover_python_installation() -> dict[str, Any]:
    python_dirs = sorted(
        [path for path in (TARGET / "usr/lib").glob("python[0-9]*") if path.is_dir()],
        key=lambda path: path.name,
    )

    sysconfig_path: Path | None = None
    sysconfig_data: dict[str, Any] = {}
    python_dir: Path | None = python_dirs[-1] if python_dirs else None

    for candidate_dir in python_dirs:
        candidates = sorted(candidate_dir.glob("_sysconfig_vars*.json"))
        if candidates:
            sysconfig_path = candidates[0]
            python_dir = candidate_dir
            break

    if sysconfig_path is not None:
        try:
            loaded = json.loads(sysconfig_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                if isinstance(loaded.get("sysconfig_vars"), dict):
                    sysconfig_data = loaded["sysconfig_vars"]
                elif isinstance(loaded.get("build_time_vars"), dict):
                    sysconfig_data = loaded["build_time_vars"]
                else:
                    sysconfig_data = loaded
        except (OSError, json.JSONDecodeError) as exc:
            sysconfig_data = {}
            sysconfig_error = str(exc)
        else:
            sysconfig_error = None
    else:
        sysconfig_error = "not_found"

    dynload_dir = python_dir / "lib-dynload" if python_dir else None
    extension_files: list[str] = []
    extension_modules: list[str] = []
    if dynload_dir and dynload_dir.is_dir():
        for path in sorted(dynload_dir.glob("*.so")):
            extension_files.append(path.relative_to(TARGET).as_posix())
            extension_modules.append(path.name.split(".", 1)[0])

    sysconfig_selected = {
        key: sysconfig_data[key]
        for key in ABI_SYS_CONFIG_KEYS
        if key in sysconfig_data
    }

    return {
        "python_install_dir": (
            python_dir.relative_to(TARGET).as_posix() if python_dir else None
        ),
        "sysconfig_path": (
            sysconfig_path.relative_to(TARGET).as_posix() if sysconfig_path else None
        ),
        "sysconfig_status": "available" if sysconfig_data else "not_available",
        "sysconfig_error": sysconfig_error,
        "sysconfig": sysconfig_selected,
        "native_extension_count": len(extension_files),
        "native_extension_modules": sorted(set(extension_modules)),
        "native_extension_files": extension_files,
        "python_config_options": None,
    }


def discover_cross_compiler(sysconfig_data: dict[str, Any]) -> tuple[Path | None, str | None]:
    candidates = sorted(HOST.joinpath("bin").glob("*-gcc"))
    preferred_tuple = sysconfig_data.get("HOST_GNU_TYPE")

    if preferred_tuple:
        preferred = HOST / "bin" / f"{preferred_tuple}-gcc"
        if preferred.is_file():
            return preferred, str(preferred_tuple)

    for candidate in candidates:
        result = run_command([str(candidate), "-dumpmachine"])
        if result["available"] and result["returncode"] == 0:
            triplet = result["stdout"].splitlines()[0].strip()
            if "aarch64" in triplet:
                return candidate, triplet

    return None, str(preferred_tuple) if preferred_tuple else None


def discover_binutil(name: str, triplet: str | None) -> Path | None:
    if triplet:
        candidate = HOST / "bin" / f"{triplet}-{name}"
        if candidate.is_file():
            return candidate
    candidates = sorted(HOST.joinpath("bin").glob(f"*-{name}"))
    return candidates[0] if candidates else None


def version_from_command(command: Path | None, args: list[str]) -> str | None:
    if command is None:
        return None
    result = run_command([str(command), *args])
    if not result["available"] or result["returncode"] != 0:
        return None
    return result["stdout"].splitlines()[0].strip() if result["stdout"] else None


def discover_readelf(triplet: str | None) -> Path | None:
    if triplet:
        exact = HOST / "bin" / f"{triplet}-readelf"
        if exact.is_file():
            return exact

    candidates = sorted(HOST.joinpath("bin").glob("*-readelf"))
    if candidates:
        return candidates[0]

    system_readelf = shutil.which("readelf")
    return Path(system_readelf) if system_readelf else None


def numeric_version_key(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in value.split("."))


def max_version(values: set[str]) -> str | None:
    if not values:
        return None
    return max(values, key=numeric_version_key)


def inspect_elf_files(readelf: Path | None) -> dict[str, Any]:
    usr_root = TARGET / "usr"
    elf_paths: list[Path] = []

    if usr_root.is_dir():
        for path in sorted(usr_root.rglob("*")):
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                with path.open("rb") as stream:
                    if stream.read(4) == b"\x7fELF":
                        elf_paths.append(path)
            except OSError:
                continue

    result: dict[str, Any] = {
        "status": "not_available" if readelf is None else "available",
        "readelf": display_path(readelf),
        "elf_file_count": len(elf_paths),
        "inspected_file_count": 0,
        "inspection_error_count": 0,
        "elf_classes": [],
        "elf_machines": [],
        "elf_types": [],
        "interpreter_paths": [],
        "needed_libraries": [],
        "symbol_versions": {
            "glibc": {"observed": [], "highest": None},
            "glibc_private": False,
            "glibcxx": {"observed": [], "highest": None},
            "cxxabi": {"observed": [], "highest": None},
            "openssl": {"observed": [], "highest": None},
        },
        "inspection_errors": [],
    }

    if readelf is None:
        result["note"] = "No target or host readelf executable was found; ELF details are unknown."
        return result

    classes: set[str] = set()
    machines: set[str] = set()
    elf_types: set[str] = set()
    interpreters: set[str] = set()
    needed: set[str] = set()
    observed_versions: dict[str, set[str]] = {
        "glibc": set(),
        "glibcxx": set(),
        "cxxabi": set(),
        "openssl": set(),
    }
    glibc_private = False
    errors: list[dict[str, str]] = []

    for path in elf_paths:
        command = [str(readelf), "-h", "-l", "-d", "--version-info", str(path)]
        inspected = run_command(command, timeout=30)
        if not inspected["available"] or inspected["returncode"] != 0:
            errors.append({
                "path": path.relative_to(TARGET).as_posix(),
                "error": inspected.get("error") or "readelf_failed",
            })
            continue

        output = inspected["stdout"]
        result["inspected_file_count"] += 1

        for pattern, destination in (
            (r"Class:\s*(.+)", classes),
            (r"Machine:\s*(.+)", machines),
            (r"Type:\s*([^\s]+)", elf_types),
        ):
            match = re.search(pattern, output)
            if match:
                destination.add(match.group(1).strip())

        interpreter = re.search(r"Requesting program interpreter:\s*([^\]]+)", output)
        if interpreter:
            interpreters.add(interpreter.group(1).strip())

        for match in re.finditer(r"Shared library:\s*\[([^\]]+)\]", output):
            needed.add(match.group(1).strip())

        # Only "Version needs" represents requirements of this ELF file.
        # Version definition sections describe symbols provided by a library
        # and must not inflate the Runtime's required ABI baseline.
        needs_match = re.search(
            r"Version needs section.*?(?=\nVersion (?:definition|symbols) section|\Z)",
            output,
            flags=re.DOTALL,
        )
        needs_output = needs_match.group(0) if needs_match else ""
        for category, pattern in SYMBOL_VERSION_PATTERNS.items():
            for match in pattern.finditer(needs_output):
                if category == "glibc_private":
                    glibc_private = True
                else:
                    observed_versions[category].add(match.group(1))

    result["inspection_error_count"] = len(errors)
    result["inspection_errors"] = errors[:50]
    result["elf_classes"] = sorted(classes)
    result["elf_machines"] = sorted(machines)
    result["elf_types"] = sorted(elf_types)
    result["interpreter_paths"] = sorted(interpreters)
    result["needed_libraries"] = sorted(needed)
    result["symbol_versions"] = {
        "glibc": {
            "observed": sorted(observed_versions["glibc"], key=numeric_version_key),
            "highest": max_version(observed_versions["glibc"]),
        },
        "glibc_private": glibc_private,
        "glibcxx": {
            "observed": sorted(observed_versions["glibcxx"], key=numeric_version_key),
            "highest": max_version(observed_versions["glibcxx"]),
        },
        "cxxabi": {
            "observed": sorted(observed_versions["cxxabi"], key=numeric_version_key),
            "highest": max_version(observed_versions["cxxabi"]),
        },
        "openssl": {
            "observed": sorted(observed_versions["openssl"], key=numeric_version_key),
            "highest": max_version(observed_versions["openssl"]),
        },
    }
    if errors:
        result["status"] = "partial"
    return result


def discover_runtime_libraries() -> dict[str, list[str]]:
    """Find selected shared-library names in the Runtime target's /usr/lib.

    Keep patterns as explicit key/pattern pairs. This also makes each mapping
    entry independently reviewable and avoids fragile one-line dictionary
    formatting in this ABI-critical inventory.
    """
    lib_root = TARGET / "usr/lib"
    name_patterns = (
        (
            "glibc",
            re.compile(
                r"^(?:libc\.so(?:\..*)?|ld-linux-[^/]+\.so(?:\..*)?)$"
            ),
        ),
        ("openssl", re.compile(r"^lib(?:ssl|crypto)\.so(?:\..*)?$")),
        ("libffi", re.compile(r"^libffi\.so(?:\..*)?$")),
        ("zlib", re.compile(r"^libz\.so(?:\..*)?$")),
        ("sqlite", re.compile(r"^libsqlite3\.so(?:\..*)?$")),
        # These are different ABI components and must not be conflated:
        # libstdc++ is the C++ standard library; libgcc_s is GCC's support
        # and unwinding runtime.
        ("cxx_runtime", re.compile(r"^libstdc\+\+\.so(?:\..*)?$")),
        ("gcc_support_runtime", re.compile(r"^libgcc_s\.so(?:\..*)?$")),
    )
    found = {key: [] for key, _pattern in name_patterns}
    if not lib_root.is_dir():
        return found

    for path in sorted(lib_root.rglob("*")):
        if not path.is_file():
            continue
        for key, pattern in name_patterns:
            if pattern.fullmatch(path.name):
                found[key].append(path.relative_to(TARGET).as_posix())
    return found


def generate_filesystem_manifest() -> tuple[bytes, dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    regular_file_bytes = 0
    entry_counts = {
        "directory": 0,
        "file": 0,
        "symlink": 0,
        "hardlink": 0,
    }

    if not TARBALL.is_file():
        fail(f"Runtime rootfs archive not found: {TARBALL}")

    with tarfile.open(TARBALL, "r:*") as archive:
        for member in archive:
            name = member.name
            if name.startswith("/"):
                fail(f"Absolute path in Runtime archive: {member.name}")

            while name.startswith("./"):
                name = name[2:]
            if "\x00" in name:
                fail(f"Invalid path in Runtime archive: {member.name}")

            raw_parts = [part for part in name.split("/") if part not in ("", ".")]
            if ".." in raw_parts:
                fail(f"Path traversal in Runtime archive: {member.name}")

            name = posixpath.normpath(name).rstrip("/")
            if name in ("", "."):
                continue
            if name == "usr":
                continue
            if not name.startswith("usr/"):
                continue

            relative = name[len("usr/"):]
            if not relative:
                continue

            entry: dict[str, Any] = {
                "path": relative,
                "mode": f"{member.mode:04o}",
                "uid": member.uid,
                "gid": member.gid,
            }

            if member.isdir():
                entry["type"] = "directory"
                entry_counts["directory"] += 1
            elif member.isfile():
                entry["type"] = "file"
                entry["size"] = member.size
                stream = archive.extractfile(member)
                if stream is None:
                    fail(f"Cannot read archive entry: {member.name}")
                digest = hashlib.sha256()
                with stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                entry["sha256"] = digest.hexdigest()
                regular_file_bytes += member.size
                entry_counts["file"] += 1
            elif member.issym():
                entry["type"] = "symlink"
                entry["target"] = member.linkname
                entry_counts["symlink"] += 1
            elif member.islnk():
                entry["type"] = "hardlink"
                entry["target"] = member.linkname
                entry_counts["hardlink"] += 1
            else:
                fail(f"Unsupported /usr archive entry: {member.name}")

            entries.append(entry)

    entries.sort(key=lambda item: item["path"])
    paths = [entry["path"] for entry in entries]
    if len(paths) != len(set(paths)):
        fail("Duplicate paths found in Runtime filesystem archive")

    manifest = {
        "format": 2,
        "root": "/usr",
        "entry_count": len(entries),
        "regular_file_bytes": regular_file_bytes,
        "entries": entries,
    }
    content = json_bytes(manifest)
    summary = {
        "path": str(FILESYSTEM_MANIFEST.relative_to(ROOT)),
        "sha256": sha256_bytes(content),
        "entry_count": len(entries),
        "entry_types": entry_counts,
        "regular_file_bytes": regular_file_bytes,
    }
    return content, summary


def build_identity(filesystem_summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "repository": {
            "path": ".",
            **git_state(ROOT),
        },
        "buildroot": {
            "path": "buildroot",
            **git_state(BUILDROOT),
        },
        "br2_external": {
            "path": "buildroot.external",
            "tree_sha256": tree_sha256(BR2_EXTERNAL),
        },
        "runtime_defconfig": {
            "path": str(DEFCONFIG.relative_to(ROOT)),
            "sha256": sha256_file(DEFCONFIG),
        },
        "runtime_config": {
            "path": str(CONFIG.relative_to(ROOT)),
            "sha256": sha256_file(CONFIG),
        },
        "rootfs_archive": {
            "path": str(TARBALL.relative_to(ROOT)),
            "size": TARBALL.stat().st_size,
            "sha256": sha256_file(TARBALL),
        },
        "filesystem_manifest": filesystem_summary,
    }


def generate_package_manifest(
    build: dict[str, Any],
    packages: dict[str, Any],
    abi_summary: dict[str, Any],
) -> bytes:
    manifest = {
        "format": 2,
        "build": {
            **build,
            "runtime_abi_manifest": abi_summary,
        },
        "packages": packages,
    }
    return json_bytes(manifest)


def generate_abi_manifest(
    *,
    build: dict[str, Any],
    config: dict[str, str | bool],
    packages: dict[str, Any],
    python_info: dict[str, Any],
    elf_info: dict[str, Any],
) -> tuple[bytes, dict[str, Any]]:
    python_config = selected_config(config, ("BR2_PACKAGE_PYTHON3",))
    python_info["python_config_options"] = python_config

    sysconfig_data = python_info.get("sysconfig") or {}
    compiler, target_tuple = discover_cross_compiler(sysconfig_data)
    readelf = discover_readelf(target_tuple)
    # The caller may have performed ELF inspection before the tuple was found.
    if elf_info.get("readelf") is None and readelf is not None:
        elf_info = inspect_elf_files(readelf)

    gcc_version = None
    gcc_dumpmachine = None
    if compiler:
        dumpmachine = run_command([str(compiler), "-dumpmachine"])
        if dumpmachine["available"] and dumpmachine["returncode"] == 0:
            gcc_dumpmachine = dumpmachine["stdout"].splitlines()[0].strip()
            target_tuple = gcc_dumpmachine
        version = run_command([str(compiler), "-dumpfullversion"])
        if version["available"] and version["returncode"] == 0:
            gcc_version = version["stdout"].splitlines()[0].strip()
        if not gcc_version:
            gcc_version = version_from_command(compiler, ["--version"])

    binutils_ld = discover_binutil("ld", target_tuple)
    binutils_readelf = discover_binutil("readelf", target_tuple)
    binutils_version = version_from_command(binutils_ld, ["--version"])
    if not binutils_version:
        binutils_version = version_from_command(binutils_readelf, ["--version"])

    packages_of_interest = {
        "glibc": package_record(
            packages, ("glibc",), expected_type="target"
        ),
        "python": package_record(
            packages, ("python3",), expected_type="target"
        ),
        "openssl": package_record(
            packages, ("libopenssl",), expected_type="target"
        ),
        "libffi": package_record(
            packages, ("libffi",), expected_type="target"
        ),
        "zlib": package_record(
            packages, ("zlib-ng",), expected_type="target"
        ),
        "sqlite": package_record(
            packages, ("sqlite", "sqlite3"), expected_type="target"
        ),
        "gcc_final": package_record(
            packages, ("gcc-final",), expected_type="target"
        ),
        "host_binutils": package_record(
            packages, ("host-binutils",), expected_type="host"
        ),
        "host_python3": package_record(
            packages, ("host-python3",), expected_type="host"
        ),
    }

    runtime_libraries = discover_runtime_libraries()
    native_modules = set(python_info.get("native_extension_modules") or [])

    def dependency_evidence(
        package_key: str,
        library_key: str,
        modules: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        """Report package selection separately from installed target evidence."""
        package_selected = packages_of_interest[package_key] is not None
        libraries = runtime_libraries[library_key]
        present_modules = sorted(module for module in modules if module in native_modules)
        runtime_library_detected = bool(libraries)

        if runtime_library_detected and present_modules:
            status = "runtime_library_and_python_module_detected"
        elif runtime_library_detected:
            status = "runtime_library_detected"
        elif present_modules:
            status = "python_module_detected"
        elif package_selected:
            status = "package_selected_only_runtime_not_confirmed"
        else:
            status = "not_detected"

        return {
            "buildroot_package": packages_of_interest[package_key],
            "package_selected": package_selected,
            "runtime_libraries": libraries,
            "runtime_library_detected": runtime_library_detected,
            "python_modules_detected": present_modules,
            "status": status,
        }

    native_dependencies = {
        "openssl": {
            **dependency_evidence("openssl", "openssl", ("_ssl", "_hashlib")),
            "python_ssl_module_present": "_ssl" in native_modules,
            "python_hashlib_module_present": "_hashlib" in native_modules,
        },
        "libffi": {
            **dependency_evidence("libffi", "libffi", ("_ctypes",)),
            "python_ctypes_module_present": "_ctypes" in native_modules,
        },
        "zlib": {
            **dependency_evidence("zlib", "zlib", ("zlib",)),
            "python_zlib_module_present": "zlib" in native_modules,
        },
        "sqlite": {
            **dependency_evidence("sqlite", "sqlite", ("_sqlite3",)),
            "python_sqlite3_module_present": "_sqlite3" in native_modules,
        },
        "gcc_support_runtime": {
            "runtime_libraries": runtime_libraries["gcc_support_runtime"],
            "runtime_library_detected": bool(runtime_libraries["gcc_support_runtime"]),
            "status": (
                "runtime_library_detected"
                if runtime_libraries["gcc_support_runtime"]
                else "not_detected"
            ),
            "note": (
                "libgcc_s is the GCC support/unwinding runtime. Its presence "
                "does not establish that the C++ standard library is installed."
            ),
        },
        "cxx_runtime": {
            "buildroot_toolchain_package": packages_of_interest["gcc_final"],
            "toolchain_cxx_enabled": config.get("BR2_TOOLCHAIN_BUILDROOT_CXX"),
            "runtime_libraries": runtime_libraries["cxx_runtime"],
            "runtime_library_detected": bool(runtime_libraries["cxx_runtime"]),
            "status": (
                "runtime_library_detected"
                if runtime_libraries["cxx_runtime"]
                else "disabled_by_toolchain_configuration_and_not_detected"
                if config.get("BR2_TOOLCHAIN_BUILDROOT_CXX") is False
                else "enabled_in_toolchain_but_runtime_library_not_detected"
                if config.get("BR2_TOOLCHAIN_BUILDROOT_CXX") is True
                else "not_detected_toolchain_configuration_unknown"
            ),
            "note": (
                "Only libstdc++ is classified as the C++ standard library. "
                "The GCC support/unwinding library libgcc_s is reported "
                "separately under gcc_support_runtime. Toolchain configuration "
                "is evidence of C++ support, not proof of an installed runtime."
            ),
        },
    }

    glibc_package = packages_of_interest["glibc"]
    python_package = packages_of_interest["python"]
    python_version = python_package.get("version") if python_package else None
    if not python_version and python_info.get("python_install_dir"):
        python_version = Path(python_info["python_install_dir"]).name.removeprefix("python")

    os_release_path = TARGET / "usr/lib/os-release"
    if not os_release_path.is_file():
        os_release_path = TARGET / "etc/os-release"
    os_release = parse_key_value_file(os_release_path)
    os_release_relative = (
        os_release_path.relative_to(TARGET).as_posix() if os_release_path.is_file() else None
    )

    glibc_version_observed = None
    if glibc_package:
        glibc_version_observed = glibc_package.get("version")

    config_platform_keys = (
        "BR2_ARCH",
        "BR2_aarch64",
        "BR2_cortex_a72",
        "BR2_TOOLCHAIN_BUILDROOT",
        "BR2_TOOLCHAIN_BUILDROOT_GLIBC",
        "BR2_TOOLCHAIN_EXTERNAL",
        "BR2_GCC_VERSION",
        "BR2_GCC_VERSION_",
        "BR2_BINUTILS_VERSION",
        "BR2_BINUTILS_VERSION_",
        "BR2_KERNEL_HEADERS",
        "BR2_TARGET_OPTIMIZATION",
        "BR2_TARGET_LDFLAGS",
        "BR2_ENABLE_LTO",
        "BR2_INSTALL_LIBSTDCPP",
    )
    platform_config = selected_config(config, config_platform_keys)
    optimization_config = {
        key: config[key]
        for key in sorted(config)
        if key in (
            "BR2_TARGET_OPTIMIZATION",
            "BR2_TARGET_LDFLAGS",
            "BR2_ENABLE_LTO",
            "BR2_GCC_ENABLE_LTO",
            "BR2_OPTIMIZE_0",
            "BR2_OPTIMIZE_S",
            "BR2_OPTIMIZE_2",
            "BR2_OPTIMIZE_3",
        )
    }

    elf_machines = elf_info.get("elf_machines", [])
    elf_classes = elf_info.get("elf_classes", [])
    if elf_info.get("inspected_file_count", 0) == 0:
        elf_architecture_check = "unknown"
    elif elf_info.get("inspection_error_count", 0) > 0:
        elf_architecture_check = "partial_inspection_errors_present"
    elif elf_machines == ["AArch64"] and elf_classes == ["ELF64"]:
        elf_architecture_check = "consistent_with_aarch64_contract"
    else:
        elf_architecture_check = "mismatch_or_mixed_inventory"

    manifest = {
        "format": 1,
        "schema": "ovos-runtime-abi",
        "runtime_identity": {
            "id": os_release.get("ID"),
            "version_id": os_release.get("VERSION_ID"),
            "sysext_level": os_release.get("SYSEXT_LEVEL"),
            "os_release_path": os_release_relative,
            "status": "available" if os_release else "not_available",
        },
        "build": build,
        "build_tools": {
            "python": {
                "buildroot_package": packages_of_interest["host_python3"],
                "generator_interpreter": build.get("generator_interpreter"),
                "role": "Native Buildroot host-side Python used during the Runtime build; separate from target CPython and excluded from the target rootfs",
                "target_rootfs_included": False,
            },
            "binutils": {
                "buildroot_package": packages_of_interest["host_binutils"],
                "readelf_path": display_path(binutils_readelf),
            },
        },
        "platform": {
            "architecture": "aarch64" if config.get("BR2_aarch64") is True else config.get("BR2_ARCH"),
            "cpu_baseline": "Cortex-A72" if config.get("BR2_cortex_a72") is True else None,
            "target_gnu_tuple": target_tuple or gcc_dumpmachine,
            "configuration_evidence": platform_config,
            "status": "build_configuration_evidence",
        },
        "toolchain": {
            "type": (
                "Buildroot internal glibc toolchain"
                if config.get("BR2_TOOLCHAIN_BUILDROOT") is True
                else "external or unknown"
            ),
            "compiler": {
                "path": display_path(compiler),
                "version": gcc_version,
                "target": gcc_dumpmachine,
                "status": "available" if compiler else "not_available",
            },
            "binutils": {
                "version_evidence": binutils_version,
                "linker_path": display_path(binutils_ld),
                "readelf_path": display_path(binutils_readelf),
            },
            "optimization_configuration": optimization_config,
            "note": "Only explicitly detected toolchain values are populated; absent values remain null.",
        },
        "libc": {
            "implementation": "glibc" if config.get("BR2_TOOLCHAIN_BUILDROOT_GLIBC") is True else None,
            "buildroot_package": glibc_package,
            "version": glibc_version_observed,
            "runtime_libraries": runtime_libraries["glibc"],
            "dynamic_loader_paths": elf_info.get("interpreter_paths", []),
            "observed_symbol_requirements": elf_info.get("symbol_versions", {}).get("glibc", {}),
            "glibc_private_symbols_observed": (
                elf_info.get("symbol_versions", {}).get("glibc_private")
                if elf_info.get("inspected_file_count", 0) > 0
                else None
            ),
            "symbol_version_policy": "not_defined_in_build_metadata",
        },
        "python": {
            "buildroot_package": python_package,
            "version": python_version,
            "install_dir": python_info.get("python_install_dir"),
            "sysconfig_path": python_info.get("sysconfig_path"),
            "sysconfig_status": python_info.get("sysconfig_status"),
            "sysconfig_error": python_info.get("sysconfig_error"),
            "abi": {
                key: python_info.get("sysconfig", {}).get(key)
                for key in ("SOABI", "EXT_SUFFIX", "MULTIARCH", "ABIFLAGS", "Py_ENABLE_SHARED", "Py_DEBUG", "Py_GIL_DISABLED", "LDLIBRARY", "LIBDIR", "INCLUDEPY")
            },
            "build_configuration": {
                "python_config_options": python_config,
                "sysconfig": python_info.get("sysconfig", {}),
            },
            "native_extensions": {
                "count": python_info.get("native_extension_count", 0),
                "modules": python_info.get("native_extension_modules", []),
                "files": python_info.get("native_extension_files", []),
            },
            "module_presence": {
                module: module in native_modules
                for module in ("_ssl", "_hashlib", "_ctypes", "zlib", "_sqlite3", "_bz2", "_lzma")
            },
        },
        "native_dependencies": native_dependencies,
        "elf": elf_info,
        "wheel_policy": {
            "status": "not_tested_on_aarch64_runtime",
            "required_python_soabi": python_info.get("sysconfig", {}).get("SOABI"),
            "required_extension_suffix": python_info.get("sysconfig", {}).get("EXT_SUFFIX"),
            "generic_manylinux_compatibility": "not_assumed_or_claimed",
            "supported_wheel_tags": None,
            "policy": "Native wheels must match the Runtime CPython ABI and target architecture. Validate wheel tags and native dependencies on an AArch64 execution target before declaring support.",
        },
        "validation": {
            "build_evidence": {
                "runtime_defconfig_present": DEFCONFIG.is_file(),
                "runtime_config_present": CONFIG.is_file(),
                "rootfs_archive_present": TARBALL.is_file(),
                "python_sysconfig_available": python_info.get("sysconfig_status") == "available",
                "elf_inventory_status": elf_info.get("status"),
                "elf_architecture_check": elf_architecture_check,
            },
            "target_runtime_tests": {
                "status": "not_run_by_manifest_generator",
                "execution_target": None,
                "tests": [
                    "Python interpreter startup and version",
                    "standard-library imports",
                    "ssl / ctypes / zlib module loading",
                    "dynamic-loader dependency resolution inside Runtime root",
                    "Python sysconfig and wheel-tag validation on target",
                ],
            },
            "consumer_compatibility_tests": {
                "status": "not_run",
                "consumers": ["OVOS utilities", "ovos-messagebus", "OVOS core"],
                "note": "Consumer application payloads remain outside the Layer 2 Runtime image.",
            },
        },
    }

    content = json_bytes(manifest)
    summary = {
        "path": str(ABI_MANIFEST.relative_to(ROOT)),
        "format": manifest["format"],
        "sha256": sha256_bytes(content),
        "python_version": python_version,
        "python_soabi": python_info.get("sysconfig", {}).get("SOABI"),
        "elf_file_count": elf_info.get("elf_file_count", 0),
        "elf_inspected_file_count": elf_info.get("inspected_file_count", 0),
        "target_runtime_tests": "not_run",
    }
    return content, summary


def validate_generator_interpreter() -> dict[str, Any]:
    """Require the Runtime output's own Buildroot host Python interpreter.

    The project Docker image also provides Debian's Python on PATH. That
    interpreter is not the Buildroot HOST_DIR Python used to cross-build the
    target CPython package. Running this generator with HOST_DIR Python keeps
    the manifest-generation environment tied to the Runtime build output.
    """
    host_root = HOST.resolve()
    executable = Path(sys.executable).resolve()

    try:
        executable.relative_to(host_root)
    except ValueError:
        expected = HOST / "bin/python3.14"
        fail(
            "Wrong Python interpreter for Runtime manifest generation. "
            f"Current interpreter: {sys.executable}. Use the Buildroot Runtime "
            f"host interpreter, for example: {expected}"
        )

    version = run_command([str(executable), "--version"])
    version_text = version["stdout"] if version["available"] else None
    return {
        "executable": display_path(executable),
        "version": version_text,
        "version_status": "available" if version_text else "not_available",
        "role": "Build-time native Python interpreter from this Runtime output's Buildroot HOST_DIR; not part of the target Runtime rootfs",
    }


def main() -> None:
    required_paths = (
        BUILDROOT,
        BR2_EXTERNAL,
        OUTPUT,
        TARGET,
        TARBALL,
        DEFCONFIG,
        CONFIG,
    )
    for path in required_paths:
        if not path.exists():
            fail(f"Required Runtime build path missing: {path}")

    if not BUILDROOT.is_dir():
        fail(f"Buildroot path is not a directory: {BUILDROOT}")
    if not BR2_EXTERNAL.is_dir():
        fail(f"br2-external path is not a directory: {BR2_EXTERNAL}")
    if not TARGET.is_dir():
        fail(f"Runtime target path is not a directory: {TARGET}")

    generator_interpreter = validate_generator_interpreter()

    config = parse_buildroot_config(CONFIG)
    if config.get("BR2_aarch64") is not True:
        fail("Runtime .config does not select BR2_aarch64=y")

    # Generate all content in memory before replacing any previous manifests.
    filesystem_content, filesystem_summary = generate_filesystem_manifest()
    packages = get_buildroot_packages()
    build = build_identity(filesystem_summary)
    build["generator_interpreter"] = generator_interpreter

    python_info = discover_python_installation()
    python_sysconfig = python_info.get("sysconfig") or {}
    compiler, target_tuple = discover_cross_compiler(python_sysconfig)
    readelf = discover_readelf(target_tuple)
    elf_info = inspect_elf_files(readelf)

    abi_content, abi_summary = generate_abi_manifest(
        build=build,
        config=config,
        packages=packages,
        python_info=python_info,
        elf_info=elf_info,
    )
    package_content = generate_package_manifest(build, packages, abi_summary)

    # Write only after filesystem, package and ABI generation all succeeded.
    atomic_write(FILESYSTEM_MANIFEST, filesystem_content)
    atomic_write(ABI_MANIFEST, abi_content)
    atomic_write(PACKAGE_MANIFEST, package_content)

    print("=== OVOS Runtime manifests generated ===")
    print(f"Filesystem: {FILESYSTEM_MANIFEST}")
    print(f"  Entries: {filesystem_summary['entry_count']}")
    print(f"  Types: {filesystem_summary['entry_types']}")
    print(f"  Regular-file bytes: {filesystem_summary['regular_file_bytes']}")
    print(f"  SHA-256: {filesystem_summary['sha256']}")

    print(f"Packages: {PACKAGE_MANIFEST}")
    print(f"  Package entries: {len(packages)}")
    print(f"  Buildroot revision: {git_value(BUILDROOT, 'rev-parse', 'HEAD')}")
    print(f"  Generator Python: {generator_interpreter['version'] or 'unknown'}")
    print(f"  Generator interpreter: {generator_interpreter['executable']}")

    print(f"ABI: {ABI_MANIFEST}")
    print(f"  Python version: {abi_summary['python_version'] or 'unknown'}")
    print(f"  Python SOABI: {abi_summary['python_soabi'] or 'unknown'}")
    print(f"  ELF files: {abi_summary['elf_file_count']} (inspected: {abi_summary['elf_inspected_file_count']})")
    print(f"  SHA-256: {abi_summary['sha256']}")
    print("  AArch64 runtime tests: not run")
    print("Generation completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, tarfile.TarError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
