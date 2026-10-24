# OVOS-SEED temporary ESP staging capacity gate

**Purpose:** decide from an actual generated image whether the first-boot-created `OVOS-SEED` experiment fits the existing 512 MiB ESP. This is an acceptance worksheet, not a claim that the current development image has been measured.

## Inputs to record

| Input | Recorded value | Evidence
|---|---:|---|
| Buildroot revision / config hash | TODO | release manifest |
| mkosi version/commit | TODO | build log |
| systemd-repart version | TODO | `systemd-repart --version` |
| ESP size | 512 MiB (current baseline) | active repart definition and GPT |
| Raspberry Pi firmware + DTB bytes on ESP | TODO | generated ESP inventory |
| EDK2 and required boot files | TODO | generated ESP inventory |
| systemd-boot binaries/config | TODO | generated ESP inventory |
| Temporary bootstrap UKI | TODO | signed artifact inventory |
| Compressed seed payload bytes | TODO | exact signed manifest file list |
| FAT allocated space after all content | TODO | `df` on mounted generated ESP |
| FAT free space after all content | TODO | `df` on mounted generated ESP |
| Release-approved free-space reserve | TODO | architecture decision / growth policy |

## Measurement protocol

1. Build the actual factory image with the pinned build pipeline and the real 512 MiB ESP definition. Include the Raspberry Pi firmware, DTBs, EDK2 handoff files, systemd-boot, the temporary bootstrap UKI and the staged `/ovos-artifacts/` tree exactly as the release would. Do not estimate with a host directory alone.
2. Inspect the generated GPT and mount the actual ESP read-only on the build host. Record `df -B1 <mountpoint>` and a sorted inventory (`find <mountpoint> -type f -printf '%s %p\n' | sort -n`). Also record the allocated bytes shown by filesystem accounting; source file lengths do not include FAT cluster/directory overhead.
3. Compare free space after staging with an explicitly selected minimum reserve. Do not invent a universal reserve: account for firmware/bootloader growth, the bootstrap UKI and future recovery assets. Fail the image build if the chosen threshold is violated.
4. Verify that every seed source is a regular file supported by VFAT (e.g. `.raw.xz`, signed manifest and signature). Do not include symlinks, sockets or special files. Record SHA-256 for every file and bind the manifest signature to the exact inventory.
5. Unmount and re-inspect the GPT/ESP. Confirm that the staging content is under `/ovos-artifacts/`, outside `/usr`, and that the bootstrap UKI is separately present.
6. Run a first-boot test with the staging variant: the initrd must mount ESP read-only at `/sysroot/boot-seed-source` before `systemd-repart.service`, and the actual invocation must use `--root=/sysroot` (or an equivalently proven source root). Confirm the source resolves to `/sysroot/boot-seed-source/ovos-artifacts` in the systemd-repart process namespace.

## Pass/fail criteria

**Pass** only when all of the following are evidenced:

- the complete payload fits in the generated 512 MiB ESP with the release-approved free-space reserve;
- the bundle contains only the exact signed-manifest entries;
- source mount ordering and visibility are proven on the pinned initrd/systemd build;
- `systemd-repart` creates and populates `OVOS-SEED` from the temporary source;
- the resulting seed partition is mounted read-only and every digest/signature is verified;
- seed installation is idempotent and the staged copy is removed only after a successful seed transaction;
- an unsuccessful seed transaction preserves staging for diagnosis/retry.

**Fail** if the bundle exceeds the capacity budget, if the source tree cannot be reliably mounted in the repart namespace, or if the payload verification path cannot be implemented without fail-open behaviour. On failure, do not shrink the reserve without evidence and do not place the bundle in immutable `/usr/share/factory`. Choose explicitly between factory-populating `OVOS-SEED` as the single partition-lifecycle exception, a measured initrd-embedded minimal bundle, or authenticated network/recovery acquisition.

## Important `CopyFiles=` retry behaviour

Upstream documents that `CopyFiles=` only applies when a partition filesystem is newly created; it does not copy updated source files into an existing partition. The copy operation occurs before the new filesystem is registered in the partition table. Thus, after a successful creation of `OVOS-SEED`, an interrupted **sysupdate seed installation** should retry from `OVOS-SEED`; it must not need the temporary ESP source again. If the existing seed partition itself is invalid, a separate recovery/replacement path is mandatory. See [systemd-repart `CopyFiles=`](https://freedesktop.org/software/systemd/man/262/repart.d.html).
