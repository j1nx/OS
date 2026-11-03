# OpenVoiceOS Immutable OS — Data-at-Rest Encryption & Device Provisioning

**Document type:** GitHub issue body  
**Status:** POLICY ACCEPTED — production root/home encryption BLOCKED until unattended per-device unlock and recovery are designed and tested  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Milestone:** M13 — encrypted persistent storage and device provisioning  
**Reviewed:** 2026-10-30  
**Related documents:** README.md (project overview), DEVELOPMENT.md (technical implementation status), ARCHITECTURE.md, SECURITY.md, ROADMAP.md, PERFORMANCE.md, TODO/IMAGE-UPDATE-CHAIN.md, TODO/SYSTEMD-SERVICE-HARDENING.md

---

## 1. Objective

Add confidentiality for persistent OVOS data without weakening the existing immutable-OS trust model. The project must distinguish:

- **Authenticity and integrity:** Secure Boot, signed UKI, dm-verity and independent verification of Runtime/service artifacts.
- **Confidentiality at rest:** LUKS2 encryption for persistent data, with device-specific key provisioning.
- **Runtime access control:** systemd identities, credentials, filesystem/device/network sandboxing and least privilege after storage is unlocked.

Encryption protects offline/lost-storage scenarios. It does not stop a privileged attacker or compromised service from reading data that is already unlocked and accessible during runtime.

## 2. Accepted architecture policy

1. **Encrypt persistent confidential data with LUKS2.** The target is one LUKS2 boundary around the persistent Btrfs root `/` (which contains `/etc` and the `/var` subvolume), plus an independent LUKS2 volume for `/home`. Runtime and Portable Service images must reside inside the selected encrypted persistent-storage boundary. This is target policy, not an implemented production configuration.
2. **Use device-specific key material.** Production device-volume keys/unlock material must not be shared across devices or embedded in the generic release image.
3. **Keep pre-boot artifacts readable and secret-free.** The ESP, systemd-boot, UKI and other required pre-boot components cannot depend on unlocking the data volume they need to unlock. They must be authenticated/signed as supported and must contain no device credentials or persistent-data keys.
4. **Do not default to LUKS for immutable Host `/usr`.** Keep the immutable EROFS payload publicly readable and protect authenticity/integrity through the signed boot chain and dm-verity. Encryption is not a substitute for integrity verification.
5. **Keep secrets out of factory defaults.** Generic `/usr/share/factory` content, `/etc` templates, initrd, source control, logs and release manifests must not contain real device credentials or keys. Persist secrets only in the selected encrypted storage or use an appropriate systemd credential/external-secret mechanism.
6. **Prefer zswap in front of a backing swap device when tiered swap is desired.** Do not use plaintext disk-backed swap in production. Evaluate per-boot randomized dm-crypt swap as a candidate; use zram-only only if a deliberate no-disk-swap architecture is selected together with a tested early OOM policy.
7. **Per-image encryption is optional, not the default.** First encrypt the storage holding installed images. Runtime/service artefacts are selected as raw EROFS + Verity images; store installed copies under encrypted persistent storage (initial candidate: `/var/lib/portables/`, `/var/lib/ovos/extension-store/`, `/var/lib/ovos/confext-store/`; only the selected active sysext/confext image is exposed in `/var/lib/extensions/` or `/var/lib/confexts/`). Encrypt an image independently only when a separate confidentiality requirement justifies extra complexity.
8. **Keep seed artifacts out of the factory image.** The `OVOS-SEED` GPT partition is present in the factory-image layout as the dedicated public bootstrap destination, but the bootstrap artifact payload itself is not bundled into that image. The approved source/acquisition and population path remains open and must include signed manifest/digest verification, idempotent retry and recovery for missing or invalid contents. Do not silently copy the payload into immutable `/usr/share/factory`, ESP or XBOOTLDR, and do not assume `CopyFiles=` can repopulate a partition that already exists. The partition contains no device keys, credentials or user data; installed Runtime/service copies are intended to reside within the persistent root LUKS2 boundary after its unattended unlock/recovery gate passes.

These are architecture-policy decisions, not a claim that encrypted storage is implemented. Production root/home encryption is blocked until a fully unattended, per-device unlock and recovery mechanism is designed and tested. The device-bound unlock mechanism and final Portable Service storage boundary remain open. The 2026-10-20 decision selects raw EROFS+Verity image artefacts and `systemd-sysupdate` for first-boot seeding. The target is to store Portable Service images under `/var/lib/portables/`, and versioned sysext/confext candidates in private `/var/lib/ovos/extension-store/` and `/var/lib/ovos/confext-store/`; these paths are not protected by production root encryption until that gate passes. Only the single selected active image per extension is exposed under `/var/lib/extensions/` or `/var/lib/confexts/`, because putting every retained version in those discovery directories risks merging them together. A dedicated encrypted `OVOS-CONTENT` DDI is deferred unless measurements/lifecycle needs justify it. The read-only `OVOS-SEED` partition is present in the factory layout, but bootstrap artifact payloads are deliberately not bundled into that image; their signed acquisition/population path remains open. Once populated, the seed content is public release material, not device secret storage.

## 3. Target storage policy

| Area | Target policy | Notes |
|---|---|---|
| ESP / systemd-boot / UKI / required pre-boot files | Readable, authenticated/signed where supported, no secrets | Required to begin boot before data volumes are unlocked |
| Immutable Host `/usr` | EROFS + dm-verity; no default LUKS layer | Protect software integrity rather than hiding public software |
| Root `/` including `/etc` and `/var` subvolume | One LUKS2 volume, device-specific unattended unlock | Production implementation blocked until unlock, recovery and provisioning pass the design gate |
| `/home` | Independent LUKS2 volume, device-specific unattended unlock | Target policy; production implementation blocked by the same unlock/recovery gate |
| Installed Runtime and Portable Service image storage | Target location is `/var/lib/portables/` on persistent root | Protected by the target LUKS2 root boundary only after that design passes the unattended unlock/recovery gate; a separate `OVOS-CONTENT` DDI remains deferred |
| `/etc` and credentials | No secrets in generic/factory defaults | Persist secret-bearing state in encrypted storage or supply runtime credentials from a protected source |
| `/run`, temporary state | Volatile by design | Check that sensitive data is not inadvertently written to persistent unencrypted paths |
| Swap, coredumps, crash dumps, logs | zswap-first with per-boot encrypted backing swap is the target direction | QEMU swap activation/reboot/stop/restart prototype passed; production failure-path, hardware and workload acceptance remain open. Audit dumps/logs separately |

Because `/var` is a Btrfs subvolume within root, it is not a separate machine-ID-derived GPT DDI. The outstanding identity work is first-boot `/etc/machine-id` creation and persistence on writable root, clone behaviour, initrd-to-host handoff and repart idempotence. LUKS root encryption stays blocked until an unattended per-device unlock and recovery design is accepted.

The concrete seed layout and first-boot/update ordering are documented in [`IMAGE-UPDATE-CHAIN.md`](TODO/IMAGE-UPDATE-CHAIN.md). The bootstrap seed partition is public release content, not a replacement for encrypted persistent storage.

## 4. Device-bound unlock options

No production unlocking option is selected yet.

### Option A — Raspberry Pi Secure Boot Provisioner / OTP-backed device secret

Raspberry Pi's [Secure Boot Provisioner](https://github.com/raspberrypi/rpi-sb-provisioner) documents supported client platforms including Compute Module 4/4S and combines verified boot with LUKS2 and an OTP-associated device-unique secret. Do not infer support for the ordinary Raspberry Pi 4 Model B without explicit source evidence ([official security architecture](https://www.raspberrypi.com/documentation/security/security-architecture.html)). This is a promising candidate, but its documented deployment provisions a signed Raspberry Pi boot environment and encrypted OS/root image. Compatibility with the project's own Raspberry Pi firmware → EDK2 UEFI → systemd-boot → UKI chain, separate immutable `/usr` and encrypted data volumes, and the required `/var` unlock order has not been proven. Do not assume the stock flow can be inserted unchanged; an adapted provisioning/initrd integration may be necessary.

### Option B — systemd/cryptsetup LUKS2 with TPM2

`systemd-cryptenroll` supports TPM2-backed LUKS2 unlock and PCR policy, including signed PCR policies that can permit authorized UKI updates. Do not assume the current RPi4 target includes a discrete TPM2; an external module/interface may be required. Test the real boot measurements and recovery behaviour.

TPM2 measured boot/attestation is a separate architecture choice. It remains deferred until the signed boot + Verity chain is established and must not be conflated with the mechanism used to unlock encrypted data.

### Option C — passphrase/FIDO2/recovery key

A manual passphrase or FIDO2 key may be documented as an explicit maintenance/recovery path only if the product accepts physical presence. It is not a valid normal boot route for OVOS and does not meet the unattended appliance requirement. A recovery key must be high entropy and stored outside the device under a documented custody procedure.

### Selection criteria

Compare options using:

- compatibility with the existing EDK2/UEFI/systemd-boot/UKI sequence;
- authenticating the early-boot environment before it gains access to device-specific key material;
- fully unattended normal boot, where required;
- resistance to offline storage extraction and boot-artifact replacement;
- PCR/UKI update behaviour and authorized rollback;
- recovery when TPM/OTP access, a token or a key slot is unavailable;
- manufacturing/provisioning cost and supportability across RPi4, RPi5 and x86_64;
- a testable rotation, revocation and factory-reset lifecycle.

## 5. Generic build vs per-device provisioning

The release build and device provisioning are separate trust domains. Normal boot remains unattended; manual passphrase entry is not an acceptable production unlock path.

1. Build a generic image with no production volume key, real device credential or shared master secret.
2. During controlled factory provisioning, generate unique key material and initialize the device's LUKS2 volume(s).
3. Enroll the approved primary unlock mechanism and a recovery method according to a documented policy.
4. Verify that the device can unlock, that recovery works, and that no bootstrap key remains exposed in the image or ordinary logs.
5. Bind unlock policy to the validated boot state only after the boot-measurement/update scheme is understood.
6. Record device/volume identifiers and non-secret provisioning metadata in the device manifest; do not publish secret material in build provenance.
7. Define re-provisioning, volume replacement, key rotation, revocation, factory reset, RMA and end-of-life procedures.

A build-time mkosi passphrase or key-file is an image-construction input, not an unattended production provisioning design. Never commit `mkosi.passphrase` or equivalent production secrets. Restrict permissions and keep prototype secrets out of release artifacts.

## 6. mkosi PR #4484 and encrypted Portable Service images

[systemd/mkosi PR #4484](https://github.com/systemd/mkosi/pull/4484) was merged into `systemd/mkosi:main` on 2026-10-16. It allows user-provided `systemd-repart` definitions to be used for extension and Portable Service images instead of always relying on mkosi's built-in definitions. The change enables custom partition policy for these image types, including experimentation with `systemd-repart` encryption/Verity combinations and their required sizing.

Important limits:

- The PR does **not** add a universal top-level mkosi `Encrypt=` option for every image type.
- It does **not** create a device-specific production key, provision a TPM/OTP secret, or implement runtime unlock/recovery.
- The PR notes that a Verity hash partition for encrypted data cannot rely on `Minimize=` in the usual way; size the relevant data partition explicitly (for example with `SizeMaxBytes=`) and validate the generated layout.
- Pin mkosi and `systemd-repart` versions. Confirm that the project version contains PR #4484 and supports the exact directives before depending on it.
- Verify image construction, partition sizing, unlock, Verity verification, Portable Service activation, update, rollback and recovery end to end.

The default policy is encrypted storage containing immutable and signed/Verity-verified images. The image's activation policy must explicitly require the selected protection level; systemd's default image policies accept unprotected images, so defaults alone do not prove signature/Verity enforcement. See [`SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md) for the `systemd.image-policy(7)`, `RootImagePolicy=`, `ExtensionImagePolicy=` and sysext/confext activation contract. Add per-image encryption only if the threat model requires confidentiality even when the image is copied outside the encrypted content store, and only after the key lifecycle is specified.

## 7. Required interaction with other architecture contracts

### `/var` and machine identity

- Unlock must occur early enough for `/var` to be mounted.
- The initrd and host must agree on the intended machine ID.
- `/var` is a Btrfs subvolume inside root, not a separate GPT DDI. Keep first-boot machine-ID persistence, clone behaviour, initrd/host handoff and repart idempotence as explicit acceptance tests; do not weaken unrelated identity/integrity checks.
- Test fresh install, reboot, update, A/B slot switch, clone, factory reset, missing/foreign `/var`, failed unlock and volume replacement.

### Immutable code and integrity

- Secure Boot authenticates the boot chain; dm-verity validates immutable filesystem content.
- Runtime/service artifacts stored separately must be validated independently of the Host UKI signature.
- A hash/manifest is not a substitute for signature verification where artifact authenticity is required.

### Secrets and configuration

- Do not persist Wi-Fi credentials, API tokens, HiveMind secrets, pairing keys or other private state in generic image content.
- Ensure first-boot factory copying does not copy real secrets from the build host.
- Audit journald, crash dumps, diagnostics and backup/export paths for secrets.

### Swap confidentiality and write reduction

The memory-management direction is zswap in front of the disk-backed swap tier, rather than zram plus disk swap. In the current QEMU kernel, zswap is enabled with LZ4, a 20% pool cap, and the shrinker disabled. The bounded pressure test observed zswap pages stored, but its final counters and block-device measurements did not demonstrate reduced disk writes. The test plan therefore remains partial; zswap activity is demonstrated, write reduction is not. The compression layer itself is not a confidentiality control.

The current QEMU prototype uses a raw `linux-generic` GPT backing partition, then opens it as a per-boot plain dm-crypt mapping using `/dev/urandom` and formats swap on the mapper at activation. It has passed QEMU tests for exclusive mapper activation, reboot/reinitialization, stop/teardown and restart; the raw backing partition was not listed as active swap. This prototype does not use `/etc/crypttab`, which cannot be assumed to exist before root is mounted in the `/usr`-only architecture. Continue to validate failure paths and physical-target behaviour; do not store a persistent key or production credential in the image.

Keep the current 1 GiB swap capacity as a measured baseline. Partition size alone does not determine write count; do not shrink it solely to claim reduced wear. Swap use and actual block-device writes must be measured under pressure. The current measured zswap pool cap is 20%, `compressor=lz4`, and `shrinker_enabled=N`; write reduction remains unproven. `FactoryReset=yes` causes a partition to be recreated in factory-reset mode; it is not by itself a directive to erase and recreate the partition on every ordinary boot. Confirm how the current repart invocation is triggered.

## 8. Implementation plan

1. **Baseline:** record the exact mkosi, systemd-repart, cryptsetup and kernel revisions/configuration in use.
2. **Unlock design gate:** keep production LUKS2 for root + `/var` and independent `/home` blocked until an unattended per-device unlock mechanism, recovery path and provisioning lifecycle are designed and tested. Do not treat manual CLI password entry or a key embedded in the image as the normal boot design.
3. **Identity:** test first-boot `/etc/machine-id` creation/persistence, clone behaviour, initrd-to-host handoff and repart idempotence on the persistent root; `/var` is a subvolume, not a separate DDI.
4. **Hardware unlock:** prototype Option A and/or B on the actual RPi4 boot architecture; maintain a recovery route.
5. **Content storage:** decide `OVOS-CONTENT` DDI versus `/var/lib/...` storage on root and test the lifecycle; do not call it encrypted until the root LUKS2 implementation passes the unattended unlock/recovery gate.
6. **mkosi integration:** validate custom repart definitions for image types that actually require them; test Verity sizing and signatures.
7. **Operational lifecycle:** implement factory provisioning, recovery, rotation, revocation, factory reset, RMA and replacement-disk handling.
8. **Performance:** measure the storage cipher on the target medium and test audio/wake-word latency under encrypted I/O pressure.
9. **CI:** add secret-leak checks, image layout checks, unlock/boot tests, update/rollback tests and release-conformance checks.
10. **Swap:** retain the passing QEMU prototype evidence for encrypted per-boot backing swap. Still test failure/partial-activation paths, factory-reset behavior, cold-boot recovery and physical-target behavior; verify that only the encrypted mapping can become active and that no raw plaintext swap is activated.

## 9. Acceptance criteria

- [ ] Generic release artifacts contain no shared production volume key or real device secret.
- [ ] Per-device LUKS2 key material is unique, provisioned through the approved process and recoverable under the documented policy.
- [ ] The root volume (protecting `/etc` and `/var` as a subvolume) and independent `/home` volume are encrypted and mounted reliably after the unattended unlock/recovery gate passes.
- [ ] Portable Service/Runtime content is stored on the selected encrypted root or separate content boundary once production encryption is implemented.
- [ ] The unlock flow is compatible with the project's signed boot chain and has been tested against authorized UKI update and rollback.
- [ ] First-boot `/etc/machine-id` persistence, root/`/var` subvolume behaviour, A/B switching, cloning and factory reset pass their test matrix.
- [ ] Recovery works for missing/failed unlock hardware, bad PCR state, a lost primary token and a replaced storage device, according to the supported product polic.
- [ ] Key rotation, revocation, RMA and end-of-life handling are documented and tested.
- [ ] LUKS2, dm-verity and image signatures work together as configured; custom repart images are validated with the pinned mkosi/systemd version.
- [ ] No sensitive values leak into unencrypted factory defaults, pre-boot files, source control, logs, dumps, swap or release artifacts.
- [ ] If disk-backed swap is enabled, its backing media is encrypted at runtime (or an explicit threat-model exception is approved); the raw partition is never activated in plaintext alongside its mapper.
- [ ] Encrypted swap setup/teardown, cold boot, reboot, factory reset and failure cases pass with the pinned systemd/repart/cryptsetup stack.
- [ ] Unlock time, encrypted I/O performance, CPU use, boot time and audio/wake-word latency pass measured target thresholds.

## 10. Open architecture decisions

| ID | Decision | Current status |
|---|---|---|
| AD-16 | Encrypt persistent confidential data with per-device LUKS2; leave `/usr` integrity-protected rather than default-LUKS-encrypted | Policy accepted; implementation open |
| AD-17 | Dedicated `OVOS-CONTENT` partition versus portable-image storage under `/var/lib` on root | Open; compare lifecycle, update/rollback and provisioning implications |
| AD-18 | Device-bound unlock method | Open; compare OTP/Provisioner, TPM2/cryptenroll and physical-presence/recovery options against the project's boot chain |

## 11. External sources

- mkosi PR #4484, merged 2026-10-16: https://github.com/systemd/mkosi/pull/4484
- mkosi Verity-protected root and sample repart definitions: https://github.com/systemd/mkosi/blob/main/docs/root-verity.md
- mkosi manual / passphrase file requirements: https://github.com/systemd/mkosi/blob/main/mkosi/resources/man/mkosi.1.md
- systemd-repart: https://www.freedesktop.org/software/systemd/man/latest/systemd-repart.html
- systemd-cryptenroll: https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptenroll.html
- Raspberry Pi security architecture: https://www.raspberrypi.com/documentation/security/security-architecture.html
- Raspberry Pi Secure Boot Provisioner documentation: https://www.raspberrypi.com/documentation/security/secure-boot-provisioner.html
- Raspberry Pi Secure Boot Provisioner source / supported device families: https://github.com/raspberrypi/rpi-sb-provisioner
- Raspberry Pi 4 provisioning guidance: https://github.com/raspberrypi/rpi-sb-provisioner/blob/main/docs/device-guidance/pi4.md
- systemd machine-ID / `/var` issue #36789: https://github.com/systemd/systemd/issues/36789
- Chris Down, [*Debunking zswap and zram myths*](https://chrisdown.name/2026/03/24/zswap-vs-zram-when-to-use-what.html)
- Linux kernel, [zswap documentation](https://www.kernel.org/doc/html/latest/admin-guide/mm/zswap.html)
- systemd 262, [crypttab](https://www.freedesktop.org/software/systemd/man/262/crypttab.html) and [systemd-repart](https://www.freedesktop.org/software/systemd/man/262/systemd-repart.html)


## OVOS-SEED payload sourcing gate (2026-10-27)

`OVOS-SEED` is a dedicated partition created in the factory-image layout, but bootstrap artifacts are not included in the factory image. The accepted choice to keep the partition does not automatically settle how it is populated. The implementation must select and test an approved acquisition/population route (for example, signed network acquisition or verified recovery media), validate the signed manifest and every digest, and support idempotent retry and replacement of invalid contents. Do not assume `CopyFiles=` can repopulate an already-existing partition, and do not place the payload in immutable `/usr`, `/usr/share/factory`, ESP or XBOOTLDR as a workaround. `/var` is a Btrfs subvolume of persistent root; root LUKS2 remains blocked pending unattended per-device unlock/recovery, as does independent `/home` LUKS2.



## AstrOS comparison — TPM2 PCR policy and initrd restriction

The AstrOS comparison adds a concrete x86-64 research candidate: signed expected PCR policies with an initrd-specific policy reference (for example, systemd-repart's `--tpm2-public-key-policyref=initrd`). This may restrict release of a TPM-sealed LUKS credential to the authenticated initrd phase while allowing signed policy updates for authorized UKIs. It is not yet an accepted OVOS configuration. Confirm support in the pinned systemd/cryptsetup build, actual PCR7/PCR11 measurements, UKI update/rollback behavior and independent root/home recovery before adoption. This x86-64 work does not replace the separate RPi4/BCM2711 OTP/firmware-crypto feasibility gate. See [ASTROS comparative research](TODO/ASTROS-COMPARATIVE-RESEARCH.md) and [device-bound storage encryption](TODO/OVOS-DEVICE-BOUND-STORAGE-ENCRYPTION.md).
