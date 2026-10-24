# OpenVoiceOS Immutable OS Security Architecture

**Document type:** GitHub issue body  
**Status:** PARTIAL — security policy defined; implementation validation and release gates remain open  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Build:** Buildroot + br2-external → mkosi/systemd-repart  
**Runtime:** systemd, signed UKI, immutable `/usr`, sandboxed services  
**Milestone:** M3 and M6–M13 security/trust work; cross-cutting Portable Service/extension hardening  
**Reviewed:** 2026-10-18  
**Related documents:** README.md, ARCHITECTURE.md, ROADMAP.md, SYSTEMD-SERVICE-HARDENING.md, ENCRYPTION.md, PERFORMANCE.md, PIPEWIRE-SYSTEM-SERVICES-OVOS-2026-10-18.md

---

## 1. Security objective

The security objective is not a single “hardening score”. It is a layered system in which the compromise of an ordinary OVOS process does not automatically become compromise of the whole appliance.

The intended invariant is:

> **A compromised OVOS service should have only the filesystem, devices, capabilities, network paths and resources explicitly required for its role.**

That implies four major boundaries:

```text
Secure boot / immutable image
          |
          v
OS integrity boundary
          |
          v
systemd service boundary
          |
          v
process / resource boundary
          |
          v
plugin / skill trust boundary
```

The fourth boundary is currently a limitation: skills and several plugin classes execute in-process.

---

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
- malicious/buggy plugin or skill;
- compromised hardware-facing plugin;
- runaway process consuming memory/CPU/I/O;
- unexpected writable path or temporary file abuse;
- misuse of device nodes;
- abuse of D-Bus or the local OVOS messagebus.

### Supply-chain threats

- unpinned dependencies;
- modified source archive;
- malicious Cargo dependency;
- unreproducible binary output;
- compromised release key;
- release without SBOM/provenance;
- Runtime/service extension with mismatched or falsely declared ABI;
- unexpected file overlap or dependency substitution between Layer 2 and Layer 3.

---

## 3. Trust chain

The intended chain is:

```text
source revision / dependency lock
            |
            v
reproducible build inputs
            |
            v
Buildroot artifacts + SBOM
            |
            v
mkosi image assembly
            |
            v
dm-verity protected image
            |
            v
signed UKI
            |
            v
Secure Boot
            |
            v
systemd + immutable /usr
            |
            v
sandboxed services
```

Secure Boot and Verity are complementary:

- Secure Boot establishes trust in boot artifacts.
- Verity establishes integrity of immutable filesystem content.
- systemd sandboxing contains process-level behaviour.
- cgroups contain resource exhaustion.

TPM2 measured boot is an additional measurement/attestation layer. It should be introduced after the basic signed boot chain is proven rather than used as a substitute for it.

Layer 2 Runtime and Layer 3 service extensions are independently versioned artifacts and need their own integrity, provenance and compatibility checks. The Host UKI's signature does not, by itself, prove the integrity of a separately stored Runtime or service extension. Verify each artifact's digest/signature and metadata before activation, and validate the declared ABI contract. Portable Service `extension-release` matching is a compatibility guard, not a complete native ABI validator.

---

## 4. Immutable filesystem security

Target filesystem policy:

```text
/usr   immutable
/etc   controlled configuration
/var   persistent state
/home  persistent user state
/run   volatile state
```

For normal OVOS services:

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

These are a starting baseline for ordinary services, not a universal drop-in. `RestrictRealtime=yes` is expected for ordinary daemons, but approved audio/listener/native RT services need a narrowly documented exception validated against the PREEMPT_RT plan. `UMask=0077` protects newly created files by default; services that need shared socket/file permissions must declare them explicitly. Each service must be tested against actual runtime behaviour and the pinned systemd version.

`StateDirectory=`, `CacheDirectory=` and `RuntimeDirectory=` should be preferred over broad `ReadWritePaths=` declarations because they make writable state explicit and reviewable.

The supplied *SystemD Service Hardening* checklist is incorporated into [`SYSTEMD-SERVICE-HARDENING.md`](SYSTEMD-SERVICE-HARDENING.md), including `UMask=0077`, clock protection, careful real-time exceptions, syscall-filter staging and advanced optional controls. Do not treat a hardening score as an absolute security guarantee.

---

## 5. Service identity and privilege

Normal OVOS services should use dedicated non-root identities.

Baseline:

```ini
User=ovos-<service>
Group=ovos-<service>
CapabilityBoundingSet=
AmbientCapabilities=
NoNewPrivileges=yes
```

Capabilities such as:

```text
CAP_NET_ADMIN
CAP_SYS_NICE
CAP_SYS_BOOT
CAP_SYS_RAWIO
CAP_SYS_ADMIN
```

must not be granted casually. A service requiring one operation should receive the smallest mechanism that implements that operation.

A root service should be treated as an explicit architecture exception and must have a written reason, limited protocol and dedicated tests.

---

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

For hardware-facing services, explicitly allow only the required device nodes.

The exact device list is hardware-profile-dependent and should be generated or validated from the same profile data that defines stable logical roles.

This avoids the common failure mode in which “audio service needs hardware” becomes “audio service gets broad device access”.

---

## 7. Network exposure

Network access must be explicit per service.

The OVOS messagebus should remain strictly local by default. It should not become an accidental remotely reachable administrative interface.

Typical services should begin with the narrowest `RestrictAddressFamilies=` set that fits the workload.

Examples:

### Messagebus

- Unix/local IPC only by default.
- No device access.
- No root.
- No unrestricted listener socket.

### Core

May require outbound network access for trusted integrations and selected skills, but this should be treated as a documented service capability rather than inherited host-level access.

### GUI / management

Remote access must be an explicit management-plane decision and should not expose administrative operations merely because the GUI transport is network-capable.

### PHAL admin / broker

The privileged plane should be Unix-local and protocol-limited. A broad network listener is not an acceptable shortcut.

---

## 8. D-Bus and OVOS messagebus are different boundaries

The architecture distinguishes:

```text
D-Bus
  -> Linux / system IPC

OVOS messagebus
  -> OVOS application IPC
```

The two buses must not be treated as interchangeable trust boundaries.

A particularly important rule is:

> **Unauthenticated or compromised OVOS application traffic must not gain broad privileged D-Bus or root access.**

Any bridge from the OVOS messagebus into privileged system operations must therefore implement a narrow, authenticated/authorised broker protocol.

The exact D-Bus implementation choice is currently under-specified in the research set and should be recorded as an explicit architecture decision after compatibility/performance measurement.

---

## 9. PHAL security model

The current architecture contains a transitional privileged PHAL administration process. The target architecture is a minimal privileged broker.

### Current risk

A root-capable PHAL administration process represents a high-value escalation boundary.

### Target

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

The broker should:

- expose only named operations;
- validate every argument;
- use no general shell command interface;
- have no arbitrary path write primitive;
- avoid broad network access;
- be independently sandboxed as far as its privileged operation permits;
- log privileged operations.

---

## 10. In-process plugin and skill trust

This is a critical architectural caveat.

`ovos-core` loads skills/plugins into the same Python process. PHAL similarly loads plugin implementations into its service process.

Therefore:

```text
systemd service boundary
       !=
plugin / skill boundary
```

A malicious or compromised plugin loaded in-process inherits the parent process' privileges, filesystem view, device access, network access and resource limits.

The current architecture should therefore explicitly classify in-process plugins as **trusted code**.

A future process-isolation architecture can introduce:

```text
skill/plugin
    |
    v
separate worker process
    |
    v
restricted IPC
    |
    v
core
```

This is a separate roadmap item and should not be implied by normal systemd hardening.

### 10.1 Migration evidence from the former Docker packaging

The `OpenVoiceOS/ovos-docker` `dev` branch was reviewed on 2026-10-20 as migration evidence, not as architectural authority. It builds a shared `ovos-skill-base` and individual skill images; each image installs one package, resolves exactly one registered skill ID during build, starts `ovos-skill-launcher`, and checks skill readiness. The official docs also retain an in-core `skills.list` installation path which trades dependency conflicts and weaker isolation for reduced resource use on slow hardware. Preserve this distinction in the replacement design.

For the immutable appliance, an individual skill artefact must not be advertised as isolated merely because it is independently signed/versioned. Isolation only exists if it executes in a separately controlled process/service with a constrained unit, identity, filesystem view, IPC/network/device policy and cgroup limits. In-process plugins are trusted with the entire parent service's effective permissions. If untrusted/community skills must be supported, prefer a separately sandboxed worker/Portable Service with narrow OVOS messagebus/API permissions; this is a design and compatibility gate, not an assumed feature of Layer 4.

Do not enable `ovos-core`'s runtime `pip`/`uv` installer in production. The service must not rewrite an active or immutable Python runtime from a skill-install bus event. Build and sign the skill/package artefact outside the appliance; publish its SBOM, source/constraints revision, Python/Runtime ABI requirements, digest, capabilities and state-migration metadata; install and activate it via the reviewed sysupdate/component path. Development images may retain a clearly separate opt-in workflow.


---

## 11. Syscall filtering

System call filtering should be staged.

Start from architecture-appropriate restrictions such as:

```text
SystemCallArchitectures=native
```

and introduce `SystemCallFilter=` per service using actual workload traces. The official systemd 262 `@system-service` allow-list is a candidate starting point, optionally with `SystemCallErrorNumber=EPERM`; neither is enabled globally until OVOS runtime, media, network, recovery and shutdown paths pass. Do not add `@mount` or `@privileged` to an allow-list without a specific reviewed requirement.

Tracing must include:

- startup;
- steady state;
- normal request handling;
- audio start/stop;
- reconnects;
- network loss/recovery;
- hardware recovery;
- shutdown;
- error paths.

A filter derived only from an idle run is not a security profile.

The goal is not “fewest syscalls”; it is:

> **no syscall capability the service does not need to function correctly.**

---

## 12. Memory-Deny-Write-Execute

`MemoryDenyWriteExecute=yes` is valuable but can break Python/native workloads, JIT-like behaviour and some multimedia/ML libraries.

The project security plan therefore defines:

```text
Stage 1: disabled globally
Stage 2: test per service
Stage 3: enable where compatibility is proven
```

This is one place where the source fragments and the broader security policy were inconsistent. The canonical policy in this repository is the staged policy above, not a global first-stage enablement.

---

## 13. Resource exhaustion protection

Resource containment is security as well as performance.

Use cgroup v2 controls to prevent one workload from consuming the entire appliance.

### Critical voice path

Use measured protection such as:

- `memory.min` for genuinely critical buffers;
- `memory.low` for important but reclaimable services;
- appropriate CPU weighting/uclamp;
- bounded RT budgets where justified.

### AI / background path

Use:

- `memory.high` as a pressure brake;
- `memory.max` where hard containment is required;
- CPU/IO weighting;
- controlled swap/zswap behaviour.

Do not globally disable swap merely because voice latency matters. The policy should protect the critical path while containing background workloads.

The target compression direction is zswap in front of a backing swap device, with no default zram tier. Zswap can reduce write traffic but is not encryption: any page evicted from its pool may be written to disk. Production disk-backed swap must therefore be encrypted/ephemeral or covered by a documented exception. Do not disable zswap writeback for an entire service by default; `memory.zswap.writeback=0` can cause reclaim inefficiency with rejected/incompressible pages and requires a separately tested service-level policy.

Keep a recovery reserve for systemd, logging and recovery processes so that severe memory pressure still permits the system to recover.

---

## 14. Watchdogs and automatic recovery

Critical services should use:

- explicit `Restart=` policy;
- `StartLimit*` controls to prevent restart storms;
- `WatchdogSec=` where the service has a meaningful watchdog implementation;
- cgroup accounting;
- clear health checks.

Recovery must be measured, not assumed.

The kernel/resource-management plan calls for deliberately hostile fault-injection tests and long-duration soak tests to validate that the appliance degrades gracefully.

---

## 15. Service security profiles

The core production services are:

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

### 15.1 Portable Service profiles are a baseline, not the complete policy

Portable Services receive a systemd profile when attached, but the profile is not a full container boundary. Do not use the `trusted` profile in production without a documented, reviewed exception. Start from `default` or `strict`, then apply and validate the unit-specific policy described in [`SYSTEMD-SERVICE-HARDENING.md`](SYSTEMD-SERVICE-HARDENING.md). Do not select a profile solely to maximize `systemd-analyze security`'s score.

### 15.2 sysext/confext are privileged host artifacts

A sysext merges files into the host `/usr` and `/opt`; it does not isolate the code it supplies. A confext alters the effective `/etc` configuration and can change security-critical policy. Treat both as trusted, privileged release artifacts. Production activation must validate integrity/signature policy, compatibility, provenance, approved paths and rollback behavior. The default `systemd-sysext` image policy allows unprotected image classes; the project must define and test an explicit production policy rather than assume defaults require signed Verity images. In image-policy strings, `+` joins accepted alternatives; only allow `signed` for partitions that must require dm-verity plus a PKCS#7 signature of the root hash. Fix a canonical partition layout per artifact type and validate the resolved policy with `systemd-analyze image-policy` against the pinned systemd build. Configure `RootImagePolicy=` / `ExtensionImagePolicy=` for service images where applicable.

Extension-store directories and activation/staging paths must be root-owned and unwritable by application services. CI must reject unexpected Host/Runtime/extension file overlaps and require a reviewed exception for intentional replacement or removal of host files.

### 15.3 Hardening must be enforced and tested per service

Every service must have a manifest covering identity, capabilities, filesystem state, devices, network/IPC, syscall and MDWE policy, resource limits and recovery. `systemd-analyze verify` validates unit configuration; `systemd-analyze security --offline` is a diagnostic comparison, not a security proof or a single-score gate. CI must additionally check forbidden profiles and privilege deltas, inspect effective runtime properties, and test that the restrictions actually deny prohibited operations.

For audio/listener services, review `RestrictRealtime=`, `LimitRTPRIO=`, `LimitRTTIME=`, `CAP_SYS_NICE`, device exposure and PipeWire/ALSA access together with the PREEMPT_RT work. Never apply a global restrictive directive without validating its effect on audio, device recovery and scheduling.

### 15.4 System-wide PipeWire/WirePlumber boundary

The system-wide audio stack is enabled only for a machine profile that supports audio. A dedicated non-root `pipewire` identity owns the daemon process; `/run/pipewire` and its native/Pulse endpoints are intended for local, permissioned access, with the `audio` group as the access boundary. Do not expose the endpoints over TCP or make the sockets world-writable. Per-user PipeWire, PipeWire-Pulse and WirePlumber units are runtime-masked so a user login cannot start a competing graph.

The ordinary-daemon hardening profile must not be applied blindly to PipeWire: the service needs access to its shared runtime/socket paths and audio devices, and its processing threads need the narrowly scoped RT scheduling permissions chosen by the audio design. The QEMU smoke test oserved PipeWire `data-loop.0` at `SCHED_FIFO` priority 88 and the main process at nice `-11`; this confirms only the current runtime observation, not a measured latency guarantee or a final security acceptance. Verify effective unit properties, socket owner/group/mode, real non-root client permissions, `/dev/snd` access and failure recovery before accepting the service boundary. Keep Bluetooth and additional D-Bus permissions disabled until a specific feature is designed and tested. See `PIPEWIRE-SYSTEM-SERVICES-OVOS-2026-10-18.md` for the implementation and open acceptance criteria.

---

## 16. Security and hardware-profile integration

The hardware abstraction plan should not stop at selecting logical devices. The same profile should help drive security policy.

Example:

```text
profile:
    ovos.audio.input.primary
        |
        +--> PipeWire node / role
        +--> service dependency
        +--> required kernel/firmware support
        +--> allowed device nodes if raw ALSA is required
```

This removes duplicated device knowledge from udev rules, service files and application configuration.

The profile schema itself must be versioned and validated.

---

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
- sign release artefacts, including each Layer 2 Runtime, Layer 3 Portable Service, applicable sysext/confext and separately distributable Layer 4 skill/plugin artefact.
- pin the `ovos-releases` constraints ref to a commit for reproducible builds; a channel constraints file may define compatible ranges rather than a complete lock, so record the resolved package set and build target ABI.
- compile Python bytecode at build time where useful and prevent runtime writes to immutable code paths; benchmark any allocator/runtime tuning inherited from the former Docker images rather than assuming it is optimal on Cortex-A72.

### Additional security work that is currently underexposed

The research set identifies SBOM, hashes and signing but does not yet fully define:

- signing-key custody;
- key rotation;
- key revocation/recovery;
- emergency release key process;
- anti-rollback / anti-downgrade enforcement;
- separation of build and signing privileges;
- provenance attestation storage;
- release-channel policy.

These should be made explicit before production distribution.

---

## 18. Update security

An update is not trusted merely because it was downloaded from the expected location.

Required flow:

```text
artifact discovered
      |
verify identity / version / compatibility
      |
verify Runtime ABI / extension metadata
      |
verify signed release manifest / digest (including local seeds)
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

Important local-source caveat: in systemd-sysupdate, the `Verify=` setting authenticates the detached GPG signature of the `SHA256SUMS` manifest for `url-file`/`url-tar` sources; it has no effect for local source directories. A seed directory on the boot drive therefore requires a separate signature/digest check before sysupdate installs its payload. The local source must not be trusted solely because it is present on the ESP/BOOT filesystem.

Anti-rollback policy must be explicit before release. At minimum, the project needs a definition of whether older signed versions are always acceptable, conditionally acceptable or blocked after a security floor is crossed.

---


### Host A/B update and local seed requirements (2026-10-20)

The Host update cohort must bind the signed UKI to the exact `/usr` EROFS payload and its Verity data/signature through the UKI's verified `usrhash=` plus the target GPT partition UUIDs. Keep the currently booted release protected while sysupdate writes the inactive slot. A separate UKI on XBOOTLDR is a trial only until local Host/OVOS health checks pass; boot-success blessing must be gated and a failed health check must cause a controlled reboot/watchdog path so systemd-boot can fall back.

A signed UKI does not authenticate other files on ESP/XBOOTLDR/seed storage. The `OVOS-SEED` source therefore needs a separate signed release manifest and per-file digest verification before local-source `systemd-sysupdate` runs. The seed mount should be read-only and no device secrets/user data may be present. Installed Runtime/service/host-extension images are stored under encrypted `/var` in the first implementation proposal.

Full partition, transfer and fault-injection criteria are in [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md). A/B fallback is not anti-rollback: define the version-floor and recovery-key policy separately.

## 19. Security observability

Security-relevant service events should remain visible through journald and structured service logs.

The platform should make it possible to answer:

- which artifact version is running;
- which service started/restarted;
- which sandbox policy version is active;
- which privileged broker operation occurred;
- whether a service was OOM-killed;
- whether an update rolled back;
- which hardware profile is active.

Avoid logging secrets, credentials or raw user data merely because it is convenient.

---

## 20. CI security gate

The proposed security pipeline is:

```text
Buildroot build
      |
      v
install target
      |
      v
systemd-analyze verify
      |
      v
systemd-analyze security --offline
      |
      v
custom OVOS security policy
      |
      v
boot test
      |
      v
runtime security tests
      |
      v
OVOS functional tests
      |
      v
failure injection
      |
      v
long-duration test
```

CI should fail when a change unexpectedly introduces:

- a new root service;
- a new Linux capability;
- a new device access grant;
- a new listening socket;
- a new broad writable path;
- removal of required sandboxing;
- loss of the default restrictive `UMask=0077` without a reviewed file/socket mode exception;
- removal of `RestrictRealtime=yes` from an ordinary daemon without an approved RT/audio manifest exception;
- SUID/SGID exposure;
- new privileged subprocess behaviour;
- runtime package installation (`pip`, `uv`) in the production service path;
- a new unreviewed plugin trust boundary.

Security policy should be source-controlled, diffable and versioned with the OS.

---

## 21. Service-specific security acceptance

Every production service should have an explicit manifest or machine-readable profile covering:

```text
identity
capabilities
device access
filesystem write paths
network families / listeners
IPC permissions
syscall policy
resource limits
restart/watchdog policy
state directories
```

A generic drop-in should never become the only source of truth.

---

## 22. Data-at-rest encryption

Confidentiality of stored audio, configuration, credentials, user data and persistent service state is an explicit security objective. The project policy is to encrypt persistent confidential data with per-device LUKS2 keys and to protect immutable software with the authenticated boot chain and dm-verity.

| Storage / artifact | Security policy |
|---|---|
| ESP, systemd-boot, UKI and required pre-boot environment | Readable before unlock; signed/authenticated where supported; no secrets or device credentials |
| Immutable Host `/usr` | EROFS + dm-verity; no default LUKS layer because software confidentiality is not the goal |
| `/var` and `/home` | Target LUKS2 encryption, unique per-device provisioning, tested recovery |
| Portable Service / Runtime images | Must be stored on encrypted storage; decide between dedicated `OVOS-CONTENT` and encrypted `/var` first |
| Credentials / sensitive configuration | Never bake into the generic image, factory defaults, initrd or repository; use encrypted persistent storage and/or systemd credential mechanisms |
| Swap / dumps / logs | zswap-first with encrypted backing swap is the target direction; no plaintext persistent swap |

Production images must not ship a shared data-volume key. A key/passphrase used by mkosi to construct a test image is not a production provisioning system; any build-time passphrase file must be excluded from source control/release artifacts and protected with restrictive permissions. The device's unlock mechanism remains open until validated with the project's RPi4 EDK2/UEFI/systemd-boot/UKI path. Raspberry Pi's [Secure Boot Provisioner](https://github.com/raspberrypi/rpi-sb-provisioner) documents Raspberry Pi 4-family support and a device-unique OTP secret, but its stock signed-boot/encrypted-root flow is not assumed compatible with OVOS's separate immutable `/usr` and data volumes. A TPM2 is not assumed to be built into the current RPi4 target.

Use [mkosi PR #4484](https://github.com/systemd/mkosi/pull/4484) when custom `systemd-repart` definitions are needed for extension/Portable Service images. The PR does not itself add a general `Encrypt=` mkosi setting and does not solve key provisioning, runtime unlock or recovery. Per-image encryption is not the default: encrypt the content storage first, and only add image-level encryption when a separate confidentiality requirement justifies the extra key and lifecycle complexity. Verify exact mkosi/repart/systemd version compatibility and verity sizing.

Implementation details, alternatives, acceptance tests and remaining architecture decisions live in [`ENCRYPTION.md`](ENCRYPTION.md).

---

## 23. Security release checklist

- [ ] Secure Boot chain validated on the target hardware.
- [ ] UKI signature validated.
- [ ] Immutable `/usr` integrity validated.
- [ ] `/var` identity lifecycle validated.
- [ ] All production services have dedicated identities.
- [ ] Unexpected capabilities are absent.
- [ ] Device access is explicit and profile-driven.
- [ ] Messagebus is local-only unless explicitly required otherwise.
- [ ] No privileged service is broadly reachable from OVOS application traffic.
- [ ] Runtime `pip`/`uv` installation is disabled in production service paths.
- [ ] Syscall restrictions have been validated against real workloads, including the selected `SystemCallErrorNumber=` behavior.
- [ ] `UMask=0077` is effective and any shared file/socket permissions have explicit exceptions.
- [ ] `RestrictRealtime=yes` is retained for ordinary daemons; RT/audio exceptions are individually justified and tested.
- [ ] MDWE is enabled only where compatibility has been proven.
- [ ] OOM/recovery behaviour has been tested under pressure.
- [ ] zswap pool/shrinker behaviour and swap I/O have been measured under representative memory stress.
- [ ] No plaintext backing swap is active in production; encrypted/ephemeral swap activation and teardown are tested.
- [ ] Failure-injection and long-duration tests pass.
- [ ] SBOM and source hashes exist for Host, Runtime and service-extension artifacts.
- [ ] Runtime package/filesystem/ABI manifests are validated and tied to build provenance.
- [ ] Each service extension's declared Runtime compatibility is validated independently of extension-release metadata.
- [ ] Runtime/service artifact hashes, signatures and compatibility are checked before activation.
- [ ] `/var` and `/home` persistent data are encrypted with per-device keys and recovery is tested.
- [ ] Portable Service/Runtime content is stored on encrypted media; the dedicated partition vs `/var` decision is recorded.
- [ ] No shared production data key or secret is present in generic release/factory/boot artifacts.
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

External references:

- [systemd Portable Services](https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md)
- [systemd.exec(5)](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
- [systemd-sysext(8)](https://www.freedesktop.org/software/systemd/man/latest/systemd-sysext.html)
- [systemd.image-policy(7)](https://www.freedesktop.org/software/systemd/man/latest/systemd.image-policy.html)
- [SYSTEMD-SERVICE-HARDENING.md](SYSTEMD-SERVICE-HARDENING.md) — implementation contract and acceptance tests.

---


## Host extension version retention (2026-10-20)

Do not retain all versioned host sysext/confext candidate images inside the default discovery directories `/var/lib/extensions/` and `/var/lib/confexts/`, because the host extension manager may consider all discovered images for the active overlay. Store versioned candidates in root-owned private directories under encrypted `/var/lib/ovos/`, verify them, then expose only one selected active regular image per extension in the standard discovery directory. The activation operation must be atomic where possible, performed in a controlled maintenance window, and have a tested prior-version restore path. Validate hard-link/copy behavior, file type handling, `refresh` semantics and collisions on the pinned systemd version before production.

The Host release publisher must issue signed metadata binding the release version, UKI digest/signature, embedded `usrhash=`, `/usr` image digest and Verity artifacts/UUIDs. A signed `SHA256SUMS` file provides download authenticity and content digests, but is not in itself a semantic assertion that the UKI selects the accompanying `/usr`. The updater must reject a mismatch before requesting reboot.


## sysupdate component/version separation (2026-10-20)

The Host `/usr` + matching Verity payload + UKI remain one common-version `systemd-sysupdate` cohort. Runtime, messagebus, core and any independently versioned hardware addon use separate sysupdate components. Local seed sources must be checked against a pinned signed bootstrap manifest before transfer; `Verify=yes` authenticates remote URL-source manifests only. Do not activate the partially staged set on failure. Keep Host sysext/confext candidate versions in private encrypted `/var/lib/ovos/extension-store/` and `/var/lib/ovos/confext-store/`; expose only a single selected active image per identity in the systemd discovery directories.


## OVOS-SEED source-path gate (2026-10-21)

A signed bootstrap manifest protects seed artefacts only after a real source location is identified; it does not make an absent source appear. The first feasibility experiment is a transient seed bundle on the existing 512 MiB ESP, mounte read-only under `/sysroot/boot-seed-source` during initrd repart so first-boot `OVOS-SEED` can be populated from `CopyFiles=/boot-seed-source/ovos-artifacts:/`. Verify the signed manifest, each digest, image policy and compatibility before local `systemd-sysupdate` consumes a seed. Remove the temporary ESP staging copy only after the dedicated seed partition has been verified and seed installation succeeds. Measure the bundle size first; if it cannot fit, factory-populating `OVOS-SEED` from a build-input-only directory is the fallback lifecycle exception and requires explicit acceptance.
