# OVOS Device-Bound Storage Encryption — platform unlock, provisioning and recovery

**Document type:** TODO / engineering design and implementation gate  
**Status:** RESEARCH REQUIRED — production LUKS2 remains blocked  
**Primary platform:** Raspberry Pi 4 / BCM2711, aarch64  
**Follow-on platforms:** Raspberry Pi 5 / BCM2712; x86-64 with UEFI Secure Boot + TPM2  
**Fallback policy:** Explicit recovery/manual unlock where supported; otherwise no LUKS2 on platforms without a trustworthy unattended key provider  
**Milestone:** M13 — encrypted persistent storage and device provisioning  
**Reviewed:** 2026-10-31  
**Related documents:** [`README.md`](README.md), [`DEVELOPMENT.md`](DEVELOPMENT.md), [`ARCHITECTURE.md`](../ARCHITECTURE.md), [`SECURITY.md`](../SECURITY.md), [`ENCRYPTION.md`](../ENCRYPTION.md), [`ROADMAP.md`](../ROADMAP.md), [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md), [`SYSTEMD-SERVICE-HARDENING.md`](SYSTEMD-SERVICE-HARDENING.md)

---

## 1. Objective

Design and validate a platform-independent OVOS storage-unlock contract that provides LUKS2 confidentiality for persistent data without weakening the immutable-OS trust model.

The product requirement is:

- Normal unattended boot must not require a user to enter a passphrase, PIN or insert a token on supported hardware.
- Each device must have unique unlock material. No production volume key or unlock secret may be shared between devices or embedded in a generic release image.
- The pre-boot environment must be authenticated before it can obtain or use device-bound unlock material.
- Root storage (including `/etc` and the `/var` Btrfs subvolume) and independent `/home` storage remain separate LUKS2 containers, as specified by [`../ENCRYPTION.md`](../ENCRYPTION.md).
- Recovery must remain possible when the primary unlock provider, firmware state, boot measurements or storage device is unavailable.
- Unsupported hardware must follow an explicit fallback policy. It must not silently downgrade to an insecure keyfile or claim encryption that does not exist.

This document is an engineering plan. It does not assert that OTP-backed or TPM2-backed unlock is implemented or accepted.

## 2. Existing accepted storage and trust policy

The following decisions are inherited and must not be reopened implicitly:

1. The persistent Btrfs root `/` is one LUKS2 boundary and contains `/etc` plus `/var` as a Btrfs subvolume. `/var` is not a separate GPT partition or DDI.
2. `/home` is an independent Btrfs filesystem and independent LUKS2 boundary.
3. Immutable Host `/usr` remains EROFS + dm-verity and is not encrypted by default.
4. ESP, XBOOTLDR, firmware handoff files, UKI and the minimal initramfs remain readable before unlock, but must be authenticated/signed as supported and contain no device secrets or persistent-data keys.
5. Runtime and Portable Service artefacts stored under `/var/lib/...` are protected by the root LUKS2 boundary once implemented.
6. Swap must not expose plaintext memory to persistent storage. The existing per-boot randomized dm-crypt swap prototype is a separate mechanism and does not provide persistent-volume unlock.
7. Generic images, factory defaults, source control, build logs, release manifests and ordinary diagnostics must not contain production device credentials or unlock secrets.
8. Production encryption remains blocked until unattended unlock, provisioning, recovery, rotation, revocation, reset and replacement-device procedures are designed and tested.

See [`../ENCRYPTION.md`](../ENCRYPTION.md) for the canonical data-at-rest policy.

## 3. Platform support strategy

Use a provider-based architecture. The LUKS2 storage layout and unlock orchestration should be common; the trusted source of device-bound key material is platform-specific.

| Platform class | Intended primary unlock provider | Normal boot | Product status |
|---|---|---|---|
| Raspberry Pi 4 / BCM2711 | Raspberry Pi OTP device key + firmware crypto, behind verified boot | Unattended | First research and prototype target |
| Raspberry Pi 5 / BCM2712 | Raspberry Pi OTP device key + firmware crypto, behind verified boot | Unattended | Follow-on; validate its distinct boot chain and OTP capacity |
| x86-64 with UEFI Secure Boot + TPM2 | `systemd-cryptenroll` TPM2 enrollment with signed UKI/PCR policy | Unattended when platform trust requirements pass | Later platform |
| Other hardware with an independently trusted hardware key provider | Provider-specific implementation | Unattended only after equivalent validation | Future extension |
| Hardware without a trusted unattended key provider | Manual passphrase/recovery input, or no LUKS2 | User-assisted or unencrypted | Explicit fallback; never silently weaken security |

A device is not eligible for unattended hardware-backed unlock merely because it has a TPM, OTP area, Secure Boot menu or a firmware setting with that name. The complete trust chain and its update/recovery properties must be demonstrated.

## 4. Common unlock architecture

### 4.1 Separation of responsibilities

The design must keep these responsibilities distinct:

- **Boot authenticity:** Establish that only authorized boot components can execute before unlock.
- **Device identity and secret:** Obtain a device-unique secret from a hardware-backed provider, or from an explicitly trusted external service.
- **Key derivation:** Derive separate, context-bound unlock credentials for each LUKS2 volume.
- **Volume encryption:** LUKS2/dm-crypt protects data at rest.
- **Filesystem lifecycle:** Mount Btrfs root, validate/create the `/var` subvolume, and unlock/mount independent `/home`.
- **Recovery:** A separately protected recovery credential remains available if the primary provider fails.

Do not confuse a device identifier (serial number, MAC address, eMMC CID, USB identity or machine-id) with a secret. Identifiers may be used as public context in key derivation but cannot replace secret key material.

### 4.2 Per-volume key model

Use independent random LUKS Volume Keys generated by cryptsetup for each device and each volume. Do not use a deterministic device-derived value directly as the data-encryption key.

The hardware provider should produce a high-entropy, device-bound unlock secret using a documented cryptographic operation. Use domain separation so root and home unlock credentials cannot be interchanged. For example, use distinct, versioned context labels such as:

- `OVOS-LUKS2-ROOT-v1`
- `OVOS-LUKS2-HOME-v1`

The exact derivation construction, encoding, salt/context handling and cryptsetup keyslot integration must be reviewed before implementation. Do not invent an ad-hoc KDF or treat a public context string as additional entropy.

Recommended conceptual model:

1. Generate independent random LUKS Volume Keys for root and home.
2. Enroll a device-bound primary unlock credential into a dedicated LUKS2 keyslot for each volume.
3. Enroll a separate high-entropy recovery credential in another keyslot, with custody outside the device.
4. Record non-secret provisioning metadata only: device/volume identifiers, provider type/version, keyslot identifiers, KDF parameters, image/boot policy version and recovery procedure reference.
5. Never record the derived primary unlock secret or recovery secret in the manifest, logs or generic image.

### 4.3 Initramfs and host boundary

The primary root unlock must happen in the trusted initramfs because `/etc/crypttab` and persistent host configuration cannot be assumed available before root is mounted.

The initramfs implementation must:

- include only the required provider client/library, cryptsetup, kernel crypto modules and storage drivers;
- authenticate/validate the boot environment before requesting the provider secret;
- identify expected LUKS devices by stable, validated metadata rather than assuming a fixed `/dev/sdX` name;
- verify LUKS UUID, expected volume role and supported header metadata before unlock;
- derive or request a volume-specific unlock credential;
- unlock root and mount the expected Btrfs filesystem;
- validate the expected root subvolume and `/var` lifecycle;
- unlock `/home` at the correct stage, with explicit dependency ordering;
- avoid printing secrets or sensitive provider responses;
- fail closed on provider errors, unexpected volume identity, invalid header or policy mismatch;
- provide a documented recovery path without silently enabling an insecure alternate key source.

Do not assume that a normal host-side `systemd-cryptsetup` unit or `/etc/crypttab` can unlock root before root exists. Decide whether `/home` is unlocked in initramfs or by the host after root is available; document the trade-off and test ordering.

## 5. Raspberry Pi 4 — BCM2711 primary research target

### 5.1 Hardware and security facts to validate

Raspberry Pi documentation describes a secure-boot chain beginning in immutable Boot ROM and extending through authenticated boot components. The Raspberry Pi Secure Boot Provisioner can provision a device-unique OTP secret and use the early boot environment to derive a disk unlock credential. The low-level firmware crypto API also exposes key-ID based HMAC operations, but its exact key eligibility, locking semantics and suitability for an OVOS LUKS KDF must be demonstrated rather than assumed.

Important limitations must be retained in the design:

- BCM2711 does not provide a secure enclave or isolated secure processor.
- OTP-backed material must not be described as equivalent to a TPM2 protected object or a hardware secure element.
- Raspberry Pi's `rpi-otp-private-key` utility explicitly warns that Pi 5 and earlier do not have a hardware secure key store and that raw OTP values may be readable by root-privileged processes. Newer firmware can disable the mailbox APIs used to read the device private key with `lock_device_private_key=1`; this setting is only protected from tampering when the relevant configuration is inside the authenticated boot image. Verify the exact firmware and boot-image arrangement on each supported board.
- The existence of `rpi_fw_crypto_hmac_sha256()` does not by itself prove that the LUKS key can be used in a non-exportable HMAC-only mode. Inspect the API implementation, key status/usage bits and firmware behavior; test whether a privileged process can still invoke HMAC and thereby obtain the same derived unlock secret.
- Secure boot and OTP programming are irreversible or difficult-to-reverse lifecycle operations. Never perform them on production hardware during exploratory tests.
- The precise BCM2711 stepping and board revision matter. Raspberry Pi's published boot-security material describes limitations on BCM2711; verify that the exact target stepping supports the required verified-boot chain before accepting the platform.
- Do not assume that the standard Secure Boot Provisioner image layout is compatible with OVOS's EDK2 → UEFI → systemd-boot → UKI design.

The OTP private-key slot and the Secure Boot public-key hash are distinct uses of OTP storage. Their allocation, availability and interactions must be checked against the exact SoC and firmware version. Do not assume the full OTP space is available for an OVOS key.

### 5.2 Firmware crypto API

Investigate the Raspberry Pi firmware crypto service and its supported API, including:

- `rpi-fw-crypto`
- `librpifwcrypto`
- `rpi_fw_crypto_hmac_sha256()`
- key status, usage and lock APIs;
- supported firmware/EEPROM versions;
- availability and behavior on BCM2711;
- whether the API can perform HMAC without exposing raw key material to the caller;
- whether the relevant OTP key can be locked against read, generation, signing or HMAC operations independently;
- how the API behaves when the key is unset, locked, malformed or unsupported.

The `rpi-otp-private-key` utility documentation states that the device-private key is an ECDSA P-256 private scalar and that Pi 4 provides eight 32-bit words (32 bytes) for the relevant key slot, while Pi 5 provides up to sixteen words (64 bytes). The tool also warns that Pi 5 and earlier revisions do not have a hardware secure key store and that raw OTP values may be readable by root-privileged processes. Verify current firmware behavior and key-lock controls directly; do not rely on a high-level summary alone.

Do not assume that HMAC use is automatically protected merely because the C API accepts a key ID. Test the actual key status/usage flags, firmware implementation and access controls. A privileged attacker may be able to ask the firmware to perform the same HMAC operation even if raw key export is blocked.

### 5.3 Secure Boot integration with OVOS

The standard Raspberry Pi Secure Boot Provisioner is a reference implementation, not an assumed drop-in component. Its current documented client list includes CM4, CM4S, CM5 and Raspberry Pi 5/500-family devices; it does **not** list the ordinary Raspberry Pi 4 Model B. A separate low-level Raspberry Pi USB boot/secure-boot guide covers Raspberry Pi 4 or newer, but that does not establish that the official Provisioner workflow supports the ordinary Pi 4 Model B as a client. Treat ordinary RPi4 Model B support as an explicit feasibility gate, not an assumption.

Investigate:

- its exact client-board support matrix, especially the distinction between ordinary Raspberry Pi 4 Model B and Compute Module 4 (the currently documented Provisioner client list names CM4, not the ordinary Pi 4 Model B);
- its use of `boot.img`, firmware, kernel and initramfs;
- its provisioning-server requirements;
- its LUKS2 format and unlock scripts;
- how it provisions OTP and boot signing trust;
- how its generated boot artifacts differ from OVOS's current EDK2/UEFI/systemd-boot/UKI chain;
- whether the official Raspberry Pi bootloader can authenticate the exact pre-UEFI components needed by OVOS;
- whether EDK2, systemd-boot, UKI, command line, initrd and required DTBs/configuration are all covered by an authenticated chain;
- how firmware updates, EEPROM updates, UKI updates, key rotation and rollback are authorized;
- whether recovery mode or alternate boot modes can bypass the expected trust chain.

Do not claim that Raspberry Pi verified boot authenticates the entire existing OVOS chain until each transition is documented and tested. The BCM2711 and BCM2712 trust chains differ; Pi 5 adds customer authorization requirements for the EEPROM bootloader that are not identical to Pi 4.

### 5.4 USB and removable storage

The published Raspberry Pi examples may use eMMC CID as an input to device-specific key derivation. OVOS development and target devices may boot from USB storage.

Therefore:

- Do not require an eMMC CID for the primary design.
- Do not treat USB serial numbers, filesystem UUIDs or disk labels as secrets.
- Use the SoC-bound secret as the cryptographic root and bind each volume through a documented public context and LUKS UUID/role.
- Decide whether moving the encrypted storage to another board must fail (expected) and whether replacing the storage on the same board requires recovery/re-provisioning.
- Test USB mass-storage, NVMe (where supported by the board), SD and eMMC variants separately where they are product targets.

### 5.5 RPi4 research and prototype tasks

- [ ] Record exact RPi4 board revision, BCM2711 stepping, EEPROM bootloader version and firmware version for each test board.
- [ ] Inspect OTP state read-only; confirm whether the device-specific key slot is blank and which OTP regions are already allocated.
- [ ] Confirm the exact OTP slot/word allocation for the device private key and Secure Boot public-key hash; do not write any OTP during inspection.
- [ ] Confirm the target BCM2711 stepping supports the required verified boot mode.
- [ ] Pin and inspect Raspberry Pi Secure Boot Provisioner source and its supported client-board matrix.
- [ ] Pin and inspect `rpi-otp-private-key`, `rpi-fw-crypto` and `librpifwcrypto` source/API.
- [ ] Confirm the required firmware/EEPROM minimum versions and key status/usage-lock behavior.
- [ ] Build a non-destructive API probe that detects support and reports key status without printing key material.
- [ ] On a disposable test board only, validate HMAC operation with a non-production test key before any production provisioning design is accepted.
- [ ] Verify whether raw OTP read access can be locked while retaining only the intended HMAC operation.
- [ ] Test provider behavior under missing key, locked key, firmware API unavailable, malformed request and unsupported firmware.
- [ ] Produce a boot-chain trust diagram for the exact OVOS RPi4 path, identifying the verifier and signed object at every transition.
- [ ] Demonstrate that modified EDK2, systemd-boot, UKI, initrd, command line and relevant boot configuration are rejected before the unlock provider can be used.
- [ ] Prototype a dracut initramfs module that uses the supported provider API and unlocks a disposable LUKS2 test volume.
- [ ] Demonstrate independent root and home keyslot enrollment using distinct domain-separated contexts.
- [ ] Validate USB storage behavior without relying on eMMC CID.
- [ ] Test cold boot, warm reboot, power loss during boot, provider failure, LUKS header corruption, missing storage and replacement storage.
- [ ] Test authorized bootloader/firmware/UKI updates and recovery/rollback.
- [ ] Measure unlock latency, CPU use and encrypted I/O performance on physical RPi4 hardware.
- [ ] Complete an independent security review before any irreversible OTP programming on product hardware.

## 6. Raspberry Pi 5 — BCM2712 follow-on support

Pi 5 must be treated as a separate platform target, not assumed compatible because it also exposes OTP and Raspberry Pi firmware crypto.

Differences to investigate:

- BCM2712 uses a different secure-boot chain from BCM2711.
- The Boot ROM requires the EEPROM bootloader to be signed by Raspberry Pi and counter-signed by the customer when customer secure boot is enabled.
- The device-private OTP key capacity differs from BCM2711.
- Firmware, EEPROM and Secure Boot Provisioner support may have different minimum versions and provisioning constraints.
- The Pi 5 boot architecture and available interfaces may change how OVOS's EDK2/UEFI/UKI chain is authenticated.

Tasks:

- [ ] Confirm exact Pi 5 board/SoC revisions and supported OTP key slots.
- [ ] Confirm the Secure Boot Provisioner client support matrix and the supported Pi 5 variants.
- [ ] Document BCM2712 trust-chain differences from BCM2711.
- [ ] Verify firmware crypto API and key-lock support on Pi 5.
- [ ] Define key allocation so Pi 4 and Pi 5 use the same provider contract without assuming identical hardware semantics.
- [ ] Validate EDK2/UEFI/UKI integration independently on Pi 5.
- [ ] Repeat the LUKS2 root/home, recovery, update, rollback and failure-path test matrix.
- [ ] Add Pi 5 support only after its own platform acceptance gate passes.

## 7. x86-64 — UEFI Secure Boot + TPM2

x86-64 is a later platform target. The preferred normal-boot provider is TPM2-backed LUKS2 unlock using systemd/cryptsetup facilities.

### 7.1 Intended design

- Require UEFI 2.5 or later with the required TCG EFI protocol and event-log behavior.
- Require a TPM 2.0 device and verify the firmware exposes it correctly.
- Require Secure Boot enabled in an accepted deployed configuration.
- Enroll LUKS2 using `systemd-cryptenroll` TPM2 support.
- Bind the unlock policy to an explicitly selected PCR set and the project's signed UKI/boot policy.
- Prefer signed PCR policies where supported and validated, so authorized UKI updates can be accepted without permanently weakening the binding.
- Maintain an independent high-entropy recovery key outside the device.
- Keep TPM enrollment and machine-specific key material out of the generic image.

Do not equate the presence of a TPM2 with automatic-unlock eligibility. Firmware measurement quality, PCR emantics, Secure Boot state, event log, bootloader behavior and update lifecycle must all pass validation.

### 7.2 systemd integration

Investigate the pinned project systemd version's exact support for:

- `systemd-cryptenroll --tpm2-device=auto`;
- TPM2 PIN policy, if relevant to optional product profiles;
- PCR selection and PCR bank support;
- signed PCR policies and policy authorization;
- UKI PCR measurement and systemd-stub integration;
- recovery when firmware or boot measurements change;
- keyslot enrollment, removal and rotation;
- initrd integration and `systemd-cryptsetup`;
- crypttab and cryptsetup generator behavior for root and `/home`.

The intended appliance profile is TPM2 automatic unlock without a user PIN only when the hardware/firmware trust requirements are met. If they are not met, the device must use the fallback policy in section 9 rather than silently disabling PCR binding or storing a plaintext keyfile.

### 7.3 x86-64 tasks

- [ ] Define the supported UEFI and TPM2 requirements and a hardware qualification test.
- [ ] Confirm the systemd version and `systemd-cryptenroll` features available in the pinned build.
- [ ] Prototype TPM2 enrollment on disposable x86-64 hardware with Secure Boot enabled.
- [ ] Record PCR values and event logs for cold boot, reboot, firmware update, bootloader update and UKI update.
- [ ] Design and test signed PCR policy updates for authorized UKI changes.
- [ ] Verify unauthorized boot changes prevent automatic unlock.
- [ ] Verify recovery key unlock remains possible after an authorized recovery procedure.
- [ ] Enroll independent root and home LUKS2 volumes.
- [ ] Test TPM clear, TPM replacement, motherboard replacement, firmware reset, Secure Boot key changes and boot-order changes.
- [ ] Validate initramfs behavior and root/home mount ordering.
- [ ] Benchmark LUKS2 performance on representative x86-64 hardware.
- [ ] Add x86-64 to supported platforms only after a complete acceptance report.

## 8. Provider abstraction and common interface

Avoid hard-coding Raspberry Pi-specific logic into the common storage lifecycle.

Define a small initramfs-facing provider contract. The exact executable, library and API are open, but the contract should express:

- provider capability detection;
- platform identity and provider version;
- key availability/status without exposing key material;
- derivation/request of a context-specific unlock secret;
- explicit error classes (unsupported, not provisioned, locked, policy mismatch, transient failure);
- secret delivery through a protected file descriptor, pipe or equivalent short-lived mechanism;
- secret zeroization and minimal lifetime;
- audit-safe status reporting without secret values.

Candidate providers:

- `rpi-otp-fwcrypto`: Raspberry Pi firmware crypto service.
- `systemd-tpm2`: TPM2 via systemd/cryptsetup.
- `manual-recovery`: user-entered passphrase or FIDO2 where a product profile supports physical presence.
- `none`: no supported unattended provider.

Do not implement a provider plugin framework until the first RPi4 prototype demonstrates which common abstractions are actually needed. Keep the interface deliberately small.

## 9. Unsupported hardware and explicit fallback policy

The product must never pretend that unattended encryption is available when the platform cannot protect an unlock secret.

Apply this order:

1. **Supported hardware-backed unattended unlock:** Enable per-device LUKS2 only after the platform acceptance gate and provisioning process pass.
2. **Supported manual/recovery unlock profile:** If the product can tolerate user presence, allow LUKS2 with a strong passphrase or supported physical token. Make the boot-time interaction explicit in product documentation and UX. This is not the normal unattended appliance profile.
3. **No trusted provider and no user interaction allowed:** Do not enable LUKS2. Use the explicitly approved unencrypted storage profile, clearly report that data-at-rest confidentiality is unavailable, and apply compensating controls (minimal persistent data, strict permissions, secret minimization, secure deletion where meaningful, and physical-access guidance).
4. **Provider unexpectedly unavailable on a provisioned encrypted device:** Fail closed and enter documented recovery. Never automatically fall back to plaintext, use a generic shared key, or bypass the LUKS layer.

The installer/provisioner must expose the selected security profile and require an explicit product/build policy decision. It must not silently downgrade a requested encrypted profile to unencrypted storage.

### 9.1 Product profile metadata

Define a non-secret, signed platform/security profile that records:

- platform family and qualified hardware revision;
- selected provider and provider version;
- whether LUKS2 is enabled;
- whether normal boot is unattended or user-assisted;
- expected encrypted volumes;
- recovery method identifier;
- policy version and minimum accepted boot/software version.

The profile must not contain secrets or derived keys. A mismatch between the profile and actual storage layout must fail closed or enter a documented repair path.

### 9.2 Fallback tasks

- [ ] Define supported product profiles: `hardware-unattended`, `manual-recovery`, and `unencrypted-fallback`.
- [ ] Define the exact installer/provisioning behavior when no supported provider is detected.
- [ ] Require explicit acknowledgement when selecting unencrypted fallback.
- [ ] Ensure a provisioned encrypted device never silently boots with plaintext root/home.
- [ ] Define recovery UI/console behavior for missing provider, failed PCR policy, OTP/firmware failure and missing recovery credential.
- [ ] Document the data-at-rest protection limitations of the unencrypted profile.
- [ ] Ensure all profiles retain the same Secure Boot/Verity integrity requirements where the platform supports them.

## 10. Provisioning, recovery and key lifecycle

Provisioning is a controlled manufacturing/installation operation, separate from generic image construction.

### 10.1 Generic image

- Contains no per-device LUKS unlock secret, recovery key or OTP/TPM enrollment.
- Contains the trusted initramfs provider implementation and non-secret policy.
- Contains no shared master key or build-time production passphrase.
- Is reproducible and identical across devices except for public build metadata.

### 10.2 Per-device provisioning

For each device:

1. Identify and qualify the exact hardware/firmware.
2. Verify that the boot chain and provider are supported before irreversible provisioning.
3. Generate unique random LUKS Volume Keys and independent recovery credentials.
4. Initialize the root and home LUKS2 containers.
5. Provision/enroll the platform-specific primary unlock provider.
6. Add independent recovery keyslots.
7. Verify both normal unattended unlock and recovery unlock.
8. Verify that the generic image, boot partitions, initrd, logs and provisioning output contain no recoverable production secret.
9. Record only non-secret metadata and provisioning evidence.
10. Seal/lock hardware key usage only after the recovery and update tests pass.

### 10.3 Recovery and lifecycle requirements

Define and test:

- recovery key generation, custody, backup and retrieval;
- lost or damaged storage;
- corrupted LUKS header and header backup handling;
- OTP key unavailable or firmware crypto API disabled;
- TPM cleared, replaced or unavailable;
- motherboard/SoC replacement;
- boot signing key rotation and compromise;
- firmware/EEPROM/UKI update and rollback;
- LUKS keyslot rotation and revocation;
- factory reset semantics;
- RMA, refurbishment and end-of-life;
- device resale and secure data destruction;
- cloned images and duplicated storage;
- recovery media authentication and offline operation.

A recovery key must not be stored on the same device or in the same security domain as the encrypted volume. Recovery must not depend on an online service unless the product explicitly accepts that availability dependency.

## 11. Interaction with existing OVOS architecture

### 11.1 Root, `/var` and `/home`

- Root LUKS2 contains the persistent Btrfs root, `/etc` and `/var` subvolume.
- `/var` is created and validated as a subvolume after root unlock; it is not a separate encrypted partition.
- `/home` is a separate LUKS2 container and Btrfs filesystem.
- Root unlock is an initramfs prerequisite.
- Decide and test whether `/home` is unlocked in initramfs or by host systemd after root is mounted.
- Preserve first-boot machine-id creation, persistence, clone behavior and initrd-to-host handoff.
- Preserve `systemd-repart` idempotence, A/B update behavior and factory-reset semantics.

### 11.2 Immutable Host and Runtime

- Keep Host `/usr` EROFS + dm-verity.
- Do not put device unlock material in Host `/usr`, factory files, ESP, XBOOTLDR or UKI.
- Runtime/Portable Service images stored below `/var/lib/...` become protected by root LUKS2 once root encryption is accepted.
- Keep independent artifact signature/digest/Verity validation; LUKS does not replace image authenticity.

### 11.3 Swap

- Retain the per-boot randomized dm-crypt swap design as a separate ephemeral-storage mechanism.
- Ensure no plaintext backing swap can be activated before or after root unlock.
- Do not reuse persistent root/home unlock credentials for swap.

### 11.4 systemd, dracut and Buildroot

- Implement provider support in the early boot environment, not by assuming `/etc/crypttab` exists before root unlock.
- Determine whether the provider client/library can be built and packaged through the existing Buildroot external tree.
- Include only required runtime libraries and firmware interfaces in initramfs.
- Keep host-side services and persistent configuration separate from the early root-unlock implementation.
- Test the exact pinned systemd, cryptsetup, dracut and kernel versions.

## 12. Security requirements and threat model

The design primarily protects against offline access to removed/copied storage and unauthorized modification of the pre-boot environment. It does not guarantee protection when the whole device is stolen and can boot normally with its original hardware.

Explicitly assess:

- offline storage extraction;
- storage transplanted to another board;
- modified bootloader, UKI, initrd, kernel or command line;
- compromised firmware/EEPROM;
- malicious or compromised signed update;
- privileged runtime compromise;
- root/kernel access to OTP or TPM provider interfaces;
- physical access to debug interfaces and recovery modes;
- rollback to a vulnerable but correctly signed image;
- denial of service caused by provider failure or key revocation.

Platform-specific limitations must be stated honestly. Raspberry Pi OTP + firmware crypto is not a secure enclave. TPM2 protects key release under policy but does not make a compromised running OS safe. A signed boot chain reduces pre-boot tampering risk only when every relevant transition is authenticated and rollback is controlled.

## 13. Performance and reliability validation

Measure on actual target hardware:

- initramfs provider initialization time;
- key derivation/unlock latency for root and home;
- cold boot and reboot duration;
- CPU utilization during encrypted I/O;
- sequential and random read/write throughput;
- small-file and metadata-heavy Btrfs workloads;
- audio capture/playback and wake-word latency under storage pressure;
- thermal and power behavior;
- behavior under low-memory and I/O error conditions.

Compare the selected LUKS2 cipher and parameters using the exact kernel/cryptsetup versions. BCM2711 and BCM2712 documentation recommends AES-XTS (`aes-xts-plain64`) due to SoC AES acceleration; confirm the available kernel acceleration and actual performance on our builds rather than copying defaults without measurement.

## 14. Implementation sequence and gates

### Gate 0 — Baseline and source pinning

- [ ] Record exact Buildroot, kernel, systemd, mkosi, dracut, cryptsetup and Raspberry Pi firmware/EEPROM revisions.
- [ ] Record current boot diagrams and the actual physical RPi4 boot path.
- [ ] Pin primary Raspberry Pi and systemd source references used by the design.
- [ ] Identify a disposable RPi4 test board and recovery/replacement hardware.

### Gate 1 — RPi4 read-only hardware qualification

- [ ] Identify BCM2711 stepping and board revision.
- [ ] Inspect OTP allocation without writing.
- [ ] Confirm supported secure-boot mode and key slot availability.
- [ ] Confirm firmware crypto API support and minimum firmware.
- [ ] Produce a written risk assessment for OTP access and lock semantics.

**Exit:** RPi4 variant, OTP allocation, firmware API and verified-boot feasibility are evidenced. No production OTP programming.

### Gate 2 — RPi4 provider prototype

- [ ] Build a non-destructive firmware crypto probe.
- [ ] Validate test-key HMAC and provider error handling.
- [ ] Confirm raw key read restrictions and HMAC usage policy.
- [ ] Define versioned domain-separated root/home contexts.
- [ ] Produce a threat model and reviewed key derivation specification.

**Exit:** A test provider can return distinct context-bound test credentials without exposing the raw key, and the security limitations are documented.

### Gate 3 — RPi4 boot-chain proof

- [ ] Map every verifier and authenticated object from Boot ROM through the OVOS initramfs.
- [ ] Determine compatibility/integration changes required for EDK2/UEFI/UKI.
- [ ] Prove unauthorized boot modifications cannot reach the key provider.
- [ ] Prove authorized updates and recovery remain possible.

**Exit:** The complete pre-boot trust chain is demonstrated on the actual target. If this cannot be achieved, stop the OTP unattended-unlock path and select an explicit fallback or revised boot architecture through an architecture decision.

### Gate 4 — LUKS2 and initramfs prototype

- [ ] Implement dracut provider module.
- [ ] Unlock a disposable root LUKS2 volume.
- [ ] Mount Btrfs root and validate `/var` subvolume.
- [ ] Unlock and mount independent `/home`.
- [ ] Verify recovery key operation.
- [ ] Test all negative and power-failure cases.

**Exit:** Repeatable normal and recovery boot on disposable hardware, with no secret leakage.

### Gate 5 — Provisioning and lifecycle

- [ ] Specify factory provisioning station/process.
- [ ] Specify secure boot signing key custody and recovery.
- [ ] Specify OTP provisioning and irreversible-operation approval.
- [ ] Specify per-volume LUKS keyslots and recovery custody.
- [ ] Specify rotation, revocation, factory reset, RMA and end-of-life.
- [ ] Review the process independently.

**Exit:** A reproducible, audited per-device provisioning and recovery lifecycle.

### Gate 6 — RPi4 production acceptance

- [ ] Complete security, reliability, update/rollback and performance acceptance.
- [ ] Test multiple RPi4 boards and storage types.
- [ ] Add CI/image checks and provisioning conformance tests.
- [ ] Update canonical architecture/security/encryption/roadmap documents.

**Exit:** RPi4 support may be marked supported only after all acceptance criteria pass.

### Gate 7 — RPi5 port

- [ ] Repeat platform qualification and trust-chain design for BCM2712.
- [ ] Validate OTP and firmware crypto differences.
- [ ] Validate Pi 5 secure boot and EEPROM counter-signing lifecycle.
- [ ] Repeat root/home unlock, recovery, update and performance tests.

**Exit:** Pi 5 is independently accepted; do not infer support from RPi4 results.

### Gate 8 — x86-64 TPM2 port

- [ ] Qualify UEFI, Secure Boot, TPM2 and event log.
- [ ] Prototype systemd TPM2 LUKS enrollment.
- [ ] Validate PCR and signed UKI policy update behavior.
- [ ] Validate independent root/home enrollment and recovery.
- [ ] Test TPM clear/replacement and firmware chnges.
- [ ] Complete security and performance acceptance.

**Exit:** x86-64 support is independently accepted.

### Gate 9 — Other platforms and fallback

- [ ] Define hardware provider qualification contract.
- [ ] Implement manual recovery profile where product requirements allow user presence.
- [ ] Implement explicit unencrypted fallback for platforms without a trusted unattended provider and where user input is not acceptable.
- [ ] Verify no silent downgrade from encrypted to unencrypted storage.
- [ ] Document the protection limitations for each product profile.

## 15. Acceptance criteria

Production M13 must not be marked complete until all relevant platform gates pass.

- [ ] Each supported device receives unique primary unlock material.
- [ ] Generic images and release artifacts contain no production unlock or recovery secrets.
- [ ] Pre-boot components are authenticated before the provider can release/use the device-bound secret.
- [ ] Root LUKS2 (including `/etc` and `/var`) and independent `/home` LUKS2 unlock without user interaction on qualified unattended platforms.
- [ ] Recovery credentials are independent, high entropy and stored outside the device.
- [ ] Root, `/var`, `/home`, machine-id, A/B update and factory-reset lifecycle tests pass.
- [ ] Failed provider, tampered boot, invalid volume, corrupted header and missing hardware fail closed.
- [ ] Authorized firmware/UKI updates and rollback are supported without weakening the unlock policy.
- [ ] No secrets leak into initrd/UKI, ESP/XBOOTLDR, factory defaults, logs, crash dumps, swap or build outputs.
- [ ] Performance and reliability are accepted on physical target hardware.
- [ ] Platform support is declared independently for RPi4, RPi5 and x86-64.
- [ ] Unsupported hardware follows the explicit manual-unlock or unencrypted fallback policy; no insecure automatic downgrade occurs.

## 16. Primary references

### Raspberry Pi

- [Raspberry Pi Security Architecture](https://www.raspberrypi.com/documentation/security/security-architecture.html)
- [Raspberry Pi Secure Boot Provisioner](https://www.raspberrypi.com/documentation/security/secure-boot-provisioner.html)
- [Raspberry Pi Secure Boot Provisioner source](https://github.com/raspberrypi/rpi-sb-provisioner)
- [Raspberry Pi USB Boot — Secure Boot implementation details](https://github.com/raspberrypi/usbboot/blob/master/docs/secure-boot.md)
- [Raspberry Pi Secure Boot Provisioner — Pi 4 device guidance](https://github.com/raspberrypi/rpi-sb-provisioner/blob/main/docs/device-guidance/pi4.md)
- [Raspberry Pi 4 Boot Security whitepaper](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)
- [Raspberry Pi OTP private-key utility](https://github.com/raspberrypi/rpi-eeprom/blob/master/tools/rpi-otp-private-key)
- [Raspberry Pi firmware crypto API header](https://github.com/raspberrypi/utils/blob/master/rpifwcrypto/rpifwcrypto.h)
- [Raspberry Pi 4 Boot Security whitepaper](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)

### systemd / TPM2 / x86-64

- [systemd-cryptenroll manual](https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptenroll.html)
- [systemd-cryptsetup-generator manual](https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptsetup-generator.html)
- [systemd-stub manual](https://www.freedesktop.org/software/systemd/man/latest/systemd-stub.html)
- [systemd TPM2 PCR policies](https://systemd.io/TPM2_PCR_POLICY/)
- [Ubuntu hardware-backed disk encryption requirements](https://ubuntu.com/desktop/docs/en/latest/reference/hardware-backed-disk-encryption-requirements/)

### OVOS project policy

- [`../ENCRYPTION.md`](../ENCRYPTION.md)
- [`../SECURITY.md`](../SECURITY.md)
- [`../ARCHITECTURE.md`](../ARCHITECTURE.md)
- [`../ROADMAP.md`](../ROADMAP.md)
- [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md)

## 17. Current status

This document defines the research and engineering gates for M13 device-bound storage encryption. It does not select a final provider or authorize OTP programming.

The first target is RPi4/BCM2711, but the OTP/firmware-crypto route is conditional on exact stepping support, complete verified-boot integration and an acceptable threat model. RPi5/BCM2712 is a separate follow-on qualification. x86-64 TPM2 support is a later independent provider. Hardware without a validated unattended provider must use an explicitly selected manual-recovery profile or an unencrypted profile; it must never silently weaken the security policy.

Until the applicable gates pass, production LUKS2 root/home encryption remains **BLOCKED** in [`../ENCRYPTION.md`](../ENCRYPTION.md) and M13 remains **BLOCKED / DEFERRED** in [`../ROADMAP.md`](../ROADMAP.md).


## AstrOS comparative research — signed PCR policy and initrd-only release

AstrOS provides a concrete reference for systemd signed PCR policies, separate PCR signing material and an initrd-specific policy reference. Add this x86-64 investigation without changing the RPi4/5 provider strategy or accepted root/home separation:

- [ ] Confirm support for `SignExpectedPcr=`, `SignInitrdPCRs=`, PCR policy key/certificate and `--tpm2-public-key-policyref=initrd` in pinned systemd 262/mkosi/cryptsetup.
- [ ] Record actual PCR7/PCR11 measurements and event logs on target UEFI hardware; do not copy AstrOS PCR selection without evidence.
- [ ] Demonstrate initrd policy restriction prevents release of root unlock credential to normal host userspace.
- [ ] Test signed PCR policy updates for authorized UKI/initrd updates and rollback.
- [ ] Keep PCR-policy signing key separate from Secure Boot, Verity and release-manifest keys; document custody and rotation.
- [ ] Test independent root and home enrollment/recovery under the policy.

Detailed acceptance criteria are in [ASTROS-COMPARATIVE-RESEARCH.md](ASTROS-COMPARATIVE-RESEARCH.md). This is later x86-64 research and does not establish RPi4 OTP feasibility.
