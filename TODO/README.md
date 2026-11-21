# TODO — research and implementation documents

This directory contains focused research notes, engineering gates and implementation designs that support the OpenVoiceOS OS architecture. These documents provide detail for specific work items; they do not replace the repository's canonical architecture, implementation-status or roadmap documents.

## Documentation ownership

Use the root-level documents as the project-wide source of truth:

- [`../README.md`](../README.md) — public project overview and entry point.
- [`../DEVELOPMENT.md`](../DEVELOPMENT.md) — repository, build pipeline and evidence-based implementation status.
- [`../ARCHITECTURE.md`](../ARCHITECTURE.md) — accepted architectural decisions and system contracts.
- [`../ROADMAP.md`](../ROADMAP.md) — milestone status, evidence and remaining acceptance work.
- [`../SECURITY.md`](../SECURITY.md) and [`../ENCRYPTION.md`](../ENCRYPTION.md) — security and data-at-rest policy.
- [`../PERFORMANCE.md`](../PERFORMANCE.md) and [`../COMPRESSION.md`](../COMPRESSION.md) — performance and storage-compression research.

A TODO document may elaborate an implementation but must not silently redefine a decision recorded in those canonical files. When a decision changes, update the canonical document and the affected TODO documents in the same documentation pass. Keep prototype evidence, accepted decisions, proposals and unresolved gates explicitly distinguished.

## Active design and implementation documents

| Document | Scope | Current status |
|---|---|---|
| [`IMAGE-UPDATE-CHAIN.md`](IMAGE-UPDATE-CHAIN.md) | Factory GPT layout, A/B Host `/usr` and UKI cohort, first boot, seed lifecycle, sysupdate, boot health and rollback | Design baseline. Implementation and end-to-end acceptance remain open. |
| [`LAYER2-4-IMPLEMENTATION-RESEARCH.md`](LAYER2-4-IMPLEMENTATION-RESEARCH.md) | Layer 2 Runtime, Layer 3 Portable Services, Layer 4 skills/plugins, artifact trust and update mapping | Architecture direction recorded; Runtime/Portable Service prototype and several execution/update choices remain open. |
| [`OVOS-SEED-ENGINEERING.md`](OVOS-SEED-ENGINEERING.md) | Accepted `OVOS-SEED` destination and the unresolved secure acquisition/population path | Active engineering gate. Destination partition is selected; payload source and population mechanism are not. |
| [`SYSTEMD-SERVICE-HARDENING.md`](SYSTEMD-SERVICE-HARDENING.md) | Per-service hardening, Portable Service image trust, sysext/confext controls and acceptance tests | Design accepted; implementation and per-service validation remain open. |
| [`UNSEENET-INTEGRATION.md`](UNSEENET-INTEGRATION.md) | Evaluation of Unseenet, Foundation participation, optional Layer 3 node service, Layer 4 OVOS API integration, security and performance gates | Research plan added; no integration approved. External-host evaluation and upstream engagement are the next steps. |

## Historical / superseded experiment

| Document | Historical scope | Current treatment |
|---|---|---|
| [`ESP-SEED-CAPACITY-GATE.md`](ESP-SEED-CAPACITY-GATE.md) | Temporary staging of seed payloads on the 512 MiB ESP so first-boot repart could copy them into a newly created seed partition | Superseded. Do not run this capacity gate or implement ESP staging under the current architecture. Retained only to explain the rejected approach. |

## Current invariants relevant to this directory

1. The factory image contains the 512 MiB ESP, XBOOTLDR, the `OVOS-SEED` destination partition, populated `usr-A` and matching `usr-verity-A`. The initial signed UKI is on XBOOTLDR.
2. Bootstrap payloads are **not** bundled into the factory image. The secure acquisition and population path for the already-created `OVOS-SEED` partition remains open. Authenticated network acquisition and verified recovery media are candidates, not accepted implementations.
3. Do not move the seed payload into `/usr/share/factory`, ESP or XBOOTLDR. Do not revive the assembly-only factory-population or temporary ESP-staging proposals without an explicit architecture decision.
4. First-boot `systemd-repart` creates `usr-B`, `usr-verity-B`, the persistent root Btrfs partition, separate `/home` and other configured state partitions. First-boot setup creates `/var` as a Btrfs subvolume inside persistent root; `/var` is not a separate GPT partition or DDI.
5. `systemd-sysupdate` is the selected seed installer, but it does not itself decide how the seed content is securely acquired or how an invalid `OVOS-SEED` partition is repaired.
6. LUKS2 root and independent `/home` encryption are target policy only. Production implementation remains blocked pending unattended device-specific unlock, provisioning and recovery. Do not describe `/var` as currently encrypted or as a separate encrypted filesystem.

## Maintenance rules

- Put accepted project-wide decisions in `ARCHITECTURE.md`; track implementation evidence and blockers in `DEVELOPMENT.md` and `ROADMAP.md`.
- Keep task-level design detail in the relevant TODO document and link back to the canonical documents.
- Mark old proposals as superseded rather than leaving them alongside the current design as if both were available options.
- Do not mark an item complete because a design or template exists. Require generated-image, runtime, negative-test and recovery evidence appropriate to the task.

## AstrOS comparative research

- [ASTROS-COMPARATIVE-RESEARCH.md](ASTROS-COMPARATIVE-RESEARCH.md) — approved comparison with AstrOS, including TPM2 signed PCR/initrd policy, Verity/image-policy alternatives, sysupdate, CI provenance, key rotation, factory reset and implementation acceptance gates.

## Unseenet integration research

- [UNSEENET-INTEGRATION.md](UNSEENET-INTEGRATION.md) — evaluation of Unseenet, Foundation participation, optional Layer 3 node service, Layer 4 OVOS API integration, security and performance gates.

## systemd research and implementation reviews

- [SYSTEMD-MAIN-BRANCH-RESEARCH.md](SYSTEMD-MAIN-BRANCH-RESEARCH.md) — general systemd main-branch audit covering Portable Service trust, image trust and Verity, repart matching metadata, UAPI.16, sysupdate Varlink, io_uring sandboxing, TPM2, cryptenroll limitations and related integration gates.
- [SYSTEMD-LAYER2-IMPLEMENTATION-REVIEW-2026-11-04.md](SYSTEMD-LAYER2-IMPLEMENTATION-REVIEW-2026-11-04.md) — historical implementation-specific review of the Layer 2 Runtime pipeline, Portable DDI, sysupdate, seed integration and associated systemd requirements.

## Thalovant comparative research

- [THALOVANT-COMPARATIVE-RESEARCH.md](THALOVANT-COMPARATIVE-RESEARCH.md) — approved comparison of Thalovant's hosted control plane, OVOS SkillKit, HiveMind policy admission, formal OVOS interface specifications, SDKs and operational patterns. Research only; existing OVOS OS architecture remains authoritative.
