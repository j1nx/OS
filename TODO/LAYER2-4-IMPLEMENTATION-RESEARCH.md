# OVOS Layer 2–4, systemd image lifecycle and A/B update research

**Review date:** 2026-10-20  
**Status:** A2, B2, C1 and D1 accepted by the project owner; C2/C3 deferred; E2 is the preferred direction but the execution model remains under research.  
**Target:** Raspberry Pi 4 / BCM2711, aarch64/Cortex-A72; Buildroot + br2-external → mkosi/systemd-repart → systemd 262 development track.  
**Canonical companion files:** `ARCHITECTURE.md`, `README.md`, `ROADMAP.md`, `SECURITY.md`, `SYSTEMD-SERVICE-HARDENING.md`, `PERFORMANCE.md`, `ENCRYPTION.md`, `COMPRESSION.md`.

---

## 1. Decisions received from the project owner

| Decision point | Project decision | State carried into this research |
|---|---|---|
| A — artifact format | **A2: raw image with EROFS + Verity** | Accepted direction. No directory-backed production fallback. The exact mkosi/repart and systemd image policy still need proof. |
| B — first-boot seeds | **B2: `systemd-sysupdate` is the seed installer**; do not put artefacts under immutable `/usr/share/factory` | Accepted. A versioned boot-side `ovos-artifacts/` source is a candidate, subject to partition sizing, local-source authenticity and factory-reset design. |
| C1 — Host updates | Update UKI and matching immutable `/usr`/Verity together, with A/B instances of UKI as well as `/usr` | Accepted for the initial release cohort. Need prove slot/root/Verity pairing and boot-health rollback. |
| C2/C3 — Runtime/service/extension updates | Agreed in principle; detail later | Deferred. Do not freeze component/feature and activation policy in this pass. |
| D — audio profiles | **D1: machine-profile-driven generator stays authoritative** | Accepted. Sysext/confext may supply machine-specific host additions but do not replace profile selection. |
| E — skills/plugins | Owner is leaning to **E2: independently versioned skill/plugin artefacts** and supplied `ovos-docker` as additional context | E2 is the preferred distribution direction. The in-process vs separate-process execution choice is not yet frozen; this review recommends preserving both with explicit trust/resource policy. |

## 2. Research summary: what the existing Docker design teaches us

### 2.1 Files inspected in the upstream repository

The publicly accessible `OpenVoiceOS/ovos-docker` `dev` branch was inspected on 2026-10-20 through the repository README, `docker-bake.hcl`, `base/Dockerfile`, `core/Dockerfile`, `skills/skill-base/Dockerfile`, representative `skills/skill-weather/Dockerfile`, `skills/skill-homeassistant/Dockerfile` and `skills/skill-hello-world/Dockerfile`, `skills/skill-fallback-unknown/Dockerfile`, `skills/skill-base/files/entrypoint.sh`, `skills/skill-base/files/skill-id.sh`, `scripts/bake.sh`, `contract.yml`, and the official skill/engine documentation. A direct `git clone` was not possible in this execution environment because DNS/network access from the container failed; the review used current public raw-source and rendered GitHub pages instead. This is an explicit limitation, not a claim of local checkout/test.

Relevant sources:

- Repository and current design overview: https://github.com/OpenVoiceOS/ovos-docker
- Build graph and `SKILLS` target list: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/docker-bake.hcl
- Common Python base: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/base/Dockerfile
- Common skill base: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/skills/skill-base/Dockerfile
- Skill example: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/skills/skill-weather/Dockerfile
- Skill image launcher metadata: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/skills/skill-base/files/skill-id.sh
- Build automation: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/scripts/bake.sh
- Published Compose contract: https://github.com/OpenVoiceOS/ovos-docker/blob/dev/contract.yml
- Skills installation trade-offs: https://openvoiceos.github.io/ovos-docker/getting-started/docker/installation/skills/
- Docker/Podman build/runtime prerequisites: https://openvoiceos.github.io/ovos-docker/getting-started/docker/prerequisites/engine/

The `dev` branch is a moving reference; an implementation issue must record the inspected commit SHA and re-check files at the time of implementation. The user explicitly stated that the old Docker design is not the source of truth.

### 2.2 The current build graph

`docker-bake.hcl` models the following shared layer graph:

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

Buildx Bake owns dependency wiring, target grouping, platform selection, shared build cache and publication. Direct `docker build` is explicitly unsupported in the repository docs because the Bake target contexts wire the base images. The graph is a good build-time dependency-ownership model, but OCI layers do not mean that the new systemd image storage will automatically deduplicate identical raw image contents. The Layer 2–4 target must test real artifact size, storage reuse and pull/install behaviour.

### 2.3 What the skill images actually do

The skill base derives from `ovos-base`, installs the constrained OVOS core/skill launcher dependency set, related skill runtime packages and shared launcher scripts, and conditionally handles native dependencies for channel-dependent Padatious versions. If native build tools are needed (for example SWIG/build-essential in the old dependency path), they are installed and purged in the same image build so they do not remain in the final image.

Each skill Dockerfile installs a specific package such as `ovos-skill-weather`, `skill-homeassistant`, or `ovos-skill-hello-world`; asks `ovos-skill-id --save` to resolve exactly one registered skill ID at build time; and starts `ovos-skill-launcher <skill-id>`. The health check uses the registered ID to query skill readiness. The recorded ID may differ by release channel, so it should not be hardcoded independent of the resolved package set.

The `skill-base` shared layer includes skill-launcher/runtime dependencies but is not the same product as the current proposed Layer 2 minimal Python/native Runtime. The service-root layout, shared dependency set and final extension-unit requirements must be experimentally adapted, not copied file-for-file.

### 2.4 Critical behavior choices from the official docs

The Docker documentation describes two skill modes:

1. **In-core installation** through `skills.list`. This is simple, and the docs specifically recommend it for slow hardware such as Raspberry Pi 3B+ to reduce memory use. Trade-offs are a larger core Python environment, possible dependency conflicts, slower core startup and weaker isolation. If the core container is replaced, skills are re-installed from this list.
2. **A standalone skill container per skill**, described as the recommended general method. This isolates each skill's dependencies and restart/update lifecycle, but adds memory/resource overhead and requires one image for each skill. Skills re-register with core when it restarts.

The immutable design should preserve the trade-off while improving supply-chain and runtime immutability. It must not interpret “one Layer 4 artifact per skill” as “every skill must run in its own process,” nor interpret “separate artifact” as “automatically isolated.”

### 2.5 Reproducibility and supply-chain lessons to keep

The inspected repository uses a digest-pinned Python base and a digest-pinned `uv` binary; adds image source/version/revision/constraints-ref labels; supports release channels and a constraints repository; builds multi-architecture images; emits SBOM and provenance attestations; signs published images; uses date-stamped channel tags for rollbacks; runs target smoke checks and vulnerability scans; and tracks per-channel state including image digests, constraints commit and installed packages. `OVOS_RELEASES_REF` can be a commit SHA for reproducible builds.

Not every Docker control maps directly onto systemd, but the underlying policy does: immutable source references, resolved package inventory, build provenance/SBOM, artifact digest and signature, target ABI, release channel, health checks and rollback identity must accompany each Layer 2/3/4 artefact. Channel constraints are compatibility ranges, not necessarily a complete lock; for release reproducibility, retain a resolved lock/frozen package set in addition to the constraints revision.

The Docker base also has performance candidates: compile bytecode during build, prevent code-path bytecode writes at runtime, use `PYTHONUNBUFFERED`, and set `MALLOC_ARENA_MAX=2` to reduce glibc arena growth for threaded services. These are **benchmark candidates only** for the Cortex-A72 Buildroot Runtime, not adopted settings. Native dependencies installed through Debian `apt` or wheels built inside these Dockerfiles must be remapped to Buildroot packages/target-compatible wheels and the Runtime ABI, not carried forward as assumptions.

## 3. Recommendation for Layer 4 (E2 refined)

### 3.1 Define Layer 4 as an artifact/distribution class

Layer 4 should contain independently identifiable application add-ons: skills, skill bundles where useful, selected plugins and models/data. Each artefact can have its own source, version, dependency manifest, compatibility range, signature and rollback policy. That is the valuable E2 outcome.

Layer 4 does not prescribe one uniform execution model. Keep two supported delivery modes until benchmark evidence can retire one:

- **Trusted in-process mode:** known-good skills bundled/attached to the `ovos-core` environment. Such code inherits `ovos-core`'s permissions. It is a memory-oriented mode, not an untrusted-code sandbox.
- **Separate-process mode:** selected skills run with their own launcher and systemd service/Portable Service root. This can provide separate dependency resolution, resource boundaries, per-skill restart and narrower privileges. It costs more memory and should be used where the extra boundary is useful.

Do not build a third mutable production mode in which skills run `pip`/`uv`/Git against the active immutable Runtime. Keep runtime package installation disabled in the production `ovos-core`, matching the current security architecture. For developer builds, any live installation path must be isolated, opt-in and clearly outside the immutable production policy.

### 3.2 Portable Service constraints and raw EROFS + Verity format gate

The systemd Portable Services documentation supports layered images: an upper extension image is applied through OverlayFS to a base Runtime root. The base image must provide `os-release`; each upper extension must provide matching `extension-release` metadata and at least one matching service unit, following Portable Service naming/compatibility rules. Each layer can be a directory, Btrfs subvolume or raw image, but the exact image representation must be validated on the pinned systemd build.

**Important format nuance:** the systemd 262 `portablectl(8)` page describes raw Portable Service images as disk images with MBR/GPT partition tables and Linux filesystem partitions, while the upstream `PORTABLE_SERVICES.md` prose also describes a raw image containing a single “naked” filesystem. Because OVOS has explicitly selected EROFS + Verity, do not resolve this documentation difference by assuming that a naked EROFS `.raw` file is sufficient. The first candidate should be a systemd-recognized GPT DDI whose data filesystem and matching Verity/authentication partitions follow the relevant Discoverable Partitions and image-policy rules. Confirm the exact required partition types, Verity metadata/signature arrangement, and acceptance by `systemd-dissect`, `portablectl attach --image-policy=…` (where supported), and the service-manager runtime before freezing the format. If the pinned v262 implementation accepts a naked EROFS image with an external Verity arrangement, capture the exact tested layout and the trust path as evidence rather than assuming it.

This presents another architecture test: an independent skill extension is not necessarily just a Python package filesystem fragment. If it is attached as a Portable Service extension, the image/unit metadata has to satisfy systemd's service model. For a process-isolated skill, the upper extension image should contain its actual skill-launcher service unit with matching naming. For a trusted in-process skill, the package must be delivered into the core execution environment through an explicitly supported immutable composition/install mechanism; do not assume an arbitrary unit-less extension image can be stacked onto the core service without testing the v262 implementation.

Potential clean model to prototype:

```text
Layer 2 Runtime (Python + common native dependencies, raw EROFS+Verity)
    |
    +-- Layer 3 Portable Services: messagebus / core / listener / audio / PHAL / GUI
    |
    +-- Selected Layer 4 Portable Services: per-skill launcher + skill package
    |
    +-- Trusted Layer 4 skill bundle: versioned package set activated with core, not advertised as isolated
```

The precise image-root composition and whether a separate common `ovos-skill-runtime` is needed depend on systemd v262's extension/unit requirements and measured storage/memory. Prototype a single representative skill before designing all skill targets.

### 3.3 Skill artefact metadata

Require a manifest with: stable artefact and skill IDs; image/package version; source repo and commit; resolved Python packages and transitive dependencies; runtime/ABI version; Python major/minor and SOABI; supported CPU/architecture; OVOS skill API/launcher compatibility; required sockets/messagebus topics; allowed network destinations; device/hardware capabilities; config/credentials needed; persistent state directory and schema migration; health/readiness probe; digests/signature; SBOM/provenance; license; release channel; update component/feature; rollback constraints.

Hardware capability requests should be declarative and verified against the shared hardware-profile/capability layer. For instance a camera skill should not inherit broad access to camera devices if no camera capability is provisioned. Skills that need secrets should receive narrow systemd credentials/approved per-skill secrets, not read arbitrary files in `/home` or other service state.

### 3.4 sysupdate mapping for skills and extensions

Current systemd-262 docs distinguish:

- **Components:** separate self-contained install/update versions, suitable for Portable Service images and other artefacts with their own release cadence.
- **Optional features:** a set of transfers updated in lock-step with the target/host release.

Initial guidance:

- Host UKI + `/usr` + matching Verity: same default update cohort (C1), not an independently enabled component.
- A host add-on that must match a specific Host ABI: feature/transfer cohort that updates in lock-step, or explicit compatibility guard if independent installation is later shown safe.
- Runtime, independently versioned Portable Service, and selected independently versioned skill artefacts: investigate components, but commit only after systemd v262 prototype confirms the control flow and rollback semantics.
- Optional skill bundles tied to a release: feature if they are deliberately lock-step; separate component only if they can be independently versioned and validated.

`updatectl` is the client interface for the `systemd-sysupdated.service` update service (`list`, `check`, `update`, `vacuum`, `features`, enable/disable feature). Transfer definition files specify sources, target paths, versions, retention and boot counting. Do not treat `updatectl` alone as the definition of how or where payloads land.

## 4. Decision B2: seed installer and boot-side artifact source

### 4.1 First boot

Do not place Runtime/service/skill seed payloads in `/usr/share/factory`; it is part of immutable `/usr` and every seed would permanently increase the host image. Instead, B2 is accepted: use `systemd-sysupdate` as the first-boot installer after `/var` is correctly mounted/unlocked and its machine-ID/DDI identity is verified.

Proposed layout for investigation:

```text
BOOT-side source (candidate, not final layout):
  /boot/ovos-artifacts/
    SHA256SUMS or OVOS release manifest
    OVOS release manifest signature
    ovos-runtime_<version>.raw
    ovos-messagebus_<version>.raw
    ovos-core_<version>.raw
    ... only mandatory initial artefacts ...

Encrypted persistent destination:
  /var/lib/portables/
  /var/lib/ovos/extension-store/
  /var/lib/ovos/confext-store/
  (only selected active images are exposed under /var/lib/extensions/ and /var/lib/confexts/)
  /var/lib/systemd/sysupdate/    # sysupdate bookkeeping under the versioned systemd implementation
```

This is a proposed logical layout; exact names and target path policy must be designed from the active `.transfer` contracts, not hard-coded from this sketch. Do not seed every optional skill/model by default: seed the minimum set required for a usable base appliance, then acquire optional artifacts on demand when the update policy is in place.

### 4.2 Critical local-source integrity nuance

`systemd-sysupdate` supports local source paths and versioned source match patterns. However, its `Verify=` directive authenticates the signed `SHA256SUMS` manifest for remote `url-file`/`url-tar` sources; it does not cryptographically verify local source directories. Therefore a `/boot/ovos-artifacts` source requires a separate signed manifest verifier (or a remote signed-source workflow). The verifier must fail closed before sysupdate installation if the signature, digest, artifact identity or platform/ABI declaration is invalid.

Do not assume a signed UKI authenticates sibling artefact files on the ESP. The UKI signature protects the UKI; every local raw image source must have a verified trust path of its own.

### 4.3 BOOT sizing and reset policy

The “boot drive” must be defined precisely. If `BOOT` means the FAT ESP, do not commit the design until it is sized for both A/B UKIs plus mandatory seed images and tested for its filesystem constraints and update operations. Raw Runtime/Service images may be large and the ESP is also a recovery-critical boot path; a dedicated seed/XBOOTLDR partition or online first install may be more appropriate if sizing tests show pressure.

During first boot, source and target copies coexist and sysupdate may need temporary staging. A/B installed Runtime/service versions take additional persistent space. Build a size budget with at least:

- current and candidate UKIs;
- active and candidate `/usr` EROFS + Verity pairs;
- seed raw images;
- active/rollback Runtime and service images;
- optional enabled feature/component images;
- temporary update space and reserved free space for recovery.

Do not automatically delete seeds after install. Retaining them makes factory reset/offline recovery feasible but consumes boot storage. If later cleanup is chosen, factory reset must have a supported way to restore the required seed artefacts (from network or external recovery media). Preserve a source manifest and seed version history to avoid restoring obsolete or incompatible code.

## 5. Decision C1: UKI + immutable `/usr` together in A/B

The first production Host updater should install the UKI and its corresponding immutable `/usr` + Verity artefacts as one versioned cohort. The `systemd-sysupdate` documentation includes an image-based update example where root, matching Verity and UKI are declared as separate transfer carrying a common OS version; UKI transfers can use boot counting (`TriesLeft`/`TriesDone`) and `InstancesMax=2`.

For OVOS, this must be adapted to the project's actual repart partition type and layout. Required invariants:

1. Every UKI selects its corresponding `/usr`/Verity slot; it cannot boot an arbitrary mix.
2. The running Host release remains protected during update (for example via the equivalent of `ProtectVersion=%A` where compatible with the actual definitions).
3. UKI boot entry/trial count is set up for health-check rollback.
4. Mark a boot good only after the defined OS + platform + OVOS readiness checks pass.
5. Failed health check, failed boot, interrupted install or invalid Verity linkage must leave the previous known-good set bootable.
6. A/B protects from bad releases but does not alone prevent a validly signed downgrade; anti-rollback policy is its own open security decision.

C2/C3—independent Runtime/Portable Service/sysext/confext activation and rollback—remain subsequent decisions. Do not let their design delay proving the base Host cohort.

## 6. Decision D1: audio profile generator and host add-ons

Keep the current machine-profile-driven systemd generator as the sole policy owner for choosing `audio` versus `chat-only` profiles and for masking/activating relevant PipeWire/WirePlumber units. Do not encode profile selection as “whichever confext currently overlays `/etc`.”

Use host addons only for genuine machine-specific components:

- **sysext:** additional driver/binary/library or host `/usr`/`/opt` content that is reviewed as privileged host code;
- **confext:** matching host `/etc` configuration as a privileged configuration artifact.

Add-ons need a declared Host compatibility level, hardware-profile ID(s), path-collision review, signed digest/Verity policy, and update/rollback plan. The standard Host remains minimal and profile-driven. They do not create a Portable Service sandbox.

## 7. Merge of older source Markdown

The newly attached September 2026 research files were reviewed against the October 20 canonical Markdown:

| Older attachment | Durable information retained/merged | Material treated as historic, experimental or superseded |
|---|---|---|
| `OVOS-Architecture-Research-Baseline-v3.3.md` | UEFI/EDK2 as a first-class boot component; machine-id→`/var` DDI issue; initrd ID handoff tests; Runtime ABI and Buildroot→mkosi contracts | Earlier Runtime representation and candidate ordering; current Raw EROFS+Verity and Layer 2/3 decisions supersede “open format” |
| `OVOS-Architecture-GAP-Analysis-v3.3-Implementation-Baseline.md` | Critical cross-layer interfaces; need for repeatable artifact, boot, `/var`, Runtime ABI, sysupdate and trust acceptance tests | Exact Sep 12 repository status (e.g. statements that EDK2, `/var`, `/home` or scripts are absent) must not override newer Oct 20 evidence |
| `OVOS-systemd-immutable-service-architecture-research.md` | Portable Service over nspawn as the preferred daemon migration; layer reuse; separate models for services, skills, models and hardware firmware; update and ABI contracts | Its “Layer 4 = confext, Layer 5 = state” numbering is superseded by the new Layer 4 skill/application-artifact concept; confext remains orthogonal |
| `OVOS-systemd-security-profiles-plan.md` | Per-unit security profiles; core and PHAL in-process plugins inherit parent privileges; runtime installers are a security risk; syscall/resource/device/network test matrix | Suggested exact directives remain per-service candidates, not blanket profiles; current hardening document controls production values |
| `OVOS-hardware-abstraction-plan.md` | Versioned profile schema; stable logical IDs; hardware identification hierarchy; locations `/usr/lib/ovos/hardware`, `/etc/ovos/hardware`, `/var/lib/ovos/hardware`, `/run/ovos/hardware`; inheritance; readiness states; hotplug and hardware matrix | Example RPi4/kernel/hardware matrix values are historical samples, not declarations of current supported hardware |
| `OVOS-architecture-package-minimisation.md` | One provider per capability; staged BusyBox removal; uutils is not a shell; runtime/build-tool separation; package audit candidates | Proposed removals are not automatic: keep candidates until actual Buildroot config, dependency graph and final rootfs tests support them |
| `OVOS-Userspace-Performance-Memory-Safety-Research-2026.md` | Cortex-A72-specific builds; O2 baseline and selective LTO/PGO/BOLT; C/C++ hardening; Rust-first for suitable new OS components; allocator and memory-safety evidence | Industry results and package candidates remain dated research; no global `-O3`, allocator or compiler switch solely from upstream marketing results |
| `OVOS-Userspace-Source-Changes-2026.md` | Candidate Buildroot/br2-external organization; use native Buildroot controls; source-level ELF auditing and benchmark script concepts | Proposed recipes/fragments are not blindly copied; paths, package APIs, current Buildroot support and exact flags must be revalidated |
| `OVOS-Userspace-Benchmark-Matrix-2026.md` | Startup/RSS/page-fault/syscall/I/O and p95/p99 measurement dimensions; audio/wake and hardening checks | Generic microbenchmarks do not substitute for real OVOS workloads on the actual RPi4 |
| `OVOS-Linux-7.3-PREEMPT-RT-Resource-Management-Plan.md` | Cgroup v2 resource classes, RT bandwidth safety, memory.min/low/high/max, PSI/systemd-oomd, watchdogs, long-idle/wake path and fault-injection contracts | Numeric defaults, source-branch observations and claims not verified on the current merged config remain proposed until the active kernel/UKI and physical hardware prove them |

The canonical files were updated from these findings. The older files are retained unchanged as historical evidence; do not use them as the live implementation-status source without reconciling them to the 2026-10-20 canonical architecture.

## 8. Implementation order and acceptance gates

### Phase 1 — prove the artifact chain

- [ ] Pin Buildroot, mkosi, systemd/systemd-repart/systemd-sysupdate commits and record exact versions in manifests.
- [ ] Add independent Layer 2 `ovos_runtime_defconfig` and output root, without modifying Layer 1 output.
- [ ] Build one raw Runtime EROFS+Verity image through the selected mkosi/repart path; verify metadata and image policy with the pinned systemd tools.
- [ ] Build one Layer 3 Portable Service extension (recommend messagebus or another low-dependency representative service) and prove composition on target systemd.
- [ ] Generate package, filesystem, ABI, SBOM and provenance manifests.

### Phase 2 — prove first boot and local seed trust

- [ ] Finalise seed partition choice after estimating Runtime/service raw image sizes and A/B UKI needs.
- [ ] Implement a signed manifest and target-side verification step for local seeds.
- [ ] Add sysupdate definitions for local-source install to `/var/lib/portables/` etc.; test on empty and pre-populated encrypted `/var`.
- [ ] Ensure the first-boot service is ordered after `/var` validation/unlock and before portable image activation.
- [ ] Test idempotence, interrupted update, disk-full and factory-reset/reseed.

### Phase 3 — prove base A/B OS updates

- [ ] Define matched version identifiers for UKI, `/usr` and Verity; prove that each boot entry targets one matching cohort.
- [ ] Install to inactive slots, verify artefacts before selection, use boot counting and mark good only after readiness checks.
- [ ] Fault-inject corrupt UKI, wrong root/Verity hash, failed first boot, interrupted transfer and downgrade.

### Phase 4 — prove Layer 4 strategy

- [ ] Freeze a skill manifest schema and disable runtime pip/uv/Git installers in production.
- [ ] Build one trusted/in-process skill bundle and one separate-process skill image from a fixed constraints/lock revision.
- [ ] Verify portable service unit and `extension-release` requirements for a skill image against systemd v262.
- [ ] Measure RSS/startup/messagebus readiness, dependency conflicts, service restart, permissions, network exposure and state migration.
- [ ] Choose the default mode per hardware/resource profile; keep explicit trust classes.
- [ ] Decide component vs feature release grouping and prove independent rollback before supporting wide optional skill catalogs.

### Phase 5 — host addons and full integration

- [ ] Keep audio profile generator authoritative while testing one machine-specific sysext and one confext only when there is a real driver/configuration use case.
- [ ] Test host add-on compatibility, path overlaps, Verity/signature policy, profile interactions and rollback.
- [ ] Merge hardware readiness and logical capability checks into service health acceptance.
- [ ] Execute performance/memory, security negative-tests, long-duration and recovery gates from the current ROADMAP/PERFORMANCE/SECURITY.

## 9. External references

- systemd Portable Services: https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md
- `portablectl` (systemd 262): https://www.freedesktop.org/software/systemd/man/262/portablectl.html
- `updatectl` (systemd 262): https://www.freedesktop.org/software/systemd/man/262/updatectl.html
- `systemd-sysupdate` (latest): https://www.freedesktop.org/software/systemd/man/latest/systemd-sysupdate.html
- `sysupdate.d` transfer files (latest): https://www.freedesktop.org/software/systemd/man/latest/sysupdate.d.html
- optional features (systemd 262): https://www.freedesktop.org/software/systemd/man/262/sysupdate.features.html
- independent components (systemd 262): https://www.freedesktop.org/software/systemd/man/262/sysupdate.components.html
- sysext: https://www.freedesktop.org/software/systemd/man/262/systemd-sysext.html
- confext: https://www.freedesktop.org/software/systemd/man/262/systemd-confext.html
- mkosi custom repart PR #4484: https://github.com/systemd/mkosi/pull/4484
- systemd/particleos: https://github.com/systemd/particleos
- TeamSBC update operations: https://handbook.teamsbc.org/maintenance/makalu/updating.html
- TeamSBC application installation: https://handbook.teamsbc.org/maintenance/makalu/installing-applications.html
- OVOS Docker repository: https://github.com/OpenVoiceOS/ovos-docker
- OVOS Docker skills docs: https://openvoiceos.github.io/ovos-docker/getting-started/docker/installation/skills/
- OVOS Docker engine docs: https://openvoiceos.github.io/ovos-docker/getting-started/docker/prerequisites/engine/
- OVOS skill installer technical reference (for the legacy/runtime mutation risk): https://openvoiceos.github.io/beta-technical-manual/skill-installer/



## 8. Concrete image/update chain — 2026-10-20 continuation

The Host A/B and first-boot update design is now laid out in [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md). The factory image supplies ESP, XBOOTLDR, `OVOS-SEED`, populated `usr-A` and `usr-verity-A`; first-boot `systemd-repart` creates the B slots and persistent state partitions before sysupdate is enabled. The design keeps the Host UKI, `usr`, `usr-verity` and optional `usr-verity-sig` in one sysupdate release cohort, uses XBOOTLDR for versioned boot-counted UKIs, and selects a dedicated read-only `OVOS-SEED` partition rather than storing large seed payloads in `/usr/share/factory` or permanently on ESP. The seed source/population timing still requires resolution; see the follow-up section.

A signed UKI must carry `usrhash=` for its matching `/usr`. Validate the exact `mount.usr=dissect`/`usrhash=` behavior against the pinned systemd 262 build with both `/usr` slots present. Source filenames for partition transfers must preserve partition UUID information (sysupdate `@u`) so the new data, Verity and signature slots remain paired. The source manifest/digests, image policy, boot-health gate and rollback are mandatory gates, not assumed features just because `.transfer` files exist.

The example transfer/repart bundle is deliberately marked as a template. It is not production-ready until Buildroot/mkosi/systemd versions, target labels, version names, partition UUIDs, boot mount behavior and failure paths have been validated on the final generated image.


## 9. Host image A/B and bootstrap chain — continuation 2026-10-20

The concrete GPT and update transaction design is maintained in [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md), with configuration templates under `ovos-image-update-examples/`. Key implementation rules:

- ESP `/efi` carries Raspberry Pi firmware/EDK2 and the minimal firmware boot chain; mkosi creates XBOOTLDR `/boot` for versioned/boot-counted UKIs and a separate read-only `OVOS-SEED` partition for minimum public bootstrap artefacts. The engineering recommendation is to factory-populate that one partition from an assembly-only input, but the proposal is not yet accepted because the user-confirmed baseline creates all other additional partitions at first boot. If that lifecycle rule is retained, the temporary ESP source under `/sysroot` is the alternate and must pass the 512 MiB capacity/order gate.
- Precreate A/B `/usr` EROFS slots and matching A/B `usr-verity` slots; the active UKI embeds the matching `usrhash=`. The simplest first prototype should omit `usr-verity-sig` unless the chosen image policy requires a separate signature partition.
- One sysupdate Host release version binds the `/usr`, Verity payload and UKI. The UKI transfer is alphabetically last so the boot entry is introduced only after the supporting payload transfers have been installed; this does not make the finalization of all resources a single global atomic rename.
- A signed release manifest is required to bind the UKI to the correct `/usr` Verity hash/UUIDs; the remote sysupdate `SHA256SUMS.gpg` mechanism authenticates individual downloads, but does not validate those cross-artifact semantics on its own.
- `/var` remains a first-boot identity/unlock gate. No seed installation is allowed until the intended encrypted `/var` is mounted and its machine-ID/DDI identity is validated. The existing M4 identity handoff blocker must be resolved before production acceptance.
- Keep each Runtime/service artifact's own version under sysupdate. A signed bootstrap manifest binds the first compatible set, while online components remain independently versioned. Store versioned sysext/confext candidates under private encrypted `/var/lib/ovos/*-store/` paths and expose only the chosen active image in the standard sysext/confext directory.
- Health-check failure must prevent boot blessing; simple service ordering with `After=` is not a success gate. Boot-counter fallback, a watchdog/controlled reboot, and the previous UKI's matching `/usr` must be tested together.


## Update implementation detail added 2026-10-20

Keep the Host `/usr` + matching Verity payload(s) + UKI as one common `@v` sysupdate cohort. Runtime, messagebus, core, and independently versioned hardware additions must use separate systemd-sysupdate components and separate transfer-definition directories because they have independent version strings. Use local seed-specific transfer overrides only after a signed bootstrap-manifest preflight; `Verify=yes` authenticates remote URL-source manifests, not local seed directories. See `IMAGE-UPDATE-CHAIN.md` and the companion `ovos-image-update-examples/` directory.


## Follow-up decision — factory partition and boot migration (2026-10-21)

The development-image baseline supplies the existing 512 MiB ESP plus populated `usr-A` + matching `usr-verity-A`; first-boot `systemd-repart`, using the complete definitions installed in immutable `/usr/lib/repart.d`, creates `usr-B`/`usr-verity-B`, `/var`, `/home` and other configured state partitions; XBOOTLDR is already present in the factory image. The selected `OVOS-SEED` source lifecycle remains an open decision. Enineering recommends adding it to build-time `mkosi.repart/` as the sole factory-populated partition, provided an assembly-only source can be passed without leaking into Host `/usr` or another partition; this is not accepted yet. If that exception is rejected, use the temporary ESP staging alternative only after its source-mount/capacity gates pass. XBOOTLDR is the `$BOOT` location for the initial and rolling UKIs; no temporary ESP UKI is required.

The `OVOS-SEED` destination is accepted, but the **source bytes and population timing are still a design gate**. Engineering recommends populating it from an assembly-only source in build-time `mkosi.repart/` as the one exception to the first-boot-created partition rule; prove that the source is excluded from `/usr` and any unrelated partition. If that exception is rejected, test a temporary ESP source mounted beneath `/sysroot` and `CopyFiles=/boot-seed-source/ovos-artifacts:/`, including the v262 repart invocation, mount namespace, 512 MiB ESP capacity and ordering. Avoid adding `--copy-source=` without need: it overrides the `CopyFiles` source root for all definitions in that repart invocation. A signed network/recovery seed is the alternative if local staging is infeasible. `CopyFiles=` only populates a newly created partition and needs the source bytes to exist when repart runs. Upstream references: [systemd-repart](https://www.freedesktop.org/software/systemd/man/latest/systemd-repart.html), [repart.d](https://freedesktop.org/software/systemd/man/latest/repart.d.html), [systemd-boot](https://freedesktop.org/software/systemd/man/latest/sd-boot.html).


## First-boot seed source: capacity and `CopyFiles=` gate (2026-10-21)

The dedicated `OVOS-SEED` GPT partition is the selected permanent seed store, but first-boot creation requires a source visible before `systemd-repart` creates it. The current engineering recommendation is to factory-populate `OVOS-SEED` from a separate assembly-only source as the one partition-lifecycle exception. This avoids the extra initrd ESP mount and avoids requiring the seed bundle to fit in the existing 512 MiB ESP; it remains a proposal, not an accepted change to the user's first-boot creation rule for the rest of the partitions. If strict first-boot creation is retained, temporarily stage the compressed seed bundle on the ESP, mount ESP read-only under `/sysroot/boot-seed-source` in initrd and populate the new partition through `CopyFiles=` using the `--root=/sysroot` source namespace. The ESP is not the permanent storage location and must not become `/boot/ovos-artifacts` in steady state.

`CopyFiles=` does not populate an existing partition; after successful partition creation, later seed-install attempts use the retained seed partition and do not refresh it from ESP. An invalid seed partition therefore needs a distinct recovery/replacement procedure. The ESP capacity gate is historical only; the selected design keeps seed payloads on `OVOS-SEED` and places the initial UKI on factory-created XBOOTLDR.
