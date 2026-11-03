# OpenVoiceOS Immutable OS Architecture

**Document type:** GitHub issue body  
**Status:** PARTIAL — target contracts defined; production acceptance tests remain open  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72 (Raspberry Pi 5 and x86_64 are follow-on targets)  
**Build:** Buildroot + br2-external → mkosi/systemd-repart  
**Image:** GPT/DDI image; immutable EROFS `/usr`  
**Boot:** Raspberry Pi firmware → EDK2 UEFI → systemd-boot → UKI  
**Runtime:** Raspberry Pi Linux `rpi-7.3.y` (RC7-era kernel reported booting); a PREEMPT_RT candidate is built and boots in QEMU; physical-hardware and performance acceptance remain open; systemd  
**Milestone:** M0–M13 architecture contracts  
**Reviewed:** 2026-10-30  
**Related documents:** README.md (project overview), DEVELOPMENT.md (technical implementation status), ROADMAP.md, SECURITY.md, TODO/SYSTEMD-SERVICE-HARDENING.md, ENCRYPTION.md, PERFORMANCE.md, COMPRESSION.md, TODO/IMAGE-UPDATE-CHAIN.md

---

## 1. Architectural intent

OpenVoiceOS should behave as an appliance rather than as a general-purpose Linux distribution. The architecture therefore optimises for a small immutable platform, explicit ownership, predictable startup, controlled updates and service-level containment.

The major engineering issue is not lack of components; it is that the boundaries between components need to become explicit, testable contracts.

The six principal interfaces are:

```text
Buildroot <-> mkosi
initrd <-> host machine-id
first-boot machine-id <-> persistent root
host <-> Runtime ABI
Runtime <-> Portable Service
image <-> trust / integrity
```

Each interface must have an acceptance test before the architecture is considered frozen.

---

## 2. Layered architecture

```text
+-----------------------------------------------------------+
|                OpenVoiceOS application                    |
|  ovos-core / skills / Persona / HiveMind / applications  |
+------------------------------+----------------------------+
                               |
                         stable APIs
                               |
+------------------------------v----------------------------+
|                OVOS Platform Layer                        |
| capabilities / roles / health / hardware profiles        |
+------------------------------+----------------------------+
                               |
+------------------------------v----------------------------+
|               OVOS Runtime / Services                     |
| Python + shared native deps + Portable Services           |
+------------------------------+----------------------------+
                               |
+------------------------------v----------------------------+
|                Linux service platform                     |
| systemd / udev / D-Bus / NetworkManager / PipeWire /     |
| WirePlumber / BlueZ / kmod / journald / cgroup v2        |
+------------------------------+----------------------------+
                               |
+------------------------------v----------------------------+
|                       Linux kernel                        |
|         Raspberry Pi Linux 7.3 (PREEMPT_RT candidate booted in QEMU; physical acceptance pending)      |
+------------------------------+----------------------------+
                               |
+------------------------------v----------------------------+
|                  Raspberry Pi platform                    |
| firmware / EDK2 / BCM2711 / I2S / USB / PCIe / GPIO      |
+-----------------------------------------------------------+
```

The implementation target is selected: a separately built Layer 2 Runtime serves as the base image for Layer 3 Portable Service extension images. On 2026-10-20, the project selected raw disk-image artefacts using EROFS plus Verity for Runtime/service images (A2), rather than a directory-backed production format. This is an accepted direction, not a claim that the image pipeline is implemented or production-validated. The project systemd/mkosi versions, metadata, image-policy enforcement, ABI boundary, isolation, update/rollback behaviour and performance still require prototype validation.

**Portable Service image-format gate:** the systemd 262 `portablectl(8)` page describes raw service images as MBR/GPT disk images with filesystem partitions, while upstream `PORTABLE_SERVICES.md` also documents a single-filesystem raw image. Given the selected EROFS + Verity policy, the first candidate must be a systemd-recognized GPT DDI with a supported data filesystem and matching Verity/authentication partitions. Resolve the documentation difference by testing the exact pinned build; do not assume a naked EROFS `.raw` is sufficient. Record accepted partition types, Verity/signature arrangement, image-policy and `systemd-dissect`/`portablectl` results before production freeze.

---

## 3. Capability ownership

The governing rule is:

> **One provider per capability, explicit ownership, no accidental duplicates.**

| Capability | Authoritative owner | Notes |
|---|---|---|
| PID 1 | systemd | No BusyBox init |
| Devices | systemd-udev | udev discovers facts; platform policy binds roles |
| Logging | journald | Avoid second system logging daemon |
| Timers | systemd timers | Scheduled work should use the same control plane |
| Users/groups at image build | Buildroot users table | Deterministic image creation |
| Runtime users/groups | systemd-sysusers | Service identities |
| Physical network interfaces / Wi-Fi | NetworkManager | Owns physical links and their configuration; existing OVOS components may consume NetworkManager APIs |
| OVOS internal virtual links | systemd-networkd | Owns only explicitly assigned OVOS-created virtual links/bridges; never co-manages a physical link |
| Wi-Fi authentication | selected NM backend | Exact implementation to be fixed in Buildroot config |
| Bluetooth | BlueZ | PipeWire/WirePlumber consumes the graph |
| Audio | ALSA + PipeWire + WirePlumber | OVOS sees logical roles |
| Kernel modules | kmod | Keep module ownership explicit |
| Core utilities | uutils where compatible | GNU fallback during migration |
| Additional low-level utilities | selected util-linux / procps-ng | Only where a real runtime dependency exists |
| System IPC | D-Bus | Not a replacement for OVOS messagebus |
| OVOS application IPC | OVOS messagebus | Local-only by default |
| Image construction | Buildroot + mkosi | Buildroot produces target software; mkosi composes image |
| GPT partitioning | systemd-repart | Immutable DDI layout |
| Boot artifact | UKI | Signed bootable unit |
| Updates | systemd-sysupdate | Base/service/update metadata must converge |
| OS extensions | systemd-sysext | Host-visible `/usr` additions |
| Configuration extensions | systemd-confext | Configuration should be replaceable independently |
| Service packaging | Portable Services | Primary service packaging model |
| Secondary OS / compatibility | systemd-nspawn | Not the normal OVOS daemon packaging boundary |
| Shell | Bash initially; Dash benchmark candidate | No silent change until scripts are audited |

### 3.1 Network ownership domains

NetworkManager and `systemd-networkd` have intentionally separate ownership domains. NetworkManager owns physical interfaces and Wi-Fi. `systemd-networkd` is reserved for OVOS-created internal virtual links/bridges used by portable workloads. No interface may be configured by both managers; link creation, routing, addressing, DHCP and DNS responsibilities must be explicit for each domain.

Use RFC1918 CIDR notation rather than legacy classful-network labels. The current address-plan direction is to allocate OVOS-internal links from a non-overlapping slice of `172.16.0.0/12`. A physical site may use `192.168.0.0/16`, but that range is not guaranteed to be non-conflicting in the field. Final subnet allocation, collision detection and configurable overrides remain open implementation work.

---

## 4. Filesystem model

The intended filesystem contract is:

```text
/usr      immutable OS payload
/etc      controlled configuration
/var      persistent installation state
/home     persistent user state
/run      volatile runtime state
/boot     boot-artifact controlled content where required
```

Persistent state is a confidentiality boundary as well as an integrity/availability boundary. The target is per-device LUKS2 around the persistent Btrfs root `/` (protecting `/etc` and the `/var` subvolume) and an independent LUKS2 `/home` volume. Production root/home encryption remains blocked until a fully unattended device-specific unlock, recovery and provisioning design is tested against the EDK2/UEFI/UKI boot chain. Sensitive secrets must not be placed in the generic image, immutable `/usr/share/factory` defaults, the ESP, or a tracked build-time passphrase file. The final Portable Service content boundary (`OVOS-CONTENT` versus `/var/lib`) remains open.

The production target is an immutable `/usr`, initially represented through EROFS in the image architecture. 

### 4.1 Artifact-specific compression policy (AD-21)

Compression is selected per artifact and access pattern; there is no blanket “Zstandard everywhere” or “LZ4 everywhere” rule. The latest available implementation-baseline report records `Compression=zstd` in the `/usr` repart definition, so that is the reported current baseline to reproduce first. Compare it with LZ4/LZ4HC at the default small physical clusters (normally 4 KiB), because the dominant concern includes cold/random reads of small files. LZ4HC is worth measuring because stronger encoding can be performed on the build machine while retaining LZ4-format decoding on the target. The codec winner remains open until target measurements select it.

The initrd is a different workload: compare its current Zstandard configuration with suitable Zstandard levels and LZ4 in the complete boot path. Do not assume changing only the Zstandard level materially improves decode latency. Release/update archives can use a size/build-cost-oriented Zstandard level when they are not on a latency-critical path. Kernel image compression and zswap page compression are separate decisions.

Btrfs compression is a separate writable-storage decision for the persistent root filesystem (which contains `/etc` and the `/var` subvolume) and the separate `/home` filesystem. Benchmark root for startup and small-file/service churn; measure `/var` workloads separately even though `/var` is a subvolume on the same Btrfs filesystem; benchmark `/home` for mixed user data and space savings. Compare no compression, LZO, low-level Zstandard (including `zstd:-5` if supported by the merged kernel), and Zstandard levels 1 and 3; add zlib or higher Zstandard levels only if initial measurements justify them. The documented systemd-repart `Compression=` setting affects initial filesystem population when Btrfs is populated via `CopyFiles=`; it does not by itself establish the mount options used for later runtime writes. Runtime policy must be configured through the actual root/initrd and `/var`/`home` mount path, then verified on the target. Keep root and `/home` independently tunable; `/var` may have different mount/visibility semantics as a subvolume but does not have a separate partition-level compression policy.

The codec, compression level and tool version must be recorded for each compressed artifact. The detailed candidate matrix and acceptance test are maintained in [`COMPRESSION.md`](COMPRESSION.md). This is a proposed direction; concrete production settings remain open until measured on physical RPi4 hardware with the real filesystem, storage medium, page-cache state and dm-verity enabled. Current upstream systemd-repart documentation supports EROFS `Compression=` and `CompressionLevel=` settings (since systemd v256 and v257 respectively) and documents LZ4, LZ4HC, LZMA, DEFLATE, libdeflate and Zstandard. This is the relevant interface for the current Buildroot + br2-external → mkosi/systemd-repart architecture, not the EROFS Kconfig in the historical Buildroot repository link. Actual availability must still be verified against the pinned systemd-repart and `mkfs.erofs` versions and the final target kernel decoder config. The documented repart interface does not expose `--compress-hints`, explicit physical-cluster tuning or all advanced `mkfs.erofs` options; those require separate implementation work. Test codec changes separately from fragments, ztailpacking, dedupe, metadata compression and cluster-size changes.

---

## 5. Buildroot to mkosi contract

Buildroot is authoritative for target software production.

```text
                    Buildroot
                        |
       +----------------+------------------+
       |                |                  |
    kernel          rootfs.tar          DTBs
       |                |                  |
       |                +------------------+
       |                           |
       +---------------------------+
                                   v
                                  mkosi
                                   |
                                   v
                            systemd-repart
                                   |
                                   v
                            final GPT image
```

The contract must define, for every build:

1. exact Buildroot revision;
2. target architecture and CPU baseline;
3. kernel artifact and version;
4. DTB set and platform metadata;
5. Raspberry Pi firmware artifact set;
6. EDK2 firmware artifact and provenance;
7. initrd contents and ownership;
8. rootfs tarball contents and expected path model;
9. mkosi input manifest;
10. generated GPT/DDI layout;
11. Verity metadata/signatures;
12. UKI contents and signing status;
13. SBOM/provenance identifiers;
14. compression codec/level/cluster parameters, compressed and uncompressed sizes, and hashes for each relevant artifact.

No downstream image step should silently replace a Buildroot-provided target binary with a separately built equivalent.

---

## 6. Boot architecture

The production boot chain is:

```text
Raspberry Pi firmware
        |
        v
    EDK2 UEFI
        |
        v
   systemd-boot
        |
        v
       UKI
        |
        v
 Raspberry Pi Linux 7.3 (PREEMPT_RT candidate booted in QEMU; physical acceptance pending)
        |
        v
 systemd PID 1
```

### Required ownership

- **Raspberry Pi firmware:** Buildroot-integrated artifact set.
- **EDK2:** source-built by the project from upstream source.
- **TF-A / BL31:** initially consumed as the qualified upstream artifact where required; source-building TF-A is a later reproducibility milestone.
- **systemd-boot:** explicit bootloader dependency, not an undocumented side effect of another package.
- **UKI:** deterministic generated artifact containing the exact kernel/initrd/cmdline/os-release payload expected by the platform.
- **DTBs:** project-owned list, not a single copied file that happens to boot one board revision.

**Current evidence (2026-10-18):** a generated image has reached login on physical Raspberry Pi 4 hardware in the earlier baseline, and the current PREEMPT_RT candidate has been built and booted in QEMU. The supplied runtime baseline reports `7.3.0-rc7-ovos-rt` / `#1 SMP PREEMPT_RT`; the exact source-to-image/config provenance still needs reconciliation because a separately supplied merged `.config` was reported with `CONFIG_PREEMPT_RT` unset. System-wide PipeWire services have also passed a QEMU smoke test with separate `audio` and `chat-only` profile builds. These results demonstrate prototype feasibility only. M2 remains incomplete: reproduce the exact build and artifact manifest, audit UKI/initrd inputs, repeat clean cold boots, test the current RT image and audio stack on physical RPi4, and accept Secure Boot and Verity end to end.

---

## 7. Initrd contract

The initrd is a separate product from the host root filesystem.

It must contain only the early-boot functionality required for:

- finding and validating the boot/image layout;
- mounting or preparing the immutable host;
- assembling required DDIs;
- handling early firmware/device discovery;
- handing off to the host systemd instance.

The acceptance test is the real vertical slice, not just a generated artifact.

---

## 8. `/var` and machine identity

This is a first-class architectural problem, not a cosmetic packaging issue. In the selected storage topology, `/var` is a Btrfs subvolume on the persistent root filesystem, not a separate partition/DDI.

The current target has no separate `/var` GPT DDI: `/var` is a Btrfs subvolume within persistent root. The remaining identity contract is first-boot `/etc/machine-id` creation and persistence, clone behaviour, initrd-to-host handoff and first-boot `systemd-repart` idempotence.

### Preferred research sequence

```text
A. Native initrd -> host machine-id handoff
        |
        +--> credential / environment
        +--> host adopts ID only when uninitialized

B. Correct systemd machine-id lifecycle with persistent storage

C. Per-device factory provisioning

D. Explicit relaxed /var discovery

E. Hardware + installation seed derived identity
```

Option D should not be adopted merely because it is easy. It changes an intentional systemd data-integrity/identity invariant and must be evaluated against cloning, foreign partitions, A/B updates, reinstall, removable media, factory reset and malicious partition substitution.

### Mandatory test matrix

- generic image first boot;
- reboot;
- `/var` remount;
- root update;
- A/B root switch;
- cloning before first boot;
- cloning after provisioning;
- factory reset;
- missing or unexpected `/var` subvolume;
- root Btrfs growth and repart idempotence;
- initrd ID vs host ID;
- `sd-repartd` generated `/var`;
- current project systemd version and a newer validated version.

The architecture must not be frozen until the test matrix has a documented result.

---

## 9. OVOS Runtime architecture

The OVOS Runtime is a separate target product. It is not a second bootable host OS and is not a host `systemd-sysext` by another name. Its implementation target is a Buildroot-created Portable Service base image that can be shared by service-specific Portable Service extension images.

### 9.1 Layer boundaries

```text
Layer 1 — Host OS
  bootable, immutable and deliberately minimal
  Linux / systemd / hardware and platform services
  no Python in the current host base image
                 |
                 | Portable Service base image is a separate root
                 v
Layer 2 — OVOS Runtime
  Python + standard library + shared native dependencies
  glibc / loader / shared libraries required inside the portable root
  runtime metadata + package / filesystem / ABI manifests
                 |
                 | systemd Portable Service extension layering
                 v
Layer 3 — OVOS service extension
  ovos-messagebus / ovos-phal / ovos-audio / listener / core / GUI
  service code + unit + service-specific assets and dependencies
  only dependencies not supplied by the compatible Runtime
```

The current Layer 1 host base image does not contain Python, and nothing in its minimal bootable role requires Python. Do not reintroduce Python into Layer 1 to simplify the Runtime build.

The Layer 2 Runtime must be self-sufficient for the dynamic userspace that runs inside the Portable Service root. A library installed in Layer 1 is not thereby available inside a Portable Service: the service's root view is composed from its Portable Service base and extension images, not automatically from the host's `/usr`. Therefore, do not remove a Runtime dependency merely because the same library happens to exist on the host. The primary deduplication boundary is Layer 2 versus Layer 3.

### 9.2 Buildroot ownership and separate output roots
Layer 1 and Layer 2 use the same Buildroot source tree and OVOS `br2-external` tree, but have separate configurations and separate output roots. Buildroot remains authoritative for all target software. mkosi/systemd-repart assembles the bootable host image; it is not a second package builder for the Runtime or service payloads.

The Runtime build must use its own defconfig, for example `ovos_runtime_defconfig`, added to the existing `br2-external/configs/` directory. This is a planned configuration name until the file is actually added and validated.

If the existing Host build uses `<repo>/output/` as its Buildroot output root, the Runtime output must be a parate sibling, for example `<repo>/output-runtime/`:

```text
<repo>/
â”œâ”€â”€ buildroot/                 # existing Buildroot source tree (path may vary)
â”œâ”€â”€ buildroot-external/        # existing OVOS br2-external tree
â”œâ”€â”€ output/                    # existing Host Buildroot output root
â”‚   â”œâ”€â”€ host/
â”‚   â”œâ”€â”€ staging/
â”‚   â”œâ”€â”€ target/
â”‚   â””â”€â”€ images/
â””â”€â”€ output-runtime/             # new, independent Layer 2 output root
    â”œâ”€â”€ host/
    â”œâ”€â”€ staging/
    â”œâ”€â”€ target/
    â””â”€â”€ images/
```

**`O=` identifies the output root, not its `host/` subdirectory.** Do not use `O=<repo>/output/host`; that directory contains Buildroot host tools/binaries. Do not point the Runtime build at the existing Host output root either, because that would reuse and potentially overwrite the Host configuration and target artifacts.

An illustrative invocation, after the Runtime defconfig has been added, is:

```sh
make -C "$BUILDROOT_SRC" \
    O="$REPO_ROOT/output-runtime" \
    BR2_EXTERNAL="$REPO_ROOT/buildroot-external" \
    ovos_runtime_defconfig
```

`BUILDROOT_SRC` and `REPO_ROOT` above are explanatory placeholders and must be resolved to the actual repository paths. The exact command should be added to the repository build scripts only after those paths and the defconfig are verified.

The builds may share the Buildroot source checkout, download cache (`BR2_DL_DIR`) and an existing compiler cache where appropriate. They must not manually copy the Host build's `host/`, `staging/` or `target/` directories into Runtime output. A separate output root has its own package build and staging context; shared downloads or a compiler cache do not imply shared target package results.

### 9.3 Runtime package scope

The initial Runtime configuration should contain only the dependencies required by the Runtime ABI and the first representative service, not the whole Host configuration or all OVOS services at once.

The initial target package scope includes:

- target Python interpreter and standard library;
- target glibc and dynamic loader, plus the shared libraries required inside the portable root;
- selected common native dependencies needed by multiple services;
- the minimum filesystem directories and metadata needed by the Portable Service root;
- no individual service application unless it is intentionally a shared Runtime component.

The Runtime is not required to contain its own kernel, bootloader, UKI, host hardware stack, or PID 1. Build-time tools belong to Buildroot's build environment, not the target Runtime, unless a distinct on-device use case is explicitly approved.

Do not blindly reuse the Host `post-build.sh`. Create Runtime-specific post-build/export/validation steps unless the existing script has been demonstrated to contain generic operations that are safe for both products. Runtime post-build must not silently inherit host factory files, host users/groups, boot assets, or other assumptions that do not apply to the Portable Service root.

### 9.4 Runtime artifact and Portable Service composition

The selected distributable artifact is a raw disk image using EROFS plus Verity. The first integration prototype should therefore exercise the chosen image form, not make a directory-backed root the production candidate. A Buildroot target directory or unpacked image may still be used as an intermediate build/test input, but acceptance must include the final raw image, its Verity metadata, compatibility metadata and the exact systemd image policy. The Runtime output is not passed through the Host's bootable mkosi assembly pipeline merely to make it distributable. Use the mkosi/systemd-repart path with project-owned repart definitions, validating support in the pinned mkosi checkout (upstream mkosi PR #4484 was merged to main on 2026-10-16).

The intended composition is:

```text
Runtime base image (Layer 2)
  + service extension image (Layer 3)
  = combined Portable Service root at activation
```

Systemd Portable Service extension images are the intended mechanism for sharing a common runtime between multiple services without copying it into every service image. The Runtime base must contain a valid `/etc/os-release` or `/usr/lib/os-release` file and required runtime filesystem content. It does not need to contain a service unit. Each service extension must provide matching extension-release metadata under `/usr/lib/extension-release.d/`, including an appropriate `ID=` and a matching `SYSEXT_LEVEL=` or `VERSION_ID=` according to the target systemd version's rules.

This Portable Service `--extension` composition is **not** the same as `systemd-sysext`. A host sysext overlays host-visible `/usr`/`/opt`; it does not automatically provide files inside the separate Portable Service root and it has a different lifecycle/isolation boundary. Host sysext remains available for genuine host userspace extensions but is not the primary Layer 2 implementation target.

The image storage location, activation command/API, exact metadata fields and raw-image versus directory export must be confirmed against the project's systemd version (currently in the v262 development track) and demonstrated in an integration test before production freeze.

### 9.5 Runtime manifests and dependency ownership

Generate and validate three machine-readable manifests for each Runtime build:

| Manifest | Required information |
|---|---|
| Package manifest | Buildroot revision/configuration, selected target packages and versions, source references/hashes and build options where available |
| Filesystem manifest | Paths, file types, ownership/mode, symlink targets and cryptographic hashes; preserve enough information to compare two image layers |
| ABI manifest | AArch64 and Cortex-A72 baseline, glibc and symbol-version policy, exact Python version and SOABI, ELF interpreter, OpenSSL/libffi/SQLite and C++ ABI where used, native-extension/wheel policy, toolchain identity and optimisation profile |

A package list is not a complete file-ownership map. Use package/build metadata where available and generate an inventory of the actual installed filesystem as a separate artifact. The composition/CI checks should reject missing runtime dependencies, unapproved overlapping files, conflicting file content, unexpected ELF interpreters, unsupported glibc symbol requirements and Python ABI mismatches. Intentional overrides must be explicit and reviewable; do not implement deduplication by deleting arbitrary files from `target/` in a post-build script.

### 9.6 Rust placement is a separate decision

Do not move Rust packages into Layer 2 merely because the project may enable Rust support in the Linux kernel. Keep three concerns separate:

1. **Build-time Rust toolchain:** `rustc`, Cargo and related host tools required to compile target programs belong in the build environment and should not be shipped on the device without a specific on-device compilation use case.
2. **Linux kernel Rust support:** kernel build requirements (including a compatible Rust compiler, `rust-src` and the LLVM/Clang toolchain required by the selected kernel) are build-time concerns. Validate them against the exact kernel/toolchain using the kernel's supported check (`make LLVM=1 rustavailable`). They do not imply that the target Runtime needs a compiler.
3. **Rust target dependencies:** shared libraries actually required by Rust-built target binaries belong to Layer 2 only if shared by multiple services and part of its ABI; otherwise they belong to the specific Layer 3 extension. Static versus dynamic linkage must be confirmed from the real ELF artifacts.

The current Host configuration/package selection must be audited before changing the existing Rust-related selections. Record whether each selected item installs a host build tool, a target compiler or a target runtime library. No package should be moved between layers until its actual Buildroot role and installed files are known. See AD-14.

### 9.7 Build and validation sequence

1. Capture the known-good Host configuration/output baseline and verify that Python remains absent from the Host target filesystem.
2. Add `ovos_runtime_defconfig` and a unique Runtime output root without modifying the Host build.
3. Build a minimal Runtime with Python and only required common dependencies.
4. Generate package, filesystem and ABI manifests and validate the exported root.
5. Attach a minimal service extension to the Runtime base using the project's systemd version; first use `ovos-messagebus` because it tests the Python/runtime boundary without broad hardware privilege requirements.
6. Test start/stop/restart, journald, service identity, networking policy, host-resource access, ABI compatibility and recovery.
7. Measure Runtime-only update, service-only update and rollback independently.
8. Record disk size, startup time, RAM, update transfer size, rollback complexity, dependency-conflict/ABI failures, host-resource isolation and reproducibility.
9. Add PHAL, audio, listener and core only after the common dependency set and update contract are proven.

The architecture is not frozen by a successful `make` alone. It is frozen when the built artifacts, layering behaviour, ABI compatibility, security boundary and independent update/rollback behaviour pass repeatable tests.

---

### 9.8 Layer 4 — skills, plugins and other OVOS application extensions

Layer 4 is a proposed OVOS application-distribution layer, not another host OS layer and not a synonym for `systemd-confext`. Earlier supplemental research used “Layer 4” for configuration extensions; that numbering is superseded by the 2026-10-20 working model. Sysext/confext remain parallel host-extension mechanisms, while `/var` is persistent state, not a numbered payload layer.

The `OpenVoiceOS/ovos-docker` `dev` branch was inspected as migration evidence only. Its `docker-bake.hcl` defines a common `ovos-base`, a `ovos-sound-base`, a separate `ovos-skill-base`, service images, and one build target per entry in `SKILLS`. Skill images install one skill package, resolve its registered plugin/skill ID at build time, launch it with `ovos-skill-launcher`, and expose a readiness health check. The common skill image installs OVOS skill-launcher/core dependencies and related libraries; some skill builds add native build dependencies and purge the build toolchain from the final image. This reveals a reusable product model, not an instruction to retain Debian, Docker or runtime `pip` on the appliance.

The published Docker guidance describes two distinct execution modes: (1) install skills into the `ovos-core` environment, which is simpler and may use less memory on low-resource hardware but increases dependency conflicts and removes per-skill process isolation; or (2) run each skill in its own container/process, which provides clearer dependency/lifecycle boundaries but consumes more resources and needs a distinct image for each skill. Preserve this trade-off instead of mechanically requiring one process or one packaging form for every skill.

**Proposed Layer 4 policy:**

- Treat skills/plugins as separately identified, versioned, signed and inventoried application artefacts. A separate artefact does not itself guarantee process isolation.
- Use trusted, release-bundled/in-process skills only when they are accepted as code trusted with the privileges and resources of `ovos-core`.
- Use a separate service/process boundary for skills that need independent dependencies, resource limits, crash/restart handling or a narrower set of privileges. A systemd Portable Service is a candidate for these skills, provided the exact `portablectl` extension/unit requirements and its practical memory cost are proven.
- Do not let ordinary runtime skills install packages using `pip`, `uv`, arbitrary Git URLs or unreviewed wheel downloads into the immutable Runtime or service image. Production `ovos-core` must not mutate its runtime environment. Skill changes should be delivered as verified release artefacts and activated through the controlled update path.
- Keep large models, datasets, firmware and other non-code payloads as distinct artefact classes with their own storage, compatibility, integrity and lifecycle policy; do not include them automatically in every skill image.
- Record at minimum: immutable artefact ID and version; skill ID(s); source repository/revision; package version; release channel/constraints-lock revision; target architecture; Runtime ABI; Python/SOABI requirement; OVOS API/launcher compatibility; dependency and native-library inventory; capabilities (network/device/IPC); configuration/secrets requirements; persistent-state schema/migration; content digest/signature; SBOM/provenance; health check and rollback policy.

For independent optional artefacts, investigate systemd-sysupdate **components** when the artefact has its own release/version lifecycle. Use **features** for an optional group that is intended to track the host release in lock-step. Do not create a component per skill until prototype evidence shows that the control-plane/metadata overhead and lifecycle are manageable. The v262 `updatectl` commands control `systemd-sysupdated`; actual transfer sources, target paths, version matching and retention are described by the corresponding sysupdate transfer definitions.

The exact Layer 4 runtime model remains RESEARCH: a bounded pilot must compare a trusted/in-process skill group with at least one separate `ovos-skill-launcher` process packaged as a Portable Service. Acceptance must include memory/RSS, startup, messagebus readiness, per-skill dependency conflicts, fault containment, device/network permissions, signed update and rollback. Do not claim Docker's entire isolation model is reproduced merely because the replacement runs as a systemd service.

## 10. Portable Services

Portable Services are the intended production packaging model for OVOS daemons.

The migration direction is:

```text
current container/service boundary
             |
             v
Portable Service image
             |
             +--> systemd unit
             +--> service payload
             +--> explicit sandbox
             +--> persistent state
```

A Portable Service must define its compatibility against the host image, including:

- architecture;
- expected base OS identity / compatibility level;
- service unit;
- executable/runtime requirements;
- required filesystem paths;
- networking requirements;
- device requirements;
- writable state locations;
- update and rollback metadata.

Skills, models and firmware are separate concerns and should not be mechanically packed into every daemon image.

### 10.1 Portable Service security contract

Portable Services are host-integrated services with systemd sandboxing, not fully isolated containers. Every production service must have a per-service policy for identity, privileges, read/write paths, device access network/IPC, syscall restrictions, resources, recovery and credentials. The portable profile is only a baseline: `trusted` is not allowed in production without an explicitly reviewed exception. See [`TODO/SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md).

### 10.2 sysext/confext are not process-isolation boundaries

A `systemd-sysext` overlays `/usr`/`/opt` in the host namespace; a `systemd-confext` changes the effective `/etc` configuration. Neither provides service-level sandboxing. Treat their content as trusted host code/configuration and keep the extension stores root-owned and unwritable by application services. Production extension artifacts must have verified provenance, compatibility metadata and an explicit image-integrity policy. Do not assume systemd's permissive default image policy requires signed Verity images; validate the osen production policy against the exact pinned systemd version. Reject unapproved file collisions and non-additive sysext changes.

The service unit and image trust checks are separate acceptance gates: valid `extension-release` metadata establishes compatibility, not authenticity or a complete ABI proof. `systemd-analyze security` is a diagnostic aid, not the sole security metric.

---

## 11. Hardware abstraction

The hardware architecture has four deliberately separate concepts:

```text
physical device
       |
       v
Linux device
       |
       v
hardware profile
       |
       v
platform role
       |
       v
OVOS capability
```

### Never use as stable identifiers

```text
/dev/snd/card0
/dev/video0
hw:0,0
/dev/i2c-1
```

These are implementation details and can change across reboots, kernels, USB enumeration, board revisions and hotplug events.

### Use stable logical IDs

```text
ovos.audio.input.primary
ovos.audio.input.wakeword
ovos.audio.output.primary
ovos.audio.output.notification
ovos.bluetooth.audio
ovos.camera.primary
ovos.display.primary
```

### Platform profile responsibilities

A profile should describe supported hardware and capability bindings, not become a copy of the entire OS configuration.

Identification should prefer:

1. explicit profile/deployment identifier;
2. board/model information;
3. device-tree compatible strings;
4. DMI/SMBIOS where applicable;
5. PCI/USB IDs;
6. hardware revision/serial;
7. generic fallback.

The platform layer should produce the stable capability map consumed by OVOS.

**Machine-profile validation update (2026-10-18):** the earlier missing-profile test selected the safe `chat-only` behaviour and generated the seven expected user-manager `generator.early` masks. After the system-wide audio integration, a fresh VM boot with `OVOS_MACHINE_PROFILE=audio` activated `ovos-audio.target`, PipeWire and WirePlumber; a separate fresh build with `OVOS_MACHINE_PROFILE=chat-only` left the system audio target/sockets and WirePlumber inactive. The system user units were observed `masked-runtime`. The no-profile case still needs a regression test through the new system-level activation path. Real hardware binding and physical audio capture/playback remain unvalidated.

---

### 11.1 Hardware-profile contract consolidated from the 2026-09 research

Use a versioned machine-readable profile schema and stable logical identifiers such as `ovos.audio.input.primary`, `ovos.audio.input.wakeword`, `ovos.audio.output.primary`, `ovos.bluetooth.audio`, `ovos.camera.primary` and `ovos.display.primary`. Profiles bind detected physical/ Linux devices to roles and capabilities; application code must not bind directly to enumeration order such as `/dev/snd/card0`, `hw:0,0` or `/dev/video0`.

Profile identification should prefer an explicit deployment/profile identifier, then board/model data and device-tree compatible strings, followed by DMI/SMBIOS where applicable and PCI/USB IDs; use a documented generic fallback. Never identify a product solely by device enumeration order. Keep the schema version separate from profile-data versions, and fail safely on an unsupported schema.

Recommended ownership locations are `/usr/lib/ovos/hardware/` for immutable shipped profiles, `/etc/ovos/hardware/` for administrator overrides, `/var/lib/ovos/hardware/` for persistent device-specific state, and `/run/ovos/hardware/` for volatile detection/readiness. Support profile inheritance through explicit deltas rather than whole-file copies. Initrd discovery is limited to hardware needed for boot; broad discovery happens in the host runtime.

Represent hardware readiness explicitly (`ABSENT`, `PRESENT`, `INITIALISING`, `READY`, `DEGRADED`, `FAILED`) rather than as one boolean. Stable logical roles should survive hotplug and changes in physical enumeration. WirePlumber, NetworkManager and BlueZ remain the implementation owners for their domains; OVOS exposes capabilities, not their backend-specific object paths. Maintain a machine-readable hardware compatibility matrix and mark a platform supported only after ts listed kernel, audio, network, Bluetooth and profile tests pass.

## 12. Audio architecture

Target voice hardware is mediated as:

```text
kernel driver / ALSA
        |
      udev
        |
     PipeWire
        |
   WirePlumber
        |
 logical audio roles
        |
       OVOS
```

The known voice hardware work includes an XMOS XVF3510 microphone processor and a TAS5805M amplifier, with I2S/TDM constraints around 48 kHz / 32-bit / 2-slot operation.

The application should never depend directly on ALSA card numbering.

**Implementation status — 2026-10-18:** one system-wide PipeWire/WirePlumber stack is now profile-controlled in the Buildroot overlay. QEMU smoke tests validate service activation for the `audio` profile, inactivity for a separate `chat-only` build, runtime masking of the user-session audio units, a native PipeWire client connection, and the observed PipeWire data-loop scheduling priority. This does not prove actual audio I/O: the QEMU guest has no emulated ALSA sound card. The Pulse protocol handshake, exact socket permissions, effective WirePlumber profile, missing-profile regression and physical RPi4 audio tests remain open. These are tracked as audio acceptance work in `ROADMAP.md`; the architecture and currently reported QEMU evidence are summarized in this document.

---

## 13. Service boundaries

Production service scope is preferred because systemd can apply device, filesystem, capability and resource policies directly.

Core service boundaries are:

```text
messagebus
    |
    +--> core
    +--> listener
    +--> audio
    +--> GUI
    +--> PHAL
```

The dependency graph should be explicit but should not become an indiscriminate restart cascade.

A privileged PHAL admin process is a transitional design. The target is a minimal privileged broker with a narrow operation allowlist and Unix-local authentication/authorisation rather than a root process broadly exposed to the OVOS messagebus.

---

## 14. Runtime ABI contract

The Runtime ABI is broader than glibc/ELF ABI.

It must record and validate:

| ABI element | Requirement |
|---|---|
| CPU | Cortex-A72 baseline |
| libc | glibc version / compatibility policy |
| Python | exact version |
| Python ABI | exact interpreter ABI |
| wheel/platform policy | supported packaging constraints |
| OpenSSL | ABI/feature policy |
| libffi | ABI policy |
| SQLite | ABI policy |
| C++ runtime | required version where native components use it |
| Native extensions | supported / forbidden classes |
| CPU features | minimum supported feature set |

The initial compatibility set should include representative pure-Python and native-heavy workloads such as `cryptography`, NumPy/ONNX Runtime where used, OVOS utility packages, messagebus and core.

Layer 2 publishes the Runtime ABI manifest alongside its package and filesystem manifests. Each Layer 3 extension declares the Runtime ABI/version it was built and tested against. Portable Service extension-release metadata provides a coarse systemd compatibility check; it does not replace ELF, glibc-symbol, Python SOABI or native-library validation.

A service built outside Buildroot must not be called compatible merely because it starts. ABI compatibility requires a repeatable test.

---

## 15. Updates and rollback

The desired model is image-based and transactional:

```text
new artifact
    |
verify metadata/signature/verity
    |
install alongside current version
    |
activate atomically
    |
health check
   / \
 fail  pass
  |      |
rollback  persist
```

The same update architecture covers the base OS, Runtime, Portable Service images, eligible sysext/confext artefacts, skills/components and boot artefacts. The accepted initial policy updates the UKI and matching immutable `/usr`/Verity payload as one release cohort, with A/B for UKI and `/usr`. **Factory image built by mkosi:** 512 MiB ESP, XBOOTLDR, `OVOS-SEED`, populated `usr-A` and matching `usr-verity-A`. **Created on first boot by `systemd-repart` from immutable `/usr/lib/repart.d`:** `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, `/home` and other configured GPT state partitions. First-boot setup creates `/var` as a Btrfs subvolume inside root. The initial UKI is on XBOOTLDR; the ESP contains only the minimal firmware boot chain. The `OVOS-SEED` partition is created in the factory image, but bootstrap artifact payloads are not bundled into it; the approved acquisition/population path remains open. `CopyFiles=` only populates a newly created filesystem, so invalid-seed recovery/replacement remains explicit. The complete A/B/update/rollback implementation is not production-accepted.

For first boot, use `systemd-sysupdate` as the seed installer (decision B2) only after the persistent root and `/var` subvolume are validated and first-boot machine-ID/repart idempotence checks pass. Root encryption remains deferred until unattended unlock/recovery is accepted. Do not put Runtime/service seed artefacts into immutable `/usr/share/factory`. mkosi creates the 512 MiB ESP, XBOOTLDR and the `OVOS-SEED` partition (bootstrap artifacts are not bundled into the factory image) in the factory image; the initial signed UKI is stored on XBOOTLDR, so there is no temporary ESP UKI or XBOOTLDR migration step. First-boot `systemd-repart` creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, `/home` and other configured GPT state partitions; first-boot setup establishes `/var` as a Btrfs subvolume within root. A separate signed manifest and digest verifier must fail closed before local sysupdate transfers run. `CopyFiles=` does not refresh an existing partition, so invalid-seed recovery must be designed separately.

The target is to install Runtime/Portable Service images under `/var/lib/portables/` and retain versioned sysext/confext candidates in private `/var/lib/ovos/extension-store/` and `/var/lib/ovos/confext-store/`; these paths are not yet protected by production root encryption, which remains blocked pending unattended unlock/recovery; expose only one selected active image per extension under `/var/lib/extensions/` and `/var/lib/confexts/` to avoid merging all retained versions. `OVOS-SEED` is created in the factory image, but bootstrap artifacts are not bundled into it; the approved acquisition/population path remains open and must not use `/usr/share/factory`, Host `/usr`, ESP or XBOOTLDR as a shortcut. Local `systemd-sysupdate` sources do not get remote URL-source GPG manifest verification from `Verify=`, so a separate signed-manifest and digest verifier must fail closed before local transfers run. See [`TODO/IMAGE-UPDATE-CHAIN.md`](TODO/IMAGE-UPDATE-CHAIN.md). Keep seed retention/factory-reset/recovery policy explicit.


### 15.1 Concrete Host image and update chain — proposal

The initial implementation design is now documented in [`TODO/IMAGE-UPDATE-CHAIN.md`](TODO/IMAGE-UPDATE-CHAIN.md). The initial image contains the populated `usr-A` and matching `usr-verity-A`; first-boot `systemd-repart` creates the empty `usr-B` and `usr-verity-B` slots (plus a B `usr-verity-sig` slot if the selected image policy uses a separate signature partition). The Host transfer cohort updates the `/usr` payload, matching Verity artefact(s), and UKI under one release version. The source artifact names must carry the source partition UUID (`@u`) so sysupdate can assign the correct GPT UUID to the destination slot.

Recommended boot storage split, pending validation:

- **ESP `/efi`:** Raspberry Pi firmware, EDK2 handoff files, systemd-boot, and optionally a small separately named recovery UKI. No bulk Runtime/service seeds.
- **XBOOTLDR `/boot`:** versioned UKIs under `/EFI/Linux/`, with systemd-boot boot-counting suffixes. `PathRelativeTo=boot` in the UKI transfer deliberately resolves here.
- **`OVOS-SEED` → `/run/ovos-seed`:** dedicated read-only Linux data partition for the small mandatory bootstrap set. Local payloads require a separate signed-manifest/digest verification step before invoking local-source sysupdate definitions.

Use `/var/lib` on the persistent root for installed Runtime/Portable Service images in the first implementation rather than adding a dedicated `OVOS-CONTENT` DDI before the Host update path is proven. The target LUKS2 root boundary is not enabled until unattended unlock and recovery are accepted. Keep the `usrhash=` embedded in each signed UKI bound to the matching `/usr`/Verity slot. Validate `mount.usr=dissect` + `usrhash=` with both A/B slots present on the pinned systemd build.

Host boot success must not be blessed solely because a generic systemd target is reached. A local OVOS boot-health check must gate `systemd-bless-boot.service`; failed checks must remain unblessed and cause a controlled reboot/watchdog cycle so boot counting can fall back to the previous known-good UKI. Service/runtime updates need a separate activation controller and health-based rollback.

---

## 16. Trust architecture

```text
source revisions
     |
     v
reproducible build inputs
     |
     v
Buildroot artifacts + SBOM/provenance
     |
     v
mkosi / image composition
     |
     v
Verity protected image
     |
     v
signed UKI / Secure Boot
     |
     v
device boot
```

TPM measurement is a further trust layer, not a substitute for signed boot artifacts. Its exact production role remains to be decided after the base Secure Boot + Verity chain is proven.

---

## 17. Data-at-rest encryption

The confidentiality goal in the threat model now has an explicit storage policy. Encrypt persistent confidential data; use integrity verification—not encryption—as the primary control for public immutable software.

| Area | Target policy | Status / rationale |
|---|---|---|
| ESP, systemd-boot, UKI and required pre-boot files | Remain readable; no secrets; authenticate/sign where applicable | Pre-boot code must be readable before encrypted storage is unlocked |
| Immutable Host `/usr` (EROFS) | No default LUKS layer; protect with signed boot chain and dm-verity | Code authenticity/integrity, not confidentiality, is the objective |
| Root `/` including `/etc` and `/var` subvolume | One LUKS2 boundary with device-specific unattended unlock | Target policy; implementation blocked until the unattended unlock/recovery gate passes |
| `/home` | Independent LUKS2 volume with device-specific unattended unlock | Target policy; implementation blocked until the unattended unlock/recovery gate passes |
| Portable Service / Runtime image storage | Target is storage under `/var/lib` on persistent root, covered by the eventual root LUKS2 boundary | Exact boundary (`OVOS-CONTENT` versus `/var/lib`) remains open; root encryption is blocked pending unattended unlock/recovery |
| Secret-bearing configuration | Keep source in encrypted persistent storage or external/systemd credential flow | Never distribute device credential in generic image/factory defaults |
| Swap | Prefer zswap as the compression layer in front of a per-boot encrypted disk-backed fallback | QEMU encrypted-swap activation/reboot/stop/restart prototype passed; zswap is enabled with LZ4, a 20% pool cap and shrinker disabled, but write reduction is not demonstrated |

The accepted policy is not yet a selected production unlock implementation. Candidate paths are (a) investigate Raspberry Pi Secure Boot Provisioner/device-unique OTP secret, noting that its stock boot flow is not proven compatible with the project's EDK2/UEFI/systemd-boot/UKI chain, and (b) a systemd/cryptsetup LUKS2 flow with TPM2 or another suitable hardware-bound secret where supported. Manual CLI passphrase entry is not an acceptable normal boot path for OVOS's unattended first-boot design and is not the next implementation step. See `ENCRYPTION.md`.

### Swap compression and fallback

The target direction is **zswap in front of disk-backed swap**, not zram plus disk swap. Zswap compresses swap pages in RAM and lets the kernel evict cold entries to the backing swap device when pressure requires it. This can reduce swap writes but cannot guarantee zero writes: incompressible pages, a full pool, or memory pressure can still lead to disk I/O. Preserve the existing 1 GiB swap-partition size as a test baseline until workload evidence justifies resizing it; the partition's configured capacity does not itself cause swap-page writes.

Use a percentage-based zswap pool cap so the ceiling scales with kernel-managed RAM. The current QEMU runtime reports `zswap.max_pool_percent=20`, `zswap.accept_threshold_percent=90`, `compressor=lz4`, and `shrinker_enabled=N`. Treat these as observed prototype settings, not production selections. Compare 10%, 15% and 20% caps only under bounded workloads; test the pressure-aware shrinker only if the pinned kernel supports it and the reclaim/failure behavior can be measured safely. Do not enable zram alongside this setup by default.

Swap remains a data-at-rest security concern. The backing device must not be used as plaintext swap in production. The QEMU per-boot randomized dm-crypt swap prototype has passed activation, reboot, stop and restart checks, using a source-controlled service rather than assuming a pre-delivered `/etc/crypttab` exists in the `/usr`-only image. Failure-path, factory-reset, physical-target and workload acceptance remain open. Confirm the raw partition cannot be activated directly as plaintext swap.

The mkosi PR [#4484](https://github.com/systemd/mkosi/pull/4484), merged 2026-10-16, permits user-provided `systemd-repart` definitions for extension and Portable Service images. Use those definitions only where the chosen design requires per-image encryption/verity policy. This does not add a universal mkosi `Encrypt=` option or provision runtime keys. Pin and test the exact mkosi/systemd-repart versions, image sizing, unlock and activation path before adoption.

---

## 18. Architecture decisions that are already clear

### AD-01 — Buildroot owns target software production

The immutable image build consumes Buildroot artifacts. The downstream image assembler must not become a second package/build system for the same target payload.

### AD-02 — EDK2 is first-class

Production UEFI firmware should be built from source by the project. PFTF/RPi4 is a reference/validation source, not the production dependency.

### AD-03 — `/var` identity is preserved

Preserve first-boot machine-ID persistence and root-repart idempotence. `/var` is a root Btrfs subvolume in the selected topology, not a separate machine-ID-derived GPT DDI.

### AD-04 — Portable Services are the default daemon packaging direction

Layer 3 services are implemented as systemd Portable Services. The current implementation target is a separately built Layer 2 Runtime base with per-service Layer 3 extension images. Raw EROFS+Verity images are selected as the distributed Runtime/service artefact format. The first-boot seed installer is `systemd-sysupdate`; boot source location, local signature validation and factory-reset retention remain implementation work. The production update contract remains subject to validation against the project systemd version.

### AD-05 — OVOS stays Python

Layer 1 does not contain Python in the current host base image. CPython and shared native dependencies belong in the Layer 2 Runtime; service-specific application payloads belong in Layer 3. Rust adoption is for suitable low-level OS components where it provides a measurable security, reliability or performance advantage, not a replacement for the OVOS Python application architecture.

### AD-06 — Production is not a development environment

Compilers, headers, Cargo tooling, Git, debuggers, tracing tools and broad administration utilities do not belong in a production target image unless a concrete on-device runtime dependency proves otherwise. Build-time toolchains needed to compile the Host kernel or Runtime/service packages remain in the build environment.

### AD-15 — Network ownership is split by interface domain

`NetworkManager` owns physical interfaces/Wi-Fi; `systemd-networkd` owns OVOS-created internal virtual links only. A link must never be managed by both. Internal network addressing is allocated from a controlled RFC1918 slice in `172.16.0.0/12`; physical deployment networks may use `192.168.0.0/16`, but collisions must be detected/configurable. Architectural decision accepted; implementation, route/DNS rules and subnet allocation remain to be tested.

### AD-16 — Persistent confidential data is encrypted at rest

The persistent root (including `/etc` and the `/var` Btrfs subvolume) and separate `/home` are target LUKS2-encrypted data boundaries; wherever Portable Service/Runtime images are stored below `/var/lib`, that data would be covered by the root boundary once implemented. The immutable Host `/usr` remains unencrypted EROFS protected by dm-verity and the authenticated boot chain. Generic release images must not contain shared production data keys. The policy is accepted; production root/home encryption is blocked until fully unattended device-specific unlock, provisioning and recovery are designed and tested.

### AD-19 â Portable Service and extension hardening is an explicit release contract

Production Portable Services must use reviewed systemd sandbox profiles plus per-service policy and acceptance tests; the `trusted` profile is prohibited absent an approved exception. The ordinary-service baseline includes `UMask=0077` and `RestrictRealtime=yes`; RT/audio exceptions are per service and must be validated against actual workloads. MDWE, syscall filtering and network/BPF controls are staged against the pinned systemd/kernel and real OVOS workloads. `sysext` and `confext` are treated as trusted host-software/configuration artifacts because they do not create process isolation. Production DDI activation must reject unprotected images and verify provenance, compatibility, content overlap and rollback behavior. `systemd-analyze security` is diagnostic rather than a sole score-based gate. Implementation and exact image-policy configuration remain open until tested against the project's pinned systemd version.

### AD-20 — Prefer zswap with an encrypted disk-swap fallback

Use kernel zswap as the compressed in-RAM tier in front of disk-backed swap. Do not run zram alongside the fallback as the default design. The current QEMU kernel reports a 20% zswap pool ceiling, 90% acceptance threshold, LZ4 compressor and disabled shrinker; these are observations, not production selections. Compare alternative pool caps and test the pressure-aware shrinker only after a safe test workload has been defined. Keep the current 1 GiB backing partition as a baseline until swap-in/out and storage-write measurements justify resizing. The QEMU per-boot randomized dm-crypt swap prototype passed activation, reboot, stop/teardown and restart checks; failure-path, factory-reset and physical-target acceptance remain open. The bounded zswap test observed stored pages but did not prove reduced block-device writes; write-performance acceptance remains open.

---

## 19. Open architecture decisions

These are the remaining explicit choices that should not be silently buried in implementation details.

| ID | Decision | Current direction | Final selection |
|---|---|---|---|
| AD-07 | Layer 2 Runtime construction and composition | Standalone Buildroot Runtime base for Layer 3 Portable Service extensions; distributed raw EROFS+Verity images | Format/direction selected 2026-10-20; metadata, image policy, ABI and update/rollback require tests |
| AD-08 | Shell | Keep Bash initially; audit and benchmark Dash | Open |
| AD-09 | D-Bus implementation | Must be explicit and benchmarked; current source set does not state one final implementation | Open |
| AD-10 | Privileged PHAL boundary | Minimal privileged broker replacing broad root admin | Open implementation design |
| AD-11 | TPM2 production role | After signed boot + Verity proof | Deferred |
| AD-12 | Anti-rollback policy | Required for release architecture | Open |
| AD-13 | Plugin process isolation | In-process plugins are trusted today | Future architecture track |
| AD-14 | Rust toolchain / target package placement | Separate build-time compiler, kernel Rust requirements and target runtime libraries; audit actual Buildroot selections before moving packages | Open until current config and installed files are audited |
| AD-15 | Network ownership | NetworkManager for physical interfaces/Wi-Fi; systemd-networkd for OVOS-owned internal virtual links only | Decision accepted; implementation, routing/DNS and non-overlapping CIDRs need tests |
| AD-16 | Data-at-rest encryption | One LUKS2 root boundary (including `/etc` and `/var` subvolume) plus independent LUKS2 `/home`; immutable `/usr` uses Verity, not LUKS | Target policy accepted; production implementation blocked until unattended device-specific unlock, provisioning and recovery pass the design gate |
| AD-17 | Portable Service content storage | Compare dedicated `OVOS-CONTENT` DDI with storing images under `/var/lib` on root | Open; choose based on lifecycle, recovery, update/rollback and DDI testing |
| AD-18 | Device-bound unlock mechanism | Compare Raspberry Pi Secure Boot Provisioner/OTP path with systemd-cryptenroll/TPM2 or physical recovery-based options | Open; Compute Module 4/4S are documented as supported, but support for ordinary Pi 4 Model B and compatibility of the boot/image flow with OVOS remain unproven |
| AD-20 | Swap compression and fallback | zswap before per-boot encrypted disk-backed swap; no default zram tier | QEMU encrypted-swap activation/reboot/stop/restart prototype passed; zswap write reduction, production cap, shrinker policy and failure/target tests remain open |
| AD-21 | Compression strategy | Proposed artifact-specific selection. Current systemd-repart documents EROFS Compression=/CompressionLevel= for LZ4, LZ4HC, LZMA, DEFLATE, libdeflate and Zstandard; per-file hints and other advanced mkfs.erofs options are not exposed by the documented repart interface. Initrd and archive policy remain separate. Btrfs root `/` (including the `/var` subvolume) and separate `/home` need runtime compression benchmarks; measure `/var` workloads separately but do not treat it as an independent partition; distinguish mkfs-time compression from mount-time compression. | Proposed only; pin actual tool/kernel versions and measure on physical RPi4 before selection |

---

### AD-22 — Runtime/service artifact format and first-boot seed installation

**Decision (2026-10-20):** use raw disk-image artefacts based on EROFS plus Verity (A2) for the Layer 2 Runtime and Layer 3 Portable Service/host-extension artefacts where the relevant systemd image format supports them. Use `systemd-sysupdate` for first-boot seed installation (B2), not a bespoke copy manager. Seed artefacts must not be embedded under immutable `/usr/share/factory`.

**Implementation proposal:** ESP for firmware/EDK2/systemd-boot; XBOOTLDR for A/B UKIs; a separate read-only `OVOS-SEED` partition for the minimum public seed set; `/var/lib/portables/` for versioned Runtime/service images; private `/var/lib/ovos/*-store/` paths for retained sysext/confext candidates and only one selected active image per extension in the normal extension discovery paths. These persistent paths are intended to be protected by the target root LUKS2 boundary, but production encryption remains blocked until unattended unlock/recovery is proven. The `OVOS-SEED` partition is part of the factory layout; the exact public seed payload sourcing/population contract must be explicit and must not be confused with `/usr/share/factory`. See `TODO/IMAGE-UPDATE-CHAIN.md` for candidate repart and sysupdate transfer files.

**Still open / unaccepted:** final partition sizing and merge behaviour; exact local-manifest signature verifier; `mount.usr=dissect` + `usrhash=` with two `usr` slots; pinned systemd-262 portable DDI/image policy; factory-reset/recovery/seed retention; boot-health gate and fault-injected rollback.

### AD-23 — Initial Host A/B release cohort

**Decision (2026-10-20):** initially update the UKI and matching immutable `/usr` + Verity payload together as one versioned release cohort, retaining A/B instances for UKI and `/usr`. Do not independently promote one half of the boot/integrity pair.

**Implementation proposal:** two `usr` slots plus matching `usr-verity`/optional `usr-verity-sig` slots, with two versioned UKIs stored on XBOOTLDR and using systemd-boot boot counting. The UKI embeds `usrhash=` for its matching `/usr`.

**Still open / unaccepted:** exact slot sizes/labels/UUID propagation; systemd-262 `mount.usr=dissect` behaviour with both `usr` partitions present; boot-success health gating; watchdog/failure reboot; anti-rollback and recovery tests on the actual EDK2 → systemd-boot → UKI path.

### AD-24 — OVOS Layer 4 naming and skill execution model

**Decision direction (2026-10-20):** Layer 4 names the skill/plugin/application-artefact distribution class; it is not a guaranteed process boundary. Treat in-process skills as trusted code. Preserve both low-memory in-process execution for trusted skills and a separately sandboxed process/Portable Service model for selected skills, contingent on a measured prototype. The older supplemental model that called confext “Layer 4” is superseded; confext is a parallel host-configuration mechanism.

**Open:** skill artifact schema; component vs feature grouping; process/IPC model; ABI and dependency manifests; runtime package installation policy; capability policy; health/restart and migration of per-skill state.

### AD-25 — Profile-driven audio and optional host add-ons

**Decision (2026-10-20):** the existing machine-profile-driven systemd generator remains authoritative for audio profile selection (D1). Machine-specific drivers, binaries and host-level configuration may be shipped as optional host add-ons: sysext for approved host `/usr`/`/opt` content and confext for approved host `/etc` content. These artefacts remain privileged host software/configuration, not Portable Service process isolation.

### AD-26 — ESP/XBOOTLDR, OVOS-SEED and Host A/B update design

**Decision (2026-10-21, confirmed):** retain the existing 512 MiB ESP for Raspberry Pi firmware/EDK2 and the minimal firmware boot chain. mkosi creates ESP, XBOOTLDR, `OVOS-SEED`, populated `usr-A` and matching `usr-verity-A` in the factory image. The initial signed UKI is on XBOOTLDR, which is the `$BOOT` location for versioned/boot-counted A/B UKIs. First-boot `systemd-repart`, using the complete definitions in immutable `/usr/lib/repart.d`, creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, `/home` and other configured GPT state partitions; first-boot setup establishes `/var` as a Btrfs subvolume within root. The `OVOS-SEED` partition is created in the factory image, but bootstrap artifact payloads are not bundled into it; the approved acquisition/population path remains open. `CopyFiles=` does not refresh an existing partition, so invalid-seed recovery/replacement must be explicitly designed. Do not pre-create B slots, the root Btrfs partition or `/home` in build-time `mkosi.repart/`; `/var` is a subvolume, not a partition. The actual EDK2/systemd-boot chain, GPT type/labels, sysupdate cohort, Verity hash binding and rollback must be tested on the pinned versions.

**Required before implementation freeze:** inspect the generated GPT and mounts; prove mkosi source staging is isolated; validate first-boot creation of B slots and state partitions; verify seed manifest/digests; test Host A/B transfer, boot counting and rollback on the pinned systemd/mkosi build.

## 20. Architecture freeze criteria

The architecture is ready for production implementation only when all of the following are demonstrated:

- [ ] RPi4 firmware -> EDK2 -> systemd-boot -> UKI -> Linux -> systemd boots the project image.
- [ ] Buildroot -> mkosi artifact contract is machine-checkable.
- [ ] `/usr` is immutable and verified as intended.
- [ ] Root Btrfs, `/var` subvolume and separate `/home` partition semantics are explicit and tested.
- [ ] First boot and subsequent boots preserve intended machine identity semantics.
- [ ] Cloning, reinstall, A/B switch and factory reset semantics are documented and tested.
- [ ] Layer 2 has a dedicated Buildroot defconfig and independent output root; the Host output is untouched.
- [ ] Layer 1 remains free of Python and does not inherit OVOS application-runtime dependencies.
- [ ] Runtime package, filesystem and ABI manifests are generated and validated.
- [ ] Runtime ABI is documented and tested.
- [ ] Runtime-base + Layer 3 extension composition is validated against the project's systemd version; remaining image-format/update choices are evidence-based.
- [ ] At least one OVOS daemon operates as a Portable Service extension over the Runtime base.
- [ ] Service configuration can be updated independently where intended.
- [ ] Service state is persistent and separated from immutable code.
- [ ] Independent service update and rollback are proven.
- [ ] Secure Boot + Verity trust chain is validated on hardware.
- [ ] Release signing and key lifecycle are documented.
- [ ] Root (including `/etc` and `/var` subvolume) and `/home` are encrypted only after the unattended unlock gate passes; unlock/recovery are tested on device.
- [ ] Portable Service storage is selected and encrypted; no shared production key is present in release images.
- [ ] Factory reset, key rotation, recovery, UKI update and rollback preserve data/access policy.
- [ ] NetworkManager/systemd-networkd ownership does not overlap; internal subnet conflicts are tested.
- [ ] Security and performance regression gates run automatically in CI.

---

# 21. External verification

- Buildroot manual — out-of-tree builds and `O=<directory>`: https://buildroot.org/downloads/manual/manual.html
- Buildroot `br2-external` customization: https://github.com/buildroot/buildroot/blob/master/docs/manual/customize-outside-br.adoc
- systemd Portable Services and extension images: https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md
- systemd `os-release` and extension compatibility metadata: https://github.com/systemd/systemd/blob/main/man/os-release.xml
- Linux kernel Rust support and `rustavailable`: https://www.kernel.org/doc/html/latest/rust/quick-start.html
- CPython configure options for PGO/LTO: https://github.com/python/cpython/blob/main/Doc/using/configure.rst
- systemd machine-id / `/var` issue #36789: https://github.com/systemd/systemd/issues/36789
- mkosi custom repart definitions for Portable Service/extension images, PR #4484: https://github.com/systemd/mkosi/pull/4484
- mkosi Verity and encrypted partition example: https://github.com/systemd/mkosi/blob/main/docs/root-verity.md
- systemd-cryptenroll reference: https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptenroll.html
- Raspberry Pi Secure Boot Provisioner (device families and provisioning flow): https://github.com/raspberrypi/rpi-sb-provisioner
- Raspberry Pi 4 provisioning guidance: https://github.com/raspberrypi/rpi-sb-provisioner/blob/main/docs/device-guidance/pi4.md
- Raspberry Pi security architecture: https://www.raspberrypi.com/documentation/security/security-architecture.html
- Raspberry Pi Secure Boot Provisioner: https://www.raspberrypi.com/documentation/security/secure-boot-provisioner.html
- systemd Portable Services and profiles: https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md
- systemd service sandbox settings: https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- systemd sysext/confext image policy: https://www.freedesktop.org/software/systemd/man/latest/systemd-sysext.html and https://www.freedesktop.org/software/systemd/man/latest/systemd.image-policy.html
- systemd hardening implementation and acceptance criteria: [TODO/SYSTEMD-SERVICE-HARDENING.md](TODO/SYSTEMD-SERVICE-HARDENING.md)
- systemd first-boot machine-id lifecycle documentation/issues



## AstrOS comparative review — retained architecture decisions

The AstrOS comparison is tracked in [TODO/ASTROS-COMPARATIVE-RESEARCH.md](TODO/ASTROS-COMPARATIVE-RESEARCH.md). It does not change accepted OVOS architecture: Buildroot remains target package/toolchain authority; mkosi assembles images; Host `/usr` remains EROFS + dm-verity; Host UKI and matching `/usr`/Verity remain one A/B cohort; Layer 2 Runtime and Layer 3 Portable Services remain separate from Host sysext/confext; root and `/home` remain separate LUKS2 boundaries, with `/var` as a root Btrfs subvolume. New validation work covers signed Verity/image policy, TPM2 initrd-only PCR policy on later x86-64, sysupdate transfer semantics and factory-reset/recovery lifecycle. These are research gates, not accepted implementation changes.
