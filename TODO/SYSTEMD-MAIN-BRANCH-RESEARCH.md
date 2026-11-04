# OpenVoiceOS Immutable OS — systemd main-branch research and integration TODO

**Document type:** Upstream systemd source/commit/PR audit and project integration plan  
**Review date:** 2026-11-04  
**Upstream baseline:** `systemd/systemd` main, inspected 2026-11-04; systemd v262.1 is the latest stable release observed and v263 is in development  
**Project baseline:** `j1nx/OS` main, tree `35a60750f31b2a25f6434069c4e7240ed68ea533`  
**Primary target:** Raspberry Pi 4 / BCM2711 / AArch64 / Cortex-A72  
**Follow-on targets:** Raspberry Pi 5; x86-64 UEFI + TPM2 where available  
**Build chain:** Buildroot + br2-external → mkosi/systemd-repart → EROFS + dm-verity → signed UKI → EDK2/UEFI → systemd  
**Status:** RESEARCH — actionable opportunities identified; proposals and merged code must be pinned and tested before adoption  
**Scope:** systemd source, main-branch commits, open/closed PRs, NEWS/man pages and cross-reference against OS docs, issues and configuration

---

## 0. Executive summary

The systemd main branch contains several developments directly relevant to OVOS Immutable OS. The most important are not generic service-manager changes, but improvements to image identity, image authenticity, Portable Service trust, partition artifact metadata, sysupdate control interfaces, key handling, and service sandbox enforcement.

### Highest-value findings

1. **Portable Service Verity/signature pinning is being redesigned** ([PR #44592](https://github.com/systemd/systemd/pull/44592), open at review). This is directly relevant to our Layer 2 Runtime + Layer 3 Portable Service composition. The proposed `portablectl attach --pin-protection=` makes the image protection level/signature part of the generated image policy, rather than merely pinning partition layout. This should become a mandatory prototype gate.
2. **systemd-repart is gaining system-targeted DDI xattrs** ([PR #44605](https://github.com/systemd/systemd/pull/44605), open). It can stamp generated image files and split artifacts with matching constraints for hostname, machine-id, machine tags, image id/version and OS id/version. This is useful for selecting hardware-/device-specific sysext/confext images, but is explicitly not a trust primitive: xattrs are mutable unless covered by a signed manifest.
3. **Vendor unit enablement semantics were fixed** ([PR #44606](https://github.com/systemd/systemd/pull/44606), merged). Read-only `/usr` vendor `.wants/`, `.requires/` and `.upholds/` symlinks now behave more coherently with `systemctl is-enabled/disable`. This matters to our immutable vendor-unit model and generator/preset policy.
4. **systemd-sysupdate is moving away from the experimental sysupdated D-Bus API toward direct Varlink use.** systemd v262 release notes announce removal of the experimental D-Bus API in v263; clients should talk to sysupdate via Varlink. This affects any future OVOS update coordinator / UI integration.
5. **Image provenance tooling is growing:** `systemd-manifest join` ([PR #44612](https://github.com/systemd/systemd/pull/44612), open) enables deterministic combination of UAPI.16 manifests, but it explicitly does not verify input manifests. This could support layered build provenance only if each input is verified before joining and the output is signed.
6. **systemd is tightening sandboxing around io_uring** ([PR #44617](https://github.com/systemd/systemd/pull/44617), merged). `SystemCallFilter=`, `RestrictAddressFamilies=` and `RestrictSUIDSGID=` were bypassable by equivalent io_uring operations; new kernel support is used to enforce matching filters. This is highly relevant to our service-hardening contract but requires compatible Linux kernel support.
7. **UKI tooling is being prepared for a C implementation** ([PR #44599](https://github.com/systemd/systemd/pull/44599), open helpers). This may reduce dependence on Python-based ukify in the longer term, but should not be treated as immediately available. Our initrd deliberately removes Python and ukify, so this is worth tracking for build-host/target tool separation rather than changing the current boot path.

### Strategic conclusion

Keep systemd v262 as the current compatibility baseline while tracking v263 main. Do not pull main wholesale. Instead:
- prototype v263 image-policy and Portable Service trust features independently;
- track sysupdate Varlink API migration before creating a client contract;
- integrate image matching/provenance metadata into future manifests;
- revisit hardening directives when the kernel supports io_uring filters;
- pin exact systemd/mkosi commits and tool versions in every reproducible build.

No existing OVOS architecture decision is changed by this research. In particular, the accepted EROFS + Verity A/B Host design, separate Runtime / Portable Service boundary, `OVOS-SEED` destination, and deferred LUKS2 implementation remain intact.

---

## 1. Review method, scope and evidence quality

This review used the public upstream `systemd/systemd` GitHub repository, its main branch, recent commits, pull requests and source documentation available on 2026-11-04. The private OVOS repository was inspected on its `main` branch, including canonical markdown, TODO documents, mkosi/repart definitions, sysupdate transfer files and initrd configuration. GitHub issue search was used to locate repository issue content. Search results returned issue bodies that correspond to the project's active design discussions; the issue result list was noisy and not a complete audited inventory of all issue numbers.

Status vocabulary:
- **Merged:** code landed in upstream main; still needs inclusion in a pinned release/commit and local test.
- **Open PR:** proposal only; not a dependency or currently available feature.
- **Release note:** upstream documented future removal/migration or stable behavior.
- **Existing capability:** already documented in systemd 262; not new main-branch work, but potentially underused in OVOS.
- **Candidate:** technically relevant, but needs a project-specific prototype before an architectural decision.

Do not treat PR state as equivalent to a tagged stable release. systemd v263 was still under development at the review date. The v263 milestone records RC1 scheduled for 2026-11-19 and final due 2026-12-17. Confirm current status before each future adoption.

---

## 2. High-priority upstream developments

### 2.1 Portable Service image protection pinning — PR #44592

**Upstream:** https://github.com/systemd/systemd/pull/44592  
**Title:** portable: rework verity pinning and signature checks on attach  
**Observed state:** Open on 2026-11-04; created 2026-11-02; reviewed with security/correctness discussion.

The proposal changes the policy generated by `portablectl attach` and `reattach`:
- by default, pin filesystem types, partition flags and which partitions exist;
- optional `--pin-protection=yes` also pins dm-verity protection and signatures;
- with protection pinning enabled, attach rejects a Verity signature that the host does not trust, rather than allowing service startup to fail later;
- the choice is exposed via the Portable D-Bus API flag `SD_SYSTEMD_PORTABLE_PIN_PROTECTION`.

**OVOS relevance — very high**

Our selected Runtime and service artifacts are raw EROFS + Verity, and the Runtime is composed with service-specific Portable Service extensions. Our current architecture already states that a signed Host UKI does not authenticate arbitrary sibling images on another partition. PR #44592 potentially makes Portable Service image attachment itself enforce a consistent protection contract.

**Important review caveat:** the PR's own review found subtle policy edge cases around clearing Verity/signature flags and preserving the existence of discovered partitions. This is exactly why we must not consume an unmerged PR as a stable contract.

**Actions**
- [ ] Track PR #44592 through merge and first release.
- [ ] Once merged in a pinned build, build a Runtime base image and one messagebus Portable Service extension with signed dm-verity.
- [ ] Compare `portablectl attach` defaults against `--pin-protection=yes`.
- [ ] Negative-test: unsigned image, untrusted signer, missing Verity, altered protection level, removed partition, wrong filesystem, substituted extension and valid Verity with untrusted signature.
- [ ] Confirm whether policy pinning survives reattach, daemon restart, image replacement and update/rollback.
- [ ] Set project policy: production Portable Services must reject downgrade from signed Verity to unsigned/unprotected image.
- [ ] Add separate trust anchors/key rotation design for Host, Runtime and Portable Service artifact classes.

**Recommendation:** HIGH priority. This belongs in the acceptance criteria for the Layer 2/3 image format gate and `TODO/SYSTEMD-SERVICE-HARDENING.md`.

### 2.2 systemd-repart DDI matching xattrs — PR #44605

**Upstream:** https://github.com/systemd/systemd/pull/44605  
**Title:** repart: add --match-xattr-…= switches to restrict images to systems  
**Observed state:** Open, updated 2026-11-04.

The proposal introduces `systemd-repart` switches which place UAPI matching xattrs on generated regular-file images and split artifacts:
- hostname;
- machine-id;
- machine tags;
- image id/version;
- OS id/version.

The same metadata may also appear in a generated GPT manifest's `extendedAttributes` fields and thus be covered by its signature. The PR recommends matching this with the corresponding `MATCH_*` entries in the image's `extension-release` file.

**OVOS relevance — very high**

We have machine-profile-driven host configuration, optional hardware-specific sysext/confext, multiple hardware platforms and independently updated artifacts. The matching mechanism could prevent an image built for one class of device/OS version from being selected on another. It is particularly interesting for:
- RPi4 vs RPi5;
- board/SoC-specific hardware add-ons;
- versioned Runtime and Portable Service artifacts;
- future x86-64 host variants;
- optional audio/GUI/network hardware support.

**Security caveat:** the PR clearly says xattrs on a regular image file are not protected by the filesystem Verity tree and can be modified by anyone who can write the image file. Matching xattrs are therefore a fast filter/selection optimization, not proof of authenticity. The signed `extension-release` content and/or signed manifest remain authoritative.

**Actions**
- [ ] Track PR #44605 until merged/released.
- [ ] Define canonical OVOS image identity fields: `ID`, `VERSION_ID`, `IMAGE_ID`, `IMAGE_VERSION`, `MATCH_MACHINE_TAGS`, and where needed hardware/profile identifiers.
- [ ] Decide whether per-device `MATCH_MACHINE_ID` should ever be used for distributable images; avoid binding generic vendor artifacts to one device unless deliberately provisioning a unique image.
- [ ] Prototype RPi4-only and RPi5-only sysext images, plus one generic image, with both signed extension metadata and xattrs.
- [ ] Test mismatch behavior with `systemd-sysext`, `systemd.v`/vpick and `systemd-sysupdate MatchXAttr=`.
- [ ] Verify whether the xattrs survive mkosi split-artifact export, copying, download, cache, filesystem and recovery workflows.
- [ ] If UAPI.16 manifest signatures are adopted, ensure the xattrs are included in and verified through the signed manifest.
- [ ] Document the distinction between selection metadata and authenticity metadata in SECURITY.md.

**Recommendation:** HIGH priority; pursue as a compatibility/selection enhancement, not as a trust root.

### 2.3 systemd-sysupdate API transition to Varlink

**Source:** systemd v262 release notes; v263 future compatibility change.  
**Release:** https://github.com/systemd/systemd/releases/tag/v262

systemd v262 announces that the experimental `systemd-sysupdated` D-Bus API will be removed in v263. Clients are expected to speak directly to `systemd-sysupdate` using Varlink; `updatectl` is being reworked along those lines.

**OVOS relevance — very high**

The project selected `systemd-sysupdate` as the seed installer and uses it as the basis for:
- A/B Host artifact cohorts;
- optional Runtime/service images;
- host add-ons;
- future remote/first-boot bootstrap management.

We should avoid building an OVOS update coordinator around the experimental sysupdated D-Bus API. It would create a client interface that upstream has already scheduled for removal.

**Actions**
- [ ] Inspect v263 `systemd-sysupdate` Varlink schema and `updatectl` behavior after the changes land.
- [ ] Define an OVOS update-coordinator adapter around Varlink, not a hard-coded CLI parser or deprecated D-Bus API.
- [ ] Identify which operations are supported: list targets/transfers, check availability, acquire, verify, install, status/progress, cancel and feature/component operations.
- [ ] Decide whether the OVOS setup UI uses a local privileged broker that talks to Varlink; never expose unrestricted update control to untrusted local clients.
- [ ] Preserve one transaction layer above sysupdate for compatibility checks and service health/activation. sysupdate still does not determine OVOS application health.
- [ ] Test reconnect/restart behavior, missing update result, nullable responses, authorization and DBus coexistence.
- [ ] Keep DBus enabled in the OVOS system; Varlink is an additional interface, not a reason to disable the bus.

**Related PR:** #44589, “sysupdate: make Varlink CheckNew return nullable” (open at review). It makes “no update available” a nullable valid response instead of an error. Client code must distinguish no-update from transport/protocol failure.

**Recommendation:** HIGH priority before implementing any permanent update UI/API.

### 2.4 Signed UAPI.16 manifests and manifest composition — PR #44612

**Upstream:** https://github.com/systemd/systemd/pull/44612  
**Title:** manifest: add new "join" command for joining multiple manifests into one  
**Observed state:** Open on 2026-11-04.

The proposal adds `systemd-manifest join` for combining UAPI.16 manifests. It:
- merges object inventories deterministically;
- validates conflicts where the same object appears with incompatible metadata;
- canonicalizes object order and hardlink relationships;
- can sign the resulting manifest;
- does **not** verify input signatures; callers must verify inputs separately before joining.

**OVOS relevance — high**

Our build chain creates distinct artifacts: UKI, Host /usr, Verity data/signature, Runtime base, service extension, hardware extension and configuration extension. The current research calls for package/filesystem/ABI/SBOM/provenance manifests. UAPI.16 may provide a systemd-native mechanism to describe file trees and DDI partition images, with signature support.

**Actions**
- [ ] Track the PR and UAPI.16 manifest format.
- [ ] Evaluate UAPI.16 alongside existing package list, filesystem manifest, ABI manifest, SBOM and build provenance outputs; do not assume it replaces all of them.
- [ ] Prototype one manifest per independent artifact/layer.
- [ ] Verify every input manifest against the correct trust anchor before joining.
- [ ] Join only artifacts with compatible object semantics; sign the composed output with the relevant release key.
- [ ] Test deterministic output, duplicate path conflicts, hardlinks, missing parent entries, signature verification and altered inputs.
- [ ] Keep artifact-class signatures distinct where Runtime and Host have different trust owners.

**Recommendation:** MEDIUM-HIGH; important for supply-chain integrity but contingent on UAPI.16 maturity and toolchain support.

### 2.5 Unit sandboxing extended to io_uring — PR #44617

**Upstream:** https://github.com/systemd/systemd/pull/44617  
**Title:** core: apply sandboxing settings to io_uring operations  
**Observed state:** Merged 2026-11-04.

The PR addresses operations submitted via io_uring that could perform work equivalent to syscalls already restricted by unit sandbox settings. It applies filters to io_uring operations and adds `IOUringFilter=`. The implementation depends on Linux kernel support for io_uring registered BPF filters (described in the PR as available since Linux 7.0).

**OVOS relevance — high**

Our service-hardening work relies on the principle that restrictions are enforced regardless of which syscall interface a process uses. The PR specifically mentions:
- `IORING_OP_SOCKET` bypassing `RestrictAddressFamilies=`;
- `IORING_OP_OPENAT` creating SUID files despite `RestrictSUIDSGID=`;
- io_uring operations bypassing relevant `SystemCallFilter=` restrictions.

This is a direct fit for a security-first portable service platform.

**Actions**
- [ ] Track the merged commit's first release and man-page semantics.
- [ ] Check our actual kernel config/source for io_uring BPF filter support; do not infer support merely from Linux version.
- [ ] Add `IOUringFilter=` to the hardening evaluation matrix only when the kernel supports it.
- [ ] Create a test service that attempts equivalent forbidden socket, openat and SUID operations using both normal syscalls and io_uring.
- [ ] Verify that the setting composes correctly with `SystemCallFilter=`, `RestrictAddressFamilies=`, `RestrictSUIDSGID=`, user namespaces and seccomp profiles.
- [ ] Add a documented fallback for kernels lacking support; do not falsely claim full syscall equivalence.

**Recommendation:** HIGH priority for hardening, gated by kernel capability.

### 2.6 Vendor unit enablement semantics — PR #44606

**Upstream:** https://github.com/systemd/systemd/pull/44606  
**Title:** install: support enablement shipped by the vendor  
**Observed state:** Merged 2026-11-04.

Distributions may ship `.wants/`, `.requires/` and `.upholds/` symlinks in `/usr/lib/systemd/system/`. Previously `systemctl is-enabled` could report those vendor-enabled units as disabled, while `disable` could not remove them because the symlinks are in read-only vendor files. The proposal makes status more accurate and masks vendor enablement on disable.

**OVOS relevance — medium-high**

Layer 1 is intentionally immutable and vendor units are shipped in `/usr`. We use generators, presets and explicit unit activation. This change clarifies the semantics of shipping default-enabled vendor units versus administrator state in writable `/etc`.

**Actions**
- [ ] Validate the exact merged behavior in our systemd version.
- [ ] Review which OVOS units are activated using vendor dependency symlinks versus presets/generators.
- [ ] Test `systemctl is-enabled`, `disable`, `mask`, image upgrade and factory reset on read-only EROFS /usr.
- [ ] Preserve the machine-profile generator as the policy owner for audio vs chat-only profile selection.
- [ ] Avoid putting hardware/profile-specific dependencies in permanent vendor symlinks if runtime selection should remain dynamic.

**Recommendation:** MEDIUM; include in systemd v263 compatibility tests and unit-install policy.

### 2.7 C rewrite preparation for ukify — PR #44599

**Upstream:** https://github.com/systemd/systemd/pull/44599  
**Title:** shared: add the helpers that a C version of ukify needs  
**Observed state:** Open on 2026-11-04.

The PR moves shared key loading, PE signing, architecture helpers and other operations into shared C code used by several systemd tools, preparing for a C implementation of ukify in a separate PR.

**OVOS relevance — medium**

Our mkosi build uses signed UKIs and the initrd profile explicitly removes Python and ukify. Today ukify is a build-time tool; it need not be present in Layer 1 target rootfs. A native C implementation could eventually simplify host-tool dependencies and make signing/inspection tools more cohesive.

**Actions**
- [ ] Track the follow-up C ukify implementation and whether it is merged/released.
- [ ] Compare its output byte-for-byte/semantically with current ukify for OVOS ARM64 UKIs.
- [ ] Validate Secure Boot PE signatures, embedded Verity root hash, cmdline, initrd, DTBs, SBAT/sections and PCR measurements.
- [ ] Keep UKI construction as build-time operation unless there is a justified on-device use case.
- [ ] Do not add ukify/Python back into the base initrd just because upstream changes implementation language.

**Recommendation:** MEDIUM/monitor.

---

## 3. Related main-branch PRs worth tracking

| PR | Current observed state | Relevance / proposed action |
|---|---|---|
| [#44589 sysupdate Varlink CheckNew nullable](https://github.com/systemd/systemd/pull/44589) | Open | Update client must treat no update as a valid null result; separate it from errors. |
| [#44588 udev rule verifier](https://github.com/systemd/systemd/pull/44588) | Open | Consider CI validation of project udev rules if the verifier becomes usable for the Buildroot ruleset. |
| [#44584 tmpfiles zero-age cleanup](https://github.com/systemd/systemd/pull/44584) | Open | Track correctness for tmpfiles cleanup and first-boot/factory state; regression around future timestamps. |
| [#44582 tmpfiles recursive dry-run reporting](https://github.com/systemd/systemd/pull/44582) | Open | Improves predictability of cleanup dry-run; useful for validating factory reset/cleanup policies. |
| [#44579 journal read performance with many files](https://github.com/systemd/systemd/pull/44579) | Open | Reports substantial gains with 100–1000 rotated journals in a benchmark. Relevant only if OVOS journald volume/rotation reaches this scale; measure real workload. |
| [#44587 nspawn tmpfs uid/gid with private users](https://github.com/systemd/systemd/pull/44587) | Open | Not directly relevant because nspawn is not our main service isolation boundary; could matter for debug/test containers. |
| [#44586 mkosi Fedora pin update](https://github.com/systemd/systemd/pull/44586) | Open | Upstream mkosi test-image pin only; not a direct OVOS mkosi config change. |
| [#44597 networkd stale timezone request failure](https://github.com/systemd/systemd/pull/44597) | Merged | Small networkd state correctness fix. Low OVOS priority; watch for downstream inclusion. |
| [#44620 nsresourced userns restriction coverage](https://github.com/systemd/systemd/pull/44620) | Closed/not merged at inspection | Extra hardening for O_TMPFILE and RENAME_WHITEOUT in user namespace restrictions; follow only if OVOS adopts nsresourced/userns policies. |

The main-branch PR list is very active. This document prioritizes changes with architectural consequences; it is not a dump of every upstream PR.

---

## 4. Important existing systemd capabilities to re-evaluate

These are not necessarily new main-branch additions. They can answer or sharpen open OVOS questions and should be considered alongside the new PRs.

### 4.1 LUKS2 unlock options: systemd-cryptenroll, crypttab and credentials

Current systemd supports LUKS2 enrollment for:
- TPM2;
- FIDO2 `hmac-secret`;
- PKCS#11;
- passphrases;
- recovery keys.

It also supports credential-driven enrollment inputs and `--unlock-headless` for provisioning cases. However, upstream's documented `--unlock-headless` behavior is not a magic unattended unlock on a device without a TPM: it attempts TPM2 when available, otherwise tries an empty passphrase. It is primarily intended for controlled provisioning. It does **not** solve the RPi4 no-TPM device-bound secret problem by itself.

**Implication for OVOS**
- x86-64 + TPM2: continue evaluating TPM2 PCR policy bound to the signed UKI/Secure Boot state; systemd's built-in path is a strong candidate.
- RPi4/RPi5 without TPM2: cryptenroll alone does not create a hardware root of trust. A secure external/device-specific key provider, user presence, or a deliberately accepted reduced-security mode remains necessary.
- FIDO2/PKCS#11 are user-present token paths, not no-interaction unattended unlock.
- recovery keys must be provisioned and stored outside the encrypted device; don't place them in factory image or immutable factory defaults.
- Test how the initrd obtains credentials and how the credential path behaves under failed unlock, device replacement, factory reset and key rotation.

References:
- https://github.com/systemd/systemd/blob/main/man/systemd-cryptenroll.xml
- https://www.freedesktop.org/software/systemd/man/262/systemd-cryptenroll.html
- https://www.freedesktop.org/software/systemd/man/latest/crypttab.html

### 4.2 TPM2 PCR policy and UKI measurements

systemd integrates `systemd-measure`, `systemd-stub`, UKI and TPM2 enrollment. Recent main-branch work in this domain should be checked for release-specific PCR policy behavior, but the presence of TPM2 tooling does not help platforms without a TPM.

**Actions**
- [ ] Test the exact PCR values and policy produced by the signed UKI build.
- [ ] Evaluate whether PCR 7/11 and signed PCR policy are suitable across A/B UKI update and rollback.
- [ ] Test key unseal for old and new UKI slots, rollback and firmware updates.
- [ ] Track upstream pcrlock and update-aware policy changes; keep software TPM tests distinct from physical TPM acceptance.
- [ ] For Raspberry Pi use a separately justified trust anchor; do not label a software-generated secret "hardware-bound" without an independently protected key.

### 4.3 Encrypted system credentials

systemd credentials can provide authenticated/encrypted delivery of secrets to units and initrd services. This may help keep provisioning credentials out of command lines and static files. It does not automatically solve the initial trust bootstrap: an encrypted credential requires a trustworthy decryption key source.

**Actions**
- [ ] Inventory initrd and host credentials needed for storage unlock, seed acquisition, network enrollment and update signing.
- [ ] Keep secrets out of kernel command line, logs, image files and unprotected factory files.
- [ ] Use unit-scoped `LoadCredential=`/`ImportCredential=` only after specifying where the encryption/decryption key is rooted.
- [ ] Test credential lifetime, directory permissions, service sandbox access and cleanup.

### 4.4 systemd-sysext/confext selection and atomic refresh

Review new sysext/confext PRs, including atomic replacement on refresh and extension matching. These matter to add-on deployment, but they do not replace Portable Service isolation. Host sysexts are privileged host code in /usr or /opt; confexts alter host configuration. Keep the OVOS machine-profile generator authoritative for audio/chat-only activation.

**Actions**
- [ ] Track upstream atomic sysext refresh proposal.
- [ ] Test failed refresh, rollback and concurrent readers.
- [ ] Add extension image identity and signed-content tests.
- [ ] Ensure only the selected active image is visible through host discovery directories; retain versioned images in managed private paths.
- [ ] Test confext precedence and firstboot factory behavior separately from sysext.

### 4.5 systemd-firstboot, tmpfiles factory and headless provisioning

Current systemd has firstboot headless support and the factory-file model. Recent PRs discuss removing factory `vconsole.conf`/`locale.conf` handling from tmpfiles and having `systemd-firstboot.service` create those files directly. This reinforces the need to test ownership of firstboot-generated configuration rather than assuming every `/etc` default is created by tmpfiles.

**Actions**
- [ ] Track firstboot/factory PRs and document which subsystem creates each /etc file.
- [ ] Test empty /etc, factory /usr/share/factory/etc, partial firstboot, reboot and reset.
- [ ] Validate `systemd-firstboot=headless` with no interactive console.
- [ ] Preserve DBus; test Varlink and firstboot IPC with system bus active.
- [ ] Verify OVOS machine-profile generator default and configuration precedence.

### 4.6 cgroup v2, memory pressure, OOM and realtime

This audit did not identify a new main-branch feature that eliminates the project's open resource-management questions. systemd's existing cgroup v2 controls, PSI and systemd-oomd remain relevant, but:
- realtime audio latency requires measured CPU scheduling and RT throttling behavior;
- `MemoryMin=`, `MemoryLow=`, `MemoryHigh=` and `MemoryMax=` are policy choices that need measured workloads;
- PSI-driven OOM response must not sacrifice critical messagebus/audio/listener services;
- the kernel and systemd versions must be treated as a jointly tested pair.

**Actions**
- [ ] Continue the existing Linux 7.3 / PREEMPT_RT work; don't mark it solved by the current systemd PR sample.
- [ ] Benchmark PipeWire/WirePlumber, wake-word and OVOS message flow with cgroup limits/pressure enabled.
- [ ] Test systemd-oomd with synthetic memory pressure and service dependency recovery.
- [ ] Separate essential infrastructure service classes from optional GUI/skill/model workloads.
- [ ] Check io_uring filter kernel capability independently from PREEMPT_RT status.

---

## 5. Cross-reference against existing OVOS architecture and open questions

### 5.1 Boot, UKI, ESP/XBOOTLDR and firstboot

Our current design creates ESP, XBOOTLDR, OVOS-SEED, usr-A and usr-verity-A in the factory image; initial UKI lives on XBOOTLDR. First boot creates usr-B, usr-verity-B, persistent root and separate /home; /var is a Btrfs subvolume inside root.

systemd v262 release notes announce removal in v263 of the legacy `/run/boot-loader-entries/` integration. UAPI.1 boot entries remain. Our current design uses ESP/XBOOTLDR and signed UKIs, so this removal should not affect the intended design provided we do not depend on the legacy runtime directory.

**Actions**
- [ ] Audit scripts and docs for `/run/boot-loader-entries/` or assumptions of runtime-generated legacy entries.
- [ ] Keep UKI entries on UAPI-compliant ESP/XBOOTLDR and use the boot loader specification path.
- [ ] Verify current EDK2/systemd-boot enumeration and A/B boot counting.
- [ ] Verify initrd firstboot/repart behavior with the current generated UKI and exact kernel/initrd.
- [ ] Reconcile active mkosi repart sizes with accepted documentation: repository currently has ESP 100 MiB, XBOOTLDR 512 MiB and OVOS-SEED 512 MiB in `mkosi.repart/`, whereas narrative baseline refers to ESP 512 MiB. Treat the generated layout as current code and the narrative size as an architecture requirement requiring reconciliation; do not silently assume they match.

### 5.2 Host / Runtime / Portable Service / sysext layering

Our layer model is:
- Layer 1: minimal bootable systemd host, immutable /usr;
- Layer 2: shared Python/glibc/native Runtime;
- Layer 3: process-isolated Portable Service images;
- Layer 4: OVOS application/skill extension model, not synonymous with confext.

Upstream Portable Services support extension layering, but the exact GPT DDI representation of EROFS + Verity remains a required prototype gate. PR #44592 potentially improves the missing image-trust contract.

**Actions**
- [ ] Prototype Runtime + messagebus extension with EROFS + Verity + signed root-hash policy.
- [ ] Prove `portablectl attach --pin-protection=yes` when available.
- [ ] Define separate image policies for Host, Runtime base, Portable Service and host sysext/confext.
- [ ] Verify portable images are not silently accepted with weaker integrity than the policy expects.
- [ ] Benchmark actual memory/storage sharing of multiple extension layers; don't assume overlayfs is free.

### 5.3 Sysupdate and OVOS-SEED

OVOS selected systemd-sysupdate as the seed installer, but acquisition/population of the already-created OVOS-SEED partition remains open. The API shift to Varlink affects the future coordinator, but doesn't itself solve trusted artifact acquisition or the seed population problem.

**Actions**
- [ ] Keep signed release manifest + digest verification before local seed artifacts are offered to sysupdate.
- [ ] Do not assume sysupdate's remote `Verify=` covers arbitrary local regular-file or directory sources.
- [ ] Design the trusted source, writer, read-only remount, interruption/retry, invalid-seed recovery and factory-reset flow.
- [ ] Use Varlink as the forward-compatible local control interface once upstream schema stabilizes.
- [ ] Keep a higher-level OVOS transaction for component compatibility, health validation, activation and rollback.
- [ ] Confirm sysupdate does not create GPT partitions; firstboot repart remains responsible for B slot creation.

### 5.4 Persistent storage encryption

The open TODO says production LUKS2 remains blocked for RPi4 without TPM2 pending unattended device-bound unlock, provisioning and recovery. The upstream features reviewed do not remove that blocker. `systemd-cryptenroll --unlock-headless` is a provisioning helper, not a secure no-TPM unlock source. The TPM2/FIDO2/PKCS#11 paths remain hardware-token-dependent or user-present.

**Actions**
- [ ] Keep separate platform profiles for TPM2 x86, non-TPM RPi and user-present recovery/token mode.
- [ ] Research device-specific SoC/secure-world/key-store capabilities on RPi4 and RPi5 independently; don't infer a secure hardware root from the SoC alone.
- [ ] Decide whether no-TPM platforms ship without root/home encryption or support a clearly documented manual recovery/unlock mode until a real device-bound mechanism exists.
- [ ] Validate TPM2 PCR policy and UKI A/B update/rollback on x86 with physical TPM hardware.
- [ ] Ensure recovery key handling, reset, key rotation and device replacement are part of acceptance.

### 5.5 Service hardening

PR #44617 provides a concrete future improvement for the existing per-service hardening matrix. Keep normal syscall and io_uring operation denial equivalent. Track the PR's exact release and minimum kernel requirements.

**Actions**
- [ ] Add io_uring operation class and kernel capability fields to hardening matrix.
- [ ] Test critical daemons and untrusted skill Portable Services with the feature.
- [ ] Revisit syscall allowlists and address-family restrictions with actual Python/Rust/C++ OVOS workloads.
- [ ] Never weaken a service profile solely because a new filter is unavailable; preserve current seccomp/cgroup/mount/device policy.

### 5.6 Performance / journald

PR #44579 reports meaningful improvements when reading journals with many rotated files, especially at 1000 files. This is only relevant if the device's actual journald retention creates such a file count.

**Actions**
- [ ] Measure expected journal file count and journalctl query patterns on RPi4.
- [ ] Benchmark v262 versus the merged commit on realistic storage and journal datasets.
- [ ] Keep journald retention and storage budget independently controlled; do not increase retained logs because reads became faster.

---

## 6. Configuration findings from the current repository

The inspected `main` branch currently contains:
- `mkosi.conf` with signed Secure Boot UKI and Verity key/certificate settings;
- `mkosi.repart/` with factory ESP, XBOOTLDR, OVOS-SEED, usr-verity signature, Verity and usr definitions;
- `mkosi.sysupdate/` with a common-version Host cohort for Verity signature, Verity data, /usr and UKI;
- `mkosi.initrd.conf` that strips Python and ukify from the initrd;
- docs selecting systemd v262 as the development validation baseline and sysupdate as the preferred seed installer.

### Concrete discrepancies / checks

1. **ESP size discrepancy:** actual `mkosi.repart/00-esp.conf` currently sets 100 MiB; design narrative and recent accepted project decisions state 512 MiB. Resolve in the canonical architecture docs and repart file after confirming physical firmware/EDK2 requirements and sizing.
2. **XBOOTLDR size:** implementation currently 512 MiB; check against retained UKI count, boot counting, recovery and FAT32 constraints.
3. **OVOS-SEED:** factory partition exists at 512 MiB, but payload deliberately isn't bundled. Secure acquisition/population path remains open; upstream sysupdate API changes do not solve this.
4. **UKI build tooling:** initrd removes ukify/Python. That is consistent with build-time-only UKI construction; future C ukify work is not a reason to add target tooling.
5. **DBus masks:** current `mkosi.conf` explicitly adds `rd.systemd.mask=dbus.socket` and `rd.systemd.mask=dbus.service`. Reassess this against the project requirement to keep DBus enabled. Do not disable system DBus to adopt Varlink; both interfaces may coexist.
6. **Kernel compatibility:** io_uring filter proposal requires specific kernel feature support. Our kernel line is 7.3 development; confirm exact config/BPF support in built target and runtime kernel rather than rely on version number.
7. **Vendor enablement:** review preset files, generator-created wants, vendor wants symlinks, and administrator masks against merged PR #44606 semantics.
8. **Exact versions:** the README/config metadata should capture exact systemd and mkosi versions/commits used to produce every accepted artifact, not just a moving `main` or `devel` label.

---

## 7. Proposed implementation priorities

| Priority | Workstream | Why now | Gate |
|---|---|---|---|
| P0 | Pin systemd v262 baseline + main tracking commit | Reproducibility; no ambiguous moving dependency | Build manifest records Git SHA, version, patches and feature flags |
| P1 | Portable Service Verity/signature policy | Direct image trust boundary for Runtime/services | Attach/reattach and negative tests pass |
| P1 | Sysupdate Varlink client contract | Avoid deprecated D-Bus API | Stable schema and OVOS adapter prototype |
| P1 | io_uring sandbox parity | Closes a hardening bypass class | Kernel capability + denial tests |
| P1 | Image match metadata + signed manifest trust | Multi-hardware image selection | Cross-device mismatch and tamper tests |
| P2 | Vendor unit enablement semantics | Immutable /usr activation consistency | Upgrade/disable/reset tests |
| P2 | UAPI.16 provenance manifest pilot | Layered artifact supply-chain traceability | Verify-then-join-then-sign pipeline |
| P2 | ukify C implementation tracking | Build dependency simplification | Equivalent UKI artifact validation |
| P2 | Factory/firstboot ownership review | Avoid hidden /etc creation assumptions | Clean first boot, partial boot, reset tests |
| P3 | Journald performance change | Only material for high file counts | Workload benchmark demonstrates benefit |

---

## 8. Detailed acceptance and validation checklist

### 8.1 Reproducible upstream tracking
- [ ] Add a machine-readable upstream version/commit manifest for systemd, mkosi, Buildroot, kernel and relevant host tools.
- [ ] Store exact upstream PR/commit references in build/release provenance.
- [ ] Distinguish stable release features from main-only proposals.
- [ ] Re-run upstream PR status review before each systemd bump.
- [ ] Never apply a PR patch merely from a title; inspect final diff, tests and merged commit.

### 8.2 Artifact trust
- [ ] Establish separate trust roots/policies for Host, Runtime, Portable Service and optional host extensions.
- [ ] Validate Verity root hash and signature before image activation.
- [ ] Test tampered/missing/untrusted protection metadata.
- [ ] Add matching metadata only as a compatibility selector; signed metadata remains authority.
- [ ] Verify signature/key rotation, old-image rollback and trust-store recovery.

### 8.3 Update lifecycle
- [ ] Prototype Varlink client with systemd-sysupdate.
- [ ] Keep DBus active and test Varlink independently.
- [ ] Test no-update/null, update-found, unavailable network, malformed response, authorization failure and interrupted download.
- [ ] Keep component/feature orchestration and application health checks above sysupdate.
- [ ] Keep boot-health and failed-update rollback tests on actual RPi4 hardware.

### 8.4 Hardening
- [ ] Validate io_uring BPF filter capability in the target kernel.
- [ ] Test forbidden operations through syscalls and io_uring.
- [ ] Update the per-service hardening table only after reproducible tests.
- [ ] Re-run service tests with Python, Rust and native libraries used by OVOS services.
- [ ] Confirm realtime audio priority and watchdog behavior remain correct under resource limits.

### 8.5 Factory/firstboot and state
- [ ] Map every first-boot-created /etc file to systemd-firstboot, tmpfiles, sysusers, generator or OVOS provisioner.
- [ ] Test empty /etc, partially populated factory defaults and rerun/idempotency.
- [ ] Validate firstboot headless behavior and no-console fallback.
- [ ] Test machine-id creation/persistence through image clone, first boot, reboot and factory reset.
- [ ] Preserve the OVOS machine-profile generator as audio/chat-only policy owner.

---

## 9. Reconciliation with canonical documents

This TODO is a research plan and is not a silent rewrite of accepted architecture. Apply any accepted changes to canonical documents only after the prototype gates pass.

| Canonical file | Required follow-up |
|---|---|
| `ARCHITECTURE.md` | Add the systemd image trust boundary for Runtime/Portable Services, Varlink update coordinator boundary, and image match metadata vs authenticity distinction. Preserve all accepted layer and partition decisions. |
| `SECURITY.md` | Add Portable Service protection pinning, separate per-artifact trust roots, signed image matching metadata, io_uring sandbox parity and credential bootstrap. |
| `ENCRYPTION.md` | Clarify that current systemd cryptenroll features do not solve no-TPM unattended device binding; document platform matrix and recovery gates. |
| `PERFORMANCE.md` | Add io_uring policy performance measurement and journald PR only if real retention scales justify it. Keep OOM/RT workload gates. |
| `ROADMAP.md` | Add upstream tracking gates under artifact trust, update chain, service hardening and provenance. Do not mark them complete before evidence. |
| `TODO/IMAGE-UPDATE-CHAIN.md` | Switch future coordinator design from experimental sysupdated D-Bus API to Varlink; add xattr matching metadata and signed UAPI.16 manifest exploration. |
| `TODO/LAYER2-4-IMPLEMENTATION-RESEARCH.md` | Add Portable Service `--pin-protection` acceptance tests and device/OS metadata matching for image compatibility. |
| `TODO/SYSTEMD-SERVICE-HARDENING.md` | Add io_uring policy parity and kernel capability gate. |
| `TODO/OVOS-DEVICE-BOUND-STORAGE-ENCRYPTION.md` | Record cryptenroll's real current capabilities and the fact that no TPM/no user interaction is still unresolved. |
| `TODO/OVOS-SEED-ENGINEERING.md` | Add update client Varlink and UAPI.16 manifest verification as candidates; seed source and population remain independent unresolved tasks. |
| `TODO/README.md` | Link this systemd main-branch audit. |

---

## 10. External references

### Upstream main branch and releases
- systemd source: https://github.com/systemd/systemd
- Current PR list: https://github.com/systemd/systemd/pulls
- Releases: https://github.com/systemd/systemd/releases
- v263 milestone: https://github.com/systemd/systemd/milestone/40
- systemd NEWS: https://github.com/systemd/systemd/blob/main/NEWS

### Reviewed upstream pull requests
- Portable image Verity/signature pinning: https://github.com/systemd/systemd/pull/44592
- systemd-repart match xattrs: https://github.com/systemd/systemd/pull/44605
- Vendor unit enablement semantics (merged): https://github.com/systemd/systemd/pull/44606
- sysupdate Varlink nullable CheckNew: https://github.com/systemd/systemd/pull/44589
- UAPI.16 manifest join: https://github.com/systemd/systemd/pull/44612
- io_uring sandbox filter (merged): https://github.com/systemd/systemd/pull/44617
- C ukify shared helper preparation: https://github.com/systemd/systemd/pull/44599
- journal reader performance: https://github.com/systemd/systemd/pull/44579
- tmpfiles zero-age cleanup: https://github.com/systemd/systemd/pull/44584
- tmpfiles recursive dry-run reporting: https://github.com/systemd/systemd/pull/44582
- nsresourced user namespace restrictions: https://github.com/systemd/systemd/pull/44620

### Existing systemd facilities
- Portable Services: https://github.com/systemd/systemd/blob/main/docs/PORTABLE_SERVICES.md
- systemd-cryptenroll: https://github.com/systemd/systemd/blob/main/man/systemd-cryptenroll.xml
- systemd-sysupdate: https://www.freedesktop.org/software/systemd/man/latest/systemd-sysupdate.html
- systemd-repart: https://www.freedesktop.org/software/systemd/man/latest/systemd-repart.html
- systemd image policy: https://www.freedesktop.org/software/systemd/man/latest/systemd.image-policy.html
- systemd credentials: https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html

---

## 11. Review maintenance

Re-run this upstream audit at each systemd release candidate and stable update, and whenever systemd PRs touch:
- repart / dissect / image policy / Verity / manifest;
- sysupdate / Varlink / boot loader / UKI;
- portable / sysext / confext;
- cryptsetup / cryptenroll / credentials / TPM / PCR;
- core sandboxing / cgroup / OOM / io_uring;
- firstboot / tmpfiles / sysusers / factory.

**Do not adopt upstream main merely because a feature is promising.** Pin, build, test on QEMU and physical RPi4, test negative and recovery paths, then update the canonical architecture.
