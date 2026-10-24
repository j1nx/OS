# Factory-populated OVOS-SEED — engineering recommendation, not yet accepted

This variant is the current engineering recommendation because it removes the dependency on spare capacity in the existing 512 MiB ESP and does not require mounting ESP inside initrd solely to populate the seed partition. It creates exactly one additional partition in the factory image: `OVOS-SEED`. XBOOTLDR, the inactive `usr-B`/`usr-verity-B` slots and other configured state partitions remain first-boot-created from immutable `/usr/lib/repart.d`.

This is **not yet an accepted change** to the project's current rule that all remaining partitions are created at first boot. The project owner must consciously accept this one-partition exception before enabling these files in the build.

## Intended contents

The assembly-only input tree contains only the minimum public seed payload:

```text
ovos-artifacts/
  bootstrap-manifest.json
  bootstrap-manifest.json.sig
  ovos-runtime_<version>.raw.xz
  ovos-messagebus_<version>.raw.xz
  ovos-core_<version>.raw.xz
  [optional reviewed hardware add-ons]
```

The actual build must pass this tree as a source to build-time `systemd-repart` without installing it into the Host filesystem tree. Validate that it is absent from the generated Host `/usr`, root filesystem and other partitions; only the `OVOS-SEED` partition may contain this payload. Do not simply add the files to a generic root overlay, because that can cause them to be copied into another image filesystem. The exact mkosi/repart source-root wiring is a required prototype task.

## Lifecycle

1. Build the signed seed manifest and source artefact inventory on the build machine.
2. `mkosi.repart/05-ovos-seed.conf` creates and populates `OVOS-SEED` as part of the factory disk image; this source is not under `/usr/share/factory`.
3. The matching runtime `/usr/lib/repart.d/05-seed-populated-match.conf` matches the already-present seed partition and must not attempt to reformat or repopulate it.
4. On first boot, after `/var` is mounted, unlocked where required and validated against the machine-ID/DDI contract, mount `OVOS-SEED` read-only at `/run/ovos-seed`.
5. Verify a Host-trusted signature over the bootstrap manifest and every listed compressed file digest before running local-source `systemd-sysupdate` component transfers.
6. Keep the seed partition across ordinary updates and supported factory resets. If the seed is older than the active Host's minimum version floor, do not activate it; acquire a compatible signed set through the approved online/recovery path.

## Acceptance gates

- The assembly-only source path is visible to build-time `systemd-repart` but is excluded from every other partition payload.
- The actual GPT contains a single `OVOS-SEED` partition with the expected type, label, size and read-only GPT attribute.
- Seed files and manifest signature/digests validate after flashing and mounting the partition read-only.
- First-boot `systemd-repart` recognizes the existing seed partition and does not alter its contents.
- Empty/missing/foreign `/var` and manifest verification failures prevent seed activation.
- The factory image size increases by the measured seed partition size, but Host `/usr` does not grow by the same amount.

If the one-partition exception is not accepted, do not install this variant. Use `variants/firstboot-created-seed/` and pass `tests/ESP-SEED-CAPACITY-GATE.md` instead.
