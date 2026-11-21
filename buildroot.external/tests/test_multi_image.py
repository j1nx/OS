from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "mkosi.hooks" / "multi-image.py"
SPEC = importlib.util.spec_from_file_location("ovos_multi_image", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MULTI_IMAGE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MULTI_IMAGE
SPEC.loader.exec_module(MULTI_IMAGE)


class Layer3ConfigurationFingerprintTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ovos-layer3-auto-config-")
        self.root = Path(self.temporary.name)
        self.output_root = self.root / "buildroot.output"
        self.layer2_output = self.output_root / "runtime"
        self.layer2_output.mkdir(parents=True)
        self.layer2_config = self.layer2_output / ".config"
        self.layer2_config.write_text("BR2_PACKAGE_BASE=y\n", encoding="utf-8")
        self.portable_config = self.root / "ovos_messagebus_defconfig"
        self.portable_config.write_text("BR2_PACKAGE_PORTABLE=y\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_fingerprint_matches_sha256sum_pipeline(self) -> None:
        fingerprint = MULTI_IMAGE.layer3_config_input_hash(
            self.layer2_output, self.portable_config
        )
        records = subprocess.run(
            ["sha256sum", str(self.layer2_config.resolve()), str(self.portable_config.resolve())],
            check=True,
            capture_output=True,
        ).stdout
        expected = hashlib.sha256(records).hexdigest()
        self.assertEqual(fingerprint, expected)

    def test_changed_saved_fingerprint_requests_reconfiguration(self) -> None:
        output = self.output_root / "portables/ovos-messagebus"
        output.mkdir(parents=True)
        (output / ".layer3-config-input.sha256").write_text("0" * 64 + "\n")
        self.assertTrue(
            MULTI_IMAGE.layer3_configuration_needs_reconfigure(
                self.output_root, "ovos_messagebus", "1" * 64
            )
        )

    def test_matching_saved_fingerprint_does_not_reconfigure(self) -> None:
        output = self.output_root / "portables/ovos-messagebus"
        output.mkdir(parents=True)
        (output / ".layer3-config-input.sha256").write_text("a" * 64 + "\n")
        self.assertFalse(
            MULTI_IMAGE.layer3_configuration_needs_reconfigure(
                self.output_root, "ovos_messagebus", "a" * 64
            )
        )

    def test_matching_pending_fingerprint_takes_precedence(self) -> None:
        output = self.output_root / "portables/ovos-messagebus"
        output.mkdir(parents=True)
        (output / ".layer3-config-input.sha256").write_text("0" * 64 + "\n")
        (output / ".layer3-config-pending.sha256").write_text("b" * 64 + "\n")
        self.assertFalse(
            MULTI_IMAGE.layer3_configuration_needs_reconfigure(
                self.output_root, "ovos_messagebus", "b" * 64
            )
        )

    def test_mismatched_pending_fingerprint_requests_reconfiguration(self) -> None:
        output = self.output_root / "portables/ovos-messagebus"
        output.mkdir(parents=True)
        (output / ".layer3-config-pending.sha256").write_text("0" * 64 + "\n")
        self.assertTrue(
            MULTI_IMAGE.layer3_configuration_needs_reconfigure(
                self.output_root, "ovos_messagebus", "c" * 64
            )
        )

    def test_unfingerprinted_persistent_kconfig_requests_reconfiguration(self) -> None:
        output = self.output_root / "portables/ovos-messagebus"
        workspace_config = (
            self.output_root
            / "portables/_overlay-workspaces/ovos-messagebus/build/upper/buildroot-config/.config"
        )
        workspace_config.parent.mkdir(parents=True)
        workspace_config.write_text("BR2_PACKAGE_OLD=y\n", encoding="utf-8")
        output.mkdir(parents=True)
        (output / ".config").symlink_to(workspace_config)
        self.assertTrue(
            MULTI_IMAGE.layer3_configuration_needs_reconfigure(
                self.output_root, "ovos_messagebus", "d" * 64
            )
        )


class Layer3BuildOrchestrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ovos-layer3-orchestration-")
        self.root = Path(self.temporary.name)
        self.output_root = self.root / "buildroot.output"
        self.layer2_output = self.output_root / "runtime"
        self.layer2_output.mkdir(parents=True)
        (self.layer2_output / ".config").write_text("BR2_PACKAGE_BASE=y\n", encoding="utf-8")
        self.external = self.root / "buildroot.external"
        config_dir = self.external / "configs/portables"
        config_dir.mkdir(parents=True)
        self.portable_config = config_dir / "ovos_messagebus_defconfig"
        self.portable_config.write_text("BR2_PACKAGE_PORTABLE=y\n", encoding="utf-8")
        scripts_dir = self.external / "scripts"
        scripts_dir.mkdir()
        self.layer3_script = scripts_dir / "layer3-build.sh"
        self.layer3_script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.log_dir = self.output_root / "logs"
        self.log_dir.mkdir()
        portable_output = self.output_root / "portables/ovos-messagebus"
        portable_output.mkdir(parents=True)
        previous_hash = MULTI_IMAGE.layer3_config_input_hash(
            self.layer2_output, self.portable_config
        )
        (portable_output / ".layer3-config-input.sha256").write_text(previous_hash + "\n")
        (self.layer2_output / ".config").write_text(
            "BR2_PACKAGE_BASE=y\nBR2_PACKAGE_BASE_UPDATED=y\n", encoding="utf-8"
        )
        self.payload_script = self.root / "stage-payload.py"
        self.payload_manifest = self.root / "payload.json"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_changed_fingerprint_runs_configure_then_build_then_stage(self) -> None:
        spec = SimpleNamespace(
            buildroot_portable="ovos_messagebus",
            payload_script=self.payload_script,
            payload_manifest=self.payload_manifest,
            image_id="ovos-messagebus",
            image_version="0.2.1",
        )
        env = {
            "LAYER1_OUTPUT": str(self.output_root),
            "LAYER2_OUTPUT": str(self.layer2_output),
            "LOG_DIR": str(self.log_dir),
            "LAYER2_JOBS": "4",
            "LAYER3_RECONFIGURE": "0",
        }
        with patch.dict(os.environ, env, clear=False):
            with patch.object(MULTI_IMAGE.subprocess, "run") as run:
                MULTI_IMAGE.build_layer3_dependencies(self.root, [spec])

        self.assertEqual(run.call_count, 3)
        calls = run.call_args_list
        self.assertEqual(calls[0].args[0], ["bash", str(self.layer3_script)])
        self.assertEqual(calls[0].kwargs["env"]["LAYER3_RECONFIGURE"], "1")
        self.assertEqual(calls[1].args[0], ["bash", str(self.layer3_script)])
        self.assertEqual(calls[1].kwargs["env"]["LAYER3_RECONFIGURE"], "0")
        self.assertEqual(calls[2].args[0], [sys.executable, str(self.payload_script)])


if __name__ == "__main__":
    unittest.main()
