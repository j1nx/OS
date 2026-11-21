from __future__ import annotations

import csv
import importlib.util
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
STAGER_PATH = REPO_ROOT / "buildroot.external/scripts/layer3-stage-payload.py"
MULTI_IMAGE_PATH = REPO_ROOT / "mkosi.hooks/multi-image.py"


def load_module(path: Path, name: str):
    import sys

    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


STAGER = load_module(STAGER_PATH, "layer3_stage_payload")
MULTI_IMAGE = load_module(MULTI_IMAGE_PATH, "multi_image")


class PayloadStagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ovos-layer3-stager-test-")
        self.root = Path(self.temporary.name) / "repo"
        self.output = Path(self.temporary.name) / "output"
        self.root.mkdir()
        self.output.mkdir()
        self.portable_id = "demo_portable"
        self.portable_slug = "demo-portable"
        self.overlay = self.output / "portables/_overlay-workspaces" / self.portable_slug
        self.build_upper = self.overlay / "build/upper"
        self.ppd_upper = self.overlay / "per-package/upper"
        self.build_upper.mkdir(parents=True)
        self.ppd_upper.mkdir(parents=True)
        (self.root / "buildroot").mkdir()
        (self.root / "buildroot/Makefile").write_text("# Buildroot test fixture\n")
        (self.root / "buildroot.external").mkdir()
        self.layer2_output = self.output / "runtime"
        self.layer3_output = self.output / "portables/demo-portable"
        for output in (self.layer2_output, self.layer3_output):
            output.mkdir()
            (output / ".config").write_text("# test config\n")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def add_package(
        self,
        name: str,
        files: dict[str, bytes | str],
        symlinks: dict[str, str] | None = None,
    ) -> Path:
        target = self.ppd_upper / name / "target"
        target.mkdir(parents=True)
        owned_paths: list[str] = []
        for relative, content in files.items():
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content if isinstance(content, bytes) else content.encode())
            owned_paths.append(relative)
        for relative, link_target in (symlinks or {}).items():
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(link_target)
            owned_paths.append(relative)

        package_build = self.build_upper / f"{name}-1.0"
        package_build.mkdir(parents=True)
        lines = [f"{name},./{path}" for path in sorted(owned_paths)]
        (package_build / ".files-list.txt").write_text("\n".join(lines) + "\n")
        return target

    def add_repository_file(self, relative: str, content: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def write_manifest(self, document: dict) -> Path:
        path = self.root / "mkosi.images/demo-image/payload.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document, indent=2) + "\n")
        return path

    def make_stager(
        self,
        manifest: Path,
        image_id: str = "demo-image",
        version: str = "1.2.3",
        layer2_packages: set[str] | None = None,
        layer3_packages: set[str] | None = None,
    ):
        if layer3_packages is None:
            layer3_packages = {path.name for path in self.ppd_upper.iterdir() if path.is_dir()}
        if layer2_packages is None:
            layer2_packages = set()

        def package_info(names: set[str]) -> dict:
            return {
                name: {"type": "target", "virtual": False, "install_target": True}
                for name in sorted(names)
            }

        def show_info(command, **kwargs):
            output = next(arg[2:] for arg in command if arg.startswith("O="))
            names = layer2_packages if Path(output) == self.layer2_output else layer3_packages
            return type("Completed", (), {"stdout": json.dumps(package_info(names)), "stderr": ""})()

        patcher = patch.object(STAGER.subprocess, "run", side_effect=show_info)
        patcher.start()
        self.addCleanup(patcher.stop)
        return STAGER.PayloadStager(
            repo_root=self.root, output_root=self.output, portable_id=self.portable_id,
            image_id=image_id, image_version=version, manifest_path=manifest,
        )

    def test_stages_selected_files_and_rebuilds_record(self) -> None:
        site = "usr/lib/python3.14/site-packages"
        package_files = {
            f"{site}/demo/__init__.py": "VALUE = 1\n",
            f"{site}/demo/extra.py": "NOT_SELECTED = True\n",
            f"{site}/demo/tests/test_demo.py": "def test_demo(): pass\n",
            f"{site}/demo/_speedups.abi3.so": b"binary fixture\x00",
            f"{site}/demo.dist-info/METADATA": "Metadata-Version: 2.1\nName: demo\n",
            f"{site}/demo.dist-info/RECORD": "placeholder\n",
            "usr/bin/demo-cli": "#!/usr/bin/python3\n",
            "usr/share/demo/data.txt": "shared data\n",
        }
        target = self.add_package(
            "python-demo",
            package_files,
            {"usr/share/demo/current": "data.txt"},
        )
        record_path = target / f"{site}/demo.dist-info/RECORD"
        rows = [
            ("demo/__init__.py", "sha256=old", "1"),
            ("demo/extra.py", "sha256=old", "1"),
            ("demo/tests/test_demo.py", "sha256=old", "1"),
            ("demo/_speedups.abi3.so", "sha256=old", "1"),
            ("demo.dist-info/METADATA", "sha256=old", "1"),
            ("demo.dist-info/RECORD", "", ""),
            ("../../../bin/demo-cli", "sha256=old", "1"),
        ]
        with record_path.open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows(rows)

        self.add_repository_file(
            "buildroot.external/overlays/portables/demo/rootfs-overlay/usr/lib/systemd/system/demo.service",
            "[Unit]\nDescription=Demo\n",
        )
        self.add_repository_file(
            (
                "buildroot.external/overlays/portables/demo/rootfs-overlay/usr/lib/"
                "extension-release.d/extension-release.demo.in"
            ),
            "ID=ovos\nVERSION_ID=0\n",
        )
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
                "package_exclusions": {"python-demo": ["**/demo/tests/**"]},
                "files": [
                    {
                        "source": (
                            "buildroot.external/overlays/portables/demo/rootfs-overlay/usr/lib/"
                            "systemd/system/demo.service"
                        ),
                        "destination": "usr/lib/systemd/system/demo.service",
                    }
                ],
                "extension_release": {
                    "template": (
                        "buildroot.external/overlays/portables/demo/rootfs-overlay/usr/lib/"
                        "extension-release.d/extension-release.demo.in"
                    )
                },
            }
        )

        destination = self.make_stager(manifest).run()
        self.assertEqual(destination, self.output / "portables/_payloads/demo-image/rootfs")
        self.assertTrue((destination / f"{site}/demo/__init__.py").is_file())
        self.assertFalse((destination / f"{site}/demo/tests/test_demo.py").exists())
        self.assertTrue((destination / f"{site}/demo/_speedups.abi3.so").is_file())
        self.assertTrue((destination / "usr/bin/demo-cli").is_file())
        self.assertTrue((destination / "usr/lib/systemd/system/demo.service").is_file())
        self.assertTrue(
            (destination / "usr/lib/extension-release.d/extension-release.demo-image_1.2.3").is_file()
        )
        self.assertTrue((destination / "usr/share/demo/current").is_symlink())

        new_record = destination / f"{site}/demo.dist-info/RECORD"
        with new_record.open("r", newline="") as stream:
            generated_rows = list(csv.reader(stream))
        self.assertEqual(len(generated_rows), 6)
        self.assertTrue(any(row[0] == "../../../bin/demo-cli" for row in generated_rows))
        self.assertFalse(any("tests/test_demo.py" in row[0] for row in generated_rows))
        self.assertTrue(
            any(row[0] == "demo.dist-info/RECORD" and row[1:] == ["", ""] for row in generated_rows)
        )

        for relative, hash_field, size_field in generated_rows:
            if relative == "demo.dist-info/RECORD":
                continue
            target_file = destination / site / relative
            self.assertTrue(target_file.is_file())
            self.assertEqual(size_field, str(target_file.stat().st_size))
            self.assertTrue(hash_field.startswith("sha256="))


    def test_multiple_python_distributions_in_one_buildroot_package(self) -> None:
        site = "usr/lib/python3.14/site-packages"
        files = {
            f"{site}/alpha/__init__.py": "alpha = True\n",
            f"{site}/alpha-1.0.dist-info/METADATA": "Name: alpha\n",
            f"{site}/alpha-1.0.dist-info/RECORD": "placeholder\n",
            f"{site}/beta/__init__.py": "beta = True\n",
            f"{site}/beta-2.0.dist-info/METADATA": "Name: beta\n",
            f"{site}/beta-2.0.dist-info/RECORD": "placeholder\n",
        }
        target = self.add_package("python-multi-dist", files)
        for distribution, version in (("alpha", "1.0"), ("beta", "2.0")):
            record = target / f"{site}/{distribution}-{version}.dist-info/RECORD"
            with record.open("w", newline="") as stream:
                csv.writer(stream, lineterminator="\n").writerows(
                    [
                        (f"{distribution}/__init__.py", "sha256=old", "1"),
                        (f"{distribution}-{version}.dist-info/METADATA", "sha256=old", "1"),
                        (f"{distribution}-{version}.dist-info/RECORD", "", ""),
                    ]
                )
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
            }
        )

        destination = self.make_stager(manifest).run()
        for distribution, version in (("alpha", "1.0"), ("beta", "2.0")):
            record = destination / f"{site}/{distribution}-{version}.dist-info/RECORD"
            with record.open("r", newline="") as stream:
                self.assertEqual(len(list(csv.reader(stream))), 3)

    def test_messagebus_tornado_exclusions_preserve_abi3_extension(self) -> None:
        manifest_path = REPO_ROOT / "mkosi.images/ovos-messagebus/payload.json"
        manifest = json.loads(manifest_path.read_text())
        patterns = tuple(manifest["package_exclusions"]["python-tornado"])
        excluded = (
            "usr/lib/python3.14/site-packages/tornado/test/test_ioloop.py",
            "usr/lib/python3.14/site-packages/tornado/__init__.pyi",
            "usr/lib/python3.14/site-packages/tornado/py.typed",
            "usr/lib/python3.14/site-packages/tornado/speedups.pyi",
            "usr/lib/python3.14/site-packages/tornado/testing.py",
        )
        for path in excluded:
            self.assertTrue(STAGER.PayloadStager._is_excluded(path, patterns), path)
        self.assertFalse(
            STAGER.PayloadStager._is_excluded(
                "usr/lib/python3.14/site-packages/tornado/speedups.abi3.so", patterns
            )
        )

    def test_packages_promoted_to_layer2_are_not_staged(self) -> None:
        site = "usr/lib/python3.14/site-packages"
        messagebus_target = self.add_package("python-messagebus", {
            f"{site}/ovos_messagebus/__init__.py": "messagebus = True\n",
            f"{site}/ovos_messagebus.dist-info/METADATA": "Name: ovos-messagebus\n",
            f"{site}/ovos_messagebus.dist-info/RECORD": "",
        })
        with (messagebus_target / f"{site}/ovos_messagebus.dist-info/RECORD").open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows([
                ("ovos_messagebus/__init__.py", "sha256=old", "1"),
                ("ovos_messagebus.dist-info/METADATA", "sha256=old", "1"),
                ("ovos_messagebus.dist-info/RECORD", "", ""),
            ])
        tornado_target = self.add_package("python-tornado", {
            f"{site}/tornado/__init__.py": "tornado = True\n",
            f"{site}/tornado.dist-info/METADATA": "Name: tornado\n",
            f"{site}/tornado.dist-info/RECORD": "",
        })
        with (tornado_target / f"{site}/tornado.dist-info/RECORD").open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows([
                ("tornado/__init__.py", "sha256=old", "1"),
                ("tornado.dist-info/METADATA", "sha256=old", "1"),
                ("tornado.dist-info/RECORD", "", ""),
            ])
        manifest = self.write_manifest({
            "schema": "ovos-layer3-payload",
            "version": 1,
            "package_exclusions": {},
        })
        destination = self.make_stager(
            manifest,
            layer2_packages={"python-tornado"},
            layer3_packages={"python-messagebus", "python-tornado"},
        ).run()
        self.assertTrue((destination / f"{site}/ovos_messagebus/__init__.py").is_file())
        self.assertFalse((destination / f"{site}/tornado/__init__.py").exists())

    def test_layer3_dependency_is_staged_when_not_in_layer2(self) -> None:
        site = "usr/lib/python3.14/site-packages"
        messagebus_target = self.add_package("python-messagebus", {
            f"{site}/ovos_messagebus/__init__.py": "messagebus = True\n",
            f"{site}/ovos_messagebus.dist-info/METADATA": "Name: ovos-messagebus\n",
            f"{site}/ovos_messagebus.dist-info/RECORD": "",
        })
        with (messagebus_target / f"{site}/ovos_messagebus.dist-info/RECORD").open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows([
                ("ovos_messagebus/__init__.py", "sha256=old", "1"),
                ("ovos_messagebus.dist-info/METADATA", "sha256=old", "1"),
                ("ovos_messagebus.dist-info/RECORD", "", ""),
            ])
        tornado_target = self.add_package("python-tornado", {
            f"{site}/tornado/__init__.py": "tornado = True\n",
            f"{site}/tornado.dist-info/METADATA": "Name: tornado\n",
            f"{site}/tornado.dist-info/RECORD": "",
        })
        with (tornado_target / f"{site}/tornado.dist-info/RECORD").open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows([
                ("tornado/__init__.py", "sha256=old", "1"),
                ("tornado.dist-info/METADATA", "sha256=old", "1"),
                ("tornado.dist-info/RECORD", "", ""),
            ])
        manifest = self.write_manifest({
            "schema": "ovos-layer3-payload",
            "version": 1,
            "package_exclusions": {},
        })
        destination = self.make_stager(
            manifest,
            layer2_packages=set(),
            layer3_packages={"python-messagebus", "python-tornado"},
        ).run()
        self.assertTrue((destination / f"{site}/tornado/__init__.py").is_file())

    def test_show_info_host_and_virtual_packages_are_ignored(self) -> None:
        self.add_package("python-demo", {"usr/share/demo/file.txt": "demo"})
        manifest = self.write_manifest({
            "schema": "ovos-layer3-payload",
            "version": 1,
        })
        stager = self.make_stager(manifest)
        info = {
            "host-python": {"type": "host", "virtual": False, "install_target": False},
            "virtual-demo": {"type": "target", "virtual": True},
            "target-demo": {"type": "target", "virtual": False, "install_target": False},
            "python-demo": {"type": "target", "virtual": False, "install_target": True},
        }
        self.assertEqual(
            STAGER._target_install_packages(info, "test"),
            {"python-demo"},
        )

    def test_non_python_package_without_record_is_supported(self) -> None:
        self.add_package("demo-native-data", {"usr/share/demo-native/data.bin": b"data"})
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,

            }
        )
        destination = self.make_stager(manifest).run()
        self.assertEqual((destination / "usr/share/demo-native/data.bin").read_bytes(), b"data")

    def test_required_record_missing_fails_without_publishing(self) -> None:
        self.add_package("python-no-record", {"usr/lib/python3.14/site-packages/no_record.py": "x=1\n"})
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
            }
        )
        with self.assertRaisesRegex(STAGER.StagingError, "requires a Python"):
            self.make_stager(manifest).run()
        self.assertFalse((self.output / "portables/_payloads/demo-image/rootfs").exists())

    def test_package_collision_fails_and_preserves_existing_payload(self) -> None:
        self.add_package("package-one", {"usr/share/shared/file.txt": "one"})
        self.add_package("package-two", {"usr/share/shared/file.txt": "two"})
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
            }
        )
        destination = self.output / "portables/_payloads/demo-image/rootfs"
        destination.mkdir(parents=True)
        (destination / "preserve.txt").write_text("old payload")

        with self.assertRaisesRegex(STAGER.StagingError, "collision"):
            self.make_stager(manifest).run()
        self.assertEqual((destination / "preserve.txt").read_text(), "old payload")
        self.assertEqual(list(destination.parent.glob(".rootfs.backup-*")), [])

    def test_unowned_record_entry_fails_and_keeps_previous_payload(self) -> None:
        site = "usr/lib/python3.14/site-packages"
        files = {
            f"{site}/demo/__init__.py": "x=1\n",
            f"{site}/demo.dist-info/RECORD": "placeholder\n",
        }
        target = self.add_package("python-demo", files)
        record = target / f"{site}/demo.dist-info/RECORD"
        with record.open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows(
                [
                    ("demo/__init__.py", "sha256=old", "4"),
                    ("other.py", "sha256=old", "4"),
                    ("demo.dist-info/RECORD", "", ""),
                ]
            )
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
            }
        )
        destination = self.output / "portables/_payloads/demo-image/rootfs"
        destination.mkdir(parents=True)
        (destination / "preserve.txt").write_text("previous")

        with self.assertRaisesRegex(STAGER.StagingError, "not owned"):
            self.make_stager(manifest).run()
        self.assertEqual((destination / "preserve.txt").read_text(), "previous")

    def test_symlink_escaping_image_root_is_rejected(self) -> None:
        self.add_package(
            "unsafe-links",
            {"usr/share/unsafe/real.txt": "safe"},
            {"usr/share/unsafe/escape": "../../../../etc/passwd"},
        )
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
            }
        )
        destination = self.output / "portables/_payloads/demo-image/rootfs"
        destination.mkdir(parents=True)
        (destination / "preserve.txt").write_text("previous")

        with self.assertRaisesRegex(STAGER.StagingError, "escapes the image root"):
            self.make_stager(manifest).run()
        self.assertEqual((destination / "preserve.txt").read_text(), "previous")

    def test_absolute_symlink_outside_usr_is_rejected(self) -> None:
        self.add_package(
            "absolute-links",
            {"usr/share/unsafe/real.txt": "safe"},
            {"usr/share/unsafe/escape": "/etc/passwd"},
        )
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
            }
        )
        with self.assertRaisesRegex(STAGER.StagingError, "outside /usr"):
            self.make_stager(manifest).run()

    def test_absolute_symlink_within_usr_is_allowed(self) -> None:
        self.add_package(
            "absolute-usr-links",
            {"usr/share/demo/data.txt": "data"},
            {"usr/share/demo/current": "/usr/share/demo/data.txt"},
        )
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
            }
        )
        destination = self.make_stager(manifest).run()
        self.assertTrue((destination / "usr/share/demo/current").is_symlink())
        self.assertEqual(
            os.readlink(destination / "usr/share/demo/current"),
            "/usr/share/demo/data.txt",
        )

    def test_manifest_unknown_fields_are_rejected(self) -> None:
        manifest = self.write_manifest(
            {
                "schema": "ovos-layer3-payload",
                "version": 1,
                "package_exclusions": {"unexpected": 10},
            }
        )
        with self.assertRaisesRegex(STAGER.StagingError, "Package exclusions for unexpected must be an array"):
            self.make_stager(manifest)


class MultiImageManifestDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ovos-multi-image-test-")
        self.root = Path(self.temporary.name) / "repo"
        (self.root / "mkosi.hooks/postoutput").mkdir(parents=True)
        (self.root / "mkosi.hooks/postoutput/stage-seed.py").write_text("# test hook\n")
        (self.root / "mkosi.images/ovos-runtime").mkdir(parents=True)
        (self.root / "mkosi.images/ovos-messagebus").mkdir(parents=True)
        (self.root / "mkosi.images/ovos-runtime/mkosi.version").write_text("0.2.0\n")
        (self.root / "mkosi.images/ovos-messagebus/mkosi.version").write_text("0.2.1\n")
        (self.root / "mkosi.images/ovos-messagebus/payload.json").write_text("{}\n")
        (self.root / "mkosi.images/ovos-runtime/mkosi.conf").write_text(
            "[Output]\nFormat=portable\nImageId=ovos-runtime\n\n"
            "[Build]\nEnvironment=OVOS_SYSUPDATE_COMPONENT=runtime\n\n"
            "[Content]\nBaseTrees=../../buildroot.output/runtime/images/rootfs.tar\n"
            "PostOutputScripts=../../mkosi.hooks/postoutput/stage-seed.py\n"
        )
        (self.root / "mkosi.images/ovos-messagebus/mkosi.conf").write_text(
            "[Output]\nFormat=sysext\nImageId=ovos-messagebus\n\n"
            "[Build]\nEnvironment=OVOS_SYSUPDATE_COMPONENT=messagebus\n"
            "Environment=OVOS_PORTABLE_RUNTIME=ovos-runtime\n"
            "Environment=OVOS_BUILDROOT_PORTABLE=ovos_messagebus\n"
            "Environment=OVOS_BUILDROOT_PAYLOAD_SCRIPT=buildroot.external/scripts/layer3-stage-payload.py\n"
            "Environment=OVOS_BUILDROOT_PAYLOAD_MANIFEST=payload.json\n\n"
            "[Content]\nBaseTrees=../../buildroot.output/portables/_payloads/ovos-messagebus/rootfs\n"
            "PostOutputScripts=../../mkosi.hooks/postoutput/stage-seed.py\n"
        )
        (self.root / "buildroot.external/scripts").mkdir(parents=True)
        (self.root / "buildroot.external/scripts/layer3-stage-payload.py").write_text("# test stager\n")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_manifest_is_resolved_relative_to_image_directory(self) -> None:
        specs = MULTI_IMAGE.discover_images(self.root)
        messagebus = next(spec for spec in specs if spec.image_id == "ovos-messagebus")
        self.assertEqual(
            messagebus.payload_manifest,
            (self.root / "mkosi.images/ovos-messagebus/payload.json").resolve(),
        )
        self.assertEqual(messagebus.buildroot_portable, "ovos_messagebus")


    def test_stager_receives_image_identity_and_manifest(self) -> None:
        repo_root = self.root
        script = repo_root / "buildroot.external/scripts/layer3-stage-payload.py"
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("# fake stager\n")
        manifest = repo_root / "mkosi.images/demo-image/payload.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("{}\n")
        layer2_config = repo_root / "buildroot.output/runtime/.config"
        layer2_config.parent.mkdir(parents=True, exist_ok=True)
        layer2_config.write_text("BR2_PACKAGE_BASE=y\n")
        portable_config = repo_root / "buildroot.external/configs/portables"
        portable_config.mkdir(parents=True, exist_ok=True)
        (portable_config / "demo_portable_defconfig").write_text(
            "BR2_PACKAGE_PORTABLE=y\n"
        )
        buildroot_script = repo_root / "buildroot.external/scripts/layer3-build.sh"
        buildroot_script.write_text("#!/bin/sh\nexit 0\n")
        spec = MULTI_IMAGE.ImageSpec(
            config_path=manifest.parent / "mkosi.conf",
            image_dir=manifest.parent,
            image_id="demo-image",
            image_version="1.2.3",
            output_format="sysext",
            component="demo",
            portable_runtime="ovos-runtime",
            output_name="demo-image_1.2.3.raw",
            base_trees=(),
            buildroot_portable="demo_portable",
            payload_script=script,
            payload_manifest=manifest,
        )
        output_root = repo_root / "buildroot.output"
        with patch.dict(
            os.environ,
            {
                "LAYER1_OUTPUT": str(output_root),
                "LAYER2_OUTPUT": str(output_root / "runtime"),
                "LOG_DIR": str(output_root / "logs"),
                "LAYER3_RECONFIGURE": "0",
            },
        ), patch.object(MULTI_IMAGE.subprocess, "run") as run:
            MULTI_IMAGE.build_layer3_dependencies(repo_root, [spec])

        self.assertEqual(run.call_count, 2)
        stager_environment = run.call_args_list[1].kwargs["env"]
        self.assertEqual(stager_environment["OVOS_BUILDROOT_PORTABLE"], "demo_portable")
        self.assertEqual(stager_environment["OVOS_IMAGE_ID"], "demo-image")
        self.assertEqual(stager_environment["OVOS_IMAGE_VERSION"], "1.2.3")
        self.assertEqual(
            stager_environment["OVOS_BUILDROOT_PAYLOAD_MANIFEST"], str(manifest.resolve())
        )

    def test_partial_payload_declaration_is_rejected(self) -> None:
        config = self.root / "mkosi.images/ovos-messagebus/mkosi.conf"
        contents = config.read_text().replace(
            "Environment=OVOS_BUILDROOT_PAYLOAD_MANIFEST=payload.json\n", ""
        )
        config.write_text(contents)
        with self.assertRaisesRegex(MULTI_IMAGE.BuildError, "must either all be set"):
            MULTI_IMAGE.discover_images(self.root)


class MultiImageCommandDispatchTests(unittest.TestCase):
    def test_build_layer3_command_does_not_prepare_mkosi(self) -> None:
        with (
            patch.object(MULTI_IMAGE, "discover_images", return_value=[]),
            patch.object(MULTI_IMAGE, "build_layer3_dependencies") as build_layer3,
            patch.object(MULTI_IMAGE, "prepare_mkosi") as prepare_mkosi,
        ):
            self.assertEqual(MULTI_IMAGE.main(["multi-image.py", "build-layer3"]), 0)

        build_layer3.assert_called_once()
        prepare_mkosi.assert_not_called()

    def test_prepare_mkosi_command_does_not_build_layer3(self) -> None:
        with (
            patch.object(MULTI_IMAGE, "discover_images", return_value=[]),
            patch.object(MULTI_IMAGE, "prepare_mkosi") as prepare_mkosi,
            patch.object(MULTI_IMAGE, "build_layer3_dependencies") as build_layer3,
        ):
            self.assertEqual(MULTI_IMAGE.main(["multi-image.py", "prepare-mkosi"]), 0)

        prepare_mkosi.assert_called_once()
        build_layer3.assert_not_called()

    def test_combined_prepare_keeps_both_steps(self) -> None:
        repo_root = Path(MULTI_IMAGE.__file__).resolve().parents[1]
        with (
            patch.object(MULTI_IMAGE, "build_layer3_dependencies") as build_layer3,
            patch.object(MULTI_IMAGE, "prepare_mkosi") as prepare_mkosi,
        ):
            MULTI_IMAGE.prepare(repo_root, [])

        build_layer3.assert_called_once_with(repo_root, [])
        prepare_mkosi.assert_called_once_with(repo_root, [])

if __name__ == "__main__":
    unittest.main()
