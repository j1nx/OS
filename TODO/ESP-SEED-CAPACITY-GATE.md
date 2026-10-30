# Historical experiment — temporary ESP seed staging capacity gate

> **SUPERSEDED — DO NOT EXECUTE**

**Original purpose:** measure whether a compressed bootstrap bundle could be staged on the 512 MiB ESP and copied by first-boot `systemd-repart` into a newly created `OVOS-SEED` partition.

**Current decision:** this is not part of the selected architecture. The factory image creates the `OVOS-SEED` destination partition but deliberately does **not** include bootstrap payloads. The ESP remains dedicated to Raspberry Pi firmware, EDK2 handoff files and the minimal EFI boot chain. XBOOTLDR carries the initial and rolling UKIs. Neither partition is a seed-payload staging area.

Do not execute the measurement or first-boot procedure below the current design line, and do not use its 512 MiB capacity result as a release gate. The temporary ESP-staging option is superseded and must not be reintroduced through build configuration, initrd mounts or `CopyFiles=` without an explicit architecture decision reopening it.

## Why this document is retained

The experiment captured a previous proposal involving:

- a temporary `/ovos-artifacts/` directory on ESP;
- an initrd read-only mount at `/sysroot/boot-seed-source`;
- first-boot `systemd-repart` visibility through `--root=/sysroot`;
- `CopyFiles=` into a newly created `OVOS-SEED` filesystem;
- a free-space reserve calculation for the 512 MiB ESP.

Those steps are retained here as historical context only. They are not current implementation instructions. In particular, `CopyFiles=` does not refresh an already-existing partition, so it is not a recovery or replacement mechanism for the selected factory-created `OVOS-SEED` partition.

## Current authoritative documents

- [`README.md`](README.md) — TODO directory index and current invariants.
- [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md) — current GPT, seed and update design.
- [`OVOS-SEED-ENGINEERING.md`](OVOS-SEED-ENGINEERING.md) — active acquisition/population engineering gate.
- [`../ARCHITECTURE.md`](../ARCHITECTURE.md) — accepted architecture decisions.
- [`../ENCRYPTION.md`](../ENCRYPTION.md) — persistent-storage encryption policy and implementation blocker.

The outstanding engineering work is to select and validate a secure way to acquire and populate the existing `OVOS-SEED` partition, including signature/digest verification, idempotent retry and invalid-partition recovery. Authenticated network acquisition and verified recovery media remain candidates; neither is selected by this note.
