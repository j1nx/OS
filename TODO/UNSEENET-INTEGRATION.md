
# Unseenet — research, evaluation and optional OVOS integration

**Document type:** External-project research and staged integration TODO  
**Status:** RESEARCH ACCEPTED — no OS integration or production dependency approved  
**Review date:** 2026-11-03  
**Target:** Raspberry Pi 4 / BCM2711 / aarch64 / Cortex-A72 first; Raspberry Pi 5 and x86-64 later where justified  
**Relevant layers:** Layer 3 optional Portable Service; Layer 4 optional OVOS skill/client integration  
**Upstream project:** [Unseenet](https://unseenet.org/) · [GitHub organisation](https://github.com/unseenet) · [Core repository](https://github.com/unseenet/unseenet)  
**Canonical documents:** [project overview](../README.md), [development status](../DEVELOPMENT.md), [architecture](../ARCHITECTURE.md), [roadmap](../ROADMAP.md), [security](../SECURITY.md), [encryption](../ENCRYPTION.md), [performance](../PERFORMANCE.md), [Layer 2–4 research](LAYER2-4-IMPLEMENTATION-RESEARCH.md), [service hardening](SYSTEMD-SERVICE-HARDENING.md), [image/update chain](IMAGE-UPDATE-CHAIN.md).

---

## 1. Purpose and scope

Evaluate whether Unseenet is useful to OpenVoiceOS (OVOS), the OVOS Foundation and the OpenVoiceOS Immutable OS project; identify safe ways to participate; and define staged technical investigation and acceptance gates.

This document is an investigation and proposal. It does **not** approve Unseenet as a required OS component, select a production deployment, or change any accepted Host, Runtime, networking, storage, image or security decision.

The immediate goals are:

1. Understand Unseenet's architecture, protocol, ecosystem, maturity and threat model.
2. Evaluate a Foundation-operated node as an independent community communication endpoint and a way to contribute to network diversity.
3. Assess an optional Layer 3 Portable Service implementation without contaminating Layer 1 or unnecessarily expanding Layer 2.
4. Assess a separately permissioned Layer 4 OVOS integration through Unseenet's local client API.
5. Establish security, resource, lifecycle, update and support gates before any production claim.

## 2. Executive assessment

Unseenet is a decentralised discussion and publishing network inspired by Usenet/BBS systems. Nodes exchange articles and groups over ONNTP, a profile of NNTP with streaming and authentication extensions, carried over Tor v3 onion services. Public articles are signed; closed groups and private posts can be end-to-end encrypted. The project also describes chat, feeds, profiles, pages/sites, gateways and client APIs.

The project has a substantial written UN-RFC specification series and a working Python implementation, but upstream explicitly labels the software **pre-alpha**, says nothing is stable yet, and states that it has not had a security review. The specifications are drafts while the project is pre-alpha. This is an experimental integration candidate, not a production security dependency.

### Initial recommendation

| Area | Recommendation | Reason |
|---|---|---|
| Foundation participation | **Investigate / pilot** | A separately operated node can contribute to network diversity and provide a supplementary public OVOS channel. |
| Layer 1 Host | **Do not integrate** | Tor, Python and an application daemon do not belong in the minimal immutable Host. |
| Layer 2 Runtime | **Do not add dependencies yet** | Keep the shared ABI/runtime generic; include dependencies only when independently justified by multiple services. |
| Layer 3 Portable Service | **Promising future candidate** | An independently sandboxed, optional node maps naturally to the service-image model. |
| Layer 4 OVOS skill / GUI | **Investigate separately** | A local API may support read-first community notifications and user-authorised publishing. |
| Critical/private communications | **Do not rely on it yet** | No independent security audit; pre-alpha protocol and implementation; documented limitations remain. |
| Formal project endorsement | **Defer** | First establish practical value, upstream engagement, security posture and maintenance expectations. |

The recommended first experiment is a node on a separate VM or homelab host, not on the RPi4 that is being used to validate OVOS audio, scheduling and resource behaviour.

## 3. What Unseenet is — and is not

### 3.1 Core model

Unseenet follows the old Usenet model: users connect to nodes; nodes exchange and replicate articles; operators choose which groups and content their nodes carry. The network does not require a central account provider or a single central message broker.

The core concepts are:

- **Client:** owns the user's identities, private keys, group secrets, subscriptions and local vault.
- **Node:** stores and serves articles, accepts posts and peers with other nodes.
- **ONNTP:** the client-to-node and node-to-node protocol profile, based on NNTP (RFC 3977), NNTP Streaming (RFC 4644) and NNTP Authentication (RFC 4643).
- **Tor onion service:** makes a node reachable within Tor without a public IP address, DNS name or router port-forwarding.
- **Groups:** public, moderated, channel-style or closed groups with different read/write and encryption rules.
- **Gateways / entrances:** optional bridges to other networks or browser access; not the core transport for OVOS.

A node joining the shared network is not automatically a private household chat server. Its operator chooses what it carries, but the node participates in the wider Unseenet network according to its configuration.

### 3.2 What it is not

Unseenet is not:

- A LAN mesh or local device-discovery protocol.
- A replacement for NetworkManager or systemd-networkd.
- A replacement for D-Bus or the local OVOS messagebus.
- A realtime transport for audio, wake-word detection or time-critical device control.
- A general-purpose VPN.
- A guarantee of anonymity against a global traffic-analysis adversary.
- A reason to expose an OVOS management interface to Tor or the public internet.

It is an optional application-layer communication and publication network. Any OVOS integration must preserve existing network ownership and local IPC boundaries.

### 3.3 Protocol and cryptographic model

The upstream specification identifies, among other things:

- Ed25519 identities and signatures.
- X25519 / libsodium-based public-key operations.
- XChaCha20-Poly1305 for encrypted group content.
- Argon2id for passphrase-based key derivation.
- SHA-256 hashing and domain separation.
- Tor v3 onion services for transport.
- An encrypted client vault; UN-RFC 0007 recommends Argon2id parameters including a 256 MiB memory cost.

Cryptographic primitives are implemented through libsodium via PyNaCl rather than a project-specific cipher implementation. This is a positive design choice, but it does not replace independent review of protocol composition, key lifecycle, implementation, storage and recovery.

Important documented limitations and questions:

- The project does not claim protection against a global traffic-analysis adversary.
- A node can observe which groups a connected client accesses, even though Tor hides the client's network address.
- A compromised client endpoint can expose plaintext and keys.
- Public group content is public; encryption is not universal.
- Existing members may retain plaintext already received before removal from a closed group.
- The current closed-group/inbox model has documented forward-secrecy limitations; the roadmap/specification must be rechecked before relying on it.
- Python secret erasure and swap handling are relevant limitations for high-assurance threat models.

Do not describe Unseenet as providing perfect anonymity, universal end-to-end encryption or protection against a compromised endpoint.

## 4. Upstream ecosystem to monitor

The GitHub organisation contains a wider ecosystem than the core repository. The following components are relevant to this evaluation:

| Repository / component | Purpose | OVOS relevance |
|---|---|---|
| [unseenet](https://github.com/unseenet/unseenet) | Core library, protocol, node, CLI, local client API and UN-RFCs | Primary technical dependency and source of truth |
| [unseenet-tui](https://github.com/unseenet/unseenet-tui) | Terminal client | Useful for initial manual evaluation |
| [unseenet-gui](https://github.com/unseenet/unseenet-gui) | Graphical client using the core/local API | Reference for API use; not a replacement for OVOS GUI |
| [unseenet-portable](https://github.com/unseenet/unseenet-portable) | Portable client distribution | Useful deployment reference, not an OS image to adopt |
| [unseenet-bootable](https://github.com/unseenet/unseenet-bootable) | Bootable distribution | Do not adopt; its OS/boot assumptions differ from OVOS |
| [unseenet-haos-addons](https://github.com/unseenet/unseenet-haos-addons) | Home Assistant node and replica add-ons | Useful ARM64 deployment reference |
| [unseenet-homeassistant](https://github.com/unseenet/unseenet-homeassistant) | Home Assistant monitoring integration | Reference for node telemetry, not an OVOS dependency |
| [unseenet-gateway](https://github.com/unseenet/unseenet-gateway) | Inter-network gateway work | Possible public-content bridge; assess exact supported directions |
| [unseenet-bots](https://github.com/unseenet/unseenet-bots) | Automated content publishers | Example of client/API automation; content and licence controls required |
| [unseenet-watchman](https://github.com/unseenet/unseenet-watchman) | Spam reports and content labels | Upstream moderation ecosystem; not a security boundary |
| [unseenet-stats](https://github.com/unseenet/unseenet-stats) | Public network statistics | Useful for measuring network diversity and activity |
| [unseenet-mcp](https://github.com/unseenet/unseenet-mcp) | MCP integration | Early-stage adjacent work; do not make it an OVOS integration prerequisite |

Repository status changes quickly. Recheck each repository's README, release tags, commit history, CI and issue tracker at implementation time. Do not infer production readiness from the number of repositories or features documented.

## 5. Maturity, maintenance and supply-chain assessment

Upstream currently labels the core and several companion projects **pre-alpha**. The core README explicitly says that nothing is stable and that Unseenet has not had a security review. The UN-RFC series is still draft during this phase.

Positive signals:

- A substantial protocol specification exists and is intended to be authoritative over implementation behaviour.
- The core has automated tests, including node-to-node replication tests.
- The implementation is divided into reusable core, node, client and companion projects.
- The project documents its threat model and several limitations instead of claiming absolute privacy.
- The Home Assistant add-ons document a non-root service/container model and ARM64 support.
- The core changelog describes ongoing work on release signing, key lists, node proof-of-work defence and operator telemetry.

Risks and open questions:

- The project is still early and upstream warns against relying on it for protection.
- The practical network may be less decentralised than the protocol design; measure the number and diversity of independently operated nodes.
- The project appears to have a concentrated maintainer/review base. Assess bus factor, release process and external contributors over time rather than assuming sustainability.
- No independent security audit has been evidenced in the reviewed upstream documentation.
- Draft protocol changes can require compatibility work.
- Release signing, update-source discovery, package metadata and key rotation need independent review before integration.
- A passing upstream CI suite is not evidence of security, long-term compatibility or suitability for an embedded realtime workload.

Before pinning any upstream dependency, record the exact repository commit/tag, release artifact digest, Python dependency resolution, transitive native dependencies, licence/SBOM and build provenance. Do not consume an unpinned moving branch in a production build.

## 6. Fit with the OVOS Immutable OS architecture

### 6.1 Layer 1 — minimal immutable Host

**Decision: no Unseenet package or Tor dependency in Layer 1.**

Layer 1 remains the minimal systemd-based Host with no Python application runtime. It owns the kernel, systemd, physical networking integration, boot chain, storage and service isolation primitives.

Unseenet is an application workload. Adding it to the Host would increase the base image, attack surface and maintenance coupling without providing a platform-wide requirement.

No Unseenet daemon, Tor daemon, client vault or Unseenet configuration belongs in the factory image or generic Host /usr.

### 6.2 Layer 2 — shared OVOS Runtime

**Decision: do not add Unseenet-specific Python or native dependencies to Layer 2 at this stage.**

The current Runtime direction is a separate Buildroot output with Python 3.14.9, glibc, a declared ABI and manifests. Unseenet declares Python >=3.11, so the Python language floor is compatible in principle. That does not prove its full dependency set or optional features are compatible with our AArch64 Runtime.

The upstream core's declared dependencies include PyNaCl, python-socks, certifi, markdown-it-py, Pillow, spake2 and a platform-conditional chiavdf dependency; the optional API extra uses aiohttp. The node also needs a Tor implementation/runtime. Each dependency must be checked against the exact Runtime package set, ABI manifests, licensing, native build requirements and security update process.

Policy:

- Keep Unseenet's application dependencies in its Layer 3 service extension unless another independently justified service requires them.
- Do not add Tor to the shared Runtime merely because one optional service uses it.
- Do not add optional GUI, language-detection, MCP or monitoring dependencies to the node image.
- Reuse a Runtime dependency only after ABI, version, licensing and lifecycle compatibility are demonstrated.
- Do not assume the fact that the upstream project supports AArch64 means every optional dependency/feature works on the RPi4.

### 6.3 Layer 3 — optional Unseenet Node Portable Service

**Proposal: investigate one independently versioned Portable Service image.**

A node is a long-running daemon with its own configuration and persistent data. That is a natural candidate for the Layer 3 service model, provided the actual pinned systemd Portable Service/image lifecycle supports the required writable state, network namespace and update contract.

Proposed logical service:

- Service identity: dedicated unprivileged unseenet user/group.
- Executable: pinned unseenet-node entry point and required Python environment.
- Tor: a private, service-owned Tor process/instance, not a shared Host Tor daemon by default.
- Persistent state: initially /var/lib/unseenet/ under the existing persistent root; /var is a Btrfs subvolume within root, not a separate partition.
- Configuration: controlled service configuration under /etc or a service-specific configuration path, with secrets provisioned separately.
- Logs: journald with bounded retention and no secret/passphrase logging.
- Network: narrowly defined service network policy; no access to the OVOS messagebus or privileged management plane unless a separately designed bridge requires it.
- Updates: independent signed/versioned service artifact, using the project-wide artifact trust and sysupdate policy once that pipeline is validated.
- Lifecycle: opt-in install/enable/start; disabled by default in the factory image.

Do not assume that a systemd service unit alone makes the service a Portable Service. Prove the actual image format, activation, namespace, writable-state, update and rollback behaviour against the pinned systemd build and the accepted Layer 3 design.

### 6.4 Layer 4 — optional OVOS client / skill / GUI bridge

**Proposal: investigate a separate, least-privilege integration using Unseenet's local client API.**

The core documents a local API for graphical and other clients. This may permit an OVOS application to access selected public groups, feeds, posts and notifications without reimplementing cryptography or speaking ONNTP directly.

Potential features:

- Read selected public OVOS announcement/community groups.
- Read new posts and expose them as optional OVOS notifications.
- Provide a user-facing GUI view of selected groups and threads.
- Draft a post for user approval.
- Publish a post only after an explicit user action/authorisation.
- Offer an opt-in community integration independent of Discord/Matrix availability.

Initial scope must be **read-only**. Sending, replying, identity creation, group administration and key management require separate permission scopes and explicit user approval.

The bridge must not expose the local API token to skills or untrusted plugins. Prefer a narrow broker API that exposes only approved operations and sanitised content. Do not bind the Unseenet local API to a LAN or public interface. Keep it on loopback or a protected Unix-local channel as supported by the upstream implementation.

The OVOS messagebus remains local IPC; it is not to be tunneled through ONNTP/Tor.

### 6.5 Networking ownership and boundaries

The accepted network ownership remains unchanged:

- NetworkManager owns physical interfaces and Wi-Fi.
- systemd-networkd owns only explicitly assigned OVOS-created internal virtual interfaces/bridges.
- Neither manager configures the same link.
- Unseenet/Tor is an application workload using the network path granted to its service.

Do not allocate Unseenet a new physical interface, subnet or bridge unless a later threat-modelled design demonstrates a need. Do not confuse the Tor onion-service address with an OVOS internal network address.

Required network policy:

- The node needs outbound connectivity to bootstrap and maintain Tor.
- The node should not listen on a non-loopback LAN interface for its normal ONNTP service.
- The onion service is exposed through Tor's service mapping, not by opening a public TCP port on the device.
- The local monitoring/client API must remain local and authenticated.
- No inbound administrative interface is permitted by default.
- DNS and SOCKS behaviour must follow Tor's remote hostname-resolution requirements; .onion names must not be sent to ordinary DNS.
- Any optional gateway or entrance is a separate service and threat model, not part of the node's default network permissions.

Network namespace design, Tor control socket access and the exact systemd network controls require testing against the pinned systemd version. Do not write an allowlist before observing and documenting the actual required flows.

### 6.6 Persistent state, encryption and recovery

The initial state-directory candidate is /var/lib/unseenet/. This is persistent state under the root Btrfs filesystem; /var is a Btrfs subvolume inside persistent root.

The accepted ENCRYPTION.md policy targets device-specific LUKS2 for persistent root (including /etc and /var) and separate /home, but production unattended unlock/recovery is still blocked. Therefore:

- Do not claim Unseenet state is currently encrypted at rest by the OS.
- Do not store real node passphrases in the generic factory image, /usr/share/factory, source control, build logs or release manifests.
- Define a device-specific provisioning and secret-delivery mechanism before unattended node startup.
- Assess whether upstream's encrypted key store and OS-level LUKS provide complementary protection or duplicate/conflict with the intended threat model.
- Ensure backup and recovery cover node identity/private keys, configuration and data consistently.
- Document what happens if a node passphrase is lost; upstream add-on documentation says the node identity cannot be recovered from a new passphrase.
- Ensure backups do not silently create additional active copies of node identity material that violate upstream key/replica assumptions.
- Validate shutdown, crash, power-loss and filesystem-full behaviour.

Do not make an unattended node start by embedding a shared passphrase in a generic image.

## 7. Raspberry Pi 4 performance and resource constraints

The RPi4 is the primary target, but Unseenet must remain optional. Its resource use is not yet measured in our environment.

Potential cost centres:

- Tor bootstrapping, circuit maintenance and traffic.
- Python node process and database/storage activity.
- Peer replication and article retention.
- Proof-of-work postage and key-ripening operations.
- Argon2id vault unlock, which can use substantial temporary memory.
- Optional image/file handling and monitoring.

Do not assume an upstream estimate or a successful Home Assistant ARM64 build proves acceptable latency on the OVOS RPi4 workload.

Required policy:

- Never assign Unseenet realtime scheduling or audio-critical CPU priority.
- Apply a dedicated cgroup resource budget after baseline measurements.
- Set memory high/max and CPUWeight/CPUQuota deliberately; do not choose final numbers without workload tests.
- Bound file descriptors, connections, database growth, retention and log volume.
- Keep optional picture/file replication disabled until storage and bandwidth impact is understood.
- Key-ripening and other CPU-heavy work must be low priority and must not run during critical audio tests unless that is the explicit test.
- Keep the service disabled by default on constrained devices.
- Evaluate RPi5 and x86-64 separately; do not generalise RPi4 measurements.

Performance acceptance must compare the same OVOS audio workload with the Unseenet service disabled, idle, bootstrapping, replicating and under a deliberately stressful but bounded workload. Record CPU, RSS, memory pressure, I/O, network traffic, startup time, service recovery and audio/wake-word latency distributions.

## 8. Security and trust requirements

The current upstream pre-alpha/security-review status is a hard gate. A prototype may be run in an isolated test environment, but it must not be presented as a production-secure communications service.

Before any supported production integration:

1. Review the current threat model and all relevant UN-RFCs against the exact release/commit.
2. Obtain or commission an independent security review of the protocol and implementation; track findings and remediation.
3. Review cryptographic key generation, storage, rotation, revocation, group membership changes and recovery.
4. Review Tor process ownership, control socket permissions, onion key storage and service exposure.
5. Review the node's parser and network-facing input handling, database and resource-exhaustion controls.
6. Review release signing, trust-anchor bootstrap, key rotation, update-source discovery, downgrade prevention and artifact verification.
7. Generate and retain SBOM, resolved Python dependency inventory, source revision, build provenance and artifact digest.
8. Ensure the Portable Service is non-root, capability-minimal and isolated from Host administration and OVOS privileged brokers.
9. Test failure-closed behaviour for invalid configuration, malformed network input, Tor failure, storage exhaustion, corrupted state and failed update.
10. Document privacy limitations and ensure user-facing OVOS features do not overstate anonymity or confidentiality.

A signed message proves origin/integrity under the signing key; it does not prove that the content is safe, true or appropriate to speak aloud. Any TTS/voice integration must treat remote posts as untrusted input, apply content/user controls and never interpret posts as system instructions or privileged commands.

## 9. Phased work plan

### Phase 1 — Practical evaluation on an external test host

**Goal:** establish that Unseenet provides enough real community/network value to justify further work.

- [ ] Install the current upstream client in a disposable test environment.
- [ ] Record exact release/tag/commit and dependency versions.
- [ ] Create a test identity and encrypted vault; document recovery behaviour.
- [ ] Read and participate in selected public groups.
- [ ] Test public posts, threads, feeds, private messages and closed groups with non-sensitive test content.
- [ ] Inspect how identities, group membership, revocation and key rotation behave.
- [ ] Deploy a node on a separate VM/homelab host, not on the active RPi4 audio test device.
- [ ] Confirm Tor bootstrap, onion address, peer discovery, node-to-node replication and restart recovery.
- [ ] Measure actual disk growth, CPU, RSS, network use, startup and idle behaviour.
- [ ] Determine how many independently operated nodes exist and how the network behaves if project-operated nodes disappear.
- [ ] Record practical benefits and limitations for the OVOS community.

**Exit gate:** written evaluation with reproducible setup, measurements, exact version references and a clear decision to stop, continue or run a Foundation pilot.

### Phase 2 — Foundation pilot and upstream engagement

**Goal:** contribute to network diversity and assess community usefulness without making the OS dependent on Unseenet.

- [ ] Contact the upstream maintainer and explain the OVOS/Immutable OS goals.
- [ ] Ask about project governance, roadmap, release stability, security-review plans and contribution process.
- [ ] Ask how independent node operators can improve network diversity and whether there are operator guidelines.
- [ ] Decide whether the OVOS Foundation should operate a separate node on existing infrastructure.
- [ ] Define public-only OVOS announcement/community groups and a content moderation/retention policy.
- [ ] Ensure the Foundation node is not presented as an official secure/private support channel.
- [ ] Document who owns the node, keys, backups, updates, abuse reports and incident response.
- [ ] Keep the Foundation pilot independent of the OVOS Immutable OS build and release pipeline.

**Exit gate:** explicit Foundation ownership/support decision, operational runbook and a functioning independently hosted pilot, or a documented decision not to proceed.

### Phase 3 — Layer 3 Portable Service feasibility prototype

**Goal:** prove that an optional Unseenet node can fit the actual Runtime and Portable Service architecture.

- [ ] Re-check upstream packaging and dependencies at a pinned release/commit.
- [ ] Build or package the required Python/native dependencies for AArch64 against the current Layer 2 Runtime ABI.
- [ ] Verify PyNaCl/libsodium, Pillow, chiavdf (where enabled), aiohttp (if required) and Tor availability/build provenance.
- [ ] Decide whether Tor is bundled in the service image or supplied by a separately isolated optional service; do not assume a Host-wide Tor daemon.
- [ ] Produce a minimal service artifact with no GUI, TUI, MCP, language detection or unrelated optional extras.
- [ ] Validate the service against the selected raw EROFS + Verity artifact and Portable Service activation design.
- [ ] Create a dedicated unprivileged service identity and persistent state directory.
- [ ] Define the exact configuration and secret-provisioning interface.
- [ ] Apply least-privilege systemd sandboxing and a documented network policy.
- [ ] Verify that no OVOS messagebus, D-Bus administrative or PHAL broker access is available.
- [ ] Test start/stop/restart, Tor outage/recovery, peer outage/recovery, disk-full and power-loss behaviour.
- [ ] Test signed update, failed update, rollback and persistent-state compatibility.
- [ ] Measure resource impact on RPi4 with representative OVOS audio workloads.

**Exit gate:** a reproducible AArch64 artifact and target test report that passes ABI, image trust, isolation, network, storage, resource, update and recovery acceptance. A successful build alone is not sufficient.

### Phase 4 — Optional Layer 4 OVOS integration

**Goal:** expose selected Unseenet content to OVOS safely without turning the voice assistant into an untrusted remote command executor.

- [ ] Review the current Local Client API specification (UN-RFC 0046) and implementation.
- [ ] Identify the smallest read-only API surface needed for public OVOS announcements.
- [ ] Keep API binding on loopback or a protected local channel; never expose it to LAN/Tor by default.
- [ ] Design a narrow broker/bridge with its own service identity and token handling.
- [ ] Keep the API token and private keys out of skill/plugin processes.
- [ ] Implement a read-only proof of concept for selected groups and new-post notifications.
- [ ] Treat all remote text, links, metadata and attachments as untrusted input.
- [ ] Add explicit user controls for subscriptions, TTS, mute/block and content visibility.
- [ ] Do not automatically speak arbitrary posts or execute instructions found in posts.
- [ ] Add message composition only as a separate feature requiring user review and explicit confirmation before publishing.
- [ ] Evaluate a GUI view separately; do not couple it to the Unseenet node lifecycle.
- [ ] Test disconnects, stale tokens, malformed API responses, large content, Unicode, attachments and malicious prompt-like content.

**Exit gate:** user-approved read-only integration with clear permission boundaries, tests and privacy documentation. Write/publish functionality requires its own security and UX approval.

### Phase 5 — Production support and long-term maintenance review

**Goal:** decide whether OVOS should officially support or recommend the integration.

- [ ] Confirm upstream has a stable release policy and a reviewed compatibility contract.
- [ ] Review independent audit results and remediation status.
- [ ] Review dependency CVE handling and response times.
- [ ] Validate release signing, key rotation, anti-downgrade and rollback.
- [ ] Establish a maintained AArch64 build and test pipeline.
- [ ] Establish a support owner and upstream escalation path.
- [ ] Document resource tiers and which hardware profiles may enable the service.
- [ ] Define data backup, key recovery, uninstall and factory-reset behaviour.
- [ ] Decide whether to mark the service experimental, community-supported or officially supported.
- [ ] Update canonical architecture/roadmap/security/performance documentation only after the relevant decisions are accepted.

**Exit gate:** explicit project-owner decision supported by security, performance, lifecycle and maintenance evidence. Otherwise keep the integration experimental or discontinue it.

## 10. Acceptance criteria

### 10.1 Architecture

- [ ] No Unseenet/Tor dependency is introduced into Layer 1.
- [ ] No Unseenet-specific dependency is added to Layer 2 without an explicit shared-runtime justification.
- [ ] The node is optional and independently installable/removable as a Layer 3 service.
- [ ] The service does not own physical interfaces or OVOS internal virtual links.
- [ ] OVOS messagebus remains local IPC and is not transported over ONNTP/Tor.
- [ ] Layer 4 integration is separate from the node and uses a narrow local API boundary.

### 10.2 Build and artifact integrity

- [ ] All upstream inputs are pinned to immutable commit/release references.
- [ ] AArch64 dependency resolution and native builds are reproducible.
- [ ] Python SOABI and native library requirements match the Layer 2 ABI manifest.
- [ ] SBOM, package inventory, provenance and artifact digest are retained.
- [ ] The service image is signed/verified under the project artifact trust policy.
- [ ] Optional extras not required by the node are excluded.

### 10.3 Isolation and networking

- [ ] Runs as a dedicated unprivileged user.
- [ ] No unnecessary Linux capabilities or privileged device access.
- [ ] No access to Host administration, PHAL broker or OVOS messagebus.
- [ ] Tor/onion service and local API listeners are explicitly bounded.
- [ ] No LAN/public management listener is exposed.
- [ ] Network failure and Tor failure do not degrade unrelated OVOS services.

### 10.4 Storage and lifecycle

- [ ] Persistent state is confined to the documented service state path.
- [ ] Secrets are provisioned per device and never embedded in generic images.
- [ ] Backup/restore and lost-passphrase consequences are documented.
- [ ] State migration and compatibility across service updates are tested.
- [ ] Failed update and rollback preserve a recoverable service state.
- [ ] Uninstall and factory reset have explicit data-retention behaviour.

### 10.5 Performance and reliability

- [ ] CPU, memory, I/O, disk growth and network use are measured on target hardware.
- [ ] Audio/wake-word latency is measured with the service disabled, idle and under load.
- [ ] Resource limits prevent the node from starving critical OVOS services.
- [ ] Reboot, Tor bootstrap, peer recovery and extended operation are tested.
- [ ] The service is disabled by default on constrained hardware unless explicitly enabled.

### 10.6 User-facing integration and privacy

- [ ] Initial OVOS bridge is read-only.
- [ ] API credentials and private keys are not exposed to skills/plugins.
- [ ] Publishing requires explicit user confirmation.
- [ ] Remote posts are treated as untrusted data, never privileged instructions.
- [ ] TTS/content controls and subscription controls are user-configurable.
- [ ] UI and documentation accurately explain Tor, metadata and anonymity limitations.

## 11. Open questions requiring upstream clarification

- [ ] What is the current intended stable-release timeline and compatibility policy for the UN-RFCs?
- [ ] What independent security review is planned, funded or already underway?
- [ ] What is the current number and geographic/operator diversity of active independent nodes?
- [ ] What is the expected node resource profile under realistic peer, retention and attachment settings?
- [ ] What are the exact AArch64 support and test guarantees for each optional dependency, especially chiavdf?
- [ ] What is the supported method for unattended node startup without storing a reusable plaintext passphrase in the generic image?
- [ ] What is the recommended backup/restore process for node identity and encrypted state?
- [ ] What API authentication, permission scopes and event mechanisms are stable in the Local Client API?
- [ ] What are the current forward-secrecy plans for closed groups and private messages?
- [ ] What is the governance and release-signing trust-anchor lifecycle?
- [ ] Which gateway directions and features are implemented versus only specified?
- [ ] Would upstream welcome an OVOS Foundation-operated node, AArch64/systemd packaging work or security/build contributions?

## 12. Explicit non-goals

Unless a separate architecture decision is made, this work does not aim to:

- Replace Discord, Matrix or other existing OVOS community channels wholesale.
- Make Unseenet mandatory for OVOS installation, boot, updates or support.
- Add Tor to the minimal Host or expose a general-purpose Tor proxy to all services.
- Use Unseenet for audio streaming, wake-word transport, device control or internal service IPC.
- Replace mDNS, local discovery, NetworkManager or systemd-networkd.
- Run a public Unseenet web entrance or gateway on every OVOS device.
- Reimplement Unseenet's protocol or cryptography in Rust.
- Treat a node as a private household server by default.
- Claim that Unseenet provides perfect anonymity or production-grade security before independent review.

## 13. Decision log

| ID | Decision / direction | State |
|---|---|---|
| UNS-01 | Keep Unseenet out of Layer 1 | Proposed architecture constraint; no integration approved |
| UNS-02 | Do not add Unseenet-only dependencies to Layer 2 yet | Proposed architecture constraint |
| UNS-03 | Evaluate an optional Layer 3 node Portable Service | Candidate; requires Phase 1/2 evidence and Phase 3 prototype |
| UNS-04 | Evaluate a separate read-only Layer 4 OVOS bridge | Candidate; requires Local API/security review |
| UNS-05 | First practical node test runs outside the active RPi4 audio test device | Recommended initial experiment |
| UNS-06 | No critical/private communication reliance before independent security review and stable upstream release | Security gate |
| UNS-07 | Foundation pilot and OS integration are independent decisions | Recommended project governance boundary |

Changes to these directions must be recorded explicitly. This document must not be used to imply that any proposed integration is already accepted or implemented.

## 14. External references

### Unseenet core and protocol

- https://unseenet.org/
- https://unseenet.org/guide/
- https://unseenet.org/guide/threats/
- https://unseenet.org/spec/
- https://github.com/unseenet
- https://github.com/unseenet/unseenet
- https://github.com/unseenet/unseenet/blob/main/README.md
- https://github.com/unseenet/unseenet/blob/main/CHANGELOG.md
- https://github.com/unseenet/unseenet/blob/main/docs/development.md
- https://github.com/unseenet/unseenet/blob/main/pyproject.toml
- https://github.com/unseenet/unseenet/tree/main/rfc
- https://github.com/unseenet/unseenet/blob/main/rfc/un-rfc-0003.md
- https://github.com/unseenet/unseenet/blob/main/rfc/un-rfc-0005.md
- https://github.com/unseenet/unseenet/blob/main/rfc/un-rfc-0007.md
- https://github.com/unseenet/unseenet/blob/main/rfc/un-rfc-0046.md

### Companion projects

- https://github.com/unseenet/unseenet-gui
- https://github.com/unseenet/unseenet-portable
- https://github.com/unseenet/unseenet-bootable
- https://github.com/unseenet/unseenet-haos-addons
- https://github.com/unseenet/unseenet-homeassistant
- https://github.com/unseenet/unseenet-gateway
- https://github.com/unseenet/unseenet-bots
- https://github.com/unseenet/unseenet-watchman
- https://github.com/unseenet/unseenet-stats
- https://github.com/unseenet/unseenet-mcp

### OVOS Immutable OS references

- ../README.md
- ../DEVELOPMENT.md
- ../ARCHITECTURE.md
- ../ROADMAP.md
- ../SECURITY.md
- ../ENCRYPTION.md
- ../PERFORMANCE.md
- LAYER2-4-IMPLEMENTATION-RESEARCH.md
- SYSTEMD-SERVICE-HARDENING.md
- IMAGE-UPDATE-CHAIN.md

---

**Maintenance note:** Re-check upstream maturity, repository status, release/tag, UN-RFC status, dependency metadata and security-review claims before starting each implementation phase. This document is a staged investigation plan, not a promise that upstream interfaces remain stable.
