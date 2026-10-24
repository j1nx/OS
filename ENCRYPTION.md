# OpenVoiceOS Immutable OS — Data-at-Rest Encryption & Device Provisioning

**Document type:** GitHub issue body  
**Status:** POLICY ACCEPTED — implementation and unlock method require research/prototyping  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Milestone:** M13 — encrypted persistent storage and device provisioning  
**Reviewed:** 2026-10-21  
**Related documents:** README.md, ARCHITECTURE.md, SECURITY.md, ROADMAP.md, PERFORMANCE.md

---

## 1. Objective

Add confidentiality for persistent OVOS data without weakening the existing immutable-OS trust model. The project must distinguish:

- **Authenticity and integrity:** Secure Boot, signed UKI, dm-verity and independent verification of Runtime/service artifacts.
- **Confidentiality at rest:** LUKS2 encryption for persistent data, with device-specific key provisioning.
- **Runtime access control:** systemd identities, credentials, filesystem/device/network sandboxing and least privilege after storage is unlocked.

Encryption protects offline/lost-storage scenarios. It does not stop a privileged attacker or compromised service from reading data that is already unlocked and accessible during runtime.

## 2. Accepted architecture policy

1. **Encrypt persistent confidential data with LUKS2.** `/var` and `/home` are target encrypted data volumes. The final storage location for Runtime and Portable Service images must also be encrypted.
2. **Use device-specific key material.** Production device-volume keys/unlock material must not be shared across devices or embedded in the generic release image.
3. **Keep pre-boot artifacts readable and secret-free.** The ESP, systemd-boot, UKI and other required pre-boot components cannot depend on unlocking the data volume they need to unlock. They must be authenticated/signed as supported and must contain no device credentials or persistent-data keys.
4. **Do not default to LUKS for immutable Host `/usr`.** Keep the immutable EROFS payload publicly readable and protect authenticity/integrity through the signed boot chain and dm-verity. Encryption is not a substitute for integrity verification.
5. **Keep secrets out of factory defaults.** Generic `/usr/share/factory` content, `/etc` templates, initrd, source control, logs and release manifests must not contain real device credentials or keys. Persist secrets only in the selected encrypted storage or use an appropriate systemd credential/external-secret mechanism.
6. **Prefer zswap in front of a backing swap device when tiered swap is desired.** Do not use plaintext disk-backed swap in production. Evaluate per-boot randomized dm-crypt swap as a candidate; use zram-only only if a deliberate no-disk-swap architecture is selected together with a tested early OOM policy.
7. **Per-image encryption is optional, not the default.** First encrypt the storage holding installed images. Runtime/service artefacts are selected as raw EROFS + Verity images; store installed copies under encrypted persistent storage (initial candidate: `/var/lib/portables/`, `/var/lib/ovos/extension-store/`, `/var/lib/ovos/confext-store/`; only the selected active sysext/confext image is exposed in `/var/lib/extensions/` or `/var/lib/confexts/`). Encrypt an image independently only when a separate confidentiality requirement justifies extra complexity.
8. **Boot-side seed artefacts are public release payloads, not secret storage.** The engineering recommendation is to factory-populate `OVOS-SEED` from a separate assembly-only build input as the one partition-lifecycle exception; that proposal is not yet accepted because the current development-image principle creates the rest of the partitions at first boot. If strict first-boot creation is retained, the alternative is temporarily staging compressed artifacts on the existing ESP and copying them during initrd `systemd-repart`; this must pass the real 512 MiB FAT capacity and mount-order gates. In neither case may bootstrap artifacts become part of final `/usr` or remain permanently on ESP/XBOOTLDR. Do not put device keys or credentials there, and verify a signed manifest/digests before systemd-sysupdate installs local files. Keep the installed copies on encrypted persistent storage.

These are architecture-policy decisions, not a claim that encrypted storage is implemented. The device-bound unlock mechanism and final Portable Service storage boundary remain open. The 2026-10-20 decision selects raw EROFS+Verity image artefacts and `systemd-sysupdate` for first-boot seeding. The recommended first implementation stores Portable Service images under encrypted `/var/lib/portables/`, and stores versioned sysext/confext candidates in private encrypted `/var/lib/ovos/extension-store/` and `/var/lib/ovos/confext-store/`. Only the single selected active image per extension is exposed under `/var/lib/extensions/` or `/var/lib/confexts/`, because putting every retained version in those discovery directories risks merging them together. A dedicated encrypted `OVOS-CONTENT` DDI is deferred unless measurements/lifecycle needs justify it. Public bootstrap source payloads on a read-only `OVOS-SEED` partition are an explicit exception to installed-image encryption: they contain no user data or keys and rely on signed release-manifest/digest verification plus image Verity, while installed copies remain on encrypted storage.

## 3. Target storage policy

| Area | Target policy | Notes |
|---|---|---|
| ESP / systemd-boot / UKI / required pre-boot files | Readable, authenticated/signed where supported, no secrets | Required to begin boot before data volumes are unlocked |
| Immutable Host `/usr` | EROFS + dm-verity; no default LUKS layer | Protect software integrity rather than hiding public software |
| `/var` | LUKS2, device-specific unlock | First prototype target; machine-ID/DDI relationship must remain correct |
| `/home` | LUKS2, device-specific unlock | Protect persistent user data and configuration |
| Installed Runtime and Portable Service image storage | Must be on encrypted storage; first implementation proposal is `/var/lib/portables/` under encrypted `/var` | Separate `OVOS-CONTENT` DDI deferred; revisit only if evidenced need |
| `/etc` and credentials | No secrets in generic/factory defaults | Persist secret-bearing state in encrypted storage or supply runtime credentials from a protected source |
| `/run`, temporary state | Volatile by design | Check that sensitive data is not inadvertently written to persistent unencrypted paths |
| Swap, coredumps, crash dumps, logs | zswap-first with encrypted backing swap is the target direction; no plaintext persistent swap | Prove per-boot key handling / mapping ownership, and audit dumps/logs separately |

The `/var` partition must still follow the machine-ID-derived DDI identity contract. Encryption does not fix the outstanding initrd → host machine-ID handoff/discovery issue.

The concrete seed layout and first-boot/update ordering are documented in [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md). The bootstrap seed partition is public release content, not a replacement for encrypted persistent storage.

## 4. Device-bound unlock options

No production unlocking option is selected yet.

### Option A — Raspberry Pi Secure Boot Provisioner / OTP-backed device secret

Raspberry Pi's [Secure Boot Provisioner](https://github.com/raspberrypi/rpi-sb-provisioner) explicitly supports the Raspberry Pi 4 family and combines verified boot with LUKS2 and a device-unique secret associated with OTP ([official security architecture](https://www.raspberrypi.com/documentation/security/security-architecture.html)). This is a promising candidate, but its documented deployment provisions a signed Raspberry Pi boot environment and encrypted OS/root image. Compatibility with the project's own Raspberry Pi firmware → EDK2 UEFI → systemd-boot → UKI chain, separate immutable `/usr` and encrypted data volumes, and the required `/var` unlock order has not been proven. Do not assume the stock flow can be inserted unchanged; an adapted provisioning/initrd integration may be necessary.

### Option B — systemd/cryptsetup LUKS2 with TPM2

`systemd-cryptenroll` supports TPM2-backed LUKS2 unlock and PCR policy, including signed PCR policies that can permit authorized UKI updates. Do not assume the current RPi4 target includes a discrete TPM2; an external module/interface may be required. Test the real boot measurements and recovery behaviour.

TPM2 measured boot/attestation is a separate architecture choice. It remains deferred until the signed boot + Verity chain is established and must not be conflated with the mechanism used to unlock encrypted data.

### Option C — passphrase/FIDO2/recovery key

A manual passphrase or FIDO2 key can be useful for the first prototype, service/recovery mode or installations where physical presence during unlock is acceptable. A recovery key should be high entropy and stored outside the device under a documented custody procedure. This option does not, by itself, meet an unattended appliance's final device-bound unlock requirements.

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

The release build and device provisioning are separate trust domains.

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

The default policy is encrypted storage containing immutable and signed/Verity-verified images. The image's activation policy must explicitly require the selected protection level; systemd's default image policies accept unprotected images, so defaults alone do not prove signature/Verity enforcement. See [`SYSTEMD-SERVICE-HARDENING.md`](SYSTEMD-SERVICE-HARDENING.md) for the `systemd.image-policy(7)`, `RootImagePolicy=`, `ExtensionImagePolicy=` and sysext/confext activation contract. Add per-image encryption only if the threat model requires confidentiality even when the image is copied outside the encrypted content store, and only after the key lifecycle is specified.

## 7. Required interaction with other architecture contracts

### `/var` and machine identity

- Unlock must occur early enough for `/var` to be mounted.
- The initrd and host must agree on the intended machine ID.
- The `/var` DDI UUID/discovery rule must remain correct; do not weaken identity checking as a shortcut for encryption.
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

The memory-management direction is zswap in front of the disk-backed swap tier, rather than zram plus disk swap. Zswap may reduce disk swap writes, but pages can still reach the backing device. The compression layer itself is not a confidentiality control.

For production, evaluate a randomized, per-boot encrypted swap mapping using systemd `crypttab` with `/dev/urandom` as the key source and the `swap` option. The random key is not persisted, so the old swap contents are not recoverable after reboot; this is appropriate for volatile swap when hibernation is not required. The exact target integration is not yet accepted: current `30-swap.conf` defines a `Type=swap` partition with `Format=swap`, and the raw GPT swap partition must not be activated alongside its encrypted mapper device. Validate the repart `Format=` behaviour, GPT auto-discovery, generated cryptsetup units, swap activation order, teardown and cold reboot on the pinned systemd version before changing the layout. Do not store a persistent key or production credential in the image to encrypt swap.

Keep the current 1 GiB swap capacity as a measured baseline. Partition size alone does not determine write count; do not shrink it solely to claim reduced wear. Swap use and the actual block-device writes must be measured under pressure. `FactoryReset=yes` causes a partition to be recreated in factory-reset mode; it is not by itself a directive to erase and recreate the partition on every ordinary boot. Confirm how the current repart invocation is triggered.

## 8. Implementation plan

1. **Baseline:** record the exact mkosi, systemd-repart, cryptsetup and kernel revisions/configuration in use.
2. **Prototype:** implement a manually recoverable LUKS2 `/var` on a test image without declaring unattended production unlock complete. Keep backups of test data.
3. **Identity:** solve and test the `/var` DDI / machine-ID handoff on the encrypted prototype.
4. **Hardware unlock:** prototype Option A and/or B on the actual RPi4 boot architecture; maintain a recovery route.
5. **Content storage:** decide `OVOS-CONTENT` DDI versus encrypted `/var/lib/...` storage and test the resulting lifecycle.
6. **mkosi integration:** validate custom repart definitions for image types that actually require them; test Verity sizing and signatures.
7. **Operational lifecycle:** implement factory provisioning, recovery, rotation, revocation, factory reset, RMA and replacement-disk handling.
8. **Performance:** measure the storage cipher on the target medium and test audio/wake-word latency under encrypted I/O pressure.
9. **CI:** add secret-leak checks, image layout checks, unlock/boot tests, update/rollback tests and release-conformance checks.
10. **Swap:** prototype encrypted per-boot backing swap, prove that only the encrypted mapping is active, and verify that no plaintext swap or sensitive data persists across reboot.

## 9. Acceptance criteria

- [ ] Generic release artifacts contain no shared production volume key or real device secret.
- [ ] Per-device LUKS2 key material is unique, provisioned through the approved process and recoverable under the documented policy.
- [ ] `/var` and `/home` are encrypted and are mounted reliably across first boot and subsequent boots.
- [ ] Portable Service/Runtime content is stored on encrypted storage; the storage boundary is explicitly selected.
- [ ] The unlock flow is compatible with the project's signed boot chain and has been tested against authorized UKI update and rollback.
- [ ] `/var` machine-ID/DDI discovery, A/B switching, cloning and factory reset pass their test matrix.
- [ ] Recovery works for missing/failed unlock hardware, bad PCR state, a lost primary token and a replaced storage device, according to the supported product policy.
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
| AD-17 | Dedicated `OVOS-CONTENT` partition versus portable-image storage below encrypted `/var` | Open; compare lifecycle, update/rollback and provisioning implications |
| AD-18 | Device-bound unlock method | Open; compare OTP/Provisioner, TPM2/cryptenroll and physical-presence/recovery options against the project's boot chain |

## 11. External sources

- mkosi PR #4484, merged 2026-10-16: https://github.com/systemd/mkosi/pull/4484
- mkosi Verity-protected root and sample repart definitions: https://github.com/systemd/mkosi/blob/main/docs/root-verity.md
- mkosi manual / passphrase file requirements: https://github.com/systemd/mkosi/blob/main/mkosi/resources/man/mkosi.1.md
- systemd-repart: https://www.freedesktop.org/software/systemd/man/latest/systemd-repart.html
- systemd-cryptenroll: https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptenroll.html
- Raspberry Pi security architecture: https://www.raspberrypicom/documentation/security/security-architecture.html
- Raspberry Pi Secure Boot Provisioner documentation: https://www.raspberrypi.com/documentation/security/secure-boot-provisioner.html
- Raspberry Pi Secure Boot Provisioner source / supported device families: https://github.com/raspberrypi/rpi-sb-provisioner
- Raspberry Pi 4 provisioning guidance: https://github.com/raspberrypi/rpi-sb-provisioner/blob/main/docs/device-guidance/pi4.md
- systemd machine-ID / `/var` issue #36789: https://github.com/systemd/systemd/issues/36789
- Chris Down, [*Debunking zswap and zram myths*](https://chrisdown.name/2026/03/24/zswap-vs-zram-when-to-use-what.html)
- Linux kernel, [zswap documentation](https://www.kernel.org/doc/html/latest/admin-guide/mm/zswap.html)
- systemd 262, [crypttab](https://www.freedesktop.org/software/systemd/man/262/crypttab.html) and [systemd-repart](https://www.freedesktop.org/software/systemd/man/262/systemd-repart.html)


## First-boot seed source capacity gate (2026-10-21)

`OVOS-SEED` is a public, read-only bootstrap partition target and contains no user secrets or volume keys. The current baseline supplies the 512 MiB ESP plus populated `usr-A`/`usr-verity-A`; first-boot repart creates the remaining configured partitions. Source bytes for a first-boot-created `OVOS-SEED` still need a separately proven origin. Bootstrap-initrd or temporary ESP staging is a candidate only after measuring UKI/ESP size, capacity, initrd RAM and boot impact; a real non-`/usr`, non-`/var` initial filesystem may be used only if the actual image proves one exists. The engineering recommendation is to factory-populate `OVOS-SEED` from a separate assembly-only source as the single partition-lifecycle exception; this remains a proposal and is not accepted until the project decides whether the simplicity is worth changing its rule that the remaining partitions are first-boot-created. If strict first-boot creation is retained, temporary ESP staging is the alternate only after the measured 512 MiB FAT capacity gate and initrd source mount pass. Otherwise use signed network/recovery seeding. Do not silently put payloads in immutable `/usr` or confuse encryption with authenticity.
