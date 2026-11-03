# OpenVoiceOS Immutable OS — concrete image, first-boot and update chain

**Document type:** Architecture / implementation design proposal for a GitHub issue  
**Status:** DESIGN BASELINE — GPT/BOOT roles and OVOS-SEED destination selected on 2026-10-21; seed acquisition/population path and implementation acceptance remain open  
**Reviewed:** 2026-10-30  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Build chain:** Buildroot + br2-external → mkosi/systemd-repart → EROFS + dm-verity → signed UKI → EDK2/UEFI → systemd  
**Related documents:** README.md (project overview), DEVELOPMENT.md (technical implementation status), ARCHITECTURE.md, ROADMAP.md, SECURITY.md, ENCRYPTION.md, LAYER2-4-IMPLEMENTATION-RESEARCH.md

---

## 1. Objective and design decisions

This design turns the accepted architecture decisions into an implementable first draft:

- Layer 1 Host `/usr` remains immutable EROFS protected by dm-verity.
- The UKI and its matching `/usr` data/verity/signature artefacts are one versioned Host release cohort.
- The Host cohort uses two `/usr` slot sets and two versioned UKI files; the previous known-good generation remains available for rollback.
- The UKI that is booted carries the `usrhash=` matching the `/usr` slot for that release. The precise `mount.usr=dissect` and `usrhash=` behaviour with two discoverable `usr` partitions is a required systemd-262 prototype gate.
- The existing ESP remains 512 MiB and is retained for Raspberry Pi firmware/EDK2 and systemd-boot. XBOOTLDR is accepted as the final `$BOOT` location for versioned UKIs.
- mkosi creates XBOOTLDR and places the bootstrap/initial UKI there in the factory image. The ESP contains only the minimal firmware/EFI boot chain; no temporary ESP UKI is needed merely to bridge a missing XBOOTLDR.
- Large seed artefacts must not be bundled into the factory image, copied into immutable `/usr/share/factory`, or retained on ESP/XBOOTLDR. The `OVOS-SEED` GPT partition is part of the factory-image layout and is intended to be mounted read-only when it has been populated and validated. The bootstrap artifact payload is deliberately not included in the factory image; its approved acquisition/population path, signed-manifest verification, retry and recovery remain open. Do not assume `CopyFiles=` can repopulate an already-existing `OVOS-SEED` partition. XBOOTLDR is created by mkosi and holds the initial signed UKI; there is no temporary ESP UKI or XBOOTLDR migration step. First-boot `systemd-repart` creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, separate `/home` and other configured GPT state partitions. First-boot setup creates `/var` as a Btrfs subvolume inside root; `/var` is not a separate GPT partition. The seed content source must be resolved without moving payloads into immutable `/usr`, `/usr/share/factory`, ESP or XBOOTLDR.
- `systemd-sysupdate` is intended to install Portable Service images under `/var/lib/portables/` and store versioned sysext/confext images under private managed directories below `/var/lib/`. These paths are part of the persistent root filesystem, together with `/etc` and the `/var` subvolume. They are not protected by production root encryption until the unattended unlock/recovery gate passes. The default host extension discovery directories `/var/lib/extensions/` and `/var/lib/confexts/` should expose only the selected active image for each extension, not every retained version.
- Online Host updates use remote URL sources and signed `SHA256SUMS` verification. Local seed sources require a separate signed-manifest and digest verification step because `Verify=` does not authenticate local regular-file/directory sources.
- Runtime, Portable Service and host-addon files can be downloaded/installed independently later, but activating a new compatible combination is a separate transaction owned by an OVOS update coordinator. Because these resources have independent version namespaces, place them in separate `systemd-sysupdate` components; do not combine differently versioned Runtime/core/messagebus transfers in the default common-version Host target.

This remains a proposal until the partition layout and transfer definitions are tested against the exact Buildroot systemd commit (v262 development track), mkosi, systemd-repart, systemd-boot and EDK2 artefacts used by OVOS.

## 2. Critical upstream constraints

1. `systemd-sysupdate` updates resources that already have target slots. It does not create or delete GPT partitions. The factory image carries the populated `usr-A` and matching `usr-verity-A`; initrd `systemd-repart` creates `usr-B` and `usr-verity-B` on first boot from the immutable `/usr/lib/repart.d` definitions. Before any Host update is allowed, verify those B slots exist and have the correct fixed capacity and GPT types.
2. sysupdate treats multiple transfers with a common version as a release cohort. A Host update should therefore use one release version across `/usr`, Verity data, Verity signature and UKI transfers.
3. sysupdate's `@u` wildcard can carry a source artifact's partition UUID into a partition target. Retain the `@u` wildcard in the source filenames/patterns for verity-bound partitions; otherwise the target partition UUID may not match the UUID derived for the image's Verity root hash.
4. `PathRelativeTo=boot` resolves to the UAPI `$BOOT` partition: XBOOTLDR if one exists, otherwise ESP. With both partitions present, XBOOTLDR is intended to be mounted at `/boot` and ESP at `/efi`. Upstream systemd-boot discovers UKIs under `EFI/Linux` on both ESP and XBOOTLDR; validate this on the exact EDK2/systemd-boot build and keep selection explicit during migration.
5. UAPI.1 requires ESP and XBOOTLDR on the same disk, requires them to use the same filesystem type, and requires a filesystem readable by the UEFI boot path (normally VFAT). XBOOTLDR is therefore not the best home for large optional artefacts or files which may exceed FAT32's per-file size limit.
6. systemd-boot boot counting is encoded in UKI/entry filenames. It falls back only after another boot attempt occurs; a failed health check must not be blessed as good, and an independent watchdog or controlled reboot path is needed if a failed boot stays running or hangs.
7. `systemd-sysupdate` does not prove that an OVOS service is healthy. Resource installation, activation, health validation and rollback must remain separate steps.
8. `/var` is a Btrfs subvolume on persistent root, not a separate machine-ID-derived GPT DDI. First-boot machine-ID creation/persistence, root/subvolume setup and repart idempotence remain acceptance gates. Seeding must fail closed if root storage is absent or invalid, the expected `/var` subvolume is missing, or machine-ID and first-boot validation have not passed.

### 2.1 Initial-image versus first-boot repart definitions

Use two deliberately different definition sets:

- **Build-time `mkosi.repart/`:** defines the factory-image ESP (512 MiB), XBOOTLDR, `OVOS-SEED`, populated `usr-A` and matching `usr-verity-A`. The seed-source contract is a separate lifecycle concern and must not leak public bootstrap payloads into final Host `/usr` or unrelated partition payloads. It must not pre-create the B slots, the persistent root partition or `/home`.
- **Runtime `/usr/lib/repart.d/`:** contains the complete ordered partition contract. Definitions match the already-present factory-image partitions; missing definitions create `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, `/home` and other configured GPT state partitions on first boot. First-boot setup creates `/var` as a Btrfs subvolume inside root. Do not install the historical first-boot seed variant in the production build.

This distinction is essential because systemd-repart matches definitions to existing partitions by GPT type and filename order, then creates unmatched definitions. It is incremental and does not delete, move or shrink existing partitions. See [systemd-repart](https://www.freedesktop.org/software/systemd/man/latest/systemd-repart.html) and [repart.d](https://freedesktop.org/software/systemd/man/latest/repart.d.html). Validate the installed systemd version and the current booted image before applying a changed file-order scheme.

The selected design creates ESP, XBOOTLDR, `OVOS-SEED`, populated `usr-A` and matching `usr-verity-A` in the factory image. The initial signed UKI is placed on XBOOTLDR. The first-boot repart set creates B slots, the persistent root Btrfs partition, separate `/home` and other configured state partitions; first-boot setup creates `/var` as a Btrfs subvolume inside root. Bootstrap artifacts are not bundled into the factory image, and the approved way to acquire and populate the existing `OVOS-SEED` partition remains open. `CopyFiles=` only populates a filesystem when that partition is newly created; it does not refresh a partition that already exists. Do not retain the historical first-boot seed/ESP-staging variants as active design choices unless the project explicitly reopens them. An invalid or partially populated seed needs explicit signature verification, retry and recovery/replacement behavior.

## 3. Proposed GPT partition architecture

### 3.1 Boot, seed and dynamically created partitions

| Partition | Type / filesystem | Mount point | Lifecycle and purpose | Content policy |
|---|---|---|---|---|
| ESP | GPT ESP type; VFAT; **512 MiB current size** | `/efi` when XBOOTLDR exists | Exists in the factory image. Carries Raspberry Pi firmware, `config.txt`, EDK2 handoff files and systemd-boot. The selected design has no temporary ESP-to-XBOOTLDR UKI migration step. | Readable before data unlock; no secrets; contains the minimum firmware/EFI chain, not the rolling UKIs |
| XBOOTLDR | GPT XBOOTLDR type; same filesystem type as ESP, normally VFAT | `/boot` | Created by mkosi in the factory image. The initial signed UKI is stored here; future UKIs use boot counting here. | Boot-critical only; no seed, skill or model payloads |
| `OVOS-SEED` | `linux-generic` GPT type for the prototype; ext4 | Intended read-only mount at `/run/ovos-seed` after content validation | The partition is created in the factory image. Bootstrap artifacts are not bundled into that image; how the partition is securely populated remains open. It must not be populated by assuming `CopyFiles=` refreshes an existing filesystem. | Public bootstrap artifacts plus signed manifest only after an approved acquisition/population path; no credentials, private data or device keys |
| `usr-A` | Architecture-specific `usr` GPT type; EROFS | `/usr` (active release) | Populated EROFS partition supplied in the factory image. | Read-only and Verity-protected |
| `usr-verity-A` | AArch64 `usr-verity` GPT type; Verity hash data | Managed by systemd Verity setup | Matching Verity artefact supplied with `usr-A`. | Must match the `usrhash=` embedded in the signed bootstrap UKI |
| `usr-B` | Architecture-specific `usr` GPT type; `Format=empty` / label `_empty` | Not mounted until populated | Created by first-boot `systemd-repart`; later becomes the inactive sysupdate target. | Fixed capacity equal to A; no content until a complete update is written |
| `usr-verity-B` | AArch64 `usr-verity` GPT type; label `_empty` | Not mounted until populated | Created by first-boot `systemd-repart`; matching update target for `usr-B`. | Fixed capacity sized from the Verity format; no content until a complete update is written |
| Persistent root `/` | Root GPT type; Btrfs; target LUKS2 boundary remains **blocked/deferred** pending unattended unlock/recovery | `/` | Created/provisioned on first boot by `systemd-repart`; contains `/etc` and a `/var` Btrfs subvolume. No separate `Type=var` GPT partition is part of the selected topology. | Persistent OS state and `/var/lib` Runtime/service images once the lifecycle is accepted; not production-encrypted yet |
| `/var` | Btrfs subvolume within persistent root | `/var` | Created as part of first-boot root setup; not a separate partition or device-mapper volume. Machine-ID work is first-boot `/etc/machine-id` creation/persistence and initrd/host/repart idempotence, not `/var` DDI discovery. | Mutable state, installed image paths and seed-completion metadata; protected by root LUKS2 only in the deferred future design |
| `/home` | `home` GPT type; separate Btrfs filesystem; target independent LUKS2 boundary remains **blocked/deferred** | `/home` | Created/provisioned on first boot according to the repart policy. | User state; production encryption waits for the unattended unlock/recovery gate |
| Swap / other persistent partitions | As defined by the current `repart.d` and zswap/encrypted-swap policy | As appropriate | Created on first boot where configured. | No plaintext persistent swap in production |
| Optional `usr-verity-sig-A/B` | AArch64 `usr-verity-sig` GPT type | Managed by Verity/image-policy support | Create matching slots only if the final trust policy requires separate root-hash signature partitions. | Do not emit or update unused signature artefacts |

**Sizing policy:** retain the accepted 512 MiB ESP baseline. The ESP contains the Raspberry Pi firmware/EDK2 handoff and minimal systemd-boot chain; the initial signed UKI is already on XBOOTLDR, so there is no temporary ESP UKI migration. Size XBOOTLDR from measured UKI size × retained A/B/recovery versions, loader data and headroom. `OVOS-SEED` is a dedicated partition created in the factory image, but bootstrap artifacts are not bundled into the factory image; its filesystem/capacity must support the subsequently approved content-acquisition/population path. Do not seed optional language models, arbitrary skill catalogs or large downloadable datasets by default.

**Accepted development-image baseline:** the factory image supplies the 512 MiB ESP, XBOOTLDR, the `OVOS-SEED` partition, populated `usr-A` and matching `usr-verity-A`. The initial UKI is on XBOOTLDR. First-boot `systemd-repart` creates `usr-B`, `usr-verity-B`, persistent root Btrfs, separate `/home` and other configured state partitions from immutable `/usr/lib/repart.d`; first-boot setup creates `/var` as a Btrfs subvolume inside root. Bootstrap artifacts are deliberately not included in the factory image. The secure acquisition/population path for the existing `OVOS-SEED` partition remains a separate open implementation gate.

The selected factory-image table includes ESP (512 MiB), XBOOTLDR, `OVOS-SEED`, populated `usr-A` and matching `usr-verity-A`; the persistent root Btrfs partition, separate `/home` and other configured state partitions are created on first boot. `/var` is then created as a Btrfs subvolume within root. Bootstrap artifact payloads are not included in the factory image; `OVOS-SEED` is an existing destination partition whose secure acquisition/population path remains open. `CopyFiles=` cannot refresh an existing partition, so do not use it as if it will fill an already-created seed filesystem. The selected design has no temporary ESP staging or ESP-to-XBOOTLDR UKI migration. Network/recovery acquisition or another separately approved source and write path must pass signature/digest, retry and recovery tests before seed installation is enabled.

**Mandatory feasibility gate:** design the approved content-acquisition and population path for the already-created `OVOS-SEED` partition. The selected policy explicitly excludes bootstrap artifact payloads from the factory image, so do not use an assembly-only factory source or temporary ESP staging unless the project separately reopens that decision. `systemd-repart --copy-source=` and `CopyFiles=` do not by themselves populate an existing partition. Identify the trusted source, how a signature and every digest are verified before installation, how content is written without using immutable `/usr`, `/usr/share/factory`, ESP or XBOOTLDR as permanent storage, how the seed is remounted read-only, and how partial writes, retry, corruption and factory reset are handled. Signed network acquisition and verified recovery media are candidate designs, not accepted implementations. Do not claim offline first-boot seed installation until a real content source exists and its entire trust/space/order path is tested.

Do not let first-boot allocation consume capacity reserved for A/B slots or the seed. Repart definitions must use explicit size bounds; leave sufficient unallocated disk capacity in the delivered image/device. The initial image build must use a **separate initial-image repart definition set** containing only the partitions intentionally created at build time, while the complete `/usr/lib/repart.d` set is read by initrd on first boot. Do not let the build-time repart invocation pre-create B/XBOOTLDR/seed partitions by accident. Implement the initrd handoff against the pinned systemd version; the upstream mkosi Verity example orders `systemd-repart.service` after `sysroot.mount` and reads definitions from `/sysroot/usr/lib/repart.d`.

A dedicated `OVOS-SEED` is the accepted preferred destination over `/boot/ovos-artifacts`. It keeps the seed store separate from ESP/XBOOTLDR and can be mounted read-only with `nodev,nosuid,noexec` once populated and validated. The partition is created in the factory image, but bootstrap artifacts are not included in that image. Do not reopen `/boot/ovos-artifacts` as the permanent store; instead resolve the signed acquisition/population path for the existing `OVOS-SEED` partition as an explicit implementation gate.

#### 3.1.1 GPT capacity budget and ordering

The final physical order can differ from this logical inventory. ESP and XBOOTLDR must be on the same disk and use the same firmware-readable filesystem type. First-boot-created partitions require free unallocated capacity on the target device. Repart definitions should bound all fixed-size partitions before root, `/home` or swap are allocated.

```text
Factory image (mkosi)
├─ ESP            VFAT    512 MiB; firmware/EDK2/minimal boot chain
├─ XBOOTLDR       VFAT    initial signed UKI + versioned UKI slots
├─ OVOS-SEED      ext4    dedicated partition; artifact payload acquired/populated later (method open)
├─ usr-A          EROFS   supplied immutable /usr
└─ usr-verity-A   raw     supplied matching Verity hash tree

First boot: systemd-repart reads /sysroot/usr/lib/repart.d
├─ usr-B          empty   created as _empty update slot
├─ usr-verity-B   empty   created as _empty matching update slot
├─ root            Btrfs; `/var` is a Btrfs subvolume (future root LUKS2 blocked pending unattended unlock/recovery)
├─ /home          separate Btrfs filesystem (future LUKS2 blocked pending unattended unlock/recovery)
└─ swap / others  per current repart and encryption policy
```

This diagram does not replace inspection of the active `mkosi.repart/`, `/usr/lib/repart.d/`, initrd and final GPT. It records the accepted partition lifecycle. `OVOS-SEED` is part of the factory image, but its artifact payload is not; the trusted acquisition/population method for that existing partition remains open. Do not use `CopyFiles=` as if it refreshes an existing filesystem or reintroduce factory-bundled/ESP-staged artifacts without an explicit architecture decision.

Capacity estimate before selecting partition sizes:

`disk minimum ≈ ESP + XBOOTLDR (retained UKIs) + OVOS-SEED (required bootstrap files) + persistent root Btrfs + 2 × usr slot + 2 × usr-verity slot + separate /home Btrfs + swap + GPT/alignment/headroom`. `/var` is a subvolume within root and is not an additional GPT capacity line item.

Measure this with the exact release artefacts. The `/usr` and `usr-verity` slots need **fixed compatible capacity**, not unrelated guessed values. Keep a budget for future `/usr` growth, verity-tree sizing, two retained UKIs and the largest mandatory seed image.
Do not bind-mount the seed directory over `/usr/share/factory`. The seed source is not part of the immutable `/usr`; sysupdate reads it directly from `/run/ovos-seed`.

### 3.2 Host `/usr` A/B slots

The initial image must contain two partition slots of each required GPT type:

| Slot set | GPT type | First image label | Inactive/empty label | Filesystem/payload |
|---|---|---|---|---|
| A/B `usr` | architecture-specific `usr` | `ovos_<release>` | `_empty` | EROFS `/usr` payload, `Verity=data`, `VerityMatchKey=usr` for the populated release |
| A/B verity data | `usr-verity` | `ovos_<release>_verity` | `_empty` | Matching dm-verity hash tree, `Verity=hash`, `VerityMatchKey=usr` for the populated release |
| A/B verity signature | `usr-verity-sig` | `ovos_<release>_sig` | `_empty` | Matching signed Verity root-hash metadata, if the production image policy uses the signature partition |

The active/release labels above are a proposed compact naming convention. The build pipeline must write the real release version into the active labels. `_empty` slots must already exist with the correct GPT partition types and sufficient sizes. Do not add `Verity=data` / `Verity=hash` to empty-slot definitions in a way that makes image creation attempt to generate Verity data for an empty partition; use the minimal empty-slot definitions that match the upstream mkosi A/B pattern.

Use equal-sized A/B data slots based on the measured EROFS payload plus agreed growth reserve. The build must set the populated and empty slot capacities from the same generated size constants; do not calculate the active EROFS partition with one implicit/minimized size and create a differently sized empty slot from unrelated placeholders. Determine Verity partition sizes from actual `systemd-repart` output and leave safe room for future payload growth. Keep `/usr` read-only, and verify the actual resulting GPT flags, partition UUIDs, labels and Verity root hash in CI.

**Initial trust-policy recommendation:** do not add `usr-verity-sig` slots/transfers unless the selected systemd image policy or external verification design needs them. The candidate UKI embeds `usrhash=` and is signed, so Secure Boot authenticates the root hash used to construct the Verity mapping; dm-verity then verifies `/usr` content. This rationale must be proven by a negative test (wrong/missing hash or substituted partition fails to boot) under the actual systemd image policy. If detached/split Verity root-hash signatures are selected, add the paired A/B signature partitions and transfer explicitly; never leave an unused signature transfer enabled.

The selected topology is a persistent Btrfs root `/` containing `/etc` and the `/var` subvolume, plus a separate Btrfs `/home` filesystem. LUKS2 on root and independent LUKS2 on `/home` remain target policy only: do not enable production encryption until fully unattended device-specific unlock, recovery and provisioning are designed and tested. The existing per-boot encrypted swap prototype is separate from that deferred root/home encryption decision. Root/subvolume setup and first-boot machine-ID persistence remain acceptance gates.

### 3.2.1 Slot GUID / UUID invariant

The `usr` and `usr-verity` **partition type GUIDs** are the discoverable Linux GPT types; the two slots necessarily use the same type GUID per artifact class. Their unique **partition UUIDs** and labels distinguish the generations. The data-partition UUID must follow the UAPI.2 Verity identity derived from the actual root hash; the hash-partition UUID must follow the matching systemd-repart Verity relationship. The release assembly process must prove these values with `sgdisk`/`sfdisk`, `systemd-repart --json=short` (where available) and `systemd-dissect` output rather than calculating or substituting UUIDs by hand. The inactive target slots must already exist and have adequate size before sysupdate is permitted to run. In OVOS, they are deliberately absent from the factory image and are created by first-boot `systemd-repart`; the update service must check their presence and exact type/size before permitting any transfer.

### 3.3 How the booted UKI selects the matching `/usr`

The intended binding is:

```text
signed UKI for release V
  └── embedded kernel command line contains usrhash=<hash for release V>
       └── systemd verity setup selects the data/hash devices for that hash
            └── systemd discovers/mounts the matching EROFS /usr
```

For the intended systemd-262 implementation, prototype the combination of `mount.usr=dissect` (or the exact currently supported `/usr` discovery command line) and the UKI-embedded `usrhash=`. Do not assume that a GPT with two partitions of type `usr` selects the right partition without explicit verity binding. Verify that the inactive `/usr` cannot be selected by the other UKI, and that a mismatch fails closed.

The mkosi/repart build pipeline should emit split partition artefacts and a machine-readable manifest that binds the release version, `usr` payload digest, Verity root hash, source/target partition UUIDs, signature and UKI digest. The generated UKI must be signed after all embedded kernel/initrd/cmdline content is final.

## 4. `systemd-sysupdate` transfer-definition design

The following files are concrete **templates**, not yet drop-in production configuration. The release-artifact naming script and target image must be tested with the pinned systemd version. The names `ovos_<version>_<partition-uuid>.<type>.raw.xz` are proposed release-staging names, not a claim about mkosi's default split-artifact filenames; normalize the actual `systemd-repart --split` outputs in the release assembly step.

### 4.1 Host `/usr` and Verity remote source patterns

The source artifacts must be partition payloads (split artifacts), not the complete bootable GPT disk image. The required Host transfers (`usr`, `usr-verity`, UKI) use the same release-version component `@v`; if the optional `usr-verity-sig` partition is selected, its transfer must join that same cohort. Source names include `@u` for partition artefacts so sysupdate can propagate the source partition UUID to the target partition. Remote URL transfers keep manifest verification enabled.

Example `/usr/lib/sysupdate.d/10-usr.transfer`:

```ini
[Transfer]
ProtectVersion=%A

[Source]
Type=url-file
Path=https://updates.openvoiceos.org/stable/rpi4/
MatchPattern=ovos_@v_@u.usr.raw.xz
Verify=yes

[Target]
Type=partition
Path=auto
MatchPattern=ovos_@v
MatchPartitionType=usr
PartitionFlags=0
ReadOnly=yes
InstancesMax=2
```

Example `/usr/lib/sysupdate.d/11-usr-verity.transfer`:

```ini
[Transfer]
ProtectVersion=%A

[Source]
Type=url-file
Path=https://updates.openvoiceos.org/stable/rpi4/
MatchPattern=ovos_@v_@u.usr-verity.raw.xz
Verify=yes

[Target]
Type=partition
Path=auto
MatchPattern=ovos_@v_verity
MatchPartitionType=usr-verity
PartitionFlags=0
ReadOnly=yes
InstancesMax=2
```

Example `/usr/lib/sysupdate.d/12-usr-verity-sig.transfer`:

```ini
[Transfer]
ProtectVersion=%A

[Source]
Type=url-file
Path=https://updates.openvoiceos.org/stable/rpi4/
MatchPattern=ovos_@v_@u.usr-verity-sig.raw.xz
Verify=yes

[Target]
Type=partition
Path=auto
MatchPattern=ovos_@v_sig
MatchPartitionType=usr-verity-sig
PartitionFlags=0
ReadOnly=yes
InstancesMax=2
```

The `usr-verity-sig` transfer is required if this image design uses a separate Verity-signature partition. If upstream behavior or the final image policy selects a different supported signature layout, update the transfer cohort to match the proven artifact format; do not leave a stale signature transfer in the release.

### 4.2 UKI transfer and boot counting

Example `/usr/lib/sysupdate.d/20-uki.transfer`:

```ini
[Transfer]
ProtectVersion=%A

[Source]
Type=url-file
Path=https://updates.openvoiceos.org/stable/rpi4/
MatchPattern=ovos_@v.efi
Verify=yes

[Target]
Type=regular-file
Path=/EFI/Linux
PathRelativeTo=boot
MatchPattern=ovos_@v+@l-@d.efi \
             ovos_@v+@l.efi \
             ovos_@v.efi
Mode=0444
TriesLeft=3
TriesDone=0
InstancesMax=2
```

With XBOOTLDR present, `PathRelativeTo=boot` intentionally targets XBOOTLDR mounted at `/boot`, not the ESP mounted at `/efi`. `systemd-boot` discovers Type #2 UKIs under `EFI/Linux` and interprets `+triesleft-triesdone` in the filename. Keep a small separately named recovery UKI on the ESP if we decide it is needed; do not allow the normal transfer matcher to vacuum or overwrite that recovery artifact.

### 4.3 Release-cohort requirements

- Keep the UKI, `usr`, `usr-verity` and (only if selected) `usr-verity-sig` transfer files in the same default Host target so they share a single `@v` release identifier.
- Keep `ProtectVersion=%A` on each transfer so the currently running Host release is not selected as the overwrite target.
- Ensure the partition target patterns and release assembly naming are consistent, including propagation of source `@u` partition UUIDs.
- Set `/usr/lib/os-release`'s `IMAGE_ID`/`IMAGE_VERSION` consistently with the target naming/version rules, and test `%A` expansion using the actual installed image.
- Test `systemd-sysupdate list`, `check`, `update`, `vacuum` and bootloader behavior on a real GPT image containing active plus `_empty` slots.
- Pin the publisher signing key and the trusted keyring. `Verify=yes` verifies remote `SHA256SUMS` signatures and checksums; it is separate from Secure Boot signature verification and dm-verity verification.
- Do not enable unattended reboot during the initial prototype. Stage/download updates, validate the pending cohort, and request reboot through the OVOS maintenance policy only after update readiness has been established.
- Publish a signed `release.json` (signed by the release key) containing Host release version, architecture, exact SHA-256 for every artifact, `usrhash`, source partition UUIDs, target partition UUIDs, UKI digest/signing certificate ID, and the declared kernel command line. Verify it before `systemd-sysupdate` starts; verify the installed pending cohort again before reboot. `SHA256SUMS.gpg` authenticates download checksums but does not by itself assert that a UKI embeds the correct `usrhash` for the selected `/usr` image.

## 5. First-boot seed installation with local sysupdate sources

### 5.1 Source/target lifecycle

The factory image contains the 512 MiB ESP, XBOOTLDR, `OVOS-SEED`, populated `usr-A` and matching `usr-verity-A`; first-boot repart creates `usr-B`, `usr-verity-B`, persistent root Btrfs, separate `/home` and configured state partitions. `/var` is created as a Btrfs subvolume within root. The `OVOS-SEED` partition exists in the initial layout, but the bootstrap artifact payload is deliberately not bundled in the factory image. The acquisition/population route for that existing partition remains unresolved and must be approved before this installer is enabled. Candidates such as signed network acquisition or verified recovery media must be validated end-to-end; do not assume an in-factory source or temporary ESP staging exists.

Once the selected source has populated `OVOS-SEED`, mount it read-only at `/run/ovos-seed`, verify the trusted manifest and every digest, then run the local `systemd-sysupdate` components. If the content source is unavailable or invalid, fail closed and preserve a diagnosable/retryable state. The initial signed UKI is on XBOOTLDR; no ESP bootstrap UKI migration is part of the chosen layout.

#### Historical ESP-staging capacity gate (not selected in the current design)

The following capacity considerations apply only if the project explicitly reopens the superseded ESP-staging alternative; they are not an active implementation requirement. Do not assume compressed file sizes alone establish that a bundle fits. Any reopened proposal must measure the real 512 MiB FAT ESP after including Raspberry Pi firmware, EDK2 files, systemd-boot and the proposed temporary bootstrap UKI, then record allocated bytes, free space, exact file list, sizes and hashes. The required free-space reserve must be a release-policy value derived from actual growth and update needs. No ESP-staging capacity-gate procedure is part of the current repository baseline; create and review one before reopening that alternative.

Historical note only: the ESP-staging alternative also assumed a temporary bootstrap UKI on ESP and a later XBOOTLDR migration. Neither is part of the selected design. Do not apply this procedure unless that architecture decision is explicitly reopened. Its original failure/retry cautions are retained only as historical design notes.

For the selected acquisition/population route, the final mount is read-only at `/run/ovos-seed`. Its contents should be compressed source artifacts plus the signed manifest, for example:

```text
/run/ovos-seed/
  bootstrap-manifest.json
  bootstrap-manifest.json.sig
  ovos-runtime_<runtime-version>.raw.xz
  ovos-messagebus_<service-version>.raw.xz
  ovos-core_<service-version>.raw.xz
  [optional, hardware-profile-specific, reviewed add-ons only]
```

Keep each artifact's own version in its `@v` filename (for example `ovos-runtime_0.4.0.raw.xz`, `ovos-messagebus_2.1.0.raw.xz`, `ovos-core_3.0.0.raw.xz`). The local `regular-file` sysupdate source decompresses `.xz` content to the target `.raw` filename; hashes in the signed manifest bind the exact compressed files stored on the seed partition. Do **not** replace these with a shared synthetic seed version: that would make later independent Runtime/service updates compare the wrong version namespace. Instead, a separately signed `bootstrap-manifest.json` names the required artifact IDs, exact versions, SHA-256 digests, architecture, host compatibility, Runtime ABI, and the initial compatible set. sysupdate still installs each file as its own versioned resource; the seed coordinator validates the manifest's full compatibility set before activation.

### 5.2 Why local signature verification is separate

For local `Type=regular-file` sources, systemd-sysupdate copies the selected files but does not provide the URL source GPG-manifest verification that `Verify=` controls. The `ovos-seed-install` oneshot must therefore:

1. Require the `OVOS-SEED` mount to be read-only and validate its expected partition identity.
2. Verify `bootstrap-manifest.json.sig` with a pinned public key shipped in the immutable Host trust store; do not treat a mutable key fetched from `OVOS-SEED` as trusted.
3. Verify every required file digest against the signed manifest and check the expected artifact ID, architecture, DDI/image policy, Host compatibility, Runtime ABI and per-resource version. If a separate `SHA256SUMS` is used, the signed bootstrap manifest must bind its digest; avoid two unauthenticated manifests that can be substituted independently.
4. Fail closed if anything is missing, changed, unexpected or signed by an untrusted key.
5. Invoke local-source `systemd-sysupdate` definitions only after all preflight checks pass.
6. Inspect the installed file inventory and validate the raw DDI images/Verity policy before allowing activation.
7. Write an atomic seed-completion marker under `/var/lib/` only after every mandatory artifact has passed installation and post-install validation. This state is intended to fall inside the future root LUKS2 boundary, but production root encryption remains blocked pending unattended unlock/recovery.

Do not assume that signing the UKI authenticates sibling files on a boot partition. UKI signing, signed seed manifest, image Verity and runtime compatibility are separate trust checks.

### 5.3 Example local seed transfer

Example component-specific local override staged as `/run/sysupdate.runtime.d/10-runtime.transfer` (with the online counterpart installed as `/usr/lib/sysupdate.runtime.d/10-runtime.transfer`):

```ini
[Transfe]

[Source]
Type=regular-file
Path=/run/ovos-seed
MatchPattern=ovos-runtime_@v.raw.xz

[Target]
Type=regular-file
Path=/var/lib/portables
MatchPattern=ovos-runtime_@v.raw
Mode=0444
InstancesMax=2
```

Each independently versioned artifact must be a separate `systemd-sysupdate` component (for example `runtime`, `messagebus`, `core`, `hw-addon-sysext`, `hw-addon-confext`). Install the online component definitions under the matching `/usr/lib/sysupdate.<component>.d/` path. During seed installation, create local definitions under `/run/sysupdate.<component>.d/` with the same transfer basenames so the local Source overrides its online counterpart, then run `systemd-sysupdate --component=<component> update`. Verify this exact search-path precedence against the pinned v262 build. Do not put Runtime/core/messagebus into the default single target with independent `@v` version strings, because sysupdate binds multiple default transfers by a common version. Resource versions remain independent; `bootstrap-manifest.json` binds the exact compatible subset required for first activation. Do not seed all optional skills or model data. The seed coordinator must verify every selected artifact is listed in the signed manifest and must not allow sysupdate to install an unlisted file.

This template intentionally contains no `Verify=yes`: that setting is not a local-source signature validator. The separate preflight verification step is mandatory.

### 5.4 Required unit ordering and fail-closed conditions

The seed installer must not be pulled in merely because `/var/lib` exists. It must verify that the persistent root filesystem is mounted and valid, that the expected `/var` Btrfs subvolume exists at the expected path, and that first-boot machine-ID/repartition validation has succeeded. `/var` itself is not expected to be a separate mount.

Logical ordering:

```text
Factory image boots its initial signed UKI from XBOOTLDR
  → initrd mounts the matching immutable /usr with Verity validation
  → first-boot systemd-repart creates usr-B, usr-verity-B, persistent root Btrfs, /home and configured state
  → first-boot setup creates /var as a Btrfs subvolume within root
  → persistent root, /var and first-boot machine-ID/repart idempotence are validated
  → approved seed acquisition/population path obtains public artifacts for the existing OVOS-SEED partition (method still open)
  → populated OVOS-SEED mounted read-only
  → trusted signed manifest + every artifact digest verified
  → local-source systemd-sysupdate components install the required compatible set
  → installed images and ABI metadata validated
  → seed-completion marker committed atomically
  → required host extensions / Portable Services may activate
  → local platform/OVOS health checks
```

The actual unit graph should use `RequiresMountsFor=/var/lib/portables /var/lib/ovos /var/lib/extensions /var/lib/confexts`, an explicit dependency on root/subvolume validation and a separate seed mount dependency. The seed source is not copied into `/usr/share/factory`; `/run/ovos-seed` is a read-only mount of the dedicated `OVOS-SEED` partition. Do not use `ConditionPathIsMountPoint=/var` as a validation check because `/var` is a subvolume and not a separate mount. Implement a project-owned root/first-boot validation service (or a hard `ExecStartPre=` verifier) which exits non-zero if root storage is missing/invalid, `/var` is absent or not a Btrfs subvolume, or machine-ID/repart validation has failed. Root LUKS2 unlock dependencies are future work and must not be enabled before the unattended unlock/recovery design is accepted. Do not accept `ConditionPathExists=/var/lib` alone as evidence of valid storage. Test unit order on first boot, unexpected/missing `/var` subvolume, failed root/repart validation, partially installed seeds and normal subsequent boots.

### 5.5 Idempotence and factory reset

- A normal reboot must not overwrite an installed online version with older seed content. Version ordering and sysupdate's update logic must be tested for this case.
- Do not delete the seed source after first boot until an offline/factory-reset recovery route is accepted.
- Factory reset must deliberately reset the installed persistent state selected by product policy, retain the bootstrap source if the boot disk is retained, revalidate its signature and digests, and run seeding again.
- If a reset or reimage also replaces the boot/seed drive, recovery media or a signed online reacquisition path must restore the bootstrap artefacts.
- A retained seed may be older than the current secure release. The active Host policy must define the minimum bootstrap artifact versions/ABI it accepts. If the retained seed is below that floor, do not seed/activate it; reacquire a compatible signed bootstrap set online or from recovery media. If accepted, re-seed only as a bootstrap state and acquire/apply required security updates before exposing optional or untrusted workloads; do not claim the seed version is automatically current.

### 6.1 Independent sysupdate components

The Host cohort is intentionally one sysupdate target: `/usr` + matching `usr-verity` + UKI share the same release `@v`. By contrast, Runtime and service images have separate versions, so they must be updated using independent systemd-sysupdate components. For example, online Runtime definitions live under `/usr/lib/sysupdate.runtime.d/`, messagebus under `/usr/lib/sysupdate.messagebus.d/`, and core under `/usr/lib/sysupdate.core.d/`. The local first-boot transfer definition uses the same basename in `/run/sysupdate.<component>.d/` and replaces only the source for that component during the seed operation. Keep those transient overrides removed after successful seed install so normal updates use the online source. A seed coordinator validates a single signed `bootstrap-manifest.json` describing the compatible initial bundle, then runs each relevant component independently against a temporary local-source override. If one component fails, the seed-complete marker stays absent; installed partial resources remain unactivated and the next run can reconcile them.

For regular-file targets, use `Mode=0444` and verify image content integrity before activation; do not assume `ReadOnly=` has the same semantics as the partition target flag. Keep `ReadOnly=` / `PartitionFlags=` usage limited to the versioned GPT partition targets supported by the pinned systemd build.

## 6. Online Runtime, Portable Service and host-extension updates

Install immutable, versioned raw image files under `/var/lib/` on the persistent root filesystem. This storage is intended to be protected by the future root LUKS2 boundary, but is not production-encrypted until the unattended unlock/recovery gate passes:

```text
/var/lib/portables/             # versioned Layer 2 Runtime and Layer 3 Portable Service images
/var/lib/ovos/extension-store/  # versioned, inactive and rollback host sysext images
/var/lib/ovos/confext-store/    # versioned, inactive and rollback host confext images
/var/lib/extensions/            # only the selected active image per host sysext
/var/lib/confexts/              # only the selected active image per host confext
```

Do **not** put all versioned sysext/confext files directly in the default discovery directories: systemd may consider all images it finds there for merging. The OVOS activation coordinator should validate one candidate, materialize it as a single fixed-name regular file (a hard link in the same `/var` filesystem is a candidate to avoid duplicating large payloads), atomically switch the active file, refresh the corresponding extension namespace in a controlled maintenance window, and restore the prior active file on failure. Prototype the exact regular-file/link handling with pinned `systemd-sysext` and `systemd-confext`; do not assume symlink handling is valid.

The first implementation should use `/var/lib/` on persistent root rather than introducing a second content DDI at the same time. Root LUKS2 remains blocked pending unattended unlock and recovery. Revisit a dedicated encrypted `OVOS-CONTENT` partition only if measurements or lifecycle requirements demonstrate a concrete advantage.

For independently released images, use separate systemd-sysupdate components/definition sets (for example Runtime, messagebus, core, audio, and an approved hardware addon). A component's `.transfer` files have their own source version and target location; do not force independently versioned services into the Host UKI/`/usr` release cohort. Use optional features for payloads deliberately intended to track a Host release in lock-step.

Example online Runtime transfer under the component's sysupdate definition directory:

```ini
[Transfer]

[Source]
Type=url-file
Path=https://updates.openvoiceos.org/stable/rpi4/runtime/
MatchPattern=ovos-runtime_@v.raw.xz
Verify=yes

[Target]
Type=regular-file
Path=/var/lib/portables
MatchPattern=ovos-runtime_@v.raw
Mode=0444
InstancesMax=2
```

Keep `systemd-sysupdate` responsible for acquiring/verifying and installing versioned files. Do **not** let the newest-file name or an automatic symlink switch active service versions before compatibility checks have passed. The OVOS activation coordinator must select explicit candidate paths and then:

1. Verify signatures/digests, image policy, Host compatibility, Runtime ABI and all dependencies.
2. Confirm each required layer has a coherent candidate version.
3. Stage portable attachment / service units without removing the current known-good combination prematurely.
4. Activate the candidate in a controlled maintenance window; for audio-related changes, honour the profile and avoid uncoordinated live sysext refresh.
5. Run per-service readiness/functional checks and a minimal local OVOS end-to-end check.
6. Commit the active-version state only on success; on failure, restore the prior images/attachment and restart the previous service versions.
7. Retain the prior Runtime/service image set until the new combination has passed its defined soak/health window.

A separate component is a distribution/versioning boundary, not a complete dependency solver or cross-component transaction manager. ABI compatibility and multi-service activation/rollback remain OVOS responsibilities.

## 7. Host boot-health and rollback procedure

### 7.1 Trial boot

The UKI transfer installs a new filename with `TriesLeft=3` and `TriesDone=0`. On each unsuccessful boot attempt, systemd-boot decrements the first counter and increments the second. A UKI is considered good only after boot counting is cleared by the configured boot-success mechanism.

For OVOS, do not mark the boot good merely because systemd reached a generic target. Configure the boot-success gate so that the project's `ovos-boot-health-check.service` must pass first. The health set should be local and deterministic, not dependent on cloud connectivity or optional skills:

- expected Host `IMAGE_ID`/`IMAGE_VERSION`;
- matching mounted `/usr` and successful Verity activation;
- valid persistent root, expected `/var` subvolume and first-boot machine-ID state;
- D-Bus/systemd base health;
- profile-selected platform readiness (audio profile checks only when the selected profile requires audio);
- required initial Portable Services running and responding to a local readiness probe;
- no critical failed units or watchdog/resource fault that invalidates the boot.

On success, allow `systemd-bless-boot.service` to clear the UKI try counters. **Do not assume a generic `After=ovos-boot-health-check.service` drop-in gates blessing**: `After=` does not propagate a failed health-check result. Prototype a deliberate gate in which the bless operation is not reached until the health unit succeeds (for example through a project-owned health/boot-complete unit dependency and a reviewed bless invocation), and prove via fault injection that failure leaves `+triesleft-triesdone` intact. Do not mark the candidate good merely because `systemd-bless-boot.service` itself succeeds.

### 7.2 Health failure / failed boot

1. Do not bless the candidate UKI.
2. If the userspace health check fails but the machine remains alive, invoke a controlled failure path that records a non-secret diagnostic summary and reboots. If the kernel or boot process hangs, the configured hardware/systemd watchdog must cause another boot attempt.
3. After the configured finite number of failed attempts, systemd-boot must stop preferring the exhausted candidate and select the prior known-good UKI.
4. The prior UKI's embedded `usrhash=` must select its own retained `/usr`/Verity slot. Validate this pairing in fault-injection tests.
5. Once the known-good release is running, prevent an automatic retry loop of the same failed candidate. Record the failed release/digest and require an explicit retry, fix or newer release.
6. Keep the failed artefacts and logs for diagnosis until the next successful update lifecycle; `sysupdate vacuum` must not remove the currently booted release or the only known-good fallback.

A failed boot can only count down after a subsequent boot attempt. A hardware/systemd watchdog and controlled reboot on post-boot health failure are therefore part of the rollback design, not optional logging features.

### 7.3 Recovery if no normal UKI remains bootable

- Preserve a small signed recovery UKI or a supported physical recovery route on removable media. A recovery UKI on the ESP must not be matched by the normal A/B UKI transfer pattern.
- Recovery mode must inspect `bootctl status`, boot entry filenames/tries, `systemd-sysupdate list`, GPT labels/types/UUIDs and Verity status before writing.
- Do not reformat the persistent root or `/home`, delete/recreate the `/var` subvolume, rotate encryption keys, or erase the failed slot automatically as part of boot recovery.
- Reinstall a known-good Host release from a signed remote source or verified recovery media, validate the resulting root hash/signature and UKI, and only then reboot.
- If persistent root storage is missing/invalid, the expected `/var` subvolume is absent, or the machine-ID/first-boot validation fails, enter a storage-recovery mode; never seed into an unintended fallback directory on the underlying root filesystem.

### 7.4 Rollback is not anti-rollback

A/B preserves a previous known-good image against failed updates. It does not by itself prevent installation of an older but correctly signed release. Anti-rollback/version-floor policy, emergency key rotation and recovery-key policy remain separate production security decisions.

## 8. First-boot and update state machines

### First boot

```text
BOOTSTRAP_UKI_ON_ESP
  → INITRD_REPART_CREATES_XBOOTLDR_AND_REMAINING_PARTITIONS
  → TEMP_BOOTSTRAP_UKI_MIGRATED_TO_XBOOTLDR
  → FIRST_BOOTED_HOST
  → USR_VERITY_VALID
  → VAR_MOUNTED_AND_VALIDATED
  → SEED_SOURCE_MOUNTED_READ_ONLY
  → SEED_SIGNATURE_AND_DIGESTS_VALID
  → SYSUPDATE_SEED_INSTALLED
  → INSTALLED_IMAGES_VALIDATED
  → SEED_COMPLETE_MARKER_WRITTEN
  → SERVICES_ACTIVATED
  → HEALTH_CHECKED
```

Any failure before `SEED_COMPLETE_MARKER_WRITTEN` must leave the marker absent, keep dependent services inactive, and allow an idempotent retry after the cause has been resolved. A partial installation must not be advertised as a complete seed set. This installation process only starts after the approved acquisition/population route has been implemented and the source has passed signature/digest checks. The selected design has no temporary ESP UKI to migrate or remove; validate that the initial factory-image UKI is read from XBOOTLDR and that boot counting works on the pinned systemd-boot/EDK2 build.

### Historical alternative — ESP bootstrap → XBOOTLDR migration (not selected)

The following sequence i retained as historical design material only. The accepted image layout already includes XBOOTLDR and places the initial signed UKI there; no ESP bootstrap UKI migration is required. Do not implement this alternative unless the project explicitly reopens the boot-layout decision.

```text
FIRST BOOT UKI LOADED FROM ESP
  → initrd systemd-repart creates XBOOTLDR and the rest of the first-boot partition set
  → finish boot using the still-present ESP bootstrap UKI
  → mount XBOOTLDR at /boot
  → copy the exact signed bootstrap UKI to /boot/EFI/Linux/
  → verify UKI signature + embedded usrhash + matching usr-A/verity-A
  → configure/select the XBOOTLDR entry and reboot
  → health check proves the running UKI is from XBOOTLDR
  → only now remove the temporary ESP UKI copy
```

These safeguards apply only to that historical alternative. For the selected layout, validate discovery/selection of the UKI on factory-created XBOOTLDR, the previous known-good UKI, boot counting, and a separately selected recovery route if required.

### Host update

```text
FETCH SIGNED RELEASE METADATA + REMOTE SHA256SUMS VERIFY
  → VERIFY RELEASE COHORT / UUIDS / EMBEDDED USRHASH / UKI SIGNATURE
  → WRITE INACTIVE USR/VERITY (OPTIONAL SIGNATURE) SLOT + NEW UKI
  → VERIFY INSTALLED COHORT / UUIDS / VERITY HASH / UKI SIGNATURE
  → MARK UKI AS TRIAL (3 ATTEMPTS)
  → CONTROLLED REBOOT
  → LOCAL HOST/OVOS BOOT HEALTH CHECK
      ├─ PASS → BLESS UKI → keep new release, preserve previous until next safe vacuum
      └─ FAIL → do not bless → controlled reboot/watchdog → systemd-boot falls back
```

### Runtime/service update

```text
FETCH + REMOTE SIGNATURE/DIGEST VERIFY
  → INSTALL VERSIONED RAW IMAGES UNDER /var/lib ON PERSISTENT ROOT (FUTURE ROOT LUKS2 BOUNDARY DEFERRED)
  → CHECK IMAGE POLICY + HOST COMPATIBILITY + RUNTIME ABI
  → ACTIVATE CANDIDATE SET
  → SERVICE + LOCAL FUNCTIONAL HEALTH CHECK
      ├─ PASS → commit active-version manifest
      └─ FAIL → restore previous active-version manifest/images and restart old units
```

## 9. Required implementation and fault-injection gates

### G0 — freeze and inspect build inputs

- [ ] Pin the exact Buildroot, mkosi, systemd/systemd-repart/systemd-sysupdate/systemd-boot commits and report `--version` outputs.
- [ ] Capture current `mkosi.repart/`, `mkosi.conf`, sysupdate `.transfer` files and the final GPT image inventory as the baseline.
- [ ] Verify the available systemd version supports the selected Type=usr/`usr-verity` partition identifiers, XBOOTLDR and the transfer directives used here.

### G1 — GPT/UKI/Verity image construction

- [ ] Build the factory image with the existing 512 MiB ESP, the project's required bootstrap/root arrangement, and only populated `usr-A` + `usr-verity-A` among the `/usr` A/B slots.
- [ ] Ensure build-time mkosi repart definitions do not pre-create first-boot partitions. Validate the full `/usr/lib/repart.d` set separately with the initrd `systemd-repart` invocation.
- [ ] Factory image contains ESP, XBOOTLDR, `OVOS-SEED`, populated `usr-A` and matching `usr-verity-A`; first boot creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, `/home` and configured swap/other GPT partitions. Do not pre-create B slots, root or `/home` in build-time `mkosi.repart/`; `/var` is a subvolume created within root, not a GPT partition.
- [x] Keep the factory-image `OVOS-SEED` partition as an empty/destination partition; do not include bootstrap artifact payloads in the factory image. The acquisition/population route is a separate implementation gate and is not satisfied by `CopyFiles=` on an already-existing partition.
- [ ] Generate two test UKIs with different embedded `usrhash=` values and confirm each boots/mounts only its matching `/usr` payload.
- [ ] Confirm `usrhash=`, dm-verity activation and `mount.usr=dissect` semantics on systemd 262. If the detached `usr-verity-sig` path is selected, separately prove root-hash signature enrollment/validation and include its A/B slots/transfers.
- [ ] Confirm the factory-image UKI on XBOOTLDR is discovered and booted by the pinned EDK2/systemd-boot build, and boot-count filename changes persist on the actual FAT filesystem. No ESP-to-XBOOTLDR migration is part of the selected design.

### G2 — Host sysupdate

- [ ] Produce split partition artifacts and versioned names with UUID information in source filenames.
- [ ] Validate remote signed `SHA256SUMS`, reject unsigned/tampered sources, and confirm `@u` becomes the expected target GPT partition UUID.
- [ ] Run Host updates repeatedly with 2 slots; confirm the running Host release is protected and a complete cohort is retained.
- [ ] Interrupt updates at each transfer boundary and prove that the currently bootable cohort remains bootable.
- [ ] Test wrong source UUID, wrong Verity hash, missing signature, corrupted UKI, insufficient disk space and a validly signed downgrade.

### G3 — seed installation / persistent root / `/var` subvolume

- [ ] Implement and validate the approved way to populate the factory-created `OVOS-SEED` partition; the factory image must not contain bootstrap artifact payloads. Verify the chosen signed network/recovery/other approved source, partition identity, readonly final mount and failure/retry semantics.
- [ ] Reject altered manifest, invalid signature, absent artifact, wrong digest, wrong architecture, incompatible runtime ABI and wrong DDI type.
- [ ] Test initial boot using the factory-image UKI on XBOOTLDR; there is no temporary ESP UKI or migration step in the selected design.
- [ ] Test a fresh root Btrfs filesystem with `/var` subvolume creation, reboot with persistent `/var` state, missing root, missing/unexpected `/var` subvolume, machine-ID persistence/clone behaviour, unavailable or invalid seed acquisition source, insufficient free space on `OVOS-SEED` and interrupted seed population. Keep encrypted-root unlock/failure tests in the deferred Phase D gate until unattended unlock/recovery is selected.
- [ ] Prove regular boot does not replace newer installed images with older seeds.
- [ ] Test factory reset and demonstrate either retained-seed reinstallation or documented signed network/recovery reacquisition.

### G4 — boot counting and rollback

- [ ] Demonstrate candidate UKI trial attempts `+3-0` → `+2-1` → `+1-2` → `+0-3` and fallback to the previous good UKI.
- [ ] Prove OS/OVOS health failure prevents blessing; prove watchdog/controlled reboot advances the boot counter.
- [ ] Test loss/corruption of new `/usr`, wrong `usrhash=`, failed D-Bus, failed required Portable Service, audio-profile mismatch, boot hang and power interruption.
- [ ] Demonstrate the previous UKI selects the previous Verity-protected `/usr` slot after fallback.
- [ ] Prove that if all normal UKIs fail, recovery UKI/removable media remains usable and does not destroy encrypted state.

### G5 — Runtime/service activation rollback

- [ ] Update Runtime only; service only; service with incompatible ABI; host sysext; host confext; and one sample Layer 4 skill artifact.
- [ ] Inject signature, image-policy, compatibility and health-check failures and demonstrate retention/activation of previous valid versions.
- [ ] Validate service state/schema migration and audio-service update timing.
- [ ] Verify the on-device active-version manifest refers only to an internally compatible, health-checked combination.

## 10. Open points that must not be silently called complete

- The exact `mount.usr=dissect` + `usrhash=` behavior for two `usr` slots under the pinned systemd version.
- Whether all selected raw EROFS+Verity DDI image types are accepted by the pinned `portablectl`, `systemd-dissect`, `systemd-sysext` and `systemd-confext` image policies.
- First-boot machine-ID persistence, root Btrfs and `/var` subvolume setup/idempotence, plus the eventual device-specific root-unlock order. Production root/home encryption remains deferred.
- Final partition sizing from real Runtime, service, seed and UKI artifacts.
- The selected local manifest signature format and verifier implementation.
- The exact boot-health gating of `systemd-bless-boot.service` plus watchdog/reboot behavior.
- Component vs feature grouping and activation-coordinator interfaces for online Runtime/service/Layer 4 updates.
- Anti-rollback and production recovery signing-key policy.

## 11. Upstream references

- systemd `systemd-sysupdate`: https://www.freedesktop.org/software/systemd/man/262/systemd-sysupdate.html
- systemd `sysupdate.d`: https://www.freedesktop.org/software/systemd/man/262/sysupdate.d.html
- systemd `updatectl`: https://www.freedesktop.org/software/systemd/man/262/updatectl.html
- systemd `sysupdate.components`: https://www.freedesktop.org/software/systemd/man/262/sysupdate.components.html
- systemd `sysupdate.features`: https://www.freedesktop.org/software/systemd/man/262/sysupdate.features.html
- systemd `systemd-boot`: https://www.freedesktop.org/software/systemd/man/262/systemd-boot.html
- systemd `bootctl`: https://www.freedesktop.org/software/systemd/man/262/bootctl.html
- systemd `systemd-bless-boot.service`: https://www.freedesktop.org/software/systemd/man/262/systemd-bless-boot.service.html
- systemd `systemd-gpt-auto-generator`: https://www.freedesktop.org/software/systemd/man/262/systemd-gpt-auto-generator.html
- systemd `systemd-veritysetup-generator`: https://www.freedesktop.org/software/systemd/man/262/systemd-veritysetup-generator.html
- systemd `repart.d`: https://www.freedesktop.org/software/systemd/man/262/repart.d.html
- mkosi root Verity/A-B example: https://github.com/systemd/mkosi/blob/main/docs/root-verity.md
- UAPI.1 Boot Loader Specification: https://uapi-group.org/specifications/specs/boot_loader_specification/
- UAPI.2 Discoverable Partitions Specification: https://uapi-group.org/specifications/specs/discoverable_partitions_specification/
- UAPI.11 Verification of OS Artifacts (VOA): https://uapi-group.org/specifications/specs/verification_of_os_artifacts_specification/
- systemd Portable Services: https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md


## 12.1 Version namespaces and sysupdate components (decision refinement)

`systemd-sysupdate` binds the transfers in one target through their common `@v` version. Keep Host `usr`, `usr-verity` and UKI in the same default target/cohort. Runtime, messagebus, core, hardware sysext and hardware confext have different version namespaces and should be defined as separate sysupdate components (v262 track), each with its own `/usr/lib/sysupdate.<component>.d/*.transfer` definitions. For first boot, a signed bootstrap manifest binds the exact compatible subset and each local component source is selected via a temporary `/run/sysupdate.<component>.d/` override. The coordinator must verify file precedence and command options against the pinned v262 binary, run components independently, leave the completion marker absent after any partial failure, and prevent activation until the compatible set is validated.


### 9.1 Upstream references used for this design

- [systemd-repart(8)](https://www.freedesktop.org/software/systemd/man/latest/systemd-repart.html) — initrd operation on the block device backing `/sysroot`, incremental partition creation and existing partition behavior.
- [repart.d(5)](https://freedesktop.org/software/systemd/man/latest/repart.d.html) — match-by-GPT-type and file ordering, `CopyFiles=`, `--root=` and `--copy-source=` semantics.
- [systemd-boot(7)](https://freedesktop.org/software/systemd/man/latest/sd-boot.html) — UKI/Type #2 discovery from ESP and XBOOTLDR.
- [Boot Loader Specification](https://uapi-group.org/specifications/specs/boot_loader_specification/) — `$BOOT`, ESP and XBOOTLDR contract.
- [Discoverable Partitions Specification](https://uapi-group.org/specifications/specs/discoverable_partitions_specification/) — `usr` and `usr-verity` GPT type semantics.
- [systemd-sysupdate(8)](https://www.freedesktop.org/software/systemd/man/262/systemd-sysupdate.html) — transfer semantics and existing target partition requirement.

These references describe upstream behavior, not proof that the exact v262 development build configured in OVOS behaves as required. Pin and test the versions actually used by the image.


## Corrected partition lifecycle (2026-10-21)

The factory disk image created by mkosi includes **ESP (512 MiB), XBOOTLDR, the `OVOS-SEED` partition, `usr-A` and `usr-verity-A`**. The factory image does **not** include bootstrap artifact payloads. The ESP contains the minimal firmware boot chain and the initial signed UKI is on XBOOTLDR; there is no temporary ESP UKI and no first-boot XBOOTLDR migration. The approved acquisition/population method for the existing `OVOS-SEED` partition remains open and must pass signature/digest, retry and recovery tests. First-boot `systemd-repart`, reading the full partition definitions from immutable `/usr/lib/repart.d`, creates **`usr-B`, `usr-verity-B`, the persistent root Btrfs partition, separate `/home` and other configured GPT state partitions**. First-boot setup creates `/var` as a Btrfs subvolume within root; there is no separate `/var` GPT partition. This correction supersedes earlier text in this document that incorrectly bundled seed payloads into the factory image, treated `/var` as a standalone partition, or implied XBOOTLDR was created on first boot.



## AstrOS implementation reference — additional validation gates

The AstrOS comparison provides useful examples for `sysupdate.d` transfer patterns, version protection, UUID/slot binding, UKI boot counting and optional features. Use these as references only; retain the OVOS ESP/XBOOTLDR/OVOS-SEED layout, Host UKI + matching `/usr`/Verity cohort and functional health gate.

- [ ] Validate transfer syntax against the exact pinned systemd 262 build, including `ProtectVersion=`, `MatchPartitionType=`, `@u`, `PathRelativeTo=boot`, retention and boot counters.
- [ ] Validate Host trust model: UKI-embedded `usrhash` versus separate Verity signature partition.
- [ ] Enforce explicit image policies for Host, Runtime and service images; test invalid/unprotected/mismatched artifacts.
- [ ] Verify exact remote checksum-manifest signature filename and trust-anchor contract expected by sysupdate. Do not assume ASCII-armored `.asc` is interchangeable with documented `.gpg` naming.
- [ ] For local OVOS-SEED sources, perform signed-manifest/digest preflight independently; remote URL-source `Verify=` does not authenticate arbitrary local directories.
- [ ] Add CI fault injection for missing/invalid signature, wrong UUID, wrong Verity hash, interrupted transfer, insufficient storage and signed downgrade.

See [ASTROS-COMPARATIVE-RESEARCH.md](ASTROS-COMPARATIVE-RESEARCH.md). These tasks do not reopen the accepted partition layout or seed destination decision.
