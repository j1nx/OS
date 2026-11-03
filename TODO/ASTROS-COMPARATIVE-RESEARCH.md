# AstrOS comparative research — implementation and validation TODO

**Document type:** TODO / comparative engineering research and implementation gates  
**Status:** APPROVED FOR INVESTIGATION — no architecture changes accepted by this document alone  
**Reference:** [AstrOS Forgejo](https://code.astros-linux.org/AstrOS/AstrOS) · [GitHub mirror](https://github.com/astros-linux/AstrOS)  
**Reviewed:** 2026-11-03  
**Reference snapshot:** mirror commit `6aa74d905698daff55207d5f2dad7ace2a8faf62`  
**Primary OVOS target:** Raspberry Pi 4 / BCM2711 / aarch64  
**Follow-on targets:** Raspberry Pi 5 / BCM2712; later x86-64 UEFI Secure Boot + TPM2  
**Related:** [ARCHITECTURE](../ARCHITECTURE.md), [DEVELOPMENT](../DEVELOPMENT.md), [SECURITY](../SECURITY.md), [ENCRYPTION](../ENCRYPTION.md), [ROADMAP](../ROADMAP.md), [IMAGE-UPDATE-CHAIN](IMAGE-UPDATE-CHAIN.md), [LAYER2-4 research](LAYER2-4-IMPLEMENTATION-RESEARCH.md), [device-bound encryption](OVOS-DEVICE-BOUND-STORAGE-ENCRYPTION.md), [service hardening](SYSTEMD-SERVICE-HARDENING.md).

---

## 1. Purpose and decision boundary

AstrOS is a valuable implementation reference for systemd, mkosi, dm-verity, TPM2 and sysupdate. It is an x86-64 Arch-based desktop distribution, whereas OVOS is a Buildroot-based embedded appliance OS with a minimal Host, separate Python Runtime and independently managed OVOS services.

**This document does not authorize copying AstrOS configuration verbatim or silently reopening accepted OVOS architecture decisions.**

Retain these decisions:

- Buildroot remains authoritative for target packages, toolchain, libc, kernel integration and target ABI; mkosi assembles images.
- Host `/usr` remains immutable EROFS + dm-verity.
- ESP, XBOOTLDR and OVOS-SEED retain their accepted roles. XBOOTLDR and OVOS-SEED are factory-created; B slots, persistent root and separate home are first-boot work.
- `/var` remains a Btrfs subvolume of persistent root; `/home` remains a separate Btrfs filesystem and intended LUKS2 boundary.
- Host UKI + matching `/usr`/Verity artefacts remain one A/B release cohort.
- OVOS-SEED remains the selected bootstrap destination; secure acquisition/population remains an open engineering gate.
- Layer 2 Runtime and Layer 3 Portable Services remain distinct from Host sysext/confext.
- Production encryption remains blocked until unattended unlock, provisioning, recovery, rotation and replacement-device behavior are proven.
- OVOS boot-health must prove required Host/product functionality before blessing a new UKI.

AstrOS' most useful contributions are: signed TPM PCR policies with initrd phase restriction; separate PCR signing material; explicit Verity signature/image-policy configuration; concrete sysupdate transfer patterns and optional features; first-boot recovery-key handling; factory-reset integration; and a CI build/sign/publish pipeline.

## 2. Priority summary

| ID | Priority | Work item | Exit condition |
|---|---|---|---|
| ASTR-01 | P1 | TPM2 signed PCR policy and initrd-only policy reference | Tested on target x86-64/systemd build |
| ASTR-02 | P1 | Compare UKI-embedded usrhash with separate Verity signature | Host and DDI trust decisions backed by tests |
| ASTR-03 | P1 | Explicit image-policy and image-filter validation | Invalid/unprotected images rejected |
| ASTR-04 | P1 | sysupdate transfer implementation and A/B cohort | Install, fault injection and rollback pass |
| ASTR-05 | P1 | CI image validation and release provenance | Reproducible automated build/test pipeline |
| ASTR-06 | P2 | Signing-role separation, custody and rotation | Reviewed lifecycle and tested rotation |
| ASTR-07 | P2 | sysupdate features for optional Host add-ons | Feature lifecycle prototype passes |
| ASTR-08 | P2 | Factory reset and headless recovery lifecycle | Retention matrix and reset tests pass |
| ASTR-09 | P1 | Remote manifest signature compatibility | Exact signature contract tested fail-closed |
| ASTR-10 | P3 | mkosi configuration layering review | Host/Runtime remain reproducible |
| ASTR-11 | P3 | x86-64 Secure Boot compatibility profiles | Hardware/trust policy documented |

---

## 3. ASTR-01 — TPM2 signed PCR policy and initrd-only unlock

**Priority P1 — later x86-64 only.** This does not solve the RPi4/5 OTP-backed unlock problem.

AstrOS configures signed expected PCR policies and initrd PCR policies, with a separate PCR signing key/certificate. Its initrd systemd-repart drop-in passes `--tpm2-public-key-policyref=initrd`.

Reference files to re-check at implementation time:

- [mkosi.conf](https://github.com/astros-linux/AstrOS/blob/main/system/mkosi.conf)
- [initrd repart drop-in](https://github.com/astros-linux/AstrOS/tree/main/system/mkosi.initrd.conf)
- [root repart definition](https://github.com/astros-linux/AstrOS/tree/main/system/mkosi.images/base/mkosi.extra/usr/lib/repart.d)

### Research and prototype tasks

- [ ] Pin exact OVOS systemd/mkosi/cryptsetup versions; confirm support for `SignExpectedPcr=`, `SignInitrdPCRs=`, `SignExpectedPcrKey=`, `SignExpectedPcrCertificate=` and `--tpm2-public-key-policyref=initrd`.
- [ ] Read systemd 262 implementation/man pages for PCR policy generation, policy references, `systemd-measure`, `systemd-repart` and `systemd-cryptenroll`.
- [ ] Draw the exact x86-64 trust chain: UEFI Secure Boot → systemd-boot → signed UKI → initrd → TPM2 LUKS unlock → Host root.
- [ ] Record actual PCR measurements and event logs. Evaluate PCR7/PCR11; do not copy AstrOS PCR selections without target evidence.
- [ ] Demonstrate whether initrd policy restriction prevents release of the sealed credential to normal host userspace.
- [ ] Test separate root/home enrollments, keyslots and recovery.
- [ ] Use disposable TPM2 hardware and disposable LUKS2 volumes; never experiment on production data.
- [ ] Test cold/warm boot, modified UKI/initrd/command line, changed Secure Boot state, firmware update, bootloader update and rollback.
- [ ] Test signed policy updates for authorized UKI changes without broadening policy.
- [ ] Measure unlock latency and document failure behavior.

### Key separation

Keep private-key roles explicit and separately controlled for Secure Boot, UKI signing, dm-verity signing, TPM PCR-policy signing, release-manifest signing, per-device LUKS unlock and recovery. Define custody, access control, audit, rotation, revocation, backup and emergency recovery for every role. Do not put device secrets or recovery keys in generic images, source control, public manifests or ordinary CI logs.

### Exit criteria

- [ ] Complete TPM2 unlock demonstrated on actual target x86-64 hardware.
- [ ] Initrd-only policy behavior demonstrated, not inferred from configuration.
- [ ] Authorized UKI update and rollback preserve availability.
- [ ] Unauthorized boot changes fail closed.
- [ ] Independent root/home recovery works.
- [ ] Security review approves policy and key lifecycle.

---

## 4. ASTR-02 — Host and DDI Verity trust-model comparison

**Priority P1 — Host `/usr`, Layer 2 Runtime and Layer 3/4 images.**

AstrOS uses EROFS data, dm-verity hash tree and a separate `usr-verity-sig` partition, with an image policy requiring `usr=signed`. OVOS currently investigates a different Host binding: a signed UKI containing the expected `usrhash=`, with dm-verity validating EROFS. A separate Verity signature may be more suitable for independently stored Runtime/service DDIs.

| Model | Description | Question |
|---|---|---|
| A | Signed UKI embeds Host `usrhash` | Does the complete boot/discovery path enforce correct pairing? |
| B | Separate `usr-verity-sig` | Is explicit policy worth extra partition/update coupling? |
| C | Per-DDI Verity signature | Is this the right trust mechanism for Runtime/services? |

### Tasks

- [ ] Pin exact systemd 262 implementation and relevant image-policy/UAPI specifications.
- [ ] Build disposable Host images for A and B from identical EROFS payloads.
- [ ] Validate GPT type GUIDs, labels, Verity root hash, signature payload and UKI metadata.
- [ ] Verify policy semantics for `verity`, `signed`, `encrypted`, `unprotected`, `absent` and `unused`.
- [ ] Verify that `signed` requires Verity integrity plus a trusted signature of the Verity root hash on the pinned build.
- [ ] Evaluate `systemd.image_policy=` and `systemd.image_filter=` for OVOS labels and A/B discovery.
- [ ] Test modified data, modified Verity tree, missing/invalid signature, wrong key, wrong slot and mismatched UKI/hash.
- [ ] Repeat applicable tests for Runtime and Portable Service DDIs.
- [ ] Confirm policy enforcement by `systemd-dissect`, `portablectl`, `systemd-sysext` and `systemd-confext`.
- [ ] Record storage overhead, update coupling, boot cost and key-rotation impact.

### Decision rule

Do not add a Host signature partition merely because AstrOS has one. Select the simplest model that proves authenticity and correct pairing. Independently stored Runtime/service images require their own trust chain; a signed Host UKI does not authenticate arbitrary sibling files.

### Exit criteria

- [ ] Written decision compares A/B/C separately for Host and DDI classes.
- [ ] Positive and negative image-policy tests pass on pinned systemd.
- [ ] Update/rollback install matching data, Verity and signature artefacts as one integrity cohort.
- [ ] ARCHITECTURE, SECURITY and update documentation agree.

---

## 5. ASTR-03 — Explicit image policy and image filtering

**Priority P1.** Immutable image production must be paired with consumer-side enforcement.

- [ ] Inventory all Host, Runtime, Portable Service, sysext and confext image consumers.
- [ ] Define per-class policy: required signed Verity, encryption, permitted absent partitions and filesystem types.
- [ ] Define expected partition GUIDs, labels and slot relationships.
- [ ] Evaluate image filtering to prevent discovery of stale, unexpected or unrelated partitions.
- [ ] Inspect resolved policy on the running system using tools supported by the pinned systemd.
- [ ] Test rejection of unprotected images, unsigned Verity metadata, wrong keys, unexpected layouts and incompatible extension-release metadata.
- [ ] Confirm no production consumer falls back to permissive/trusted image policy.
- [ ] Capture effective policy in CI and non-secret diagnostics.

**Exit:** every production image consumer has an explicit policy and negative tests prove invalid/unprotected images are rejected.

---

## 6. ASTR-04 — sysupdate transfers and A/B cohort

**Priority P1.** Use AstrOS as a syntax/behavior reference for `MatchPattern`, `ProtectVersion`, UUID binding (`@u`), `MatchPartitionType`, boot-relative UKI paths, retention and boot counting. Do not copy its disk layout.

- [ ] Validate transfer syntax against exact pinned systemd 262.
- [ ] Implement Host UKI + `usr-A/B` + matching Verity/signature transfers as one release cohort.
- [ ] Cross-check source partition UUID, target slot and release version.
- [ ] Validate `ProtectVersion=`, `InstancesMax=`, `TriesLeft=` and `TriesDone=`.
- [ ] Confirm factory image and first update use identical naming/slot rules.
- [ ] Inject interruption, insufficient space, wrong source UUID, wrong Verity hash, missing signature and duplicate version.
- [ ] Prove partial cohorts cannot activate.
- [ ] Retain OVOS health gate: kernel/userspace startup is insufficient to bless a new UKI.
- [ ] Prove health failure triggers controlled reboot/watchdog so boot counting advances.
- [ ] Test Host rollback independently of Runtime/service component rollback.
- [ ] Document anti-rollback separately from A/B rollback.

**Exit:** actual factory image passes A/B update on physical target; fault injection retains known-good slot or enters documented recovery; blessing occurs only after OVOS health passes.

---

## 7. ASTR-05 — CI image validation and release provenance

**Priority P1.** AstrOS Woodpecker CI is a useful starting point, not a complete OVOS release acceptance suite.

- [ ] Design CI around existing Buildroot Host/Runtime outputs; do not introduce a parallel target package owner.
- [ ] Pin Buildroot, br2-external, kernel, systemd, mkosi, host tools and external source hashes.
- [ ] Preserve build configuration, merged kernel config, package inventory, Runtime ABI manifest and artifact hashes.
- [ ] Validate GPT types, sizes, labels, UUID relationships, filesystems and factory-vs-first-boot partition presence.
- [ ] Validate UKI signature, command line, embedded metadata and Verity pairing.
- [ ] Validate image-policy and negative image-policy cases.
- [ ] Validate Runtime ABI, Python SOABI and extension-release compatibility.
- [ ] Run QEMU boot and service smoke tests for each profile.
- [ ] Exercise update, interrupted update, rollback, invalid signature and low-storage paths.
- [ ] Add physical HIL acceptance for RPi4/RPi5 boot, audio and storage.
- [ ] Generate SBOM, build provenance, signed release manifest and immutable artifact digests.
- [ ] Separate untrusted PR builds from protected release signing; production private keys must not reach general PR jobs.
- [ ] Use least-privilege credentials for build, signing and publishing.
- [ ] Test exact checksum-manifest signature filename and trust-anchor behavior expected by sysupdate.
- [ ] Retain release metadata and previous known-good artifacts according to recovery policy.

Recommended stages: source/tool verification → Buildroot Host/Runtime → manifests/SBOM/provenance → partition/image validation → UKI/Verity/signature validation → QEMU boot → update/rollback/fault injection → protected signing → publication → hardware acceptance.

**Exit:** CI fails on invalid signatures, wrong ABI, malformed GPT, failed boot or failed rollback; signing is isolated; provenance identifies exact sources, tools and digests.

---

## 8. ASTR-06 — Signing-key separation, custody and rotation

**Priority P2.**

- [ ] Inventory Secure Boot, UKI, Verity, PCR policy, release manifest, device unlock and recovery key roles.
- [ ] Document which public trust anchors may be shared and which private keys must remain separate.
- [ ] Define offline/hardware-backed custody, authorized operators and audit trail.
- [ ] Define rotation, revocation, emergency replacement and recovery for every role.
- [ ] Document Secure Boot database changes and PCR7 impact.
- [ ] Document UKI/initrd updates, PCR11 impact and signed policy updates.
- [ ] Test key rotation while retaining a known-good boot.
- [ ] Define order for firmware trust, UKI, PCR policy, TPM enrollment and rollback.
- [ ] Keep recovery credentials outside the device and encrypted-data trust domain.

**Exit:** reviewed key lifecycle and compromise-response procedure; rotation/rollback tested on disposable hardware.

---

## 9. ASTR-07 — sysupdate features for optional Host add-ons

**Priority P2.** AstrOS demonstrates sysupdate features for optional Host extensions. OVOS should use this only for optional Host functionality that intentionally tracks a Host release.

- [ ] Identify a justified optional Host add-on (driver/firmware/hardware integration).
- [ ] Decide whether it tracks Host release or is independently versioned.
- [ ] Prototype sysupdate feature selection and transfer definitions on pinned systemd.
- [ ] Validate sysext/confext image policy, compatibility metadata and signatures.
- [ ] Test install, activation, deactivation, update, rollback and missing-feature behavior.
- [ ] Ensure optional content cannot replace core Host files or weaken service policy.
- [ ] Keep machine-profile generator authority unchanged.
- [ ] Document feature vs component vs extension image vs service boundary.

**Boundary:** Host add-ons may use features/sysext/confext; Runtime and independently versioned Portable Services remain separate; skills/plugins/models remain Layer 4 artefacts. A sysext is not a Portable Service or process isolation boundary.

---

## 10. ASTR-08 — Factory reset, first boot and recovery

**Priority P2.** AstrOS combines repart factory-reset support with first-boot recovery-key presentation. OVOS needs a headless-capable, data-boundary-aware lifecycle.

- [ ] Define retention matrix for Host slots, root, `/var`, separate `/home`, OVOS-SEED and provisioning metadata.
- [ ] Specify reset modes: Host reinstall, Runtime/service reset, application-state reset, user-data wipe, full factory reset.
- [ ] Define which operations retain/recreate machine-id, device identity, LUKS headers, TPM enrollment and recovery credentials.
- [ ] Evaluate `FactoryReset=yes` on pinned systemd; do not apply blindly to user data.
- [ ] Define first-boot idempotency and interrupted-reset recovery.
- [ ] Define recovery-key handover for headless devices; do not assume display/keyboard.
- [ ] Do not report provisioning success until recovery material is transferred and acknowledged.
- [ ] Test root recreation with `/var` subvolume, independent home creation, seed retention and machine identity.
- [ ] Test storage/board replacement, provider failure and missing recovery credential.
- [ ] Document flash secure-erase limitations and cryptographic erase via key destruction.

**Exit:** reset/retention approved, interrupted operations recover, headless recovery handover works, no reset destroys the only recovery route.

---

## 11. ASTR-09 — Remote release-manifest signature compatibility

**Priority P1.** The inspected AstrOS Woodpecker pipeline creates an ASCII-armored detached signature named `SHA256SUMS.asc`. Systemd-sysupdate URL-file verification documentation describes `SHA256SUMS.gpg`. This is a pipeline observation, not proof AstrOS releases are broken; verify current upstream publication and download behavior.

- [ ] Confirm exact signature filename and format expected by pinned sysupdate.
- [ ] Verify release server publishes expected checksum and detached signature names.
- [ ] Verify configured trust anchor is the intended release-manifest key.
- [ ] Test valid manifest, missing/wrong filename, invalid signature, wrong key, modified checksum and modified payload.
- [ ] Confirm verification precedes installation/activation.
- [ ] Test key rotation/revocation where supported.
- [ ] For local OVOS-SEED sources, implement signed-manifest/digest preflight separately; remote URL-source `Verify=` does not authenticate arbitrary local directories.
- [ ] Record verification result and digest without logging secrets.

**Exit:** real release download verifies using production-equivalent client config; every negative test fails closed; remote/local source contracts are documented separately.

---

## 12. ASTR-10 — mkosi configuration layering

**Priority P3.** AstrOS' base/optional image configuration layout is a useful organizational pattern, but Buildroot remains the target package owner.

- [ ] Review mkosi configuration for Host, Runtime and future recovery/installer images.
- [ ] Identify common settings vs image-specific settings.
- [ ] Ensure Runtime images use only Buildroot Runtime artifacts/manifests.
- [ ] Ensure Host assembly cannot import Python or Runtime-only packages.
- [ ] Ensure mkosi does not fetch/rebuild target packages outside pinned Buildroot ownership.
- [ ] Document build dependencies and artifact hand-off contracts.
- [ ] Keep factory-time repart definitions distinct from runtime/first-boot definitions.

**Exit:** configuration is easier to audit; Host and Runtime remain independently reproducible; package ownership is unchanged.

---

## 13. ASTR-11 — x86-64 Secure Boot compatibility profiles

**Priority P3; later platform enablement.** AstrOS documents profiles with and without Microsoft UEFI CA trust. This can affect third-party UEFI OpROMs but expands the trust set.

- [ ] Define x86-64 hardware classes and firmware trust assumptions.
- [ ] Inventory GPU, storage and network OpROM dependencies.
- [ ] Decide whether OVOS supports only its controlled trust store or an optional Microsoft UEFI CA compatibility profile.
- [ ] Document expanded trust implications.
- [ ] Test Secure Boot enrollment, device initialization and TPM PCR behavior under each profile.
- [ ] Document enrollment, revocation, recovery and factory reset.

**Exit:** hardware/trust profiles explicit; Microsoft CA trust never added implicitly; TPM unlock only works under intended measured boot policy.

---

## 14. Explicitly retained OVOS decisions

AstrOS does not reopen the following:

1. Buildroot target package/toolchain authority; mkosi image assembly.
2. RPi4 primary target; RPi5 separately qualified.
3. Host `/usr` EROFS + dm-verity.
4. ESP, XBOOTLDR and OVOS-SEED roles.
5. XBOOTLDR and OVOS-SEED factory-created; B slots, persistent root and separate home first-boot work.
6. `/var` Btrfs subvolume of persistent root.
7. `/home` separate Btrfs filesystem and LUKS2 boundary.
8. Host UKI + matching `/usr`/Verity A/B cohort.
9. OVOS-SEED bootstrap destination; secure population/acquisition unresolved.
10. Layer 2 Runtime and Layer 3 Portable Services separate from Host sysext/confext.
11. Machine-profile-driven audio selection remains authoritative.
12. Production encryption blocked until provider, provisioning, recovery and rotation accepted.
13. No insecure unattended-unlock downgrade on unsupported hardware.

---

## 15. Recommended implementation order

1. ASTR-09 — remote manifest verification contract.
2. ASTR-03 — image-policy enforcement.
3. ASTR-02 — Host/DDI Verity trust-model comparison.
4. ASTR-04 — sysupdate transfer implementation.
5. ASTR-05 — CI validation, developed alongside image/update work.
6. ASTR-01 — TPM2 initrd-only PCR policy on x86-64; do not block current Layer 2 work.
7. ASTR-06 — key lifecycle.
8. ASTR-07 — optional Host features.
9. ASTR-08 — factory reset/recovery.
10. ASTR-10/11 — mkosi organization and x86 hardware profiles.

Do not block active Layer 2 Runtime implementation on later x86-64 TPM research.

---

## 16. Reference material

AstrOS:
- [Official Forgejo repository](https://code.astros-linux.org/AstrOS/AstrOS)
- [GitHub mirror](https://github.com/astros-linux/AstrOS)
- [mkosi configuration](https://github.com/astros-linux/AstrOS/tree/main/system)
- [repart definitions](https://github.com/astros-linux/AstrOS/tree/main/system/mkosi.repart)
- [runtime repart definitions](https://github.com/astros-linux/AstrOS/tree/main/system/mkosi.images/base/mkosi.extra/usr/lib/repart.d)
- [sysupdate transfers](https://github.com/astros-linux/AstrOS/tree/main/system/mkosi.images/base/mkosi.extra/usr/lib/sysupdate.d)
- [initrd systemd drop-ins](https://github.com/astros-linux/AstrOS/tree/main/system/mkosi.initrd.conf)
- [Woodpecker pipeline](https://github.com/astros-linux/AstrOS/blob/main/.woodpecker/build_deploy.yml)

Systemd/UAPI:
- [TPM2 PCR policies](https://systemd.io/TPM2_PCR_POLICY/)
- [systemd-measure 262](https://www.freedesktop.org/software/systemd/man/262/systemd-measure.html)
- [systemd-repart 262](https://www.freedesktop.org/software/systemd/man/262/systemd-repart.html)
- [systemd-cryptenroll 262](https://www.freedesktop.org/software/systemd/man/262/systemd-cryptenroll.html)
- [sysupdate.d 262](https://www.freedesktop.org/software/systemd/man/262/sysupdate.d.html)
- [systemd image policy 262](https://www.freedesktop.org/software/systemd/man/262/systemd.image-policy.html)
- [portablectl 262](https://www.freedesktop.org/software/systemd/man/262/portablectl.html)
- [UAPI Boot Loader Specification](https://uapi-group.org/specifications/specs/boot_loader_specification/)
- [UAPI Discoverable Partitions](https://uapi-group.org/specifications/specs/discoverable_partitions_specification/)
- [UAPI Verification of OS Artifacts](https://uapi-group.org/specifications/specs/verification_of_os_artifacts_specification/)

---

## 17. Review and acceptance record

**Conclusion:** AstrOS is an implementation reference, not an alternative OVOS architecture. Its most useful contributions are signed TPM PCR policies with initrd phase restriction, explicit Verity/image-policy configuration, sysupdate transfer patterns and CI build/sign/publish practices.

**Implementation rule:** every task must record exact source commit, systemd/mkosi version, hardware, commands, expected and observed results, and artifact hashes. A configuration snippet alone does not close an acceptance gate.

**Status rule:** when an item is implemented, update this TODO, its canonical companion document and ROADMAP.md together. Do not mark work complete based only on QEMU when acceptance requires physical hardware or TPM behavior.
