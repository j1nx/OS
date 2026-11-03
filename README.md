<div align="center">

# OpenVoiceOS OS

### An open, privacy-first operating system foundation for voice-enabled devices.

[Website](https://www.openvoiceos.org) · [Documentation](https://openvoiceos.github.io/ovos-technical-manual/) · [Community](https://github.com/OpenVoiceOS) · [Blog](https://blog.openvoiceos.org/)

</div>

OpenVoiceOS OS is a purpose-built Linux operating-system project for running **[OpenVoiceOS](https://github.com/OpenVoiceOS/OpenVoiceOS)** on dedicated, voice-enabled hardware. It aims to provide a dependable, transparent and maintainable foundation for devices that put users in control of their voice technology and data.

This repository focuses on the **operating system**: how the device boots, how its software is built and composed, how services are isolated, and how the system can be updated and recovered. It does not replace the OpenVoiceOS voice-assistant framework.

> **Project status:** Active development. This is an engineering project, not a production-ready distribution or a recommended end-user installation image. Features described as goals or design decisions may still be under implementation and validation.

---

## Why OpenVoiceOS OS?

Voice-enabled devices should not require users to surrender control of their hardware, software or personal data. OpenVoiceOS is built around an open and modular voice platform; this OS project explores the dedicated Linux foundation needed to deploy that platform as a reliable appliance.

The project is guided by a few principles:

- **Privacy and user control** — support local, self-hosted voice experiences and make data handling transparent.
- **Open source by design** — build on inspectable components and reproducible, reviewable configuration.
- **Immutable system foundation** — separate operating-system code from configuration and persistent device state.
- **Modular services** — keep platform capabilities and OVOS application services independently manageable.
- **Security and recoverability** — work toward verified boot, filesystem integrity, service isolation and reliable update/rollback paths.
- **Embedded performance** — treat responsiveness, resource limits and graceful failure as first-class engineering concerns.

These are architectural goals, not a claim that every capability is already production-complete.

## What is being built?

The current development target is a minimal, appliance-style Linux image for **Raspberry Pi 4 (BCM2711, 64-bit ARM)**. The architecture is intended to grow to additional hardware platforms after the current baseline is validated.

At a high level, the system combines:

| Building block | Role |
|---|---|
| **Buildroot** | Authoritative production of target userspace and platform components |
| **mkosi & systemd-repart** | Image composition and GPT partition layout |
| **EDK2, systemd-boot & UKI** | UEFI boot flow and unified kernel images |
| **systemd** | Service lifecycle, device integration and resource/security controls |
| **Linux** | Kernel and hardware support |
| **OpenVoiceOS** | Voice-assistant services, skills and user-facing capabilities |

The longer-term design uses an immutable `/usr`, persistent Btrfs state, verified boot and image integrity, and independently managed runtime/service artifacts. The exact update, recovery, encryption and isolation mechanisms are being implemented and tested incrementally.

## Current status

A generated development image has booted on Raspberry Pi 4 hardware and in QEMU. This is an important prototype milestone, but it is not equivalent to a production release. The project is still validating the complete boot and trust chain, first-boot storage lifecycle, runtime packaging, service isolation, update/rollback and hardware behaviour.

For the evidence-based implementation status and remaining blockers, see the [development overview](DEVELOPMENT.md) and [roadmap](ROADMAP.md).

## Documentation

| Document | What it covers |
|---|---|
| [Development & technical overview](DEVELOPMENT.md) | Detailed project status, build pipeline, target architecture and implementation notes |
| [Architecture](ARCHITECTURE.md) | System layers, component boundaries and architectural decisions |
| [Roadmap](ROADMAP.md) | Milestones, evidence, open work and decision register |
| [Security](SECURITY.md) | Threat model, trust boundaries and security requirements |
| [Encryption](ENCRYPTION.md) | Data-at-rest policy, encrypted swap, provisioning and recovery |
| [Performance](PERFORMANCE.md) | Scheduling, memory management and performance validation |
| [Compression](COMPRESSION.md) | EROFS, Btrfs, initrd and artifact-compression research |
| [Implementation notes and TODO index](TODO/README.md) | Active research, implementation design documents and superseded experiments |
| [Image update chain](TODO/IMAGE-UPDATE-CHAIN.md) | GPT layout, seed lifecycle, systemd-sysupdate and A/B update design |

## Getting involved

OpenVoiceOS is a community-driven open-source project. There are many ways to take part, from software development and testing to documentation, translation and community support. Start with the [OpenVoiceOS contribution guide](https://www.openvoiceos.org/contribution) to learn how to help across the wider project.

For this repository, please read the [development overview](DEVELOPMENT.md) before attempting a build or proposing architectural changes. The project is evolving quickly, and the documented implementation status and design constraints matter.

- [OpenVoiceOS on GitHub](https://github.com/OpenVoiceOS)
- [OpenVoiceOS project](https://www.openvoiceos.org)
- [OpenVoiceOS Technical Manual](https://openvoiceos.github.io/ovos-technical-manual/)
- [OpenVoiceOS Blog](https://blog.openvoiceos.org/)

---

<div align="center">

**Open infrastructure for voice AI. Built in the open.**

</div>


## External implementation research

- [AstrOS comparative research](TODO/ASTROS-COMPARATIVE-RESEARCH.md) — approved implementation and validation follow-up for TPM2 PCR policies, Verity/image policy, sysupdate, CI, signing-key lifecycle and recovery. Existing OVOS architecture decisions remain authoritative.
