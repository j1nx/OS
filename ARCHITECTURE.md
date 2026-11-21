# OpenVoiceOS OS Architecture

## 1. Architectural intent

OpenVoiceOS OS is a purpose-built Linux operating system for dedicated OpenVoiceOS devices. It provides an immutable, modular and maintainable platform on which the OpenVoiceOS framework and its associated services can operate.

The architecture separates operating-system functionality, shared application runtime dependencies, service-specific software and user-managed application extensions into distinct layers. Each layer has a defined purpose, filesystem ownership and lifecycle.

The system consists of four layers:

- **Layer 1 — Host OS:** The bootable Linux foundation, providing the kernel, systemd, hardware integration and platform services.
- **Layer 2 — OVOS Runtime:** A shared Python runtime, standard library and common native dependencies used by OpenVoiceOS services.
- **Layer 3 — OVOS Service Extensions:** Immutable, service-specific software and dependencies composed with the shared Runtime.
- **Layer 4 — User Application Environment:** User-managed Python virtual environments containing additional skills, plugins and their dependencies, stored within the persistent OVOS user home according to XDG conventions. The intended model provides each OVOS Portable Service with its own virtual-environment overlay for that service's skills or plugins. Where a particular skill or plugin requires dependencies that conflict with those of the shared Runtime, its Portable Service or its service-level virtual environment, it can additionally be given a dedicated virtual environment with independently managed dependencies.

systemd provides the service management and integration framework connecting these layers. It manages the lifecycle, execution environment, resource allocation and security boundaries of the individual services.

Buildroot is responsible for producing the target software and its dependencies. mkosi and systemd-repart compose the resulting system and service images. Immutable software artifacts are kept separate from mutable configuration, application data and user state.

This separation allows the operating system, shared runtime and individual services to remain independently maintainable while providing users with the ability to extend their OpenVoiceOS installation without modifying the immutable system or service images.

## 2. Layered architecture

The OpenVoiceOS OS architecture is organised into four logical layers. Each layer has a distinct responsibility and lifecycle. Together, they provide the platform, shared application runtimes, service implementations and user-managed extensions required by an OpenVoiceOS device.

```text
+------------------------------------------------------------------+
| Layer 4 — User Application Environments                            |
|                                                                  |
| Persistent Python virtual environments under /home/ovos          |
|                                                                  |
|   Per-service environments for skills and plugins                |
|   Optional dedicated environments for individual skills/plugins |
+------------------------------------------------------------------+
                  | Python package and module resolution
                  |
+------------------------------------------------------------------+
| Layer 3 — OVOS Service Components                                  |
|                                                                  |
|   ovos-messagebus     ovos-listener                               |
|   ovos-audio          ovos-media                                  |
|   ovos-core           ovos-phal                                   |
|   ovos-admin-phal     ovos-gui                                    |
|                                                                  |
| Immutable service-specific software, dependencies and units     |
+------------------------------------------------------------------+
                  | Composed with the applicable Layer 2 runtime
                  |
+------------------------------------------------------------------+
| Layer 2 — OVOS Runtime                                             |
|                                                                  |
| Shared Python runtime and common application dependencies        |
|   Python interpreter and standard library                        |
|   Shared Python packages and native libraries                    |
+------------------------------------------------------------------+
                  |
                  +-----------------------------------------------+
                  | Optional GUI runtime                           |
                  v                                                |
+------------------------------------------------------------------+
| Layer 2 — OVOS GUI Runtime (optional)                              |
|                                                                  |
| WPE WebKit and shared GUI / rendering dependencies               |
| Used by GUI-capable applications and services                    |
+------------------------------------------------------------------+
                  |
                  v
+------------------------------------------------------------------+
| Layer 1 — Host OS                                                  |
|                                                                  |
| Linux kernel, systemd, hardware integration and platform services |
| Network, audio, device management, storage and security          |
+------------------------------------------------------------------+
                  |
                  v
             Hardware platform
```

### 2.1 Layer responsibilities

Each layer owns a specific part of the operating environment:

- **Layer 1 — Host OS** owns the physical device, Linux kernel, hardware integration and system-level services. It provides the foundation on which the OVOS Runtime and optional GUI Runtime operate, and manages the lifecycle of their services.
- **Layer 2 — OVOS Runtime** provides the common application runtime used by OVOS services. It contains the Python interpreter, standard library, shared Python packages and common native dependencies.
- **Layer 2 — OVOS GUI Runtime** is an additional, optional runtime for graphical functionality. It provides WPE WebKit and the shared libraries and supporting components required for embedded web rendering and GUI applications. It is kept separate from the regular OVOS Runtime so that headless installations do not need to include the GUI stack.
- **Layer 3 — OVOS Service Components** provide the immutable, service-specific software and dependencies for individual OVOS services. They are composed with the relevant Layer 2 runtime rather than duplicating shared runtime dependencies.
- **Layer 4 — User Application Environments** provide writable Python environments in which users can install and manage skills, plugins and additional dependencies without modifying the immutable Host OS, Runtime or Service Component images.

The intended Layer 3 service set consists of:

- `ovos-messagebus`
- `ovos-listener`
- `ovos-audio`
- `ovos-media`
- `ovos-core`
- `ovos-phal`
- `ovos-admin-phal`
- `ovos-gui`

This list describes the intended service architecture. It does not imply that every component is already implemented or packaged in the current repository. The current Layer 3 implementation provides `ovos-messagebus`; the remaining components are part of the intended service set and will be integrated as their implementations mature.

### 2.2 Runtime composition

Layer 2 provides the base runtime environment for the OVOS service components. The regular OVOS Runtime is deployed as a systemd Portable Service image.

Layer 3 service images add the files required by their corresponding services to the applicable runtime. In the current implementation, the `ovos-messagebus` Layer 3 payload is packaged as a system extension (sysext) and attached to the OVOS Runtime Portable Service. It is therefore not a second, self-contained copy of the complete Python runtime, and it is not attached directly to the Host OS through the host's systemd-sysext mechanism.

The optional OVOS GUI Runtime is a separate Layer 2 runtime for graphical and web-rendering dependencies, including WPE WebKit. GUI-capable Layer 3 components can use this runtime where required. Its optional nature allows the same underlying Host OS and regular OVOS Runtime architecture to support headless devices without carrying the WPE stack.

The packaging and attachment relationship between the GUI Runtime and `ovos-gui` will be finalised as that runtime is implemented. The architectural separation does not require the GUI Runtime to be present on devices or profiles that do not provide a local graphical interface.

### 2.3 User environment composition

Layer 4 is separate from the immutable filesystem composition of Layers 1–3.

Each OVOS Portable Service is intended to have its own Python virtual-environment overlay for its skills or plugins. For example, `ovos-core` has an environment for skills, while `ovos-phal` and `ovos-listener` have environments for their respective plugins.

Where an individual skill or plugin requires dependencies that conflict with packages provided by the shared Runtime, its service component or its service-level environment, it can additionally use a dedicated virtual environment with independently managed dependencies.

These environments participate in Python package and module resolution. They are not filesystem extensions, systemd sysext images or independent security boundaries, and they do not modify the underlying Runtime or Service Component images.

The directory layout, dependency resolution, environment creation and lifecycle of these environments are described in Sections 2.3 and 4.4.

### 2.4 Layer lifecycle and immutability

Layers 1–3 are built and distributed as software artifacts. Their contents are immutable during normal operation and are updated through the operating-system image and component deployment mechanisms.

Layer 4 is mutable user data. Its contents are stored independently of the immutable software images, allowing user-installed skills, plugins and their Python dependencies to be managed without rebuilding or modifying those images.

The optional GUI Runtime has an independent deployment and update lifecycle. Headless devices therefore remain free of WPE and other graphical dependencies.

This separation allows the Host OS, regular Runtime, optional GUI Runtime, individual Service Components and user-managed application environments to evolve according to their respective lifecycles, while maintaining explicit compatibility requirements between them.

## 3. Capability ownership

The architecture follows one governing rule:

> **One authoritative provider per capability, explicit ownership, and no accidental duplicates.**

Each system capability has a clearly defined owner. Other components consume its interfaces without independently managing the same resource or introducing a competing implementation. This avoids conflicting state, ambiguous lifecycle management and unnecessary duplication.

| Capability | Authoritative owner | Ownership boundary |
|---|---|---|
| PID 1 and service lifecycle | systemd | Starts, stops and supervises host services and OVOS Portable Services. |
| Service execution environment | systemd Portable Services | Provides the lifecycle and execution boundary for the OVOS Runtime and its services. |
| Runtime filesystem composition | systemd Portable Services and systemd-sysext | The Runtime is the Portable Service base; service-specific Layer 3 sysext images extend that Runtime. They are not attached to the Host `/usr` by default. |
| Host device discovery | systemd-udev | Discovers devices and exposes device properties. Higher-level platform policy decides how discovered devices are used. |
| Kernel module management | kmod, coordinated by the kernel and systemd | Loads and manages kernel modules; individual OVOS services do not independently own module lifecycle. |
| System logging | systemd-journald | Collects host and service logs, avoiding the need for a second general-purpose system logging daemon. |
| Scheduled system work | systemd timers | Owns system-level scheduled activation rather than introducing independent cron-style schedulers by default. |
| Build-time users and groups | Buildroot users table | Creates deterministic users and groups required in the built image. |
| Runtime users and groups | systemd-sysusers | Creates service identities and groups at system initialization where they are not already provided by the image. |
| Physical network interfaces and Wi-Fi | NetworkManager | Owns physical links, Wi-Fi connections and their configuration. OVOS components may consume its supported APIs. |
| OVOS internal virtual network | systemd-networkd | Owns explicitly assigned OVOS-created virtual links and bridges, separate from the physical interfaces managed by NetworkManager. |
| Wi-Fi authentication | NetworkManager's selected backend | Authentication is managed through NetworkManager and its configured backend, not by a second independent network manager. |
| Bluetooth | BlueZ | Owns Bluetooth controller and protocol management. Audio components consume Bluetooth audio through the audio stack. |
| Audio devices and routing | ALSA, PipeWire and WirePlumber | ALSA provides the kernel-facing device interface; PipeWire manages the media graph and WirePlumber applies session and device policy. OVOS services consume logical audio interfaces. |
| System IPC | D-Bus | Provides host and desktop/system service IPC. It is not a replacement for the OVOS Messagebus. |
| OVOS application IPC | OVOS Messagebus | Provides communication between OVOS application services. It is local to the device by default and is distinct from D-Bus. |
| Core command-line utilities | Selected Buildroot packages, including uutils where compatible | The target image includes only the required utilities. GNU implementations remain available where compatibility requires them. |
| Additional low-level utilities | Selected util-linux and procps-ng packages | Included only where a real system or runtime dependency exists. |
| Shell and scripting | Bash initially; Dash may be evaluated separately | Shell selection is governed by compatibility with the scripts included in the target image. Any change requires an audit of those scripts. |
| Target software and dependencies | Buildroot and br2-external | Produces the target software, toolchain-dependent packages and root filesystem inputs. |
| Image composition | mkosi | Composes the Buildroot outputs and other declared inputs into deployable images. |
| GPT partition layout | systemd-repart | Defines and provisions the disk partition layout according to the image and first-boot contracts. |
| Bootable kernel artifact | UKI tooling and systemd-boot | The UKI combines the kernel, initrd and boot metadata into the signed boot artifact selected by the boot manager. |
| Versioned artifact updates | systemd-sysupdate | Installs versioned Host, Runtime and service artifacts according to their declared transfer components. Activation and health validation remain separate responsibilities. |
| Runtime service packaging | systemd Portable Services | Provides the Portable Service image and service lifecycle integration for the OVOS Runtime. |
| Layer 3 service additions | systemd-sysext, attached to the OVOS Runtime | Adds immutable service-specific files to the Runtime filesystem. This is distinct from attaching extensions to the Host OS. |
| Independently managed configuration additions | systemd-confext, where adopted | Provides configuration extensions without modifying the immutable base configuration; adoption is determined separately for each configuration domain. |
| Secondary OS and compatibility workloads | systemd-nspawn | Available for explicitly justified container use cases; it is not the normal packaging boundary for OVOS daemons. |

### 3.1 Network ownership domains

NetworkManager and `systemd-networkd` have deliberately separate ownership domains:

- NetworkManager owns physical network interfaces, including Ethernet and Wi-Fi, and manages their connectivity and configuration.
- `systemd-networkd` owns only explicitly assigned OVOS-created internal virtual links and bridges used by portable workloads.

Each interface belongs to one manager. Link creation, addressing, routing, DHCP and DNS responsibilities are assigned explicitly within each network domain. OVOS services that need physical network configuration use the NetworkManager interface rather than configuring physical devices directly.

Network ranges are expressed in CIDR notation. The internal OVOS network is allocated from the private `172.16.0.0/12` range. The current implementation configures the `ovos0` bridge as `172.31.255.1/24`; this is an implementation detail within that broader address-space allocation, not a claim that every deployment must use the same subnet. Physical networks commonly use `192.168.0.0/16`, but that range is not guaranteed to be non-conflicting in the field. Final subnet allocation, collision detection and configurable overrides remain part of the network design.

### 3.2 System IPC and OVOS application IPC

D-Bus and the OVOS Messagebus serve distinct purposes:

- D-Bus is the system IPC mechanism used by system services and platform components, including interactions with NetworkManager and other host services.
- The OVOS Messagebus is the application-level communication mechanism used by OVOS services to exchange OVOS messages and events.

The OVOS Messagebus is neither a replacement for D-Bus nor a general-purpose proxy for Host administration. Access to privileged host capabilities remains mediated by the owning host service and its defined API. Conversely, OVOS application services should not introduce a second, competing application messagebus when the OVOS Messagebus is the designated communication layer.

### 3.3 Service and capability boundaries

An OVOS service may consume capabilities owned by another component, but it does not thereby become the owner of those capabilities. For example, an OVOS audio service can request playback or capture through the audio interfaces, while PipeWire and WirePlumber remain responsible for the audio graph and session policy. Similarly, an OVOS network-related PHAL plugin may request or inspect network configuration through NetworkManager, but it does not take ownership of the physical network interface.

This ownership model also applies to graphical services. WPE and the optional OVOS GUI Runtime provide rendering capabilities; an OVOS GUI application consumes those capabilities but does not become responsible for managing the Host OS display stack or the lifecycle of the WPE runtime itself.

---

## 4. Filesystem model

The filesystem architecture separates immutable operating-system software from persistent configuration, application state and user data.

The principal filesystem ownership model is:

| Path | Purpose | Lifecycle |
|---|---|---|
| `/usr` | Immutable operating-system and application software | Updated through versioned image artifacts |
| `/etc` | Machine-specific system configuration | Persistent and managed independently of immutable `/usr` |
| `/var` | Persistent system and application state | Writable; implemented as a Btrfs subvolume within the root filesystem |
| `/home` | Persistent user data and user-managed application environments | Writable; separate Btrfs filesystem |
| `/run` | Runtime state, sockets and transient data | Volatile; recreated during boot |
| `/boot` | Boot artifacts, including UKIs | Managed by the boot and update lifecycle |
| `/efi` | EFI System Partition and firmware boot files | Managed by the boot image lifecycle |
| `/run/ovos_seed` | Read-only access to the OVOS seed partition when mounted | Used for bootstrap and component installation |

### 4.1 Immutable system filesystem

The production target uses an immutable `/usr` filesystem.

The Host OS `/usr` is built by Buildroot and composed by mkosi as an EROFS filesystem protected by dm-verity. The filesystem is mounted read-only and its integrity is verified against the corresponding Verity metadata and trusted root hash.

Runtime and service software are distributed as separate image artifacts rather than being installed by modifying the Host OS `/usr`.

The OVOS Runtime is a separate systemd Portable Service image. Layer 3 service components extend the Runtime through the applicable system extension mechanism. This keeps the Host OS, shared Runtime and individual service software independently replaceable.

### 4.2 Configuration and factory defaults

`/etc` contains machine-specific configuration and is persistent across normal software updates.

The immutable Host image provides factory defaults under `/usr/share/factory`. On first boot, systemd tmpfiles rules populate the required configuration and user-home structure from these factory defaults.

Factory content is a source for initial configuration, not the location for ongoing machine-specific state. Changes made during operation belong in the appropriate persistent configuration or state directory.

Immutable factory defaults remain separate from writable machine-specific configuration. Updates to `/usr` therefore leave existing configuration intact.

### 4.3 Persistent system state

The persistent root filesystem is Btrfs. It contains `/etc` and the `/var` Btrfs subvolume.

`/var` stores mutable system state, including installed Portable Service and extension artifacts, system-managed data and service state that must survive reboots.

The current image layout defines a separate persistent root partition and creates `/var` as a Btrfs subvolume within that filesystem. `/var` is therefore not a separate GPT partition or an independently formatted filesystem.

Versioned Runtime and service artifacts are managed through the systemd update and Portable Service mechanisms. Their installation and activation lifecycle must remain separate from the immutable Host `/usr` lifecycle.

### 4.4 Persistent user data

`/home` is a separate persistent Btrfs filesystem.

The `ovos` system user has `/home/ovos` as its home directory. The factory home tree provides the initial directory structure, including the configuration, local share and cache directories used by XDG-compatible applications.

User-managed skills, plugins and their Python virtual environments belong in this persistent user space. They must not be installed into immutable Host, Runtime or Service Extension filesystems.

The home filesystem is also the persistence boundary for Layer 4. Its contents must remain available independently of updates to the Host OS, Runtime and service images.

### 4.5 Boot and seed partitions

The boot layout separates firmware and EFI boot files from the immutable Host `/usr` and persistent system state.

The EFI System Partition contains the Raspberry Pi firmware and EFI boot chain. XBOOTLDR provides the location for systemd-boot UKIs and their versioned lifecycle.

The dedicated `OVOS-SEED` partition provides a separate storage location for bootstrap and component artifacts. When available and validated, it is mounted read-only at `/run/ovos_seed` for installation workflows.

The seed partition is distinct from the persistent `/var` state and from the boot partitions. It must not become a general-purpose writable data store.

The exact seed acquisition, population and recovery lifecycle is defined by the image and update architecture.

### 4.6 Volatile runtime filesystem

`/run` contains volatile runtime data such as sockets, PID files, transient service state and mount points.

Its contents are recreated during boot and must not be used for data that needs to survive a reboot.

Configuration, persistent state, cache and user data reside in their respective persistent locations; `/run` is reserved for volatile runtime data.

### 4.7 Data-at-rest encryption

The target storage architecture uses separate LUKS2 encryption boundaries for persistent root storage and `/home`.

The intended protection boundaries are:

- **Root:** encrypts the persistent root filesystem, including `/etc` and the `/var` subvolume.
- **Home:** independently encrypts persistent user data, including Layer 4 environments, skills and plugins.

This design keeps user data independently protected from the system state stored on the root filesystem.

However, unattended device-specific unlock, recovery and provisioning have not yet passed the required acceptance tests against the EDK2, UEFI and UKI boot chain. Root and home LUKS2 encryption must therefore be treated as a target architecture, not as an implemented production capability.

No generic image, immutable factory defaults, ESP or tracked build-time configuration may contain device-specific secrets or persistent encryption credentials.

Persistent swap must also not expose plaintext application or user data. The current development design uses an ephemeral encrypted swap mapping with a per-boot random key; this is distinct from persistent LUKS2 storage encryption.

The detailed encryption design and acceptance requirements are maintained in the data-at-rest encryption documentation.

### 4.8 Filesystem compression policy

Compression is selected per filesystem and artifact according to its access pattern and performance requirements. There is no blanket compression policy applied to every filesystem.

The current immutable `/usr` baseline uses EROFS with Zstandard compression. Alternative codecs, including LZ4 and LZ4HC, remain candidates for measurement against the actual target storage and workload.

The persistent Btrfs filesystems require separate evaluation:

- Root and `/var` workloads should be measured for startup behaviour, small-file access and service-state activity.
- `/home` should be evaluated for mixed user data, application environments and storage efficiency.

The initrd, kernel, update artifacts and zswap have different performance characteristics and must be evaluated independently.

Final codec and compression-level choices must be based on measurements on the target hardware with the production filesystem, storage medium and integrity-verification configuration. The detailed comparison and benchmark requirements are maintained in `COMPRESSION.md`.

## 5. Buildroot to mkosi contract

Buildroot is authoritative for producing target software and its dependencies. mkosi and systemd-repart consume the resulting artifacts and compose them into the final runtime, service and Host OS images.

The boundary between these tools is deliberate:

- **Buildroot** produces target binaries, libraries, Python packages, filesystem trees, kernel artifacts and the required build-host tools.
- **mkosi** assembles those artifacts into systemd-compatible images, applies the image layout and validation policy, and produces the distributable image artifacts.
- **systemd-repart** defines and creates the GPT partition layout for disk images.
- **systemd-sysupdate** manages the installation of versioned image artifacts on the target system.

mkosi is not an alternative target package builder. It must not silently replace Buildroot-produced target binaries or libraries with separately built equivalents.

### 5.1 Build pipeline

The build pipeline consists of three Buildroot build streams, followed by image composition:

```text
                         Buildroot source
                      (pinned submodule commit)
                                |
                +---------------+----------------+
                |               |                |
                v               v                v
          Layer 1 Host    Layer 2 Runtime   Layer 3 Services
          rpi4_defconfig  ovos_runtime      per-service config
                |         _defconfig              |
                |               |                |
                v               v               v
          Host rootfs     Runtime rootfs     Layer 3 package
          kernel/boot     runtime manifests  build and payload
          host tools      and ABI metadata   staging
                |               |                |
                +---------------+----------------+
                                |
                                v
                              mkosi
                                |
                +---------------+----------------+
                |               |                |
                v               v                v
             Host disk     OVOS Runtime     Service extensions
             image         Portable image   sysext images
                |               |                |
                +---------------+----------------+
                                |
                                v
                        systemd-repart /
                        systemd-sysupdate
```

Each Buildroot stream has its own output directory and configuration. Layer 2 and Layer 3 share selected build artifacts and package metadata, but their generated software payloads remain separately identifiable.

### 5.2 Layer 1 — Host OS build output

Layer 1 uses the Host Buildroot configuration, currently `rpi4_defconfig`, and produces the bootable Host OS software tree.

Its output includes:

- The Host root filesystem archive (`images/rootfs.tar`).
- The Linux kernel and associated build artifacts.
- Raspberry Pi boot and device-tree artifacts.
- Build-host tools required by the image composition process, including mkosi and its supporting utilities.

The Host mkosi image configuration consumes the Buildroot root filesystem archive through `BaseTrees`. Kernel, boot, device-tree, seed-staging and other required inputs are supplied through their respective additional tree and artifact definitions.

mkosi then composes the Host disk image, including the configured boot, `/usr`, Verity and persistent storage partition definitions.

The Host Buildroot output is therefore both a target software artifact source and the source of the host-side tools used to assemble the final image.

### 5.3 Layer 2 — OVOS Runtime build output

Layer 2 is built independently from the Host OS, using `ovos_runtime_defconfig`.

Its Buildroot output is stored separately under:

```text
buildroot.output/runtime/
```

The principal image input is:

```text
buildroot.output/runtime/images/rootfs.tar
```

This archive contains the shared OVOS application runtime, including the target Python interpreter, standard library, common Python packages and native dependencies.

The Runtime is not a complete bootable Linux system. It does not provide its own kernel or PID 1. Its filesystem layout is prepared for use as a systemd Portable Service base.

The Runtime post-build script establishes the required Portable Service filesystem structure and generates Runtime-specific `os-release` metadata, including the Runtime version, architecture and `SYSEXT_LEVEL`.

After the Buildroot build, the project generates three Runtime manifests:

- `packages.json` — Buildroot package inventory and build identity.
- `usr-files.json` — filesystem inventory and file metadata for the Runtime `/usr` tree.
- `runtime-abi.json` — Runtime ABI information, including architecture, glibc, Python version, Python SOABI and inspected ELF dependencies.

Manifest generation uses the Python interpreter from the Layer 2 Buildroot `HOST_DIR`. This is a build-host tool and must not be confused with the Python interpreter installed in the target Runtime.

The manifests provide build-time evidence and input for compatibility analysis. Their presence does not imply that all ABI or application compatibility tests have passed on physical target hardware.

The Runtime root filesystem archive is consumed by the Runtime mkosi definition, which produces a systemd Portable Service image with signed Verity validation.

Any additional Layer 2 runtime, such as the optional OVOS GUI Runtime, must follow the same principle: a separately configured and identifiable Buildroot output, its own runtime metadata and an independently composed image. It must not be silently merged into the regular OVOS Runtime.

### 5.4 Layer 3 — Service-specific Buildroot output

Each Layer 3 service is built against the Layer 2 Runtime rather than as an independent copy of the complete software stack.

Every service has its own Buildroot configuration fragment and output workspace. The Layer 3 build process applies the service-specific configuration on top of the Layer 2 configuration and uses OverlayFS views of the Layer 2 build, per-package and host directories.

This approach allows Buildroot to reuse the common Runtime build results while preserving separate writable state for each service build.

The Layer 3 build process uses Buildroot's per-package directories (PPD) to identify package ownership and installed files.

The resulting service payload is assembled by comparing the target packages selected by the Layer 3 configuration with those already present in Layer 2. Only the Layer 3-specific package files are staged into the service payload. Runtime packages are not copied again.

The payload stager uses package ownership lists to determine which files belong to each package. Python package `RECORD` metadata is checked and regenerated for the staged payload so that the resulting distribution metadata reflects the files actually included in the service image.

Additional service files, such as systemd unit files, and the system extension release metadata are declared separately in the service's mkosi payload manifest.

For example, the current Messagebus payload definition is located at:

```text
mkosi.images/ovos-messagebus/payload.json
```

The generated Layer 3 payload is a `/usr`-only filesystem delta stored under:

```text
buildroot.output/portables/_payloads/<image-id>/rootfs/
```

The Buildroot portable identity, mkosi image identity and image version are kept separate. This allows Buildroot configuration names, distributable image names and release versions to evolve independently.

The current implementation demonstrates this contract with `ovos-messagebus`; the same model provides the build and packaging pattern for the remaining Layer 3 services.

### 5.5 mkosi image composition

mkosi consumes the Buildroot-produced filesystem artifacts and turns them into systemd-compatible image formats.

The current image definitions establish two different image roles:

| Artifact | mkosi format | Input | Purpose |
|---|---|---|---|
| Host OS | `disk` | Layer 1 rootfs and boot/kernel artifacts | Complete bootable operating-system disk image |
| OVOS Runtime | `portable` | Layer 2 Runtime rootfs archive | Shared Portable Service base |
| OVOS service component | `sysext` | Staged Layer 3 `/usr` payload | Immutable service-specific Runtime extension |

The Runtime image is built from the Layer 2 `rootfs.tar` as a systemd Portable Service image.

A Layer 3 service image is built from its staged payload as a system extension image. It is attached to the applicable Runtime environment and does not become an independent Portable Service merely because it is distributed as a `.raw` image.

The current Runtime and Messagebus image definitions both request signed Verity validation. The Host disk image has its own Secure Boot and Verity configuration. These image-integrity mechanisms are separate parts of the overall boot and runtime trust chain.

Image identity, version, output format, Runtime relationship and systemd-sysupdate component identity are declared in the mkosi image configuration. They must remain explicit and consistent throughout the build and deployment process.

### 5.6 Artifact staging and image discovery

The mkosi subimage build process stages the generated image artifacts for later installation.

The post-output staging hook:

1. Validates the generated image and its expected identity and version.
2. Copies the image into the build output's seed-staging directory.
3. Generates the corresponding systemd-sysupdate transfer definition under the Host image's additional files.
4. Defines the target location and retention policy for the installed image.

The Host image includes the staged artifacts in the dedicated `OVOS-SEED` partition.

The multi-image build helper discovers image definitions under `mkosi.images` and validates their declared formats, identifiers, versions and Runtime relationships. It also generates the Host-side attachment configuration for service extensions associated with a Portable Service Runtime.

This keeps image discovery and attachment configuration driven by the individual image definitions rather than by a second manually maintained list of service images.

The image staging mechanism does not itself establish that an image is compatible with every installed Runtime or that a service is healthy after activation. Those are separate update and runtime validation responsibilities.

### 5.7 Build identity and artifact provenance

Every distributable artifact must be traceable to the exact inputs used to produce it.

At minimum, the build and release record must identify:

- The exact Buildroot submodule commit.
- The Buildroot defconfig and effective `.config` used for the build.
- The target architecture and CPU baseline.
- The selected toolchain and relevant compiler versions.
- The package inventory and versions.
- The generated filesystem inventory and hashes.
- The Runtime ABI metadata where applicable.
- The mkosi image ID, version, format and configuration.
- The Verity and signing policy applied to the image.
- The final artifact size and cryptographic digest.

The generated Runtime manifests provide part of this evidence today. Build-time inspection and target-side acceptance testing must remain distinguishable. A successful Buildroot or mkosi build is not, by itself, proof that an artifact boots correctly or that its consumers are compatible on the target device.

Release artifacts must be validated as a coherent set of inputs and outputs. In particular, a Layer 3 extension must declare and satisfy the Runtime compatibility contract against which it was built.

### 5.8 Build contract invariants

Buildroot is the authoritative producer of target binaries, libraries and Python packages. mkosi composes and validates those artifacts without rebuilding or substituting target software. Layer 1, Layer 2 and each Layer 3 service retain separate Buildroot output and configuration state, while Layer 3 reuses Layer 2 build results and stages only the service-specific payload.

Each service payload contains only the files needed to extend its Runtime; shared Runtime packages are not duplicated. Every distributable image has an explicit identity, version, output format and update component. Integrity requirements are applied independently to Host, Runtime and service-extension images, and build metadata records the source revisions, configuration and tool versions used to produce each artifact.

A successful image build is evidence that the build process completed, not that the resulting system has passed target acceptance. Boot, ABI, service and hardware validation remain distinct stages. Together, these boundaries keep software production, filesystem staging, image composition and deployment separate while preserving traceability between them.

## 6. Boot architecture

The OpenVoiceOS OS uses a UEFI-based boot architecture on the Raspberry Pi 4. The boot process separates platform firmware, UEFI firmware, bootloader, kernel and early userspace responsibilities.

The intended boot chain is:

```text
+--------------------------------------+
| Raspberry Pi platform firmware       |
|                                      |
| start4x.elf / fixup4x.dat             |
| config.txt and board firmware files |
+--------------------------------------+
                  |
                  v
+--------------------------------------+
| EDK2 UEFI                             |
|                                      |
| RPI_EFI.fd                            |
| ARM64 UEFI platform firmware         |
+--------------------------------------+
                  |
                  v
+--------------------------------------+
| systemd-boot                          |
|                                      |
| UEFI boot manager                    |
| Discovers and selects UKI entries    |
+--------------------------------------+
                  |
                  v
+--------------------------------------+
| Unified Kernel Image (UKI)            |
|                                      |
| Linux kernel                         |
| Initrd                               |
| Kernel command line                  |
| Associated boot metadata             |
+--------------------------------------+
                  |
                  v
+--------------------------------------+
| Linux kernel                          |
|                                      |
| Hardware initialization              |
| Device-tree and driver initialization|
+--------------------------------------+
                  |
                  v
+--------------------------------------+
| systemd initrd                        |
|                                      |
| Early userspace and storage setup    |
| Verity and filesystem activation     |
| Transition to the Host OS            |
+--------------------------------------+
                  |
                  v
+--------------------------------------+
| systemd PID 1 — Host OS               |
|                                      |
| Host services and platform lifecycle|
+--------------------------------------+
                  |
                  v
+--------------------------------------+
| OVOS platform initialization          |
|                                      |
| Runtime and service activation       |
+--------------------------------------+
```

### 6.1 Raspberry Pi platform firmware

The Raspberry Pi firmware is responsible for the initial hardware boot and for handing execution over to the UEFI firmware.

The firmware artifacts are supplied through the Buildroot Raspberry Pi firmware integration. The board-specific `config.txt` configures the ARM64 boot environment and selects `RPI_EFI.fd` as the ARM stub.

The current configuration uses, among other settings:

- ARM 64-bit mode.
- Generic Interrupt Controller support.
- UART support.
- The EDK2 firmware image as the ARM stub.
- The board-specific Raspberry Pi 4 firmware files and device-tree overlays.

Buildroot's post-build process stages the Raspberry Pi firmware files and board configuration into the Host image input tree. mkosi places these files on the EFI System Partition.

The Raspberry Pi firmware remains a separate component from EDK2 and the Linux kernel. Its version and provenance must be traceable to the corresponding Host image build.

### 6.2 EDK2 UEFI firmware

EDK2 provides the UEFI environment used by the operating system bootloader.

The project currently builds the Raspberry Pi 4 EDK2 platform through the Buildroot integration. The generated `RPI_EFI.fd` artifact is staged alongside the Raspberry Pi firmware and selected by `config.txt`.

Where required by the platform firmware, TF-A / BL31 is consumed as a qualified upstream artifact. Building and maintaining this component directly from source is a separate reproducibility milestone.

EDK2 is responsible for providing the UEFI services and firmware interfaces required by systemd-boot. The Linux kernel and OVOS userspace do not replace or directly manage this firmware stage.

The integrity and authentication of the complete firmware-to-UEFI handoff must be validated separately from the Secure Boot verification of the operating-system UKI. The presence of a signed UKI alone does not establish that every earlier firmware stage is authenticated.

### 6.3 systemd-boot

systemd-boot is the UEFI boot manager.

It discovers bootable Unified Kernel Images and provides the handoff from UEFI firmware to the selected operating-system kernel.

The project explicitly selects the systemd-boot Buildroot package rather than relying on an undocumented dependency or an incidental bootloader installation.

The boot architecture separates the two firmware-readable boot partitions:

- **ESP:** contains the Raspberry Pi firmware, EDK2 handoff artifacts and the minimal EFI boot chain, including the UEFI boot manager.
- **XBOOTLDR:** provides the dedicated location for UKI files and their versioned boot lifecycle.

The current repart configuration defines a 512 MiB FAT EFI System Partition and a 512 MiB FAT XBOOTLDR partition. Both use a firmware-readable filesystem and are intended to reside on the same device.

UKI files are placed below `EFI/Linux` on XBOOTLDR. This keeps operating-system kernel images separate from the Raspberry Pi firmware files.

The final bootloader discovery, entry selection and boot-counting behaviour must be validated against the exact EDK2 and systemd-boot versions used by the project.

### 6.4 Unified Kernel Image

The Unified Kernel Image combines the kernel and the required early-boot payload into a single bootable EFI artifact.

The UKI is generated during mkosi image composition from the Buildroot-produced kernel and the corresponding initrd inputs.

The principal kernel inputs are staged by the Buildroot post-image process:

- The ARM64 Linux kernel image.
- The complete matching kernel module tree.
- The Raspberry Pi 4 BCM2711 device-tree files.

The post-image process determines the kernel version from the finalized Buildroot root filesystem archive and verifies that the corresponding module tree contains its `modules.dep` metadata. The kernel image is staged as `vmlinuz` in the matching module directory.

The BCM2711 device-tree files are staged alongside the kernel module tree and supplied to mkosi through the configured device-tree selection.

The resulting UKI contains the kernel, initrd, configured kernel command line and associated boot metadata required by the platform.

The Host mkosi configuration requests Secure Boot signing. The resulting UKI is therefore intended to be authenticated by the UEFI Secure Boot implementation before execution.

The exact UKI content, signing identity, embedded command line and artifact hashes must be recorded and verified as part of release validation.

### 6.5 Kernel and initrd

The Linux kernel is built by Buildroot from the project's selected Raspberry Pi Linux source revision and kernel configuration.

The Host mkosi configuration requests a default initrd and enables a separate kernel-modules initrd.

The initrd configuration is based on the Host Buildroot root filesystem, but removes software that is not required during early boot. This includes development tooling, Python, NetworkManager, PipeWire, WirePlumber and other application or platform components that are unnecessary before the Host OS is mounted.

Kernel modules are supplied through the separate kernel-modules initrd mechanism. This keeps the base initrd independent of a duplicated kernel module tree.

The initrd is responsible for the early userspace operations required to prepare the Host filesystem and transfer control to the normal system environment. Its responsibilities include the required storage discovery, filesystem and integrity activation, and the transition to the persistent Host root.

The initrd must remain small, predictable and independent of the OVOS application runtime. It must not require Python, the OVOS Messagebus or normal OVOS services to complete the boot process.

### 6.6 Kernel command line and filesystem handoff

The Host image configures the kernel command line through mkosi.

The current command line includes:

```text
root=dissect
mount.usr=dissect
rw
audit=0
psi=1
systemd.firstboot=headless
systemd.ssh_auto=no
systemd.ssh_listen=[::]:22
systemd.imds=0
dm_verity.require_signatures=1
systemd.verity_usr_options=root-hash-signature=auto
rd.systemd.mask=dbus.socket
rd.systemd.mask=dbus.service
```

The `root=dissect` and `mount.usr=dissect` parameters use systemd's image-discovery and filesystem-mounting mechanisms to locate the persistent root and immutable `/usr` payload.

The immutable Host `/usr` is provided as an EROFS filesystem protected by dm-verity. The signed Verity metadata and configured kernel command line are intended to ensure that the expected filesystem is mounted and its integrity is checked during early boot.

The persistent root filesystem provides writable machine state, including `/etc` and `/var`. The separate `/home` filesystem is managed according to the persistent-storage architecture.

The exact interaction between the selected systemd version, partition discovery, Verity root hashes, signature metadata and the UKI must pass target-level acceptance testing. In particular, the UKI and the selected `/usr` slot must refer to the matching release artifact.

### 6.7 Boot artifact ownership

The ownership of the individual boot components is deliberately separated:

| Component | Responsible subsystem | Artifact source |
|---|---|---|
| Raspberry Pi firmware | Buildroot Raspberry Pi firmware integration | Buildroot firmware package |
| Raspberry Pi board configuration | Project board configuration | `buildroot.external/board/raspberrypi/rpi4/` |
| EDK2 UEFI | Buildroot EDK2 integration | Project-selected RPi4 EDK2 build |
| TF-A / BL31 | Qualified platform firmware input where required | Upstream artifact; source-build milestone remains |
| systemd-boot | Buildroot systemd integration | Explicit systemd-boot package |
| Linux kernel | Buildroot Linux kernel integration | Project-selected Raspberry Pi Linux revision |
| Kernel modules | Buildroot Linux kernel installation | Matching kernel module tree |
| Device trees | Buildroot kernel build | BCM2711 device-tree artifacts |
| Initrd | mkosi and systemd initrd composition | Host Buildroot root filesystem and kernel module inputs |
| UKI | mkosi | Kernel, initrd and configured boot metadata |
| Disk and boot partitions | mkosi and systemd-repart | Project partition definitions |

Boot components are built from the documented source inputs or identified explicitly as qualified external dependencies. Untracked artifacts copied from external release archives are not part of the reproducible boot chain.

### 6.8 Boot validation and acceptance

The project has observed the complete prototype boot sequence from Raspberry Pi firmware through EDK2, systemd-boot, UKI and Linux to systemd PID 1 and a usable login target.

A newer PREEMPT_RT kernel candidate has also been built and booted in QEMU. These results demonstrate that the selected architecture is viable, but do not constitute production acceptance.

Production acceptance covers the complete artifact set, from firmware and kernel through initrd and UKI. It includes reproducible builds from the documented source revisions, recorded hashes and provenance, and inspection of the generated UKI and kernel-modules initrd. The EDK2-to-systemd-boot handoff, UKI discovery and Secure Boot signature validation are verified on the target platform.

Acceptance also verifies that the signed UKI references the matching immutable `/usr` Verity metadata and that the generated GPT image discovers and mounts the root and `/usr` filesystems as designed. Repeated cold boots on physical Raspberry Pi 4 hardware and validation of the selected PREEMPT_RT kernel complete the target-level checks. Production readiness depends on the complete chain passing these checks as one system.

## 7. Initrd contract

The initrd is a temporary early-userspace environment used to prepare the Host OS during boot. It provides the minimal systemd-based environment required for storage discovery, filesystem preparation and the transition to the normal Host operating system.

It is generated separately from the Host root filesystem and embedded in the Unified Kernel Image.

### 7.1 Initrd composition

The initrd is built by mkosi using the Layer 1 Buildroot root filesystem as its base. The `mkosi.initrd.conf` configuration removes software that is not required during early boot, including Python, development tools, NetworkManager, PipeWire, WirePlumber and graphical components.

Kernel modules are supplied through a separate kernel-modules initrd. This keeps the base initrd independent of a duplicated kernel module tree while ensuring that the required modules correspond to the same Buildroot kernel build.

The initrd remains minimal and independent of the OVOS application Runtime. OVOS services, skills, plugins and user-managed environments belong to later boot stages.

### 7.2 Early boot and storage preparation

The initrd provides the environment for systemd to discover and prepare the Host storage layout.

The boot configuration uses systemd's `root=dissect` and `mount.usr=dissect` mechanisms to locate the persistent root and immutable Host `/usr`. The latter is protected by dm-verity and must be validated before the normal Host environment relies on it.

During first boot, systemd-repart is intended to create the additional partitions defined by the Host's `/usr/lib/repart.d` configuration. This includes the additional A/B `/usr` and Verity slots, persistent Btrfs root filesystem and separate `/home` filesystem. The `/var` directory is created as a Btrfs subvolume within persistent root.

The factory-image partition definitions and first-boot repartitioning definitions have separate responsibilities. Existing factory partitions must be preserved while missing persistent partitions are created. The exact first-boot ordering and filesystem handoff remain subject to validation against the generated image and pinned systemd version.

### 7.3 Transition to the Host OS

Once the required filesystems are prepared and mounted, systemd transitions from the initrd to the normal Host operating system.

The initrd-specific D-Bus masks in the kernel command line (`rd.systemd.mask=dbus.socket` and `rd.systemd.mask=dbus.service`) apply only to the early-boot environment. Normal Host D-Bus functionality remains available after the transition.

Normal platform services, first-boot initialization, network and audio services, OVOS Runtime activation and Portable Service installation belong to the Host OS lifecycle, not to the initrd.

In particular, mounting `OVOS-SEED` and installing its available artifacts through systemd-sysupdate are Host responsibilities.

## 8. Persistent state and machine identity

Persistent state is separated from the immutable Host software. The persistent root filesystem contains `/etc` and `/var`, while `/home` is provided as a separate Btrfs filesystem.

### 8.1 Persistent state

The persistent root filesystem uses Btrfs, with `/var` implemented as a subvolume within that filesystem. `/var` is not a separate GPT partition, filesystem or machine-ID-derived DDI.

The `/var` subvolume contains mutable system state, including Host state and the persistent storage used by Runtime and Portable Service installations. The separate `/home` filesystem holds user data.

This layout keeps persistent configuration and state independent of the immutable Host `/usr`, while retaining a single root storage boundary for `/etc` and `/var`.

### 8.2 Machine identity

Each installed device has its own persistent machine identity, stored in `/etc/machine-id`. The generic factory image does not provide a shared machine identity. The identity is established during first boot and retained across subsequent boots and system updates.

The initrd and Host OS share this identity across the boot transition. The intended systemd integration uses an explicit environment or credential handoff, allowing the Host to adopt the initrd-generated identity when no persistent machine ID exists yet. An already established Host identity remains authoritative.

This follows the machine-ID lifecycle discussed in [systemd issue #36789](https://github.com/systemd/systemd/issues/36789). The issue describes a separate `/var` partition scenario; OVOS uses a Btrfs `/var` subvolume, but the initrd-to-Host identity handoff remains relevant.

### 8.3 First-boot lifecycle

During first boot, `systemd-repart` provisions the persistent root and separate `/home` filesystem according to the Host partition definitions. First-boot setup creates the `/var` Btrfs subvolume and establishes the persistent machine identity.

Subsequent boots reuse the existing filesystems and machine identity. The same identity remains in place during Host A/B updates and slot transitions; updating the immutable `/usr` does not recreate persistent state.

Cloning, factory reset and device reprovisioning have distinct identity semantics. A clone created before provisioning establishes its own identity on first boot. A provisioned device retains its identity during normal operation; a factory reset follows the device reprovisioning lifecycle rather than treating every reboot as a new installation.

The first-boot storage and identity lifecycle is an implementation and validation gate. In particular, initrd-to-Host handoff, interrupted first boot, repartitioning idempotence, cloning and factory-reset behaviour have not yet received full production acceptance.

## 9. OVOS Runtime architecture

The OVOS Runtime is a separately built target environment that provides the shared userspace for OVOS Portable Services. It is not a second bootable operating system and is not a Host `systemd-sysext`.

Layer 2 provides the Python runtime, standard library, glibc and shared native dependencies required by OVOS services. Layer 3 supplies the individual service applications and only the additional dependencies that are not already provided by a compatible Runtime.

### 9.1 Runtime boundary

The Runtime has its own filesystem root and userspace. A library available in the Host `/usr` is not automatically available inside a Portable Service root. Consequently, the Runtime contains the complete userspace dependency base required by the services running within it.

Layer 1 remains a minimal Host environment and does not acquire Python or application-level dependencies to simplify Runtime packaging. The primary dependency-sharing boundary is between Layer 2 and Layer 3.

The Runtime is built independently from the Host, using the same Buildroot source and `br2-external` tree but its own configuration and output directory. Buildroot remains authoritative for producing the target software.

### 9.2 Runtime composition

The Runtime contains the shared components required by multiple OVOS services:

- Python interpreter and standard library;
- glibc and the dynamic loader;
- shared native libraries and common runtime dependencies;
- the filesystem structure and metadata required by a Portable Service root.

It does not contain a kernel, bootloader, Host hardware stack, PID 1 or individual service applications. Build-time tools remain part of the Buildroot build environment rather than the target Runtime.

The Runtime provides its own operating-system identity metadata, including the architecture and compatibility level used when composing service extensions. Product versioning and Runtime ABI compatibility are separate concerns: a product update does not necessarily imply an incompatible Runtime ABI.

### 9.3 Portable Service composition

Layer 2 is the base image for Layer 3 Portable Services. At activation, systemd composes the Runtime base with the corresponding service extension to provide the service's effective root filesystem.

```text
Layer 2 — OVOS Runtime
  Python / glibc / shared native dependencies
                 |
                 |
                 v
Layer 3 — Service extension
  service application / unit / additional dependencies
                 |
                 v
       Composed Portable Service
```

The Runtime base provides the Portable Service operating-system identity and shared userspace. It does not contain an individual service unit. Each Layer 3 extension provides its own service application, service unit, assets and extension-release metadata identifying its compatibility with the Runtime.

This composition uses systemd Portable Service extension images. It is distinct from `systemd-sysext`, which extends the Host userspace and does not provide files inside the separate Portable Service root.

### 9.4 Runtime ABI and manifests

The Runtime defines the userspace ABI against which Layer 3 extensions are built. This includes the target architecture, libc and dynamic loader, Python version and SOABI, shared-library dependencies and relevant native binary requirements.

Build outputs include machine-readable manifests describing the Runtime packages, filesystem contents and ABI. These provide the basis for determining which dependencies are already supplied by Layer 2 and which must be included in a Layer 3 extension.

The manifests also record build and artifact provenance, allowing a service payload to be associated with the Runtime configuration against which it was produced. Compatibility is determined by the declared Runtime ABI and extension metadata, rather than by assuming that matching product version numbers are sufficient.

The Runtime ABI and Portable Service composition are architectural contracts. Their complete compatibility enforcement and validation against the pinned systemd implementation remain part of the integration and acceptance work.

## 10. Portable Services

Systemd Portable Services are the primary packaging and execution model for OVOS daemons. Each service is delivered as an independently versioned extension image and composed with the shared Layer 2 Runtime when activated.

This gives services independent build, update and lifecycle boundaries while avoiding duplication of the common Python runtime and native dependencies.

### 10.1 Service image composition

A Layer 3 service image contains the service application, its systemd unit, service-specific assets and dependencies not already provided by the compatible Layer 2 Runtime.

The service image is an additive `/usr` payload. It does not carry a second Python runtime or duplicate shared libraries that are already part of the Runtime ABI.

The current build pipeline stages package-owned files from Buildroot's per-package directories. An explicit payload manifest identifies the packages and additional files that belong to the service image. Package ownership is used to determine which files may be included; dependency closure is not copied implicitly.

The resulting payload is composed with the Runtime through systemd Portable Service extension support. Although the Layer 3 artifact uses the `sysext` image format, its extension scope is the Portable Service root, not the Host `/usr`.

### 10.2 Service identity and compatibility

Each service image has its own image identity and version, independent of the Buildroot portable identifier used during staging.

Its extension-release metadata identifies the OVOS Runtime family, target architecture, compatibility level and Portable Service scope. The Runtime and service extension must agree on the compatibility metadata required by the pinned systemd implementation.

Compatibility metadata establishes whether an image is suitable for composition. It does not establish artifact authenticity, prove the complete Runtime ABI or replace image-integrity verification.

### 10.3 Service lifecycle and state

Each Portable Service is managed through systemd and has an explicit service unit defining its startup, shutdown, restart and resource behaviour.

Service code and immutable assets remain part of the extension image. Mutable state is kept outside the image in explicitly assigned persistent or volatile locations. This separates service updates from application data and allows an updated image to replace the previous version without treating service state as part of the software payload.

The service unit defines the service identity, required capabilities, filesystem access, device access, IPC and network permissions. Access to Host resources is granted deliberately rather than inherited as unrestricted access to the Host environment.

### 10.4 Security boundary

Portable Services are systemd-managed processes with a distinct root filesystem and service-level sandboxing. They are not fully isolated containers: the effective security boundary is determined by the service unit, namespaces, filesystem view, granted devices, capabilities, IPC access and other Host resources made available to the process.

Every production service therefore has an explicit, reviewed hardening policy. Ordinary services use an unprivileged identity and a restrictive baseline. Hardware-facing services receive only the device and scheduling permissions required for their assigned role.

The `trusted` Portable Service profile is not a production default. Exceptions to the normal sandboxing policy are specific to a service and justified by a demonstrated functional requirement.

Detailed unit directives, compatibility constraints and acceptance tests are maintained in [`TODO/SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md).

### 10.5 Service and application boundaries

OVOS daemons, skills, plugins, models and firmware have different lifecycle and trust requirements. They are not mechanically bundled into every service image.

Portable Services provide the execution boundary for independently managed daemons. Layer 4 skills and plugins remain application-level artefacts with their own distribution and dependency model; they do not become separate Portable Services merely by being packaged independently.

The initial service implementation establishes the messagebus as the first Layer 3 example. The remaining OVOS services follow the same packaging model, with service-specific dependencies and resource permissions.

## 11. Hardware abstraction

The hardware architecture separates physical devices from the capabilities exposed to OVOS. Linux device nodes and enumeration order are implementation details; OVOS services consume stable logical hardware roles.

**Implementation status:** The hardware abstraction described in this chapter is a target architecture. It has not yet been implemented. Hardware profiles, schema and profile versioning, device detection, logical role resolution, readiness reporting and the compatibility matrix remain design-level elements.

The abstraction follows this model:

```text
Physical hardware
       |
       v
Linux device and driver
       |
       v
Hardware detection
       |
       v
Platform profile
       |
       v
Logical hardware roles
       |
       v
OVOS capabilities and services
```

### 11.1 Hardware profiles

A hardware profile describes the capabilities of a device platform and binds detected hardware to stable logical roles. Profiles use a versioned, machine-readable schema and support platform-specific definitions without requiring application services to understand board-specific hardware details.

Profile identification prefers an explicit deployment or profile identifier, followed by board and model information, device-tree compatible strings, DMI/SMBIOS where applicable, and PCI or USB identifiers. A documented generic fallback handles hardware without a dedicated profile.

Hardware profiles are not identified through device enumeration order. Paths such as `/dev/snd/card0`, `/dev/video0` or ALSA identifiers such as `hw:0,0` are not stable platform identifiers.

### 11.2 Logical hardware roles

Profiles expose stable logical identifiers for hardware capabilities, for example:

- `ovos.audio.input.primary`
- `ovos.audio.input.wakeword`
- `ovos.audio.output.primary`
- `ovos.bluetooth.audio`
- `ovos.camera.primary`
- `ovos.display.primary`

These roles remain stable across changes in physical device enumeration and hardware hotplug. OVOS services consume the logical role rather than binding directly to a Linux device node or backend-specific object path.

### 11.3 Profile ownership and runtime state

Hardware profile data has distinct ownership according to its lifecycle:

- `/usr/lib/ovos/hardware/` contains shipped, immutable platform profiles.
- `/etc/ovos/hardware/` contains administrator-provided overrides.
- `/var/lib/ovos/hardware/` contains persistent device-specific hardware state.
- `/run/ovos/hardware/` contains volatile detection and readiness information.

Profile inheritance uses explicit deltas rather than copying complete profile definitions. The schema version is independent of individual profile-data versions, allowing profile data to evolve without silently changing the schema contract.

Hardware readiness is represented explicitly through states such as `ABSENT`, `PRESENT`, `INITIALISING`, `READY`, `DEGRADED` and `FAILED`. This allows services to distinguish unavailable hardware from hardware that is still initialising or operating with reduced capability.

Early initrd discovery is limited to hardware required for boot. Broader hardware discovery and profile application belong to the normal Host runtime.

### 11.4 Capability ownership

The hardware abstraction exposes capabilities without replacing the services that own the underlying hardware domains.

NetworkManager owns physical network interfaces, WirePlumber manages audio-device policy through PipeWire, and BlueZ owns Bluetooth functionality. OVOS consumes the resulting capabilities through their supported interfaces rather than maintaining competing device-management logic.

Hardware-facing Portable Services receive access to the specific devices and capabilities required by their assigned roles. The platform profile provides the mapping needed to keep that access consistent across supported hardware variants.

A machine-readable hardware compatibility matrix records the supported platform, kernel, audio, network, Bluetooth and profile combinations. Platform support is established through testing of those combinations rather than inferred from successful boot alone.

## 12. Audio architecture

The audio architecture provides a system-wide audio service for OVOS. Hardware-specific devices are discovered and mapped to logical audio roles, while PipeWire and WirePlumber manage the audio graph independently of individual OVOS services.

The intended audio path is:

```text
Physical audio hardware
        |
        v
Linux kernel driver / ALSA
        |
        v
udev device discovery
        |
        v
PipeWire
        |
        v
WirePlumber
        |
        v
Logical audio roles
        |
        v
OVOS services
```

### 12.1 Audio ownership

ALSA provides the kernel-facing device interface. PipeWire owns the userspace audio graph, and WirePlumber manages device discovery, routing and policy within that graph.

OVOS services consume audio through PipeWire interfaces rather than managing ALSA devices directly. This separates application logic from hardware enumeration, device numbering and backend-specific details.

The PulseAudio-compatible PipeWire protocol provides compatibility for applications using the PulseAudio client interface. The native PipeWire interface remains available for clients that use it directly.

### 12.2 System-wide audio service

The audio stack runs as a system-wide service rather than as an individual user session. A dedicated unprivileged `pipewire` identity owns the PipeWire daemon. Access to the audio runtime directory and its native and PulseAudio-compatible sockets is controlled through Unix permissions and the `audio` group.

The system-wide model provides a consistent audio endpoint for OVOS services running under different service identities, including Portable Services. Their access is granted explicitly through the shared runtime and socket permissions.

Per-user PipeWire, PipeWire-Pulse and WirePlumber services are masked at runtime to prevent competing audio graphs from being started by user sessions.

### 12.3 Machine-profile activation

Audio availability is selected through the machine profile:

- `audio` activates `ovos-audio.target`, which starts the PipeWire and WirePlumber stack.
- `chat-only` leaves the system audio stack inactive.

The profile selection is owned by the Host systemd integration. Audio activation is therefore a platform decision rather than an implicit dependency of an individual OVOS service.

This also allows hardware configurations without audio capabilities to retain the same base operating system and Runtime architecture without running unnecessary audio services.

### 12.4 Hardware integration and real-time behaviour

Hardware profiles map physical audio devices to the logical roles defined by the hardware abstraction architecture. OVOS services use those roles instead of ALSA card numbers or device-node enumeration.

The initial voice-hardware work includes the XMOS XVF3510 microphone processor and TAS5805M amplifier. Their I2S/TDM integration has specific operating constraints, including 48 kHz, 32-bit samples and a two-slot configuration.

PipeWire processing threads require carefully scoped real-time scheduling permissions. Ordinary OVOS daemons retain the restrictive scheduling policy; audio components receive only the permissions justified by their actual processing requirements. Device access is similarly restricted to the hardware needed by each service.

Bluetooth audio and additional hardware integrations remain separate capabilities. They are enabled only when their device discovery, permissions, routing and recovery behaviour have been defined and validated.

## 13. Service boundaries

OVOS functionality is divided into independently managed services. Each service has a defined responsibility, runtime identity, communication interface and resource boundary. systemd owns process lifecycle, supervision and the enforcement of service-level isolation.

The service architecture follows this dependency model:

```text
                 OVOS messagebus
                       |
          +------------+------------+
          |            |            |
          v            v            v
        Core        Listener       Audio
          |
          +------------+------------+
                       |
              +--------+--------+
              |                 |
              v                 v
             GUI               PHAL
                                |
                         Hardware access
```

This is a logical service relationship rather than a mandatory startup sequence. Dependencies are expressed through explicit service relationships and readiness conditions.

### 13.1 Independent service processes

The principal OVOS components run as independently supervised services:

- **Messagebus:** local application communication and event distribution.
- **Core:** central OVOS application orchestration and skill execution.
- **Listener:** wake-word detection and audio input processing.
- **Audio:** audio playback and related audio operations.
- **PHAL:** platform and hardware abstraction interfaces.
- **GUI:** graphical user interface and presentation.
- **Media:** media-related functionality.
- **Admin PHAL:** administrative operations during the transition to a dedicated privileged broker.

Each service has its own systemd unit and dedicated service identity. Its runtime environment, filesystem access, devices, capabilities, network access and resource limits are defined according to its responsibilities.

The messagebus is local-only by default. It provides application IPC, not a general-purpose administrative interface or a remotely accessible privilege escalation mechanism.

### 13.2 Process and trust boundaries

A separate process provides a meaningful boundary for lifecycle management and systemd-enforced restrictions. It does not automatically isolate code loaded into that process.

In particular, Python skills and plugins loaded in-process inherit the privileges and accessible resources of their parent service. This applies to `ovos-core` and PHAL implementations that load plugins within their own process.

Consequently, service isolation and plugin trust are separate architectural concerns. Untrusted or independently privileged components require a separate process boundary and an explicitly defined communication interface.

### 13.3 Privilege separation and PHAL administration

Normal OVOS services operate under dedicated non-root identities. Hardware-facing services receive only the device access and capabilities required for their assigned roles.

Administrative operations are separated from ordinary application messaging. The transitional privileged PHAL administration process is not the final security boundary.

The target architecture uses a minimal privileged broker with a narrow, explicitly defined operation interface. Authentication and authorisation are local to that interface, and the broker performs only the operations required by approved callers. It is not exposed as a broadly privileged endpoint on the OVOS messagebus.

### 13.4 Dependencies and failure handling

Service dependencies describe actual functional requirements rather than simply mirroring the complete OVOS component hierarchy.

A service starts when its required dependencies are available. Optional capabilities may become available later or remain unavailable without preventing unrelated services from operating.

Failure handling is service-specific. A messagebus failure, for example, affects dependent OVOS communication without requiring an indiscriminate restart of every system service. Restart policies, readiness checks, recovery behaviour and escalation are defined for each service according to its role.

This keeps failures contained and allows the appliance to retain unrelated functionality when an individual service becomes unavailable.

### 13.5 Service hardening

systemd applies service-specific restrictions to the process boundary. The ordinary service baseline uses dedicated non-root identities, restricted filesystem access, limited capabilities, explicit writable state and restricted device and network access.

Hardware and real-time services receive narrowly scoped exceptions where their functions require them. Audio and listener scheduling permissions, for example, are evaluated separately from ordinary daemon permissions.

Portable Service images provide the packaging and filesystem boundary, while the effective systemd unit configuration defines the actual process restrictions. Neither image separation nor a Portable Service profile alone is treated as complete isolation.

The detailed hardening model, per-service policy and acceptance criteria are maintained in `TODO/SYSTEMD-SERVICE-HARDENING.md` and `SECURITY.md`.

## 14. Updates and rollback

The update architecture is image-based and transactional. System components are distributed as immutable, versioned artifacts. An update is installed alongside the currently active version, validated and activated as a separate operation. The previous known-good version remains available until the new version has passed its health checks.

### 14.1 Host updates

The Host operating system uses an A/B update model for its immutable `/usr` filesystem and boot artifacts.

A Host release consists of a Unified Kernel Image (UKI), its matching immutable `/usr` image and the corresponding dm-verity data. These artifacts form one release cohort and share a common release identity. The UKI contains the Verity root hash that binds it to the matching `/usr` image.

The factory image provides the initial populated A slot. First-boot partition provisioning creates the corresponding inactive B slots. Subsequent updates write the new release into the inactive slot set, leaving the currently active release intact.

The UKI and its matching `/usr` and Verity artifacts are installed as one update generation. Boot selection and boot counting are handled by systemd-boot. The previous known-good generation remains intact while the new generation is installed and validated.

The ESP contains the firmware and EFI boot chain. XBOOTLDR contains the versioned UKIs and their boot-selection metadata. The immutable `/usr` images and Verity data reside in their dedicated GPT partitions.

### 14.2 Runtime and service updates

The Layer 2 Runtime and Layer 3 Portable Service images have independent version identities and update lifecycles. They are installed as separate components under the persistent `/var` hierarchy.

The Runtime provides the shared execution environment for service extensions. A Runtime update can therefore affect multiple services, while an individual Portable Service update affects its own service image.

Artifact installation and activation are separate operations. `systemd-sysupdate` provides the installation and version-retention mechanism. An OVOS update coordinator manages the selection and activation of compatible Runtime and service versions.

A new combination is activated only after its compatibility requirements have been checked. The previously active combination remains available so that a failed activation can be reversed without rebuilding or replacing the Host operating system.

Host, Runtime and service artifacts retain their own version namespaces. Their independent release cycles are not collapsed into a single common version merely because they are installed on the same device.

### 14.3 Activation and health validation

Successful installation does not establish that an update is operational. Health validation is performed after activation and evaluates the resulting system state.

For Host updates, the booted UKI and its matching `/usr` image are treated as one generation. The OVOS boot-health check validates that the system has reached an operational state before the boot is marked successful through systemd's boot-counting mechanism.

A failed health check leaves the new boot generation unconfirmed. The system then follows a controlled recovery path that allows systemd-boot to select the previous known-good generation.

Runtime and Portable Service updates use their own activation and health-validation lifecycle. A service that fails to start or becomes unhealthy does not invalidate an otherwise healthy Host release. Recovery and rollback operate at the scope of the component that was updated.

### 14.4 Artifact integrity and recovery

Update artifacts are verified before they become active. The integrity chain combines artifact digests, authenticated release metadata, signed boot artifacts and dm-verity protection for immutable filesystem content.

Remote `systemd-sysupdate` sources use signed checksum manifests and digest verification. Local seed sources require an equivalent independent verification step before local transfers are allowed; local files are not implicitly authenticated by the remote-source verification mechanism.

The `OVOS-SEED` partition is reserved for bootstrap artifacts, but its trusted acquisition and population path remains a separate implementation requirement. Bootstrap installation is independent of the immutable Host `/usr`, ESP and XBOOTLDR.

Recovery retains the ability to return to a previously validated Host generation and to restore a previously active Runtime/service combination. Factory reset, seed replacement and recovery-media procedures remain separate lifecycle concerns.

## 15. Trust architecture

The OVOS trust architecture establishes a chain of trust from controlled source inputs to the running system and its independently distributed components. Each stage provides a distinct integrity or authenticity guarantee. No single signature or verification mechanism is treated as proof of trust for the entire system.

The trust chain is:

```text
source revisions and dependency locks
              |
              v
controlled and reproducible build inputs
              |
              v
Buildroot artifacts, SBOM and build provenance
              |
              v
mkosi image composition and release manifests
              |
              v
immutable EROFS payloads and dm-verity metadata
              |
              v
signed UKI and authenticated boot artifacts
              |
              v
UEFI Secure Boot
              |
              v
verified Host operating system
              |
              v
independently verified Runtime and service artifacts
              |
              v
systemd-managed service boundaries
```

Each transition establishes a specific trust relationship. A trusted bootloader does not automatically authenticate separately stored Runtime images, and a signed service image does not establish that its source or build process was trustworthy.

### 15.1 Boot trust and filesystem integrity

UEFI Secure Boot establishes trust in the executable boot chain. The firmware validates the EFI boot components, and the selected signed Unified Kernel Image (UKI) provides the authenticated kernel, initrd and embedded boot configuration.

The UKI and immutable Host `/usr` form a single release cohort. The UKI contains the expected `usrhash=` value, binding the booted system to the corresponding dm-verity-protected EROFS payload. The selected `/usr` partition and its Verity metadata are drawn from the same release generation.

Secure Boot and dm-verity provide complementary guarantees:

- Secure Boot authenticates the boot artifacts and establishes which UKI is allowed to execute.
- dm-verity verifies the integrity of the immutable filesystem content while it is read.
- The signed UKI binds the booted kernel and initrd to the expected immutable Host filesystem.

The Host A/B update mechanism preserves this relationship by installing the UKI, matching `/usr` payload and corresponding Verity artifacts as one release cohort. A mismatched combination is not a valid boot generation.

### 15.2 Runtime and extension artifact trust

The Layer 2 Runtime and Layer 3 Portable Service images are independently distributed artifacts. They are not authenticated merely because the Host booted through Secure Boot.

Each artifact therefore has its own release identity, digest, metadata and integrity verification. The release metadata binds the artifact to its declared architecture, image type, compatibility information and provenance.

The Runtime and service extension relationship is checked separately from artifact authenticity. Runtime compatibility metadata, Python ABI information, ELF requirements and systemd `extension-release` matching describe whether components can be composed. They do not establish that an artifact is authentic or that its contents have not been modified.

The same distinction applies to Layer 4 skill and plugin artifacts. Their distribution and activation follow a controlled artifact lifecycle. A signature or version identifier does not provide process isolation; the execution boundary remains determined by the service architecture described in the preceding chapters.

Host sysext and confext images are trusted Host artifacts rather than isolation boundaries. A sysext can add executable code to the Host filesystem, while a confext can change effective system configuration. Their integrity, compatibility, provenance and activation policy therefore belong to the Host trust domain.

### 15.3 Build and supply-chain trust

The build pipeline is part of the trusted computing base. Its output is only as trustworthy as the source material, dependencies, toolchain and build environment used to produce it.

Buildroot and mkosi provide the controlled build and image-composition stages. The release process records the source revisions, dependency locks, source hashes, compiler and tool versions, build configuration and resulting artifact identities.

The release evidence includes:

- Software Bill of Materials (SBOM) for the distributed artifacts.
- Build provenance linking artifacts to their source revisions and build environment.
- Package, filesystem and ABI manifests for the Runtime and service layers.
- Artifact digests and release metadata for Host, Runtime and individual service images.
- Compatibility information identifying the Runtime ABI expected by each service extension.

The build pipeline checks layer composition for unexpected file overlaps, replacements and dependency substitutions. Intentional overlaps require an explicit, reviewable exception. The resulting manifests describe the actual artifacts rather than relying exclusively on declared package dependencies.

Reproducible build inputs and retained provenance make releases independently inspectable. They do not, by themselves, guarantee bit-for-bit reproducibility or prove that the build infrastructure has not been compromised.

### 15.4 Signing authority and key separation

Signing establishes authenticity only when the signing key and its custody are trusted. The OVOS release architecture therefore distinguishes the cryptographic roles used throughout the system.

The relevant roles include Secure Boot trust anchors, UKI signing, dm-verity root-hash signing, release-manifest signing and any future TPM policy signing. Per-device storage-unlock credentials and recovery keys belong to a separate device-provisioning trust domain.

These roles have different security consequences and are not interchangeable. In particular, device-specific secrets and recovery credentials do not belong in generic factory images, source control, public release manifests or ordinary build logs.

The production release process requires controlled signing authority, auditable access, key backup and recovery, rotation and revocation procedures. Build execution and release signing are separate trust responsibilities; an ordinary build environment must not automatically acquire unrestricted release-signing authority.

### 15.5 Rollback, version trust and recovery

Artifact authenticity and update eligibility are separate decisions. A correctly signed older release can still contain a known vulnerability.

A/B boot fallback preserves availability by retaining a previously validated generation. It does not constitute an anti-rollback policy. The release architecture therefore distinguishes recovery to a known-good generation from the policy that determines which signed versions remain eligible for installation and activation.

Release metadata and the update coordinator provide the basis for checking artifact identity, compatibility and version policy before activation. The final security policy must define how vulnerable versions are retired, how recovery exceptions are authorized and how those rules interact with offline recovery.

The trust chain must remain usable during recovery. A recovery path is not trusted merely because it can restore an image; the artifacts and signing authorities used by that path require the same integrity and authenticity guarantees as normal releases.

### 15.6 Measured boot and attestation

TPM2 measured boot and remote attestation provide an additional way to record and evaluate the state of the boot process. They extend the trust model but do not replace Secure Boot, signed boot artifacts or dm-verity.

Their production role is deferred until the basic Secure Boot and Verity chain has been implemented and validated on the target hardware. PCR selection, event-log interpretation, attestation policy and any integration with device provisioning are separate design and validation tasks.

Measured boot and attestation are also independent of the mechanism used to unlock encrypted persistent storage. A TPM-based unlock policy, where supported, belongs to the storage-encryption architecture and must not be inferred from the presence of measured boot.

### 15.7 Implementation status

The trust architecture is defined at the design level, but the complete production trust chain has not yet been demonstrated on the target device.

The remaining implementation and acceptance work includes the end-to-end Secure Boot and signed UKI path, the matching Host `/usr` and Verity verification, authenticated Runtime and Portable Service artifacts, release-signing key lifecycle, SBOM and provenance generation, and enforcement of anti-rollback policy.

Until these elements have been validated together, the architecture describes the intended trust model rather than an established production security guarantee.
