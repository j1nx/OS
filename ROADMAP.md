# OpenVoiceOS Immutable OS Roadmap

**Document type:** GitHub issue body  
**Status:** ACTIVE — subtasks are tracked; no major milestone is accepted as complete yet  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Milestones:** M0–M13 plus cross-cutting security/performance tracks  
**Reviewed:** 2026-10-30  
**Related documents:** README.md (project overview), DEVELOPMENT.md (technical implementation status), ARCHITECTURE.md, SECURITY.md, TODO/SYSTEMD-SERVICE-HARDENING.md, ENCRYPTION.md, PERFORMANCE.md, COMPRESSION.md, TODO/IMAGE-UPDATE-CHAIN.md

---

## How to use this roadmap

This roadmap intentionally separates:

- implementation that is already present;
- gaps blocking the next architecture milestone;
- research that must be measured before a choice is frozen;
- later production hardening.

GitHub checkboxes are the working status mechanism. Do not check a box merely because source code exists; mark it complete only when the stated acceptance condition is proven.

Status terms:

- **DONE** — already present and architecturally consistent.
- **PARTIAL** — present but incomplete or unproven.
- **GAP** — not implemented.
- **BLOCKER** — stops the next milestone.
- **RESEARCH** — prototype/measurement required.
- **DEFERRED** — intentionally later.

---

## Current evidence snapshot — 2026-10-20 (architecture decisions supplement)

Status is based on the supplied source documents and recent user-reported tests. A checkbox means that the specific subtask is evidenced; it does not automatically accept its parent milestone.

| Milestone | Current status | Evidence and blocking criteria |
|---|---|---|
| M0 — Baseline / governance | PARTIAL | Configuration and architecture research are recorded, but a known-good artifact plus complete machine-readable manifest and an ADR directory/register are not proven. |
| M1 — Buildroot mapping | PARTIAL | External tree, Host rootfs/kernel/DTB handoffs exist; exact revisions, firmware/UKI artifact contract, package ownership and immutable manifests remain open. |
| M2 — RPi4 boot vertical slice | PARTIAL — prototype boot observed | A non-RT/prototype image reached login on physical RPi4; the current `7.3.0-rc7-ovos-rt` candidate has clean-built and booted in QEMU. System-wide audio profile smoke tests also pass in separate QEMU `audio` and `chat-only` builds. Exact source/config/image provenance, full initrd/UKI audit, repeated cold-boot acceptance, current RT image on physical RPi4, real audio I/O, signed Secure Boot and full Verity acceptance remain open. |
| M3 — Immutable GPT/DDI image | PARTIAL | Target layout: Btrfs root `/` containing the `/var` subvolume, plus a separate Btrfs `/home` partition. Active repart definitions, partition weights/growth, subvolume creation and booted mount behaviour still require acceptance. |
| M4 — First-boot machine identity | BLOCKER / RESEARCH | First-boot `/etc/machine-id` state, persistence, clone behaviour, initrd/host handoff and repart idempotence remain to be tested. `/var` is a root Btrfs subvolume, not a separate DDI. |
| M5 — Layer 2 Runtime + ABI | GAP / format selected | Separate Runtime defconfig and package/filesystem/ABI manifests are still missing. On 2026-10-20, raw EROFS + Verity was selected as the distributed image format; no validated Runtime image exists yet. |
| M6 — Portable Service primitive | GAP / format selected | No accepted Runtime base + service extension integration test is evidenced. Raw EROFS + Verity was selected for distributed images; image trust, metadata, local/remote integrity and per-service hardening still require validation. |
| M7 — Runtime composition | RESEARCH | Direction selected, but the project-systemd implementation, measurements, independent update and rollback are not proven. |
| M8–M9 — OVOS services | GAP | Production Portable Service packaging and service-specific acceptance tests remain open. |
| M10 — Independent updates / A/B | PARTIAL — concrete design drafted | Host UKI + `/usr`/Verity cohort, ESP/XBOOTLDR/`OVOS-SEED` roles and candidate transfer templates are now documented in `TODO/IMAGE-UPDATE-CHAIN.md`; no real-image A/B update, boot-health gate or rollback has yet been accepted. |
| M11 — Integrity / trust / signing | PARTIAL | Hooks and architecture exist; the full on-device Secure Boot + signed UKI + Verity chain, key lifecycle and anti-rollback are not accepted. |
| M12 — Production release | GAP | Depends on the prior acceptance contracts, security/performance CI and release provenance. |
| M13 — Encrypted persistent storage | BLOCKED / DEFERRED | Target policy: LUKS2 root + `/var` subvolume and independent LUKS2 `/home`. Do not enable production root/home encryption until fully unattended device-specific unlock, recovery and provisioning are designed and tested. |
| Swap / zswap memory compression | PROTOTYPE PARTIAL | Per-boot encrypted backing swap was tested in QEMU (activation, reboot, stop and restart). Zswap is enabled with LZ4; real write reduction, shrinker policy, cap and representative workload/target tests remain open. |
| Cross-cutting service/extension hardening | DESIGN ACCEPTED / GAP | Per-service policy and image-trust contract are documented in `TODO/SYSTEMD-SERVICE-HARDENING.md`; no accepted Portable Service prototype, enforcement tests or production image-policy implementation is evidenced. |
| KRT — Linux 7.3 + PREEMPT_RT resource management (parallel track) | PARTIAL — RT candidate booted in QEMU | A clean build and QEMU boot of `7.3.0-rc7-ovos-rt` are reported, and the supplied runtime baseline reports `#1 SMP PREEMPT_RT`. The exact runtime config is not yet reconciled with a separately supplied merged `.config` that has `CONFIG_PREEMPT_RT` unset. Physical RPi4, RT driver/audio acceptance, resource policy, latency baseline, fault injection and soak testing remain open. |
| Artifact compression (AD-21) | RESEARCH — direction proposed | EROFS small-file latency, initrd boot impact, and Btrfs root `/` (with `/var` subvolume) and separate `/home` read/write CPU and latency have not been measured on the physical RPi4; detailed matrix is in `COMPRESSION.md`. |

**No M0–M13 milestone is marked complete as a whole** because its full acceptance criteria are not yet evidenced. Individual verified tasks below are updated where the available test history supports them. KRT is a parallel engineering track, not a claim that the production-release milestone has been completed.

---

# 0. Baseline freeze and project hygiene

## 0.1 Repository baseline

- [x] Record current Buildroot/br2-external structure.
- [x] Record current mkosi configuration and handoff.
- [x] Record current kernel configuration fragments.
- [x] Record current rootfs/users/overlay policy.
- [x] Consolidate architecture, package-minimisation, hardware, security and performance research into a single roadmap.
- [ ] Tag a known-good build artifact and retain its complete manifest.

## 0.2 Architecture governance

- [ ] Add an Architecture Decision Record directory.
- [x] Assign stable IDs to major architectural decisions in the canonical issue documents (AD-01 through AD-19); a dedicated ADR directory remains open.
- [x] Keep historical research documents as evidence rather than silently editing history; durable decisions and current acceptance status are consolidated in the canonical issue documents.

---

# 1. M1 — Buildroot architecture mapping

## 1.1 Buildroot baseline

- [x] Buildroot external-tree structure exists.
- [x] Raspberry Pi 4 / aarch64 target exists.
- [x] glibc-based target exists.
- [x] systemd is the target init/service manager.
- [x] Kernel configuration fragments exist.
- [x] Rootfs overlay and users table are integrated.
- [ ] Freeze the exact Buildroot revision.
- [ ] Generate a formal package ownership matrix.
- [ ] Verify every runtime package has an explicit owner and purpose.
- [ ] Define separate Buildroot output roots for Host and Layer 2 Runtime; `O=` must point to an output root, never its `host/` subdirectory.
- [ ] Confirm no Layer 2 build can overwrite the existing Host `.config`, `target/`, `staging/` or `host/` output.

## 1.2 Buildroot -> mkosi artifact contract

- [x] Rootfs tarball handoff exists.
- [x] Kernel handoff exists.
- [x] DTB handoff exists.
- [ ] Define complete firmware artifact handoff.
- [ ] Define EDK2 artifact handoff.
- [ ] Define UKI inputs and outputs.

### M1 acceptance

- [ ] One command/build invocation produces a traceable set of Buildroot artifacts.
- [ ] mkosi consumes those artifacts without independently rebuilding equivalent target packages.
- [ ] The full artifact manifest is reproducible and machine-readable.

---

# 2. M2 — Raspberry Pi 4 UEFI / boot vertical slice

## 2.1 EDK2

- [x] Integrate source-built EDK2 from upstream.
- [x] Integrate required `edk2-platforms` RPi4 sources.
- [ ] Define the qualified TF-A/BL31 source/artifact.
- [ ] Retain PFTF/RPi4 only as a reference/validation source.
- [ ] Record firmware versions and hashes.
- [ ] Make UEFI build reproducible.

## 2.2 Boot chain

- [x] Boot Pi firmware -> EDK2 UEFI (observed in successful prototype boot).
- [x] Boot EDK2 -> systemd-boot (observed in successful prototype boot).
- [x] Boot systemd-boot -> project UKI (observed in successful prototype boot).
- [x] Boot UKI -> project Linux kernel (boot verified; latest `rpi-7.3.y` RC7-era build is reported bootable; capture exact current `uname -r` and source SHA).
- [x] Reach systemd PID 1 and a login prompt on the prototype image.
- [x] Reach a usable login target without manual recovery during the reported successful boots.
- [x] Smoke-test system-wide audio target activation with the explicit `audio` machine profile in QEMU; real ALSA I/O and physical hardware validation remain open.
- [x] Start the minimum OS services needed to reach the login prompt.
- [ ] Record repeatable cold-boot timestamps and the exact tested artifact identifiers.

**Evidence boundary:** these checkboxes record the observed boot path plus a QEMU smoke test of system-wide audio profile activation, not M2 acceptance. Real audio I/O on physical RPi4, repeated clean cold boots, final artifact provenance, initrd/UKI content manifest and full release trust-chain checks still need to pass.

## 2.3 Initrd / UKI

- [ ] Define exact initrd contents.
- [ ] Verify required kernel modules are present.
- [ ] Verify initrd does not accidentally contain development-only tooling.
- [ ] Verify UKI contains exact intended kernel/initrd/os-release/cmdline content.
- [ ] Record compressed and uncompressed sizes.
- [ ] Compare current Zstandard initrd with alternate Zstandard levels and LZ4 where supported; measure full cold-boot path and final UKI size.

### M2 acceptance

- [ ] Cold boot on real RPi4 hardware reaches the immutable OS without undocumented artifacts copied from a release ZIP.
- [ ] The project can rebuild all production boot artifacts from documented sources.

---

# 3. M3 — Immutable GPT/DDI image

## 3.1 Filesystem layout

- [x] Define the ESP role.
- [x] Select XBOOTLDR for versioned A/B UKIs; mkosi creates XBOOTLDR in the factory image. Validate boot selection and boot counting on the pinned EDK2/systemd-boot build.
- [ ] Validate that the factory-image UKI on XBOOTLDR is discoverable and boots through the pinned EDK2/systemd-boot path; no ESP-to-XBOOTLDR migration is part of the selected layout.
- [x] Define the intended immutable `/usr` EROFS role.
- [x] Define `/var` as a Btrfs subvolume within persistent root; there is no separate `/var` GPT DDI in the target topology.
- [x] Define the separate Btrfs `/home` partition role at architecture level.
- [x] Target topology defined: Btrfs root `/` with `/var` as a subvolume, plus a separate Btrfs `/home` partition.
- [ ] Reconcile active repart definitions, root/home sizing and weighting, filesystem growth, `/var` subvolume creation, initial population and effective mount options.
- [x] Define volatile `/run` semantics.
- [x] Document `/etc` configuration semantics: generated from controlled factory defaults; secrets must not be baked into those defaults.

Older GAP-analysis snapshots predate the latest clarification and must not be used to infer that these partitions are absent. The remaining task is to verify the current active definitions and booted mount behaviour against the intended layout.

## 3.2 First-boot storage behaviour

- [ ] Test first boot with a new root Btrfs filesystem and `/var` subvolume.
- [ ] Test reboot with persistent root state and the existing `/var` subvolume.
- [ ] Test missing or unexpected `/var` subvolume.
- [ ] Test root Btrfs growth and `/var` subvolume/mount behaviour.
- [ ] Test factory reset.
- [ ] Test cloning.
- [ ] Test reinstall.

## 3.3 Integrity

- [ ] Validate EROFS content integrity.
- [ ] Validate Verity metadata.
- [ ] Validate image signatures.
- [ ] Record partition UUIDs/types in the release manifest.

### M3 acceptance

- [ ] The partition layout is explicit, reproducible and validated on hardware.
- [ ] `/usr`, root Btrfs + `/var` subvolume, and separate `/home` semantics are visible in the image manifest.

---

# 4. M4 — Machine identity and `/var`

## 4.1 Preferred research path

- [ ] Prototype initrd -> host machine-id handoff using the supported systemd lifecycle.
- [ ] Test credential/environment propagation.
- [ ] Verify host adoption only when uninitialized.
- [ ] Verify persistent machine ID semantics.

## 4.2 Alternative paths

- [ ] Verify `/etc/machine-id` is created and persisted on writable root without ad-hoc copying.
- [ ] Evaluate factory-time per-device provisioning.
- [ ] Keep `/var` as a subvolume of root; do not introduce a separate `/var` DDI or relaxed separate-volume discovery as part of this topology.
- [ ] Evaluate hardware + installation seed derived identity only if required.

## 4.3 Required test matrix

- [ ] generic first boot;
- [ ] reboot;
- [ ] root update;
- [ ] A/B switch;
- [ ] clone before first boot;
- [ ] clone after provisioning;
- [ ] factory reset;
- [ ] missing or unexpected `/var` subvolume;
- [ ] root Btrfs growth and first-boot idempotence;
- [ ] initrd ID vs host ID;
- [ ] current project systemd;
- [ ] newer validated systemd.

### M4 acceptance

- [ ] A generic image reliably establishes/preserves the intended machine identity.
- [ ] The persistent root and `/var` subvolume are present and consistent across first boot and subsequent boots.
- [ ] Cloning, factory reset and update behaviour are documented.

---

# 5. M5 — Layer 2 Runtime build and ABI

## 5.1 Buildroot output and configuration

- [ ] Add a dedicated `ovos_runtime_defconfig` to the existing `br2-external/configs/` tree.
- [ ] Reuse the existing Buildroot source tree and OVOS `br2-external` tree.
- [ ] Build Layer 2 into a unique output root such as `<repo>/output-runtime/`, separate from the existing Host output root.
- [ ] Confirm `O=` names the output root itself; never use `<output>/host` as `O=`.
- [ ] Keep independent Runtime `.config`, package build, `staging/`, `target/` and `images/` directories.
- [ ] Share the download cache and compiler cache only where appropriate; do not copy Host `host/`, `staging/` or `target/` directories into Runtime output.
- [ ] Keep the current Host build and bootable image unchanged while establishing the Runtime build.
- [ ] Create Runtime-specific post-build/export/validation steps; do not invoke host-only post-build integration unless each operation is proven applicable.

## 5.2 Runtime root and artifacts

- [ ] Start with a minimal Runtime package set: target Python, standard library, glibc/loader, and required shared native dependencies.
- [ ] Keep individual OVOS services and service-specific dependencies out of the Runtime unless explicitly shared by multiple services.
- [ ] Do not include a kernel, bootloader, UKI or host-only hardware/platform stack in the Runtime artifact.
- [ ] Keep Buildroot host build tools separate from target packages; no on-device compiler by default.
- [ ] Export and test a Runtime filesystem directory before selecting a final raw-image or other immutable artifact representation.
- [ ] Add required Portable Service filesystem structure and `os-release` metadata.
- [ ] Confirm the Runtime base does not need a service unit file.
- [ ] Validate extension-release metadata and layering behaviour against the actual project systemd version.

## 5.3 Runtime manifests and ABI

- [ ] Generate a package manifest with Buildroot revision/configuration, package versions and build options where available.
- [ ] Generate a filesystem manifest with paths, file types, modes/ownership, symlink targets and hashes.
- [ ] Generate an ABI manifest covering AArch64/Cortex-A72, glibc and symbol versions, Python version/SOABI, ELF interpreter, OpenSSL, libffi, SQLite, C++ ABI where used, and native extension/wheel policy.
- [ ] Define how Layer 3 declares the compatible Runtime ABI/version.
- [ ] Fail validation for missing libraries, unapproved file overlap, conflicting contents, wrong ELF interpreter or Python/native ABI mismatches.
- [ ] Ensure files are not removed from `target/` merely because the Host happens to contain the same path or library.

## 5.4 Compatibility tests

- [ ] Pure Python workload.
- [ ] `cryptography`.
- [ ] NumPy where used.
- [ ] ONNX Runtime where used.
- [ ] OVOS utilities.
- [ ] OVOS messagebus.
- [ ] OVOS core.
- [ ] Selected hardware/native libraries.

### M5 acceptance

- [ ] A reproducible Layer 2 Runtime is built without altering the Host build.
- [ ] The current Layer 1 host base still contains no Python.
- [ ] Package, filesystem and ABI manifests are generated and validated automatically.
- [ ] A service built against the documented Runtime ABI can be validated automatically before deployment.
- [ ] The Runtime root passes the Portable Service base-image checks for the project's systemd version.

---

# 6. M6 — Portable Service primitive

## 6.1 Minimal layered prototype

- [ ] Use the Layer 2 Runtime image as the Portable Service base.
- [ ] Build `ovos-messagebus` as a Layer 3 service extension with only service-owned files and dependencies not provided by the Runtime.
- [ ] Validate `os-release` in the Runtime and matching extension-release metadata in the service image.
- [ ] Attach the service with the Runtime base and service extension using the exact API supported by the project systemd version.
- [ ] Start.
- [ ] Stop.
- [ ] Detach.
- [ ] Restart after failure.
- [ ] Verify journald integration and Runtime/service identity in the logs.
- [ ] Verify user identity.
- [ ] Verify namespace policy.
- [ ] Verify network policy.
- [ ] Verify persistent state.
- [ ] Record effective unit settings and compare them against a per-service hardening manifest.
- [ ] Verify the service does not use the `trusted` profile in production.
- [ ] Verify the selected image policy and confirm image integrity/provenance is checked before activation.
- [ ] Confirm the service does not accidentally require Python or a shared library from the Host filesystem.

## 6.2 Security

- [ ] Apply dedicated service identity.
- [ ] Apply least privilege.
- [ ] Validate filesystem sandbox.
- [ ] Validate capability bounding.
- [ ] Validate device access.
- [ ] Validate network family restrictions.
- [ ] Validate resource controls.

### M6 acceptance

- [ ] Portable Service lifecycle is reliable enough to become the standard service packaging path.

---

# 7. M7 — Runtime composition decision

## 7.1 Validate the selected implementation target

The implementation target is a Buildroot Layer 2 Runtime used as the base image, with per-service Layer 3 Portable Service extensions. This is distinct from host `systemd-sysext`, which overlays host-visible `/usr`/`/opt` and does not automatically supply files inside a separate Portable Service root

- [ ] Validate Runtime-base + service-extension composition on the project's exact systemd version.
- [ ] Compare with a self-contained service image as a control case.
- [ ] Retain host `systemd-sysext` or host `/usr` reuse as alternatives only if a concrete technical reason warrants re-opening the decision.
- [ ] Record any change to the intended model in the architecture decision register rather than silently changing implementation.

## 7.2 Measurements

- [ ] Disk size and duplicate files across Runtime and service layers.
- [ ] RAM and page-cache behaviour.
- [ ] Startup time and service readiness.
- [ ] Update transfer size.
- [ ] Independent Runtime and service rollback complexity.
- [ ] Dependecy conflicts and ABI failures.
- [ ] Security isolation and host-resource access.
- [ ] Operational complexity and reproducibility.

### M7 acceptance

- [ ] Runtime-base + extension layering passes lifecycle, compatibility, update and rollback tests.
- [ ] Results are recorded against the architecture contract and systemd version.
- [ ] Any alternative selected instead is justified by measurements and recorded in an ADR.

---

# 8. M8 — First production OVOS Portable Service

## 8.1 Messagebus

- [ ] Package `ovos-messagebus` as the first real Layer 3 Portable Service extension over Layer 2.
- [ ] Prove its dependencies are supplied by the Runtime or explicitly included in the service extension.
- [ ] Keep it local-only by default.
- [ ] Apply strict systemd sandboxing.
- [ ] Measure startup, CPU, RSS and tail latency.
- [ ] Validate reconnect and recovery paths.

## 8.2 Why messagebus first

It exercises Python/runtime dependencies while avoiding immediate broad hardware privilege requirements. This makes it the appropriate first production service boundary in the current architecture.

---

# 9. M9 — Migrate remaining OVOS services

## 9.1 Core

- [ ] Portable Service package.
- [ ] Dedicated user.
- [ ] No runtime `pip`/`uv` installation.
- [ ] Explicit state/cache/runtime directories.
- [ ] Validate plugin trust boundary.

## 9.2 Listener

- [ ] Portable Service package.
- [ ] Profile-driven audio devices.
- [ ] PipeWire-first integration.
- [ ] Measured low-latency policy.
- [ ] Service-specific syscall/device policy.

## 9.3 Audio

- [ ] Portable Service package.
- [x] System-wide PipeWire/WirePlumber services and machine-profile activation implemented and smoke-tested in QEMU.
- [ ] Validate native/Pulse client permissions and Pulse protocol handshake.
- [ ] Validate real audio device/profile integration on physical RPi4.
- [ ] XRUN and latency gates.

## 9.4 PHAL

- [ ] Portable Service package.
- [ ] Hardware-profile-driven device access.
- [ ] No broad root requirement.
- [ ] Define broker operations.

## 9.5 GUI

- [ ] Portable Service package.
- [ ] No device access.
- [ ] Local-only default.
- [ ] Authenticated remote access if required.

## 9.6 Management/control panel

- [ ] Explicit management-plane boundary.
- [ ] No direct privilege escalation through OVOS messagebus.
- [ ] Audit authentication and authorisation.

---

# 10. Userspace minimisation

## 10.1 CPU baseline

- [x] Define Cortex-A72 direction.
- [ ] Benchmark O2 vs O3.
- [ ] Keep O2 as production baseline unless data justifies otherwise.

## 10.2 Hardening baseline

- [ ] Verify Buildroot-native hardening.
- [ ] Avoid duplicate global compiler flags.
- [ ] Validate PIE.
- [ ] Validate RELRO/NOW.
- [ ] Validate stack protector.
- [ ] Validate FORTIFY.
- [ ] Benchmark CFI.
- [ ] Benchmark ShadowCallStack where ABI/architecture support is appropriate.

## 10.3 BusyBox removal

- [ ] Audit all Buildroot package dependencies on BusyBox.
- [ ] Audit build/recovery scripts.
- [ ] Build BusyBox-free test image.
- [ ] Verify shell availability.
- [ ] Verify kmod/util-linux/procps replacements.
- [ ] Remove duplicate network/audio/admin utilities.
- [ ] Promote BusyBox-free production image after boot/recovery tests.

## 10.4 uutils

- [ ] Verify exact Buildroot revision support for uutils-coreutils.
- [x] Build uutils privately first.
- [ ] Run OVOS boot/recovery tests.
- [ ] Benchmark startup and I/O.
- [ ] Replace commands selectively.
- [ ] Evaluate uutils/findutils next.

## 10.5 Remove development-only content

- [ ] No compiler toolchain in production unless an explicit on-device requirement is approved.
- [ ] Audit current Rust / `rustc` selections and identify host build tools versus target packages.
- [ ] Check actual installed files before moving or removing Rust-related packages.
- [ ] If kernel Rust support is enabled or planned, validate the exact kernel/compiler/`rust-src`/LLVM requirements in the build environment; do not treat this as a Layer 2 runtime dependency.
- [ ] Put Rust runtime libraries in Layer 2 only when shared by multiple services; otherwise keep them in the relevant Layer 3 extension.
- [ ] No build headers.
- [ ] No Cargo build tooling on the target.
- [ ] No Git.
- [ ] No debugger/tracing tools unless part of recovery profile.
- [ ] No unused shells.
- [ ] No GPU demos.
- [ ] No duplicate package providers.

---

# 11. Hardware abstraction roadmap

## 11.1 Profiles

- [x] Implement and VM-test safe profile fallback: absent `/etc/ovos/machine-profile.conf` selects `chat-only`.
- [x] Verify the earlier missing-profile fallback produces the seven expected `generator.early` user-unit masks.
- [x] Fresh-boot test explicit `OVOS_MACHINE_PROFILE=audio`: `ovos-audio.target`, PipeWire and WirePlumber system units active in QEMU; corresponding user units `masked-runtime`.
- [x] Fresh-boot test a separate `OVOS_MACHINE_PROFILE=chat-only` build: system audio target/sockets and WirePlumber inactive; no failed units reported.
- [ ] Re-test an absent machine-profile file through the new system-level audio activation path.
- [ ] Define versioned hardware-profile schema.
- [ ] Create `rpi4-generic` profile.
- [ ] Create `rpi4-voiceboard` profile.
- [ ] Define stable capability IDs.
- [ ] Define profile-selection hierarchy.
- [ ] Define generic fallback profile.

## 11.2 Audio

- [ ] Bind voice input logically.
- [ ] Bind wake-word input logically.
- [ ] Bind primary output logically.
- [ ] Bind notification output logically.
- [ ] Remove application dependence on ALSA enumeration.
## 11.3 Health and inventory

- [ ] Define hardware inventory schema.
- [ ] Record firmware versions/hashes.
- [ ] Define device health reporting.
- [ ] Define hardware recovery actions.
- [ ] Integrate hardware profile tests with CI/HIL.

## 11.4 Security integration

The `chat-only` fallback test closes only that safe-default test case; it does not complete the machine-profile or hardware-abstraction milestone.

- [ ] Use profile information to validate device ACLs.
- [ ] Reject service/device combinations not declared by the profile.

---

# 12. Parallel track KRT — Linux 7.3 + PREEMPT_RT resource management

**Status:** PARTIAL — a clean-built `7.3.0-rc7-ovos-rt` candidate has booted in QEMU. This establishes a working candidate, not physical-RPi4, latency or production acceptance. KRT remains a parallel engineering track, not the same milestone as the general M12 production-release milestone.

**Detailed design authority:** [`PERFORMANCE.md`](PERFORMANCE.md), sections 29–47, and the historical `OVOS-Linux-7.3-PREEMPT-RT-Resource-Management-Plan.md` research source.

## 12.0 Current evidence and non-goals

- [x] Buildroot produces a bootable OVOS image with a Raspberry Pi Linux 7.3 kernel.
- [x] The user reports an RC7-era `rpi-7.3.y` source state and supplied candidate SHA `6634f17dc1348df5d3c98023c24ad9891318a600`.
- [ ] Verify that candidate SHA against the exact source checkout.
- [x] The current image reportedly boots on physical Raspberry Pi 4 and in QEMU to a login/working shell path.
- [x] Capture a QEMU runtime snapshot of `uname -a`, `/proc/version`, `/proc/cmdline`, systemd build identity, unit-failure state, PSI files and selected boot-journal findings. Retain the raw journal and command output alongside the corresponding build/image evidence.
- [x] Classify the originally supplied `skipped` messages against the supplied QEMU runtime evidence. The initrd/host boundary, host random-seed service, built-in module conditions, empty static module-load directories and host FUSE control mount are accounted for.
- [ ] Capture the complete Buildroot/source/config/UKI/image manifest and hashes. The uploaded config hash does not prove it matches the running image byte-for-byte.
- [ ] Reconcile the uploaded merged `.config` (previously reported with `CONFIG_PREEMPT_RT` unset) with the RT candidate: compare the exact kernel `.config` extracted from the built kernel/image with Buildroot fragment merge output and image/UKI hashes. The supplied RT runtime baseline reports `7.3.0-rc7-ovos-rt` / `PREEMPT_RT`, but it must be tied to the exact tested artifact.
- [ ] Confirm that the known-good non-RT image, UKI and kernel configuration are preserved as comparison/recovery artifacts; save hashes and manifests for both non-RT and RT candidates.

This track does **not** aim to mark a PREEMPT_RT kernel “done” when it merely compiles or reaches login. Audio driver compatibility, latency distribution, pressure response, useful throughput, thermal behaviour, recovery and long-duration stability must be measured.

## 12.1 Phase 0 — establish a reproducible pre-RT baseline

- [ ] Pin and record the exact Raspberry Pi `rpi-7.3.y` commit used for each build; branch name alone is not reproducible evidence.
- [x] Record the core runtime identity and selected monotonic-journal findings for the supplied QEMU baseline; the diagnostic issue body records the observed values and separate warnings.
- [x] Resolve whether the observed `/etc/initrd-release` condition and random-seed result are initrd-only: the final host lacks the marker and its random-seed unit succeeds. Re-run this check for each materially changed image.
- [ ] Preserve current Buildroot `.config`, the actual built kernel `.config`, all active kernel fragments and the fragment merge log together with source/build/artifact hashes.
- [ ] Decide explicitly whether Linux Audit and journald audit collection are required. If intentionally out of scope, document the policy and remove the ineffective `audit=0` kernel argument; if required, enable and test the required kernel/systemd/Buildroot pieces end to end.
- [ ] Triage separate full-journal findings: preset processing, absence of `/dev/watchdog` in QEMU, RTKit scheduling for audio, and the PipeWire libcamera plugin according to the target hardware profile.
- [ ] Save the current full disk image, UKI, initrd, DTBs, hashes and a build manifest.
- [ ] Confirm required devices and current audio stack health; note that the reported existing login boot alone is not full audio acceptance.
- [ ] Establish baseline boot time, service readiness, wake/audio latency if hardware currently supports the workload, CPU frequency/temperature, memory, pressure and service restart state.

### Phase 0 gate

No RT-specific policy tuning begins until the current build is reproducible enough to identify which source, configuration and artifacts are being compared. Diagnostic `skipped` messages are investigated by their conditions, not blindly eliminated.

## 12.2 Phase 1 — build and validate the RT kernel configuration

- [ ] Fetch/inspect `bcm2711_rt_defconfig` from the exact `rpi-7.3.y` commit.
- [ ] Compare it with current OVOS fragments and produce an explicit, reviewable config diff.
- [ ] Preserve necessary OVOS UEFI/EFI, EROFS/Verity, storage, USB/wireless, audio, I2S/TDM, device-tree, cgroup and debug choices; do not replace the OVOS config with the vendor RT defconfig without resolving every material difference.
- [x] Set `CONFIG_PREEMPT_RT=y` in the architecture-wide source-controlled fragment `kernel/ovos.config`; [ ] reconcile the exact merged/build output with the RT image, because the separately supplied merged `.config` currently disagrees.
- [ ] Inspect `CONFIG_HIGH_RES_TIMERS`, `CONFIG_PSI`, `CONFIG_PSI_DEFAULT_DISABLED`, `CONFIG_MEMCG`, `CONFIG_BLK_CGROUP`, `CONFIG_CGROUP_PIDS`, `CONFIG_CPUSETS`, and required cgroup controllers.
- [ ] Inspect `CONFIG_CGROUP_BPF`, `CONFIG_BPF_SYSCALL`, `CONFIG_BPF_JIT`, `CONFIG_SCHED_CLASS_EXT`, `CONFIG_RT_GROUP_SCHED`, `CONFIG_NO_HZ_FULL` and `CONFIG_RCU_NOCB_CPU`; enable only with a documented requirement. `sched_ext` and aggressive isolation remain deferred.
- [ ] Explicitly review `CONFIG_AUDIT`, `CONFIG_FUSE_FS`, `CONFIG_CONFIGFS_FS`, `CONFIG_BLK_DEV_LOOP` and `CONFIG_DRM` while resolving current boot messages.
- [ ] Review the supplied fragment-vs-merged-config discrepancies before RT patching: `CONFIG_PREEMPT_VOLUNTARY`, `CONFIG_CGROUP_MEMORY`, selected Bluetooth/netfilter/NAT flags, and `CONFIG_CRYPTO_CMAC`. Use the exact source Kconfig and merge log; do not declare them bugs based on text comparison alone.
- [ ] If PSI is default-disabled by the selected RT defconfig, include the appropriate runtime enablement (candidate `psi=1`) and prove the pressure files are populated.
- [x] Clean-build and boot a PREEMPT_RT candidate through the normal Buildroot → mkosi pipeline in QEMU.
- [ ] Tie the effective `CONFIG_PREEMPT_RT=y` value to the exact image/kernel under test using its extracted config or `/proc/config.gz`; the separately supplied merged `.config` currently disagrees.
- [x] Capture the QEMU runtime identity and systemd state in `OVOS-PREEMPT-RT-BASELINE-2026-10-18.md`.
- [ ] Boot this RT candidate on physical RPi4; capture full logs, driver warnings, failures and service state.

### Phase 1 gate

- [ ] RT kernel configuration and source-to-artifact provenance are visible and reproducible.
- [x] The RT candidate reaches a working systemd state in QEMU with no failed units reported in the captured baseline.
- [ ] The current non-RT image is confirmed available for comparison and recovery.
- [ ] Audio/network/storage drivers have no untriaged RT-specific faults on physical RPi4.

## 12.3 Phase 2 — choose and verify the preemption model

- [ ] Determine whether `PREEMPT_RT + PREEMPT` and `PREEMPT_RT + PREEMPT_LAZY` are supported by the selected source and build workflow.
- [ ] If both build and boot, compare wake latency, scheduler jitter, throughput, energy/temperature and stability under the same workload.
- [ ] Record the selected preemption mode and rationale; do not decide from theory alone.
- [ ] Measure RT runtime throttling parameters (`sched_rt_period_us`, `sched_rt_runtime_us`) and retain a reserve for non-RT recovery work.
- [ ] Do not set all Python services to `SCHED_FIFO`/`SCHED_RR`.
- [ ] Defer `SCHED_DEADLINE` until a periodic workload has measured execution time, period and deadline.

## 12.4 Phase 3 — define the measurement baseline and latency budget

- [ ] Measure variant A: current bootable kernel, with the actual effective RT config recorded.
- [ ] Measure variant B: PREEMPT_RT with no tuned OVOS resource policy.
- [ ] Measure variant C: PREEMPT_RT plus source-controlled OVOS policy.
- [ ] Optionally measure `PREEMPT_LAZY` as a separate variable.
- [ ] Capture wake stimulus → first userspace activity → wake-word decision → OVOS event → first audio output.
- [ ] Record p50, p95, p99, p99.9 and maximum values, not just averages.
- [ ] Capture throughput (STT/TTS/LLM or representative substitute, message events, audio, storage/network), CPU/RSS, page faults, context switches, thermal/frequency state and boot-to-OVOS-ready time.
- [ ] Establish repeatable baseline distributions before choosing numeric product latency budgets.
- [ ] Store machine-readable raw measurements and a short signed-off result summary.

## 12.5 Phase 4 — service classes and fair-scheduler policy

- [ ] Inventory actual production service units and map ach one to its critical, interactive, AI or background workload role.
- [ ] Define proposed `ovos-critical.slice`, `ovos-interactive.slice`, `ovos-ai.slice`, `ovos-background.slice` and a bounded recovery class where useful.
- [ ] Enable and verify CPU/memory/task/I/O accounting before applying limits.
- [ ] Add relative `CPUWeight=` values first; do not add hard quotas without evidence.
- [ ] Evaluate targeted `CPUUClampMin=`/`CPUUClampMax=` against actual governor/frequency behaviour.
- [ ] Preserve the normal 4-core scheduler topology initially; do not add `isolcpus=`, `nohz_full=`, `rcu_nocbs=` or cpuset partitions at baseline.
- [ ] Keep the messagebus on the normal scheduler unless profiling identifies a tiny native dispatcher thread whse RT policy is justified.
- [ ] Verify systemd directives against the exact Buildroot systemd version and confirm the intended unit property is active at runtime.

## 12.6 Phase 5 — cgroup memory policy, PSI and OOM handling

- [ ] Enable/verify cgroup v2 memory accounting and relevant controllers.
- [ ] Enable/verify PSI for CPU, memory and I/O (`/proc/pressure/*` and per-cgroup `*.pressure`).
- [ ] Record `memory.current`, `memory.peak`, `memory.events`, `memory.stat`, swap/zswap stats and high/max/OOM events for all workload classes.
- [ ] Establish actual resident working sets and define a small `memory.min` only for demonstrated critical working memory.
- [ ] Add `memory.low` for selected important-but-reclaimable services only where data supports it.
- [ ] Apply `memory.high` first to AI/background runaway cases; use `memory.max` for selected workloads after peak tests.
- [ ] Evaluate `memory.oom.group` for coherent model/worker groups.
- [ ] Validate `MemorySwapMax=`/swap/zswap policy; do not globally disable swap without evidence and do not let the critical wake path depend on slow swap-in.
- [ ] Reserve memory for systemd, journald, `systemd-oomd` and recovery/administration paths.
- [ ] Configure/validate `systemd-oomd`; investigate the actual behaviour if it reports no swap or degraded PSI pressure tracking.
- [ ] Define pressure-aware load shedding (reduce inference workers, stop prefetch, drop optional caches, defer indexing/downloads) before destructive OOM action where practical.
- [ ] Derive pressure thresholds by correlating cgroup/system PSI with voice-path latency; no copied example threshold is accepted without measurement.

### zswap and backing-swap implementation contract (AD-20)

- [ ] Inspect the exact pinned `rpi-7.3.y` Kconfig for `CONFIG_ZSWAP`, `CONFIG_ZSWAP_DEFAULT_ON`, compressor support and `CONFIG_ZSWAP_SHRINKER_DEFAULT_ON`; verify dependencies and the effective merged config.
- [ ] Enable zswap without adding zram as a competing swap tier.
- [x] Record the current QEMU zswap settings: enabled `Y`, compressor `lz4`, `max_pool_percent=20`, `accept_threshold_percent=90`, `shrinker_enabled=N`. These are prototype observations, not accepted production settings.
- [ ] Compare 10%, 15% and 20% pool caps under a bounded, repeatable workload before selecting a production value.
- [ ] Test the pressure-aware zswap shrinker where the target branch supports it; confirm pages can be reclaimed before the static pool cap is hit.
- [ ] Retain the 1 GiB `30-swap.conf` backing partition for the first comparison. Do not resize based on wear assumptions alone.
- [x] Implement and QEMU-test the per-boot encrypted backing-swap prototype: raw GPT backing partition, randomized dm-crypt mapping, swap formatted on the mapper; activation/reboot/stop/restart pass and only the mapper appears in `/proc/swaps`.
- [ ] Test failure/partial activation, first-boot/repart interaction, factory reset and physical-target behavior; ensure the raw partition can never be activated as plaintext swap alongside the mapper. The current setup uses a source-controlled service; do not assume `/etc/crypttab` is present in the `/usr`-only factory image.
- [ ] Record `/proc/vmstat`, zswap counters, per-cgroup `memory.stat`, `memory.events`, PSI, swap occupancy and block-device write deltas where supported.
- [ ] Compare disk-swap-only baseline with zswap/shrinker variants, including realistic OVOS bursts, incompressible data, memory pressure and swap-in/out churn.
- [ ] Correlate disk writes and CPU cost with wake/audio p95/p99/p99.9, XRUNs, thermal state, systemd-oomd response and service recovery.
- [ ] Keep cgroup `memory.zswap.writeback=0` as a later per-service experiment only; do not adopt it globally without demonstrating forward reclaim progress under incompressible/high-pressure conditions.

## 12.7 Phase 6 — service recovery and watchdogs

- [ ] Specify failure/recovery semantics for listener, messagebus, audio, STT/TTS/LLM workers and the OVOS supervisor.
- [ ] Use appropriate `Restart=`, `RestartSec=`, `StartLimitIntervalSec=` and `StartLimitBurst=` policies to contain repeated failures.
- [ ] Use `WatchdogSec=` only for daemons with a meaningful event-loop health heartbeat.
- [ ] Demonstrate that watchdog heartbeat cannot mask a deadlocked event loop.
- [ ] Verify hardware watchdog driver availability and safe reset behaviour on the RPi4 target before relying on it.
- [ ] Test failure escalation from load shedding and service restart through isolated workload termination to final watchdog recovery.

## 12.8 Phase 7 — audio driver and RT user-space validation

- [x] Smoke-test system-wide PipeWire/WirePlumber service startup and profile gating in QEMU on the current RT candidate; the VM has no emulated ALSA sound card.
- [ ] Validate the complete audio chain on physical RPi4 with the selected RT kernel, including ALSA/PipeWire/WirePlumber and supported hardware.
- [ ] Audit XVF3510/TAS5805M, I2S/TDM, DMA, IRQ, GPIO, regmap/clock and workqueue interactions as relevant to the selected hardware.
- [ ] Test threaded IRQ priorities, lock contention/priority inversion, sleeps in atomic contexts, completion callbacks and bounded critical sections.
- [ ] Measure audio open/start, first frame, capture/playback jitter, XRUNs and wake-word latency.
- [ ] Stress the audio path during CPU, memory, I/O, network and USB pressure and during thermal throttling.
- [ ] Keep RT native threads small, bounded, preallocated and free of unbounded I/O, memory allocation and Python callbacks.
- [ ] Evaluate `mlockall()`/prefaulting only for measured critical pages.
- [ ] Treat a native latency shim between audio/wake hardware and Python as a separate design proposal; implement only with demonstrated value and a bounded queue/API.

## 12.9 Phase 8 — CPU, IRQ and I/O tuning

- [ ] Record `/proc/interrupts`, `/proc/softirqs`, scheduler wakeups/migrations and CPU frequency before tuning.
- [ ] Tune process affinity and IRQ affinity one variable at a time, measuring interactions with USB, networking, storage and audio.
- [ ] Benchmark `io.weight`, `io.max` and `io.latency` where supported/effective by the actual storage device and I/O scheduler.
- [ ] Ensure model downloads/extraction, indexing, logging and cache rebuilds cannot destroy voice responsiveness.
- [ ] Do not enable a global performance governor or aggressively isolate a core unless measured evidence proves the benefit exceeds its power/throughput cost.

## 12.10 Phase 9 — hostile workload and recovery testing

- [ ] CPU saturation / scheduler churn while repeatedly triggering wake word.
- [ ] Slow leak, rapid memory allocations, process/thread explosion, large model allocation and cache growth.
- [ ] Swap/zswap pressure and verification of OOM containment.
- [ ] Large sequential/random I/O, model extraction and log storms.
- [ ] Network load/loss/reconnect, USB activity and audio device reset.
- [ ] Service kill, event-loop stall/deadlock and restart storm.
- [ ] Thermal saturation/throttling and return to normal frequency.
- [ ] Check that recovery reserve, logging and administration remain usable.
- [ ] Check that voice service remains responsive and AI/background work is constrained first.

## 12.11 Phase 10 — long-idle, soak and promotion

- [ ] Test wake behaviour after 1h, 24h, 72h, 7d and 14d idle.
- [ ] Complete 24h baseline run.
- [ ] Complete 72h stress run.
- [ ] Complete 7-day soak.
- [ ] Complete 14-day pre-release soak before making final long-duration claims.
- [ ] Compare boot, wake/audio p99, XRUN, throughput, RSS, pressure, restart/recovery, thermal and idle power between variants.
- [ ] Document explicit product latency budgets after baseline measurement and test against them.
- [ ] Defer `sched_ext`, CPU partitions, `NO_HZ_FULL` and RCU offload until baseline policies fail to meet justified targets.

## KRT acceptance criteria

KRT is not complete until all apply:

- [ ] Exact kernel source commit and effective config are reproducible.
- [ ] `CONFIG_PREEMPT_RT=y` is proven in the built kernel and the RT UKI boots on physical RPi4.
- [ ] PSI/cgroup/runtime enablement is proven; pressure metrics are recorded.
- [ ] Audio drivers and the wake path operate correctly under PREEMPT_RT.
- [ ] Fair-class workload policy, RT bandwidth safety, memory/PSI/OOM policy and recovery/watchdog hierarchy are source-controlled and validated.
- [ ] Under CPU, memory, I/O, network, USB and thermal load, wake/audio latency remains within approved measured budgets.
- [ ] Memory failures are contained to eligible workloads and the recovery reserve survives.
- [ ] Service/hardware-watchdog behaviour has been fault-tested.
- [ ] Throughput, thermal/idle-power and boot costs are understood, with no unacceptable regressions.
- [ ] 24h/72h/7d/14d test gates pass according to the intended release level.
- [ ] Machine-readable result bundle ties each claim to kernel commit, config hash, artifact hash and workload.

# 13. Security implementation roadmap

## 13.1 Baseline hardening

- [ ] Dedicated service users.
- [ ] `NoNewPrivileges=yes`.
- [ ] `ProtectSystem=strict`.
- [ ] `ProtectHome=yes` (use `tmpfs` only for a reviewed empty-home requirement; no real user data access).
- [ ] `PrivateTmp=yes`.
- [ ] `PrivateDevices=yes` for ordinary services without raw host-device requirements; hardware units use an explicit `PrivateDevices=no` + `DevicePolicy=closed` + `DeviceAllow=` exception.
- [ ] Kernel, clock and hostname protection settings.
- [ ] `RestrictSUIDSGID=yes` (this is the directive name; not `RestrictSUIDGUID`).
- [ ] `LockPersonality=yes`.
- [ ] `RestrictRealtime=yes` for ordinary daemons; approved RT/audio exceptions separately justified.
- [ ] `UMask=0077`, with explicit file/socket mode exceptions.
- [ ] `ProtectProc=invisible` after checking root/ptrace and kernel behavior.
- [ ] `SystemCallArchitectures=native`.

## 13.2 Device/network/capability restrictions

- [ ] `DevicePolicy=closed` where applicable.
- [ ] Explicit `DeviceAllow=` for hardware services.
- [ ] Empty capability bounding set for ordinary services.
- [ ] Service-specific network family policies.
- [ ] Local-only messagebus by default.

## 13.3 Syscalls / MDWE

- [ ] Trace real services across normal/error/recovery paths.
- [ ] Test `SystemCallFilter=@system-service` as a per-service allow-list starting point, as recommended by the pinned systemd documentation.
- [ ] Select and test `SystemCallErrorNumber=EPERM` versus process termination for each filtered service.
- [ ] Stage `SystemCallFilter=~@mount` where required to protect filesystem namespaces; confirm filter merge semantics and avoid adding broad `@mount`/`@privileged` allow groups.
- [ ] Stage `MemoryDenyWriteExecute` per service.
- [ ] Measure failures from Python, native, multimedia and ML dependencies.
- [ ] Do not require `auditd` in production solely for troubleshooting; provide an optional diagnostic approach for seccomp denials.

## 13.4 CI policy

- [ ] `systemd-analyze verify` for all generated units/drop-ins.
- [ ] `systemd-analyze security --offline` as a per-unit diagnostic baseline (not a score-only pass/fail gate).
- [ ] Custom policy checker for forbidden profiles and privilege changes.
- [ ] Diff expected users/capabilities/devices/writable paths/listeners/credentials and image policy.
- [ ] Inspect effective unit settings on the built target; do not rely on source unit files alone.
- [ ] Boot security test.
- [ ] Runtime security tests.
- [ ] Negative tests for denied file, device, network, namespace and syscall operations.
- [ ] Fault-injection security tests.

## 13.5 Portable Service and extension image hardening

See [`TODO/SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md) for the full design contract and acceptance matrix.

- [ ] Define a per-service hardening manifest schema and retain the manifest as a build/release artifact.
- [ ] Pin the target systemd version and confirm each selected directive is available and effective in that build.
- [ ] Prohibit the Portable Service `trusted` profile in production except for a documented, reviewed exception.
- [ ] Apply a reviewed baseline for filesystem, identity, capabilities, devices, network/IPC, syscall policy, resources and recovery.
- [ ] Keep `ProtectSystem=strict` and narrow state directories as the default for ordinary services; document every writable path.
- [ ] Test hardware/audio-specific exceptions against the hardware profile and performance test plan.
- [ ] Treat sysext as trusted host code, not an isolation boundary; keep extension paths unwritable by application services.
- [ ] Treat confext as security-sensitive configuration; produce semantic diffs and review changes to service, authentication, network, update and trust policy.
- [ ] Define explicit production image-policy behavior that rejects unprotected extension images where systemd's image policy applies; flags joined with `+` are alternatives, so require `signed` for protected partitions and allow `absent` only where the canonical layout permits it.
- [ ] Use `systemd-analyze image-policy` and positive/negative tests to verify the resolved `RootImagePolicy=`, `ExtensionImagePolicy=` and sysext/confext image policies on the pinned target systemd version.
- [ ] Prefer protected raw DDI images in production; restrict directory-based sysext/confext trees to controlled development unless an equivalent integrity contract exists.
- [ ] Fail image composition on unexpected Host/Runtime/service file overlaps or sysext file replacement/removal.
- [ ] Validate extension-release compatibility independently from authenticity, provenance and the Runtime ABI.
- [ ] Test rejection of modified, unsigned, incompatible and duplicated extension artifacts.
- [ ] Test rollback and recovery when extension activation fails.
- [ ] Validate all of the above with `systemd-analyze verify`, diagnostic security reports, custom policy checks, runtime property inspection and service functional tests.

---

### 13.6 Article-informed controls and source-controlled enforcement

The supplied Starkzarn Linux hardening checklist has been reviewed and mapped into `TODO/SYSTEMD-SERVICE-HARDENING.md`. The following tasks make the useful additions explicit without copying its Podman-specific example or weakening restrictions unintentionally.

- [ ] Keep all hardening units/drop-ins in source control and generate them through Buildroot/br2-external or project overlays; use live `systemctl edit` only for experiments whose result is committed back to source.
- [ ] Test `PrivateIPC=yes` for services that do not need shared SysV IPC/POSIX message queues; do not mistake it for `AF_UNIX` socket access control.
- [ ] Evaluate `RestrictNamespaces=`, `PrivateUsers=` and `ProcSubset=pid` per service; check user namespace support and `/proc` API dependencies.
- [ ] Evaluate `InaccessiblePaths=`, `NoExecPaths=`, `ReadOnlyPaths=` and `TemporaryFileSystem=` only where the required files, sockets and libraries are understood.
- [ ] Evaluate `IPAddressAllow=`, `PAddressDeny=`, `RestrictNetworkInterfaces=` and `SocketBindAllow=` for network-facing services when the target kernel's cgroup-BPF hooks support them. Test socket activation, DNS, loopback, network failover and the selected physical/internal network split.
- [ ] Evaluate `RestrictFileSystems=` only after confirming the target's required BPF-LSM/cgroup support and filesystem operations.
- [ ] Keep `AppArmorProfile=` optional/deferred until AppArmor is enabled in the kernel, profiles are shipped and loaded, and negative tests prove enforcement.
- [ ] Provide a controlled diagnostic build/profile for syscall-denial troubleshooting; validate `SystemCallLog=`/journald and whether audit/SECCOMP records are available. Do not add auditd to the production image only for troubleshooting.
- [ ] Reject unreviewed use of `SystemCallFilter=@system-service @mount @privileged` as a generic hardening recipe; the latter groups broaden the allowed syscall set.
- [ ] Run `systemd-analyze security` before/after per-unit policy changes, record diffs and triage exposure increases, but do not use a specific numeric score as the only pass/fail gate.
- [ ] Order first implementation by exposure: network-facing managment/UI endpoints and project-owned custom units/timers first, then other OVOS services and host daemons. Change one service/profile at a time so functional regressions can be attributed.

# 14. Supply-chain and release security

## 14.1 Reproducibility

- [ ] Pinned source revisions.
- [ ] Pinned Cargo lockfiles.
- [ ] Offline dependency builds.
- [ ] Source hashes.
- [ ] Toolchain version manifest.
- [ ] Reproducible release artifacts where technically achievable.

## 14.2 SBOM / provenance

- [ ] Generate SBOM for target image.
- [ ] Generate SBOM for Runtime/service artifacts.
- [ ] Record build provenance.
- [ ] Produce signed release manifest.
- [ ] Store provenance/attestation metadata.

## 14.3 Signing keys

- [ ] Define release signing key custody.
- [ ] Separate build and signing privileges.
- [ ] Define key rotation.
- [ ] Define revocation/recovery.
- [ ] Define emergency key procedure.
- [ ] Define anti-rollback policy.
- [ ] Test revoked/expired/older artifacts.

---

# 15. Updates and A/B

## 15.0 Accepted architecture decisions — 2026-10-20

- **A2:** Layer 2 Runtime and Layer 3 service artefacts use raw EROFS + Verity images; directory trees may be build intermediates but are not the chosen production distribution format.
- **B2 + partition layout (accepted 2026-10-21):** `systemd-sysupdate` is the selected seed installer. The mkosi factory image contains the 512 MiB ESP, XBOOTLDR, the `OVOS-SEED` partition, populated `usr-A` and matching `usr-verity-A`; the initial UKI is stored on XBOOTLDR and the ESP carries the minimal firmware boot chain. Bootstrap artifacts are not bundled into the factory image. First-boot `systemd-repart`, using immutable `/usr/lib/repart.d`, creates `usr-B`, `usr-verity-B`, the root Btrfs partition, `/home` and other configured GPT state partitions; first-boot setup creates `/var` as a subvolume within root. Obtaining/populating the seed contents, signed manifest/digest verification, retry and recovery remain open gates. Do not assume `CopyFiles=` can populate the already-existing `OVOS-SEED` partition. Host A/B update/rollback remains an implementation gate.
- **C1:** initially update the UKI and matching immutable `/usr`/Verity as one versioned release cohort, using A/B instances for both.
- **C2/C3:** independent Runtime/service/extension update policy remains a later implementation-design task.
- **D1:** the existing machine-profile-driven systemd generator remains authoritative for audio profile selection. Sysext/confext may supply optional machine-specific host additions without replacing the generator.
- **E2 direction:** Layer 4 is a separately versioned skill/plugin/application-artifact distribution class. The execution model is not yet frozen; both trusted in-process skills and selected separate-process Portable Services remain candidates.

## 15.0.1 First-boot seed installation

- [ ] Freeze the exact systemd/mkosi/repart revisions and validate raw EROFS + Verity image creation for Runtime, service and optional host-add-on artefacts.
- [ ] Resolve the systemd 262 `portablectl(8)` versus upstream `PORTABLE_SERVICES.md` raw-image wording difference; prove whether production Portable Service DDIs require a GPT data partition plus matching Verity partition(s), including exact partition types, image-policy and signature requirements. Do not assume a naked EROFS `.raw` is sufficient.
- [x] Select dedicated `OVOS-SEED` GPT partition as the preferred permanent seed destination; `/boot/ovos-artifacts` is not the permanent store.
- [x] Keep the dedicated `OVOS-SEED` GPT partition in the factory-image layout; `/boot/ovos-artifacts` is not the selected permanent seed store.
- [x] Keep bootstrap artifact payloads out of the generic factory image; the factory image creates the destination partition, not the payload source.
- [ ] Design the approved way to acquire and populate `OVOS-SEED` after first boot (for example, signed network/recovery acquisition or another explicitly approved source) without embedding bootstrap artifacts in the factory image, immutable `/usr`, ESP or XBOOTLDR.
- [ ] Define how the existing `OVOS-SEED` filesystem is populated safely and idempotently; do not assume `CopyFiles=` can fill a partition that already exists.
- [ ] Verify a signed local bootstrap manifest and every artifact digest before `systemd-sysupdate` installs anything; define invalid-seed retry/replacement and factory-reset recovery.
- [ ] Test that the selected initial UKI is loaded from factory-created XBOOTLDR; no temporary ESP UKI or migration step is part of the chosen design.
- [ ] Define local `systemd-sysupdate` source transfers with independent sysupdate components for independently versioned Runtime/services; install Portable Service images in `/var/lib/portables/` on the persistent root (target LUKS2 boundary blocked pending unattended unlock/recovery) and host extension candidates in private `/var/lib/ovos/extension-store/` and `/var/lib/ovos/confext-store/` (target LUKS2 root boundary blocked pending unattended unlock/recovery).
- [ ] Verify signed local `bootstrap-manifest.json`, every digest, image type, ABI/compatibility metadata and Verity policy before allowing sysupdate to install local seed content.
- [ ] Preserve each seed artifact's own version in its sysupdate filename; use the signed bootstrap manifest to bind the compatible initial set, not a synthetic common version for independent Runtime/service resources.
- [ ] Store versioned sysext/confext candidates in private `/var/lib/ovos/*-store/` directories; ensure only one selected active file per extension is visible in `/var/lib/extensions/` or `/var/lib/confexts/`. Do not assume `Verify=` authenticates local source directories; it authenticates signed remote SHA256SUMS manifests for URL sources.
- [ ] Ensure seed service waits for persistent root and validated `/var` subvolume; fail closed for missing/unexpected subvolume or failed machine-ID/repart checks. Root unlock remains deferred until unattended unlocking/recovery is solved; seed payload source/population must be separately accepted.
- [ ] Make first boot idempotent and ensure a normal reboot cannot overwrite a newer installed version with the seed copy.
- [ ] Define whether seeds are retained or removed only after a supported recovery, network reacquisition and factory-reset design exists.
- [ ] Size the system for ESP (existing 512 MiB, with only firmware boot chain on ESP), XBOOTLDR (UKI retention), `OVOS-SEED`, populated A `/usr`/Verity plus first-boot-created B `/usr`/Verity, persistent root (with `/var` subvolume), separate `/home`, swap, installed Runtime/service versions and update staging space. LUKS2 remains a blocked target policy until unattended unlock/recovery is accepted.
- [ ] Test first boot, second boot, offline recovery, factory reset, interrupted install, invalid signature, disk-full, wrong ABI and rollback.

## 15.1 Base image updates

- [ ] Prove first-boot `systemd-repart` creates `usr-B` and `usr-verity-B` (plus optional signature B slot) from immutable `/usr/lib/repart.d`, while the factory image supplies populated `usr-A`/`usr-verity-A`. `systemd-sysupdate` cannot create missing slots during an update, so the first-boot repart gate must finish before updates are enabled.
- [x] Decide to update UKI + matching immutable `/usr`/Verity as one initial release cohort, with UKI and `/usr` in A/B.
- [ ] Define release labels and source filenames so every UKI selects its matching `/usr`; preserve source partition UUIDs through the sysupdate `@u` pattern.
- [ ] Validate `mount.usr=dissect` + UKI `usrhash=` with both `/usr` slots present on the pinned systemd version.
- [ ] Validate all four Host `.transfer` definitions and `IMAGE_VERSION`/`%A` protection on the actual GPT image.
- [ ] Validate ESP/XBOOTLDR partition types, mount points, non-merging, UKI search path and boot counting on the actual EDK2 → systemd-boot chain.
- [ ] Gate boot-success blessing on the OVOS local health check; test the controlled reboot/watchdog path for failed health.
- [ ] Fault-inject incomplete transfer, corrupted UKI, invalid Verity metadata/hash, `/usr` mismatch, disk-full and three failed boots; demonstrate fallback.
- [ ] Preserve and test a separate recovery UKI or physical recovery path before production release.

## 15.2 Runtime / service updates

- [ ] Store installed Portable Service images under `/var/lib/portables/`; retain versioned sysext/confext images under private `/var/lib/ovos/extension-store/` and `/var/lib/ovos/confext-store/`. These paths are intended to be protected by the target LUKS2 root boundary, but production root/home encryption remains blocked until unattended unlock and recovery are designed and tested. Expose only one selected active extension per identity in `/var/lib/extensions/` or `/var/lib/confexts/`. Revisit a separate encrypted content DDI only with evidence.
- [ ] Update Layer 2 Runtime independently without rebuilding or replacing Layer 1.
- [ ] Update a Layer 3 Portable Service independently without rebuilding the Runtime when its declared ABI remains compatible.
- [ ] Reject or hold back a service update when its Runtime ABI contract is not satisfied.
- [ ] Use sysupdate components for independently versioned artifacts; use features for optional groups that must track a Host release in lock-step.
- [ ] Keep acquisition/installation separate from activation. Do not flip active versions until the candidate set passes signature, image-policy, ABI and compatibility checks.
- [ ] Test Runtime rollback independently and verify the compatibility of already-installed service extensions.
- [ ] Test service rollback independently while retaining the selected Runtime version.
- [ ] Update sysext/confext independently where used, respecting host ABI/profile compatibility and avoiding uncontrolled audio live-refresh.
- [ ] Preserve persistent service/skill state and define schema migrations; prove rollback works after migration or prohibit non-backward-compatible migration before commit.
- [ ] Fault-inject failed health checks, failed image attach, wrong signatures, mismatched `extension-release`, missing dependencies and low storage space.

---

# 16. Benchmark and promotion programme

## 16.1 Baselines

- [ ] Freeze current userspace baseline.
- [ ] Freeze current kernel baseline.
- [ ] Record boot time.
- [ ] Record service startup.
- [ ] Record audio latency/XRUNs.
- [ ] Record idle CPU/RSS.
- [ ] Record stress CPU/RSS.

## 16.2 Candidate matrix

- [ ] Cortex-A72 O2.
- [ ] Cortex-A72 O3.
- [ ] Cortex-A72 O2 + ThinLTO.
- [ ] Cortex-A72 O3 + ThinLTO.
- [ ] Cortex-A72 O3 + ThinLTO + PGO.
- [ ] Rust O2 + ThinLTO.
- [ ] Rust O3 + ThinLTO.
- [ ] CPython Runtime baseline using the supported Buildroot/toolchain configuration.
- [ ] CPython PGO candidate; verify the cross-build profile-generation path first.
- [ ] CPython PGO + LTO/ThinLTO where supported by the selected compiler/linker.
- [ ] Compare glibc allocator with jemalloc only as a measured Runtime variant.
- [ ] Use representative OVOS import/startup, asyncio, messagebus and native-module workloads rather than relying on generic Python benchmarks alone.
- [ ] Keep production, profile-generation and debug/diagnostic build profiles separate.
- [ ] allocator variants where worthwhile.
- [ ] Through current systemd-repart, compare uncompressed EROFS, LZ4, LZ4HC level 9, and Zstandard level 1 plus one higher level on identical payloads; begin with the default physical cluster.
- [ ] Record active repart definition, systemd-repart and mkfs.erofs versions, the actual mkfs invocation, and final merged kernel decoder config. The historical Buildroot repository link is not evidence of current capabilities.
- [ ] Only if the first comparison warrants it, test LZMA or DEFLATE/libdeflate and measure target CPU cost.
- [ ] After codec baseline, test fragments, ztailpacking, dedupe and metadata compression independently. Use a reviewed custom mkfs path for features not exposed by the documented repart interface; do not use all-fragments as the default latency candidate.
- [ ] Treat explicit cluster-size tuning and per-file compression hints as custom-path experiments, not direct `repart.d` toggles.
- [ ] Initrd: existing Zstandard settings and LZ4 alternative where supported; record compressed cpio/UKI size and repeated physical RPi4 boot timings.
- [ ] Native ARM64 codec microbenchmarks as supporting evidence only; do not substitute `lzbench` throughput for cold/warm small-file, EROFS/Verity, Btrfs I/O or boot measurements.
- [ ] Benchmark Btrfs root `/` (containing the `/var` subvolume) and separate `/home` independently: no compression, LZO, `zstd:-5` (if supported), `zstd:1`, and `zstd:3`. Measure `/var` workloads separately but do not treat `/var` as an independent partition; expand candidates only if initial evidence justifies it.
- [ ] Prove the difference between mkfs-time Btrfs compression (`systemd-repart Compression=` with populated `CopyFiles=` input) and runtime compression mount options. Record exact `mkfs.btrfs` command and effective runtime options.
- [ ] Measure Btrfs logical/physical size, compression ratio, metadata overhead, random and sequential reads/writes, small writes, `fsync`, CPU time, I/O latency, and audio/wake impact on physical RPi4; repeat SD and USB separately.
- [ ] Ensure each candidate's test data was written under that candidate's policy; changing mount options alone does not recompress existing extents.
- [ ] Decide per-partition settings only after target measurements; do not assume `/`, `/var`, and `/home` should share one codec/level.

## 16.3 Promotion gate

- [ ] Performance neutral or better.
- [ ] No unacceptable memory increase.
- [ ] No security regression.
- [ ] No reliability regression.
- [ ] Boot/recovery tests pass.
- [ ] Reproducibility gate passes.

---

# 17. Release readiness

## 17.1 Production image

- [ ] No unnecessary BusyBox functionality.
- [ ] No compiler toolchain.
- [ ] No unnecessary headers/build tools.
- [ ] No development debugger/tracer tools in base image.
- [ ] One provider per capability.
- [ ] No unexplained writable paths.
- [ ] No unexplained capabilities.

## 17.2 Boot / image

- [x] Source-built EDK2 integration.
- [x] Prototype boot to login on physical RPi4 and QEMU (not full M2 acceptance).
- [ ] Complete UKI manifest/content validation.
- [ ] Immutable `/usr`.
- [ ] Explicit `/var` and `/home`.
- [ ] Verified image.
- [ ] Signed boot chain.

## 17.3 Runtime / services

- [ ] Runtime ABI documented.
- [ ] Runtime representation selected experimentally.
- [ ] At least oe Portable Service in production path.
- [ ] Service sandboxing validated.
- [ ] Service update/rollback validated.

## 17.4 Operational

- [ ] Hardware profile selected and validated.
- [ ] Health/recovery checks pass.
- [ ] Long-duration tests pass.
- [ ] SBOM/provenance published.
- [ ] Release signing/key policy validated.
- [ ] Security/performance CI gates enabled.

---

# 18. Architecture decision register

These are the items that require a conscious final selection or prototype result.

## AD-07 — Layer 2 Runtime construction and composition

**Decision (2026-10-20):** build Layer 2 in a separate Buildroot output root and use it as the base image for Layer 3 Portable Service extension images; distribute Runtime/service artefacts as raw EROFS + Verity images. This is not the same as a host `systemd-sysext`. Use `systemd-sysupdate` for first-boot seeding and initial A/B Host cohort updates.
**Open validation:** exact systemd v262 attachment/metadata/image-policy behaviour; local seed-manifest verification; image sizing/storage; ABI checks; skill execution model; health confirmation and rollback.  
**Required before:** production Portable Service architecture freeze.

## AD-08 — Shell

**Current:** Bash is the safe compatibility baseline; Dash is a benchmark candidate.  
**Required before:** claiming shell minimisation complete.

## AD-09 — D-Bus implementation

**Current:** the research requires a deliberate implementation choice but does not identify a final provider.  
**Required before:** final production package minimisation.

## AD-10 — Privileged PHAL broker

**Current:** root-capable admin process is transitional.  
**Required before:** production security freeze.
## AD-11 — TPM2 measured boot / attestation

**Current:** measured oot/attestation is deferred until the signed Secure Boot + Verity chain is proven. This is separate from the unresolved choice of hardware used to unlock encrypted data volumes.  
**Required before:** high-assurance attestation claims.

## AD-12 — Anti-rollback

**Current:** required but not yet fully specified.  
**Required before:** production update channel.

## AD-13 — Plugin process isolation

**Decision direction (2026-10-20):** Layer 4 is a separately versioned skill/plugin distribution class (E2 direction), but packaging does not equal isolation. In-process skills remain trusted code. Benchmark the memory/performance cost against individual `ovos-skill-launcher` processes packaged as selected Portable Services. Disable production runtime pip/uv/Git installation; update signed artefacts through the system update control plane.
**Required before:** treating community/untrusted plugins as an isolated trust domain or freezing the skill artifact schema.

## AD-14 — Rust toolchain and target package placement

**Current:** audit the actual Buildroot selections before moving packages. Build-time `rustc`/Cargo and kernel Rust requirements are separate from target Rust runtime libraries.  
**Required before:** changing the existing Rust-related Host package selection or claiming kernel Rust support is validated.

## AD-15 — Network ownership domains

**Decision:** NetworkManager owns physical interfaces/Wi-Fi. `systemd-networkd` owns only explicitly assigned OVOS-created internal virtual links/bridges. Never co-manage one link with both. Use non-overlapping RFC1918 CIDR ranges; current direction is a controlled slice of `172.16.0.0/12` internally, and `192.168.0.0/16` only as a possible physical-site convention. Subnet choice, route/DNS interactions and collision handling remain open implementation work.

## AD-16 — Data-at-rest encryption policy

**Decision:** persistent confidential data is targeted for per-device LUKS2 encryption on root `/` (thereby covering `/etc` and the `/var` subvolume) and independent `/home`; installed Portable Service storage under `/var/lib` would be covered by root encryption. Keep ESP/boot artifacts readable and secret-free; protect immutable Host `/usr` with signed boot + dm-verity instead of default LUKS. Generic release images must not ship shared production data keys. The policy is accepted; production implementation is blocked until unattended unlock, provisioning and recovery have been designed and tested.

## AD-17 — Portable Service storage boundary

**Open:** choose a dedicated `OVOS-CONTENT` DDI or store Runtime/service images under `/var/lib` on the persistent root filesystem. Root + `/var` encryption remains blocked pending a fully unattended unlock/recovery design. Compare update/rollback lifecycle, filesystem ownership, integrity verification, first-boot setup, recovery and partition-sizing implications.

## AD-18 — Device-bound encrypted-volume unlock

**Open:** compare the official Raspberry Pi Secure Boot Provisioner/device-unique OTP-secret route with systemd/cryptsetup TPM2 and physical recovery/unlock approaches. The provisioner documents Raspberry Pi 4-family support, but compatibility with the project EDK2/UEFI/systemd-boot/UKI chain, the separated `/usr` and data volumes, and the required `/var` unlock order must be proven on target hardware. Do not assume its documented whole-root/image flow can be inserted unchanged.


## AD-19 — Portable Service and extension hardening

**Decision:** production Portable Services require a reviewed per-service sandbox/privilege manifest; `trusted` is not an accepted production default. The ordinary-service baseline includes `UMask=0077` and `RestrictRealtime=yes`, with approved audio/RT exceptions recorded individually. Syscall filters, MDWE and cgroup-BPF network controls are promoted per service only after compatibility and negative tests. sysext/confext are trusted host-code/configuration artifacts, not process isolation. Production image activation must enforce an explicit integrity policy and check provenance, compatibility, file overlap and rollback. `systemd-analyze security` is diagnostic/triage, not the sole release gate.

**Open implementation detail:** validate the exact `systemd.image-policy(7)` policy syntax and verification trust chain against the pinned Buildroot systemd version, then prove that unprotected or modified artifacts are rejected on target.

## AD-20 — zswap and backing swap

**Decision direction:** use kernel zswap as the compressed RAM tier ahead of disk-backed swap; do not make zram-plus-disk-swap the default. The current QEMU runtime reports a 20% pool cap, 90% acceptance threshold and disabled shrinker. Treat these as prototype observations; benchmark 10%, 15% and 20%, and enable the pressure-aware shrinker only if supported by the pinned kernel and validated under bounded pressure/reclaim tests. Preserve the current 1 GiB backing partition as a baseline until usage and write counts justify resizing. Production backing swap must not persist plaintext memory; evaluate per-boot randomized dm-crypt swap and prove the raw partition cannot be activated directly.

**Open:** exact kernel symbols/compressor and production cap, shrinker behaviour, failure/recovery and factory-reset cases for the source-controlled encrypted-swap service, GPT/repart interaction, and performance/long-duration results. The current QEMU prototype passes activation, reboot, stop and restart. Zswap page storage has been observed, but reduced block-device writes have not been demonstrated.

## AD-21 — Artifact-specific compression

**Decision direction:** no blanket compressor/level for every layer. Current upstream systemd-repart documentation exposes EROFS `Compression=` and `CompressionLevel=` settings for LZ4, LZ4HC, LZMA, DEFLATE, libdeflate and Zstandard. This supersedes the previous incorrect inference from a historical OVOS Buildroot image-build repository. Reproduce the latest reported `Compression=zstd` `/usr` baseline first, then benchmark uncompressed EROFS, LZ4, LZ4HC and explicit Zstandard levels for cold/random small-file reads using the default physical cluster. Verify the actual systemd-repart/`mkfs.erofs` versions and final kernel decoder config. The documented repart interface does not directly expose per-file compression hints, explicit cluster sizing or all advanced mkfs options; those require a separate reviewed integration. Compare the current Zstandard initrd with alternate levels and LZ4 in the real boot path. Use Zstandard on release/update archives when appropriate. Add a separate Btrfs benchmark for writable `/`, `/var`, and `/home`; distinguish build-time `mkfs.btrfs --compress` from runtime mount compression and do not assume one policy suits all three. Kernel Image compression and zswap page compression remain independent.

**Open:** exact EROFS codec/level and measured latency/size trade-off; Btrfs codec/level and runtime mount policy for `/`, `/var`, `/home`; whether a custom mkfs path for per-file hints, explicit cluster sizing, fragments/ztailpacking/dedupe or metadata compression is worthwhile; initrd codec/level and archive-specific levels. The x86-64 `lzbench` figures are shortlist evidence only; the physical RPi4 cold/warm filesystem and boot benchmark matrix in `COMPRESSION.md` is required before promotion.

---

# 19. Recommended execution order

```text
M0  Baseline / evidence freeze
 |
v
M1  Buildroot -> mkosi contract
 |
v
M2  RPi4 UEFI -> UKI vertical slice
 |
v
M3  Immutable GPT + /var + /home
 |
v
M4  machine-id + /var proof
 |
v
M5  Layer 2 Runtime build + ABI manifests
 |
v
M6  Portable Service base + service-extension primitive
 |
v
M7  Runtime layering validation + measurements / ADR
 |
v
M8  messagebus Portable Service
 |
v
M9  remaining services
 |
v
M10 independent updates / A-B
 |
v
M11 integrity / trust / signing / TPM policy
 |
v
M12 production release architecture
```

Parallel tracks:

```text
userspace minimisation
hardware abstraction
KRT: Linux 7.3 + PREEMPT_RT (QEMU candidate booted; reconcile exact config/artifacts, then physical hardware and latency acceptance)
security profiles
benchmark automation
data-at-rest encryption / device provisioning (M13)
```

These parallel tracks must not silently invalidate the M1-M5 contracts.

---

# 20. Additional work that should be added to the original research programme

### Artifact compression (AD-21)

- [ ] Pin and document the exact compressed-artifact inventory and parameters for Host EROFS, writable Btrfs `/`, `/var`, `/home`, initrd/UKI, Runtime/service images and release/update archives.
- [ ] Benchmark uncompressed EROFS, LZ4, LZ4HC and Zstandard through the current systemd-repart path on physical RPi4 with identical payloads and dm-verity enabled.
- [ ] Pin systemd-repart, `mkfs.erofs` and kernel decoder config; use a reviewed custom integration only if per-file hints or other non-exposed mkfs options are justified.
- [ ] Measure fragments, ztailpacking and dedupe independently after the codec baseline.
- [ ] Benchmark initrd codec/level alternatives with repeated cold boots and final UKI sizes.
- [ ] Record target results, selected codec/level rationale, hashes and rollback artifact in `COMPRESSION.md` and the release manifest.

The source material is very strong on OS/runtime architecture. The following areas were under-specified enough to deserve explicit roadmap items:

### Supply-chain governance

Key custody, signing separation, rotation, revocation, emergency release and anti-rollback are not yet described with the same precision as the filesystem and service architecture.

### Release provenance

The project needs a single release manifest that ties together source revisions, build environment, package set, kernel, EDK2, DTBs, firmware, Runtime, image digest and signing metadata.

### Configuration migration

`/etc`, `systemd-confext`, versioned hardware profiles and service configuration need an explicit forward/backward migration policy, especially when old state survives a base-image rollback.

### Factory reset / device lifecycle

The first-boot machine-ID/root-state research identifies factory reset as a test case; it should become a defined product operation with explicit semantics for credentials, logs, pairing, cached models and hardware identity.

### Hardware security lifecycle

Firmware version policy, device replacement, profile migration and unsupported hardware behaviour should become a defined lifecycle rather than ad-hoc board support.

### Operational conformance

Create an automated “OVOS OS Conformance” suite that checks boot, filesystem layout, services, security, hardware profile, updates, rollback and performance invariants on every release candidate.

---

# M13 — Encrypted persistent storage and device provisioning

## Accepted policy

- [x] Adopt per-device LUKS2 encryption as the target for persistent confidential data.
- [x] Keep the ESP and required pre-boot artifacts readable and free of secrets.
- [x] Protect immutable Host `/usr` with the signed boot chain and dm-verity rather than default LUKS encryption.
- [x] Require encrypted storage for persistent Runtime/Portable Service artifacts, whichever storage boundary is selected.
- [x] Prohibit shared production data-volume keys and secrets in generic images/factory defaults.

These are architecture-policy decisions, not implementation-complete checkboxes. Acceptance of the milestone requires the tests below.

## Open implementation work

- [ ] Keep production LUKS2 for root + `/var` and independent `/home` blocked until unattended per-device unlock, recovery and provisioning are designed and tested. Do not use manual password entry as the normal boot route.
- [ ] After the unattended unlock/recovery design gate passes, select/test LUKS2 format, cipher and options on actual RPi4 storage.
- [ ] Compare Raspberry Pi Secure Boot Provisioner/device-unique OTP-secret provisioning with a systemd/cryptsetup TPM2 option; do not assume the stock Pi bootflow integrates with EDK2/UEFI/UKI.
- [ ] Define per-device provisioning, recovery key custody, key rotation, revocation and factory-reset semantics.
- [ ] Once root encryption passes the unattended unlock/recovery gate, decide whether installed images stay under `/var/lib` or require a dedicated `OVOS-CONTENT` DDI.
- [ ] Validate mkosi custom repart definitions for Portable Service/extension images with the project systemd version and PR #4484 support.
- [ ] Ensure dm-verity metadata/signatures still validate when the selected encryption layout is used.
- [ ] Test cold boot, reboot, unlock failure, absent hardware/token, corrupted header, update/rollback, factory reset and cloned images.
- [ ] Test that no secret leaks into the generic image, ESP/UKI/initrd, factory defaults, logs, core dumps or unencrypted swap.
- [ ] If backing swap is used, prove that per-boot encrypted/ephemeral swap is the only active swap device and that its activation, teardown and factory-reset behaviour are correct.
- [ ] Benchmark encrypted storage throughput, unlock latency, CPU use and audio/wake-word behaviour under I/O load.

### M13 acceptance

- [ ] Unique device unlock material is provisioned and is never distributed in a generic release image.
- [ ] Root (including `/etc` and the `/var` subvolume) and `/home`, plus the selected Portable Service storage boundary, are encrypted and recoverable after the unattended unlock/recovery gate passes.
- [ ] Boot/update/rollback/recovery/factory-reset behaviour is repeatable on target hardware.
- [ ] The solution is compatible with the signed boot chain, Verity, first-boot machine-ID persistence, root-repart idempotence and image-update architecture.
- [ ] Performance and audio-latency acceptance tests pass on the target storage medium.

---

# 21. Roadmap completion criteria

Detailed data-at-rest encryption policy and M13 acceptance tests are maintained in [`ENCRYPTION.md`](ENCRYPTION.md). Swap/zswap configuration and measurement are specifie in [`PERFORMANCE.md`](PERFORMANCE.md) under section 12. For KRT, retain kernel boot diagnostics with the exact Buildroot source, merged configuration, UKI and image manifest; raw boot logs are evidence, not a substitute for reproducible artifact provenance.

The roadmap is complete only when all of the following are proven on supported hardware:

- [ ] Build is reproducible enough for the declared release level.
- [ ] Boot artifacts are source-built and signed.
- [ ] Immutable filesystem and persistent-state semantics are correct.
- [ ] Machine identity and `/var` behaviour are deterministic.
- [ ] Layer 2 has an independent Buildroot defconfig/output root and reproducible Runtime artifact.
- [ ] Runtime package/filesystem/ABI manifests are generated and checked.
- [ ] Layer 1 remains free of Python.
- [ ] Runtime ABI is stable and tested.
- [ ] Runtime-base + service-extension Portable Service packaging is operational.
- [ ] Service sandbox policy is enforced in CI.
- [ ] Hardware abstraction hides Linux enumeration details from applications.
- [ ] RT/resource management preserves the voice path under load.
- [ ] Userspace minimisation removed unnecessary duplicate functionality.
- [ ] Performance and memory-safety promotions are evidence-based.
- [ ] Updates are atomic, verified and rollback-capable.
- [ ] Signing-key lifecycle and anti-rollback are documented.
- [ ] Long-duration resilience has been demonstrated.

---


## Research-source consolidation note — 2026-10-20

The following older attachments were reviewed and their still-valid findings were checked against the canonical documents: `OVOS-Architecture-Research-Baseline-v3.3.md`, `OVOS-Architecture-GAP-Analysis-v3.3-Implementation-Baseline.md`, `OVOS-systemd-immutable-service-architecture-research.md`, `OVOS-systemd-security-profiles-plan.md`, `OVOS-hardware-abstraction-plan.md`, `OVOS-architecture-package-minimisation.md`, `OVOS-Userspace-Performance-Memory-Safety-Research-2026.md`, `OVOS-Userspace-Source-Changes-2026.md`, `OVOS-Userspace-Benchmark-Matrix-2026.md` and `OVOS-Linux-7.3-PREEMPT-RT-Resource-Management-Plan.md`.

Durable items now reflected in the canonical set include: hardware-profile schema/identification/role/readiness; explicit low-memory-vs-process-isolated skill trade-offs; production prohibition on runtime package installation; artifact-level SBOM/provenance/signature and ABI manifests; first-boot seed and local-source signature gates; UKI+`/usr` cohort A/B; and distinct systemd-sysupdate component/feature semantics. The September GAP report's repository-specific implementation status is historical and must not overwrite this roadmap's newer evidence snapshot. Proposed source snippets and package replacements remain candidates until the current Buildoot revision, active config and actual final rootfs prove them safe.



## External reference follow-up — AstrOS comparison (2026-11-03)

The approved comparative research and implementation gates are tracked in [TODO/ASTROS-COMPARATIVE-RESEARCH.md](TODO/ASTROS-COMPARATIVE-RESEARCH.md). This is an investigation track and does not supersede accepted architecture decisions.

- [ ] Validate explicit systemd image policies and image filtering for Host, Runtime and Portable Service classes; include negative tests for unprotected, unsigned and mismatched images.
- [ ] Compare UKI-embedded Host `usrhash` against a separate Verity signature partition; decide Host and DDI trust models independently.
- [ ] Validate sysupdate transfers, UUID/slot binding, boot counting and Host cohort behavior on pinned systemd.
- [ ] Preserve OVOS functional boot-health gate and prove failed health causes controlled reboot/watchdog before blessing.
- [ ] Define CI build, image, signature, Verity, ABI, QEMU, update and rollback checks; isolate production signing from untrusted PR jobs.
- [ ] Verify remote manifest signature filename/trust-anchor contract; implement separate local seed-source verification.
- [ ] Investigate TPM2 signed PCR policy with initrd-only policy reference for later x86-64; keep RPi4/5 provider qualification separate.
- [ ] Define signing-key role separation, custody, rotation, revocation and recovery.
- [ ] Prototype sysupdate features for optional Host extensions without weakening Layer 1–4 boundaries.
- [ ] Define and test factory-reset data-retention and headless recovery-key handover.

Do not block active Layer 2 Runtime implementation on later x86-64 TPM research. No task is complete until evidence and target-specific acceptance criteria are recorded in the comparative TODO and canonical companion documents.
