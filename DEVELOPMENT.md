# OpenVoiceOS OS — Development and Build Guide

This document describes how the OpenVoiceOS OS repository turns its source tree and build configuration into the Host disk image and the associated Runtime and Portable Service images. It follows the implemented build flow in execution order, explains the purpose of each stage, identifies the files that implement it, and documents the Makefile targets used to run it.

The repository's architecture and intended system behaviour are described separately in [`ARCHITECTURE.md`](ARCHITECTURE.md). Project progress and outstanding acceptance work belong in [`ROADMAP.md`](ROADMAP.md). This guide focuses on the build implementation: what happens, where it happens, why it happens, and which artifacts are passed to the next stage.

> **Implementation reference:** the Makefile and scripts in the repository are authoritative. Where an older README or comment describes behaviour that differs from the executable code, this guide follows the current implementation. In particular, `mkosi.images/README.md` contains payload-manifest guidance that predates the current payload stager and should not be treated as its schema specification.

---

## 1. Purpose and Scope

The build system has three main responsibilities:

1. Build the minimal Layer 1 Host operating system with Buildroot.
2. Build the shared Layer 2 OVOS Runtime and the Layer 3 Portable Service payloads with separate Buildroot configurations and output areas.
3. Compose the resulting artifacts into mkosi images, including the bootable Host disk image and the Runtime and service images installed by the Host.

Buildroot is the authoritative builder for target software. mkosi consumes the Buildroot outputs and performs image composition, initrd/UKI integration, partitioning and image validation. The top-level Makefile coordinates these tools; helper scripts implement operations that are too involved or stateful to express safely as Make recipes.

The guide covers the current Raspberry Pi 4 / BCM2711 / AArch64 build path. Some configuration files contain provisions for other boards or architectures, but their presence does not mean that the complete end-to-end image flow is currently validated for those targets.

The guide distinguishes between:

- **Build inputs:** source files, configuration fragments, package recipes, patches and image declarations maintained in the repository or its submodules.
- **Intermediate outputs:** Buildroot output trees, OverlayFS workspaces, manifests and staged files consumed by later stages.
- **Final artifacts:** the Host disk image and the Runtime and Portable Service images produced by mkosi.

All commands shown below are intended to run inside the project builder container unless explicitly stated otherwise. The normal entry point is `./scripts/enter.sh`.

## 2. Repository Structure and Build Inputs

The repository separates upstream Buildroot, the OpenVoiceOS Buildroot external tree, mkosi image definitions and build orchestration.

### 2.1 Top-level build files

| Path | Purpose |
|---|---|
| `Makefile` | Main command interface and dependency orchestration. |
| `Dockerfile` | Defines the Debian-based build container and its build tools. |
| `scripts/enter.sh` | Builds and starts the project container, prepares ARM64 binfmt support and mounts the repository and cache. |
| `scripts/entry.sh` | Starts the container's Docker daemon and runs the requested command as the invoking host UID/GID. |
| `.gitmodules` | Pins the Buildroot source as a Git submodule. |
| `buildroot.external/` | OpenVoiceOS Buildroot external tree (`br2-external`). |
| `mkosi.conf` and `mkosi.conf.d/` | Shared mkosi settings and the Host disk / Runtime Portable profiles. |
| `mkosi.images/` | Declarative definitions for independently built mkosi subimages. |
| `mkosi.hooks/` | Multi-image orchestration and validation helpers. |
| `mkosi.repart/` | systemd-repart partition definitions used by the Host disk build. |
| `mkosi.sysupdate/` | Host-side systemd-sysupdate transfer definitions for Host artifacts. |
| `mkosi.initrd.conf` | Configuration for the reduced early-userspace initrd. |
| `mkosi.host.extra/` | Additional Host filesystem content, including generated transfer definitions and Portable Service attachment configuration. |

### 2.2 Buildroot and br2-external

`buildroot/` is the Buildroot source tree checked out at the revision recorded by the Git submodule. The project relies on a local Buildroot change that adds the `OVOS_SKIP_HOST_FINALIZE` switch. The Layer 3 helper checks for this switch before proceeding; a Buildroot revision without the required change is rejected.

`buildroot.external/` supplies OpenVoiceOS-specific configuration and packages. Its principal directories are:

- `configs/`: Layer 1 and Layer 2 defconfigs, plus the per-portable Layer 3 configuration fragments under `configs/portables/`.
- `board/`: board-specific metadata, boot configuration and kernel fragments.
- `kernel/`: shared kernel configuration fragments.
- `overlays/host/`: files installed into the Layer 1 Host root filesystem.
- `overlays/runtime/`: files installed into the Layer 2 Runtime root filesystem.
- `overlays/portables/`: persistent per-portable OverlayFS workspace support and documentation.
- `package/`: OpenVoiceOS package recipes, hashes and Kconfig definitions.
- `patches/`: patches applied to selected Buildroot packages.
- `scripts/`: post-build, post-image, Runtime manifest, Layer 3 build, payload staging and cleanup scripts.
- `tests/`: unit tests for the orchestration, payload staging and cleanup helpers.

`Config.in` exposes the external packages to Buildroot's configuration system. `external.mk` includes the package makefiles and adds the project's Linux configuration check and kernel certificate-staging hook. A package is available to a defconfig only when it is exposed through this external tree and selected by the relevant configuration.

### 2.3 Configuration inputs

The current primary configuration inputs are:

| Configuration | Role |
|---|---|
| `buildroot.external/configs/rpi4_defconfig` | Layer 1 Host configuration for Raspberry Pi 4. |
| `buildroot.external/configs/ovos_runtime_defconfig` | Layer 2 shared Runtime configuration. |
| `buildroot.external/configs/portables/ovos_messagebus_defconfig` | Layer 3 configuration fragment for the MessageBus portable. |
| `buildroot.external/board/raspberrypi/rpi4/` | Raspberry Pi 4 board metadata and configuration. |
| `buildroot.external/kernel/*.config` | Shared kernel configuration fragments. |
| `buildroot.external/board/raspberrypi/rpi4/kernel/` | Raspberry Pi 4-specific kernel fragments. |

The Layer 3 defconfig is a fragment, not a complete independent configuration. It is merged on top of the Layer 2 `.config` so that the portable is built against the same Runtime configuration and package baseline.

### 2.4 mkosi image inputs

`mkosi.images/` contains one directory per declared subimage. Each image directory has its own `mkosi.conf`; version information is supplied by `mkosi.version` when it is not set directly in the configuration. A Layer 3 image can additionally declare its Buildroot portable ID, payload-staging script and payload manifest through `[Build] Environment` entries.

The image ID, image version, Buildroot portable ID and systemd-sysupdate component are separate identifiers. They have different roles and must not be assumed to be interchangeable.

## 3. Build Environment and Container

The build is normally run in a container to provide a controlled set of host tools and to avoid requiring the full build toolchain on the developer's workstation.

### 3.1 Starting the builder

From the repository root, run:

```sh
./scripts/enter.sh
```

To execute a command directly:

```sh
./scripts/enter.sh make help
./scripts/enter.sh make image
```

`scripts/enter.sh` performs the following operations in order:

1. Records the invoking user's UID and GID and rejects execution as root.
2. Creates `buildroot.build/`, which is mounted into the container as `/cache`.
3. Builds the local container image from `Dockerfile` and tags it `ovos:local`.
4. Initializes the Buildroot submodule when `buildroot/Makefile` is not present.
5. Ensures a loop device is available when the host provides `losetup` but `/dev/loop0` is absent.
6. Checks whether the ARM64 `qemu-aarch64` binfmt handler is registered. If not, it invokes `tonistiigi/binfmt` to register ARM64 support and verifies the result.
7. Starts the container with the repository mounted at `/build`, the cache mounted at `/cache`, and the invoking UID/GID passed into the container.

The container is started privileged because the build flow needs operations such as loop-device access and OverlayFS mounts. The repository is mounted at `/build`, so generated build outputs remain in the working tree rather than being hidden inside the container's writable layer.

### 3.2 Container image

The `Dockerfile` starts from Debian Trixie. It installs Docker Engine, Buildroot build dependencies, Python, QEMU tools, ARM64 user-mode emulation support, firmware utilities, `rsync`, `skopeo`, and other host-side tools used by the build scripts and mkosi.

The container includes `scripts/entry.sh` as its entry point. The script starts `dockerd` with the `vfs` storage driver, creates a matching group and user for the invoking host UID/GID, grants that user passwordless sudo inside the container, and adjusts cache ownership. It then runs the requested command as that user. When no command is supplied, it starts a shell.

The container's Docker daemon is used by the build environment itself; it is distinct from the outer Docker invocation in `scripts/enter.sh`.

### 3.3 ARM64 execution support

The build host may be x86-64 while Buildroot produces AArch64 target binaries. `binfmt_misc` and QEMU user-mode emulation allow the host to execute supported ARM64 build tools transparently when required. This does not change the target architecture: the Buildroot toolchain still cross-compiles for AArch64.

### 3.4 Build caches

The build uses several independent caches:

- `buildroot.downloads/`: Buildroot source downloads, shared by the Layer 1 and Layer 2 configurations.
- `buildroot.ccache/`: compiler cache shared by Buildroot configurations when enabled.
- `buildroot.build/`: host-side Docker cache mounted at `/cache`.
- Buildroot output directories: compiled package trees, host tools, target roots and intermediate build state.

The clean targets deliberately preserve downloads, compiler caches, Docker cache and source files. Removing a Buildroot output is therefore not the same as removing all downloaded or cached build inputs.

## 4. Makefile Orchestration and Output Layout

The top-level `Makefile` is the public interface for the build. It selects the appropriate Buildroot output directory, invokes helper scripts and sequences the image stages.

### 4.1 Core path variables

| Variable | Default | Meaning |
|---|---|---|
| `BUILDDIR` | Current repository directory | Root used to resolve source and output paths. |
| `BUILDROOT` | `$(BUILDDIR)/buildroot` | Buildroot source tree. |
| `BUILDROOT_EXTERNAL` | `$(BUILDDIR)/buildroot.external` | OpenVoiceOS br2-external tree. |
| `DEFCONFIG_DIR` | `buildroot.external/configs` | Main defconfig directory. |
| `LAYER1_OUTPUT` | `buildroot.output` | Layer 1 Buildroot `O=` directory and common output root. |
| `LAYER2_OUTPUT` | `buildroot.output/runtime` | Layer 2 Buildroot `O=` directory. |
| `PORTABLES_OUTPUT` | `buildroot.output/portables` | Layer 3 portable outputs and workspaces. |
| `LOG_DIR` | `buildroot.output/logs` | Build logs. |
| `MKOSI_OUTPUT` | `mkosi.output` | mkosi-generated images and split artifacts. |
| `HOST_IMAGE` | `mkosi.output/openvoiceos_1.raw` | Expected Host disk image. |
| `LAYER2_JOBS` | Detected CPU count | Parallel job count for Runtime and portable builds. |
| `O` | `LAYER1_OUTPUT` unless supplied | Generic Buildroot output override. |
| `PORTABLE` | Not set | Buildroot portable ID for `layer3-build`. |
| `IMAGE` | Not set | mkosi subimage directory name, or portable selector for scoped clean. |
| `LAYER3_RECONFIGURE` | `0` | Selects the configuration-only Layer 3 helper mode when explicitly requested. |

The Makefile uses a single Layer 1 output root and nests the Runtime output below it. Layer 3 has a separate Buildroot output per portable below `buildroot.output/portables/`, plus a separate OverlayFS workspace for each portable.

### 4.2 Buildroot output mapping

The output roots have distinct purposes:

```text
buildroot.output/
├── .config                         Layer 1 Buildroot configuration
├── build/                          Layer 1 package build directories
├── host/                           Layer 1 host tools
├── staging/                        Layer 1 staging sysroot
├── target/                          Layer 1 target root filesystem
├── images/                          Layer 1 rootfs archive and staged kernel inputs
├── logs/                            Build logs
├── runtime/                         Layer 2 Buildroot output
│   ├── .config
│   ├── build/
│   ├── host/
│   ├── per-package/
│   ├── staging/
│   ├── target/
│   ├── images/rootfs.tar
│   ├── packages.json
│   ├── usr-files.json
│   └── runtime-abi.json
└── portables/
    ├── <portable-slug>/              Layer 3 Buildroot O= output
    ├── _overlay-workspaces/
    │   └── <portable-slug>/           Persistent OverlayFS upper/work/merged directories
    └── _payloads/
        └── <image-id>/rootfs/         Staged /usr-only image payload

mkosi.output/                         mkosi images and split artifacts
```

This is a conceptual layout; individual Buildroot output trees contain additional generated files and compatibility symlinks. `mkosi.output/` is deliberately separate from the Buildroot output root.

### 4.3 Default Make behaviour and generic Buildroot targets

A plain invocation of:

```sh
make
```

preserves the historical behaviour and invokes Buildroot's default target using `O=$(O)` and the OpenVoiceOS external tree. It does **not** build the complete distribution image. Its output is logged to `buildroot.output/logs/buildroot_output.txt` by default.

The Makefile also forwards targets that it does not define to Buildroot through `.DEFAULT`. For example, a Buildroot target can be invoked as:

```sh
make <buildroot-target>
```

`make buildroot-help` displays Buildroot's target list. Defconfig helper targets are generated from the `*_defconfig` files directly under `buildroot.external/configs/`. For example, `make rpi4-config` applies `rpi4_defconfig`, and `make ovos_runtime-config` applies `ovos_runtime_defconfig`. The portable fragments under `configs/portables/` are handled by the dedicated Layer 3 helper rather than these top-level generated targets.

The generic `ovos_runtime` target is specially mapped to `LAYER2_OUTPUT`; other generic Buildroot targets use `O`.

### 4.4 Serial orchestration

The Makefile declares `.NOTPARALLEL.`. The top-level build orchestration is therefore intentionally serialized. Layer 2 and Layer 3 package builds still use their own parallel job settings, but the independent image layers are not allowed to race each other through shared output trees.

## 5. Layer 1 — Host Configuration and Build

Layer 1 is the minimal Host operating system. It provides the kernel, boot-related userspace, system services and host-side tools required by mkosi. The Host is built independently from the OVOS Python Runtime.

### 5.1 Configuration

The Layer 1 defconfig is:

```text
buildroot.external/configs/rpi4_defconfig
```

It selects AArch64 / Cortex-A72, the Buildroot toolchain, glibc, systemd, the Raspberry Pi 4 kernel and firmware, EDK2, and the Host's system and hardware packages. It also enables the Buildroot host tools required later by mkosi, including host-side EROFS, filesystem, compression and Python utilities, and mkosi itself.

The defconfig references:

- `buildroot.external/overlays/host/rootfs-overlay/`
- `buildroot.external/overlays/host/board/raspberrypi/rpi4/rootfs-overlay/`
- `buildroot.external/scripts/post-build.sh`
- `buildroot.external/scripts/post-image.sh`
- Shared kernel fragments under `buildroot.external/kernel/`
- Raspberry Pi 4 kernel fragments under `buildroot.external/board/raspberrypi/rpi4/kernel/`

The kernel source is selected by the pinned GitHub tarball revision in the defconfig. The kernel base defconfig is `bcm2711`; the project fragments add OVOS, virtual-device, driver, wireless and Raspberry Pi 4 platform configuration.

### 5.2 Configure and build targets

The explicit configuration command is:

```sh
make layer1-config
```

It invokes Buildroot with:

```text
O=buildroot.output
BR2_EXTERNAL=buildroot.external
rpi4_defconfig
```

The normal build command is:

```sh
make layer1
```

`layer1` aliases `layer1-build`. If `buildroot.output/.config` does not exist when Make reads the Makefile, `layer1-config` is added as a prerequisite. Before starting the build, the recipe verifies that `.config` exists and identifies `rpi4_defconfig`. It refuses to build when the output directory is configured for another defconfig.

The Buildroot build log is written to:

```text
buildroot.output/logs/buildroot_layer1_output.txt
```

An existing configuration is not silently replaced. If the configuration needs to be reset or deliberately regenerated, run `make layer1-config` explicitly after reviewing the current configuration.

### 5.3 Buildroot output

The principal Layer 1 outputs are:

- `buildroot.output/target/`: assembled target filesystem during the build.
- `buildroot.output/host/`: native host tools built or staged by Buildroot, including the mkosi executable used by subsequent stages.
- `buildroot.output/staging/`: target development sysroot.
- `buildroot.output/images/rootfs.tar`: finalized Host filesystem archive consumed by mkosi.
- Kernel build output under `buildroot.output/build/linux-custom/`.
- Buildroot-generated firmware and board files under `buildroot.output/images/`.

Buildroot remains responsible for compiling and installing the target software. It does not create the final GPT Host disk image; that is a later mkosi operation.

## 6. Layer 1 — Post-Build and Kernel Handoff

Layer 1 has two Buildroot hooks that prepare its finalized filesystem and hand the kernel artifacts to mkosi.

### 6.1 Root filesystem post-build hook

`buildroot.external/scripts/post-build.sh` runs after Buildroot has installed the selected packages and root filesystem overlays. It receives the target directory and board directory as arguments.

The script:

1. Loads project metadata from `buildroot.external/meta` and board metadata from the selected board directory.
2. Writes the Host `/usr/lib/os-release` information, including the product version, board identity and deployment type.
3. Populates the systemd Factory tree under `/usr/share/factory` from selected configuration files in `/etc`.
4. Applies the OVOS SSH policy to the Factory copy of `sshd_config`, including public-key authentication and the `ovos` account.
5. Adjusts the Factory sudoers configuration so the wheel group is the administrative group.
6. Copies Raspberry Pi firmware configuration, firmware files and the BCM2711 Device Tree files into the Buildroot target/boot area for the RPi board path.

The Factory directory structure is supplied by the Host rootfs overlay. The script expects the destination paths to exist and fails rather than silently inventing an incomplete Factory layout.

### 6.2 Post-image kernel staging hook

`buildroot.external/scripts/post-image.sh` runs after Buildroot has produced the finalized `rootfs.tar`. Its job is to create the kernel input tree consumed by mkosi; it deliberately does not invoke mkosi or modify `mkosi.output`.

The script uses the finalized `rootfs.tar` as the authoritative source for the kernel module tree. It locates `/usr/lib/modules/<kernel-version>/` and checks for `modules.dep`, then stages the complete module directory into:

```text
buildroot.output/images/mkosi.kernel/
```

It also:

- Installs the kernel `Image` as `buildroot.output/images/Image`.
- Places the matching kernel image at `.../mkosi.kernel/usr/lib/modules/<kernel-version>/vmlinuz`.
- Copies the BCM2711 Device Trees into the matching `dtb/broadcom/` directory.
- Verifies that the Raspberry Pi 4 DTB is present.

The complete module tree is retained so mkosi can build the kernel-modules initrd and the main initrd from matching kernel inputs. The Host disk configuration consumes `mkosi.kernel` through `ExtraTrees` and selects the staged Broadcom DTBs.

The output of this stage is still Buildroot staging data. The bootable disk image is not created until the mkosi stage.

## 7. Layer 2 — OVOS Runtime Configuration and Build

Layer 2 is the shared execution environment used by the OVOS Portable Services. It is built from a separate Buildroot configuration and a separate `O=` directory nested below the Layer 1 output root.

### 7.1 Runtime configuration

The Layer 2 defconfig is:

```text
buildroot.external/configs/ovos_runtime_defconfig
```

It selects the AArch64 / Cortex-A72 target, glibc, the matching compiler and binutils baseline, and the shared Buildroot download and ccache directories. It enables Per-Package Directories (`BR2_PER_PACKAGE_DIRECTORIES=y`) and uses the Runtime overlay at:

```text
buildroot.external/overlays/runtime/rootfs-overlay/
```

The Runtime is not a second bootable operating system. It does not include its own init system, BusyBox or shell. It supplies the target Python runtime, the Python standard library and the shared Python/native dependencies required by Portable Services.

The selected OVOS packages include shared libraries and Python dependencies such as `ovos-utils`, `ovos-config`, `ovos-bus-client` and their supporting packages. Service-specific packages are added by Layer 3 fragments rather than being indiscriminately installed into the common Runtime.

### 7.2 Configure and build targets

The explicit configuration command is:

```sh
make layer2-config
```

It invokes `ovos_runtime_defconfig` with:

```text
O=buildroot.output/runtime
BR2_EXTERNAL=buildroot.external
```

The Runtime build can be run without manifest generation using:

```sh
make layer2-build
```

`layer2-build` automatically applies the Runtime defconfig if the Runtime `.config` is absent, verifies that the output is configured for `ovos_runtime_defconfig`, and builds the Runtime. The build log is:

```text
buildroot.output/logs/buildroot_layer2_output.txt
```

The Makefile supplies a detected parallel job count unless an existing GNU Make jobserver is already providing parallelism.

### 7.3 Runtime post-build processing

The Runtime defconfig invokes:

```text
buildroot.external/scripts/runtime-post-build.sh
```

This script receives the target root, architecture identifier and systemd extension compatibility level. It validates those values and reads the common product metadata from `buildroot.external/meta`.

It prepares the Portable Service filesystem layout by ensuring the expected mount-point directories exist, including `/proc`, `/sys`, `/dev`, `/home`, `/run`, `/tmp` and `/var/tmp`. It sets the sticky bit on `/tmp` and `/var/tmp`, and ensures `/etc/machine-id` and `/etc/resolv.conf` are regular files rather than symlinks into the Host filesystem.

It writes the Runtime's `/usr/lib/os-release`, including its Runtime version, architecture and `SYSEXT_LEVEL`. The product version and the systemd extension compatibility level are distinct: the latter describes compatibility with Layer 3 extensions.

### 7.4 Runtime output

The Runtime root filesystem archive is:

```text
buildroot.output/runtime/images/rootfs.tar
```

The Runtime Buildroot output also contains its own `host/`, `staging/`, `build/`, `per-package/` and `target/` directories. Layer 3 reuses selected parts of these build outputs through OverlayFS; it does not copy the entire Layer 2 Buildroot output into each portable.

## 8. Runtime Manifests and Build Metadata

The Runtime build is followed by manifest generation. The combined target is:

```sh
make layer2
```

`layer2` aliases `runtime-manifests`, which depends on `layer2-build`. Consequently, `make layer2` first builds the Runtime and then generates its manifests. `make runtime-manifests` can also be invoked explicitly.

### 8.1 Buildroot's own Python interpreter

The Makefile requires the Runtime output's Buildroot host Python at:

```text
buildroot.output/runtime/host/bin/python3.14
```

It invokes `generate-runtime-manifests.py` with this interpreter rather than the Debian Python installed in the Docker container or the Layer 1 Buildroot host Python.

This keeps manifest generation aligned with the native Python tooling and configuration used by the Runtime build. The script independently verifies that `sys.executable` resolves inside the selected Runtime `HOST_DIR` and fails if another interpreter is used.

### 8.2 Manifest generator

The generator is:

```text
buildroot.external/scripts/generate-runtime-manifests.py
```

It reads the Runtime `.config`, Buildroot package metadata, the target filesystem and the Runtime's Python installation. It inspects native ELF files using the matching cross-toolchain inspection tools and extracts Python ABI and native-library information.

The generator prepares all three manifest contents before writing them, then publishes the files atomically. This prevents a partially generated set from appearing successful if one of the manifest-generation stages fails.

### 8.3 Generated manifests

| File | Contents and purpose |
|---|---|
| `packages.json` | Buildroot package inventory and associated build identity information. |
| `usr-files.json` | Inventory of the Runtime `/usr` filesystem, including file metadata and a filesystem digest. |
| `runtime-abi.json` | Python version and SOABI, selected Python sysconfig values, compiler/toolchain information and inspected ELF ABI requirements. |

These manifests are used as build evidence and as inputs to later compatibility and payload checks. They do not by themselves prove that a Runtime and service image have been executed together successfully on the target hardware. The generator explicitly reports that AArch64 Runtime execution tests have not been run by manifest generation.

## 9. Layer 3 — Portable Discovery and Configuration

Layer 3 builds the packages that belong to individual OVOS services. The current Mkosi image declarations determine which Buildroot portables are required for the full distribution image.

### 9.1 Mkosi declarations drive discovery

`mkosi.hooks/multi-image.py` scans the entries under `mkosi.images/` and reads each subimage's `mkosi.conf`. It extracts the image ID, image format, version, sysupdate component, optional Runtime association, and optional Buildroot portable/payload declaration.

For a Buildroot-backed Layer 3 image, all three of the following environment entries are required together:

```ini
Environment=OVOS_BUILDROOT_PORTABLE=<buildroot-portable-id>
Environment=OVOS_BUILDROOT_PAYLOAD_SCRIPT=buildroot.external/scripts/layer3-stage-payload.py
Environment=OVOS_BUILDROOT_PAYLOAD_MANIFEST=payload.json
```

The helper validates the image definitions, paths, identifiers, output names and Runtime references before starting the build. It also ensures that image IDs, sysupdate component IDs and output filenames are unique.

### 9.2 Buildroot portable identity versus image identity

The Buildroot portable ID selects the Layer 3 defconfig and its persistent Buildroot output. The mkosi image ID and version determine the final image filename and extension-release identity. The sysupdate component selects the transfer-definition directory.

For the current MessageBus image these values include:

- Buildroot portable: `ovos_messagebus`
- Buildroot output slug: `ovos-messagebus`
- Mkosi image ID: `ovos-messagebus`
- Image version: read from `mkosi.images/ovos-messagebus/mkosi.version`
- Sysupdate component: `messagebus`

Keeping these identifiers separate allows the Buildroot build, distributed image and update component to evolve independently.

### 9.3 Layer 3 Make targets

The low-level command builds one portable's Buildroot output:

```sh
make layer3-build PORTABLE=ovos_messagebus
```

The command `make layer3` is the higher-level operation used by the full image build. It invokes:

```text
mkosi.hooks/multi-image.py build-layer3
```

That helper discovers all Buildroot portable dependencies declared by `mkosi.images/`, builds each distinct portable once, and stages the payload for each corresponding mkosi image. If multiple image definitions reference the same Buildroot portable, the Buildroot output is built once and the relevant image payloads are staged from it.

`make layer3` requires Layer 2 to have already been built. It does not rebuild Layer 1 or Layer 2.

## 10. Layer 3 — Isolated Buildroot Build with OverlayFS

A Layer 3 portable uses the Layer 2 Runtime as its package and toolchain baseline. Its build must not mutate the shared Layer 2 build, host tools or package ownership data. `buildroot.external/scripts/layer3-build.sh` implements this isolation.

### 10.1 Required Layer 2 inputs

Before mounting anything, the helper verifies that:

- The Layer 2 `.config` exists.
- The Layer 2 `images/rootfs.tar` exists.
- The Layer 2 `build/`, `per-package/` and `host/` directories exist.
- The portable defconfig fragment exists.
- The checked-out Buildroot Makefile contains the required `OVOS_SKIP_HOST_FINALIZE` support.

The helper also resolves the Layer 2 staging symlink and confirms that it points inside the Layer 2 `host/` tree. It derives the matching staging path inside the Layer 3 host view rather than hard-coding the cross-toolchain tuple.

### 10.2 Three OverlayFS views

Each portable has its own workspace:

```text
buildroot.output/portables/_overlay-workspaces/<portable-slug>/
├── build/
│   ├── upper/
│   ├── work/
│   └── merged/
├── per-package/
│   ├── upper/
│   ├── work/
│   └── merged/
└── host/
    ├── upper/
    ├── work/
    └── merged/
```

The three lower directories are the corresponding Layer 2 directories:

| Overlay view | Layer 2 lower directory | Buildroot path exposed through the view |
|---|---|---|
| `build` | `runtime/build` | `BUILD_DIR` |
| `per-package` | `runtime/per-package` | `PER_PACKAGE_DIR` |
| `host` | `runtime/host` | `BR2_HOST_DIR` and the Layer 2 staging sysroot |

Each OverlayFS mount has its own writable `upper/` and kernel-managed `work/` directory. Buildroot sees the merged view. Writes and generated files are directed into the portable's upper layer, while the Layer 2 lower layer remains shared and read-only from the perspective of that mount.

The helper mounts all three views inside the build container. It checks that upper and work directories reside on the same filesystem, that mountpoints are empty and not already mounted, and that the OverlayFS work directory has the expected structure. It deliberately leaves the internal `work/work` state to the kernel.

### 10.3 Layer 3 Buildroot output and host tools

The portable's Buildroot `O=` directory is:

```text
buildroot.output/portables/<portable-slug>/
```

The helper creates compatibility symlinks from that output to the merged host and staging views. It verifies that the shared native tools needed by the build are available through the Layer 3 host view, including Python, `pkgconf`, CMake, `fakeroot`, `patchelf` and the AArch64 cross-compiler.

The Layer 3 Buildroot output remains distinct even though its build and host tools reuse Layer 2's lower directories. Its `.config`, image archive, logs and portable-specific metadata belong to the individual portable.

### 10.4 Merging and preserving Kconfig

The first Layer 3 configuration is created by merging:

1. `buildroot.output/runtime/.config`
2. `buildroot.external/configs/portables/<portable>_defconfig`

The merged `.config` is stored persistently in the build OverlayFS upper at:

```text
buildroot.output/portables/_overlay-workspaces/<portable-slug>/build/upper/buildroot-config/.config
```

The portable output's `.config` points to this persistent file. The configuration therefore survives unmounting and remounting the OverlayFS views.

The helper records a fingerprint of the Layer 2 `.config` and the portable fragment. A normal low-level build refuses to silently reuse a configuration when either input has changed or when an earlier configuration-only operation is pending. It also preserves pre-overlay and pre-reconfiguration snapshots when migrating or changing existing configuration state.

### 10.5 Explicit reconfiguration

The low-level configuration-only operation is:

```sh
make layer3-build PORTABLE=ovos_messagebus LAYER3_RECONFIGURE=1
```

This merges the current Layer 2 configuration with the portable fragment, normalizes the result with Buildroot `olddefconfig`, verifies that requested portable symbols and PPD remain enabled, and records a pending configuration fingerprint. It does **not** build packages or stage a payload.

Reconfiguration is transactional. The helper retains the previous configuration, creates a rollback copy for the active operation and restores the prior Kconfig if reconfiguration fails. The permanent pre-reconfiguration snapshot is retained for inspection.

The regular build uses `LAYER3_RECONFIGURE=0`. It validates and consumes the saved or pending fingerprint before invoking Buildroot.

### 10.6 Buildroot path overrides and shared Host finalization

The Layer 3 Buildroot invocation overrides `CONFIG_DIR`, `BUILD_DIR`, `PER_PACKAGE_DIR` and `BR2_HOST_DIR` so both the initial Make invocation and Buildroot's recursive configuration synchronization use the OverlayFS views. The same overrides are passed through `EXTRAMAKEARGS`, because Buildroot may restart Make internally and ordinary command-line overrides are not sufficient for every recursive invocation.

The invocation also sets:

```text
OVOS_SKIP_HOST_FINALIZE=1
```

The pinned Buildroot Makefile implements this switch around `host-finalize`. In the normal Buildroot path, `host-finalize` merges package host outputs into the shared Host directory and performs host/staging RPATH and path fixups. Re-running that finalization during a Layer 3 build would mutate shared Layer 2 host state. Layer 3 therefore skips that shared finalization and builds against the already-finalized Layer 2 host tools and sysroot, while directing its own build/PPD/host writes through the OverlayFS upper layers.

### 10.7 Build completion and immutability checks

After Buildroot has created the portable `images/rootfs.tar`, the helper verifies the Meson cross-compilation files were captured in the Layer 3 host upper and refer to the merged Layer 3 host view rather than directly to the Layer 2 lower path.

It then unmounts the three OverlayFS views in reverse dependency order and verifies that the portable rootfs archive is still present and unchanged. Finally, it compares the saved Layer 2 baseline values for:

- Layer 2 `.config`
- Layer 2 `images/rootfs.tar`
- Layer 2 Meson cross-compilation template
- Layer 2 Meson cross-compilation configuration

The helper intentionally does not hash the entire Layer 2 tree. The `build/` and `host/` lower trees are protected structurally by OverlayFS, while PPD may intentionally hardlink files from its lower tree. The explicit file checks are targeted guards for key shared inputs.

The resulting Layer 3 rootfs archive is an intermediate Buildroot output. The final service payload is assembled in the next stage.

## 11. Layer 3 — Portable Payload Construction

The Layer 3 Buildroot output is not copied wholesale into the service image. The payload stager constructs an explicit `/usr`-only delta containing files owned by Layer 3 packages and any additional files declared for that image.

### 11.1 Payload staging inputs

The stager is:

```text
buildroot.external/scripts/layer3-stage-payload.py
```

It receives the portable ID, mkosi image ID, image version and payload manifest through environment variables. The manifest is located relative to the corresponding `mkosi.images/<image>/` directory.

The current MessageBus manifest is:

```text
mkosi.images/ovos-messagebus/payload.json
```

It declares additional service-unit content, an extension-release template and exclusions for selected Tornado files. The current implementation does not take a `packages` array from this manifest. Package selection is discovered from Buildroot metadata; the manifest controls additional files, exclusions and extension-release metadata.

### 11.2 Discovering Layer 3-only packages

The stager invokes Buildroot `show-info` for both the Layer 2 Runtime output and the selected Layer 3 portable output. It extracts installed, non-virtual target packages and computes:

```text
Layer 3-only packages = Layer 3 installed target packages
                        minus Layer 2 installed target packages
```

Only discovered packages with a corresponding PPD ownership list are eligible to contribute files. This means a dependency already supplied by Layer 2 is not copied into the Layer 3 extension simply because it appears in the portable's dependency graph.

### 11.3 Package ownership and payload allowlisting

For each selected package, the stager reads its `.files-list.txt` from the Layer 3 PPD upper directory. That ownership list is the authority for which target paths the package may contribute. The stager validates ownership, rejects duplicate or malformed paths and copies only the selected owned files.

The manifest's `package_exclusions` can omit paths from a package's owned file list. These exclusions are used for content that should not be shipped in the service extension, such as selected test or typing files. They do not change Buildroot's package installation or the shared Runtime.

The `files` array can add repository-maintained files. Each source must resolve to a regular file inside the repository, and each destination must be a normalized path below `usr/`. Additional files cannot collide with package-owned payload paths.

The optional `extension_release.template` is copied to:

```text
usr/lib/extension-release.d/extension-release.<ImageId>_<ImageVersion>
```

The image ID and version therefore become part of the extension-release identity consumed by systemd's extension machinery.

### 11.4 Python RECORD handling

For Python packages, the stager discovers `.dist-info/RECORD` files from the package ownership list. It checks that every referenced path is owned by the same package and that the RECORD self-entry is valid.

After applying exclusions and staging the selected files, it regenerates RECORD entries for the files actually present in the payload. Hashes and sizes are recalculated for regular files, and symlink entries are validated against their original RECORD metadata. The generated RECORD is parsed and checked again before publication.

This avoids carrying stale RECORD entries that refer to files intentionally left in Layer 2 or excluded from the Layer 3 payload.

### 11.5 Atomic payload publication

The stager assembles the payload in a temporary directory under the destination parent. It validates symlink targets, checks file collisions and verifies that the final filesystem inventory matches the set of selected paths. Only after all checks pass does it publish the new payload directory. If an existing payload is present, it is temporarily retained as a backup until the new payload has been installed successfully.

The resulting payload is stored at:

```text
buildroot.output/portables/_payloads/<ImageId>/rootfs/
```

This is the `/usr`-only Layer 3 delta that mkosi consumes as the `BaseTrees` input for the service image. It is not a complete Portable Service root filesystem by itself; it is composed with the Layer 2 Runtime at activation.

## 12. Mkosi Image Definitions and Image Composition

After the Buildroot artifacts and Layer 3 payloads exist, mkosi composes the independently declared images. The Host disk image and its subimages share the repository-level mkosi settings but use different image profiles.

### 12.1 Shared mkosi configuration

`mkosi.conf` defines common settings:

- Minimum mkosi version (`27~devel`).
- Custom distribution and `arm64` architecture.
- No separate tools tree.
- Layer 1 Buildroot host-tool search paths.
- The Verity signing key and certificate.

The Host disk profile is selected by `mkosi.conf.d/10-host-disk.conf`. The Runtime Portable profile is in `mkosi.conf.d/20-runtime-portable.conf`. These profiles select the relevant output format and content inputs when mkosi builds the main Host image or Runtime image.

### 12.2 Host disk profile

`10-host-disk.conf` matches `Format=disk` and defines the Host image identity and output directory. Its `BaseTrees` and `ExtraTrees` bring together:

- `buildroot.output/images/rootfs.tar` — the Layer 1 Host root filesystem.
- `buildroot.output/images/mkosi.kernel` — the staged kernel, matching module tree and Device Trees.
- `buildroot.output/target/boot` — board boot files mapped into `/efi`.
- `buildroot.output/seed-staging` — generated Runtime and service images mapped into `/ovos-seed`.
- `mkosi.host.extra` — additional Host content and generated update/attachment definitions.

The profile selects the default initrd and Device Trees, enables the kernel-modules initrd, and sets the kernel command line for the systemd-discoverable root and `/usr` layout. It also configures the Host's Secure Boot validation and QEMU runtime defaults.

The Host image uses `SplitArtifacts=partitions,uki,kernel-modules-initrd`, allowing mkosi to publish the corresponding split artifacts alongside the disk image.

### 12.3 Runtime Portable image

The Runtime image is declared under:

```text
mkosi.images/ovos-runtime/
```

Its `mkosi.conf` uses `Format=portable`, `ImageId=ovos-runtime` and the Layer 2 `rootfs.tar` as its `BaseTrees` input. It declares the `runtime` sysupdate component and invokes the common post-output seed hook.

The shared `20-runtime-portable.conf` also provides the Runtime Portable profile and identifies the same Layer 2 rootfs archive. The image declaration is discovered by `multi-image.py` and participates in the mkosi multi-image build.

### 12.4 Layer 3 service extension image

The MessageBus image is declared under:

```text
mkosi.images/ovos-messagebus/
```

It uses `Format=sysext` and takes the staged Layer 3 payload directory as its `BaseTrees` input. Its `[Build] Environment` declares the Runtime association, Buildroot portable ID, payload stager and payload manifest. Its image version comes from `mkosi.version`.

The image also declares the `messagebus` sysupdate component and the post-output seed hook. The extension-release metadata generated during payload staging binds the extension to its image ID and version.

`Format=sysext` describes the image format used for the extension artifact. In this design the image is attached to the systemd Portable Service Runtime through the Portable Service extension mechanism; it is not a Host `/usr` sysext merely because the file format is named `sysext`.

### 12.5 Initrd construction

`mkosi.initrd.conf` defines the reduced early-userspace initrd. It starts from the Layer 1 rootfs archive, removes the kernel module tree because mkosi supplies the matching modules through a separate kernel-modules initrd, and removes userspace components that are not required during early boot.

The removal list includes higher-level graphics, audio, multimedia, NetworkManager, Python and development tooling. The result is emitted as a non-bootable CPIO initrd input that mkosi integrates into the UKI. The separate kernel-modules initrd carries the modules matching the kernel staged by `post-image.sh`.

### 12.6 Partition definitions and update metadata

`mkosi.repart/` contains the systemd-repart definitions used to assemble the Host disk layout. The numbered definitions describe the ESP, XBOOTLDR, OVOS seed, immutable `/usr`, Verity-related partitions and other configured persistent partitions. The Host rootfs overlay also carries repart definitions under `/usr/lib/repart.d/`; these are part of the target system's first-boot/repartition environment and should be distinguished from mkosi's image-build-time repart inputs.

`mkosi.sysupdate/` contains the Host update transfer definitions for the Verity signature, Verity data, `/usr` image and UKI. Runtime and service-image transfer definitions are generated by the post-output hook described in the next chapter.

### 12.7 Signing inputs

The repository-level mkosi configuration refers to `mkosi.key` and `mkosi.crt`. The public certificate is also staged into the Linux kernel trust store by the Buildroot external Linux hook in `external.mk`; the private key remains a signing input and must not be copied into the target filesystem or kernel source. The signing and key-custody policy is described in `ARCHITECTURE.md`; this guide describes only how the build consumes the configured signing inputs.

## 13. Subimage Preparation, Seed Staging and Sysupdate Metadata

The mkosi subimages are built as part of the image set. Each declared Runtime or service image has a post-output hook that stages the generated artifact and creates its matching systemd-sysupdate transfer definition.

### 13.1 Preparation before mkosi

Before invoking mkosi, `make mkosi-image` runs:

```sh
python3 mkosi.hooks/multi-image.py prepare-mkosi
```

The helper rediscovers and validates the declared subimages and their `BaseTrees`. It removes only previously generated seed-staging `.raw` files and transfer definitions carrying its ownership marker. It preserves user-maintained files in `mkosi.host.extra` and refuses to overwrite a user-maintained attachment drop-in.

It then regenerates the Portable Service attachment drop-in from the discovered image declarations. Extensions are grouped by their declared Runtime, and the generated systemd service drop-in uses `portablectl` to attach or reattach the Runtime and its extension set.

The helper does not build Layer 3 in this preparation mode. Buildroot-backed payloads must already exist; `make layer3` or the full `make image` dependency chain supplies them.

### 13.2 Post-output seed hook

Each Runtime and service image declares:

```text
mkosi.hooks/postoutput/stage-seed.py
```

mkosi runs this hook after producing the subimage. The hook reads mkosi-provided values such as `SRCDIR`, `OUTPUTDIR`, `IMAGE_ID` and `IMAGE_VERSION`, together with the image's `OVOS_SYSUPDATE_COMPONENT` value.

It verifies that the expected `<ImageId>_<ImageVersion>.raw` file exists and is a regular file. It then atomically copies the image into:

```text
buildroot.output/seed-staging/
```

The Host disk profile later maps this directory to `/ovos-seed` in the Host image.

### 13.3 Generated sysupdate transfer definitions

For each image, the hook creates a transfer definition under:

```text
mkosi.host.extra/usr/lib/sysupdate.<component>.d/10-<component>.transfer
```

The transfer matches versioned raw image files and installs them under `/var/lib/portables`, maintaining the corresponding current symlink and retaining up to two instances. The transfer file contains a generated ownership marker so that the preparation and clean scripts can distinguish generated definitions from manually maintained files.

The generated transfer is included in the Host image through `mkosi.host.extra`. It is separate from the manually maintained Host transfers under `mkosi.sysupdate/`.

### 13.4 Validation after image construction

After mkosi finishes, `make mkosi-image` invokes:

```sh
python3 mkosi.hooks/multi-image.py validate
```

The validation helper checks each declared subimage's `.raw` output, its seed-staged copy and its generated sysupdate transfer definition. It compares SHA-256 digests of the image and staged copy, verifies the expected image pattern and current symlink settings, and checks that the seed staging inventory contains exactly the expected images.

It also verifies that the generated Portable Service attachment drop-in matches the currently discovered image declarations. Finally, the Makefile checks that the expected Host disk image exists and is non-empty.

## 14. Final Host Image and Full Distribution Build

The full distribution target connects the previously described build stages.

### 14.1 Building from existing artifacts

The target:

```sh
make mkosi-image
```

requires the Layer 1 mkosi executable and already-built Layer 1, Layer 2 and Layer 3 inputs. It does not invoke Buildroot. Its operations are:

1. Prepare and validate the declared mkosi subimage inputs.
2. Clean previously generated seed-staging and transfer artifacts, then regenerate the Portable Service attachment drop-in.
3. Invoke the Layer 1 mkosi executable from the repository root with `--format=disk build`.
4. Let mkosi build the declared subimages and the Host disk image, running each subimage's post-output hook.
5. Validate subimage outputs, seed copies and transfer definitions.
6. Verify that `mkosi.output/openvoiceos_1.raw` exists and is non-empty.

This target is useful when the Buildroot outputs and payloads are already current and only the mkosi image composition needs to be repeated.

### 14.2 Full build

The complete distribution command is:

```sh
make image
```

The Makefile dependency is:

```make
image: layer1 layer2 layer3 mkosi-image
```

With top-level orchestration serialized, the build proceeds in this order:

```text
Layer 1 Host Buildroot build
        |
        v
Layer 2 Runtime Buildroot build + manifests
        |
        v
Layer 3 portable Buildroot builds + payload staging
        |
        v
Mkosi subimage preparation
        |
        v
Runtime and service subimages + seed staging
        |
        v
Host disk image composition
        |
        v
Output validation
```

Layer 1 and Layer 2 are built through their dedicated targets. Layer 3 discovers its dependencies from `mkosi.images/`, builds each declared portable and stages its payload. Finally, `mkosi-image` composes the subimages and Host disk image.

The following targets are aliases for the full distribution build:

```sh
make all
make distribute
make distribution-image
```

All of them resolve to `image`.

### 14.3 Main output artifacts

The primary expected output is:

```text
mkosi.output/openvoiceos_1.raw
```

The output directory also contains the generated Runtime and service subimages and the split artifacts requested by the Host disk profile. Exact filenames are determined by each image's `ImageId` and version, together with mkosi's split-artifact naming.

A successful `make image` confirms that the build recipes and their configured output validations completed. It is not, by itself, proof of successful boot on physical hardware or complete production acceptance of Secure Boot, Verity, first-boot provisioning, updates or rollback.

## 15. Running, Testing and Inspecting Build Results

Build completion and runtime validation are separate activities. The repository provides QEMU targets and Python unit tests for important build helpers.

### 15.1 Booting the Host image in QEMU

After the Host image has been built, run:

```sh
make vm
```

The target invokes the Layer 1 mkosi executable using the Host disk profile and starts the existing disk image with QEMU, UEFI Secure Boot firmware, custom firmware variables and an interactive console.

The target does not build the image first. Build it with `make image` or `make mkosi-image` as appropriate.

### 15.2 QEMU with SSH forwarding

Run:

```sh
make vm-ssh
```

This uses the same Host disk image and Secure Boot firmware configuration, disables mkosi's runtime network setup and passes a QEMU user-network configuration with a TCP host-forward from port `2222` to guest port `22`.

The forwarding destination is configured for the current container/QEMU network arrangement in the Makefile. If the container network topology changes, the host-side forwarding address may need to be updated as well.

### 15.3 Build logs

Build logs are stored below:

```text
buildroot.output/logs/
```

The principal logs are:

| Log | Build operation |
|---|---|
| `buildroot_output.txt` | Plain `make` / default Buildroot target. |
| `buildroot_layer1_output.txt` | Layer 1 Host build. |
| `buildroot_layer2_output.txt` | Layer 2 Runtime build. |
| `buildroot_layer3_<portable>_output.txt` | Individual Layer 3 portable build. |

The Layer 3 helper also prints its OverlayFS mount state, configuration fingerprint, Layer 2 immutability checks and resulting rootfs archive path.

### 15.4 Unit tests

The repository's build-helper tests are under `buildroot.external/tests/`. Run them from the repository root inside the builder container:

```sh
python3 -m unittest discover -s buildroot.external/tests -v
```

The suites cover:

- `test_multi_image.py`: mkosi subimage discovery, Layer 3 configuration fingerprints, build orchestration and command dispatch.
- `test_layer3_payload_stager.py`: package discovery, ownership-aware staging, Python RECORD regeneration, symlink and collision validation, and manifest handling.
- `test_clean_outputs.py`: clean selector parsing, Buildroot and mkosi cleanup invocations, OverlayFS workspace handling and preservation of unrelated outputs.

These tests exercise helper logic and controlled filesystem fixtures. They do not replace a complete image build, QEMU boot test or physical Raspberry Pi validation.

### 15.5 Inspecting intermediate outputs

When diagnosing a build, inspect the artifact produced by the stage that failed rather than immediately rebuilding every layer. Typical inspection points are:

- Layer 1: `buildroot.output/images/rootfs.tar` and `buildroot.output/images/mkosi.kernel/`.
- Layer 2: `buildroot.output/runtime/images/rootfs.tar`, `.config` and the three manifests.
- Layer 3: `buildroot.output/portables/<portable-slug>/images/rootfs.tar` and its OverlayFS workspace.
- Payload staging: `buildroot.output/portables/_payloads/<ImageId>/rootfs/`.
- Seed staging: `buildroot.output/seed-staging/` and generated transfer files under `mkosi.host.extra/`.
- mkosi: `mkosi.output/`, including the Host image and subimage artifacts.

The output directory and log should be checked together. A Buildroot rootfs archive, a staged payload and a mkosi `.raw` image represent different stages and are not interchangeable artifacts.

## 16. Cleaning, Rebuilding and Preserved Build State

The Makefile implements a scoped clean command language. All clean commands are handled by `buildroot.external/scripts/clean-outputs.py` and delegate Buildroot cleanup to Buildroot's own `clean` target. The project cleaner does not replace Buildroot's clean logic with a broad recursive deletion of output directories.

### 16.1 Clean command syntax

The supported commands are:

```sh
make clean
make clean all
make clean host
make clean runtime
make clean portable IMAGE=ovos_messagebus
make clean portable all
```

The word `clean` must be the first Make goal. The Makefile switches into clean-command parsing mode, so selector words such as `host`, `runtime` and `portable` cannot fall through to normal build targets.

`make clean` and `make clean all` are equivalent. In this clean mode, `all` is a selector; it does not invoke the distribution build target.

### 16.2 Host clean

```sh
make clean host
```

The cleaner validates the output paths and checks that directories to be cleaned do not contain active mountpoints. It runs mkosi's native Host-only clean first, using an empty dependency selection so that mkosi does not clean its subimages as part of the Host operation. It then invokes Buildroot's official `clean` target for the Layer 1 output.

Mkosi is run first because the mkosi executable itself is located in the Layer 1 Buildroot `host/` output. Buildroot clean would remove that executable before it could be used to clean the Host image artifacts.

### 16.3 Portable clean

```sh
make clean portable IMAGE=ovos_messagebus
```

This cleans only the selected portable's Buildroot output/cache, OverlayFS upper contents and staged payload, plus the corresponding mkosi image, seed-staged copy and generated sysupdate transfer. It preserves the Layer 2 Runtime, Layer 1 Host image, unrelated portables and their images.

The portable's persistent Kconfig state, configuration snapshots and fingerprints are retained. This allows the portable to be rebuilt without silently losing its configuration history.

To clean all Layer 3 portables:

```sh
make clean portable all
```

This removes the discovered Layer 3 outputs, workspaces and payloads, together with their corresponding mkosi subimage artifacts. It does not clean the Runtime Portable or Host disk image.

### 16.4 Runtime clean

```sh
make clean runtime
```

Runtime clean first invokes `make clean portable all`. This ordering is required because each Layer 3 OverlayFS workspace uses Layer 2 `build/`, `per-package/` and `host/` directories as lower layers. Layer 3 mounts and outputs must be cleaned before the shared Layer 2 lower directories are cleaned.

After Layer 3 cleanup, the cleaner uses mkosi's native scoped cleanup for the Runtime Portable and Layer 3 images, removes generated Runtime-related seed and transfer artifacts, cleans the Layer 2 Buildroot output using Buildroot's official `clean` target and removes the generated Runtime manifests.

The Layer 1 Host disk image and Layer 1 Buildroot output are preserved.

### 16.5 Full clean

```sh
make clean
```

The full clean runs Runtime clean first and Host clean second. It therefore cleans Layer 3, then Layer 2, then Layer 1, respecting the dependency order of the shared build outputs and ensuring mkosi cleanup can still use the Layer 1 mkosi executable.

### 16.6 Safety checks and retained data

Before cleaning, `clean-outputs.py` validates the configured output roots, rejects unsafe symlinked paths, checks for mounted filesystems and performs preflight checks before changing the selected outputs. Layer 3 cleanup also validates its OverlayFS workspace and refuses to proceed when an unexpected or active mount is present.

The cleaner preserves:

- Buildroot `.config` files.
- Layer 3 Kconfig snapshots and fingerprints.
- Build logs.
- Buildroot download and compiler caches.
- Docker `/cache` contents.
- Source files, defconfigs, package recipes, patches and repository overlays.
- mkosi configuration and image declarations.
- User-maintained files in `mkosi.host.extra` that are not marked as generated.

`mkosi.output/` itself is retained. Mkosi's own clean command removes only the selected image artifacts. Generated transfer definitions and staged images are removed only within the ownership and scope checks implemented by the project scripts.

---

# Appendix A — Makefile Target and Variable Reference

This appendix collects the public Makefile commands in one place. The descriptions reflect the current Makefile implementation.

## A.1 Environment and generic Buildroot commands

| Command | Function |
|---|---|
| `./scripts/enter.sh` | Start an interactive shell in the project builder. |
| `./scripts/enter.sh <command> [args...]` | Run a command inside the project builder. |
| `make` | Run Buildroot's default target using `O=$(O)`, defaulting to Layer 1. |
| `make <buildroot-target>` | Forward an otherwise undefined target to Buildroot. |
| `make buildroot-help` | Show Buildroot's target help. |
| `make <defconfig-name>-config` | Apply a generated helper for a defconfig directly under `buildroot.external/configs/`. |
| `make <defconfig-name>` | Apply the matching defconfig helper and build that Buildroot output. `ovos_runtime` is mapped to Layer 2. |
| `make help` | Show the project build target help. |

## A.2 Layer commands

| Command | Function |
|---|---|
| `make layer1-config` | Apply `rpi4_defconfig` to the Layer 1 output. |
| `make layer1-build` | Build Layer 1; configures automatically only when its `.config` is absent. |
| `make layer1` | Alias for `layer1-build`. |
| `make layer2-config` | Apply `ovos_runtime_defconfig` to the Layer 2 output. |
| `make layer2-build` | Build Layer 2 Runtime rootfs. |
| `make runtime-manifests` | Build Layer 2 if necessary, then generate its package, filesystem and ABI manifests. |
| `make layer2` | Alias for `runtime-manifests`. |
| `make layer3-build PORTABLE=<id>` | Run the low-level isolated Buildroot build for one portable. Does not stage a mkosi payload. |
| `make layer3-build PORTABLE=<id> LAYER3_RECONFIGURE=1` | Rebuild and validate that portable's merged Kconfig only; does not build packages or stage payloads. |
| `make layer3` | Discover all Buildroot portables declared by mkosi images, build them and stage their payloads. Requires Layer 2. |

## A.3 mkosi and distribution commands

| Command | Function |
|---|---|
| `make mkosi-subimage IMAGE=<directory>` | Build one subimage directly from its `mkosi.images/<directory>/` configuration. Uses existing artifacts. |
| `make mkosi-image` | Prepare subimage inputs, build mkosi subimages and Host disk image, then validate outputs. Does not invoke Buildroot. |
| `make image` | Build Layer 1, Layer 2, declared Layer 3 portables and the mkosi image set. |
| `make all` | Alias for `make image`. |
| `make distribute` | Alias for `make image`. |
| `make distribution-image` | Alias for `make image`. |
| `make vm` | Boot the existing Host disk image in QEMU with Secure Boot firmware. |
| `make vm-ssh` | Boot the existing Host disk image in QEMU with SSH port forwarding. |

`mkosi-subimage` is intentionally independent of the Host image profile. It invokes mkosi from the selected image directory because the configured mkosi version does not provide the image selector needed to select a subimage from the repository root. The target passes the repository-level settings explicitly and exposes only the seed-staging and Host-extra source paths needed by the post-output hook. The selected image's post-output hook still stages its `.raw` output and generates its transfer definition, but this target does not run the aggregate `multi-image.py prepare-mkosi` or `validate` operations and does not build the Host disk image.

## A.4 Clean commands

| Command | Function |
|---|---|
| `make clean` | Full clean: Runtime clean followed by Host clean. |
| `make clean all` | Same as `make clean`; `all` is a clean selector in this mode. |
| `make clean host` | Clean Layer 1 Buildroot output and Host disk artifacts. |
| `make clean runtime` | Clean all Layer 3 portables first, then Runtime images/output/manifests. |
| `make clean portable IMAGE=<id>` | Clean one portable and its associated mkosi/seed/transfer artifacts. |
| `make clean portable all` | Clean all Layer 3 portable outputs, workspaces, payloads and associated images. |

The `IMAGE` variable is accepted by clean mode only for `make clean portable IMAGE=<id>`. It is not a generic clean selector and cannot be combined with `make clean portable all`.

## A.5 Important Make variables

| Variable | Use |
|---|---|
| `LAYER1_OUTPUT=<path>` | Override the Layer 1/common Buildroot output root, subject to clean-script path constraints. |
| `LAYER2_OUTPUT=<path>` | Override the Layer 2 output root; the current clean implementation expects it below `LAYER1_OUTPUT` as `runtime`. |
| `O=<path>` | Override the generic Buildroot output directory. Relative values are resolved against the repository root. |
| `PORTABLE=<id>` | Select a Layer 3 Buildroot portable for `layer3-build`. |
| `IMAGE=<id>` | Select a mkosi subimage for `mkosi-subimage`, or a Buildroot portable ID for scoped portable clean. |
| `LAYER3_RECONFIGURE=1` | Request configuration-only reconfiguration for a direct `layer3-build` operation. Do not pass this to the full `make image` pipeline. |
| `LAYER2_JOBS=<n>` | Set the job count used by Layer 2 and Layer 3 package builds. |

---

# Appendix B — Build Artifact and Directory Reference

| Path | Produced by | Consumed by / purpose |
|---|---|---|
| `buildroot.output/.config` | Layer 1 defconfig | Layer 1 Buildroot configuration. |
| `buildroot.output/images/rootfs.tar` | Layer 1 Buildroot | Host disk BaseTree and initrd source. |
| `buildroot.output/images/mkosi.kernel/` | Layer 1 post-image hook | Kernel, matching modules and Device Trees for mkosi. |
| `buildroot.output/host/bin/mkosi` | Layer 1 Buildroot | mkosi executable for image composition, cleanup and QEMU. |
| `buildroot.output/runtime/.config` | Layer 2 defconfig | Runtime configuration and Layer 3 base configuration. |
| `buildroot.output/runtime/images/rootfs.tar` | Layer 2 Buildroot | Runtime Portable image BaseTree and Layer 3 shared Runtime reference. |
| `buildroot.output/runtime/packages.json` | Runtime manifest generator | Runtime package/build inventory. |
| `buildroot.output/runtime/usr-files.json` | Runtime manifest generator | Runtime filesystem inventory and digest. |
| `buildroot.output/runtime/runtime-abi.json` | Runtime manifest generator | Python and native ABI evidence. |
| `buildroot.output/portables/<slug>/` | Layer 3 Buildroot | Per-portable Buildroot output and configuration. |
| `buildroot.output/portables/_overlay-workspaces/<slug>/` | Layer 3 build helper | Persistent OverlayFS upper/work directories and Kconfig state. |
| `buildroot.output/portables/_payloads/<ImageId>/rootfs/` | Layer 3 payload stager | `/usr`-only delta consumed by the corresponding mkosi service image. |
| `buildroot.output/seed-staging/` | mkosi post-output hook | Runtime and service `.raw` images included in the Host image at `/ovos-seed`. |
| `mkosi.host.extra/usr/lib/sysupdate.*.d/` | mkosi post-output hook | Generated Runtime and service sysupdate transfer definitions. |
| `mkosi.host.extra/usr/lib/systemd/system/ovos-seed-install.service.d/` | Multi-image preparation helper | Generated Portable Service attachment drop-in. |
| `mkosi.output/` | mkosi | Host disk, Runtime/service subimages and split artifacts. |
| `mkosi.output/openvoiceos_1.raw` | mkosi Host disk build | Primary bootable distribution image. |

---

## Document Maintenance

This guide describes the build implementation present in the repository at the time it is reviewed. When the Makefile, Buildroot defconfigs, Layer 3 helper, payload stager or mkosi image declarations change, the corresponding chapter and appendices should be reviewed together.

In particular, changes to the Layer 3 OverlayFS layout, Buildroot path overrides, payload manifest schema, mkosi subimage discovery or clean-command semantics affect more than one stage and should be reflected consistently throughout this document.
