# OpenVoiceOS Immutable OS — systemd main-branch research (Layer 2 implementation review)

**Document type:** Upstream systemd source/commit/PR audit cross-referenced with the active Layer 2 Runtime implementation  
**Review date:** 2026-11-04  
**Repository branch:** `work/l2-runtime-implementation`  
**Branch HEAD at review:** `e21eaeece0999a9f8f3a92531c5f25fa0d2f28a7`  
**Branch relationship:** 4 commits ahead / 14 commits behind `main`; diverged from common ancestor `a7b909fa4f2f351c1dd6c7304115961e769b7289`  
**Upstream:** `systemd/systemd` main, inspected 2026-11-04  
**Primary target:** Raspberry Pi 4 / BCM2711 / AArch64 / Cortex-A72  
**Follow-on targets:** Raspberry Pi 5; x86-64 UEFI + TPM2 where supported  
**Status:** RESEARCH — implementation-specific findings and integration gates; do not equate open upstream PRs with released functionality

---

## 0. Executive summary

This revision supersedes the earlier systemd-main audit because the active development branch contains meaningful implementation work absent from the earlier `main` snapshot.

The branch now contains a concrete Layer 2 Runtime build pipeline:
- separate Buildroot output roots for Layer 1 Host and Layer 2 Runtime;
- a dedicated `ovos_runtime_defconfig` with AArch64/Cortex-A72, glibc and Python;
- Runtime-specific post-build logic creating Portable Service root layout and `os-release`;
- a Runtime manifest generator producing package, filesystem and ABI evidence;
- separate mkosi profiles for Host disk images and Portable Runtime images;
- signed Verity Portable DDI configuration;
- Makefile orchestration to build the Runtime, package it as a Portable DDI, stage it into Host build input and create the Host image;
- first-boot seed install units and a Runtime sysupdate transfer targeting `/var/lib/portables`.

This changes the order of importance in the upstream audit. The highest priorities now are:
1. **Portable DDI image trust and policy enforcement** — `mkosi.conf.d/20-runtime-portable.conf` requests `Verity=signed`; the Host must require and verify that protection at attach time. PR #44592 is directly relevant.
2. **Seed-to-sysupdate transaction** — the branch mounts `OVOS-SEED` read-only and invokes `systemd-sysupdate --component=runtime --transfer-source=/run/ovos_seed update`. This exact command, transfer-file search path, component selection, version discovery, mount ordering, destination and trust verification need end-to-end tests.
3. **Varlink is the future control API, not a requirement for this firstboot CLI invocation.** Avoid an experimental sysupdated D-Bus client in future UI/coordinator work, but do not unnecessarily replace a suitable local CLI call.
4. **UAPI.16 manifests and matching metadata** — #44564 (merged), #44566 (merged), #44292 (open) and #44605 (open) are complementary developments. These extend, but do not replace, the current project-specific JSON manifests.
5. **Vendor unit activation and firstboot reliability** — the seed launcher and firstboot credentials/headless path are now actual boot-chain components. #44606 and #44462 are merged; #44466 is still open.
6. **Service hardening and resource management** — #44617 (merged io_uring sandbox parity) and #44347 (open OOM attribution and `Restart=on-oom-kill`) matter as Layer 3 services gain explicit resource boundaries.

### Important branch-specific caveats

- The branch uses `mkosi.conf.d/10-host-disk.conf` and `mkosi.conf.d/20-runtime-portable.conf`; review both profiles, not the old single-file configuration.
- The Host profile still includes `rd.systemd.mask=dbus.socket` and `rd.systemd.mask=dbus.service`. This conflicts with the project requirement to keep DBus available unless a narrowly scoped initrd-only rationale is documented and verified.
- `mkosi.repart/06-ovos-seed.conf` now contains `CopyFiles=/ovos-seed:/`, while `make seed` stages a Runtime DDI under `buildroot.output/seed-staging/`. This materially differs from earlier documentation stating that the factory image contains an empty seed partition. The final GPT must be inspected before treating either description as accepted truth.
- This review is based on GitHub branch contents and metadata. No new Buildroot, mkosi or QEMU/physical execution was performed in this audit. Source-level implementation presence is not runtime proof.

No accepted architecture is silently changed by this report.

---

## 1. Scope and repository audit

### 1.1 Branch relationship

At review:
- `work/l2-runtime-implementation` HEAD: `e21eaeece0999a9f8f3a92531c5f25fa0d2f28a7`
- `main` was 14 commits ahead of this branch and the branch was 4 commits ahead of `main`.
- The refs had diverged; this is not a simple feature branch containing the latest main tree.

The branch contains these important implementation additions:
- `buildroot.external/configs/ovos_runtime_defconfig`
- `buildroot.external/scripts/runtime-post-build.sh`
- `buildroot.external/scripts/generate-runtime-manifests.py`
- `mkosi.conf.d/10-host-disk.conf` and `mkosi.conf.d/20-runtime-portable.conf`
- `buildroot.external/rootfs-overlay/usr/lib/sysupdate.runtime.d/10-ovos-runtime.transfer`
- `ovos-seed-install.service`, `ovos-seed-install-launch.service` and `run-ovos_seed.mount`
- Makefile targets for Layer 1/Layer 2, Runtime DDI, seed staging and full distribution image.
- Host repart definitions relocated under `mkosi.host.extra/usr/lib/repart.d/`.

### 1.2 Canonical files and issues

The branch versions of `ARCHITECTURE.md`, `DEVELOPMENT.md`, `SECURITY.md`, `ENCRYPTION.md`, `PERFORMANCE.md`, `ROADMAP.md`, and the relevant TODO documents were included in the cross-reference.

Relevant surfaced repository issues:
- [#2 — Layer 2–4, systemd image lifecycle and update research](https://github.com/j1nx/OS/issues/2)
- [#3 — Device-Bound Storage Encryption](https://github.com/j1nx/OS/issues/3)
- [#4 — Systemd service and extension hardening](https://github.com/j1nx/OS/issues/4)
- [#5 — Image, first-boot and update chain](https://github.com/j1nx/OS/issues/5)
- [#6 — OVOS Audio, MPRIS, KDE Connect and Network Audio Services](https://github.com/j1nx/OS/issues/6)
- [#7 — First-Boot Setup Wizard Research](https://github.com/j1nx/OS/issues/7)
- [#8 — Unseenet research and optional integration](https://github.com/j1nx/OS/issues/8)

Issue search is not a guaranteed complete enumeration of every issue; these are the relevant active discussions surfaced by the audit.

---

## 2. What the branch implements now

### 2.1 Separate Buildroot layers

The Makefile defines `LAYER1_OUTPUT=buildroot.output` and `LAYER2_OUTPUT=buildroot.output-runtime`. The Runtime uses a separate `ovos_runtime_defconfig`, and Makefile guards check that each output directory uses its matching defconfig. This aligns with the Layer 2–4 research and is an important implementation milestone.

### 2.2 Runtime Buildroot profile

The Runtime defconfig selects AArch64/Cortex-A72, Buildroot glibc, Linux 7.3 headers, binutils 2.47 and GCC 16 tracks, Python 3, selected OpenSSL functionality, and a minimal Portable Service root with no init system, BusyBox or target shell.

**systemd implication:** the Runtime is a Portable Service root, not another systemd host. Do not add host PID 1, udev, network management or another init system merely to make it resemble a VM.

**Open gate:** the defconfig is an input, not proof of the resolved `.config`. Existing reported build evidence includes Python 3.14.9, SOABI `cpython-314-aarch64-linux-gnu` and 65 inspected ELF files; reproduce those values from the exact branch HEAD and retain manifests.

### 2.3 Runtime post-build

`runtime-post-build.sh` creates Portable Service mountpoint directories, sets sticky permissions on `/tmp` and `/var/tmp`, ensures regular `/etc/machine-id` and `/etc/resolv.conf` files, and writes `/usr/lib/os-release` with OVOS ID/version/architecture and `SYSEXT_LEVEL`.

Review gates:
- [ ] Confirm the empty Runtime `/etc/machine-id` is intentional and no Host machine-id is copied into Runtime.
- [ ] Confirm whether an empty regular `/etc/resolv.conf` is the intended portable root contract.
- [ ] Validate `os-release` and `SYSEXT_LEVEL` compatibility using the exact systemd version.
- [ ] Keep product version separate from ABI compatibility level.

### 2.4 Runtime manifests

`generate-runtime-manifests.py` produces `packages.json`, `usr-files.json` and `runtime-abi.json`. It collects package provenance, repository/build tree identifiers, defconfig and resolved `.config` hashes, rootfs tar digest, filesystem inventory, Python sysconfig/SOABI, native extension data, ELF class/machine/interpreter/needed libraries and symbol-version requirements. It explicitly says AArch64 target runtime tests have not been run.

These JSON manifests are project-specific evidence. They are not UAPI.16 DDI manifests and are not automatically signed. Keep four distinct concepts:
1. package/build/ABI inventory;
2. systemd UAPI.16 filesystem/partition manifests;
3. SBOM;
4. release signature and provenance envelope.

Actions:
- [ ] Add exact systemd, mkosi, kernel and Buildroot commit/version evidence to build identity.
- [ ] Add mkosi profile/invocation and Runtime DDI SHA-256 after image creation.
- [ ] Add signer/key identifier and Verity root hash/signature metadata without exporting private keys.
- [ ] Preserve target runtime tests as a distinct evidence class.
- [ ] Evaluate UAPI.16 as an additional manifest type, not a replacement for project JSON.

### 2.5 mkosi Host and Runtime profiles

Common `mkosi.conf` sets `MinimumVersion=27~devel`, custom distribution/arm64, Buildroot host-tool paths and Verity key/certificate settings.

The Host disk profile consumes Layer 1 rootfs, kernel assets, Host extras and staged seed files; builds the signed UKI; and currently masks DBus socket/service in the initrd command line.

The Runtime profile matches `Format=portable`, consumes Layer 2 rootfs tar, writes to `buildroot.output-runtime/ddi`, sets `ImageId=ovos-runtime`, and declares `Verity=signed`.

Actions:
- [ ] Confirm how the exact mkosi 27~devel revision maps `Verity=signed` into the final DDI, including hash/signature placement.
- [ ] Confirm the Runtime image contains only expected Portable Service root content.
- [ ] Confirm output naming exactly matches the Makefile's `ovos-runtime_<version>.raw` expectation.
- [ ] Verify the resulting image is recognised by the Host's portable service manager and image policy.

### 2.6 Makefile packaging and seed staging

The branch's orchestration sequence is:
1. build Layer 1;
2. build Layer 2 and generate manifests;
3. create Runtime DDI with Layer 1 mkosi host tools;
4. copy Runtime DDI to `buildroot.output/seed-staging/ovos-runtime_<version>.raw`;
5. build final Host disk with mkosi.

This is materially different from prior documentation that says the factory image contains an empty `OVOS-SEED` partition with no payload. The implementation branch adds `ExtraTrees=buildroot.output/seed-staging:/ovos-seed` and `CopyFiles=/ovos-seed:/` to the seed repart definition.

**Decision gate:**
- [ ] Inspect the final Host GPT; mount `OVOS-SEED` and verify it contains the exact Runtime DDI.
- [ ] Compare payload SHA-256 with the generated Runtime DDI.
- [ ] Confirm seed partition label, GPT type, filesystem, UUID and capacity.
- [ ] Confirm staging does not leak artifacts into immutable Host `/usr/share/factory`, ESP or XBOOTLDR.
- [ ] Verify repeated `make image` builds do not reuse stale staged artifacts.
- [ ] Define factory reset/reseed behavior for a bundled base Runtime.

Only after these checks should the architecture decide whether factory-bundled Runtime seed is now the accepted policy or whether staging remains temporary experimentation.

### 2.7 Runtime sysupdate transfer and seed installer

The branch defines `usr/lib/sysupdate.runtime.d/10-ovos-runtime.transfer`, `ovos-seed-install.service`, `ovos-seed-install-launch.service` and `run-ovos_seed.mount`.

The transfer uses a regular-file source pattern `ovos-runtime_@v.raw` and a regular-file target under `/var/lib/portables`, with `CurrentSymlink=ovos-runtime`, two retained instances and a read-only target.

The seed service requires the seed mount, waits for local-fs, tmpfiles and `/var/lib/portables`, checks the mountpoint, and invokes:

```sh
systemd-sysupdate --component=runtime --transfer-source=/run/ovos_seed update
```

Validation questions:
- [ ] Does the exact systemd build support `--component=runtime` and `--transfer-source=/run/ovos_seed` with the selected transfer definition directory?
- [ ] Are transfer definition discovery paths and component naming aligned with command-line options/environment?
- [ ] Confirm with `systemd-sysupdate --help`, `list`, `check-new` and `update` on target.
- [ ] Confirm the source filename pattern matches the Makefile and mkosi output version exactly.
- [ ] Confirm `CurrentSymlink=ovos-runtime` points to the intended image and rolls back correctly.
- [ ] Verify image signing/Verity before the image is exposed to portable service manager; sysupdate transfer and portable attach policy are separate controls.
- [ ] Fault-inject missing seed, wrong filesystem, empty seed, duplicate versions, malformed filename, incompatible architecture, invalid signature, disk full and interrupted update.
- [ ] Define behavior for already-installed Runtime, no available source version and retry after failure.

The mount unit uses `/run/ovos_seed` with `ro,nodev,nosuid,noexec`. The service's `ConditionPathIsMountPoint=/run/ovos_seed` matches that mount path. Keep underscore spelling consistent in documentation and scripts.

The launch unit queues the actual install service with `systemctl --no-block`. Verify whether this indirection provides a useful ordering/reliability property and how failure/retry is surfaced.

---

## 3. Upstream developments assessed for this branch

### 3.1 Portable Verity/signature pinning — PR #44592

https://github.com/systemd/systemd/pull/44592  
**State observed:** open on review date.

The proposal makes `portablectl attach/reattach` pin filesystem type, partition flags and partition presence by default, and adds `--pin-protection=yes` to pin dm-verity and signature protection. With this option, attach refuses a Verity signature the Host does not trust rather than allowing service start to fail later.

**Branch relevance:** P0/P1. Runtime DDI is configured as signed Verity and then staged for portable use.

- [ ] Track merge and first release.
- [ ] Attach OVOS Runtime with `--pin-protection=yes` or equivalent image policy when available.
- [ ] Test untrusted signature, absent Verity, weaker protection, partition substitution/removal, reattach, reboot and rollback.
- [ ] Keep Host UKI trust separate from Runtime DDI trust.

### 3.2 Repart matching xattrs and merged vpick/sysext support

- [PR #44605](https://github.com/systemd/systemd/pull/44605) remains open: `systemd-repart` CLI options stamp `user.uapi.match_*` xattrs on images.
- [PR #44566](https://github.com/systemd/systemd/pull/44566) is merged: vpick and sysext/confext selection consumes matching xattrs and `MATCH_*` fields in extension-release.

This is relevant for RPi4/RPi5/x86-64 and hardware-specific Host add-ons. xattrs are selection metadata, not an authenticity mechanism; they can be changed outside protected image content. Signed extension metadata/manifests remain authoritative.

- [ ] Define OS/image IDs and versions for Host, Runtime and add-ons.
- [ ] Use `MATCH_MACHINE_TAGS` for stable hardware classes when the tag lifecycle is defined.
- [ ] Avoid `MATCH_MACHINE_ID` for generic downloadable artifacts.
- [ ] Test xattr retention through mkosi, staging, sysupdate, cache and target filesystems.
- [ ] Pair xattr matching with signed extension-release metadata and signed manifests.

### 3.3 UAPI.16 manifests: three complementary PRs

- [PR #44564](https://github.com/systemd/systemd/pull/44564) merged: repart can write UAPI.16 manifests for populated partitions.
- [PR #44612](https://github.com/systemd/systemd/pull/44612) open: deterministic `systemd-manifest join`; does not verify inputs.
- [PR #44292](https://github.com/systemd/systemd/pull/44292) open: broader UAPI.16 integration across sysupdate/importd/repart and manifest tooling.

Actions:
- [ ] Prototype `ManifestName=` in Runtime DDI creation once the pinned tool supports it.
- [ ] Export and verify a UAPI.16 manifest for the Runtime DDI.
- [ ] Verify every input before `manifest join`; sign the result with the correct release key.
- [ ] Bind manifest digest, DDI digest, Verity root hash, signer and Runtime version into release provenance.
- [ ] Test file metadata, hardlinks, symlinks, xattrs and signature failure.

### 3.4 Sysupdate Varlink and extensible definitions

Relevant PRs:
- [#44589](https://github.com/systemd/systemd/pull/44589) open: nullable CheckNew result for no update.
- [#43657](https://github.com/systemd/systemd/pull/43657) merged: Varlink backend can provide features/transfers/components dynamically.
- [#43180](https://github.com/systemd/systemd/pull/43180) merged: ListTargets exposes more target information.
- [#43487](https://github.com/systemd/systemd/pull/43487) open: check target free space before acquiring update payloads.
- [#44292](https://github.com/systemd/systemd/pull/44292) open: UAPI.16 sysupdate integration.

The current seed oneshot invokes local CLI and does not need an API client just to install one Runtime artifact. Varlink matters to future UI/coordinator control plane.

- [ ] Do not build UI around experimental sysupdated D-Bus.
- [ ] Prototype a privileged OVOS Varlink adapter when progress/status and dynamic components are needed.
- [ ] Distinguish null/no-update from transport/protocol/update failure.
- [ ] Evaluate #43487 before larger Host/Runtime/service downloads.
- [ ] Keep OVOS compatibility, health, activation and rollback orchestration above sysupdate.

### 3.5 io_uring sandbox parity — PR #44617 merged

https://github.com/systemd/systemd/pull/44617

This closes gaps where io_uring operations could perform actions equivalent to system calls restricted by unit sandbox settings, and adds `IOUringFilter=`.

- [ ] Check actual kernel config/BPF support, not just the Linux version.
- [ ] Add io_uring tests to service-hardening matrix.
- [ ] Test forbidden network, file creation and SUID operations over syscalls and io_uring.

### 3.6 OOM attribution and restart policy — PR #44347 open

https://github.com/systemd/systemd/pull/44347

The proposal attributes oomd kills in delegated descendant cgroups to the owning systemd unit and adds `Restart=on-oom-kill`.

- [ ] Test oomd killing a delegated descendant cgroup belonging to a Portable Service unit.
- [ ] Evaluate restart policy per service class; prevent restart storms.
- [ ] Integrate with PSI/PREEMPT_RT resource policy.

### 3.7 Atomic sysext refresh — PR #43680 open

https://github.com/systemd/systemd/pull/43680

The proposal assembles a new sysext overlay before replacing the active one, using mount-beneath where supported and retaining the old overlay on failure. This is for optional Host sysext, not the Layer 2 Runtime or Layer 3 Portable Service lifecycle.

- [ ] Test actual target kernel support and failure behavior.
- [ ] Keep Host sysext refresh distinct from Portable Service update semantics.

### 3.8 Firstboot PE addon and headless fallback

- [PR #44462](https://github.com/systemd/systemd/pull/44462) merged: `systemd-firstboot --addon=NAME` can write settings/custom keys as systemd-stub PE addon credentials rather than mutating signed image `/etc`.
- [PR #44466](https://github.com/systemd/systemd/pull/44466) open: `StandardInput=tty-graceful` and no-console headless fallback.

The Host profile uses `systemd.firstboot=headless` and a timezone credential.

- [ ] Test firstboot and timezone credential with no console.
- [ ] Evaluate PE addon only for non-secret deployment settings and verify trust/measurement.
- [ ] Never place private keys or long-lived unlock secrets in an unsigned/untrusted addon.

### 3.9 cryptenroll and TPM2 DDI unlock

- [PR #44132](https://github.com/systemd/systemd/pull/44132) merged: systemd-dissect can opt-in to unlocking DDI LUKS partitions using enrolled TPM2 tokens.
- [PR #44523](https://github.com/systemd/systemd/pull/44523) merged: repart definition `TPM2PublicKeyPolicyRef=`.
- [PR #44522](https://github.com/systemd/systemd/pull/44522) merged: only pass policy ref when PCR public key exists.
- [PR #44380](https://github.com/systemd/systemd/pull/44380) open: avoid automatic PCR11 public-key binding for software TPM when firmware measurements are unavailable.

This is useful for future encrypted DDIs, x86-64 TPM2 and persistent storage. It does not solve unattended no-TPM RPi4 unlock.

- [ ] Test TPM2 unlock on physical x86/TPM hardware.
- [ ] Bind policy to actual signed UKI/PCR measurements; test A/B update/rollback.
- [ ] Keep RPi4 no-TPM provisioning/recovery gate open.
- [ ] Do not treat swtpm as proof of hardware PCR support.

### 3.10 Portable Verity sharing — PR #44412 merged

https://github.com/systemd/systemd/pull/44412

This restores Verity sharing in portabled after it was accidentally disabled in v259, resolving a performance regression. This matters because multiple services should share a common Runtime base.

- [ ] Confirm the merged fix is in our pinned systemd.
- [ ] Benchmark multiple services attached to one Runtime base, including loop/Verity device reuse, cache pressure and startup latency.

### 3.11 Other relevant upstream PRs

| PR | State observed | Relevance |
|---|---|---|
| [#44606 vendor unit enablement](https://github.com/systemd/systemd/pull/44606) | Merged | High: test seed launcher vendor wants, `is-enabled`, disable/mask and presets on immutable `/usr`. |
| [#44579 journal reader performance](https://github.com/systemd/systemd/pull/44579) | Open | Benchmark only if journald rotates very many files. |
| [#44584 tmpfiles zero-age cleanup](https://github.com/systemd/systemd/pull/44584) | Open | Factory reset and cleanup correctness. |
| [#44582 tmpfiles recursive dry-run](https://github.com/systemd/systemd/pull/44582) | Open | Dry-run accuracy for retained nested state. |
| [#44599 C ukify helpers](https://github.com/systemd/systemd/pull/44599) | Open | Future build-host tooling; no reason to add Python/ukify to initrd. |
| [#43339 IMAGE_ID/IMAGE_VERSION extension metadata](https://github.com/systemd/systemd/pull/43339) | Merged | Precise image appliance matching beyond distro ID/version. |
| [#43591 usr-only root with sysext](https://github.com/systemd/systemd/pull/43591) | Merged | Relevant to immutable usr-only Host plus optional sysext. |

---

## 4. Branch-specific findings and integration gates

### 4.1 Sysupdate command and transfer contract

- [ ] Verify exact command/options against systemd v262 built by Buildroot.
- [ ] Verify transfer definition discovery path and component naming.
- [ ] Run `systemd-sysupdate list`, `check-new` and `update` on QEMU with seed mounted read-only.
- [ ] Confirm source/target version matching, destination file and active symlink.
- [ ] Confirm only Runtime component is selected, not Host transfer definitions.
- [ ] Fault-inject missing source, duplicate versions, invalid image signature, disk full and interrupted update.
- [ ] Confirm failed install is retryable and never exposes a partial image.

### 4.2 Seed payload policy must be reconciled

Earlier canonical documents describe an empty `OVOS-SEED` destination with payload absent. The active branch now stages a Runtime DDI and adds `CopyFiles=/ovos-seed:/`. The implementation therefore appears to have reopened the earlier no-payload factory decision.

Decision required after inspecting generated GPT:
- **Path A:** accept bundling signed base Runtime DDI in factory `OVOS-SEED`; update architecture/TODO and define factory reset/compatibility/reseed policy.
- **Path B:** retain no-payload factory policy and replace staging with authenticated network/recovery source.

Do not keep contradictory statements in the documentation. Code indicates Path A's build-time intent, but final GPT verification and explicit owner acceptance are still required.

### 4.3 Vendor enablement and seed launch

- [ ] Inspect preset and installed symlink in final Host `/usr`.
- [ ] Verify `systemctl is-enabled ovos-seed-install-launch.service`.
- [ ] Verify admin mask/disable survives Host update and factory reset.
- [ ] Decide whether the separate launch unit is needed or whether direct target dependency is clearer.

### 4.4 DBus mask reconciliation

`mkosi.conf.d/10-host-disk.conf` currently contains `rd.systemd.mask=dbus.socket` and `rd.systemd.mask=dbus.service`. Confirm the `rd.` scope is initrd-only and that Host DBus is active after switch-root. If the masks are only to slim the initrd, document the reason and test that no required initrd operation needs the bus. Varlink does not replace DBus.

- [ ] Prove DBus is available in final Host.
- [ ] Test Varlink and system bus coexistence.

### 4.5 Runtime ABI and image metadata

- [ ] Keep Runtime `VERSION_ID` independent of `SYSEXT_LEVEL`.
- [ ] Define image identity for Host, Runtime and add-ons.
- [ ] Add `IMAGE_ID`/`IMAGE_VERSION` matching where appropriate.
- [ ] Add RPi4/RPi5 machine tags when stable.
- [ ] Avoid machine-id matching for generic downloadable artifacts.
- [ ] Add metadata checks to build CI.

---

## 5. Prioritised implementation work

| Priority | Task | Reason |
|---|---|---|
| P0 | Prove Runtime DDI → factory seed → firstboot sysupdate → `/var/lib/portables` → portable attach | First full path now exists in source. |
| P0 | Enforce signed Verity trust at Portable attach | Runtime DDI declares `Verity=signed`; Host policy must enforce. |
| P0 | Reconcile bundled seed versus prior empty-seed architecture | Code and documentation differ. |
| P0 | Verify sysupdate component/transfer-source/search-path contract | Firstboot service depends on exact interface behavior. |
| P1 | Reproduce three Runtime manifests from exact branch HEAD | ABI-critical evidence. |
| P1 | Confirm DBus initrd masking and final Host DBus availability | Protect system architecture requirement. |
| P1 | Integrate UAPI.16 partition manifests and signed provenance | Complements JSON manifests. |
| P1 | Test launch/vendor wants and firstboot no-console behavior | These units are now part of boot flow. |
| P1 | Test io_uring sandbox parity | Merged upstream hardening. |
| P2 | Add device/OS match xattrs and extension-release metadata | Multi-hardware selection. |
| P2 | Evaluate sysupdate free-space preflight and Varlink API | Avoid late failures; future coordinator. |
| P2 | Benchmark Portable Verity sharing | Runtime base is shared. |
| P2 | Evaluate OOM attribution and Restart=on-oom-kill | Portable Service resilience. |
| P2 | Test atomic sysext refresh for Host add-ons | Keep old overlay on refresh failure. |
| P3 | C ukify, journald performance, tmpfiles refinements | Monitor unless workload demands. |

---

## 6. Mapping into OVOS documents and issues

| File/issue | Branch-aware follow-up |
|---|---|
| `ARCHITECTURE.md` | Record separate Layer 2 output, Portable DDI, accepted OVOS-SEED population model (after GPT proof), image-policy boundary and DBus mask resolution. |
| `DEVELOPMENT.md` | Distinguish code present from reproducible build and runtime acceptance. |
| `SECURITY.md` | Add signed Portable DDI attach policy, separate trust roots, xattr-vs-authenticity distinction, io_uring and signed manifest provenance. |
| `ENCRYPTION.md` | Add TPM2 DDI unlock capability and limitations; no-TPM RPi4 remains unresolved. |
| `PERFORMANCE.md` | Add Verity sharing benchmark, OOM restart behavior and io_uring filter overhead. |
| `ROADMAP.md` | Update Layer 2 milestone status to code present, with end-to-end gates open. |
| `TODO/IMAGE-UPDATE-CHAIN.md` | Reconcile seed payload staging, transfer-source/component invocation and Varlink future control API. |
| `TODO/LAYER2-4-IMPLEMENTATION-RESEARCH.md` | Update Runtime defconfig/manifest status from planned to branch-implemented, retaining acceptance tests. |
| `TODO/OVOS-SEED-ENGINEERING.md` | Reframe seed policy as staged factory Runtime DDI vs authenticated external source; add reset/reseed policy. |
| `TODO/SYSTEMD-SERVICE-HARDENING.md` | Add io_uring parity and Portable Service protection pinning. |
| `TODO/OVOS-DEVICE-BOUND-STORAGE-ENCRYPTION.md` | Add TPM2 DDI unlock and no-TPM limitation. |
| `TODO/README.md` | Add link to this branch-specific audit. |
| [Issue #2](https://github.com/j1nx/OS/issues/2) | Layer 2, UAPI.16, update/image-policy work. |
| [Issue #3](https://github.com/j1nx/OS/issues/3) | TPM2 DDI unlock and no-TPM limitation. |
| [Issue #4](https://github.com/j1nx/OS/issues/4) | io_uring and Portable Service protection tests. |
| [Issue #5](https://github.com/j1nx/OS/issues/5) | Actual seed payload staging and firstboot sysupdate. |

---

## 7. Validation matrix

### Runtime DDI and trust
- [ ] DDI has expected architecture, GPT/filesystem layout, extension metadata and signed Verity.
- [ ] Host trust store accepts expected release key and rejects unknown signer.
- [ ] Verity root hash and signature validate independently.
- [ ] Portable attach rejects unprotected replacement.
- [ ] Runtime and service image trust anchors are explicitly scoped.
- [ ] Image policy survives reboot, reattach, update and rollback.

### Seed update flow
- [ ] Final GPT contains Runtime DDI in `OVOS-SEED`.
- [ ] Seed filesystem mounts `ro,nodev,nosuid,noexec`.
- [ ] Sysupdate source path and component resolve as intended.
- [ ] Only Runtime transfer is selected.
- [ ] Filename/version patterns match.
- [ ] Runtime installed under `/var/lib/portables`; active symlink is correct.
- [ ] Interrupted transfer leaves no partially active image and is retryable.
- [ ] Factory reset restores approved baseline without reinstalling revoked/incompatible artifacts.

### Runtime ABI/provenance
- [ ] `packages.json`, `usr-files.json`, `runtime-abi.json` regenerated from branch HEAD.
- [ ] Buildroot/br2-external/defconfig/.config/rootfs tar/generator/compiler/binutils provenance present.
- [ ] Manifest hashes reproducible from same inputs.
- [ ] UAPI.16 manifest generated and verified separately where available.
- [ ] Target execution evidence explicitly reports tests not run where appropriate.

### Boot/firstboot
- [ ] `systemd.firstboot=headless` works without console.
- [ ] Firstboot timezone credential is applied.
- [ ] DBus remains available in final Host.
- [ ] Seed mount and sysupdate units have correct ordering.
- [ ] Vendor preset/mask behavior is correct across updates.
- [ ] No seed activation before machine-id/root/`/var` prerequisites.

### Service resilience/security
- [ ] io_uring socket/openat/SUID attempts obey filters.
- [ ] OOM from delegated descendant cgroup is attributed to correct unit when supported.
- [ ] Restart-on-OOM policy does not loop optional workloads.
- [ ] Verity sharing measured with multiple services using one Runtime.
- [ ] sysext refresh keeps old overlay on failure where supported.
- [ ] Per-service resource/device/network/credential policies remain explicit.

---

## 8. Upstream references

- Portable Verity/signature pinning: https://github.com/systemd/systemd/pull/44592
- repart match xattrs: https://github.com/systemd/systemd/pull/44605
- vpick/sysext xattr matching (merged): https://github.com/systemd/systemd/pull/44566
- UAPI.16 repart manifest generation (merged): https://github.com/systemd/systemd/pull/44564
- UAPI.16 manifest join: https://github.com/systemd/systemd/pull/44612
- UAPI.16 sysupdate/importd/repart integration: https://github.com/systemd/systemd/pull/44292
- sysupdate nullable Varlink CheckNew: https://github.com/systemd/systemd/pull/44589
- sysupdate target free-space preflight: https://github.com/systemd/systemd/pull/43487
- io_uring sandbox parity (merged): https://github.com/systemd/systemd/pull/44617
- OOM attribution/restart policy: https://github.com/systemd/systemd/pull/44347
- atomic sysext refresh: https://github.com/systemd/systemd/pull/43680
- firstboot PE addon (merged): https://github.com/systemd/systemd/pull/44462
- firstboot no-console handling: https://github.com/systemd/systemd/pull/44466
- TPM2 DDI unlock (merged): https://github.com/systemd/systemd/pull/44132
- repart TPM2 policy reference (merged): https://github.com/systemd/systemd/pull/44523
- TPM2 policy ref correctness (merged): https://github.com/systemd/systemd/pull/44522
- swtpm PCR11 policy handling: https://github.com/systemd/systemd/pull/44380
- Portable Verity sharing restored (merged): https://github.com/systemd/systemd/pull/44412
- IMAGE_ID/IMAGE_VERSION extension matching (merged): https://github.com/systemd/systemd/pull/43339
- usr-only root with sysext gpt-auto (merged): https://github.com/systemd/systemd/pull/43591
- vendor unit enablement (merged): https://github.com/systemd/systemd/pull/44606
- C ukify helper preparation: https://github.com/systemd/systemd/pull/44599

Branch implementation links:
- Branch: https://github.com/j1nx/OS/tree/work/l2-runtime-implementation
- Makefile: https://github.com/j1nx/OS/blob/work/l2-runtime-implementation/Makefile
- Runtime defconfig: https://github.com/j1nx/OS/blob/work/l2-runtime-implementation/buildroot.external/configs/ovos_runtime_defconfig
- Runtime post-build: https://github.com/j1nx/OS/blob/work/l2-runtime-implementation/buildroot.external/scripts/runtime-post-build.sh
- Runtime manifest generator: https://github.com/j1nx/OS/blob/work/l2-runtime-implementation/buildroot.external/scripts/generate-runtime-manifests.py
- Runtime mkosi profile: https://github.com/j1nx/OS/blob/work/l2-runtime-implementation/mkosi.conf.d/20-runtime-portable.conf
- Host mkosi profile: https://github.com/j1nx/OS/blob/work/l2-runtime-implementation/mkosi.conf.d/10-host-disk.conf

---

## 9. Review maintenance

Re-run the audit at each systemd release candidate and whenever upstream changes Portable Services, image policy, Verity, dissect, repart, sysupdate, UAPI.16, matching xattrs, UKI, firstboot, cryptsetup, TPM2, credentials, cgroup v2, OOM, io_uring, service sandboxing or sysext/confext refresh.

The active implementation branch is the source of truth for this review. Before merging into main, reconcile branch/main divergence and update canonical docs only after exact build, GPT, runtime, negative and recovery evidence is available.