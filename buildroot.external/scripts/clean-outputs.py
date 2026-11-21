#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Clean OpenVoiceOS Buildroot and Mkosi outputs without deleting source data."""

from __future__ import annotations

import importlib.util
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Iterable, Sequence

PORTABLE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
MKOSI_CLEAN_PLACEHOLDER_OUTPUT = "__ovos_clean_placeholder__"


class CleanError(RuntimeError):
    """Raised when a requested cleanup is invalid or unsafe."""


def load_multi_image(repo_root: Path) -> ModuleType:
    """Load Mkosi image discovery and its ownership-aware generated-file cleanup."""
    module_path = repo_root / "mkosi.hooks/multi-image.py"
    spec = importlib.util.spec_from_file_location("ovos_multi_image_for_clean", module_path)
    if spec is None or spec.loader is None:
        raise CleanError(f"Cannot load Mkosi image helper: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def absolute_path(value: str, repo_root: Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = repo_root / path
    return Path(os.path.abspath(path))


def reject_symlink_components(path: Path, label: str) -> None:
    """Reject symlinks in every existing component of a path."""
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        if current.is_symlink():
            raise CleanError(f"Refusing to use a symlink in {label} path: {current}")


def validate_output_paths(repo_root: Path) -> tuple[Path, Path, Path]:
    """Resolve and constrain the configured generated-output roots."""
    layer1 = absolute_path(
        os.environ.get("LAYER1_OUTPUT", str(repo_root / "buildroot.output")), repo_root
    )
    layer2 = absolute_path(
        os.environ.get("LAYER2_OUTPUT", str(layer1 / "runtime")), repo_root
    )
    mkosi = absolute_path(
        os.environ.get("MKOSI_OUTPUT", str(repo_root / "mkosi.output")), repo_root
    )

    reject_symlink_components(layer1, "Layer 1 output")
    reject_symlink_components(layer2, "Layer 2 output")
    reject_symlink_components(mkosi, "Mkosi output")

    if layer1.name != "buildroot.output":
        raise CleanError(
            f"LAYER1_OUTPUT must name a dedicated 'buildroot.output' directory: {layer1}"
        )
    if layer2.name != "runtime" or layer2.parent != layer1:
        raise CleanError(
            "LAYER2_OUTPUT must be the 'runtime' directory directly below LAYER1_OUTPUT: "
            f"{layer2}"
        )
    if mkosi.name != "mkosi.output" or mkosi.parent != repo_root:
        raise CleanError(
            f"MKOSI_OUTPUT must be the repository's dedicated mkosi.output directory: {mkosi}"
        )

    for label, path in (("Layer 1", layer1), ("Layer 2", layer2), ("Mkosi", mkosi)):
        if path == Path(path.anchor) or path == repo_root or repo_root.is_relative_to(path):
            raise CleanError(f"Refusing unsafe {label} output root: {path}")

    if layer1 == mkosi or layer1.is_relative_to(mkosi) or mkosi.is_relative_to(layer1):
        raise CleanError("Layer 1 and Mkosi output roots must be separate directories")

    return layer1, layer2, mkosi


def ensure_real_directory(path: Path, label: str, *, allow_missing: bool = True) -> bool:
    reject_symlink_components(path, label)
    if path.is_symlink():
        raise CleanError(f"Refusing to clean symlinked {label}: {path}")
    if not path.exists():
        if allow_missing:
            return False
        raise CleanError(f"Required {label} does not exist: {path}")
    if not path.is_dir():
        raise CleanError(f"Expected {label} to be a directory: {path}")
    return True


def ensure_no_mounts(path: Path, label: str) -> None:
    """Refuse recursive changes if the directory contains any mountpoint."""
    if not path.exists():
        return
    if path.is_symlink():
        raise CleanError(f"Refusing to inspect symlinked {label}: {path}")
    if not path.is_dir():
        return

    for current, directories, _files in os.walk(path, topdown=True, followlinks=False):
        current_path = Path(current)
        if current_path.is_mount():
            raise CleanError(
                f"Refusing to clean {label}: mounted filesystem detected at {current_path}"
            )
        directories[:] = [
            name for name in directories if not (current_path / name).is_symlink()
        ]


def remove_tree(path: Path, label: str, *, parent: Path) -> bool:
    """Remove one generated directory after strict parent and mount checks."""
    ensure_real_directory(parent, f"{label} parent")
    if path.parent != parent:
        raise CleanError(f"Internal cleanup path is not a direct child of {parent}: {path}")
    if not ensure_real_directory(path, label):
        return False
    ensure_no_mounts(path, label)
    shutil.rmtree(path)
    print(f"Removed {path}")
    return True


def clear_directory(
    path: Path,
    label: str,
    *,
    preserve: Iterable[str] = (),
    create: bool = False,
) -> None:
    """Clear generated cache contents but retain the directory and named children."""
    preserved = set(preserve)
    if not ensure_real_directory(path, label):
        if not create:
            return
        path.mkdir(parents=True)
    ensure_no_mounts(path, label)

    for child in sorted(path.iterdir(), key=lambda item: item.name):
        if child.name in preserved:
            if child.is_symlink() or not child.is_dir():
                raise CleanError(
                    f"Expected preserved {label} entry to be a real directory: {child}"
                )
            continue
        if child.is_dir() and not child.is_symlink():
            ensure_no_mounts(child, label)
            shutil.rmtree(child)
        else:
            child.unlink()
        print(f"Cleared {child}")


def preflight_buildroot_clean(
    output: Path, label: str, *, extra_paths: Iterable[Path] = ()
) -> None:
    """Refuse Buildroot clean if any directory it will recursively remove is mounted."""
    if not ensure_real_directory(output, f"{label} Buildroot output"):
        return

    candidates = [
        output / name
        for name in (
            "target",
            "images",
            "host",
            "build",
            "staging",
            "legal-info",
            "graphs",
            "per-package",
        )
    ]
    candidates.extend(extra_paths)
    for candidate in candidates:
        # Buildroot removes compatibility symlinks themselves; rm -rf does not
        # follow them. Inspect only real directories.
        if candidate.is_symlink() or not candidate.exists() or not candidate.is_dir():
            continue
        ensure_no_mounts(candidate, f"{label} Buildroot clean target {candidate}")


def run_buildroot_clean(
    buildroot: Path,
    external: Path,
    output: Path,
    *,
    overrides: dict[str, Path] | None = None,
) -> None:
    """Run Buildroot's official clean target, never distclean."""
    if not output.exists():
        print(f"Already clean (no Buildroot output): {output}")
        return
    ensure_real_directory(output, "Buildroot output")

    arguments = [
        "make",
        "-C",
        str(buildroot),
        f"O={output}",
        f"BR2_EXTERNAL={external}",
    ]
    if overrides:
        make_overrides = dict(overrides)
        make_overrides["O"] = output
        make_overrides["BR2_EXTERNAL"] = external
        for name, value in make_overrides.items():
            arguments.append(f"{name}={value}")
        # Buildroot may restart make to establish its required umask/canonical paths.
        # Preserve the Layer 3 path overrides across that recursive invocation.
        extra_makeargs = " ".join(
            f"{name}={shlex.quote(str(value))}"
            for name, value in make_overrides.items()
        )
        arguments.append(f"EXTRAMAKEARGS={extra_makeargs}")

    arguments.append("clean")
    print(f"\n=== Buildroot clean: {output} ===", flush=True)
    subprocess.run(arguments, check=True)

def preflight_mkosi_clean(mkosi_binary: Path, mkosi_output: Path) -> bool:
    """Validate Mkosi's output and executable before delegating its native clean."""
    if not ensure_real_directory(mkosi_output, "Mkosi output"):
        return False
    ensure_no_mounts(mkosi_output, "Mkosi output")

    reject_symlink_components(mkosi_binary, "Mkosi binary")
    if not mkosi_binary.is_file():
        raise CleanError(
            f"Cannot delegate Mkosi cleanup; executable not found: {mkosi_binary}"
        )
    if not os.access(mkosi_binary, os.X_OK):
        raise CleanError(
            f"Cannot delegate Mkosi cleanup; executable is not executable: {mkosi_binary}"
        )
    return True


def run_mkosi_clean(mkosi_binary: Path, repo_root: Path) -> None:
    """Run Mkosi's native Host-only clean, excluding all subimages."""
    arguments = [
        str(mkosi_binary),
        f"--directory={repo_root}",
        "--format=disk",
        "--dependency=",
        "clean",
    ]
    print(f"\n=== Mkosi Host clean: {repo_root} ===", flush=True)
    subprocess.run(arguments, check=True, cwd=repo_root)


def preflight_mkosi_placeholder_output(mkosi_output: Path) -> None:
    """Ensure the temporary main-image output name cannot match user data."""
    for path in mkosi_output.glob(f"{MKOSI_CLEAN_PLACEHOLDER_OUTPUT}*"):
        raise CleanError(
            "Reserved Mkosi clean placeholder already exists; refusing scoped cleanup: "
            f"{path}"
        )


def run_mkosi_clean_subimages(
    mkosi_binary: Path,
    repo_root: Path,
    image_names: Iterable[str],
) -> None:
    """Clean selected Mkosi subimages without selecting the real Host output.

    Mkosi always includes the main image in its clean operation. Output= is a
    per-image setting, so assigning a reserved placeholder here redirects only
    the main image's output paths while each selected subimage retains its own
    configured output name. Dependencies= limits the subimages to the requested
    set and their declared Mkosi dependencies.
    """
    selected = sorted(set(image_names))
    if not selected:
        raise CleanError("Cannot run a scoped Mkosi clean without selecting any subimages")
    for name in selected:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+~_-]*", name):
            raise CleanError(f"Invalid Mkosi subimage name: {name!r}")

    arguments = [
        str(mkosi_binary),
        f"--directory={repo_root}",
        f"--output={MKOSI_CLEAN_PLACEHOLDER_OUTPUT}",
        f"--dependency={','.join(selected)}",
        "--initrd=",
        "clean",
    ]
    print(
        f"\n=== Mkosi subimage clean ({', '.join(selected)}): {repo_root} ===",
        flush=True,
    )
    subprocess.run(arguments, check=True, cwd=repo_root)


def runtime_mkosi_image_names(specs: Sequence[object]) -> list[str]:
    """Select the Runtime Portable and Mkosi images backed by Layer 3 portables."""
    runtime_specs = [
        spec for spec in specs if getattr(spec, "output_format", None) == "portable"
    ]
    if len(runtime_specs) != 1:
        raise CleanError(
            "Expected exactly one configured Runtime Portable; "
            f"found {len(runtime_specs)}"
        )

    layer3_specs = [spec for spec in specs if getattr(spec, "buildroot_portable", None)]
    return [runtime_specs[0].image_dir.name, *(spec.image_dir.name for spec in layer3_specs)]


def run_mkosi_clean_runtime(
    mkosi_binary: Path,
    repo_root: Path,
    image_names: Sequence[str],
) -> None:
    """Clean the Runtime Portable and selected Layer 3 subimages."""
    run_mkosi_clean_subimages(mkosi_binary, repo_root, image_names)


def layer3_paths(output_root: Path, slug: str) -> tuple[Path, Path]:
    portables_root = output_root / "portables"
    return (
        portables_root / slug,
        portables_root / "_overlay-workspaces" / slug,
    )


def validate_overlay_work_directory(path: Path, label: str) -> None:
    """Validate the outer OverlayFS work directory without touching work/work.

    The kernel owns the nested ``work/work`` directory and may keep a reusable
    whiteout there between mounts. Mirror layer3-build.sh: only validate that
    this entry is a real directory, and never walk, clear or remove its contents.
    """
    if not ensure_real_directory(path, label):
        return
    if path.is_mount():
        raise CleanError(f"Refusing to clean mounted {label}: {path}")

    for child in path.iterdir():
        if child.name != "work":
            raise CleanError(f"Unexpected entry in {label}: {child}")
        if child.is_symlink() or not child.is_dir():
            raise CleanError(f"Invalid kernel-owned OverlayFS work entry: {child}")


def validate_layer3_workspace(workspace: Path) -> dict[str, Path] | None:
    """Validate unmounted OverlayFS paths and return the three persistent views."""
    if not ensure_real_directory(workspace, "Layer 3 OverlayFS workspace"):
        return None

    views: dict[str, Path] = {}
    for name in ("build", "per-package", "host"):
        view = workspace / name
        if not ensure_real_directory(view, f"Layer 3 {name} view"):
            views[name] = view
            continue
        for child_name in ("upper", "work", "merged"):
            child = view / child_name
            if child_name == "work":
                validate_overlay_work_directory(child, f"Layer 3 {name}/work")
            elif child.exists() or child.is_symlink():
                ensure_real_directory(child, f"Layer 3 {name}/{child_name}")
                ensure_no_mounts(child, f"Layer 3 {name}/{child_name}")
        views[name] = view
    return views


def layer3_config_directory(output: Path, views: dict[str, Path]) -> Path:
    """Resolve the persistent Buildroot Kconfig directory without guessing paths."""
    build_upper = views["build"] / "upper"
    config_upper = build_upper / "buildroot-config"
    config_file = config_upper / ".config"
    output_config = output / ".config"

    if output_config.is_symlink():
        if not config_file.is_file() or output_config.resolve() != config_file.resolve():
            raise CleanError(
                f"Layer 3 .config does not point to its persistent Kconfig: {output_config}"
            )
        return config_upper
    if output_config.exists():
        if not output_config.is_file():
            raise CleanError(f"Unexpected Layer 3 .config path: {output_config}")
        # Preserve and use the legacy regular .config until the next Layer 3 build migrates it.
        return output
    if config_file.is_file():
        return config_upper
    return output


def clean_one_layer3(
    *,
    buildroot: Path,
    external: Path,
    output_root: Path,
    slug: str,
) -> None:
    output, workspace = layer3_paths(output_root, slug)
    ensure_real_directory(output, f"Layer 3 output for {slug}")
    views = validate_layer3_workspace(workspace)

    if output.exists():
        if views is None:
            # Legacy Layer 3 output without the current OverlayFS workspace.
            # Force every Buildroot path back inside this portable's O= tree.
            # Existing host/staging symlinks are unlinked by Buildroot clean,
            # never followed, so a shared Layer 2 lowerdir is not modified.
            overrides = {
                "CONFIG_DIR": output,
                "BUILD_DIR": output / "build",
                "PER_PACKAGE_DIR": output / "per-package",
                "BR2_HOST_DIR": output / "host",
            }
        else:
            build_view = views["build"]
            ppd_view = views["per-package"]
            host_view = views["host"]
            overrides = {
                "CONFIG_DIR": layer3_config_directory(output, views),
                "BUILD_DIR": build_view / "merged",
                "PER_PACKAGE_DIR": ppd_view / "merged",
                "BR2_HOST_DIR": host_view / "merged",
            }
        run_buildroot_clean(buildroot, external, output, overrides=overrides)

    if views is None:
        return

    # The Kconfig directory is durable Layer 3 configuration state. Clear only
    # package/build caches and preserve that directory, its snapshots and the
    # fingerprint files kept in the Layer 3 O= directory.
    build_upper = views["build"] / "upper"
    clear_directory(build_upper, f"Layer 3 {slug} build upper", preserve={"buildroot-config"})
    for name in ("per-package", "host"):
        clear_directory(views[name] / "upper", f"Layer 3 {slug} {name} upper")

    # The kernel owns each OverlayFS work/work directory. Keep it intact; the
    # next mount will reuse or recreate its internal state. Only empty the
    # outer merged mountpoints after Buildroot clean has removed their contents.
    for name in ("build", "per-package", "host"):
        merged = views[name] / "merged"
        clear_directory(
            merged,
            f"Layer 3 {slug} {name}/merged",
            create=True,
        )


def directory_children(path: Path, label: str) -> list[Path]:
    if not ensure_real_directory(path, label):
        return []
    children: list[Path] = []
    for child in sorted(path.iterdir(), key=lambda item: item.name):
        if child.is_symlink():
            raise CleanError(f"Refusing to process symlink in {label}: {child}")
        if child.is_dir():
            children.append(child)
        else:
            print(f"Preserving unrelated file in {label}: {child}")
    return children


def discover_layer3_slugs(output_root: Path) -> set[str]:
    portables_root = output_root / "portables"
    if not ensure_real_directory(portables_root, "Layer 3 outputs root"):
        return set()

    slugs: set[str] = set()
    for child in directory_children(portables_root, "Layer 3 outputs root"):
        if child.name not in {"_overlay-workspaces", "_payloads"}:
            slugs.add(child.name)

    workspace_root = portables_root / "_overlay-workspaces"
    for child in directory_children(workspace_root, "Layer 3 workspace root"):
        slugs.add(child.name)
    return slugs


def remove_payloads(
    output_root: Path,
    *,
    image_ids: Iterable[str] | None,
) -> None:
    payload_root = output_root / "portables" / "_payloads"
    if not ensure_real_directory(payload_root, "Layer 3 payload root"):
        return

    if image_ids is None:
        targets = directory_children(payload_root, "Layer 3 payload root")
    else:
        targets = []
        for image_id in sorted(set(image_ids)):
            target = payload_root / image_id
            if target.exists() or target.is_symlink():
                targets.append(target)

    for target in targets:
        remove_tree(target, "Layer 3 payload", parent=payload_root)


def known_portables(repo_root: Path, specs: Sequence[object], output_root: Path) -> set[str]:
    identifiers = {
        spec.buildroot_portable
        for spec in specs
        if getattr(spec, "buildroot_portable", None)
    }
    config_dir = repo_root / "buildroot.external/configs/portables"
    if config_dir.is_dir() and not config_dir.is_symlink():
        identifiers.update(
            path.name[: -len("_defconfig")]
            for path in config_dir.glob("*_defconfig")
            if path.is_file() and not path.is_symlink()
        )
    identifiers.update(slug.replace("-", "_") for slug in discover_layer3_slugs(output_root))
    return identifiers


def preflight_payloads(output_root: Path, image_ids: Iterable[str] | None) -> None:
    """Validate every payload target before any Layer 3 output is changed."""
    payload_root = output_root / "portables" / "_payloads"
    if not ensure_real_directory(payload_root, "Layer 3 payload root"):
        return
    if image_ids is None:
        targets = directory_children(payload_root, "Layer 3 payload root")
    else:
        targets = []
        for image_id in sorted(set(image_ids)):
            target = payload_root / image_id
            if target.exists() or target.is_symlink():
                targets.append(target)
    for target in targets:
        ensure_real_directory(target, "Layer 3 payload")
        ensure_no_mounts(target, "Layer 3 payload")


def clean_layer3_outputs(
    *,
    repo_root: Path,
    buildroot: Path,
    external: Path,
    output_root: Path,
    specs: Sequence[object],
    portable: str | None,
) -> None:
    """Clean one/all Layer 3 build caches while preserving Kconfig state."""
    if portable is None:
        slugs = discover_layer3_slugs(output_root)
        image_ids: set[str] | None = None
        print(
            "Layer 3 cleanup: all portable Buildroot outputs, OverlayFS caches and payloads."
        )
    else:
        if portable != "all" and not PORTABLE_RE.fullmatch(portable):
            raise CleanError(f"Invalid portable identifier: {portable!r}")
        if portable == "all":
            slugs = discover_layer3_slugs(output_root)
            image_ids = None
            print(
                "Layer 3 cleanup: all portable Buildroot outputs, OverlayFS caches and payloads."
            )
        else:
            known = known_portables(repo_root, specs, output_root)
            slug = portable.replace("_", "-")
            collisions = sorted(
                item for item in known if item != portable and item.replace("_", "-") == slug
            )
            if collisions:
                raise CleanError(
                    f"Portable slug collision for {portable!r}: also used by {collisions}"
                )
            if portable not in known and slug not in discover_layer3_slugs(output_root):
                raise CleanError(
                    f"Unknown portable {portable!r}; known portables: {', '.join(sorted(known)) or '(none)'}"
                )
            slugs = {slug}
            image_ids = {
                spec.image_id
                for spec in specs
                if getattr(spec, "buildroot_portable", None) == portable
            }
            print(f"Layer 3 cleanup: portable {portable} (output slug: {slug}).")

    # Preflight every target before changing any of them. In particular, an
    # active OverlayFS mount or an unsafe Kconfig link must stop the entire
    # operation before the first portable is cleaned.
    targets: list[tuple[str, Path, Path, dict[str, Path] | None]] = []
    for slug in sorted(slugs):
        output, workspace = layer3_paths(output_root, slug)
        ensure_real_directory(output, f"Layer 3 output for {slug}")
        views = validate_layer3_workspace(workspace)
        if output.exists():
            if views is not None:
                layer3_config_directory(output, views)
                extra_paths = (
                    views[name] / "merged" for name in ("build", "per-package", "host")
                )
            else:
                extra_paths = ()
            preflight_buildroot_clean(
                output,
                f"Layer 3 {slug}",
                extra_paths=extra_paths,
            )
        targets.append((slug, output, workspace, views))
    preflight_payloads(output_root, image_ids)

    for slug, _output, _workspace, _views in targets:
        clean_one_layer3(
            buildroot=buildroot,
            external=external,
            output_root=output_root,
            slug=slug,
        )

    remove_payloads(output_root, image_ids=image_ids)


def preflight_generated_artifacts(repo_root: Path, output_root: Path) -> None:
    """Check paths and ownership markers before multi-image cleanup is called."""
    seed_staging = output_root / "seed-staging"
    sysupdate_root = repo_root / "mkosi.host.extra/usr/lib"
    attachment_dropin = (
        repo_root
        / "mkosi.host.extra/usr/lib/systemd/system/ovos-seed-install.service.d/20-portable-attachments.conf"
    )
    for path, label in (
        (seed_staging, "seed staging"),
        (sysupdate_root, "generated sysupdate root"),
        (attachment_dropin, "generated attachment drop-in"),
    ):
        reject_symlink_components(path, label)
        if path.is_symlink():
            raise CleanError(f"Refusing to clean symlinked {label}: {path}")

    if seed_staging.exists() and not seed_staging.is_dir():
        raise CleanError(f"Seed staging is not a directory: {seed_staging}")
    if seed_staging.is_dir():
        ensure_no_mounts(seed_staging, "seed staging")
        for staged_image in seed_staging.iterdir():
            if staged_image.suffix == ".raw" and staged_image.is_symlink():
                raise CleanError(
                    f"Refusing to remove a symlinked staged image: {staged_image}"
                )
    if sysupdate_root.exists() and not sysupdate_root.is_dir():
        raise CleanError(f"Generated sysupdate root is not a directory: {sysupdate_root}")
    if sysupdate_root.is_dir():
        ensure_no_mounts(sysupdate_root, "generated sysupdate root")
        # Validate that all regular transfer files the generator may read are
        # readable before any staged image or transfer is removed.
        for component_dir in sysupdate_root.glob("sysupdate.*.d"):
            if component_dir.is_symlink() or not component_dir.is_dir():
                continue
            for transfer in component_dir.glob("*.transfer"):
                if transfer.is_file() and not transfer.is_symlink():
                    try:
                        transfer.read_text(encoding="utf-8")
                    except (OSError, UnicodeError) as exc:
                        raise CleanError(
                            f"Cannot safely inspect sysupdate transfer {transfer}: {exc}"
                        ) from exc
    if attachment_dropin.is_file():
        try:
            content = attachment_dropin.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise CleanError(
                f"Cannot safely inspect portable attachment drop-in {attachment_dropin}: {exc}"
            ) from exc
        module = load_multi_image(repo_root)
        if module.GENERATED_ATTACHMENT_MARKER not in content:
            raise CleanError(
                "Refusing to clean a user-maintained portable attachment drop-in: "
                f"{attachment_dropin}"
            )



def validate_artifact_file(path: Path, label: str) -> None:
    """Validate one generated image/transfer path without following symlinks."""
    reject_symlink_components(path, label)
    if path.is_symlink():
        raise CleanError(f"Refusing to process symlinked {label}: {path}")
    if path.exists() and not path.is_file():
        raise CleanError(f"Expected {label} to be a regular file: {path}")


def selected_layer3_images(
    specs: Sequence[object], portable: str
) -> list[object]:
    """Return Mkosi images backed by one/all Layer 3 Buildroot portables."""
    return [
        spec for spec in specs
        if getattr(spec, "buildroot_portable", None)
        and (portable == "all" or spec.buildroot_portable == portable)
    ]


def preflight_selected_mkosi_artifacts(
    *,
    repo_root: Path,
    output_root: Path,
    mkosi_output: Path,
    image_specs: Sequence[object],
) -> None:
    """Preflight only Mkosi artefacts that a scoped clean is allowed to remove."""
    if ensure_real_directory(mkosi_output, "Mkosi output") and mkosi_output.is_mount():
        raise CleanError(f"Refusing to clean files in mounted Mkosi output: {mkosi_output}")

    seed_staging = output_root / "seed-staging"
    if ensure_real_directory(seed_staging, "seed staging"):
        if seed_staging.is_mount():
            raise CleanError(f"Refusing to clean files in mounted seed staging: {seed_staging}")

    transfer_root = repo_root / "mkosi.host.extra/usr/lib"
    if transfer_root.exists() or transfer_root.is_symlink():
        ensure_real_directory(transfer_root, "sysupdate transfer root")
        if transfer_root.is_mount():
            raise CleanError(f"Refusing to clean files in mounted sysupdate root: {transfer_root}")

    image_names = {getattr(spec, "output_name") for spec in image_specs}
    components = {getattr(spec, "component") for spec in image_specs}
    for name in sorted(image_names):
        if Path(name).name != name or name in {"", ".", ".."}:
            raise CleanError(f"Unsafe Mkosi output filename: {name!r}")
        validate_artifact_file(mkosi_output / name, "Mkosi image")
        validate_artifact_file(seed_staging / name, "staged seed image")

    for component in sorted(components):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+~_-]*", component):
            raise CleanError(f"Unsafe sysupdate component: {component!r}")
        component_dir = transfer_root / f"sysupdate.{component}.d"
        if component_dir.is_symlink():
            raise CleanError(f"Refusing to process symlinked sysupdate directory: {component_dir}")
        if component_dir.exists():
            ensure_real_directory(component_dir, "sysupdate component directory")
            ensure_no_mounts(component_dir, "sysupdate component directory")
            for transfer in component_dir.glob("*.transfer"):
                validate_artifact_file(transfer, "sysupdate transfer")
                if transfer.is_file():
                    try:
                        transfer.read_text(encoding="utf-8")
                    except (OSError, UnicodeError) as exc:
                        raise CleanError(
                            f"Cannot safely inspect sysupdate transfer {transfer}: {exc}"
                        ) from exc


def remove_regular_artifact(path: Path, label: str) -> None:
    """Remove one preflighted generated file, never a directory or symlink."""
    validate_artifact_file(path, label)
    if path.is_file():
        path.unlink()
        print(f"Removed {path}")


def remove_selected_mkosi_artifacts(
    *,
    repo_root: Path,
    output_root: Path,
    mkosi_output: Path,
    image_specs: Sequence[object],
    generated_transfer_marker: str,
) -> None:
    """Remove only images, staged copies and transfers for selected Layer 3 images."""
    seed_staging = output_root / "seed-staging"
    transfer_root = repo_root / "mkosi.host.extra/usr/lib"

    for spec in image_specs:
        output_name = getattr(spec, "output_name")
        remove_regular_artifact(mkosi_output / output_name, "Mkosi image")
        remove_regular_artifact(seed_staging / output_name, "staged seed image")

    for component in sorted({getattr(spec, "component") for spec in image_specs}):
        component_dir = transfer_root / f"sysupdate.{component}.d"
        if not component_dir.exists():
            continue
        for transfer in sorted(component_dir.glob("*.transfer")):
            if transfer.is_symlink():
                raise CleanError(f"Refusing to process symlinked sysupdate transfer: {transfer}")
            if transfer.is_file() and generated_transfer_marker in transfer.read_text(encoding="utf-8"):
                transfer.unlink()
                print(f"Removed generated sysupdate transfer: {transfer}")
        try:
            component_dir.rmdir()
        except OSError:
            # Keep the directory if it contains user-maintained files.
            pass


def parse_scope(arguments: Sequence[str]) -> tuple[str, str | None]:
    if list(arguments) in (["host"], ["runtime"]):
        return arguments[0], None
    if len(arguments) == 2 and arguments[0] == "portable":
        portable = arguments[1]
        if portable != "all" and not PORTABLE_RE.fullmatch(portable):
            raise CleanError(f"Invalid portable identifier: {portable!r}")
        return "portable", portable
    raise CleanError(
        "Usage: clean-outputs.py [host|runtime|portable <portable-id|all>]"
    )


def preflight_runtime_manifests(layer2_output: Path) -> None:
    """Validate the generated Runtime manifest files before a clean starts."""
    if not ensure_real_directory(layer2_output, "Layer 2 Runtime output"):
        return
    for name in ("packages.json", "usr-files.json", "runtime-abi.json"):
        path = layer2_output / name
        if path.is_symlink():
            raise CleanError(f"Refusing to remove symlinked Runtime manifest: {path}")
        if path.exists() and not path.is_file():
            raise CleanError(f"Expected a regular Runtime manifest: {path}")


def remove_runtime_manifests(layer2_output: Path) -> None:
    """Remove only the three generated Layer 2 manifests, retaining .config/logs."""
    preflight_runtime_manifests(layer2_output)
    if not layer2_output.exists():
        return
    for name in ("packages.json", "usr-files.json", "runtime-abi.json"):
        path = layer2_output / name
        if path.is_file():
            path.unlink()
            print(f"Removed generated Runtime manifest: {path}")


def clean_outputs(arguments: Sequence[str], repo_root: Path) -> None:
    scope, portable = parse_scope(arguments)
    layer1, layer2, mkosi = validate_output_paths(repo_root)
    buildroot = repo_root / "buildroot"
    external = repo_root / "buildroot.external"
    if not (buildroot / "Makefile").is_file():
        raise CleanError(f"Buildroot source tree is not available: {buildroot}")
    if not external.is_dir():
        raise CleanError(f"Buildroot external tree is not available: {external}")

    if scope == "host":
        mkosi_binary = layer1 / "host/bin/mkosi"
        preflight_buildroot_clean(layer1, "Layer 1 Host")
        if preflight_mkosi_clean(mkosi_binary, mkosi):
            # Mkosi must run first: Buildroot clean removes its host/bin/mkosi.
            # An empty dependency list prevents Mkosi's default subimage cleanup.
            run_mkosi_clean(mkosi_binary, repo_root)
        run_buildroot_clean(buildroot, external, layer1)

    elif scope == "portable":
        module = load_multi_image(repo_root)
        assert portable is not None
        specs = module.discover_images(repo_root)
        image_specs = selected_layer3_images(specs, portable)
        preflight_selected_mkosi_artifacts(
            repo_root=repo_root,
            output_root=layer1,
            mkosi_output=mkosi,
            image_specs=image_specs,
        )
        clean_layer3_outputs(
            repo_root=repo_root,
            buildroot=buildroot,
            external=external,
            output_root=layer1,
            specs=specs,
            portable=portable,
        )
        remove_selected_mkosi_artifacts(
            repo_root=repo_root,
            output_root=layer1,
            mkosi_output=mkosi,
            image_specs=image_specs,
            generated_transfer_marker=module.GENERATED_TRANSFER_MARKER,
        )

    elif scope == "runtime":
        module = load_multi_image(repo_root)
        try:
            specs = module.discover_images(repo_root)
        except RuntimeError as exc:
            raise CleanError(f"Cannot discover Mkosi subimages: {exc}") from exc
        runtime_image_names = runtime_mkosi_image_names(specs)
        mkosi_binary = layer1 / "host/bin/mkosi"
        mkosi_available = preflight_mkosi_clean(mkosi_binary, mkosi)
        if mkosi_available:
            # Mkosi visits its main image during clean. Redirect that pass so
            # the Host image is not touched by this Runtime-only operation.
            preflight_mkosi_placeholder_output(mkosi)
        preflight_generated_artifacts(repo_root, layer1)
        preflight_runtime_manifests(layer2)
        preflight_buildroot_clean(layer2, "Layer 2 Runtime")

        # The Makefile has already completed `clean portable all`. Do not
        # repeat Layer 3 cleanup here: it must happen exactly once, before the
        # shared Layer 2 OverlayFS lowerdirs are cleaned.
        if mkosi_available:
            run_mkosi_clean_runtime(mkosi_binary, repo_root, runtime_image_names)

        os.environ["LAYER1_OUTPUT"] = str(layer1)
        module.clean_generated_artifacts(repo_root)
        run_buildroot_clean(buildroot, external, layer2)
        remove_runtime_manifests(layer2)

    print("\nClean completed. Buildroot .config files and build logs were preserved.")
    if scope == "runtime":
        print(
            "Layer 3 source defconfigs, Mkosi declarations, manifests and overlays were preserved; "
            "generated Kconfig snapshots/fingerprints were retained."
        )
    elif scope == "portable":
        print(
            "Only the selected Layer 3 portable output/cache, declared payload and corresponding "
            "Mkosi image/seed/transfer artefacts were cleaned. Runtime, Host and unrelated "
            "portable images were preserved; Kconfig snapshots/fingerprints were retained."
        )
    elif scope == "host":
        print("Host image artifacts were delegated to Mkosi; only the Layer 1 Buildroot output was cleaned by Buildroot.")


def main(argv: Sequence[str]) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    clean_outputs(argv[1:], repo_root)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv))
    except (CleanError, OSError, UnicodeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
