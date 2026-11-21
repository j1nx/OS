from __future__ import annotations

import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
CLEANER_PATH = REPO_ROOT / "buildroot.external/scripts/clean-outputs.py"


def load_module(path: Path, name: str):
    import sys

    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CLEANER = load_module(CLEANER_PATH, "clean_outputs")


class CleanOutputSelectionTests(unittest.TestCase):
    def test_full_clean_is_orchestrated_by_make_not_the_cleaner(self) -> None:
        for arguments in ([], ["all"]):
            with self.subTest(arguments=arguments):
                with self.assertRaises(CLEANER.CleanError):
                    CLEANER.parse_scope(arguments)

    def test_layer_selectors(self) -> None:
        self.assertEqual(CLEANER.parse_scope(["host"]), ("host", None))
        self.assertEqual(CLEANER.parse_scope(["runtime"]), ("runtime", None))

    def test_portable_selectors(self) -> None:
        self.assertEqual(
            CLEANER.parse_scope(["portable", "ovos_messagebus"]),
            ("portable", "ovos_messagebus"),
        )
        self.assertEqual(
            CLEANER.parse_scope(["portable", "all"]),
            ("portable", "all"),
        )

    def test_invalid_selectors_are_rejected(self) -> None:
        for arguments in (["layer1"], ["portable"], ["portable", "../runtime"], ["host", "all"], ["all"]):
            with self.subTest(arguments=arguments):
                with self.assertRaises(CLEANER.CleanError):
                    CLEANER.parse_scope(arguments)


class BuildrootCleanInvocationTests(unittest.TestCase):
    def test_uses_official_clean_target_and_preserves_recursive_path_overrides(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ovos-clean-command-") as temporary:
            root = Path(temporary)
            buildroot = root / "buildroot"
            external = root / "buildroot.external"
            output = root / "output with spaces"
            buildroot.mkdir()
            external.mkdir()
            output.mkdir()
            overrides = {
                "CONFIG_DIR": root / "config with spaces",
                "BUILD_DIR": root / "build view",
                "PER_PACKAGE_DIR": root / "ppd view",
                "BR2_HOST_DIR": root / "host view",
            }

            with patch.object(CLEANER.subprocess, "run") as run:
                CLEANER.run_buildroot_clean(
                    buildroot, external, output, overrides=overrides
                )

            arguments = run.call_args.args[0]
            self.assertEqual(arguments[-1], "clean")
            self.assertNotIn("distclean", arguments)
            self.assertIn(f"O={output}", arguments)
            extra = next(item for item in arguments if item.startswith("EXTRAMAKEARGS="))
            self.assertIn("CONFIG_DIR='/", extra)
            self.assertIn("BUILD_DIR='/", extra)
            self.assertIn("PER_PACKAGE_DIR='/", extra)
            self.assertIn("BR2_HOST_DIR='/", extra)
            run.assert_called_once_with(arguments, check=True)


class MkosiCleanInvocationTests(unittest.TestCase):
    def test_uses_host_disk_profile_and_excludes_all_subimages(self) -> None:
        repo_root = Path("/tmp/ovos-repository")
        mkosi_binary = Path("/tmp/buildroot.output/host/bin/mkosi")
        expected = [
            str(mkosi_binary),
            f"--directory={repo_root}",
            "--format=disk",
            "--dependency=",
            "clean",
        ]

        with patch.object(CLEANER.subprocess, "run") as run:
            CLEANER.run_mkosi_clean(mkosi_binary, repo_root)

        run.assert_called_once_with(expected, check=True, cwd=repo_root)

    def test_selected_subimage_clean_uses_placeholder_for_main_image(self) -> None:
        repo_root = Path("/tmp/ovos-repository")
        mkosi_binary = Path("/tmp/buildroot.output/host/bin/mkosi")
        expected = [
            str(mkosi_binary),
            f"--directory={repo_root}",
            f"--output={CLEANER.MKOSI_CLEAN_PLACEHOLDER_OUTPUT}",
            "--dependency=ovos-messagebus,ovos-runtime",
            "--initrd=",
            "clean",
        ]

        with patch.object(CLEANER.subprocess, "run") as run:
            CLEANER.run_mkosi_clean_subimages(
                mkosi_binary,
                repo_root,
                ["ovos-runtime", "ovos-messagebus", "ovos-runtime"],
            )

        run.assert_called_once_with(expected, check=True, cwd=repo_root)

    def test_scoped_subimage_clean_rejects_empty_or_invalid_selection(self) -> None:
        with self.assertRaises(CLEANER.CleanError):
            CLEANER.run_mkosi_clean_subimages(Path("/mkosi"), Path("/repo"), [])
        with self.assertRaises(CLEANER.CleanError):
            CLEANER.run_mkosi_clean_subimages(
                Path("/mkosi"), Path("/repo"), ["../host"]
            )

    def test_runtime_clean_selects_runtime_and_layer3_images_only(self) -> None:
        repo_root = Path("/tmp/ovos-repository")
        mkosi_binary = Path("/tmp/buildroot.output/host/bin/mkosi")
        specs = [
            SimpleNamespace(
                image_dir=Path("/repo/mkosi.images/ovos-runtime"),
                output_format="portable",
                buildroot_portable=None,
            ),
            SimpleNamespace(
                image_dir=Path("/repo/mkosi.images/ovos-messagebus"),
                output_format="sysext",
                buildroot_portable="ovos_messagebus",
            ),
            SimpleNamespace(
                image_dir=Path("/repo/mkosi.images/unrelated-image"),
                output_format="sysext",
                buildroot_portable=None,
            ),
        ]

        selected = CLEANER.runtime_mkosi_image_names(specs)
        self.assertEqual(selected, ["ovos-runtime", "ovos-messagebus"])

        with patch.object(CLEANER, "run_mkosi_clean_subimages") as run:
            CLEANER.run_mkosi_clean_runtime(mkosi_binary, repo_root, selected)

        run.assert_called_once_with(mkosi_binary, repo_root, selected)

    def test_runtime_clean_requires_exactly_one_runtime_portable(self) -> None:
        with self.assertRaises(CLEANER.CleanError):
            CLEANER.runtime_mkosi_image_names([])

class Layer3CleanupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ovos-clean-test-")
        self.root = Path(self.temporary.name) / "repo"
        self.output_root = self.root / "buildroot.output"
        self.buildroot = self.root / "buildroot"
        self.external = self.root / "buildroot.external"
        self.buildroot.mkdir(parents=True)
        self.external.mkdir(parents=True)
        (self.buildroot / "Makefile").write_text("# fake Buildroot for unit tests\n")
        (self.external / "configs/portables").mkdir(parents=True)
        (self.external / "configs/portables/demo_portable_defconfig").write_text(
            "BR2_PACKAGE_DEMO=y\n"
        )
        self.output_root.mkdir()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def add_portable(self, slug: str, image_id: str) -> tuple[Path, Path]:
        output = self.output_root / "portables" / slug
        workspace = self.output_root / "portables/_overlay-workspaces" / slug
        config_dir = workspace / "build/upper/buildroot-config"
        config_dir.mkdir(parents=True)
        (config_dir / ".config").write_text("BR2_PER_PACKAGE_DIRECTORIES=y\n")
        (workspace / "build/upper/python-demo-1").mkdir()
        (workspace / "build/upper/python-demo-1/build.log").write_text("cache\n")
        for view in ("build", "per-package", "host"):
            for directory in ("upper", "work", "merged"):
                path = workspace / view / directory
                path.mkdir(parents=True, exist_ok=True)
                if directory == "upper" and view != "build":
                    (path / "cached-file").write_text("cache\n")
                elif directory == "work":
                    kernel_work = path / "work"
                    kernel_work.mkdir()
                    (kernel_work / "old-work-state").write_text("kernel state\n")
                elif directory == "merged":
                    (path / "stale-merged-file").write_text("stale\n")

        output.mkdir(parents=True)
        (output / ".config.before-overlay").write_text("snapshot\n")
        (output / ".layer3-config-input.sha256").write_text("fingerprint\n")
        (output / ".config").symlink_to(config_dir / ".config")
        (output / "images").mkdir()
        (output / "images/rootfs.tar").write_text("generated rootfs\n")
        (output / "target").mkdir()
        (output / "target/generated").write_text("target\n")
        (output / "host").symlink_to(workspace / "host/merged")
        (output / "staging").symlink_to(workspace / "host/merged/staging")

        payload = self.output_root / "portables/_payloads" / image_id
        (payload / "rootfs/usr/bin").mkdir(parents=True)
        (payload / "rootfs/usr/bin/demo").write_text("payload\n")
        return output, workspace

    @staticmethod
    def simulate_buildroot_clean(_buildroot, _external, output, *, overrides=None) -> None:
        # Simulate the pinned Buildroot clean target's output-root removals.
        for name in ("target", "images", "legal-info", "graphs", "per-package"):
            path = output / name
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            elif path.is_symlink():
                path.unlink()
        for name in ("host", "staging"):
            path = output / name
            if path.is_symlink() or path.is_file():
                path.unlink()

    def test_single_portable_clean_preserves_other_portables_and_kconfig(self) -> None:
        selected_output, selected_workspace = self.add_portable("demo-portable", "demo-image")
        other_output, other_workspace = self.add_portable("other-portable", "other-image")
        specs = [
            SimpleNamespace(buildroot_portable="demo_portable", image_id="demo-image"),
            SimpleNamespace(buildroot_portable="other_portable", image_id="other-image"),
        ]

        with patch.object(CLEANER, "run_buildroot_clean", side_effect=self.simulate_buildroot_clean):
            CLEANER.clean_layer3_outputs(
                repo_root=self.root,
                buildroot=self.buildroot,
                external=self.external,
                output_root=self.output_root,
                specs=specs,
                portable="demo_portable",
            )

        self.assertTrue((selected_output / ".config").is_symlink())
        self.assertTrue((selected_output / ".config.before-overlay").is_file())
        self.assertEqual(
            (selected_output / ".layer3-config-input.sha256").read_text(), "fingerprint\n"
        )
        self.assertTrue((selected_workspace / "build/upper/buildroot-config/.config").is_file())
        self.assertFalse((selected_workspace / "build/upper/python-demo-1").exists())
        self.assertFalse((selected_workspace / "per-package/upper/cached-file").exists())
        self.assertFalse((selected_workspace / "host/upper/cached-file").exists())
        self.assertEqual(
            (selected_workspace / "build/work/work/old-work-state").read_text(),
            "kernel state\n",
        )
        self.assertEqual(list((selected_workspace / "build/merged").iterdir()), [])
        self.assertFalse((selected_output / "images").exists())
        self.assertFalse((self.output_root / "portables/_payloads/demo-image").exists())

        self.assertTrue((other_output / "images/rootfs.tar").is_file())
        self.assertTrue((other_workspace / "build/upper/python-demo-1").is_dir())
        self.assertTrue((self.output_root / "portables/_payloads/other-image/rootfs/usr/bin/demo").is_file())

    def test_all_portables_clean_resets_each_workspace_and_payload(self) -> None:
        first_output, first_workspace = self.add_portable("demo-portable", "demo-image")
        second_output, second_workspace = self.add_portable("other-portable", "other-image")

        with patch.object(CLEANER, "run_buildroot_clean", side_effect=self.simulate_buildroot_clean):
            CLEANER.clean_layer3_outputs(
                repo_root=self.root,
                buildroot=self.buildroot,
                external=self.external,
                output_root=self.output_root,
                specs=[],
                portable=None,
            )

        for output, workspace in ((first_output, first_workspace), (second_output, second_workspace)):
            self.assertTrue((output / ".config").is_symlink())
            self.assertTrue((workspace / "build/upper/buildroot-config/.config").is_file())
            self.assertFalse((workspace / "build/upper/python-demo-1").exists())
            self.assertFalse((output / "images").exists())
        self.assertFalse((self.output_root / "portables/_payloads/demo-image").exists())
        self.assertFalse((self.output_root / "portables/_payloads/other-image").exists())


    def test_runtime_clean_preserves_layer3_outputs_and_cleans_runtime_only(self) -> None:
        layer1_config = self.output_root / ".config"
        layer1_config.write_text("host config\n")
        layer2_output = self.output_root / "runtime"
        layer2_output.mkdir()
        (layer2_output / ".config").write_text("runtime config\n")
        (layer2_output / "build").mkdir()
        (layer2_output / "host").mkdir()
        for name in ("packages.json", "usr-files.json", "runtime-abi.json"):
            (layer2_output / name).write_text("generated manifest\n")
        (layer2_output / "unrelated.txt").write_text("keep\n")
        logs = self.output_root / "logs"
        logs.mkdir()
        (logs / "build.log").write_text("diagnostics\n")
        mkosi_output = self.root / "mkosi.output"
        mkosi_output.mkdir()
        (mkosi_output / "host.raw").write_text("image\n")
        runtime_image = mkosi_output / "ovos-runtime_0.2.0.raw"
        portable_image = mkosi_output / "ovos-demo_0.1.0.raw"
        runtime_image.write_text("runtime image\n")
        portable_image.write_text("portable image\n")
        mkosi_binary = self.output_root / "host/bin/mkosi"
        mkosi_binary.parent.mkdir(parents=True)
        mkosi_binary.write_text("#!/bin/sh\nexit 0\n")
        mkosi_binary.chmod(0o755)
        self.add_portable("demo-portable", "demo-image")

        events: list[str] = []
        specs = [
            SimpleNamespace(
                buildroot_portable=None,
                image_id="ovos-runtime",
                image_dir=self.root / "mkosi.images/ovos-runtime",
                output_format="portable",
                output_name=runtime_image.name,
            ),
            SimpleNamespace(
                buildroot_portable="demo_portable",
                image_id="ovos-demo",
                image_dir=self.root / "mkosi.images/ovos-demo",
                output_format="sysext",
                output_name=portable_image.name,
            ),
        ]
        fake_module = SimpleNamespace(
            discover_images=lambda _root: specs,
            clean_generated_artifacts=lambda _root: events.append("generated"),
        )

        def fake_buildroot_clean(_buildroot, _external, output, *, overrides=None) -> None:
            if output.name == "runtime":
                events.append("runtime")
            elif output.name == "buildroot.output":
                events.append("host")
            for name in ("target", "images", "build", "host", "staging", "per-package"):
                path = output / name
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
                elif path.is_symlink():
                    path.unlink()

        def fake_mkosi_clean_runtime(_binary, _repo_root, selected_names) -> None:
            self.assertEqual(selected_names, ["ovos-runtime", "ovos-demo"])
            events.append("mkosi-runtime")
            runtime_image.unlink(missing_ok=True)
            portable_image.unlink(missing_ok=True)

        with (
            patch.object(CLEANER, "load_multi_image", return_value=fake_module),
            patch.object(CLEANER, "run_buildroot_clean", side_effect=fake_buildroot_clean),
            patch.object(CLEANER, "run_mkosi_clean_runtime", side_effect=fake_mkosi_clean_runtime),
        ):
            CLEANER.clean_outputs(["runtime"], self.root)

        self.assertEqual(events, ["mkosi-runtime", "generated", "runtime"])
        self.assertEqual(layer1_config.read_text(), "host config\n")
        self.assertEqual((layer2_output / ".config").read_text(), "runtime config\n")
        for name in ("packages.json", "usr-files.json", "runtime-abi.json"):
            self.assertFalse((layer2_output / name).exists())
        self.assertEqual((layer2_output / "unrelated.txt").read_text(), "keep\n")
        self.assertEqual((logs / "build.log").read_text(), "diagnostics\n")
        self.assertTrue(mkosi_output.is_dir())
        self.assertTrue((mkosi_output / "host.raw").is_file())
        self.assertFalse(runtime_image.exists())
        self.assertFalse(portable_image.exists())
        self.assertTrue((self.output_root / "portables/demo-portable/.config.before-overlay").is_file())
        self.assertTrue((self.output_root / "portables/_overlay-workspaces/demo-portable/build/upper/buildroot-config/.config").is_file())
        self.assertTrue((self.output_root / "portables/_payloads/demo-image/rootfs/usr/bin/demo").is_file())
        self.assertTrue((self.output_root / "portables/demo-portable/images/rootfs.tar").is_file())
        self.assertTrue((self.external / "configs/portables/demo_portable_defconfig").is_file())

    def test_legacy_output_without_workspace_is_confined_to_its_own_o_directory(self) -> None:
        output = self.output_root / "portables/demo-portable"
        output.mkdir(parents=True)
        (output / ".config").write_text("BR2_CONFIG=y\n")
        shared_host = self.output_root / "runtime/host"
        shared_host.mkdir(parents=True)
        (output / "host").symlink_to(shared_host, target_is_directory=True)

        with patch.object(CLEANER, "run_buildroot_clean") as buildroot_clean:
            CLEANER.clean_layer3_outputs(
                repo_root=self.root,
                buildroot=self.buildroot,
                external=self.external,
                output_root=self.output_root,
                specs=[],
                portable=None,
            )

        buildroot_clean.assert_called_once()
        overrides = buildroot_clean.call_args.kwargs["overrides"]
        self.assertEqual(overrides["CONFIG_DIR"], output)
        self.assertEqual(overrides["BUILD_DIR"], output / "build")
        self.assertEqual(overrides["PER_PACKAGE_DIR"], output / "per-package")
        self.assertEqual(overrides["BR2_HOST_DIR"], output / "host")
        self.assertTrue((output / ".config").is_file())
        self.assertTrue(shared_host.is_dir())

    def test_symlinked_workspace_is_rejected(self) -> None:
        workspace_root = self.output_root / "portables/_overlay-workspaces"
        workspace_root.mkdir(parents=True)
        outside = self.root / "outside"
        outside.mkdir()
        (workspace_root / "demo-portable").symlink_to(outside, target_is_directory=True)

        with self.assertRaises(CLEANER.CleanError):
            CLEANER.clean_layer3_outputs(
                repo_root=self.root,
                buildroot=self.buildroot,
                external=self.external,
                output_root=self.output_root,
                specs=[],
                portable=None,
            )


class ScopedMkosiCleanupTests(unittest.TestCase):
    GENERATED_MARKER = "Generated by mkosi.hooks/postoutput/stage-seed.py"

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ovos-mkosi-scope-test-")
        self.root = Path(self.temporary.name) / "repo"
        self.layer1 = self.root / "buildroot.output"
        self.layer2 = self.layer1 / "runtime"
        self.mkosi = self.root / "mkosi.output"
        self.buildroot = self.root / "buildroot"
        self.external = self.root / "buildroot.external"
        for path in (self.layer1, self.layer2, self.mkosi, self.buildroot, self.external):
            path.mkdir(parents=True, exist_ok=True)
        (self.buildroot / "Makefile").write_text("# test Buildroot\n")
        self.mkosi_binary = self.layer1 / "host/bin/mkosi"
        self.mkosi_binary.parent.mkdir(parents=True)
        self.mkosi_binary.write_text("#!/bin/sh\nexit 0\n")
        self.mkosi_binary.chmod(0o755)

        self.host_image = self.mkosi / "openvoiceos_1.raw"
        self.runtime_image = self.mkosi / "ovos-runtime_0.2.0.raw"
        self.messagebus_image = self.mkosi / "ovos-messagebus_0.2.1.raw"
        self.other_image = self.mkosi / "ovos-audio_0.1.0.raw"
        for path in (self.host_image, self.runtime_image, self.messagebus_image, self.other_image):
            path.write_text("image\n")

        self.seed = self.layer1 / "seed-staging"
        self.seed.mkdir()
        for name in (self.runtime_image.name, self.messagebus_image.name, self.other_image.name):
            (self.seed / name).write_text("staged\n")

        self.transfer_root = self.root / "mkosi.host.extra/usr/lib"
        self.messagebus_transfer_dir = self.transfer_root / "sysupdate.messagebus.d"
        self.runtime_transfer_dir = self.transfer_root / "sysupdate.runtime.d"
        self.audio_transfer_dir = self.transfer_root / "sysupdate.audio.d"
        for directory in (self.messagebus_transfer_dir, self.runtime_transfer_dir, self.audio_transfer_dir):
            directory.mkdir(parents=True)
        for directory, component in (
            (self.messagebus_transfer_dir, "messagebus"),
            (self.runtime_transfer_dir, "runtime"),
            (self.audio_transfer_dir, "audio"),
        ):
            (directory / f"10-{component}.transfer").write_text(
                f"# {self.GENERATED_MARKER}\n[Transfer]\n"
            )
        (self.messagebus_transfer_dir / "user-maintained.transfer").write_text(
            "# Maintained by the administrator.\n[Transfer]\n"
        )
        self.attachment_dir = self.root / (
            "mkosi.host.extra/usr/lib/systemd/system/"
            "ovos-seed-install.service.d"
        )
        self.attachment_dir.mkdir(parents=True)
        self.attachment_dropin = self.attachment_dir / "20-portable-attachments.conf"
        self.attachment_dropin.write_text(
            "# Generated by mkosi.hooks/multi-image.py. Do not edit.\n"
        )

        self.messagebus_spec = SimpleNamespace(
            buildroot_portable="ovos_messagebus",
            image_id="ovos-messagebus",
            output_name=self.messagebus_image.name,
            component="messagebus",
        )
        self.audio_spec = SimpleNamespace(
            buildroot_portable="ovos_audio",
            image_id="ovos-audio",
            output_name=self.other_image.name,
            component="audio",
        )
        self.runtime_spec = SimpleNamespace(
            buildroot_portable=None,
            image_id="ovos-runtime",
            output_name=self.runtime_image.name,
            component="runtime",
        )
        self.module = SimpleNamespace(
            GENERATED_TRANSFER_MARKER=self.GENERATED_MARKER,
            discover_images=lambda _root: [
                self.messagebus_spec, self.audio_spec, self.runtime_spec
            ],
            clean_generated_artifacts=lambda _root: self.fail(
                "Scoped cleanup must not invoke global generated-artifact cleanup"
            ),
        )
        self.env = patch.dict(
            os.environ,
            {
                "LAYER1_OUTPUT": str(self.layer1),
                "LAYER2_OUTPUT": str(self.layer2),
                "MKOSI_OUTPUT": str(self.mkosi),
            },
        )
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()
        self.temporary.cleanup()

    def run_scope(self, arguments: list[str]) -> None:
        with (
            patch.object(CLEANER, "load_multi_image", return_value=self.module),
            patch.object(CLEANER, "clean_layer3_outputs") as clean_layer3,
            patch.object(CLEANER, "run_buildroot_clean") as buildroot_clean,
        ):
            CLEANER.clean_outputs(arguments, self.root)
            if arguments == ["host"]:
                buildroot_clean.assert_called_once()
            else:
                clean_layer3.assert_called_once()
                buildroot_clean.assert_not_called()

    def test_single_portable_removes_only_its_mkosi_seed_and_transfer(self) -> None:
        self.run_scope(["portable", "ovos_messagebus"])

        self.assertFalse(self.messagebus_image.exists())
        self.assertFalse((self.seed / self.messagebus_image.name).exists())
        self.assertFalse((self.messagebus_transfer_dir / "10-messagebus.transfer").exists())
        self.assertTrue((self.messagebus_transfer_dir / "user-maintained.transfer").is_file())
        self.assertTrue(self.messagebus_transfer_dir.is_dir())

        self.assertTrue(self.host_image.is_file())
        self.assertTrue(self.runtime_image.is_file())
        self.assertTrue(self.other_image.is_file())
        self.assertTrue((self.seed / self.runtime_image.name).is_file())
        self.assertTrue((self.seed / self.other_image.name).is_file())
        self.assertTrue((self.runtime_transfer_dir / "10-runtime.transfer").is_file())
        self.assertTrue((self.audio_transfer_dir / "10-audio.transfer").is_file())
        self.assertTrue(self.attachment_dropin.is_file())
        self.assertTrue(self.mkosi.is_dir())

    def test_all_portables_preserves_runtime_and_host_images(self) -> None:
        self.run_scope(["portable", "all"])

        self.assertFalse(self.messagebus_image.exists())
        self.assertFalse(self.other_image.exists())
        self.assertFalse((self.seed / self.messagebus_image.name).exists())
        self.assertFalse((self.seed / self.other_image.name).exists())
        self.assertFalse((self.messagebus_transfer_dir / "10-messagebus.transfer").exists())
        self.assertFalse((self.audio_transfer_dir / "10-audio.transfer").exists())

        self.assertTrue(self.host_image.is_file())
        self.assertTrue(self.runtime_image.is_file())
        self.assertTrue((self.seed / self.runtime_image.name).is_file())
        self.assertTrue((self.runtime_transfer_dir / "10-runtime.transfer").is_file())
        self.assertTrue(self.attachment_dropin.is_file())
        self.assertTrue(self.mkosi.is_dir())

    def test_host_clean_delegates_before_buildroot_and_does_not_touch_other_scopes(self) -> None:
        events: list[str] = []

        def fake_mkosi_clean(binary: Path, repo_root: Path) -> None:
            self.assertEqual(binary, self.mkosi_binary)
            self.assertEqual(repo_root, self.root)
            events.append("mkosi")

        def fake_buildroot_clean(_buildroot, _external, output, *, overrides=None) -> None:
            self.assertEqual(output, self.layer1)
            events.append("buildroot")

        with (
            patch.object(CLEANER, "load_multi_image") as load_multi_image,
            patch.object(
                CLEANER,
                "preflight_selected_mkosi_artifacts",
                side_effect=AssertionError("Host clean must not inspect Layer 2/3 artifacts"),
            ),
            patch.object(CLEANER, "clean_layer3_outputs") as clean_layer3,
            patch.object(CLEANER, "run_mkosi_clean", side_effect=fake_mkosi_clean) as mkosi_clean,
            patch.object(CLEANER, "run_buildroot_clean", side_effect=fake_buildroot_clean) as buildroot_clean,
        ):
            CLEANER.clean_outputs(["host"], self.root)

        self.assertEqual(events, ["mkosi", "buildroot"])
        load_multi_image.assert_not_called()
        clean_layer3.assert_not_called()
        mkosi_clean.assert_called_once_with(self.mkosi_binary, self.root)
        buildroot_clean.assert_called_once_with(self.buildroot, self.external, self.layer1)

        # The mock stands in for Mkosi's own cleanup. The project cleaner must
        # not unlink the Host image itself.
        self.assertTrue(self.host_image.is_file())
        self.assertTrue(self.runtime_image.is_file())
        self.assertTrue(self.messagebus_image.is_file())
        self.assertTrue(self.other_image.is_file())
        self.assertTrue((self.seed / self.runtime_image.name).is_file())
        self.assertTrue((self.seed / self.messagebus_image.name).is_file())
        self.assertTrue((self.runtime_transfer_dir / "10-runtime.transfer").is_file())
        self.assertTrue((self.messagebus_transfer_dir / "10-messagebus.transfer").is_file())
        self.assertTrue(self.attachment_dropin.is_file())
        self.assertTrue(self.mkosi.is_dir())


if __name__ == "__main__":
    unittest.main()
