# OpenVoiceOS Immutable OS — systemd Service and Extension Hardening

**Document type:** GitHub issue body  
**Status:** DESIGN ACCEPTED — implementation, compatibility validation and service-by-service acceptance remain open  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Build/runtime:** Buildroot + br2-external → mkosi/systemd-repart → systemd  
**Scope:** systemd Portable Services, service extension images, system extensions (sysext), configuration extensions (confext) and their release/activation controls  
**Reviewed:** 2026-10-30  
**Related documents:** [TODO index](README.md), [project overview](../README.md), [development status](../DEVELOPMENT.md), [architecture](../ARCHITECTURE.md), [security](../SECURITY.md), [roadmap](../ROADMAP.md), [performance](../PERFORMANCE.md), [encryption](../ENCRYPTION.md), [image/update chain](IMAGE-UPDATE-CHAIN.md), [Layer 2–4 research](LAYER2-4-IMPLEMENTATION-RESEARCH.md)

---

## 1. Goal

Define a reproducible, enforceable hardening contract for future OVOS Portable Services and extension images before they become the production packaging path.

The project must distinguish three different security problems:

1. **Execution isolation:** what a service process can access or do while running.
2. **Image integrity and trust:** whether the code/configuration artifact being attached is approved and unmodified.
3. **Host integration and lifecycle:** what changes when a sysext/confext is merged into the host, or a Portable Service is attached and detached.

A single `systemd-analyze security` score is not a substitute for these contracts. Security policy must be machine-readable, reviewed, versioned and validated through functional and adversarial tests.

## 2. Important scope distinction

### 2.1 Portable Services

Portable Services provide application bundling and apply systemd service sandboxing profiles, but are **not fully isolated containers**. They run as regular host-managed processes with a distinct root filesystem and selected host integration. The service's actual unit settings and granted host resources define the boundary.

Policy:

- Use system-scope services for the production appliance.
- Use the `default` or `strict` portable profile as a starting point, then review and test every service-specific exception.
- The `trusted` profile is prohibited for production services unless a documented, time-limited exception is approved; it must not be used as a convenience workaround.
- Do not assume the `default` profile is sufficient for the OVOS threat model, or that `strict` is functionally correct without testing.

### 2.2 System extensions (`sysext`)

A sysext merges content into the host `/usr` and/or `/opt` namespace. **It does not create a service or process-isolation boundary.** Code supplied by a sysext has the trust level of host OS code and may affect future process execution across the host.

Policy:

- Treat production sysexts as privileged host software, not as untrusted plugins or containers.
- Sysexts are additive by default. File replacement, masking or removal of host files requires explicit review and an allow-listed exception.
- Do not place a compiler, shell, debugger or general administration environment in production extensions without a demonstrated requirement.
- Use a Portable Service instead when the intended component is an independently sandboxed daemon.

### 2.3 Configuration extensions (`confext`)

A confext modifies the effective `/etc` configuration view. It can change security-relevant daemon, network, authentication or systemd settings; therefore it is a privileged configuration artifact, not merely data.

Policy:

- Require a named owner, compatibility metadata, provenance, integrity verification and review of every affected path.
- Reject unapproved changes to service users, capabilities, device grants, listeners, mount permissions, authentication, update policy or boot/security configuration.
- Do not let ordinary OVOS service identities write to confext storage or activation paths.

## 3. Required service-unit baseline

Each production service must have an explicit unit or reviewed drop-in profile covering identity, capabilities, filesystem, devices, network, IPC, syscalls, resources, state and recovery. Start from the following baseline for ordinary unprivileged daemons; this is not a universal copy/paste drop-in. The profile assumes the service does not require real-time scheduling, raw hardware devices, host configuration changes or broad privileged operations:

```ini
[Service]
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
CapabilityBoundingSet=
AmbientCapabilities=
```

Validate each directive against the exact systemd version built by Buildroot and confirm that it has the intended effect on the target kernel. Directives can be unsupported, weakened by a runtime environment or incompatible with a service's true requirements. `UMask=0077` keeps newly created files private by default; shared socket/file modes require an explicit exception. `RestrictRealtime=yes` is the baseline for ordinary daemons, and is relaxed only for a documented, measured RT/audio requirement reviewed together with `LimitRTPRIO=`, `LimitRTTIME=`, capabilities and the PREEMPT_RT design.

### 3.1 Explicit writable state

Prefer:

- `StateDirectory=` for durable service state;
- `CacheDirectory=` for rebuildable cache;
- `LogsDirectory=` only where file-based logs are justified;
- `RuntimeDirectory=` for volatile runtime data;
- `ConfigurationDirectory=` only when its ownership and effective path model are appropriate.

Avoid broad `ReadWritePaths=`. Every writable path must have an owner, purpose, persistence class and security rationale. `/usr`, service image content and extension-installation directories must remain read-only to application services.

### 3.2 Capabilities and identity

- Dedicated non-root identity per service by default.
- Empty `CapabilityBoundingSet=` and `AmbientCapabilities=` unless a documented requirement justifies a specific capability.
- Any exception must name the exact operation and be tested against the smallest viable privilege grant.
- `DynamicUser=yes` is a candidate, not a global default: validate persistent-state ownership, device access and compatibility before selecting it.

### 3.3 Device access

- Use `PrivateDevices=yes` for services that do not need raw host-device access; this supplies a minimal `/dev` view.
- For services that require specific host devices, set `PrivateDevices=no`, use `DevicePolicy=closed`, and grant only enumerated devices with `DeviceAllow=` / a reviewed hardware-profile mapping. Do not assume `DeviceAllow=` alone can make a host device visible through `PrivateDevices=yes`.
- Prefer access through PipeWire or a narrow privileged broker where practical.
- Do not grant all of `/dev`, `CAP_SYS_ADMIN` or broad device access to make a hardware service work.

### 3.4 Network and IPC

- Default the OVOS messagebus to local Unix IPC; any TCP listener must have an explicit use case, bind address and access-control design.
- Set `RestrictAddressFamilies=` per service. Remember that this limits socket families; it is not a complete destination-level egress policy.
- Use additional network restrictions only where supported by the pinned systemd/kernel combination and tested against name resolution, D-Bus, PipeWire, NetworkManager and required OVOS integrations.
- A read-only filesystem namespace does not stop a process from connecting to a visible Unix socket. D-Bus and other host IPC endpoints require explicit policy and authorization.

### 3.5 Syscalls, executable memory and namespaces

- Keep `SystemCallArchitectures=native` as the baseline where appropriate.
- Introduce `SystemCallFilter=` from observed workload traces, not guesswork. Exercise startup, normal operation, reconnect, audio start/stop, network loss, error recovery, update and shutdown paths.
- The systemd 262 documentation recommends testing `SystemCallFilter=@system-service` as an allow-list starting point for ordinary long-running services, optionally paired with `SystemCallErrorNumber=EPERM`. Treat this as a per-service candidate, not a global copy/paste rule; keep a record of the exact filter effective on the pinned target and its supported syscall groups.
- Decide per service whether a denied syscall should fail with `EPERM` or terminate the process (`SystemCallErrorNumber=kill`/default). `EPERM` can preserve operation when an optional call is blocked, but code may ignore the denial; use functional and negative tests to prove that forbidden operations cannot silently succeed. For high-risk prohibited operations, termination may be safer.
- When filesystem namespace controls are relied upon, evaluate the systemd-recommended restriction of mount-related syscalls (`SystemCallFilter=~@mount`) as part of the chosen filter design. Understand allow-list/deny-list merge semantics before combining rules, and do not copy `@mount` or `@privileged` into an allow-list as if they were hardening groups.
- Evaluate `MemoryDenyWriteExecute=yes` per service. Python runtimes, native extensions, JIT-like code, multimedia and ML libraries may need exceptions.
- Use `PrivateIPC=yes`, `RestrictNamespaces=`, `PrivateUsers=`, `ProcSubset=pid` and related controls only after checking compatibility and the exact kernel features. `PrivateIPC=` isolates SysV IPC/POSIX message queues; it does not isolate `AF_UNIX` sockets and is not a substitute for IPC authorization. `ProcSubset=pid` can hide `/proc` kernel APIs and is unsuitable for many non-trivial services.
- Optional path restrictions (`InaccessiblePaths=`, `NoExecPaths=`, `TemporaryFileSystem=`, `ReadOnlyPaths=`) should be narrowly scoped and validated against real files, sockets, runtime libraries, caches and recovery behaviour.
- `ProtectProc=invisible` is a candidate baseline for ordinary system services, but privileged/root processes and processes with `CAP_SYS_PTRACE` require separate analysis.

### 3.6 Real-time, audio and hardware exceptions

This project has a separate PREEMPT_RT track. Do not accidentally prevent a future validated audio thread from obtaining its approved scheduling policy.

- `RestrictRealtime=yes`, `LimitRTPRIO=`, `LimitRTTIME=` and `CAP_SYS_NICE` must be considered together for services that need real-time scheduling.
- Do not grant real-time privileges to all Python services.
- Audio/listener services use a hardware profile and measured exception list. Any relaxation of `PrivateDevices=`, device policy, scheduling restrictions or syscall filtering must be narrow, documented and covered by audio latency/XRUN tests.
- `ProtectKernelModules=yes` and other kernel-protection directives remain the default for ordinary daemons; a service that requests kernel-level control is an explicit privileged exception.

### 3.7 Review of the supplied SystemD Service Hardening article

The supplied copy of Starkzarn Linux, *SystemD Service Hardening* (11 August 2025), is useful as a practical checklist. Its warning is correct: there is no universal unit hardening stanza, and permissions must be validated per workload. The following maps its specific tips to OVOS policy.

| Article suggestion | OVOS treatment | Reason / acceptance rule |
|---|---|---|
| Run `systemd-analyze security` before and after changes | **Adopt as diagnostic** | Capture per-unit reports and review changed controls. Exposure scores are a triage signal, not proof of vulnerability or the sole release gate. |
| Use service drop-ins instead of editing vendor units | **Adopt, with source-control requirement** | Buildroot/br2-external, overlays or project-owned package files must generate the reviewed drop-in. `systemctl edit` is useful for local experiments, but manual target edits are not the production source of truth. |
| `ProtectSystem=strict`, `PrivateTmp=yes`, `PrivateDevices=yes`, `ProtectHome=yes`, kernel protection, `ProtectClock=yes`, `ProtectKernelLogs=yes`, `ProtectKernelModules=yes`, `LockPersonality=yes`, `SystemCallArchitectures=native` | **Adopt for ordinary services** | These are in the common baseline, subject to the pinned systemd version and per-service compatibility. Services needing host hardware use a narrow `DevicePolicy=closed` + `DeviceAllow=` exception with `PrivateDevices=no`. |
| `RestrictSUIDGUID` | **Use the real directive `RestrictSUIDSGID=yes`** | The article's spelling is not the systemd directive name. |
| `UMask=0077` | **Adopt into baseline** | Newly created files should be private by default. Shared runtime socket/file mode exceptions are explicit and tested. |
| `RestrictRealtime=yes` | **Adopt for ordinary daemons; exception for approved RT/audio roles** | PREEMPT_RT requires measured, narrow exceptions for the relevant audio/listener/native path. Do not set it indiscriminately across all units. |
| `MemoryDenyWriteExecute=yes` | **Stage per service** | Python/native/media/ML components may use executable memory or trampolines. Enable only after compatibility tests; record justified exceptions. |
| `DynamicUser=yes` or a non-root `User=` | **Non-root required; `DynamicUser=` conditional** | OVOS needs explicit per-service identity, device groups and persistent-state ownership. Select dynamic identities only when the state/device model proves compatible. |
| `ProtectHome=tmpfs` where a service needs a home-like path | **Narrow exception only** | Prefer `ProtectHome=yes`. Use `tmpfs` only if the service needs an empty temporary home view and must not see real user data. Put durable data under declared `StateDirectory=`/`CacheDirectory=` rather than a home directory. |
| `SystemCallFilter=@system-service` and `SystemCallErrorNumber=EPERM` | **Promote as a per-service test candidate** | Validate actual Python/native workload paths and whether `EPERM` or process termination is the right failure mode. |
| Add `@mount` and `@privileged` to the sample filter | **Do not copy into a hardening allow-list** | These groups permit powerful syscall classes, including mount and privileged calls. Their presence broadens an allow-list; it is not generic hardening. |
| `PrivateIPC`, `RemoveIPC`, `RestrictNamespaces`, `PrivateUsers`, `ProcSubset=pid`, `RestrictFileSystems`, `NoExecPaths`, `InaccessiblePaths` | **Advanced per-service controls** | Check actual workload requirements and kernel/systemd support. `PrivateIPC=` isolates SysV IPC/POSIX queues; `RemoveIPC=` deletes that identity's IPC objects on stop. `ProcSubset=pid` is unsuitable for many non-trivial programs; filesystem restrictions may depend on BPF-LSM/cgroup features. |
| `PrivateNetwork=yes` / `nonetwork` profile, `RestrictAddressFamilies=` | **Use for networkless or narrowly connected services** | Do not enable `PrivateNetwork=yes` for services that need host network access, DNS, NetworkManager, PipeWire-over-network or external OVOS integrations. `RestrictAddressFamilies=` limits socket families, not destination IPs. |
| `IPAddressAllow/Deny`, `RestrictNetworkInterfaces`, `SocketBindAllow/Deny` | **Use for explicit network policy where supported** | These controls depend on cgroup-BPF hooks and interact with socket activation, DNS, D-Bus and interface names. Test on the exact kernel/systemd build. |
| `AppArmorProfile=` | **Deferred/optional** | It has no effect unless AppArmor is enabled and the named profile is loaded. Do not claim AppArmor confinement until kernel LSM configuration, profile deployment and negative tests are proven. |
| `ausearch` for `SECCOMP` audit events | **Debug-profile option, not a production dependency** | Audit tooling can help when kernel audit is enabled. Do not add `auditd` to the minimal production image solely for syscall debugging; use a controlled diagnostic profile and the selected journald/systemd mechanism where supported. |
| Copy the article's Podman Quadlet example | **Reject as a direct OVOS template** | Quadlet `[Container]` directives are Podman-specific. Translate individual ideas to native Portable Service units and validate independently. |

The article also mentions `RestrictIPC`; the relevant systemd execution directive is `PrivateIPC=`. It creates a separate IPC namespace for SysV IPC and POSIX queues, but does not isolate `AF_UNIX` sockets. The correct directive is `RestrictSUIDSGID=`, not `RestrictSUIDGUID`. Copying the original sample as written would include invalid unit directives.

### 3.8 Prioritisation

Apply work incrementally. First inventory the unit and listener surface, then prioritise network-facing management/UI endpoints and project-owned custom services/timers, followed by the remaining OVOS services and ordinary host daemons according to privilege and exposure. The OVOS messagebus remains local-only by default and still needs IPC authorization checks. Do not combine every hardening change into one large patch; maintain a per-service before/after report and roll back only the directive shown by evidence to break a workload.

## 4. Image trust and extension activation

### 4.1 Portable Service / Runtime images

For each Runtime and service extension, record and verify:

- immutable artifact digest;
- signing/provenance identity;
- Verity root hash and signature when the selected DDI format supports it;
- architecture, OS identity, version and Runtime ABI compatibility;
- package/filesystem manifest;
- approved file additions and file-overlap report;
- intended service units and their hardening profile;
- source revision and reproducible build metadata.

`extension-release`/`os-release` compatibility checks are required, but they are **not** a signature, provenance or ABI proof.

Prefer read-only service images. Keep mutable state outside the image in explicit host-managed state directories on persistent root storage. The target LUKS2 boundary would protect persistent root and its `/var` subvolume when implemented. Production root encryption is still blocked pending unattended per-device unlock, provisioning and recovery; do not represent the current development image or `/var` as already encrypted.

### 4.2 sysext/confext image policy

Systemd's documented default image policies permit more than one image class, including unprotected images. Do not assume that leaving image-policy defaults unchanged means a production image must be signed or Verity-protected. In image-policy strings, flags joined with `+` define accepted alternatives, not cumulative requirements. The `signed` class requires dm-verity plus a PKCS#7 signature of the Verity root hash; allowing `verity` as an alternative also permits an unsigned Verity image, while allowing `unprotected` permits an image with neither Verity nor LUKS protection.

Before enabling production sysext/confext/Portable Service image activation:

- Inspect `systemd.image-policy(7)` semantics for the exact pinned systemd version.
- Fix a canonical DDI layout per artifact type so policy can require the correct partition to exist; do not accidentally permit both `root` and `usr` partitions to be absent.
- For every partition that must be authentic and immutable, require the `signed` class rather than treating `verity`, `encrypted` or `unprotected` as equivalent alternatives. Allow `absent` only for partitions genuinely optional in that exact layout.
- Configure and test `RootImagePolicy=` / `ExtensionImagePolicy=` for service images where those unit settings apply, and explicit `--image-policy=` for sysext/confext activation.
- Use `systemd-analyze image-policy` (if available in the project baseline) to inspect the resolved policy, then prove positive and negative cases on target.
- Verify how signed Verity roots are authenticated on target, including the trust-store/kernel-keyring path.
- Test rejection of unsigned, modified, mismatched and unsupported images.
- Use raw DDI image formats with the selected signed-Verity design for production where directory images cannot meet the same integrity contract. Directory-based extension trees may be used in controlled development only.
- Keep extension directories root-owned and non-writable to all service identities. Application services must not modify `/var/lib/extensions`, `/etc/extensions`, `/usr/lib/extensions`, `/usr/local/lib/extensions` or any project-specific staging/activation path.
- Validate automatic discovery, masking, ordering, duplicate extension names and rollback behaviour.

The exact policy syntax and configuration hook remain implementation tasks. Do not copy a policy string from current upstream documentation without confirming it against the pinned systemd version and proving that it rejects unprotected artifacts.

### 4.3 File overlap and additive-only rule

A sysext can overlay host paths; the ability to override a file must not be treated as permission to do so. Composition CI must fail on unexpected collisions between Host, Runtime and extensions. Intentional replacement/deletion requires a reviewed allow-list entry describing why it is safe and how rollback behaves.

For confext, produce a semantic diff of all effective `/etc` paths and apply a stricter review gate to changes in systemd units/drop-ins, sysusers, tmpfiles, PAM, network, authentication, update and cryptographic trust configuration.

### 4.4 Layer 4 skills and plugin services

An independently versioned skill artifact is not automatically an isolation boundary. For in-process skills, retain the trust assumptions of the parent `ovos-core` unit and allow only reviewed/trusted package sets. For a skill executed as a separate process/Portable Service, define its own user, `StateDirectory=`, resource limits, device/network/IPC grants, restart/readiness probe, credentials and update/rollback metadata. Do not grant device access to a skill merely because it ships in a separate image.

Production must not allow arbitrary skill-install events to run `pip`, `uv`, Git or compilers in the active service environment. Updates must use release-signed artifacts, verify digest/provenance and Runtime/OVOS compatibility, and fail closed on an unknown or mismatched skill ID. Any worker-to-core communication must use an explicit and narrowly scoped OVOS messagebus/API policy.

### 4.5 First-boot seeding and activation order

`systemd-sysupdate` is the selected installer for the initial Runtime/Portable Service bootstrap set. The seed payload source/acquisition and population mechanism for the already-created `OVOS-SEED` partition remains unresolved; this document does not select a local, network or recovery-media source. Do not assume that payloads are bundled in the factory image or staged on ESP/XBOOTLDR.

The first-boot seed installer must not install into `/var/lib/portables/`, `/var/lib/extensions/` or `/var/lib/confexts/` until all of the following are validated:

1. Persistent root Btrfs is mounted and valid.
2. `/var` exists as the intended Btrfs subvolume within persistent root and is mounted/validated at `/var`.
3. First-boot `/etc/machine-id` creation/persistence and initrd-to-host identity handoff have passed.
4. The seed source and signed manifest have been independently authenticated, and artifact/Host/Runtime compatibility has been checked.

`/var` is **not** a separate GPT partition or filesystem. LUKS2 encryption of persistent root (which would also protect `/etc` and the `/var` subvolume) is accepted target policy only; production implementation remains blocked pending unattended per-device unlock, provisioning and recovery. Do not describe this current first-boot dependency as an already-unlocked/decrypted `/var` volume.

If a future accepted design uses local seed files, authenticate their signed manifest separately: systemd-sysupdate `Verify=` does not cryptographically authenticate a local source directory. Install/verify first, activate second, then health-check. On any failure keep the prior version available; invalid-seed partition replacement/recovery is separate from an interrupted ordinary sysupdate retry because `CopyFiles=` does not refresh an existing partition.

## 5. Hardening verification and CI

CI must have separate checks for syntax, policy and actual behaviour:

1. `systemd-analyze verify` for all generated service units and drop-ins.
2. `systemd-analyze security --offline` to collect a per-unit baseline and identify unexpected changes. Treat the score as a diagnostic trend, **not** as the acceptance criterion.
3. A custom policy checker that rejects forbidden profiles and unexpected privilege, capability, device, listener, writable path, credential and sandbox changes.
4. Runtime inspection of effective unit properties on the built target, rather than trusting source files alone.
5. Functional tests for normal operation, upgrade/detach, failure recovery and reboot.
6. Negative tests proving denied filesystem writes, device access, address families, namespace/syscall operations and image activation are actually rejected.
7. Service-specific audio, network, IPC, performance and recovery regression tests.

Every exception must be declared in a version-controlled per-service manifest with an owner, rationale, test and review date. A generic drop-in can provide a floor, but cannot replace the per-service manifest.

## 6. Required test matrix

- [ ] The exact systemd version exposes and implements every selected directive/image-policy control.
- [ ] All production services have dedicated identities and explicit hardening profiles.
- [ ] No production Portable Service uses the `trusted` profile.
- [ ] Each service's effective read/write paths match its manifest.
- [ ] Device grants and Linux capabilities match the approved policy.
- [ ] Messagebus listeners and service network access match the declared policy.
- [ ] The syscall filter choice and denied-syscall behaviour (`EPERM` versus process termination) pass exercised workload paths and negative tests.
- [ ] `UMask=0077` is effective; shared socket/file mode exceptions are explicit and tested.
- [ ] Ordinary daemons retain `RestrictRealtime=yes`; approved RT/audio exceptions preserve scheduling and audio function without widening privileges to unrelated services.
- [ ] The selected debug-profile mechanism can capture useful syscall diagnostics without making auditd a production dependency.
- [ ] sysext/confext activation rejects unapproved or integrity-failing images.
- [ ] Production extension images cannot be replaced by ordinary services.
- [ ] Unexpected Host/Runtime/Service file overlap fails CI.
- [ ] confext changes receive semantic security review.
- [ ] A corrupted/mismatched image cannot be activated, and recovery/rollback remains usable.
- [ ] `systemd-analyze verify`, policy checker, runtime security tests and functional tests pass.
- [ ] Per-service hardening deltas and exceptions are retained as release artifacts.

## 7. Status and source basis

The architecture decision is accepted; implementation remains open because the OVOS Layer 2 Runtime and Layer 3 Portable Service primitive has not yet passed its project-specific acceptance tests. No generic hardening profile should be represented as production-proven before that experiment.

The supplied copy of Starkzarn Linux, *SystemD Service Hardening* (11 August 2025), was reviewed directly and classified in section 3.7. Its recommendations are treated as a practical checklist, not a prescriptive policy. OVOS adopts `UMask=0077` and an ordinary-service `RestrictRealtime=yes` baseline, while keeping MDWE, syscall filters and network BPF controls staged per service because Python/native/audio/RT workloads and kernel support must be validated.

External references:

- systemd Portable Services: https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md
- systemd `systemd.exec(5)`: https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- systemd `systemd-sysext(8)`: https://www.freedesktop.org/software/systemd/man/latest/systemd-sysext.html
- systemd image-policy semantics and `systemd-analyze image-policy`: https://www.freedesktop.org/software/systemd/man/latest/systemd.image-policy.html
- systemd `systemd.image-policy(7)`: https://www.freedesktop.org/software/systemd/man/latest/systemd.image-policy.html
- systemd `systemd-analyze(1)`: https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html
- systemd `systemd.resource-control(5)`: https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html
- Starkzarn Linux, *SystemD Service Hardening* (11 August 2025), supplied copy reviewed: https://roguesecurity.dev/blog/systemd-hardening


## AstrOS comparison — image-policy enforcement for service images

The AstrOS review reinforces that immutable image production must be paired with explicit consumer-side authentication policy. Test exact pinned systemd 262 behavior for Host, Runtime, Portable Service and sysext/confext images.

- [ ] Define explicit image-policy requirements per image class; require signed Verity where the selected trust model needs it.
- [ ] Verify effective policy for `portablectl`, `systemd-dissect`, `systemd-sysext` and `systemd-confext` on target build.
- [ ] Add positive/negative tests for unprotected images, missing/invalid signatures, wrong key, altered Verity data and mismatched extension-release metadata.
- [ ] Ensure no production service uses permissive/trusted image handling as fallback.

See [ASTROS-COMPARATIVE-RESEARCH.md](ASTROS-COMPARATIVE-RESEARCH.md). Image authenticity is independent of service sandboxing and least-privilege policy.
