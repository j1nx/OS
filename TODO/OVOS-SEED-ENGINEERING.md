# OVOS-SEED — acquisition and population engineering gate

**Status:** DESTINATION ACCEPTED — CONTENT ACQUISITION / POPULATION OPEN  
**Target:** Raspberry Pi 4 / BCM2711, aarch64  
**Installer:** `systemd-sysupdate` selected; source acquisition and seed-partition population mechanism not yet selected  
**Related documents:** [`README.md`](README.md), [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md), [`LAYER2-4-IMPLEMENTATION-RESEARCH.md`](LAYER2-4-IMPLEMENTATION-RESEARCH.md), [`../ARCHITECTURE.md`](../ARCHITECTURE.md), [`../DEVELOPMENT.md`](../DEVELOPMENT.md), [`../ENCRYPTION.md`](../ENCRYPTION.md)

## 1. Accepted partition and image lifecycle

The factory image creates the dedicated `OVOS-SEED` GPT partition. The partition is a destination for the minimum public bootstrap artefacts; it is deliberately **empty of those payloads in the factory image**. This is the accepted placement decision. It is not an accepted seed-content sourcing implementation.

The factory image also supplies the 512 MiB ESP, XBOOTLDR, populated `usr-A` and matching `usr-verity-A`. The initial signed UKI is on XBOOTLDR. The ESP carries the Raspberry Pi firmware/EDK2 handoff and minimal EFI boot chain only. No temporary ESP staging or ESP-to-XBOOTLDR UKI migration is part of the selected design.

First-boot `systemd-repart` creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, separate `/home` and other configured GPT state partitions. First-boot setup creates `/var` as a Btrfs subvolume within persistent root. `/var` is not a separate GPT partition or DDI.

## 2. Decisions that must not be reopened implicitly

- Do not populate `OVOS-SEED` from an assembly-only source in build-time `mkosi.repart/` as an unapproved one-partition factory-population exception.
- Do not stage seed images under `/ovos-artifacts/` on ESP or mount ESP in initrd to feed `CopyFiles=`.
- Do not put bootstrap payloads in immutable `/usr`, `/usr/share/factory` or XBOOTLDR.
- Do not treat `CopyFiles=` as a method for refreshing, replacing or repairing a partition that already exists.
- Do not describe `/var` as a separate filesystem or as already protected by LUKS2. Root LUKS2 (which would cover `/etc` and the `/var` subvolume) remains target policy, blocked pending unattended per-device unlock and recovery.

A change to any of these constraints requires an explicit project architecture decision recorded in [`../ARCHITECTURE.md`](../ARCHITECTURE.md) and the corresponding implementation-status update.

## 3. Open acquisition and population alternatives

The required outcome is a securely populated `OVOS-SEED` partition whose content can be consumed as a trusted source by the selected first-boot seed installer. Two candidate acquisition families remain under investigation:

1. **Authenticated network acquisition.** Retrieve a release manifest and artefacts from an approved endpoint, validate the signing identity, digest, hardware architecture, Host compatibility and version floor, then populate the existing seed partition without allowing a partially downloaded set to be activated.
2. **Verified recovery media.** Obtain the same release manifest and artefact set from explicitly supported recovery media. The media path must use the same trust policy as network acquisition; physical presence alone is not proof of authenticity.

Neither route is accepted. The implementation must also decide whether acquisition writes directly into the seed filesystem or uses a temporary staging area on persistent storage before an atomic/validated promotion. That detail must be proven against the actual partition and filesystem lifecycle rather than assumed here.

## 4. Required security and lifecycle contract

Before any seed artefact can be installed or activated:

- verify a signature from a Host-trusted release identity over a canonical manifest;
- verify every artefact digest and ensure the manifest covers the exact files to be consumed;
- validate artifact ID, release/version, architecture, Host compatibility and Runtime ABI requirements;
- reject unknown, incomplete, duplicated, stale or mismatched artefacts;
- ensure the destination is the expected `OVOS-SEED` GPT partition and not an arbitrary removable or boot volume;
- prevent activation while content is incomplete or verification has failed;
- retain enough state to make retries idempotent after interruption or power loss;
- define how an invalid, corrupt, missing or obsolete seed partition is replaced or recovered;
- define retention and factory-reset/reseed behaviour without restoring an incompatible release.

`systemd-sysupdate` remains the selected installer for the versioned Runtime/service seed artefacts. It does not by itself solve the secure acquisition/population of the source partition. If the selected path supplies local source files, do not assume that sysupdate `Verify=` authenticates local directories or regular files; implement and test a separate manifest/signature preflight. The online URL-source verification semantics and local-source semantics must not be conflated.

## 5. Ordering requirements

The first-boot seed operation must not run merely because a path below `/var/lib` exists. It must wait until:

1. first-boot persistent root creation and mount have succeeded;
2. the `/var` Btrfs subvolume has been created, mounted and validated;
3. `/etc/machine-id` has been created/persisted and the initrd-to-host identity handoff has passed;
4. the seed acquisition result and its trust manifest have passed validation;
5. the target storage path and free-space budget are suitable for installation.

The production root LUKS2 layer is not implemented yet. When it is introduced, root unlock must become a prerequisite for the `/var`-dependent part of this operation; do not claim that the current prototype already performs that unlock.

## 6. Acceptance gates

- [ ] The flashed factory image contains exactly one `OVOS-SEED` destination partition with the expected GPT type, label, filesystem and measured capacity; seed payload files are absent from the factory image.
- [ ] ESP and XBOOTLDR contain only their assigned boot artefacts; no bootstrap payload staging exists there.
- [ ] One acquisition path (network or verified recovery media) is selected and specified end-to-end.
- [ ] The signing key/trust anchor, manifest schema and per-artifact digest checks are defined and verified on target.
- [ ] Acquisition into the existing partition is interruption-safe and idempotent.
- [ ] Invalid, incomplete, mismatched and obsolete seed sets fail closed.
- [ ] First-boot ordering waits for persistent root, `/var` subvolume and machine identity validation.
- [ ] `systemd-sysupdate` consumes only the verified, compatible source set and installs to the intended persistent paths.
- [ ] Retry, power-loss, disk-full, factory-reset and invalid-partition recovery are tested.
- [ ] The active Host/Runtime/service state remains bootable or recoverable if seed acquisition or installation fails.

## 7. Implementation status

This document records an active engineering gate, not a selected implementation. The accepted destination partition exists in the factory image by design; the payload is not included. The approved secure population path, signature verifier, retry/recovery transaction and target validation remain open. Do not mark the seed path complete until those tests pass on the generated image and target hardware.

See [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md) for the integrated partition, Host A/B, sysupdate and rollback design. The former ESP staging worksheet is retained as [`ESP-SEED-CAPACITY-GATE.md`](ESP-SEED-CAPACITY-GATE.md), explicitly superseded.
