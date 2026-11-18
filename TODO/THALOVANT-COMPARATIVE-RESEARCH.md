# Thalovant — Comparative Architecture and Implementation Research for OpenVoiceOS Immutable OS

**Document type:** Comparative research report and proposed engineering follow-up  
**Research date:** 18 November 2026  
**Research subject:** Thalovant product, documentation and public `thalovant` GitHub organisation  
**Target repository:** [`j1nx/OS`](https://github.com/j1nx/OS)  
**Scope:** Second external project in the comparative research series, following [Emkay research](https://github.com/j1nx/OS/issues/10).  
**Status:** APPROVED FOR PUBLICATION — the recommendations are research proposals and do not themselves approve architecture changes.  

> **Decision boundary:** The OpenVoiceOS Immutable OS architecture and the decisions already recorded in this repository remain authoritative. This report identifies transferable design and engineering practices from Thalovant. It does not propose replacing our Buildroot/systemd architecture with Thalovant's hosted product, adopting its proprietary service plane, or copying its implementation wholesale.

---

## 1. Executive summary

Thalovant is best understood as a hosted assistant platform and control plane with a broad ecosystem of local clients, SDKs, integrations, skills and HiveMind/OVOS components. Its product architecture separates a **Hub** (where assistant skills run), **Clients** (devices and applications that capture input and present output), **Skill Sets** (collections of abilities assigned to hubs), a shared **Runtime** behind each skill set, and **Access Rules** (the permissions granted to client identities).

A central distinction matters for our research: Thalovant's normal product deployment is **not a locally hosted assistant on the user's embedded device**. A phone, speaker or Linux computer runs a local client; the hub and its skills remain hosted by Thalovant. Its documentation explicitly states that the standard install does not provide a complete, supported self-hosted Thalovant service deployment. Local wake-word and, under some configurations, local speech recognition therefore do not make the complete assistant offline. This hosted control-plane model should not be mistaken for an installation recipe for OpenVoiceOS Immutable OS.

The most valuable engineering material is found in Thalovant's public OVOS/HiveMind repositories rather than in the hosted product UI:

1. **Thalovant SkillKit is a substantial shared engineering and quality layer for OVOS skills.** It standardises message/session test fixtures, locale and intent-resource checks, packaging checks, SSML and speech handling, per-device context helpers, bounded service calls and network-safety helpers. It is particularly relevant to Layer 4 skill artefacts and to the reproducibility of the Layer 2/3 Python environment.
2. **SkillKit separates different levels of evidence.** Its archive checker verifies wheel and source-distribution contents without extracting or importing them. Its documentation explicitly says that this cannot prove that the installed wheel works. Its OVOS test helpers exercise real upstream bus/scheduler components under isolated XDG state. That separation is directly useful to our artifact-validation pipeline.
3. **HiveMind Core has a useful explicit admission-policy design.** A mandatory message-type ACL runs first, an empty allow-list denies all, policy errors fail closed, and failure to construct the policy chain installs a deny-all policy. Denials have stable machine-readable codes. This is a stronger reference for the security work tracked in Issue #9 and `SECURITY.md` than a generic “authenticated connection” claim.
4. **The Thalovant OVOS specification repository demonstrates formal interface-contract governance.** It defines normative message, session, intent and orchestrator contracts, gives them compatibility classes, records implementation divergences and known gaps, and distinguishes normative requirements from non-normative rationale. All reviewed specifications are still marked Draft; they are not an adopted OVOS standard and must not silently override our architecture.
5. **The hosted control plane has useful lifecycle and observability patterns.** Thalovant distinguishes skill, runtime and hub updates by ownership; exposes operation phases (`requested`, `committed`, `applied`, `ready`, plus terminal failures); uses idempotency keys; and implements an ordered, resumable status stream with snapshot recovery. These concepts can inform our future update coordinator and local health reporting, but they are not substitutes for systemd-sysupdate, A/B rollback or our boot-health acceptance gate.
6. **Its client identity and permission model offers a provisioning reference.** Short-lived one-time setup links, protected client identity files, scoped tokens, narrow per-client access rules and outbound Home Assistant connectivity offer useful patterns for Issue #7 and Issue #9. They need to be translated into our own device-identity, provisioning, secret-storage and service-isolation model.
7. **The embedded and multi-language SDK projects show the value of a stable remote-client boundary.** Thalovant provides SDKs for several languages and an embedded C client library that deliberately leaves the transport and TLS implementation to the integrator. This is relevant to future OVOS satellites and constrained clients, but it is not an embedded Linux OS runtime or a substitute for our OVOS services.

**Main conclusion:** Thalovant's highest-value contribution to our work is a mature set of patterns around skill quality, artifact checks, client identity and permissions, HiveMind admission policy, versioned contracts, readiness and status reporting. These strengthen our existing Layer 2–4, service-hardening and HiveMind research. They do not change the accepted Host / Runtime / Portable Service / Layer 4 architecture.

### Summary of recommendations

| Priority | Subject | Recommendation for `j1nx/OS` |
|---|---|---|
| High | Layer 4 artifact quality | Investigate a shared OVOS skill validation harness inspired by SkillKit: resource/locale checks, wheel/sdist integrity, installed-package discovery, real OVOS loading, intent smoke test and runtime-ABI compatibility. Keep static package checks separate from runtime tests and artifact trust. |
| High | HiveMind policy admission | Extend Issue #9's implementation plan with mandatory deny-by-default message admission, policy-chain failure behaviour, stable denial codes and negative tests for every ingress path, including binary payloads. |
| High | Artifact trust vs compatibility | Keep cryptographic authenticity, package integrity, ABI compatibility, behavioral compatibility and service isolation as separate evidence dimensions in the Layer 4 manifest and acceptance pipeline. |
| High | Provisioning and credentials | Use one-time, expiring pairing material and per-device identities as a UX/security reference for the first-boot wizard and HiveMind client enrollment. Store long-lived credentials in protected persistent storage, not image artefacts or ordinary configuration overlays. |
| Medium | Update ownership and readiness | Use Thalovant's skill/runtime/hub ownership model and operation state vocabulary as input to the deferred Runtime/service update coordinator. Keep `systemd-sysupdate`, image verification, A/B transaction and boot-health policy authoritative. |
| Medium | Local health/event reporting | Consider a local snapshot-plus-event status API with monotonically ordered events, resume cursor, duplicate handling and explicit snapshot recovery. Do not make event-stream availability a replacement for authoritative state inspection. |
| Medium | Capability and access policy | Translate narrow per-client actions and explicit deny precedence into OVOS capability contracts and per-service permissions; do not copy a SaaS tenant ACL directly as an OS sandbox. |
| Medium | Speech and external-data safety | Review SkillKit's untrusted speech marking, SSML separation, bounded responses, URL/SSRF filtering and session-specific testing as input to OVOS plugin and LLM threat models. |
| Low / informational | SDK breadth and MQTT | Retain as a future satellite/client interoperability reference. Do not add MQTT or multiple SDK languages to the initial OS implementation without a concrete deployment requirement. |
| Low / informational | Thalovant hosted platform | Study its operations and product patterns, but do not adopt its hosted hub/runtime as a dependency or describe it as self-hostable. |

---

## 2. Research approach, scope and limitations

### 2.1 Sources reviewed

The investigation covered the Thalovant website, public documentation, the public GitHub organisation and the relevant files within selected repositories. The most important source groups were:

| Source | Role reviewed |
|---|---|
| [Thalovant website](https://thalovant.com/) and [About](https://thalovant.com/about/) | Product positioning, Hub/Client model, public and private service surfaces |
| [Documentation home](https://docs.thalovant.com/) | Product terminology and developer documentation map |
| [Hosted Hubs and Local Devices](https://docs.thalovant.com/start/hosted-and-local/) | Local vs hosted execution, connectivity and self-hosting boundary |
| [Trust and privacy documentation](https://docs.thalovant.com/trust/) and [Privacy Notice](https://thalovant.com/privacy/) | Voice path, data handling and documented trust posture |
| [Access Rules](https://docs.thalovant.com/concepts/access-rules/), [Runtime](https://docs.thalovant.com/concepts/runtime/) and [Skills](https://docs.thalovant.com/concepts/skill-sets/) | Client permissions, runtime/skill ownership and update boundaries |
| [Operations](https://docs.thalovant.com/developers/operations/), [Status Stream](https://docs.thalovant.com/developers/status-stream/) and [GitOps](https://docs.thalovant.com/developers/gitops/) | Operation lifecycle, state reconciliation and event delivery |
| [MCP Server](https://docs.thalovant.com/developers/mcp/) and [MQTT](https://docs.thalovant.com/developers/mqtt/) | Agent integration, API scopes, protocol and topic boundaries |
| [`thalovant/thalovant-skillkit`](https://github.com/thalovant/thalovant-skillkit) | Shared OVOS skill tooling, tests, packaging, speech safety and service helpers |
| [`thalovant/HiveMind-core`](https://github.com/thalovant/HiveMind-core) | HiveMind protocol, client admission, policy chain, transport and topology |
| [`thalovant/architecture`](https://github.com/thalovant/architecture) | Implementation-independent OVOS interface specifications and compatibility policy |
| [`thalovant/thalovant-python-sdk`](https://github.com/thalovant/thalovant-python-sdk), [`thalovant-rust-sdk`](https://github.com/thalovant/thalovant-rust-sdk) and [other SDKs](https://github.com/orgs/thalovant/repositories) | Remote client identity, connection, credential and API abstractions |
| [`thalovant/thalovant-embedded-c`](https://github.com/thalovant/thalovant-embedded-c) | Constrained embedded client library and release supply-chain practices |
| [`thalovant/thalovant-mcp`](https://github.com/thalovant/thalovant-mcp) | Agent tool surface, local/remote transports, credentials and destructive-action gating |
| [`thalovant/ha-thalovant`](https://github.com/thalovant/ha-thalovant) | Home Assistant bridge, outbound connection model, entity exposure and permissions |
| [`thalovant/ovos-core`](https://github.com/thalovant/ovos-core), [`ovos-persona`](https://github.com/thalovant/ovos-persona), [`ovos-bus-client`](https://github.com/thalovant/ovos-bus-client) and related OVOS repositories | Upstream-related OVOS forks and integration context, distinguished from the hosted product |

The public organisation search surfaced approximately 48 repositories, including language SDKs, HiveMind transports/bridges, OVOS forks, skills, language/audio utilities and integration projects. This report does not claim an exhaustive code audit of all repositories. It concentrates on those whose implementation contracts intersect the immutable OS layers, security model, skill distribution or satellite integration.

### 2.2 Repository and branch discipline

The inspected repositories use different default branches. For example, `thalovant-skillkit`, `thalovant-python-sdk`, `thalovant-rust-sdk`, `thalovant-embedded-c`, `thalovant-mcp` and `ha-thalovant` use `main`, while `HiveMind-core`, `architecture` and several OVOS-related repositories use `dev`. The report therefore records project behavior as a public-source snapshot on 18 November 2026, not as a claim that every `dev` branch is a released or supported build.

Where a repository's README or audit records describe a feature as work in progress, not released, or awaiting deployment verification, that limitation is retained below. Before turning any finding into an implementation task, re-check the specific repository branch, commit, release/tag and licence then in force.

### 2.3 Limitations

- Source code and documentation were inspected through public GitHub and public websites. No Thalovant service account, private hub, private runtime or production infrastructure was accessed.
- No local build or hardware run of Thalovant's services, SDKs, HiveMind Core or embedded library was performed as part of this research. The report distinguishes code/documentation evidence from a verified build or target-device result.
- Product privacy, security and hosting statements are vendor-published claims. They have not been independently audited. For example, Thalovant's current Trust page explicitly says it does not hold SOC 2, ISO/IEC 27001, HIPAA, PCI DSS (as merchant) or FedRAMP certification/attestation.
- Thalovant's website, docs and release notes are moving sources. Version numbers, plan gates, feature availability and service behavior may change after the research date.
- The public organisation contains both product-related repositories and forks or extensions of OVOS/HiveMind projects. A public fork is not proof that a change has been merged upstream or adopted by the OVOS project.
- The `architecture` repository describes a formalization of OVOS contracts but marks the specifications as Draft. Its requirements are not presented here as adopted standards.
- This report is a comparative engineering study, not a security audit, compliance assessment, licence opinion or performance benchmark of Thalovant.

---

## 3. What Thalovant is — product architecture and execution model

### 3.1 Hub, Client, Skill Set, Runtime and Access Rules

Thalovant's product model separates five concepts that are easy to conflate:

| Concept | Thalovant meaning | Relevant OS analogy / distinction |
|---|---|---|
| Hub | The assistant endpoint that receives a client request and returns an answer. It hosts or selects the assistant execution context. | Somewhat comparable to an OVOS assistant node, but Thalovant Hub is a hosted product resource, not a Linux service unit. |
| Client | A phone, speaker, desktop app, web experience, script, agent or embedded device that connects to a Hub. | Comparable to a satellite, GUI or external integration. It is not necessarily an OVOS service running on the same OS. |
| Skill Set | A collection of skills shared by one or more Hubs; it owns shared Runtime configuration. | Conceptually related to a deployable collection of Layer 4 capabilities, but the hosted implementation uses Python packages in a managed Runtime. |
| Runtime | The shared working environment behind a Skill Set: language, location, speech defaults, blocked skills, installed skill packages and their health. | Similar in name to our Layer 2 Runtime, but not equivalent to our immutable Buildroot Runtime DDI. It is a hosted container/runtime concept. |
| Access Rules | Per-client allow/deny permissions on a Hub, including action breadth and purpose. | A useful policy pattern for client-facing OVOS/HiveMind interfaces; not a substitute for systemd service sandboxing or Linux device permissions. |

A Hub can serve multiple clients; multiple Hubs can share a Skill Set and its Runtime. This helps Thalovant manage fleets of clients while keeping a common assistant configuration. A separate Skill Set is used when a subset of Hubs needs different skills or behavior.

**Important distinction for our architecture:** Thalovant's use of the word *Runtime* must not be confused with our Layer 2 Runtime. Ours is a separately built, ABI-defined, locally mounted immutable filesystem image for portable OVOS services. Thalovant's is the managed execution environment behind a hosted skill set.

### 3.2 What runs locally and what remains hosted?

The official hosted/local documentation is unambiguous:

- A local phone or speaker can perform microphone capture, wake-word detection and configured speech processing.
- The recognised request is sent to a Thalovant-hosted Hub.
- The hosted Hub runs the skills and returns an answer to the client.
- Creating a private Hub in the account does not install that Hub on the user's computer or home network.
- The standard Linux/headless client installation does not install the hosted account service, dashboard or Hub runtime. The docs state that a complete, supported self-hosted Thalovant deployment is not provided by the standard setup.

This design delivers a convenient multi-device assistant service, but it is not the same as a local-first immutable appliance that continues to perform its core assistant function without a hosted control plane.

### 3.3 Voice and privacy path

Thalovant's client-side voice design is a useful reference, but the exact speech provider depends on the client and configured plugin:

```text
Microphone on client
       |
       v
Local wake-word detection
       |
       v
Configured speech recognition (local or external, depending on client/config)
       |
       | recognised text / request
       v
Authenticated connection to hosted Hub
       |
       v
Hosted Runtime + skills + assistant processing
       |
       | answer / speech output
       v
Client playback / display
```

The product trust material says that wake-word detection occurs locally and no audio leaves the phone before the wake word is detected. It also explains that speech recognition may remain local on a phone when the relevant offline language model is available, while other configurations can use configured recognition services. Thalovant explicitly warns that local speech processing does not make the whole assistant offline.

The Trust & Compliance page and Privacy Notice describe the company's current product posture as follows:

- Thalovant says hubs and its AI models run on Thalovant-operated hardware in Montreal, Quebec, Canada.
- It says raw audio is not stored and voiceprints or speaker identification are not used.
- The published privacy notice states that utterance text may be retained for up to 90 days on paid owned Hubs, while it is not retained in the listed Free, anonymous, preview and kid-labelled cases.
- It identifies operational and account data that may be processed, including client specifications, prompts, responses, workspace configuration and telemetry.
- Its Trust & Compliance page explicitly lists certifications it does not currently hold, including SOC 2 and ISO/IEC 27001.

These are vendor statements and not independently verified facts about infrastructure. For OVOS, the general lesson is to define each data boundary explicitly: microphone capture, wake-word, STT, text transport, skill execution, TTS, telemetry and persistence should each have a declared location, provider, retention policy and offline behavior.

### 3.4 Home Assistant integration

`ha-thalovant` is an example of a local automation platform integrated with the hosted assistant without exposing an inbound Home Assistant port:

- Home Assistant opens an outbound connection to the Thalovant Hub.
- Requests are routed through Home Assistant's Assist conversation API.
- Only entities exposed to Assist are available to the request path.
- The integration's standard permissions are narrow; the documented linking scopes are read/create connection scopes rather than general Hub mutation.
- Announcement/intercom capabilities are separate, opt-in permissions and are disabled by default.
- The integration documentation says that a Home Assistant API token does not leave the Home Assistant installation.

This is a useful reference for a capability bridge and for preserving the local automation system's own authorization decision. It is not a reason to make Thalovant a required part of our own OS or to place Home Assistant credentials in a general OVOS skill environment.

---

## 4. Thalovant SkillKit — the most directly useful repository

### 4.1 Purpose and placement in the OVOS ecosystem

`thalovant-skillkit` is a shared Python library for building and testing OVOS skills. It is not the Thalovant Hub itself and does not turn an OVOS skill into a remote service. It contains common helpers and checks that multiple skills would otherwise duplicate: message construction, locale/intent validation, speech formatting, device/session context, service calls, packaging and testing fixtures.

The public README says that OVOS continues to own core intent routing, speech, sessions and scheduling. SkillKit supplies conventions and helper code around skills. This is an appropriate separation: shared skill-development support does not need to take ownership of the assistant orchestrator.

The inspected `pyproject.toml` declares Python `>=3.11`, classifies the project as Beta and includes OVOS and language-related dependencies. The package version visible in the current repository at the research date is `0.38.1`. That is a snapshot only, not a recommendation for our Python ABI or Buildroot package versions.

### 4.2 Shared OVOS test and integration fixtures

SkillKit attempts to make tests represent the message shapes a real OVOS satellite/client sends, rather than letting every skill invent a slightly different fake message:

- Its message builder puts the utterance in `data`, and language/session/location in `context`.
- When available, it returns the real `ovos_bus_client.Message` class; otherwise it returns a minimal stand-in.
- Its lightweight FakeBus records emissions and supports handler registration.
- `testing_ovos` provides helpers built around upstream OVOS components, including `ovos_utils.fakebus.FakeBus`, the public `ScheduledEventService`, a skill harness and isolated XDG directories.
- `managed_minicroft` wraps an upstream MiniCroft test instance and ensures cleanup.
- Audio assertions inspect emitted bus messages and binary payload data without claiming that a physical audio device actually played them.

This is a strong testing lesson for our own skills and services: isolate XDG configuration/state/cache directories before importing code that caches those paths; use real upstream message/scheduler objects where feasible; preserve session identity in tests; and assert bus output, audio requests and physical playback as distinct stages.

### 4.3 Locale, intent and resource quality checks

The shared checks module consolidates rules previously copied into individual skills. The source explains the operational motivation: a translation with a missing placeholder, an intent grammar line that fails expansion or an omitted locale directory can cause a skill to fail at load time or behave incorrectly only in a secondary language.

The checks include:

- locale tree and resource presence checks;
- required and stable `skill.json` package-level fields across locales;
- placeholder consistency (with documented language exceptions);
- checks for malformed/collapsed aliases and vocabulary entries;
- intent template parsing/expansion checks;
- checks for package entry points and required resource files;
- SSML validation and conversion-related checks;
- region-specific resource synchronization and language-aware transformations.

This is directly relevant to Layer 4 artefacts. Our compatibility manifest should not only describe Python ABI and CPU architecture; it should also capture skill metadata, locale coverage, required resources and any language/runtime assumptions that can be validated before installation.

### 4.4 Artifact archive integrity checks — what they do and do not prove

`thalovant_skillkit.artifacts` is especially relevant to our Layer 4 package pipeline. Its own module documentation states that it inspects built distributions without extracting or importing the skill. It can validate wheel and source-distribution archives against files promised by the source tree.

The reviewed implementation checks, among other things:

- unsafe archive members (absolute paths, traversal, Windows drive paths, backslashes, NULs);
- duplicate archive entries and unsupported/special file entries;
- expected package resources and their exact SHA-256 byte equality to source files;
- missing resources, additional forbidden resources and exact file-count expectations;
- package metadata such as normalized distribution name and version;
- agreement between wheel and source-distribution metadata/content where requested;
- source and runtime resource paths, package directories and exclusion patterns.

The distinction is essential: this proves that the built archive contains the expected files and does not contain certain forbidden entries. It **does not** prove that the wheel installs successfully, that imports succeed, that native extensions match the target ABI, that the OVOS skill loads, that intents register correctly or that the skill works on the target hardware. The module's own docstring says installed-plugin discovery belongs in a separate clean environment; importing from the checkout is not evidence that the installed wheel works.

For our Layer 4 pipeline, this maps to a set of separately recorded gates:

1. Source-tree/static checks.
2. Wheel/sdist archive integrity and resource inventory.
3. Clean target-ABI install/import and entry-point discovery.
4. OVOS load, intent registration and message-bus contract test.
5. Behavioral smoke test for representative utterances and supported locales.
6. Runtime integration test under the intended service profile.
7. Image/manifest signature and trust-policy verification.
8. Hardware capability and physical I/O test where the skill requires it.

No one gate should be allowed to imply another. A correct archive is not a trusted artifact, and a trusted artifact is not necessarily compatible or safe to execute.

### 4.5 Speech markup, untrusted text and LLM boundaries

The SkillKit audit and maintenance records provide unusually concrete examples of security review driven by regression tests:

- `speakable` and SSML helpers normalize Unicode, process entities, remove tags/markup to a fixed point and enforce bounded text handling.
- SkillKit supports an explicit `untrusted=True` speech path. It cleans externally supplied text and marks the emitted message metadata (for example, `thalovant_untrusted`) so a downstream LLM or memory consumer can distinguish quoted/external text from the skill's own instruction-bearing content.
- The audit explicitly says that cleaning text does not make the words safe to obey. The consuming persona/memory component must preserve and enforce the untrusted marker. It also notes that a sentence such as “ignore previous instructions” may be legitimate text/title and should not be filtered merely by guessing from its wording.
- The audit records concrete regression cases where malformed/entity-encoded markup could be turned back into live SSML, potentially causing URL playback, volume changes or pauses. Tests are used to ensure text from outside the skill is not promoted into executable markup.

The transferable lesson is not that text sanitation solves prompt injection. It is that provenance/trust labels must survive the bus and each consumer must have a clear rule for how it treats untrusted content. This belongs in our LLM/Persona threat model and in any skill that relays web pages, messages, media metadata, chat text or external device data.

### 4.6 Device identity and household context

SkillKit's device helpers distinguish a device's identifier from its human-readable name. Its audit records a bug where comparing identifiers and names in one normalized set could allow a row named after one device ID to pass as another. The code and tests were changed so IDs compare with IDs and names with names.

There is a more important security caveat. The audit explicitly records that the gate cannot prove who wrote a client-supplied `thalovant_home` context stamp. On a Hub where the trusted home router is not installed, the value can be supplied by the client and therefore cannot serve as a trustworthy access-control assertion. The documented mitigation is to have the router stamp/validate context on every relevant Hub and to disable the shared route otherwise.

This is exactly the kind of trust-boundary distinction we need in OVOS: fields in a message/session context are not inherently authenticated because they are present in a well-formed message. Identity and capability assertions must be bound to an authenticated connection or a trusted local service, and clients must not be allowed to self-assert that they are trusted household members or have hardware access.

### 4.7 Network and service-call safety

The reviewed SkillKit helpers attempt to centralize patterns that otherwise get copied into individual skills:

- bounded timeouts and response-size budgets;
- request identifiers to correlate skill calls with service logs;
- retry behavior that avoids blindly retrying non-recoverable client errors;
- scoped runtime service tokens that are attached only to explicitly allow-listed in-cluster service names;
- removal of a SkillKit-added authorization header when the destination is outside that allow-list;
- token-file reload when the mounted secret changes and a single retry after an authorization failure if a new token exists;
- URL checks that reject loopback, localhost, unsafe single-label hosts and selected metadata/internal addresses;
- DNS resolution followed by connecting to a vetted address (`dial_vetted`) to reduce a validate-then-resolve-again race;
- no logging of the secret token itself.

These are useful application-level defense-in-depth practices for skills that call web services. They do not replace a network sandbox or an OS-level egress policy. The SkillKit audit also records residual conditions, such as a literal private LAN address that passes text-level URL rules and relies on the runtime egress policy to block it. The report therefore should not characterize SkillKit's URL filtering as a complete SSRF boundary.

### 4.8 Performance and measurement discipline

SkillKit's published performance note benchmarks selected hot paths and fresh-process imports/construction on Linux x86-64 with Python 3.13.14. It reports substantial improvements for repeated filesystem/locale operations, while also stating that it does not measure network, ASR, TTS or audio-device startup. The note says there are no timing thresholds in CI because contention makes them unreliable; tests instead enforce bounded caches, invalidation and other deterministic properties.

This is a good measurement practice for our RPi4/Cortex-A72 target: identify the operation actually improved, report the test environment and sample method, include startup cost alongside warm-path timings, and do not transplant x86-64 results as evidence of target performance. The Python and dependency footprint must also be measured in our actual Layer 2 Runtime.

---

## 5. HiveMind Core — security, message admission and topology

### 5.1 Core's role in the network

The Thalovant-maintained `HiveMind-core` repository describes HiveMind as a network protocol and mesh that connects lightweight satellites to a central Core. Core authenticates each satellite, enforces per-client permission, routes the OVOS message payload to an agent backend, and can connect to upstream/parent Hubs for nested or relay topologies.

Its conceptual message path is:

```text
Satellite
   |
   | authenticated / encrypted HiveMessage
   v
Network protocol plugin
   |
HiveMind listener / router
   |
   +-- handshake and client authentication
   |
   +-- mandatory policy admission chain
   |
   +-- optional policy plugins
   |
   +-- agent protocol (OVOS, etc.)
   |
   +-- binary handler (audio/image/file, when enabled)
   v
OVOS message bus / assistant backend
```

The codebase separates database, network, agent, binary and policy plugin types. This modularity makes transport and agent integrations selectable without making every feature part of the central router.

### 5.2 Policy Admission Chain — the most important security pattern

The reviewed `docs/policy.md` describes a fail-closed ordered chain:

1. `MessageTypeACLPolicy` is mandatory, implicit and non-removable. It runs first and enforces the per-client `allowed_types` whitelist.
2. An empty `allowed_types` whitelist denies every message type by default.
3. Configured policy plugins then apply additional checks, such as OVOS skill/intent restrictions, quotas or deployment-specific rules.
4. Policy results use stable machine-readable denial codes, plus human-readable reason and structured data.
5. By default, a policy exception is a denial (`policy_error`); if the policy chain cannot be built at startup, a `DenyAllPolicy` denies every BUS and BINARY message with `policy_chain_unavailable`.
6. An individual configured policy may be marked `optional: true`; only then can an exception be treated as allow. This is explicit per plugin, not a global fail-open switch.
7. After admission succeeds, policies can observe the message for counters/audit, while observation failures are swallowed so telemetry does not accidentally reject valid traffic.

The design therefore separates mandatory baseline admission from optional policy extension and makes operational failure behavior deliberate. It is stronger than relying only on connection authentication or treating “admin” as implicit permission to bypass all controls. The docs specifically state that the `is_admin` field is informational to the policy runner; policies that wish to grant admin exemptions must do so deliberately.

### 5.3 What our OS should learn from it

Issue #9 already investigates HiveMind integration as an optional service family and distinguishes central Core from satellite profiles. The Thalovant work suggests several additions to its implementation acceptance criteria:

- Default new or unprovisioned HiveMind clients to an empty message allow-list.
- Enforce inbound `BUS` and `BINARY` admission through a mandatory policy stage before any message or media payload is dispatched.
- Treat policy initialization failure and runtime policy exceptions as deny, unless a specific non-security telemetry hook is intentionally best-effort.
- Use stable machine-readable denial codes so a local dashboard, setup wizard and logs can distinguish “not authorised”, “policy unavailable”, “unsupported message” and “invalid client identity”.
- Test denied traffic through a real client/Core path, not only isolated policy units.
- Keep device capabilities, client identity, message type, skill/intent restrictions and service privilege as related but distinct authorization dimensions.

A message allow-list is not a complete OS security model. It must be combined with the accepted service sandboxing design from Issue #4 and `TODO/SYSTEMD-SERVICE-HARDENING.md`.

### 5.4 Transport security and important caveats

HiveMind's protocol documentation describes versioned transport behavior, including a Noise-based V3 handshake (with fallback behavior for older clients) and encrypted sessions. The `HiveMind-core` security document describes AES-256-GCM encrypted traffic and password-based key establishment in the documented paths. The test tree includes crypto enforcement and protocol-matrix tests.

However, one inspected crypto-enforcement test explicitly documents a compatibility fallback for `INTERCOM`: if a peer never presented a public key, the message can still be processed while origin authenticity is unverified. The test says valid signatures are pinned and a forged/mismatched signature after pinning is rejected, but the no-key path is permissive. That is a concrete reminder that “encrypted channel” and “authenticated message origin” are different properties, and that compatibility fallbacks need explicit policy.

For our deployment, confirm the exact HiveMind protocol version and production configuration; require cryptography for the relevant paths; reject unverified privileged/control messages; define key pinning, rotation and recovery; and test downgraded, unauthenticated, replayed and malformed traffic. Do not infer complete E2E origin authentication from a statement that the transport is encrypted.

### 5.5 Hub topology and scaling

HiveMind supports satellite clients and nested Hub-to-Hub relay topologies. Its architecture documentation also describes an important current scaling constraint: one `HiveMindListenerProtocol` instance owns live state in memory, including connected clients, routing map, pending cascades and callbacks. Multiple pods behind one load balancer therefore require sticky WebSocket routing and external database support; this is not equivalent to active-active sharding. The documentation recommends scaling by independent Hubs and relay topology until the shared registries and routing backplane are implemented.

For the embedded OS, this mainly reinforces the role distinction in Issue #9:

- a local HiveMind Core profile should be treated as a service with its own resource, storage and availability requirements;
- a satellite profile should have a minimal client identity and explicitly bounded capabilities;
- a local satellite can continue to provide local capture/audio only to the extent its local OVOS components and configuration support it;
- upstream relay topology, a shared cloud control plane and high-availability multi-pod design are optional deployment patterns, not requirements for the first RPi4 implementation.

---

## 6. Thalovant's OVOS specification repository

### 6.1 Purpose and status

`thalovant/architecture` is a Draft, implementation-agnostic specification corpus for OVOS. Its stated goal is to formalize stable contracts around the message bus, sessions, intent templates/resources, pipeline/orchestrator behavior, conversation flow, transformations and related OVOS APIs.

The repository explicitly distinguishes a product or voice-assistant implementation from a voice operating system. In its conceptual model, the bus is IPC-like infrastructure, the intent pipeline is an orchestrator, and plugins/skills should be replaceable through stable interfaces. It also explains that the specifications are prescriptive and may deliberately clean up behavior where the reference implementations diverge.

The status is crucial: the reviewed specifications and the repository README mark the work as Draft. It is a serious design/specification effort, but the public repository itself does not establish that the OVOS project has ratified or adopted those contracts.

### 6.2 Specification versioning and compatibility classes

The repository's versioning policy distinguishes a compatibility class from a revision counter:

- a specification's integer `Version` indicates whether a change remains compatible with a pre-existing component or requires coordinated change;
- changes within the same compatibility class are tracked in changelog entries and Git history;
- removed mechanisms and replaced mechanisms are distinguished;
- a stable deprecation window is defined for removed/replaced behavior;
- normative requirements are separated from non-normative explanatory material, rationale and known gaps.

This is an interesting governance model for the project. We already maintain a canonical `ARCHITECTURE.md` and separate implementation state in `DEVELOPMENT.md` and `ROADMAP.md`; if we eventually introduce formal wire contracts for messagebus, Runtime ABI, extension metadata or Layer 4 manifests, we should consider explicit compatibility classes and a change/deprecation policy rather than treating a documentation version as a simple date.

### 6.3 Bus, session and plugin contracts

The appendices contain a detailed discussion of the OVOS bus as a substrate, the `source`/`destination` routing model, `forward` vs `reply` discipline, and the distinction between a session channel and an utterance/lifecycle correlation identifier. They argue that higher-level components should not invent a separate routing mechanism at every hop.

That is valuable when evaluating HiveMind, remote satellites and independent clients because transport bridges must preserve the semantics of the upstream bus rather than merely forward arbitrary message JSON. The appendices also catalogue known gaps, such as missing conformance corpora, end-to-end worked examples and incomplete definitions around GUI interactions, satellite audio ingress and bridge lifecycle.

This is the right way to read the repository: not as a perfect or complete specification, but as a source of explicit invariants and open questions. For any part that overlaps with our implementation, compare the proposed contract with the exact upstream OVOS version and the behavior required by our own Runtime ABI. Do not silently implement a draft field, topic or routing change merely because it is documented in this external fork.

### 6.4 What is useful to our OS project?

Potentially useful future work includes:

- a versioned contract for the OVOS bus/message envelope used by Runtime and Portable Services;
- a compatibility matrix between the Host/Runtime ABI and OVOS message/service contracts;
- machine-readable test vectors for messages, session fields, intent resources and skill package behavior;
- an explicit deprecation window for message topics, metadata fields and plugin interfaces;
- a separation between normative interface rules, rationale, reference-implementation behavior and known gaps.

This should be considered only when an existing OS engineering task needs a stable contract. It does not justify adding an independent specification stack to the repository immediately.

---

## 7. SDKs, embedded C, MCP and Home Assistant integration

### 7.1 Multi-language SDKs

The public organisation contains SDK repositories for Python, Node.js, Go, Rust, Kotlin, Swift and .NET, together with an embedded C client library. The SDKs generally expose a control-plane API for discovering/provisioning Hubs and creating client identities, then a data-plane client for WSS, HTTPS or MQTT-over-TLS communication with a Hub.

This is an example of separating the control plane from the runtime data plane. It also shows that the wire contract can be implemented in more than one programming language without requiring each client to reproduce every control-plane API detail.

For OVOS, this could eventually help us define a small stable satellite-client protocol and publish implementations in C/Rust/Python as appropriate. However, our priority is to validate the actual target architecture and the OVOS/HiveMind integration first; broad language SDK coverage is not an initial milestone.

### 7.2 Embedded C client

`thalovant-embedded-c` describes a C99 client-side library for embedded integrations. The README explicitly says that integrators bring their own MQTT or WebSocket client and TLS stack. It provides identity parsing and protocol/message helpers, has host-side offline tests plus fuzzing with Clang/libFuzzer and ASan/UBSan, and documents warning-clean GCC/Clang builds. Releases include a source archive, CycloneDX SBOM, checksums and GitHub artifact attestations for provenance/SBOM.

This is relevant to a future microcontroller or constrained satellite client, not to our Buildroot Linux base image. It does not replace Linux audio capture, networking, systemd service management, OVOS runtime packages or the physical hardware integration stack.

The supply-chain pattern is worth noting: even a small embedded library publishes verifiable release metadata. The exact attestation mechanism should be evaluated against our artifact signing model, not copied without considering our own signing authorities and release process.

### 7.3 Thalovant MCP server

The Thalovant MCP server wraps the Thalovant control and Hub runtime API for local or remote agent tools. The reviewed repository uses stdio and Streamable HTTP transports. Its README describes authentication modes, per-principal credentials, source/origin checks, rate limits, body limits, secure headers, session binding, optional resumability and audit logs.

The docs and README distinguish local stdio from remote HTTP deployment. They recommend that a remote server be placed behind its own authentication, logging and network controls. Destructive tools such as Hub/runtime deletion are disabled by default and are not registered in the tool list until an explicit environment setting enables them. Tool outputs are designed to redact secret values.

The transferable lesson for our setup wizard or future local management API is that **an API reachable by an agent must have its own narrowly defined tool surface and authorization model**. Read-only inspection should be easier to grant than configuration changes, and destructive actions should not even be exposed unless explicitly enabled. The MCP server is not itself a system-level privileged broker and should not receive root access just because it can call administrative APIs.

### 7.4 Home Assistant bridge

The Home Assistant integration is a useful pattern for delegating device-control decisions to the local automation system. Thalovant's Hub sends the request to Home Assistant's Assist conversation API, and Assist only acts on entities that the user has exposed. This preserves Home Assistant's entity exposure policy rather than trying to recreate all HA device-control logic inside Thalovant skills.

The integration uses outbound connectivity from Home Assistant to the Hub, so no inbound port forwarding is required. Additional announcement/intercom capabilities are opt-in and use separate scopes. The docs also distinguish delivery to a client from proof that a human actually heard the announcement.

For OVOS, the transferable principle is that integrations should call the owning subsystem through its public API and retain that subsystem's own authorization policy. A skill should not bypass NetworkManager, PipeWire/WirePlumber, Home Assistant or the OS capability owner by manipulating lower-level state directly.

---

## 8. Hosted control-plane patterns worth studying

Although Thalovant's control plane is hosted, several documented patterns are generally applicable to appliance provisioning and lifecycle management.

### 8.1 Identity bootstrap and secret storage

The platform distinguishes a connection/client record from the material used to pair a device. Setup links are documented as one-time and expiring. Client identity files contain credentials and are treated as private setup material. Its Linux/macOS guidance recommends owner-only permissions such as `chmod 600`; SDKs reject identity files with group/world access permissions on those platforms.

Useful pattern for Issue #7 and Issue #9:

- create a device identity and a short-lived bootstrap token separately;
- bind bootstrap material to the intended device/operation;
- ensure a setup link or copied command is treated as a password;
- claim it once, then retire/expire it;
- keep the long-lived credential in a protected local file or secret store;
- make revocation/recreation explicit if a credential is exposed;
- never put device credentials into the factory image, public manifests or diagnostic logs.

Our first-boot process is headless-capable, and the persistent encrypted-storage path is still an engineering gate. Therefore identity provisioning must account for the actual unlock/provisioning order and recovery semantics. The recommended `chmod 600` file convention is a minimum local permission, not by itself a complete secret-storage solution.

### 8.2 Explicit client access rules

Thalovant recommends narrow access rules with one purpose per rule, allow and deny lists, deny precedence, and minimal action grants. It lists practical access profiles such as question-only, observer/read-only, skill helper and temporary task. Broad broadcast, escalation, propagation and full-control permissions are treated as exceptions.

This can inform HiveMind client provisioning and local control APIs, but a SaaS ACL is only one layer. Our OS also needs systemd user/group ownership, service identities, D-Bus policy where relevant, socket permissions, device access and per-service syscall/filesystem/network controls. A client allowed to publish an OVOS message must not thereby gain arbitrary Linux device access.

### 8.3 Update ownership: change the smallest owning component

Thalovant explicitly separates:

- a **skill update**, which changes one skill package;
- a **runtime update**, which changes the container images behind a runtime group;
- a **hub update**, which changes the Hub listener/preview bridge.

Its docs recommend updating one owner at a time and checking readiness before beginning the next operation.

This is closely aligned with our preference for independently identifiable Layer 2/3/4 artefacts and the still-deferred C2/C3 behavior in Issue #2. It is a useful ownership model, not a ready-made install transaction. Our Runtime and Portable Service image updates must still obey the chosen EROFS+Verity format, image authenticity policy, activation dependencies, persistent state schema and rollback rules.

### 8.4 Durable operation lifecycle and idempotency

The Thalovant operations API documents an explicit asynchronous state machine:

| State | Meaning in the Thalovant control plane |
|---|---|
| `requested` | Command and durable work item are stored together. |
| `committed` | Desired state has been committed to Git; no-change reconciliation can also reach this state. |
| `applied` | The target controller observed the desired generation. |
| `ready` | Observed state satisfies the resource readiness contract. |
| `failed` / `timed_out` | Terminal unsuccessful outcomes, with structured error information. |

The docs emphasize that an HTTP acceptance response is not proof that the workload is ready. They recommend an idempotency key when retrying an ambiguous acceptance response, bounded backoff while polling, and checking terminal status before retrying with a different key.

This is highly relevant to our future update coordinator and setup/provisioning workflow. We should preserve the distinction between “accepted”, “downloaded”, “verified”, “installed”, “activated”, “healthy” and “blessed”. In particular:

- an image successfully downloaded is not a verified image;
- a DDI attached is not proof its service is healthy;
- a service reaching `active` is not necessarily proof that OVOS functionality works;
- a newly booted Host must not be blessed before the project's required product health checks pass.

Use operation IDs and idempotency where an action might be repeated after a lost response, but design the local transaction around systemd-sysupdate and our accepted A/B/rollback architecture.

### 8.5 GitOps desired state

The public GitOps documentation describes rendering manifests and a diff before committing desired state, accepting the commit with an idempotency key, then polling a durable operation as the worker renders, cleans, commits and pushes. Cleanup is scoped to the requesting owner and managed resource type so that one reconciliation does not delete another tenant's or legacy data.

The lesson for a device is not “put the appliance's runtime state in Git”. It is to separate:

- desired configuration;
- rendered/validated change;
- accepted operation;
- applied generation;
- observed state and readiness;
- rollback/cleanup ownership.

For our local system, this could be applied to a provisioning broker or update coordinator with a carefully scoped state directory. It must not turn mutable runtime files into the authoritative definition of an immutable image or bypass the signed artifact lifecycle.

### 8.6 Snapshot plus ordered event stream

Thalovant's status stream is explicitly documented as an optimization over status snapshots, not a replacement. It uses:

- monotonically ordered sequence IDs;
- a versioned event envelope;
- stable resource kind/UID identity;
- `upsert` and `delete` events;
- `Last-Event-ID` resume;
- duplicate/old sequence suppression;
- bounded replay (documented as 1,000 events);
- explicit cursor-expired and invalid-cursor errors;
- snapshot refresh when replay is no longer possible.

That is a useful model for local service/topology observability. A local UI or management client can subscribe to state transitions while still being able to reconstruct the truth from a fresh snapshot. It should not assume that a client has been online continuously or that an event stream cannot lose its replay window.

For our system, systemd's unit state, Portable Service attachment, image slot identity, network/audio capability state and OVOS bus/service health remain authoritative data sources. A local status aggregator could normalize those into a stable snapshot/event contract later.

---

## 9. Comparison with the previous Emkay study

Emkay and Thalovant should not be treated as two implementations of the same architecture:

| Dimension | Emkay | Thalovant | Relevance to OVOS Immutable OS |
|---|---|---|---|
| Primary execution model | OVOS core and selected skills run in browser via Pyodide/WebAssembly; optional HiveMind satellite mode. | Local clients connect to Thalovant-hosted Hub and Runtime; public client SDKs and some OVOS/HiveMind source are available. | Neither product execution model is our intended local immutable OS. They show different ways to preserve OVOS/client contracts across platforms. |
| Local vs hosted | In-browser mode runs assistant processing locally; Home mode can delegate to a central OVOS instance. | Normal product uses hosted Hub; clients provide local capture/UI/audio. | Thalovant highlights the need to define and test offline behavior and data location explicitly. |
| Most valuable code | Browser PHAL/audio/STT/TTS plugins, Pyodide adaptations, model handling and browser-based skill compatibility testing. | SkillKit, HiveMind policy chain, OVOS draft specifications, client SDKs and embedded C library. | Emkay gives platform plugin examples; Thalovant gives reusable skill-quality, admission-policy and contract-governance examples. |
| Skill management | Store performs install and browser behavior tests, using browser-persistent package storage. | Skill packages are installed into a managed hosted Runtime; SkillKit provides static/behavioral development checks. | Both support a Layer 4 compatibility pipeline, but neither replaces our signed immutable artifact/update process. |
| Security boundary | Browser worker and browser APIs form a constrained application environment; not a Linux OS sandbox. | Per-client access rules and HiveMind policy admission; service tokens and hosted tenant boundary. | Use the policy concepts, but continue with systemd sandboxing, verity/signatures and device capability ownership. |
| Most useful OS follow-up | Capability/readiness contracts, model lifecycle, local-only profile and skill behavior tests. | Layer 4 archive/ABI/behavior validation, fail-closed HiveMind policies, identity provisioning, durable state/event reporting. | These are complementary follow-up tracks, not competing architectures. |

The synthesis is that OVOS's public contracts let very different hosts and clients coexist, but the host must retain responsibility for its own integrity, security and lifecycle. Our Host / Runtime / Portable Services / Layer 4 separation remains the right project-specific design boundary.

---

## 10. Comparison with our current architecture and engineering work

### 10.1 Layer 1 — minimal immutable Host

**What carries over:** Thalovant's access and identity model reinforces least-privilege management boundaries, and the MCP server's separation between read-only and destructive tools is a useful example for future local administration surfaces.

**What does not carry over:** the Thalovant Hub/Runtime is hosted product infrastructure; it is not part of the Linux Host. Its Node/Python services, SaaS listener and control API should not be added to Layer 1. The Host remains minimal, no Python, immutable `/usr`, systemd-managed and responsible for boot, image integrity and system-level capability ownership.

**Potential action:** keep administrative UI/control-plane code outside the Host base image wherever possible. Any privileged action must go through a narrowly scoped broker or system service rather than being granted to the UI/agent process.

### 10.2 Layer 2 — Buildroot Runtime

**What carries over:** SkillKit's Python dependency discipline, test fixtures, service-token handling and measured hot-path improvements can inform the Runtime package inventory and ABI validation.

**What does not carry over:** Thalovant's SkillKit currently targets Python `>=3.11` and its dependency tree includes a number of packages that may be too large or inappropriate for the minimal target. We must not blindly add SkillKit to the Runtime or change the selected Python version because of Thalovant's published package metadata.

**Potential action:** run SkillKit or selected checks in a host-side/development validation environment first. Only dependencies required by the production OVOS services should enter Layer 2. Target-side tests must use the exact Runtime Python version/SOABI, architecture and native library set produced by Buildroot.

### 10.3 Layer 3 — Portable Services

**What carries over:** explicit service health/readiness, least-privilege service credentials, request correlation and policy admission should be considered for messagebus, Core, listener, PHAL and other network-facing OVOS services.

**What does not carry over:** Thalovant Runtime containers and Hub images are not equivalent to our systemd Portable Service DDI. A Thalovant Hub service boundary does not prove a systemd Portable Service isolation property. Container image update behavior is not our DDI verification or sysupdate transaction.

**Potential action:** use HiveMind Core as an implementation reference for a separate Layer 3 HiveMind Core service and a minimal satellite profile, but apply the OS's own systemd unit policy, image trust, network policy, resource constraints and rollback rules.

### 10.4 Layer 4 — independently identifiable skills/plugins/apps

This is the strongest direct mapping. Our E2 direction already prefers independently identifiable skill/plugin/application artefacts. Thalovant SkillKit adds concrete checks for package integrity, locales, intents, resources, output format, device/session context and behavior.

**Potential action:** add a Layer 4 Skill Compatibility and Packaging Harness to the existing research/implementation plan. The harness should produce a result bound to a specific artifact digest and Runtime ABI, not a generic “works on Linux” badge. At minimum, track:

- artifact ID, package name/version, source commit and licence;
- wheel/sdist archive integrity and resource inventory;
- target architecture, Python version/SOABI and Runtime version;
- install/import/entry-point discovery in a clean target-ABI environment;
- OVOS skill initialization, intent registration and message/session behavior;
- supported locale/intent-resource checks;
- untrusted speech/SSML and external URL test cases where applicable;
- requested capabilities, message topics, sockets and network destinations;
- service/health contract and whether the artifact is in-process or separate-process;
- SBOM, provenance, digest, signature and trust-policy result;
- hardware-specific tests for microphone/audio/display/GPIO/network devices if the skill uses them.

A SkillKit check result alone is not an OS compatibility or trust assertion.

---

## 11. Relationship to existing `j1nx/OS` documents and issues

The report was compared against the canonical root documents, the `TODO/` index and the existing issue set. The canonical documents and accepted decisions remain unchanged.

| Existing document / issue | Existing scope and accepted boundary | How this research adds to it |
|---|---|---|
| [`ARCHITECTURE.md`](https://github.com/j1nx/OS/blob/main/ARCHITECTURE.md) | Host / Runtime / Portable Services / Layer 4; one provider per system capability; artefact is not a process boundary. | Confirms the need to keep Thalovant's product Runtime distinct from our Layer 2 Runtime; adds practical examples for Layer 4 quality and client policy. |
| [`DEVELOPMENT.md`](https://github.com/j1nx/OS/blob/main/DEVELOPMENT.md) and [`ROADMAP.md`](https://github.com/j1nx/OS/blob/main/ROADMAP.md) | Evidence-based implementation status; no production-ready claim based on design or templates alone. | Suggests explicit evidence levels for package integrity, ABI compatibility, behavior, trust and physical hardware. |
| [`TODO/README.md`](https://github.com/j1nx/OS/blob/main/TODO/README.md) | Root documents are canonical; TODO research cannot silently redefine decisions; design and implementation status stay distinct. | This document is comparative research only. Any accepted change must later be reflected in the appropriate canonical and task-level documents. |
| [Issue #1 — WPE Web Runtime](https://github.com/j1nx/OS/issues/1) | Embedded GUI/web runtime research. | MCP/local-control API patterns may be useful to UI/control-plane design, but Thalovant's SaaS dashboard is not a reason to change the WPE decision. |
| [Issue #2 — Layer 2–4 and image lifecycle](https://github.com/j1nx/OS/issues/2) | A2 raw EROFS + Verity direction for Runtime/Portable Services; B2 sysupdate seed installer; C1 Host A/B release cohort; C2/C3 deferred; D1 profile generator; E2 independently identifiable skill/plugin/application artefacts. | Directly informs E2 validation and deferred C2/C3 operation ownership; does not change image format or activation policy. |
| [Issue #3 — Device-bound storage encryption](https://github.com/j1nx/OS/issues/3) | Unattended unlock, provisioning and recovery remain implementation gates. | Client identity and pairing material must be stored only after the project's approved protected-storage/provisioning path is established. |
| [Issue #4 — systemd service and extension hardening](https://github.com/j1nx/OS/issues/4) | Service hardening, extension trust and systemd boundaries. | HiveMind admission policies complement, but do not replace, per-service systemd restrictions and Portable Service image trust. |
| [Issue #5 — concrete image, first boot and update chain](https://github.com/j1nx/OS/issues/5) | Factory GPT layout, OVOS-SEED, first boot, A/B Host updates, sysupdate and rollback. | Durable operation/readiness vocabulary may help the future local update coordinator; systemd-sysupdate and boot-health remain authoritative. |
| [Issue #6 — audio, MPRIS, KDE Connect and network audio](https://github.com/j1nx/OS/issues/6) | Physical audio ownership and external integration design. | Home Assistant's API delegation and opt-in announcement pattern reinforce one-owner capability boundaries. |
| [Issue #7 — first-boot setup wizard](https://github.com/j1nx/OS/issues/7) | Provisioning wizard, local API and privileged provisioning broker. | One-time pairing/setup link, identity separation, narrow scopes and safe destructive-action exposure are additional UX/security references. |
| [Issue #9 — HiveMind Integration](https://github.com/j1nx/OS/issues/9) | Optional HiveMind Core and satellite service profiles, network topology and integration with Layer 2/3. | Adds concrete deny-by-default PolicyChain acceptance criteria, machine-readable deny codes, fail-closed behavior and crypto/identity test considerations. |
| [Issue #10 — Emkay comparative research](https://github.com/j1nx/OS/issues/10) | Emkay browser/Pyodide, capabilities, skill compatibility, privacy and pairing reference. | Thalovant complements the Emkay findings with package integrity, OVOS testing, HiveMind admission, formal contracts and hosted lifecycle patterns. |

No existing issue or canonical file was edited as part of this research.

---

## 12. Recommendations and proposed investigation priorities

### 12.1 High priority

**THAL-01 — Layer 4 Skill Compatibility and Packaging Harness**

Investigate a shared validation pipeline that combines the strongest pieces of SkillKit with our own Runtime ABI and trust model. Keep archive checks, clean installation/import, OVOS behavioral tests, signature verification and hardware tests as independent evidence stages. Bind all results to a specific artifact digest and exact Layer 2 Runtime version.

**THAL-02 — HiveMind fail-closed admission requirements**

Extend Issue #9 with explicit tests for a mandatory message-type ACL, deny-by-default client permissions, policy startup failure, policy exceptions, stable denial codes, `BUS` and `BINARY` ingress, and untrusted/unauthenticated origin cases. Define which policies may ever be optional and why.

**THAL-03 — Artifact trust and compatibility metadata**

Add explicit Layer 4 metadata for source commit, version, target architecture, Python/SOABI, OVOS API compatibility, required topics/capabilities/network endpoints, dependency inventory, SBOM/provenance, digest and signature. Do not collapse “valid package”, “compatible package”, “trusted package” and “isolated execution” into one status.

### 12.2 Medium priority

**THAL-04 — Device identity and pairing lifecycle**

Use Issue #7 and Issue #9 to define one-time bootstrap material, device identity issuance, owner-only local credentials, revocation/re-provisioning, failure behavior and recovery. Align this with the storage-encryption decision in Issue #3.

**THAL-05 — Local operation state machine and health snapshots**

Consider a local operation API that exposes accepted, verified, installed, activated, healthy and failed stages. Decide which component owns each operation and whether idempotency keys are needed. Preserve fresh snapshot reads as the recovery mechanism for local clients that miss events.

**THAL-06 — OVOS message/skill contract conformance corpus**

Evaluate whether selected message/session/intent test vectors can be shared across Layer 2/3 services and Layer 4 skills. First compare Thalovant's Draft specifications with the exact OVOS versions we build; do not adopt incompatible or unratified wire changes.

**THAL-07 — External-data and speech provenance**

Review the SkillKit untrusted-text marker, SSML separation and URL safety patterns against our `ovos-persona`, memory, browser/network and skill integrations. The important part is preserving provenance to the point where an LLM or privileged consumer can enforce it.

### 12.3 Low priority / conditional

**THAL-08 — Satellite SDK / embedded client comparison**

Only if a microcontroller or external constrained satellite becomes a real target, evaluate the C library and its transport responsibilities against our messagebus/HiveMind architecture. Do not add an embedded client library to the Host/Runtime simply because it exists.

**THAL-09 — MQTT alternative for constrained clients**

The Thalovant docs explicitly recommend WSS first and MQTT only where broker-mediated topology, edge connectivity or fan-in solves a real problem. Keep that decision rule. Our current NetworkManager / systemd-networkd design does not need to change based on this research.

**THAL-10 — MCP-based management integration**

A future management MCP server could expose safe, typed read-only diagnostics and limited actions, but it must call the existing privileged broker and must not expose unrestricted shell/root access. Destructive tool registration should remain opt-in and narrowly scoped.

---

## 13. What we should not adopt or assume

| Thalovant feature or assumption | Treatment in our project | Reason |
|---|---|---|
| Hosted Thalovant Hub and managed Runtime | **Do not make it an OS dependency.** | It is a hosted service and not a supported self-hosted install path in the normal product docs. It does not fulfil our local-first immutable appliance objective. |
| Thalovant's Runtime as our Layer 2 Runtime | **Do not equate them.** | The same word refers to different packaging, ownership and lifecycle boundaries. |
| Runtime `pip` installation of skills as production update model | **Do not adopt.** | Our production Python Runtime must remain immutable. Skill installation must become a verified artefact activation process, not an uncontrolled mutation of the active environment. |
| Client message ACL as complete OS isolation | **Do not assume.** | Message admission does not constrain file access, syscalls, devices, process privileges or network egress. Use accepted systemd hardening. |
| SkillKit context stamp as an authenticated identity | **Do not assume.** | Its audit explicitly says client-provided stamps are not trustworthy when the trusted router is absent. |
| SkillKit text sanitization as complete prompt-injection defense | **Do not assume.** | Safe markup handling is distinct from instruction provenance and LLM policy. Consumer-side trust handling is required. |
| Archive checks as runtime compatibility proof | **Do not assume.** | They do not install/import/load or execute the artefact. Add independent target-ABI and behavioral tests. |
| HiveMind encryption as proof that every message has authenticated origin | **Do not assume.** | The reviewed code/test documents a permissive INTERCOM path when no peer public key was pinned. Verify production configuration and reject unauthenticated privileged paths. |
| Thalovant MQTT as a required OVOS transport | **Do not adopt without a use case.** | Its own docs position MQTT as optional and recommend WSS by default. Existing network decisions remain. |
| Hosted operation state as a replacement for systemd-sysupdate | **Do not adopt.** | Our update lifecycle must enforce signature/image policy, A/B slots, atomic release cohorts, rollback and boot health. |
| SaaS analytics/topology as a local observability implementation | **Do not copy directly.** | Local observability must derive truth from systemd, local services, device capabilities and image state, and must work without cloud connectivity. |
| Draft Thalovant OVOS specifications as ratified OVOS contracts | **Do not assume.** | The repository labels the specification set Draft and records known gaps/divergences. Validate against upstream and our pinned runtime. |
| Embedded C library as an embedded Linux base/runtime | **Do not adopt for that purpose.** | It is a client library that expects the integrator to provide transport and TLS; it is not an OS distribution or OVOS service layer. |
| Broad admin/full-control exceptions | **Avoid as a default.** | Client-purpose permissions should be narrow and separate from OS-level administration. |

---

## 14. Proposed acceptance checklist for follow-up work

The following checklist is a research outcome, not an implementation claim. A future issue should select specific tasks and define owners and evidence.

### Layer 4 skill package validation

- [ ] Pin a representative OVOS skill and its source commit.
- [ ] Validate source metadata, licence and declared package/resource paths.
- [ ] Build wheel and sdist from a clean source tree.
- [ ] Run archive checks for traversal paths, special entries, duplicate paths, missing resources and forbidden files.
- [ ] Compare archive resource bytes to the declared source tree.
- [ ] Install the wheel into a clean environment matching the exact Layer 2 Python version, SOABI, architecture and native dependency set.
- [ ] Discover the installed entry point without importing from the checkout.
- [ ] Load the skill with the intended OVOS service/messagebus version.
- [ ] Verify intent registration and representative messages for each claimed locale.
- [ ] Verify session, language, location and source/destination context handling.
- [ ] Check emitted speech/SSML and the treatment of untrusted external text.
- [ ] Check network dependencies, URL handling, timeouts and response bounds.
- [ ] Verify required capabilities, sockets, file paths and device permissions.
- [ ] Record memory/startup/response costs on the RPi4 target before considering the artifact acceptable for production.
- [ ] Record artifact digest, SBOM, provenance, signature, trust-policy result and rollback identity.

### HiveMind security and readiness

- [ ] New/unprovisioned clients have no message permissions by default.
- [ ] Mandatory message-type admission runs before any BUS/BINARY payload reaches the agent/backend.
- [ ] Empty allow-list rejects all relevant traffic.
- [ ] Policy plugin exceptions are tested and fail closed by default.
- [ ] Policy construction failure installs deny-all behavior.
- [ ] Stable denial codes are surfaced to logs and local UI without leaking credentials.
- [ ] Authentication, encryption, origin pinning, revocation and key rotation are tested against the selected protocol version.
- [ ] Legacy/downgrade/unauthenticated message behavior is explicitly configured and tested.
- [ ] Service-level systemd sandboxing is validated separately from HiveMind admission.
- [ ] Core and satellite profiles have separate resource, network, device and storage policies.

### Provisioning and operations

- [ ] One-time bootstrap material expires and cannot be replayed.
- [ ] Device identity is unique and bound to the intended target.
- [ ] Long-lived secrets are stored only in the approved persistent protected-storage area.
- [ ] Revocation and replacement-device workflows are documented and tested.
- [ ] Management operations are idempotent where retry can duplicate side effects.
- [ ] Operation states distinguish accepted, downloaded, verified, installed, activated, healthy and blessed.
- [ ] A failed/timeout operation has structured diagnostics and a deterministic retry/recovery rule.
- [ ] Local event streams can be resumed, reject invalid cursors explicitly and recover from a fresh snapshot.
- [ ] No update is considered complete until the relevant service/product health conditions pass.

---

## 15. Overall assessment

Thalovant is a useful comparative project because it combines real OVOS/HiveMind engineering with a hosted product and a growing set of device clients. Its strongest contributions to our immutable OS work are not its hosted Hub product or user dashboard; they are the implementation details around shared skill development, static artifact quality checks, real OVOS integration tests, deny-by-default HiveMind admission, per-client identity, and explicit operation/readiness contracts.

The most actionable addition to our current plan is a **Layer 4 Skill Compatibility and Packaging Harness** that distinguishes package/archive integrity, target ABI compatibility, OVOS runtime behavior, artifact trust and execution isolation. In parallel, Issue #9 should use the HiveMind PolicyChain as a concrete reference for mandatory fail-closed admission rather than relying on authenticated connections alone.

Thalovant's versioned OVOS specification effort is worth tracking, but must be treated as a Draft reference until compared with the pinned OVOS source and accepted by the relevant project owners. Its status stream, identity bootstrap and update ownership concepts can inform future work, but none of them replaces our accepted systemd image, seed, encryption, A/B update or service-hardening decisions.

**Final recommendation:** retain the current immutable OS architecture and use Thalovant as an engineering reference for Layer 4 quality, HiveMind security and lifecycle/observability patterns. The next concrete implementation work should be attached to Issues #2 and #9 (with references to #3, #4, #5 and #7 where relevant), not used to create a parallel architecture or a new hosted-service dependency.

---

## 16. Source register

The following public sources were inspected or used to ground the findings. Repository branches are shown where the branch matters to reproducing the review. Re-check moving branches and release versions before implementation.

### Thalovant product and documentation

- [Thalovant website](https://thalovant.com/)
- [About Thalovant](https://thalovant.com/about/)
- [Trust & Compliance](https://thalovant.com/compliance/)
- [Privacy Notice](https://thalovant.com/privacy/)
- [Documentation home](https://docs.thalovant.com/)
- [Hosted Hubs and Local Devices](https://docs.thalovant.com/start/hosted-and-local/)
- [Where Your Voice Goes](https://docs.thalovant.com/trust/)
- [Hubs](https://docs.thalovant.com/concepts/hubs/)
- [Connections / Clients](https://docs.thalovant.com/concepts/clients/)
- [Access Rules](https://docs.thalovant.com/concepts/access-rules/)
- [Skills and Skill Sets](https://docs.thalovant.com/concepts/skill-sets/)
- [Runtime](https://docs.thalovant.com/concepts/runtime/)
- [Topology](https://docs.thalovant.com/concepts/topology/)
- [Add Your Own Skill](https://docs.thalovant.com/manage/add-your-own-skill/)
- [Install Thalovant Voice](https://docs.thalovant.com/manage/install-thalovant-voice/)
- [Manage Skill, Runtime and Hub Updates](https://docs.thalovant.com/manage/manage-updates/)
- [Identity Files](https://docs.thalovant.com/developers/identity-files/)
- [MCP Server](https://docs.thalovant.com/developers/mcp/)
- [MQTT](https://docs.thalovant.com/developers/mqtt/)
- [Operations](https://docs.thalovant.com/developers/operations/)
- [Status Stream](https://docs.thalovant.com/developers/status-stream/)
- [GitOps Commands](https://docs.thalovant.com/developers/gitops/)
- [Release Notes](https://docs.thalovant.com/updates/release-notes/)
- [Known Limits](https://docs.thalovant.com/help/known-limits/)

### Thalovant GitHub repositories

- [thalovant-skillkit — README](https://github.com/thalovant/thalovant-skillkit)
- [thalovant-skillkit — `pyproject.toml`](https://github.com/thalovant/thalovant-skillkit/blob/main/pyproject.toml)
- [thalovant-skillkit — `thalovant_skillkit/artifacts.py`](https://github.com/thalovant/thalovant-skillkit/blob/main/thalovant_skillkit/artifacts.py)
- [thalovant-skillkit — `thalovant_skillkit/checks.py`](https://github.com/thalovant/thalovant-skillkit/blob/main/thalovant_skillkit/checks.py)
- [thalovant-skillkit — `thalovant_skillkit/testing.py`](https://github.com/thalovant/thalovant-skillkit/blob/main/thalovant_skillkit/testing.py)
- [thalovant-skillkit — `thalovant_skillkit/testing_ovos.py`](https://github.com/thalovant/thalovant-skillkit/blob/main/thalovant_skillkit/testing_ovos.py)
- [thalovant-skillkit — `thalovant_skillkit/device.py`](https://github.com/thalovant/thalovant-skillkit/blob/main/thalovant_skillkit/device.py)
- [thalovant-skillkit — `thalovant_skillkit/safety.py`](https://github.com/thalovant/thalovant-skillkit/blob/main/thalovant_skillkit/safety.py)
- [thalovant-skillkit — `thalovant_skillkit/service_auth.py`](https://github.com/thalovant/thalovant-skillkit/blob/main/thalovant_skillkit/service_auth.py)
- [thalovant-skillkit — `AUDIT.md`](https://github.com/thalovant/thalovant-skillkit/blob/main/AUDIT.md)
- [thalovant-skillkit — `MAINTENANCE_REPORT.md`](https://github.com/thalovant/thalovant-skillkit/blob/main/MAINTENANCE_REPORT.md)
- [thalovant-skillkit — performance note](https://github.com/thalovant/thalovant-skillkit/blob/main/docs/performance.md)
- [HiveMind Core](https://github.com/thalovant/HiveMind-core/tree/dev)
- [HiveMind Core — architecture](https://github.com/thalovant/HiveMind-core/blob/dev/docs/architecture.md)
- [HiveMind Core — policy chain](https://github.com/thalovant/HiveMind-core/blob/dev/docs/policy.md)
- [HiveMind Core — protocol](https://github.com/thalovant/HiveMind-core/blob/dev/docs/protocol.md)
- [HiveMind Core — security](https://github.com/thalovant/HiveMind-core/blob/dev/docs/security.md)
- [HiveMind Core — crypto enforcement tests](https://github.com/thalovant/HiveMind-core/blob/dev/tests/test_crypto_enforcement.py)
- [OVOS architecture specifications](https://github.com/thalovant/architecture/tree/dev)
- [OVOS architecture — overview](https://github.com/thalovant/architecture/blob/dev/appendix/overview.md)
- [OVOS architecture — patterns](https://github.com/thalovant/architecture/blob/dev/appendix/patterns.md)
- [OVOS architecture — known gaps](https://github.com/thalovant/architecture/blob/dev/appendix/gaps.md)
- [OVOS architecture — divergences](https://github.com/thalovant/architecture/blob/dev/appendix/divergences.md)
- [OVOS architecture — spec versioning](https://github.com/thalovant/architecture/blob/dev/VERSIONING.md)
- [Python SDK](https://github.com/thalovant/thalovant-python-sdk)
- [Rust SDK](https://github.com/thalovant/thalovant-rust-sdk)
- [Embedded C SDK](https://github.com/thalovant/thalovant-embedded-c)
- [MCP server](https://github.com/thalovant/thalovant-mcp)
- [Home Assistant integration](https://github.com/thalovant/ha-thalovant)
- [OVOS Core fork](https://github.com/thalovant/ovos-core/tree/dev)
- [OVOS Persona](https://github.com/thalovant/ovos-persona/tree/dev)
- [OVOS Bus Client](https://github.com/thalovant/ovos-bus-client/tree/dev)
- [HiveMind Docker repository](https://github.com/thalovant/hivemind-docker/tree/dev) — older/container-oriented reference only
- [Thalovant public repository organisation](https://github.com/thalovant)

### OpenVoiceOS Immutable OS documents and issues

- [`README.md`](https://github.com/j1nx/OS/blob/main/README.md)
- [`ARCHITECTURE.md`](https://github.com/j1nx/OS/blob/main/ARCHITECTURE.md)
- [`DEVELOPMENT.md`](https://github.com/j1nx/OS/blob/main/DEVELOPMENT.md)
- [`ROADMAP.md`](https://github.com/j1nx/OS/blob/main/ROADMAP.md)
- [`SECURITY.md`](https://github.com/j1nx/OS/blob/main/SECURITY.md)
- [`PERFORMANCE.md`](https://github.com/j1nx/OS/blob/main/PERFORMANCE.md)
- [`ENCRYPTION.md`](https://github.com/j1nx/OS/blob/main/ENCRYPTION.md)
- [`TODO/README.md`](https://github.com/j1nx/OS/blob/main/TODO/README.md)
- [`TODO/LAYER2-4-IMPLEMENTATION-RESEARCH.md`](https://github.com/j1nx/OS/blob/main/TODO/LAYER2-4-IMPLEMENTATION-RESEARCH.md)
- [`TODO/SYSTEMD-SERVICE-HARDENING.md`](https://github.com/j1nx/OS/blob/main/TODO/SYSTEMD-SERVICE-HARDENING.md)
- [Issue #1 — WPE Web Runtime](https://github.com/j1nx/OS/issues/1)
- [Issue #2 — Layer 2–4 and image lifecycle](https://github.com/j1nx/OS/issues/2)
- [Issue #3 — Device-bound storage encryption](https://github.com/j1nx/OS/issues/3)
- [Issue #4 — systemd service and extension hardening](https://github.com/j1nx/OS/issues/4)
- [Issue #5 — image, first boot and update chain](https://github.com/j1nx/OS/issues/5)
- [Issue #6 — audio and network audio services](https://github.com/j1nx/OS/issues/6)
- [Issue #7 — first-boot setup wizard](https://github.com/j1nx/OS/issues/7)
- [Issue #9 — HiveMind integration](https://github.com/j1nx/OS/issues/9)
- [Issue #10 — Emkay comparative research](https://github.com/j1nx/OS/issues/10)

---

*End of research report. Approved for publication. Its recommendations do not change the accepted architecture or implementation status of `j1nx/OS`.*