# OpenVoiceOS Immutable OS Security Architecture

**Document type:** Security architecture and implementation policy  
**Status:** PARTIAL — security policy defined; implementation validation and release gates remain open  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Build:** Buildroot + br2-external → mkosi/systemd-repart  
**Runtime:** systemd, signed UKI, immutable EROFS `/usr`, sandboxed services  
**Scope:** Host OS, Layer 2 Runtime, Layer 3 Portable Services, Layer 4 skill/plugin artefacts and persistent device data  
**Reviewed:** 2026-10-30  
**Related documents:** [README.md](README.md), [DEVELOPMENT.md](DEVELOPMENT.md), [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), [ENCRYPTION.md](ENCRYPTION.md), [PERFORMANCE.md](PERFORMANCE.md), [COMPRESSION.md](COMPRESSION.md), [TODO/README.md](TODO/README.md), [TODO/SYSTEMD-SERVICE-HARDENING.md](TODO/SYSTEMD-SERVICE-HARDENING.md), [TODO/IMAGE-UPDATE-CHAIN.md](TODO/IMAGE-UPDATE-CHAIN.md), [TODO/OVOS-SEED-ENGINEERING.md](TODO/OVOS-SEED-ENGINEERING.md), [TODO/LAYER2-4-IMPLEMENTATION-RESEARCH.md](TODO/LAYER2-4-IMPLEMENTATION-RESEARCH.md)

---

## 1. Security objective

The security objective is not a single “hardening score”. It is a layered system in which the compromise of an ordinary OVOS process does not automatically become compromise of the whole appliance.

The intended invariant is:

> **A compromised OVOS service should have only the filesystem, devices, capabilities, network paths and resources explicitly required for its role.**

The security architecture has distinct boundaries:

```text
Secure Boot / signed boot artifacts
              |
              v
Immutable Host /usr integrity (dm-verity)
              |
              v
Runtime and extension artifact trust
              |
              v
systemd service boundary
              |
              v
Process / resource boundary
              |
              v
Plugin / skill trust boundary
```

These boundaries provide different guarantees. A signed UKI does not automatically authenticate separately stored Runtime or service images. A systemd service boundary does not isolate plugins loaded into that service process. Encryption at rest does not protect data after a volume has been unlocked.

The plugin/skill boundary remains a known limitation: skills and several plugin classes execute in-process.

## 2. Threat model

The security design should explicitly consider:

### External threats

- malicious or malformed network input;
- exposed management interfaces;
- compromised remote HiveMind or integration endpoints;
- malicious removable or substituted storage;
- malicious update artifacts;
- downgrade / rollback to vulnerable versions;
- compromised build or signing infrastructure.

### Local threats

- compromised OVOS service;
- malicious or buggy plugin or skill;
- compromised hardware-facing plugin;
- runaway process consuming memory, CPU or I/O;
- unexpected writable path or temporary-file abuse;
- misuse of device nodes;
- abuse of D-Bus or the local OVOS messagebus;
- physical loss or theft of persistent storage.

### Supply-chain threats

- unpinned dependencies;
- modified source archive;
- malicious Cargo dependency;
- unreproducible binary output;
- compromised release key;
- release without SBOM/provenance;
- Runtime/service extension with mismatched or falsely declared ABI;
- unexpected file overlap or dependency substitution between Layer 2 and Layer 3.

## 3. Trust chain and artifact integrity

The intended trust chain is:

```text
source revision / dependency lock
              |
              v
reproducible, controlled build inputs
              |
              v
Buildroot artifacts + SBOM + provenance
              |
              v
mkosi image assembly
              |
              v
EROFS payload + dm-verity metadata
              |
              v
signed UKI / authenticated boot artifacts
              |
              v
Secure Boot
              |
              v
systemd + immutable Host /usr
              |
              v
verified Runtime and service artifacts
              |
              v
sandboxed services
```

Secure Boot and dm-verity are complementary:

- Secure Boot establishes trust in boot artifacts.
- dm-verity establishes integrity of the immutable filesystem payload.
- systemd sandboxing constrains process behaviour.
- cgroups constrain resource exhaustion.

TPM2 measured boot is an additional measurement/attestation layer. It should be introduced after the basic signed boot chain is proven, not used as a substitute for it.

Layer 2 Runtime and Layer 3 service extensions are independently versioned artifacts and need their own integrity, provenance and compatibility checks. The Host UKI signature does not, by itself, prove the integrity of a separately stored Runtime or service extension. Verify each artifact's digest/signature and metadata before activation, and validate the declared ABI contract. Portable Service `extension-release` matching is a compatibility guard, not a complete native ABI validator.

For Host A/B updates, the signed UKI and matching `/usr` EROFS payload, Verity data/signature and partition identity form one release cohort. The booted UKI must select the matching `/usr` slot through its verified `usrhash=` and the expected GPT partition identity. The updater must reject a mismatched cohort before reboot. A/B rollback is not anti-rollback: a separate version-floor and recovery policy is required.

## 4. Immutable filesystem and storage security

The target filesystem model is:

```text
/usr   immutable EROFS, protected by dm-verity
/etc   controlled configuration, persistent with root
/var   persistent Btrfs subvolume inside the root Btrfs filesystem
/home  separate persistent Btrfs filesystem
/run   volatile state
```

The factory image includes the initial Host `usr-A` and matching `usr-verity-A`, the 512 MiB ESP, XBOOTLDR and the `OVOS-SEED` destination partition. The initial signed UKI is placed on XBOOTLDR. The ESP is retained for the firmware/EFI boot chain; it is not a temporary UKI staging area.

First-boot setup creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, the separate `/home` filesystem and other configured GPT state partitions. It creates `/var` as a Btrfs subvolume inside the persistent root filesystem; `/var` is not a separate GPT partition.

The `/usr` payload is immutable. Writable state must be explicit and owned by the appropriate service identity. Prefer `StateDirectory=`, `CacheDirectory=` and `RuntimeDirectory=` over broad `ReadWritePaths=` declarations because they make writable state explicit and reviewable.

### 4.1 Ordinary service hardening baseline

The following is a starting baseline for ordinary services, not a universal drop-in:

```ini
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=strict
ProtectKernelLogs=yes
ProtectClock=yes
ProtectHostname=yes
RestrictSUIDSGID=yes
LockPersonality=yes
RestrictRealtime=yes
UMask=0077
SystemCallArchitectures=native
ProtectProc=invisible
```

`RestrictRealtime=yes` is expected for ordinary daemons. Approved audio/listener/native real-time services need a narrowly documented exception validated against the PREEMPT_RT plan. `UMask=0077` protects newly created files by default; services that need shared socket/file permissions must declare them explicitly. Each service must be tested against actual runtime behaviour and the pinned systemd version.

`StateDirectory=`, `CacheDirectory=` and `RuntimeDirectory=` should be preferred over broad `ReadWritePaths=` declarations. The detailed per-service checklist, implementation contract and acceptance tests are maintained in [TODO/SYSTEMD-SERVICE-HARDENING.md](TODO/SYSTEMD-SERVICE-HARDENING.md). Do not treat a hardening score as an absolute security guarantee.

## 5. Service identity and privilege

Normal OVOS services should use dedicated non-root identities.

```ini
User=ovos-<service>
Group=ovos-<service>
CapabilityBoundingSet=
AmbientCapabilities=
NoNewPrivileges=yes
```

Capabilities such as `CAP_NET_ADMIN`, `CAP_SYS_NICE`, `CAP_SYS_BOOT`, `CAP_SYS_RAWIO` and `CAP_SYS_ADMIN` must not be granted casually. A service requiring one operation should receive the smallest mechanism that implements that operation.

A root service is an explicit architecture exception and must have a written reason, limited protocol and dedicated tests.

## 6. Device access

The preferred model is:

```text
hardware profile
      |
      v
platform binding
      |
      v
systemd DevicePolicy / DeviceAllow
      |
      v
service
```

For services that do not need raw devices:

```ini
PrivateDevices=yes
DevicePolicy=closed
```

For hardware-facing services, explicitly allow only the required device nodes. The exact device list is hardware-profile-dependent and should be generated or validated from the same profile data that defines stable logical roles.

## 7. Network exposure

Network access must be explicit per service. The OVOS messagebus should remain strictly local by default and must not become an accidental remotely reachable administrative interface. Typical services should begin with the narrowest `RestrictAddressFamilies=` set that fits the workload.

- **Messagebus:** Unix/local IPC only by default; no device access; no root; no unrestricted listener socket.
- **Core:** may require outbound network access for trusted integrations and selected skills; treat this as a documented service capability.
- **GUI / management:** remote access is an explicit management-plane decision and must not expose administrative operations merely because the GUI transport is network-capable.
- **PHAL admin / broker:** the privileged plane should be Unix-local and protocol-limited. A broad network listener is not an acceptable shortcut.

Network ownership is also a system architecture boundary: NetworkManager owns physical interfaces/Wi-Fi; systemd-networkd owns only explicitly assigned OVOS-created internal virtual links/bridges. Never co-manage one link with both. The current internal-network direction uses a controlled range within `172.16.0.0/12`; physical-site addressing may use `192.168.0.0/16`, but collision handling and exact subnet selection remain implementation work.

## 8. D-Bus and OVOS messagebus are different boundaries

```text
D-Bus
  -> Linux / system IPC

OVOS messagebus
  -> OVOS application IPC
```

The two buses must not be treated as interchangeable trust boundaries.

> **Unauthenticated or compromised OVOS application traffic must not gain broad privileged D-Bus or root access.**

Any bridge from the OVOS messagebus into privileged system operations must implement a narrow, authenticated/authorised broker protocol. The exact D-Bus implementation choice remains an explicit architecture decision after compatibility and performance measurement. D-Bus itself must not be disabled as a shortcut to reduce the attack surface.

## 9. PHAL security model

The current architecture contains a transitional privileged PHAL administration process. The target architecture is a minimal privileged broker.

```text
OVOS messagebus
       |
       v
unprivileged PHAL client
       |
  narrow broker protocol
       |
       v
minimal privileged broker
       |
 explicit operations only
       |
       v
hardware / privileged kernel interface
```

The broker should expose only named operations, validate every argument, use no general shell command interface, have no arbitrary path-write primitive, avoid broad network access, be independently sandboxed as far as its privileged operation permits, and log privileged operations.

A root-capable PHAL administration process remains a high-value escalation boundary until this migration is complete.

## 10. In-process plugin and skill trust

`ovos-core` loads skills/plugins into the same Python process. PHAL similarly loads plugin implementations into its service process.

```text
systemd service boundary
       !=
plugin / skill boundary
```

A malicious or compromised plugin loaded in-process inherits the parent process' privileges, filesystem view, device access, network access and resource limits. In-process plugins must therefore be classified as **trusted code**.

A future process-isolation architecture can introduce a separate worker process with restricted IPC. This is a separate roadmap item and must not be implied by normal systemd hardening.

Independently signed/versioned skill artefacts are not isolated merely because they are separate files. Isolation exists only when execution occurs in a separately controlled process/service with a constrained unit, identity, filesystem view, IPC/network/device policy and cgroup limits.

Do not enable `ovos-core` runtime `pip`/`uv` installation in production. The service must not rewrite an active or immutable Python runtime from a skill-install bus event. Build and sign the skill/package artefact outside the appliance; publish its SBOM, source/constraints revision, Python/Runtime ABI requirements, digest, capabilities and state-migration metadata; install and activate it through the reviewed update/component path. Development images may retain a clearly separate opt-in workflow.

## 11. Syscall filtering

System call filtering should be staged. Start from architecture-appropriate restrictions such as:

```ini
SystemCallArchitectures=native
```

Introduce `SystemCallFilter=` per service using actual workload traces. The systemd 262 `@system-service` allow-list is a candidate starting point, optionally with `SystemCallErrorNumber=EPERM`; neither is enabled globally until OVOS runtime, media, network, recovery and shutdown paths pass. Do not add `@mount` or `@privileged` to an allow-list without a specific reviewed requirement.

Tracing must include startup, steady state, normal request handling, audio start/stop, reconnects, network loss/recovery, hardware recovery, shutdown and error paths. A filter derived only from an idle run is not a security profile.

The goal is not “fewest syscalls”; it is **no syscall capability the service does not need to function correctly**.

## 12. Memory-Deny-Write-Execute

`MemoryDenyWriteExecute=yes` is valuable but can break Python/native workloads, JIT-like behaviour and some multimedia/ML libraries.

The project policy is staged:

```text
Stage 1: disabled globally
Stage 2: test per service
Stage 3: enable where compatibility is proven
```

Do not enable it globally until the actual Runtime, native libraries and media paths have passed compatibility tests.

## 13. Resource exhaustion protection

Resource containment is security as well as performance. Use cgroup v2 controls to prevent one workload from consuming the entire appliance.

### Critical voice path

Use measured protection such as `memory.min` for genuinely critical buffers, `memory.low` for important but reclaimable services, appropriate CPU weighting/uclamp, and bounded RT budgets where justified.

### AI / background path

Use `memory.high` as a pressure brake, `memory.max` where hard containment is required, CPU/I/O weighting, and controlled swap/zswap behaviour.

Do not globally disable swap merely because voice latency matters. The policy should protect the critical path while containing background workloads.

The target compression direction is zswap in front of a backing swap device, with no default zram tier. Zswap can reduce write traffic but is not encryption: any page evicted from its pool may be written to disk. Production disk-backed swap must therefore be encrypted/ephemeral or covered by a documented exception. Do not disable zswap writeback for an entire service by default; `memory.zswap.writeback=0` can cause reclaim inefficiency with rejected/incompressible pages and requires a separately tested service-level policy.

The current QEMU swap prototype uses a raw `OVOS-SWAP-RAW` partition with a per-boot randomized dm-crypt mapping. Activation, reboot, stop and restart have been exercised in QEMU. This is prototype evidence only: production failure paths, physical-target behaviour and the complete teardown/recovery lifecycle remain open. Keep a recovery reserve for systemd, logging and recovery processes so severe memory pressure still permits the system to recover.

Detailed zswap and swap evidence is maintained in [PERFORMANCE.md](PERFORMANCE.md).

## 14. Watchdogs and automatic recovery

Critical services should use explicit `Restart=` policy, `StartLimit*` controls to prevent restart storms, `WatchdogSec=` where the service has a meaningful watchdog implementation, cgroup accounting and clear health checks.

Recovery must be measured, not assumed. The kernel/resource-management plan calls for deliberately hostile fault-injection tests and long-duration soak tests to validate that the appliance degrades gracefully.

## 15. Service security profiles

The following is the intended service-level direction, not a claim that every profile is already implemented and accepted.

| Service | Security class | Root | Device policy | Network |
|---|---|---:|---|---|
| `ovos-messagebus.service` | strict | No | None | local-only by default |
| `ovos-core.service` | strict application control plane | No | Prefer none | explicit outbound as needed |
| `ovos-dinkum-listener.service` | hardware | No | audio-specific | explicit |
| `ovos-audio.service` | hardware/audio | No | preferably via PipeWire | explicit |
| `ovos-gui.service` | network-facing application | No | None | local by default |
| `ovos-PHAL.service` | hardware/plugin | No | profile-driven | explicit |
| `ovos-phal-admin.service` | transitional privileged | Transitional | narrow | Unix-local only |
| privileged broker (target) | privileged broker | Minimal | operation-specific | ideally Unix-local |
| `ovos-control-panel.service` | management plane | No | None | local/admin plane |
| `ovos-media.service` | future | No | profile-driven | explicit |

The security class is not a score. It describes which restrictions need the greatest tailoring.

### 15.1 Portable Service profiles

Portable Services receive a systemd profile when attached, but the profile is not a full container boundary. Do not use the `trusted` profile in production without a documented, reviewed exception. Start from `default` or `strict`, then apply and validate the unit-specific policy described in [TODO/SYSTEMD-SERVICE-HARDENING.md](TODO/SYSTEMD-SERVICE-HARDENING.md). Do not select a profile solely to maximize `systemd-analyze security`'s score.

### 15.2 sysext/confext are privileged host artifacts

A sysext merges files into the host `/usr` and `/opt`; it does not isolate the code it supplies. A confext alters the effective `/etc` configuration and can change security-critical policy. Treat both as trusted, privileged release artifacts.

Production activation must validate integrity/signature policy, compatibility, provenance, approved paths and rollback behaviour. The default `systemd-sysext` image policy allows unprotected image classes; the project must define and test an explicit production policy rather than assume defaults require signed Verity images. In image-policy strings, `+` joins accepted alternatives; only allow `signed` for partitions that must require dm-verity plus a PKCS#7 signature of the root hash. Fix a canonical partition layout per artifact type and validate the resolved policy with `systemd-analyze image-policy` against the pinned systemd build. Configure `RootImagePolicy=` / `ExtensionImagePolicy=` for service images where applicable.

Extension-store directories and activation/staging paths must be root-owned and unwritable by application services. CI must reject unexpected Host/Runtime/extension file overlaps and require a reviewed exception for intentional replacement or removal of host files.

### 15.3 Per-service enforcement

Every service must have a manifest covering identity, capabilities, filesystem state, devices, network/IPC, syscall and MDWE policy, resource limits and recovery. `systemd-analyze verify` validates unit configuration; `systemd-analyze security --offline` is a diagnostic comparison, not a security proof or a single-score gate. CI must additionally check forbidden profiles and privilege deltas, inspect effective runtime properties, and test that restrictions actually deny prohibited operations.

For audio/listener services, review `RestrictRealtime=`, `LimitRTPRIO=`, `LimitRTTIME=`, `CAP_SYS_NICE`, device exposure and PipeWire/ALSA access together with the PREEMPT_RT work. Never apply a global restrictive directive without validating its effect on audio, device recovery and scheduling.

### 15.4 System-wide PipeWire/WirePlumber boundary

The system-wide audio stack is enabled only for a machine profile that supports audio. A dedicated non-root `pipewire` identity owns the daemon process; `/run/pipewire` and its native/Pulse endpoints are intended for local, permissioned access, with the `audio` group as the access boundary. Do not expose the endpoints over TCP or make the sockets world-writable. Per-user PipeWire, PipeWire-Pulse and WirePlumber units are runtime-masked so a user login cannot start a competing graph.

The ordinary-daemon hardening profile must not be applied blindly to PipeWire: the service needs access to its shared runtime/socket paths and audio devices, and its processing threads need narrowly scoped RT scheduling permissions. QEMU smoke tests observed PipeWire `data-loop.0` at `SCHED_FIFO` priority 88 and the main process at nice `-11`. This confirms only a runtime observation, not a measured latency guarantee or final security acceptance. Verify effective unit properties, socket owner/group/mode, real non-root client permissions, `/dev/snd` access and failure recovery before accepting the service boundary. Keep Bluetooth and additional D-Bus permissions disabled until a specific feature is designed and tested.

Implementation details and acceptance criteria are maintained in [TODO/SYSTEMD-SERVICE-HARDENING.md](TODO/SYSTEMD-SERVICE-HARDENING.md) and [PERFORMANCE.md](PERFORMANCE.md).

## 16. Security and hardware-profile integration

The hardware abstraction plan should not stop at selecting logical devices. The same profile should help drive security policy.

```text
profile:
    ovos.audio.input.primary
        |
        +--> PipeWire node / role
        +--> service dependency
        +--> required kernel/firmware support
        +--> allowed device nodes if raw ALSA is required
```

This removes duplicated device knowledge from udev rules, service files and application configuration. The profile schema itself must be versioned and validated.

## 17. Supply-chain security

The build must be treated as a supply chain, not just a compiler invocation.

Minimum controls:

- pin exact source revisions;
- pin Cargo dependencies using lockfiles;
- build offline from controlled dependency material;
- retain source hashes;
- generate an SBOM;
- record compiler/build environment versions;
- produce release provenance/attestation where supported;
- verify firmware provenance;
- record image manifest and hashes for the Host, Layer 2 Runtime and each Layer 3 service extension;
- generate package, filesystem and ABI manifests for the Runtime and declare compatible Runtime ABI versions for services;
- validate ELF interpreter, glibc symbol requirements, Python SOABI and selected native-library dependencies during image composition;
- fail the build on unapproved file overlap or conflicting content between Runtime and service layers;
- sign release artefacts, including each Layer 2 Runtime, Layer 3 Portable Service, applicable sysext/confext and separately distributable Layer 4 skill/plugin artefact;
- pin the `ovos-releases` constraints ref to a commit for reproducible builds; record the resolved package set and build target ABI;
- compile Python bytecode at build time where useful and prevent runtime writes to immutable code paths;
- benchmark allocator/runtime tuning inherited from former Docker images rather than assuming it is optimal on Cortex-A72.

The research set identifies SBOM, hashes and signing but does not yet fully define signing-key custody, key rotation, key revocation/recovery, emergency release-key process, anti-rollback enforcement, separation of build and signing privileges, provenance-attestation storage and release-channel policy. These must be made explicit before production distribution.

## 18. Update security and OVOS-SEED

An update is not trusted merely because it was downloaded from the expected location.

```text
artifact discovered
      |
verify identity / version / compatibility
      |
verify Runtime ABI / extension metadata
      |
verify signed release manifest / digest
      |
verify Verity/image metadata and compatibility where applicable
      |
install inactive slot/layer
      |
boot / attach
      |
health check
      |
commit OR rollback
```

For `systemd-sysupdate`, `Verify=` authenticates the detached GPG signature of the `SHA256SUMS` manifest for `url-file`/`url-tar` sources; it has no effect for local source directories. Any future local seed source therefore requires a separate signature/digest check before sysupdate installs its payload. A local source must not be trusted solely because it is present on a storage partition.

### 18.1 Host A/B update cohort

The Host update cohort must bind the signed UKI to the exact `/usr` EROFS payload and its Verity data/signature through the UKI's verified `usrhash=` and the target GPT partition UUIDs. Keep the currently booted release protected while sysupdate writes the inactive slot. A separate UKI on XBOOTLDR is a trial only until local Host/OVOS health checks pass; boot-success blessing must be gated. A failed health check must cause a controlled reboot/watchdog path so systemd-boot can fall back.

A signed UKI does not authenticate other files on ESP/XBOOTLDR/seed storage. The `OVOS-SEED` payload therefore needs a separate signed release manifest and per-file digest verification before a local-source update mechanism consumes it. The seed mount is intended to be read-only once populated and validated; it must not contain device secrets or user data.

### 18.2 OVOS-SEED: accepted destination, unresolved population path

The following decisions are fixed:

- `OVOS-SEED` is a destination GPT partition created in the factory image.
- The factory image does **not** include the bootstrap payload.
- The seed payload must not be moved into immutable `/usr`, `/usr/share/factory`, ESP or XBOOTLDR.
- Authenticated network acquisition and verified recovery media are candidates for obtaining/populating the payload; neither is an accepted implementation yet.
- Do not assume `CopyFiles=` can repopulate an already-existing `OVOS-SEED` partition.
- Do not reintroduce temporary ESP staging or a factory assembly-only payload source as an implicit fallback.

The unresolved engineering gate is to select and implement a secure, recoverable source and population mechanism for the already-created destination partition. It must include manifest/signature verification, per-file digest validation, retry semantics, failure handling and recovery. The current design and acceptance gates are maintained in [TODO/OVOS-SEED-ENGINEERING.md](TODO/OVOS-SEED-ENGINEERING.md) and [TODO/IMAGE-UPDATE-CHAIN.md](TODO/IMAGE-UPDATE-CHAIN.md).

Anti-rollback policy must be explicit before release. A/B fallback is not anti-rollback: define whether older signed versions are always acceptable, conditionally acceptable or blocked after a security floor is crossed.

## 19. Security observability

Security-relevant service events should remain visible through journald and structured service logs.

The platform should make it possible to answer which artifact version is running, which service started/restarted, which sandbox policy version is active, which privileged broker operation occurred, whether a service was OOM-killed, whether an update rolled back and which hardware profile is active.

Avoid logging secrets, credentials or raw user data merely because it is convenient.

## 20. CI security gate

The proposed security pipeline is:

```text
Buildroot build
      |
install target
      |
systemd-analyze verify
      |
systemd-analyze security --offline
      |
custom OVOS security policy
      |
boot test
      |
runtime security tests
      |
OVOS functional tests
      |
failure injection
      |
long-duration test
```

CI should fail when a change unexpectedly introduces a new root service, Linux capability, device access grant, listening socket or broad writable path; removes required sandboxing; removes the default restrictive `UMask=0077` without a reviewed file/socket mode exception; removes `RestrictRealtime=yes` from an ordinary daemon without an approved RT/audio manifest exception; exposes SUID/SGID; introduces new privileged subprocess behaviour; enables runtime package installation (`pip`, `uv`) in the production service path; or creates a new unreviewed plugin trust boundary.

Security policy should be source-controlled, diffable and versioned with the OS.

## 21. Service-specific security acceptance

Every production service should have an explicit manifest or machine-readable profile covering identity, capabilities, device access, filesystem write paths, network families/listeners, IPC permissions, syscall policy, resource limits, restart/watchdog policy and state directories.

A generic drop-in should never become the only source of truth.

## 22. Data-at-rest encryption

Confidentiality of stored audio, configuration, credentials, user data and persistent service state is an explicit security objective. The target policy is per-device LUKS2 encryption for persistent confidential data, while immutable software is protected by the authenticated boot chain and dm-verity.

| Storage / artifact | Target security policy |
|---|---|
| ESP, systemd-boot, UKI and required pre-boot environment | Readable before unlock; signed/authenticated where supported; no secrets or device credentials |
| Immutable Host `/usr` | EROFS + dm-verity; no default LUKS layer |
| Persistent root `/` (including `/etc` and `/var` subvolume) | One LUKS2 boundary with device-specific unlock material; target policy, not production implementation |
| Separate `/home` Btrfs filesystem | Independent LUKS2 boundary with device-specific unlock material; target policy, not production implementation |
| Runtime / Portable Service / extension images | Must reside inside the selected encrypted persistent-storage boundary; final storage-location choice and production encryption remain gated |
| Credentials / sensitive configuration | Never bake into generic image, factory defaults, initrd or repository; use encrypted persistent storage and/or systemd credential mechanisms |
| Swap / dumps / logs | zswap-first with encrypted/ephemeral backing swap as target direction; no plaintext persistent swap |

The root encryption boundary covers `/etc` and the `/var` Btrfs subvolume because both reside on the persistent root filesystem. `/var` is not an independent GPT partition or an independent LUKS volume in the accepted layout. `/home` is a separate filesystem and has its own encryption boundary.

This is accepted target policy, not a claim that production encrypted storage is implemented. Production root/home encryption remains blocked until unattended per-device unlock, provisioning and recovery have been designed and tested. Do not make manual password entry the normal appliance boot route.

Production images must not ship a shared data-volume key. A key/passphrase used by mkosi to construct a test image is not a production provisioning system; any build-time passphrase file must be excluded from source control/release artefacts and protected with restrictive permissions.

Raspberry Pi's [Secure Boot Provisioner](https://github.com/raspberrypi/rpi-sb-provisioner) documents Raspberry Pi 4-family support and a device-unique OTP secret, but its stock signed-boot/encrypted-root flow is not assumed compatible with OVOS's EDK2/UEFI/systemd-boot/UKI chain, separate immutable `/usr` and data volumes, or required `/var` unlock order. A TPM2 is not assumed to be built into the current RPi4 target.

[mkosi PR #4484](https://github.com/systemd/mkosi/pull/4484) is relevant when custom `systemd-repart` definitions are needed for extension/Portable Service images. The PR does not itself add a general `Encrypt=` mkosi setting and does not solve key provisioning, runtime unlock or recovery. Per-image encryption is not the default: encrypt the selected content-storage boundary first, and only add image-level encryption when a separate confidentiality requirement justifies the extra key and lifecycle complexity. Verify exact mkosi/repart/systemd version compatibility and Verity sizing.

The detailed alternatives, accepted policy, provisioning questions and M13 acceptance tests are maintained in [ENCRYPTION.md](ENCRYPTION.md).

## 23. Security release checklist

The following are release gates, not claims of current completion:

- [ ] Secure Boot chain validated on target hardware.
- [ ] UKI signature validated.
- [ ] Immutable `/usr` integrity validated.
- [ ] `/var` identity lifecycle validated.
- [ ] All production services have dedicated identities.
- [ ] Unexpected capabilities are absent.
- [ ] Device access is explicit and profile-driven.
- [ ] Messagebus is local-only unless explicitly required otherwise.
- [ ] No privileged service is broadly reachable from OVOS application traffic.
- [ ] Runtime `pip`/`uv` installation is disabled in production service paths.
- [ ] Syscall restrictions have been validated against real workloads, including selected `SystemCallErrorNumber=` behaviour.
- [ ] `UMask=0077` is effective and shared file/socket permissions have explicit exceptions.
- [ ] `RestrictRealtime=yes` is retained for ordinary daemons; RT/audio exceptions are individually justified and tested.
- [ ] MDWE is enabled only where compatibility has been proven.
- [ ] OOM/recovery behaviour has been tested under pressure.
- [ ] zswap pool/shrinker behaviour and swap I/O have been measured under representative memory stress.
- [ ] No plaintext backing swap is active in production; encrypted/ephemeral swap activation and teardown are tested.
- [ ] Failure-injection and long-duration tests pass.
- [ ] SBOM and source hashes exist for Host, Runtime and service-extension artefacts.
- [ ] Runtime package/filesystem/ABI manifests are validated and tied to build provenance.
- [ ] Each service extension's declared Runtime compatibility is validated independently of extension-release metadata.
- [ ] Runtime/service artefact hashes, signatures and compatibility are checked before activation.
- [ ] Root (including `/etc` and `/var`) and `/home` persistent data are encrypted with per-device keys and recovery is tested.
- [ ] Portable Service/Runtime content is stored on encrypted media; the selected storage boundary is recorded.
- [ ] No shared production data key or secret is present in generic release/factory/boot artefacts.
- [ ] Encrypted-volume unlock is validated across cold boot, update, rollback, recovery and factory reset.
- [ ] Build provenance is recorded.
- [ ] Signing-key lifecycle is documented.
- [ ] Anti-rollback policy is documented and tested.
- [ ] Security conformance is a CI release gate.
- [ ] No production Portable Service uses the `trusted` profile without an explicitly approved exception.
- [ ] Production sysext/confext image policy rejects unprotected images where image-policy applies.
- [ ] Extension-store directories are root-owned and unwritable by OVOS application identities.
- [ ] Host/Runtime/service file-overlap reports are clean or match reviewed allow-lists.
- [ ] Per-service hardening manifests, effective-unit checks and negative sandbox tests pass.

## 24. Host extension version retention

Do not retain all versioned Host sysext/confext candidate images inside the default discovery directories `/var/lib/extensions/` and `/var/lib/confexts/`, because the Host extension manager may consider all discovered images for the active overlay.

Store versioned candidates in root-owned private directories under the persistent `/var/lib/` tree, verify them, then expose only one selected active regular image per extension in the standard discovery directory. Under the target encryption policy, these stored candidates are covered by the encrypted root boundary once root encryption is implemented and accepted. Do not describe them as currently residing in an encrypted `/var`.

The activation operation must be atomic where possible, performed in a controlled maintenance window, and have a tested prior-version restore path. Validate hard-link/copy behaviour, file type handling, `refresh` semantics and collisions on the pinned systemd version before production.

The Host release publisher must issue signed metadata binding the release version, UKI digest/signature, embedded `usrhash=`, `/usr` image digest and Verity artefacts/UUIDs. A signed `SHA256SUMS` file provides download authenticity and content digests, but is not in itself a semantic assertion that the UKI selects the accompanying `/usr`. The updater must reject a mismatch before requesting reboot.

## 25. sysupdate component/version separation

The Host `/usr` + matching Verity payload + UKI remain one common-version `systemd-sysupdate` cohort. Runtime, messagebus, core and any independently versioned hardware addon use separate sysupdate components.

Any local seed source must be checked against a pinned signed bootstrap manifest before transfer; `Verify=yes` authenticates remote URL-source manifests only. Do not activate a partially staged set on failure. Keep Host sysext/confext candidate versions in root-owned private version stores; expose only a single selected active image per identity in the systemd discovery directories.

The seed source/population mechanism remains unresolved. This section does not authorise ESP/XBOOTLDR staging, factory assembly-only payloads or an implicit local source. See [TODO/OVOS-SEED-ENGINEERING.md](TODO/OVOS-SEED-ENGINEERING.md).

---

## External references

- [systemd Portable Services](https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md)
- [systemd.exec(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
- [systemd-sysext(8)](https://www.freedesktop.org/software/systemd/man/latest/systemd-sysext.html)
- [systemd.image-policy(7)](https://www.freedesktop.org/software/systemd/man/latest/systemd.image-policy.html)
- [Raspberry Pi Secure Boot Provisioner](https://github.com/raspberrypi/rpi-sb-provisioner)
- [mkosi PR #4484](https://github.com/systemd/mkosi/pull/4484)

---

## Change notes — 2026-10-30

- Updated document links to the new `README.md` / `DEVELOPMENT.md` split and current `TODO/` paths.
- Removed the obsolete reference to the former PipeWire system-service document; current PipeWire implementation and acceptance work is referenced through `TODO/SYSTEMD-SERVICE-HARDENING.md` and `PERFORMANCE.md`.
- Removed the rejected temporary ESP seed-staging and factory assembly-only fallback procedure. `OVOS-SEED` remains an existing destination partition whose secure payload acquisition/population path is open.
- Corrected the persistent-storage model: `/var` is a Btrfs subvolume inside persistent root; root LUKS2 covers `/etc` and `/var`; `/home` is a separate filesystem with its own target LUKS2 boundary.
- Clarified that encryption is accepted target policy, not a production implementation claim.
- Corrected extension-store wording so it does not describe `/var` as currently encrypted.
- Corrected the PipeWire QEMU observation typo and updated the document review date.


## AstrOS comparison — signing roles and image authenticity

The AstrOS review reinforces the need to keep Secure Boot, UKI, dm-verity, TPM PCR-policy, release-manifest and per-device storage-unlock key roles explicit. Do not assume these roles should share private keys. Define custody, access control, rotation, revocation, emergency recovery and audit requirements for each role. A signed Host UKI does not automatically authenticate independently stored Runtime or Portable Service images; each image consumer must enforce an explicit systemd image policy and reject unprotected or mismatched artifacts. General CI and pull-request jobs must not receive production signing keys. Detailed tasks and negative tests are tracked in [TODO/ASTROS-COMPARATIVE-RESEARCH.md](TODO/ASTROS-COMPARATIVE-RESEARCH.md).
