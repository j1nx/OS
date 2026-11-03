# OVOS Layer 2–4, systemd image lifecycle and A/B update research

**Document type:** Architecture research and implementation-gate document  
**Review date:** 2026-10-30  
**Status:** A2, B2, C1 and D1 accepted; C2/C3 deferred; E2 remains the preferred Layer 4 distribution direction, with execution model open. The `OVOS-SEED` destination is selected, but its payload acquisition/population path remains unresolved.  
**Target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72; Buildroot + br2-external → mkosi/systemd-repart → systemd 262 development track.  
**Canonical documents:** [project overview](../README.md), [development status](../DEVELOPMENT.md), [architecture](../ARCHITECTURE.md), [roadmap](../ROADMAP.md), [security](../SECURITY.md), [encryption](../ENCRYPTION.md), [performance](../PERFORMANCE.md), [compression](../COMPRESSION.md), [image/update chain](IMAGE-UPDATE-CHAIN.md), [service hardening](SYSTEMD-SERVICE-HARDENING.md).

---

## 1. Decisions received from the project owner

| Decision point | Project decision | State carried into this research |
|---|---|---|
| A — artifact format | **A2: raw image with EROFS + Verity** | Accepted direction for Layer 2 Runtime and Layer 3 Portable Service images. Exact DDI layout, systemd image policy and target activation still require proof. No directory-backed production fallback is assumed. |
| B — first-boot seeds | **B2: `systemd-sysupdate` is the selected seed installer**; seed payloads must not be embedded in immutable `/usr/share/factory` | Installer decision accepted. The factory image creates the `OVOS-SEED` destination partition, but does not contain the bootstrap payload. Secure acquisition/population of that existing partition, local manifest verification where applicable, retry and recovery remain open. |
| C1 — Host updates | Update the UKI and matching immutable `/usr`/Verity together, with A/B instances of UKI as well as `/usr` | Accepted release-cohort design. Slot/root/Verity pairing, boot-health integration and rollback still require target validation. |
| C2/C3 — Runtime/service/extension updates | Independent Runtime/service/extension update behaviour agreed in principle; detailed policy later | Deferred. Components and activation transaction must be validated on the pinned systemd build before a final contract is frozen. |
| D — audio profiles | **D1: machine-profile-driven generator remains authoritative** | Accepted. sysext/confext may add machine-specific host content/configuration but must not replace profile selection. |
| E — skills/plugins | **E2: independently identifiable skill/plugin/application artefacts** | Preferred distribution direction. An artefact is not automatically a process boundary. In-process versus separate-process execution remains a measured design choice. |

The canonical architecture and implementation documents take precedence over older research language. This document records the engineering rationale and remaining experiments; it must not reopen an accepted decision by presenting a superseded alternative as an active option.

## 2. Research summary: what the existing Docker design teaches us

### 2.1 Files inspected in the upstream repository

The publicly accessible `OpenVoiceOS/ovos-docker` `dev` branch was inspected on 2026-10-20 through the repository README, `docker-bake.hcl`, `base/Dockerfile`, `core/Dockerfile`, `skills/skill-base/Dockerfile`, representative skill Dockerfiles, launcher scripts, `scripts/bake.sh`, `contract.yml`, and the official skill/engine documentation. A direct `git clone` was not possible in that execution environment because DNS/network access from the container failed; the review used public raw-source and rendered GitHub pages instead. This is an explicit limitation, not a claim of local checkout or test.

Relevant sources:

- Repository and design overview: https://github.com/OpenVoiceOS/ovos-docker
- Build graph and `SKILLS` target list: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/docker-bake.hcl
- Common Python base: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/base/Dockerfile
- Common skill base: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/skills/skill-base/Dockerfile
- Representative skill: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/skills/skill-weather/Dockerfile
- Skill image launcher metadata: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/skills/skill-base/files/skill-id.sh
- Build automation: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/scripts/bake.sh
- Published Compose contract: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/contract.yml
- Skills installation trade-offs: https://openvoiceos.github.io/ovos-docker/getting-started/docker/installation/skills/
- Docker/Podman build/runtime prerequisites: https://openvoiceos.github.io/ovos-docker/getting-started/docker/prerequisites/engine/

The `dev` branch is a moving reference. Any implementation issue must record the inspected commit SHA and re-check the relevant files at implementation time. The old Docker design is contextual research, not the source of truth for the immutable OS.

### 2.2 Existing build graph

The inspected `docker-bake.hcl` models a shared dependency graph:

```text
ovos-base
  ├── ovos-sound-base
  │     ├── ovos-core
  │     ├── ovos-audio
  │     ├── ovos-listener
  │     ├── ovos-phal
  │     └── ovos-phal-admin (extends PHAL)
  ├── ovos-cli / messagebus / gui-websocket
  └── ovos-skill-base
        └── one skill image per SKILLS entry
```

Buildx Bake owns dependency wiring, target grouping, platform selection, shared build cache and publication. The Docker repository's build flow relies on those relationships; a direct `docker build` of an individual target is not necessarily equivalent. The graph is a useful build-time dependency-ownership model, but OCI layers do not imply that systemd image storage will automatically deduplicate identical raw image contents. Layer 2–4 work must measure real artifact size, storage reuse and transfer/install behaviour.

### 2.3 Skill image behaviour

The inspected skill base derives from the common OVOS base, installs the constrained core/skill-launcher dependency set and shared launcher scripts, and handles some conditional native dependencies. Where native build tools are required by a package build path, they are installed and purged during image creation rather than retained in the final runtime image.

A skill-specific image installs a package such as `ovos-skill-weather`, `skill-homeassistant` or `ovos-skill-hello-world`, resolves one registered skill ID at build time, and starts the launcher for that ID. Health checking uses the resolved ID. The ID can vary with the package/release set, so it should not be hardcoded independently of the resolved artifact contents.

The Docker `skill-base` layer includes skill-launcher/runtime dependencies; it is not the same product as the proposed OVOS Layer 2 minimal Python/native Runtime. Service-root layout, shared dependencies and final extension-unit requirements must be experimentally adapted rather than copied file-for-file.

### 2.4 Skill execution trade-offs

The official Docker documentation describes two broad modes:

1. **In-core installation** through a skill list. This reduces process/container overhead and may suit constrained hardware, but enlarges the core Python environment, increases dependency-conflict/startup risks and provides weaker isolation. In-process code inherits the privileges of the `ovos-core` process.
2. **Standalone skill execution** with one container per skill. This gives a separate dependency and restart/update lifecycle, but consumes more memory and process resources. Skills must re-register when core restarts.

The immutable design should preserve this trade-off while improving artifact trust and runtime immutability. “One Layer 4 artifact per skill” does not mean every skill must run in its own process. Likewise, a separately distributed artifact is not automatically isolated.

### 2.5 Reproducibility and supply-chain lessons

The inspected repository uses digest-pinned base/tool images; records source/version/revision/constraints references; supports release channels; builds multi-architecture images; emits SBOM and provenance attestations; signs published images; runs smoke checks and vulnerability scans; and tracks image digests, constraints revisions and installed package inventories.

The underlying policy transfers to OVOS even where Docker mechanisms do not: immutable source references, resolved package inventory, build provenance/SBOM, artifact digest and signature, target ABI, release channel, health checks and rollback identity must accompany each Layer 2/3/4 artifact. Constraints are compatibility ranges, not a complete lock; a release should retain a resolved/frozen package set as well as the constraints revision.

The Docker base also suggests performance candidates: compile Python bytecode during the build, prevent runtime bytecode writes, set `PYTHONUNBUFFERED`, and evaluate `MALLOC_ARENA_MAX=2` for glibc arena growth in threaded services. These are **benchmark candidates only** for the Cortex-A72 Buildroot Runtime, not adopted project-wide settings. Debian `apt` packages and wheels built in Docker must be remapped to Buildroot packages or target-compatible wheels and the OVOS Runtime ABI; they are not directly portable assumptions.

## 3. Layer 4 recommendation: artifact class, not process model

### 3.1 Distribution model

Layer 4 identifies independently versioned application add-ons: skills, skill bundles where useful, selected plugins, models and data. Each artifact can have its own source, version, dependency manifest, compatibility range, signature and rollback policy. This is the useful outcome of E2.

Keep two execution modes available to evaluate:

- **Trusted in-process mode:** known-good skills are included in or composed with the `ovos-core` execution environment. This is a memory-oriented mode, not an untrusted-code sandbox. Such code inherits the permissions and failure domain of `ovos-core`.
- **Separate-process mode:** selected skills run through their own launcher and systemd service/Portable Service root. This can provide separate dependency resolution, resource boundaries, per-skill restart and narrower privileges, at the cost of memory and runtime overhead.

Do not create a mutable production mode in which skill-install events run `pip`, `uv` or Git against the active Runtime. Runtime package installation remains disabled for the production `ovos-core`. Any developer-only live install path must be isolated, opt-in and explicitly outside the immutable production policy.

### 3.2 Portable Service and EROFS + Verity format gate

Systemd Portable Services support layered images, with an upper extension applied to a base Runtime root. The base image must provide `os-release`; each upper extension must provide compatible `extension-release` metadata and at least one matching service unit according to the Portable Service naming/compatibility rules. The exact image representation must be validated against the pinned systemd build.

There is an important format nuance in systemd documentation: the systemd 262 `portablectl(8)` page describes raw Portable Service images as disk images with MBR/GPT partition tables and Linux filesystem partitions, while upstream Portable Services prose also describes a raw image with a single “naked” filesystem. Because OVOS selected EROFS + Verity, do not assume a naked EROFS `.raw` file is sufficient. Prototype a systemd-recognized GPT DDI whose data filesystem and matching Verity/authentication partitions follow the relevant Discoverable Partitions and image-policy rules. Confirm the exact partition types, Verity metadata/signature arrangement and acceptance by `systemd-dissect`, `portablectl attach` with the intended image policy, and the service manager before freezing the format.

A Layer 4 artifact is not necessarily a Portable Service image. A process-isolated skill needs its own service unit and compatible metadata. A trusted in-process skill needs an explicitly supported immutable composition mechanism to deliver packages into the core execution environment; do not assume a unit-less extension can be stacked onto the core service without testing the pinned implementation.

Prototype one representative skill before designing a broad skill catalog:

```text
Layer 2 Runtime (Python + common native dependencies, raw EROFS + Verity)
    |
    +-- Layer 3 Portable Services: messagebus / core / listener / audio / PHAL / GUI
    |
    +-- Selected Layer 4 Portable Services: per-skill launcher + skill package
    |
    +-- Trusted Layer 4 skill bundle: versioned package set activated with core,
        not represented as process-isolated
```

Whether a separate common `ovos-skill-runtime` is needed depends on systemd v262 composition requirements and measured storage/memory.

### 3.3 Skill artifact metadata

A Layer 4 manifest should identify, at minimum:

- stable artifact ID and OVOS skill ID;
- image/package version, source repository and source commit;
- resolved direct and transitive Python dependencies;
- Layer 2 Runtime/ABI version, Python major/minor and SOABI;
- CPU architecture and supported hardware/profile identifiers;
- OVOS skill API and launcher compatibility;
- required sockets/messagebus topics and permitted network destinations;
- requested hardware capabilities/device access;
- configuration and credentials required;
- persistent state directory and state-schema migration;
- health/readiness probe and restart policy;
- digest, signature, SBOM and provenance;
- license and release channel;
- sysupdate component/feature mapping and rollback constraints.

Hardware capability requests must be declarative and checked against the shared hardware-profile/capability layer. A skill must not receive broad camera, audio or GPIO access merely because it is distributed as a separate artifact. Secrets must be delivered through narrowly scoped credentials or an approved secret mechanism, not by exposing arbitrary `/home` or other service state.

### 3.4 systemd-sysupdate mapping

Systemd 262 distinguishes independent **components** from optional **features** that update in lock-step with a target/release. Initial guidance:

- Host UKI + `/usr` + matching Verity artefacts: one common Host release cohort under C1, not an independently enabled component.
- Host add-on requiring a specific Host ABI: a lock-step feature/transfer cohort, or a compatibility guard if independent installation is later demonstrated safe.
- Runtime and independently versioned Portable Service or skill artifacts: investigate components, but commit only after a v262 prototype proves control flow, version selection and rollback semantics.
- Optional skill bundles tied to one Host release: a feature when intentionally lock-step; a separate component only when independent versioning and validation are safe.

`updatectl` is the client interface to `systemd-sysupdated.service`; transfer definitions separately specify source, target paths, versioning, retention and boot-count behaviour. Do not treat the client command alone as a definition of where/how payloads are installed.

## 4. First-boot seed lifecycle and unresolved `OVOS-SEED` source

### 4.1 Accepted partition and installer decisions

`systemd-sysupdate` is the selected installer for the initial Runtime/Portable Service bootstrap set. This is an installer decision; it does **not** determine how the seed payload is acquired or populated.

The current factory image creates the 512 MiB ESP, XBOOTLDR, the `OVOS-SEED` destination partition, populated `usr-A` and matching `usr-verity-A`. The initial signed UKI is stored on XBOOTLDR. The factory image deliberately does **not** contain the bootstrap payload in `OVOS-SEED`.

The secure source/acquisition and population mechanism for the already-created `OVOS-SEED` partition remains an open engineering gate. Authenticated network acquisition and signature-verified recovery media are candidates for investigation, not accepted implementations. The selected method must preserve a verifiable chain from the approved release signer to every installed artifact and must support interrupted acquisition, retry, invalid-content recovery and factory reset.

Do not revive the superseded proposals to:

- populate `OVOS-SEED` from an assembly-only source during factory-image construction;
- stage seed payloads temporarily on the 512 MiB ESP and copy them during first boot;
- retain seed payloads on XBOOTLDR;
- place large seed payloads under immutable `/usr/share/factory`.

Those options are not current alternatives. Reconsidering one requires an explicit architecture decision and updates to the canonical architecture, development status, roadmap and this document.

### 4.2 Integrity requirements for a future source

Every artifact must be bound to a signed release manifest that identifies artifact ID, version, architecture, Runtime/OVOS compatibility and exact content digest. Verification must fail closed before any artifact is made available to `systemd-sysupdate` or activated. The manifest signature must chain to a Host-trusted key and the verifier must reject missing, duplicate, unexpected, modified, expired/revoked (where the chosen key policy supports this), or incompatible entries.

A signed UKI does not authenticate arbitrary sibling files on another partition. Likewise, systemd-sysupdate's `Verify=` authenticates signed checksum manifests for supported remote URL-source workflows; it does not by itself authenticate a local source directory. If a future accepted design uses a local source, a separate signed-manifest/digest preflight is required. This is a general integrity requirement, not an endorsement of ESP or boot-side staging.

The invalid-seed path is separate from ordinary interrupted sysupdate retry. `CopyFiles=` only populates a filesystem as part of creating a new partition; it does not refresh an existing `OVOS-SEED` filesystem. The selected source/installer design therefore needs an explicit way to detect and replace or recover an invalid/partially populated seed partition.

### 4.3 Ordering and persistent storage

No seed installation or activation may begin until first-boot storage and identity prerequisites are validated:

1. The persistent root Btrfs filesystem is present and mounted at the intended root.
2. The `/var` Btrfs subvolume has been created as part of first-boot root setup and is mounted/validated at `/var`.
3. `/etc/machine-id` has been created/persisted under the project’s first-boot identity contract, and initrd-to-host identity handoff and repart idempotence have passed.
4. The seed source and signed manifest have been authenticated and are compatible with the active Host/Runtime ABI.
5. The required `systemd-sysupdate` components are installed and verified before any Portable Service or extension is activated.
6. Activation, health validation and rollback are separate steps; a successful download/install is not proof that a service is healthy.

`/var` is a Btrfs subvolume inside persistent root. It is not a separate GPT partition, separate filesystem or machine-ID-derived DDI. LUKS2 root encryption (covering `/etc` and the `/var` subvolume) is target policy, but production implementation remains blocked pending unattended per-device unlock, provisioning and recovery. Do not describe the current `/var` path as decrypted/unlocked or already encrypted.

### 4.4 Capacity, retention and reset policy

Size `OVOS-SEED` from the actual mandatory bootstrap artifact set, filesystem overhead and explicit update/recovery headroom. Do not use ESP or XBOOTLDR capacity as a seed-payload budget: those partitions have their separate boot-critical roles. Optional models, broad skill catalogs and large downloadable datasets should not be included in a minimal seed by default.

Do not delete a validated seed merely because initial installation succeeded until factory-reset and offline recovery policy has been defined. Conversely, retaining obsolete seed payloads indefinitely is not automatically safe: release compatibility floors and recovery policy must prevent reinstalling an unsupported or vulnerable version. The accepted retention, replacement and factory-reset semantics remain open.

## 5. C1 — Host UKI and immutable `/usr` A/B cohort

The Host updater must install the UKI and its corresponding immutable `/usr` + Verity artefacts as one versioned cohort. Systemd's image-based sysupdate examples model root, matching Verity and UKI as separate transfers sharing a common release version; UKI boot counting can use `TriesLeft`/`TriesDone` and a two-instance retention policy. The OVOS implementation must be adapted to actual repart definitions and validated on the pinned version.

Required invariants:

1. Every UKI selects its matching `/usr` and Verity slot; arbitrary combinations must not boot.
2. The currently running Host release remains protected while the inactive slot is written (for example with the compatible `ProtectVersion=` mechanism).
3. The candidate UKI is not exposed as a bootable selected release until all supporting artifacts are written and verified.
4. Boot counting/trial state is set up for health-gated rollback.
5. A release is marked good only after defined OS, platform and OVOS readiness checks pass.
6. Failed health checks, failed boots, interrupted transfers or invalid Verity linkage leave the previous known-good cohort bootable.
7. Anti-rollback is a separate security policy. A/B rollback protects against a bad update but does not alone prevent a validly signed downgrade.

Keep the exact `usrhash=` value embedded in a UKI bound to the matching `/usr` Verity root. Validate `mount.usr=dissect`, discoverable partition selection, UUID propagation and `@u` filename handling with both `usr` slots present. The actual boot-health mechanism must handle a system that hangs or remains running after a failed health check; a simple `After=` relationship is not a success gate. A watchdog or controlled reboot path and the boot counter must be tested together.

C2/C3 independent Runtime/Portable Service/sysext/confext activation and rollback remain separate implementation work. Do not let those details delay proving the base Host cohort.

## 6. D1 — audio profiles and optional host add-ons

Keep the machine-profile-driven systemd generator as the sole policy owner for selecting `audio` versus `chat-only` profiles and for masking/activating PipeWire/WirePlumber units. Do not encode profile selection as “whichever confext currently overlays `/etc`.”

Use host add-ons only for genuine machine-specific components:

- **sysext:** additional driver, binary or library content in host `/usr` or `/opt`, reviewed as privileged host code;
- **confext:** matching host `/etc` configuration, reviewed as privileged configuration.

Add-ons need declared Host compatibility, hardware-profile IDs, path-collision review, signed digest/Verity policy, update/rollback metadata and negative tests. The standard Host remains minimal and profile-driven. sysext/confext do not create a Portable Service sandbox.

## 7. Older research incorporated and superseded

The September 2026 source research was reconciled into the current architecture. Durable findings remain useful; earlier implementation statuses and proposals do not override the October 2026 decisions.

| Source research | Durable information retained | Historical or superseded material |
|---|---|---|
| `OVOS-Architecture-Research-Baseline-v3.3.md` | UEFI/EDK2 as a first-class boot component; machine-ID and `/var` identity issue; initrd identity handoff tests; Runtime ABI and Buildroot→mkosi contracts | Earlier Runtime representation and candidate ordering superseded by raw EROFS + Verity and the accepted layer model. |
| `OVOS-Architecture-GAP-Analysis-v3.3-Implementation-Baseline.md` | Cross-layer interfaces and repeatable artifact, boot, `/var`, Runtime ABI, sysupdate and trust tests | September status statements about missing EDK2, `/var`, `/home` or scripts must not override later evidence. |
| `OVOS-systemd-immutable-service-architecture-research.md` | Portable Services over nspawn as the preferred daemon migration direction; layer reuse; separate models for services, skills, models and hardware firmware | Old “Layer 4 = confext, Layer 5 = state” numbering is superseded; confext is orthogonal to Layer 4. |
| `OVOS-systemd-security-profiles-plan.md` | Per-unit profiles; in-process core/PHAL plugins inherit parent privileges; runtime installers are a security risk; syscall/resource/device/network matrix | Exact directives remain per-service candidates; current [`SYSTEMD-SERVICE-HARDENING.md`](SYSTEMD-SERVICE-HARDENING.md) governs hardening policy. |
| `OVOS-hardware-abstraction-plan.md` | Versioned profile schema, stable logical IDs, hardware identification hierarchy, `/usr/lib/ovos/hardware`, `/etc/ovos/hardware`, `/var/lib/ovos/hardware`, `/run/ovos/hardware`, inheritance/readiness/hotplug | Example RPi4/kernel/hardware matrix values are historical samples, not a current supported-hardware declaration. |
| `OVOS-architecture-package-minimisation.md` | One provider per capability; staged BusyBox removal; uutils is not a shell; build/runtime separation; package-audit candidates | Proposed removals require current Buildroot dependency and rootfs evidence. |
| `OVOS-Userspace-Performance-Memory-Safety-Research-2026.md` | Cortex-A72 builds; O2 baseline and selective LTO/PGO/BOLT; C/C++ hardening; Rust for suitable low-level OS components; allocator/memory-safety evidence | No global `-O3`, allocator or compiler change solely from upstream marketing results. |
| `OVOS-Userspace-Source-Changes-2026.md` | Candidate Buildroot/br2-external organization; native Buildroot controls; ELF auditing and benchmark ideas | Proposed recipes/fragments must be revalidated against current Buildroot APIs, paths and flags. |
| `OVOS-Userspace-Benchmark-Matrix-2026.md` | Startup/RSS/page-fault/syscall/I/O and p95/p99 dimensions; audio/wake and hardening checks | Generic microbenchmarks do not replace realistic workloads on physical RPi4. |
| `OVOS-Linux-7.3-PREEMPT-RT-Resource-Management-Plan.md` | Cgroup v2 classes, RT bandwidth safety, memory.min/low/high/max, PSI/systemd-oomd, watchdogs, wake path and fault-injection contracts | Numeric defaults and branch observations remain proposals until the active kernel/UKI and physical hardware prove them. |

## 8. Implementation order and acceptance gates

### Phase 1 — prove the artifact chain

- [ ] Pin Buildroot, mkosi, systemd/systemd-repart/systemd-sysupdate commits and record exact versions in build manifests.
- [ ] Add an independent Layer 2 `ovos_runtime_defconfig` and output root without modifying Layer 1 output.
- [ ] Build one raw Runtime EROFS + Verity image using the selected mkosi/repart path; verify metadata and image policy with the pinned tools.
- [ ] Build one Layer 3 Portable Service extension (messagebus is a useful low-dependency representative) and prove composition on target systemd.
- [ ] Generate package, filesystem, ABI, SBOM and provenance manifests.

### Phase 2 — resolve and prove the seed lifecycle

- [ ] Design and explicitly accept the secure acquisition/population method for the already-created `OVOS-SEED` partition. Network acquisition and verified recovery media remain candidates until a decision is recorded.
- [ ] Define the release manifest, signer trust, artifact identity/compatibility fields and target-side fail-closed verification.
- [ ] Prove population of the existing partition, validation after reboot, interrupted-acquisition retry and invalid-seed replacement/recovery. Do not rely on `CopyFiles=` to refresh an existing filesystem.
- [ ] Order seed installation after persistent root, `/var` subvolume and machine-ID validation; do not assume `/var` is a separate or already-unlocked filesystem.
- [ ] Add local-source sysupdate transfer definitions only if a local-source path is explicitly selected, with independent manifest verification because `Verify=` does not authenticate local directories.
- [ ] Test idempotence, disk-full, interrupted transfer, incompatible seed, factory reset and offline recovery.

### Phase 3 — prove base A/B OS updates

- [ ] Define matched version identifiers for UKI, `/usr` and Verity; prove each boot entry targets one matching cohort.
- [ ] Install to inactive slots, verify artifacts before selection, use boot counting and mark good only after readiness checks.
- [ ] Fault-inject corrupt UKI, wrong root/Verity hash, failed first boot, interrupted transfer and downgrade.

### Phase 4 — prove Layer 4 strategy

- [ ] Freeze a skill manifest schema and disable runtime pip/uv/Git installers in production.
- [ ] Build one trusted/in-process skill bundle and one separate-process skill image from a fixed constraints/lock revision.
- [ ] Verify Portable Service unit and `extension-release` requirements against systemd v262.
- [ ] Measure RSS/startup/messagebus readiness, dependency conflicts, service restart, permissions, network exposure and state migration.
- [ ] Choose the default mode per hardware/resource profile while retaining explicit trust classes.
- [ ] Decide component versus feature release grouping and prove independent rollback before supporting broad optional skill catalogs.

### Phase 5 — host add-ons and full integration

- [ ] Keep the audio profile generator authoritative while testing one machine-specific sysext and one confext only where there is a real driver/configuration use case.
- [ ] Test add-on compatibility, path overlaps, Verity/signature policy, profile interactions and rollback.
- [ ] Integrate hardware readiness and logical capability checks into service health acceptance.
- [ ] Execute performance/memory, security negative-test, long-duration and recovery gates from the canonical roadmap, performance and security documents.

## 9. External references

- systemd Portable Services: https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md
- `portablectl` (systemd 262): https://www.freedesktop.org/software/systemd/man/262/portablectl.html
- `updatectl` (systemd 262): https://www.freedesktop.org/software/systemd/man/262/updatectl.html
- `systemd-sysupdate`: https://www.freedesktop.org/software/systemd/man/latest/systemd-sysupdate.html
- `sysupdate.d` transfer files: https://www.freedesktop.org/software/systemd/man/latest/sysupdate.d.html
- Optional features (systemd 262): https://www.freedesktop.org/software/systemd/man/262/sysupdate.features.html
- Independent components (systemd 262): https://www.freedesktop.org/software/systemd/man/262/sysupdate.components.html
- sysext: https://www.freedesktop.org/software/systemd/man/262/systemd-sysext.html
- confext: https://www.freedesktop.org/software/systemd/man/262/systemd-confext.html
- mkosi custom repart PR #4484: https://github.com/systemd/mkosi/pull/4484
- systemd/ParticleOS: https://github.com/systemd/particleos
- TeamSBC update operations: https://handbook.teamsbc.org/maintenance/makalu/updating.html
- TeamSBC application installation: https://handbook.teamsbc.org/maintenance/makalu/installing-applications.html
- OVOS Docker repository: https://github.com/OpenVoiceOS/ovos-docker
- OVOS Docker skills documentation: https://openvoiceos.github.io/ovos-docker/getting-started/docker/installation/skills/
- OVOS Docker engine documentation: https://openvoiceos.github.io/ovos-docker/getting-started/docker/prerequisites/engine/
- OVOS skill-installer technical reference: https://openvoiceos.github.io/beta-technical-manual/skill-installer/


## AstrOS comparison — feature/component and image trust refinement

AstrOS demonstrates sysupdate features for optional Host extensions and separate sysext/confext artifacts. This is useful only for optional Host functionality that intentionally tracks a Host release; it does not replace OVOS Portable Services or Layer 4 artifact boundaries.

- [ ] Prototype one justified optional Host add-on using a sysupdate feature and signed sysext/confext image.
- [ ] Verify exact systemd 262 component/feature semantics and update/rollback behavior.
- [ ] Enforce image-policy and authenticity checks for Runtime, Portable Service and extension images independently; a signed Host UKI does not authenticate unrelated images on another partition.
- [ ] Keep independently versioned Runtime/services as components only where compatibility and activation policy are proven; use features for lock-step Host add-ons.

See [ASTROS-COMPARATIVE-RESEARCH.md](ASTROS-COMPARATIVE-RESEARCH.md). Existing Layer 1–4 decisions remain unchanged.
