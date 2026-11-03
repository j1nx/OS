# OpenVoiceOS OS — Development and Technical Overview

> **OpenVoiceOS Immutable OS** is the operating-system layer for a privacy-first, appliance-style OpenVoiceOS deployment.
>
> The target architecture is Buildroot + br2-external for authoritative target software production, mkosi/systemd-repart for image composition, EDK2/UEFI + systemd-boot + UKI for boot, systemd for service integration and isolation, and an immutable `/usr`, a persistent Btrfs root `/` containing `/etc` and the `/var` subvolume, and a separate Btrfs `/home` partition.

**Status:** Development / implementation baseline — not yet production-complete  
**Primary platform:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  (Raspberry Pi5 and X86_64 next)
**Userspace libc:** glibc  
**Kernel baseline:** Raspberry Pi `rpi-7.3.y`, Linux 7.3-rc7-era source. A `7.3.0-rc7-ovos-rt` PREEMPT_RT candidate has been clean-built and booted in QEMU; exact source/config/artifact provenance, physical RPi4 RT boot and performance acceptance remain open.  
**Application architecture:** OVOS remains Python; low-level OS userspace may use Rust where justified  
**Last reviewed:** 2026-10-30

---

## What this repository is

This repository builds the operating-system foundation around OpenVoiceOS. It is not a rewrite of OVOS itself.

The architecture deliberately separates:

```text
                    OVOS application layer
                 Python / skills / orchestration
                              |
                    stable OVOS APIs
                              |
                 OVOS platform / capabilities
                              |
        +---------------------+----------------------+
        |                                            |
  hardware services                           system services
 udev / PipeWire / NM / BlueZ              D-Bus / systemd
        |                                            |
        +---------------------+----------------------+
                              |
                           Linux
                              |
               Raspberry Pi / ARM64 hardware
```

The project has progressed beyond a build-only scaffold: a generated image has been reported booting to a login prompt on physical Raspberry Pi 4 hardware and in the mkosi/QEMU workflow, with the Raspberry Pi `rpi-7.3.y` branch updated to the current RC7-era commit, as reported by the project. The exact source commit and running `uname -r` still need to be captured in the release evidence. This is a **successful prototype boot**, not production acceptance. Reproducible firmware/UKI handoff, final partition/DDI behaviour, first-boot machine-ID persistence and root-repartition idempotence, Runtime ABI, Portable Services, full Secure Boot/Verity validation and update/rollback still require explicit tests. The dated acceptance snapshot is maintained in [`ROADMAP.md`](ROADMAP.md).

---

## Design goals

### Primary goals

- Immutable, appliance-style Linux base.
- Small and deliberately owned production userspace.
- One authoritative provider per capability.
- Deterministic and reproducible build inputs.
- Strong service isolation and least privilege through systemd.
- Fast wake-word and audio responsiveness under contention.
- Graceful degradation instead of global collapse under resource pressure.
- Hardware abstraction based on stable logical roles rather than Linux enumeration numbers.
- Atomic image/service updates with rollback capability.
- A clear separation between build-time artifacts, immutable runtime code, configuration and persistent state.

The userspace research explicitly keeps OVOS application code and CPython optimisation on a separate track. The Rust strategy is for operating-system utilities and suitable low-level native components, not for replacing the OVOS Python architecture.

---

## Target architecture at a glance

```text
Raspberry Pi firmware
        |
        v
     EDK2 UEFI
        |
        v
   systemd-boot -> UKI -> Raspberry Pi Linux `rpi-7.3.y` (RC7-era source; PREEMPT_RT candidate booted in QEMU, physical/performance acceptance open)
        |
        v
   systemd (PID 1)
        |
        +--> Layer 1: minimal immutable Host (`/usr`, no Python)
        |      +--> systemd / udev / D-Bus / NetworkManager
        |      +--> PipeWire / WirePlumber / BlueZ
        |
        +--> persistent state: `/var` + `/home`

Layer 2 — separate Buildroot Runtime root
        +--> Python + standard library
        +--> shared, ABI-pinned native dependencies

Layer 3 — Portable Service extension images
        +--> messagebus / core / listener / audio / GUI / PHAL

Layer 4 — versioned skill/plugin/application artefacts (execution mode depends on trust and resource policy)

Build pipeline:
  Host:    Buildroot -> mkosi -> systemd-repart -> bootable Host image
  Runtime: Buildroot (separate output root) -> Runtime base artifact
  Service: Layer 3 extension -> layered with Runtime at activation

Integrity: Secure Boot + signed UKI + Verity (as implemented/validated)
Updates: systemd-sysupdate (integration and rollback still to be proven)
```

The implementation target is a separately built Layer 2 Runtime used as the base of Layer 3 Portable Service extension images. Layer 1 currently contains no Python. The accepted distributed artifact format is raw EROFS + Verity. A host `systemd-sysext` is a different mechanism and does not automatically supply dependencies inside the Portable Service root. First boot should use systemd-sysupdate to seed images into the correct `/var/lib` locations once `/var` is ready; a local seed source requires a separately verified signature/manifest. The exact image policy, ABI, activation and update/rollback contract still require validation. Layer 4 is a distribution class for skills/plugins, not automatic isolation: the old Docker repo is migration evidence only, not a source of truth.

---


### Image and update lifecycle (2026-10-21)

The selected GPT layout includes the 512 MiB ESP, XBOOTLDR, a dedicated `OVOS-SEED` partition, populated `usr-A` and matching `usr-verity-A` in the factory image. The initial signed UKI is on XBOOTLDR; the ESP carries only the minimal firmware/EFI chain, with no ESP-to-XBOOTLDR migration step. First-boot `systemd-repart` creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, separate `/home` and other configured state partitions. First-boot setup creates `/var` as a Btrfs subvolume inside root; `/var` is not a separate GPT partition. **Bootstrap artifacts are not bundled into the factory image.** The method for obtaining and populating `OVOS-SEED` with those public artifacts, verifying their signature/digests, retrying failures and recovering from invalid contents remains an implementation gate. Do not assume `CopyFiles=` repopulates an existing partition, or move the artifacts into immutable `/usr/share/factory`, ESP or XBOOTLDR as a workaround. See [`TODO/IMAGE-UPDATE-CHAIN.md`](TODO/IMAGE-UPDATE-CHAIN.md) for the complete design and validation gates.

## Current implementation status

The current repository already establishes a substantial foundation:

| Area | Current status |
|---|---|
| Buildroot external tree | Implemented |
| Raspberry Pi 4 / aarch64 | Implemented |
| glibc target | Implemented |
| systemd target | Implemented |
| Layer 1 Host excludes Python | Present in current host base image |
| Independent Layer 2 Buildroot defconfig/output root | Not yet implemented / validated |
| Runtime package/filesystem/ABI manifests | Missing |
| Layer 3 Portable Service extension images | Missing |
| Layer 2/3 production artifact format | Decision accepted 2026-10-20: raw EROFS + Verity; implementation / image-policy validation missing |
| First-boot seed installation | `systemd-sysupdate` accepted as installer; concrete proposal separates ESP, XBOOTLDR and read-only `OVOS-SEED`; partition sizing, signature verifier and factory-reset behavior remain unvalidated |
| Layer 4 skill/plugin distribution and execution model | Design direction: versioned artifacts; in-process trust vs separate-process Portable Services must be validated |
| EROFS / EFI / related kernel capabilities | Implemented / partial depending on path |
| Host-side mkosi integration | Implemented |
| Buildroot post-build / post-image handoff | Implemented |
| Initial GPT / EROFS / Verity layout | Partial; complete layout, verity validation and DDI behaviour remain unaccepted |
| sysupdate definitions | Existing definitions partial; candidate Host/seed/component templates documented in `TODO/IMAGE-UPDATE-CHAIN.md` and its example bundle, not yet validated on the generated GPT image |
| Secure Boot / Verity hooks | Partial |
| Source-built RPi4 EDK2 | Implemented |
| UEFI -> bootloader -> UKI -> Linux -> systemd | Prototype boot to login observed on physical RPi4 and QEMU; production/reproducibility acceptance remains open |
| Persistent root and `/var` | Root Btrfs partition plus `/var` Btrfs subvolume is the target; active repart, subvolume creation, mount and machine-ID persistence tests remain open |
| `/home` DDI | Separate Btrfs partition is the target; active repart, mount and growth acceptance remain open |
| First-boot `machine-id` contract | Persistence, clone behaviour and initrd/host/repart idempotence still require acceptance |
| Concrete OVOS Runtime artifact | Missing / research |
| Portable Service images | Missing |
| Buildroot -> service Runtime ABI proof | Missing |
| Demonstrated A/B update model | Design draft in `TODO/IMAGE-UPDATE-CHAIN.md`; actual `/usr`/Verity slot pairing, XBOOTLDR UKI boot counting, health-gated blessing and rollback remain untested |
| Fully validated Secure Boot trust chain | Not yet accepted end-to-end |
| Persistent-data encryption | LUKS2 root (including `/etc` and `/var` subvolume) plus independent `/home` are target policy; production implementation is blocked pending unattended per-device unlock and tested recovery |
| Encrypted swap / zswap | Per-boot encrypted backing-swap prototype built and tested in QEMU; zswap is enabled, but real write reduction, shrinker policy and workload measurements remain open |
| Artifact compression (AD-21) | Research in progress; compare reported `/usr` Zstandard baseline against EROFS alternatives and separately benchmark Btrfs `/`, `/var`, `/home` with runtime write/read and CPU measurements; see [`COMPRESSION.md`](COMPRESSION.md) |
| Artifact compression (EROFS / initrd / archives) | Research; reproduce reported `/usr` Zstandard baseline, then compare uncompressed EROFS, LZ4/LZ4HC and explicit Zstandard levels; initrd and archive choices need separate measurements; see [`COMPRESSION.md`](COMPRESSION.md) |
| Writable Btrfs compression (root `/` with `/var` subvolume, separate `/home`) | Research; benchmark root and `/home` as separate filesystems and measure `/var` workloads separately without treating it as a partition; distinguish mkfs-time image population from runtime mount options; see [`COMPRESSION.md`](COMPRESSION.md) |
| PREEMPT_RT / resource management | RT candidate `7.3.0-rc7-ovos-rt` clean-built and booted in QEMU; exact config/artifact provenance, physical RPi4, driver/audio, resource-policy and latency acceptance remain open |
| Machine-profile audio activation | System-wide `audio` and `chat-only` profiles smoke-tested in separate QEMU builds; missing-profile regression through system-level activation and physical audio remain open |

---

## Build pipeline

Build ownership is intentionally split:

```text
Buildroot source tree + br2-external
    |
    +-- Host defconfig + Host output root
    |       +-- kernel / DTBs / firmware handoff
    |       +-- systemd / platform services
    |       +-- minimal Host rootfs (no Python)
    |                    |
    |                    v
    |                  mkosi
    |                    +-- GPT / systemd-repart
    |                    +-- initrd / UKI integration
    |                    +-- Verity / signatures / sysupdate metadata
    |                    v
    |              signed immutable Host image
    |
    +-- Runtime defconfig + distinct Runtime output root
            +-- Python / shared native dependencies
            +-- Runtime-specific post-build + manifests
            +-- independent Runtime artifact for Portable Service base
                                      |
                                      v
                           Layer 3 service extension images
```

Buildroot must remain authoritative for target software production. mkosi must consume the Host artifacts rather than independently rebuilding the target userspace. Host and Runtime use the same Buildroot source and `br2-external` tree but must have separate configurations and output roots. If the existing Host output root is `<repo>/output/`, an example Runtime root is the sibling `<repo>/output-runtime/`; `O=` must name that root, not `<repo>/output/host` (which is an internal Buildroot directory), nor the existing Host output root. Runtime build integration must not automatically reuse host-only post-build assumptions.

---

## Production userspace policy

The project follows a capability ownership model rather than package maximalism:

| Capability | Intended owner |
|---|---|
| PID 1 / service supervision | systemd |
| Device management | systemd-udev |
| Logging | systemd-journald |
| Timers | systemd timers |
| Runtime user/group creation | systemd-sysusers + Buildroot users table |
| Physical network interfaces / Wi-Fi | NetworkManager |
| OVOS-owned internal virtual links | systemd-networkd; restricted to the internal virtual-network domain |
| Wi-Fi authentication | selected NM backend |
| Bluetooth | BlueZ |
| Audio graph / policy | PipeWire + WirePlumber |
| Kernel module management | kmod |
| Core POSIX/GNU-style utilities | uutils where compatible |
| Remaining low-level utilities | selected util-linux / procps-ng |
| System IPC | D-Bus |
| OVOS application IPC | OVOS messagebus |
| Image construction | Buildroot + mkosi |
| GPT / partition layout | systemd-repart |
| Boot artifact | UKI |
| Updates | systemd-sysupdate |
| Optional immutable `/usr` additions | systemd-sysext |
| Configuration extensions | systemd-confext where appropriate |

### Network ownership domains

NetworkManager owns physical network interfaces and the physical-network configuration used by OVOS components. `systemd-networkd` is reserved for OVOS-created internal virtual interfaces (for example, links/bridges used by portable workloads). The two managers must never configure the same link. Use explicit RFC1918 CIDR allocations: the current direction is to allocate the internal OVOS network from a non-overlapping slice of `172.16.0.0/12`; `192.168.0.0/16` is a possible physical-site convention, not a safe universal assumption. Final subnets and collision handling remain open implementation work.

BusyBox is intended to be removed from the production image only after its dependencies and scripts have been audited and the alternatives have passed compatibility tests.

---

## Security model

The security architecture is based on multiple layers. The target is per-device LUKS2 around the persistent root Btrfs partition (therefore protecting `/etc` and the `/var` subvolume) and an independent LUKS2 `/home` volume; immutable software is protected separately with Secure Boot/UKI and dm-verity. Production root/home encryption remains blocked until an unattended device-specific unlock method, recovery process and provisioning lifecycle are designed and tested. See [`ENCRYPTION.md`](ENCRYPTION.md).

```text
Secure Boot / signed UKI
        |
        v
verified immutable OS image
        |
        v
systemd service isolation
        |
        v
capability / device / filesystem / network restrictions
        |
        v
cgroup resource containment + watchdog + recovery
        |
        v
OVOS service process
        |
        v
in-process plugins / skills (trusted code boundary today)
```

Important: systemd hardening does **not** isolate Python plugins loaded into the same process. `ovos-core` and PHAL therefore remain process-level trust boundaries until an explicit plugin process-isolation architecture is introduced.

The ordinary-service baseline is intended to include `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `PrivateDevices=yes` for services without raw hardware access, kernel/clock/hostname protection, `RestrictSUIDSGID=yes`, `LockPersonality=yes`, `RestrictRealtime=yes`, `UMask=0077`, `ProtectProc=invisible` and `SystemCallArchitectures=native`, with identity, device and network exposure defined per service. Approved audio/RT services receive only measured exceptions. The supplied systemd-hardening checklist and the staged treatment of MDWE, syscall filters, BPF network controls and AppArmor are detailed in [`TODO/SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md).

`MemoryDenyWriteExecute=yes` is intentionally **not** a universal first-stage setting because the current Python/native/media workload may depend on executable writable mappings. It belongs in a staged, per-service compatibility programme. Likewise, `SystemCallFilter=@system-service` is a documented test candidate rather than an unchecked global default; avoid broad `@mount`/`@privileged` allow-list additions. Syscall denials should be diagnosable in a controlled profile without requiring auditd in the production image.

---

## Performance model

The performance target is not “make everything real-time”. The intended scheduling model is:

```text
HARD / LOW-LATENCY
    audio ingress
    wake-word path
    selected native low-level threads

SOFT REAL-TIME / INTERACTIVE
    message dispatch
    STT startup
    intent handling
    TTS startup
    GUI interaction

THROUGHPUT
    LLM inference
    embeddings
    indexing
    large transforms

BACKGROUND
    downloads
    maintenance
    cache rebuilding
    housekeeping
```

The Raspberry Pi `rpi-7.3.y` RT candidate has been clean-built and booted in QEMU; the supplied runtime baseline reports `7.3.0-rc7-ovos-rt` / `#1 SMP PREEMPT_RT`. The uploaded merged Buildroot `.config` and RT runtime baseline do not currently provide a fully reconciled source-to-artifact provenance chain, so the exact effective config and image/UKI hashes still need to be matched. QEMU cgroup v2 and PSI files were observed, but this is not an RT latency benchmark or physical-RPi4 acceptance. System-wide PipeWire/WirePlumber service and machine-profile smoke tests also pass in QEMU; real capture/playback, Pulse protocol handshake, hardware driver behaviour, resource policy and RT performance acceptance remain open. The audio-service architecture and current QEMU evidence are summarized in `ARCHITECTURE.md`; remaining acceptance work is tracked in `ROADMAP.md` and `PERFORMANCE.md`. The exact Raspberry Pi source commit must be recorded for each build.

The dominant userspace optimisation strategy is:

```text
Cortex-A72-specific build
+ O2 baseline
+ selective ThinLTO
+ selective PGO/BOLT
+ minimal userspace
+ efficient I/O
+ measured allocator choice
+ service isolation
```

Memory-pressure policy follows the evidence-first approach. Zswap is enabled in the current kernel with LZ4 and a 20% pool cap; the shrinker is currently disabled. A QEMU pressure test confirmed some zswap pages were stored, but the test did not demonstrate a reduction in block-device writes. Further measurements must be bounded and must not cause an uncontrolled OOM. The per-boot encrypted backing-swap prototype has passed QEMU activation, reboot, stop and restart checks; production acceptance still requires failure-path and target testing. See [`ENCRYPTION.md`](ENCRYPTION.md) and [`PERFORMANCE.md`](PERFORMANCE.md).

---

## Hardware abstraction

Applications must consume stable capabilities, not `/dev/snd/card0` `/dev/video0`, GPIO numbers or ALSA enumeration order.

The target flow is:

```text
physical device
    -> Linux device
    -> hardware profile
    -> platform role
    -> OVOS capability
```

Example logical roles include:

```text
ovos.audio.input.primary
ovos.audio.input.wakeword
ovos.audio.output.primary
ovos.audio.output.notification
ovos.bluetooth.audio
ovos.camera.primary
ovos.display.primary
```

Hardware profile selection should be based on durable evidence such as board identity, device-tree compatible strings, PCI/USB IDs and explicit deployment profile identifiers — never merely on device enumeration order.

---

## Repository documentation

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — target architecture and interface contracts.
- [`SECURITY.md`](SECURITY.md) — security architecture, threat model, service profiles and release gates.
- [`TODO/SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md) — hardening contract and acceptance tests for Portable Services, sysext and confext.
- [`PERFORMANCE.md`](PERFORMANCE.md) — performance model, compiler/runtime strategy, RT resource management and benchmarks.
- [`ROADMAP.md`](ROADMAP.md) — implementation roadmap, evidence snapshot and decision register.
- [`ENCRYPTION.md`](ENCRYPTION.md) — data-at-rest encryption, provisioning, recovery and mkosi/repart integration issue.
- [`TODO/IMAGE-UPDATE-CHAIN.md`](TODO/IMAGE-UPDATE-CHAIN.md) — GPT partition lifecycle, ESP/XBOOTLDR/OVOS-SEED roles, sysupdate transfer design, first boot, boot health and rollback.

The supplemental `OVOS-*` research documents were reviewed as source material. Their durable conclusions and open questions are consolidated here; older source documents retain their original dates and are not treated as live status reports. Keep them as historical evidence outside the canonical repository issue set unless a separate research archive is deliberately added.

---

## Known architectural blockers

### `/var` + `machine-id`

The remaining identity work concerns first-boot `/etc/machine-id` creation and persistence on writable root, clone behaviour, initrd-to-host identity handling and idempotence of the repart/first-boot flow. `/var` is a Btrfs subvolume of root, not a separate machine-ID-derived GPT DDI. Do not weaken unrelated systemd identity or integrity checks to work around the remaining tests.

### Image/update chain

A concrete proposal now exists for the Host `usr` + Verity + UKI release cohort, seed-image placement, local-source verification, and boot-count rollback. It is not yet proven in a generated image. In the selected layout, the ESP remains dedicated to Pi firmware/EDK2/systemd-boot and XBOOTLDR carries versioned UKIs under `/EFI/Linux`. A separate `OVOS-SEED` partition is created in the factory image, but its bootstrap artifact payloads are not bundled there; the approved acquisition/population path and its signature/digest, retry and recovery behaviour remain open. Once populated and validated, the seed is mounted read-only and contains only public bootstrap artifacts. Installed Runtime/service/extension images are intended for `/var/lib`; the target root LUKS2 boundary would cover `/etc` and the `/var` subvolume, but production root encryption remains blocked until unattended unlock/recovery is solved. See [`TODO/IMAGE-UPDATE-CHAIN.md`](TODO/IMAGE-UPDATE-CHAIN.md).

### Boot chain

A prototype image has reached a system login on physical RPi4 hardware and in QEMU. The complete reproducible boot-artifact contract and production trust-chain acceptance remain open:

```text
Pi firmware -> EDK2 -> systemd-boot -> UKI -> Linux -> systemd
```

### Runtime / ABI

Layer 2 is the intended shared Runtime for Layer 3 Portable Service extension images. The current Host base image contains no Python. The Runtime must be built as a separate Buildroot product with its own defconfig and output root (for example, `<repo>/output-runtime/` alongside the existing Host output root), then exported and validated independently. No final Runtime artifact or package/filesystem/ABI manifests exist yet. Systemd attachment/metadata behaviour, final artifact representation, compatibility checks and independent update/rollback still require implementation and testing.

### Trust, encryption and supply chain

Secure Boot and Verity are architectural requirements, but the end-to-end trust chain, signing-key lifecycle, anti-rollback policy, provenance/attestation and release-key recovery process still need acceptance tests. Data-at-rest encryption is an accepted policy direction, not an implemented production feature. The target is LUKS2 root plus `/var` subvolume and independent LUKS2 `/home`; both remain blocked until a fully unattended per-device unlock and recovery design is proven compatible with the custom EDK2/UEFI/UKI boot path. See [`SECURITY.md`](SECURITY.md) and [`ENCRYPTION.md`](ENCRYPTION.md).

### systemd service and extension hardening

Portable Service sandboxing must be validated per service; the `trusted` profile is not a production default. `sysext` merges trusted code into the host namespace and `confext` changes effective host configuration, so neither is a process-isolation boundary. Production activation must reject unapproved/integrity-failing images, validate provenance and compatibility, and fail CI on unexpected file overlaps. See [`TODO/SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md); implementation remains part of the M6/security acceptance work.

---

## Research-source status and historical material

The September 2026 v3.3 GAP/research baselines and associated userspace, hardware-abstraction, package-minimisation, security-profile and PREEMPT_RT plans were reviewed as historical supporting research on 2026-10-20. Their durable contracts are merged into `ARCHITECTURE.md`, `ROADMAP.md`, `SECURITY.md` and `PERFORMANCE.md`; snapshots that describe earlier gaps must not override the newer status table. In particular, earlier ideas that left Runtime representation open or called confext “Layer 4” are superseded by the decisions recorded in the current architecture and the Layer 2–4 research note.

## Project status terminology

Use the following vocabulary consistently in issues, commits and architecture decisions:

| Status | Meaning |
|---|---|
| DONE | Present and consistent with the target architecture |
| PARTIAL | Implemented, but incomplete or unproven |
| GAP | Required but not implemented |
| BLOCKER | Prevents the next architecture milestone |
| RESEARCH | Requires an experiment before a decision |
| DEFERRED | Intentionally postponed |
| CONFLICT | Current implementation contradicts an established decision |

---



## External implementation reference — AstrOS

The AstrOS comparative review is tracked in [TODO/ASTROS-COMPARATIVE-RESEARCH.md](TODO/ASTROS-COMPARATIVE-RESEARCH.md). It records implementation references for systemd TPM2 signed PCR policies, initrd-only policy references, Verity signatures, image policy, sysupdate transfers/features and CI release validation. No AstrOS configuration is adopted verbatim. Buildroot remains the target package authority, and all systemd behavior must be verified against the pinned OVOS build. The TODO is approved for investigation; acceptance gates remain open until evidence is recorded.
