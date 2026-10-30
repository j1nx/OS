# OpenVoiceOS Immutable OS — Compression Strategy and Performance Evaluation

**Document type:** GitHub issue body  
**Status:** RESEARCH — artifact-specific policy proposed; Raspberry Pi 4 measurements remain open  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Build/runtime:** Buildroot + br2-external → mkosi/systemd-repart → Linux/systemd  
**Scope:** Immutable EROFS `/usr`; the persistent root Btrfs filesystem (`/`, including the `/var` subvolume) and the separate Btrfs `/home` filesystem; initrd/UKI boot artifacts; Runtime and Portable Service artifacts; distribution/update archives; and the separate zswap memory-compression path  
**Reviewed:** 2026-10-30 (storage-topology and Btrfs benchmark scope reconciled with the current `work/f05-storage-implementation` branch)  
**Related documents:** README.md, ARCHITECTURE.md, ROADMAP.md, PERFORMANCE.md, SECURITY.md, ENCRYPTION.md

---

## 1. Objective

Choose compression strategies that optimise the behaviour users actually experience on embedded OVOS devices. The primary performance goals are:

1. low cold-read latency when systemd and services touch many small files;
2. low boot and service-start latency;
3. responsive audio and wake-word paths under contention;
4. acceptable image size and update/transfer size;
5. manageable build time on the build machine;
6. reproducible artifacts with verified integrity.

The build machine is materially more powerful than the target, so build-time compression effort can be traded for better stored size when that does not hurt decode latency. But that does **not** imply a single compressor or level should be used for every artifact.

> **Governing rule: select compression per artifact and access pattern, then promote the choice using measurements on the actual target.**

This research does not claim any compressor has already won on a physical RPi4. It defines candidates and the evidence required to select one.

### Current build-path boundary: systemd-repart, not the historical Buildroot EROFS package

The supplied `OpenVoiceOS/buildroot` commit was a link to an **older image-build system**. It is retained here only as historical context; its `fs/erofs/Config.in` and `erofs.mk` do **not** define the capabilities of the current Buildroot + `br2-external` → mkosi/systemd-repart pipeline. The previous revision-specific conclusion has been withdrawn.

Independent validation against the current systemd-repart documentation and implementation establishes the relevant interface for the current architecture:

- `Format=erofs` selects EROFS formatting for a repartitioned filesystem.
- `Compression=` is supported by systemd-repart since systemd v256; `CompressionLevel=` since v257.
- The documented EROFS codec names accepted by systemd-repart are `lz4`, `lz4hc`, `lzma`, `deflate`, `libdeflate`, and `zstd`.
- systemd passes the selected algorithm and optional level to `mkfs.erofs`. Actual availability still depends on the exact systemd version, the `mkfs.erofs` binary that systemd-repart finds, and the codecs compiled into that `erofs-utils` build.
- The documented `repart.d` interface exposes one filesystem-level codec and level. It does **not** expose `mkfs.erofs --compress-hints`, `-C` physical-cluster tuning, or the full set of `-E` options as first-class repart settings. Per-file hints and these extra filesystem options therefore remain separate implementation experiments, not assumed current configuration knobs.

The latest available OVOS implementation-baseline/GAP-analysis document reports the current `/usr` repart definition as `Format=erofs` with `Compression=zstd` and `Minimize=yes`; an earlier captured `mkosi.log` also shows `systemd-repart` 261.2 and the same `Compression=zstd` setting. Treat that as the **reported current baseline**, not proof that the latest working tree and latest generated image are identical. Confirm the active partition definition, `systemd-repart --version`, `mkfs.erofs --version`/`--help`, and build log showing the exact mkfs invocation before finalizing the test parameters.

### Kernel compatibility is a separate gate

The target kernel must be built with EROFS compression support and the relevant decoder. Upstream Linux documents EROFS LZ4, MicroLZMA, DEFLATE, and Zstandard support, with Zstandard support available since Linux 6.10 and DEFLATE since 6.6. The project's Linux 7.3-based kernel is new enough by version, but that does **not** prove the relevant Kconfig symbols are enabled in the final merged kernel config. Verify the actual kernel artifact/config for the decoder used by each candidate.

### EROFS features are independent experiments

Do not vary codec, cluster size, fragments, ztailpacking, metadata compression, or deduplication together. The current documented EROFS defaults use a physical cluster equal to the filesystem block size (typically 4 KiB) and disable advanced features to preserve random-access performance. Larger clusters can improve ratio/sequential reads but may harm random reads and increase memory use. `-Eall-fragments` is explicitly not recommended for general performance-sensitive use. `--compress-hints` is supported by current `mkfs.erofs` versions, but systemd-repart's documented `Compression=` interface does not pass a hints file; using it would require a deliberate alternate image-generation path or a reviewed systemd/br2-external integration change.

## 2. Proposed policy

The storage stack contains two distinct filesystem compression domains: EROFS for immutable `/usr`, and Btrfs for writable storage. The Btrfs domain consists of the persistent root filesystem mounted at `/` (which contains `/etc` and the `/var` subvolume) and a separate Btrfs filesystem mounted at `/home`. `/var` is **not** a separate GPT partition or Btrfs filesystem. Consequently, the root filesystem's Btrfs mount-level compression policy is shared by `/` and `/var`; `/var` cannot be assigned a different `compress=` mount option from the root subvolume. The separate `/home` filesystem can have its own compression policy.

EROFS is principally a read/decompression and small-file random-access question. Btrfs adds ongoing write-side CPU/latency, file updates, COW, checksums, metadata overhead and persistent-state behaviour. Benchmark the `/var` workload separately from other root workloads, but do not treat that workload separation as an independently selectable subvolume mount policy.

### 2.1 Immutable Host `/usr` — EROFS and small/random reads

**First candidates to measure:**

- EROFS LZ4;
- EROFS LZ4HC level 9, then a higher level only if size savings justify build time;
- the current EROFS Zstandard baseline with `Compression=zstd` and no explicit `CompressionLevel=` (record the actual resulting mkfs command/default level);
- EROFS Zstandard level 1 and one project-relevant higher level (record the exact syntax/version);
- optional LZMA or DEFLATE/libdeflate only if the first comparison shows image-size pressure that justifies testing their additional decoder cost.

**Initial hypothesis:** LZ4/LZ4HC is the latency-oriented baseline; Zstandard is a required comparison because the current systemd-repart interface documents it as a supported EROFS codec. EROFS documentation identifies LZ4 as the low-decompression-latency default and emphasizes small physical clusters for random-access workloads. LZ4HC is worth testing because stronger encoding can happen on the build machine while target decoding remains LZ4-compatible. Zstandard may offer a smaller image, but the CPU and latency trade-off must be measured on the actual RPi4 workload.

Use the default physical cluster (typically 4 KiB for this target) for the first codec comparison. The documented systemd-repart interface does not provide a direct cluster-size setting, so do not treat 8 KiB or larger clusters as a simple `.conf` toggle; test them only if a controlled `mkfs.erofs` path or reviewed integration makes that possible. Do not jump to large clusters such as 128 KiB or 1 MiB on the assumption that a larger unit is always more efficient; larger clusters can increase random-read latency and memory requirements.

This is a candidate policy, not an accepted production codec decision. The final choice must account for the complete stack, including the actual storage device, page cache, EROFS metadata, dm-verity verification, cold service start and steady-state cache behaviour.

### 2.2 Writable Btrfs storage — persistent root (`/`, including `/var`) and separate `/home`

Treat Btrfs compression as a first-class benchmark track alongside EROFS. Benchmark the persistent root Btrfs filesystem and the separate `/home` Btrfs filesystem as two filesystem-level compression domains. The `/var` directory is a subvolume within the persistent root filesystem: measure its journal, database/state, cache and service-data workloads separately, but apply the same mount-level compression setting to `/` and `/var`. Do not create a separate `/var` compression candidate or claim that a distinct `/var` mount option overrides the root filesystem's Btrfs compression setting.

#### What upstream documents

Btrfs transparent compression is applied to file extents in chunks (normally 128 KiB). Compression is performed when data is written; existing extents are not retroactively recompressed merely because a mount option changes. Compressed extents need decompression on reads, and compression increases extent/metadata overhead. Btrfs can parallelise compression chunks, but this does not mean a small Cortex-A72 workload will automatically benefit from high compression levels.

The documented Btrfs data codecs are:

- `zstd`, with levels `-15..15` on kernels that support the real-time negative levels (introduced in Linux 6.15); levels `1..15` are supported since Linux 5.1. Level 0 means the default, currently level 3.
- `lzo`, with no selectable level; intended as a fast, lower-ratio option.
- `zlib`, with levels `1..9`; generally slower, with a potentially higher ratio.
- no compression, as the control baseline.

These are candidate capabilities, not a claim that every option is enabled in the current merged OVOS kernel or available in the exact `mkfs.btrfs`. Validate kernel Kconfig/runtime support and `btrfs-progs` versions. Because the project kernel is based on Linux 7.3, negative Zstandard levels are expected to be upstream-version-compatible, but the actual merged config and runtime behaviour remain the acceptance gate. Treat negative levels as a runtime mount-option experiment: current `mkfs.btrfs --compress` documentation lists Zstandard levels 1–15, so do not assume `systemd-repart CompressionLevel=-5` is valid for initial image population.

#### Critical distinction: image-population compression versus runtime compression

`systemd-repart` documents `Compression=` and `CompressionLevel=` for Btrfs as well as EROFS. In the current systemd implementation, Btrfs formatting passes `--compress` to `mkfs.btrfs` only when a root directory is being populated (`CopyFiles=`/root input). If no files are copied during formatting, the compression setting is ignored. `mkfs.btrfs --compress` therefore governs initial image population; it does **not by itself prove** that later writes to the persistent root or `/home` will be compressed.

Runtime write compression is controlled by the effective Btrfs mount options, for example `compress=zstd:1`, `compress=zstd:-5`, `compress=lzo`, or `compress=zlib:1`. The precise mechanism must fit the actual boot/mount architecture: root mount options may be supplied through the kernel command line/initrd path, while `/home` may use a generated fstab entry or explicit mount unit. Do not assume that a repart `Compression=` value persists as a runtime mount policy.

**Important subvolume constraint:** Btrfs compression mount options are shared by all subvolume mounts belonging to the same Btrfs filesystem. The options selected for the first mounted subvolume take effect for that filesystem; a later mount of `/var` as another subvolume cannot establish an independent `compress=` policy. The root filesystem's effective compression setting therefore governs both `/` and `/var`. `/home`, being a separate Btrfs filesystem, can be configured and benchmarked independently. Verify filesystem identity as well as mount options on the booted target; do not interpret separate mount points as separate filesystems. Use `findmnt -no TARGET,SOURCE,FSTYPE,OPTIONS / /var /home` and confirm that `/` and `/var` resolve to the same Btrfs filesystem while `/home` resolves to its own filesystem.

Btrfs also supports persistent compression properties on individual inodes, but that is a narrower file-level mechanism, not a way to assign a separate subvolume-wide mount policy to `/var`. It should be considered only as a separately scoped experiment after the filesystem-level baseline is established; do not mix it into the initial codec matrix. The documented inode property does not provide a compression-level setting.

Prefer normal `compress=` over `compress-force=` as the starting point. Btrfs heuristics can skip likely incompressible data; `compress-force` can waste CPU trying to compress already-compressed or incompressible files. Compression is incompatible with `nodatacow`/`nodatasum` behaviour for the affected data, so any special NOCOW policy for databases, VM images or write-heavy files must be treated as a separate design decision rather than combined blindly with compression.

#### Initial codec/level matrix

Start with a controlled, manageable matrix. Do not run every level `-15..15` first. Use identical content, equivalent filesystem sizing, mount flags except for the compression variable, kernel, toolchain and storage medium. Run the root and `/home` filesystem candidates independently. Within the root filesystem, measure `/var` workloads separately from other root workloads while keeping the same mount-level compression setting for both.

| Variant | Runtime mount option | Purpose |
|---|---|---|
| B0 | no `compress=` | Uncompressed control |
| B1 | `compress=lzo` | Low-CPU / fast-compression candidate |
| B2 | `compress=zstd:-5` | Real-time Zstandard candidate; only where the kernel supports negative levels |
| B3 | `compress=zstd:1` | Fast low-level Zstandard candidate |
| B4 | `compress=zstd:3` | Upstream default-level baseline |
| B5 | `compress=zlib:1` | Low-level legacy/ratio comparison, only if built and useful |
| B6 | `compress=zstd:6` | Optional size-oriented candidate, only if B1–B4 show enough headroom |

Apply the matrix to the root Btrfs filesystem (thereby covering both `/` and `/var`) and separately to the `/home` Btrfs filesystem. Do not attempt to give `/var` a different mount-level compression option from `/`. Run the same matrix for initial image population only when it materially affects the pre-populated data. Record the actual `mkfs.btrfs` command and distinguish build-time compression ratio from the compression policy used for future writes. If `systemd-repart` invokes `mkfs.btrfs --compress` on a `CopyFiles=` source tree, record that level explicitly; do not infer it from a later mount option.

#### Filesystem and workload hypotheses (not decisions)

- **Persistent root `/` (including `/var`):** the root filesystem has one shared mount-level compression policy. Prioritise startup, package/update/maintenance operations, small config files, logs and service churn. Benchmark general root activity and `/var` activity as separate workload classes, but do not describe them as independently configurable compression domains.
- **`/var` workload within root:** prioritise write latency and sustained write load from journals, caches, databases/state, telemetry and service data. Measure p95/p99 write latency, CPU use, sync/flush time, physical bytes written and recovery after power interruption. These results inform the shared root-filesystem choice; they do not select a separate `/var` mount option.
- **`/home` (separate Btrfs filesystem):** prioritise capacity savings and interactive responsiveness for mixed user files. Use a representative mix including source/config/text, media, archives and already-compressed data. Its filesystem-level compression policy can be selected independently of the root filesystem. Compression should not waste CPU on incompressible content.

#### Measurements and acceptance

For each variant on each Btrfs filesystem, record:

- used bytes and compression ratio for the same logical dataset; metadata/extent overhead and free-space behaviour;
- cold and warm sequential read throughput, random/small-file open/read latency, and p50/p95/p99 where appropriate;
- sequential write, small/random overwrite, create/rename/unlink, `fsync`/`fdatasync`, and sustained mixed read/write latency;
- CPU time and utilisation attributable to compression/decompression, system responsiveness, memory/peak memory and thermal throttling;
- physical storage bytes read/written, I/O queueing and latency on the actual SD/USB storage used for release testing;
- startup and service activity, journal/log bursts, representative `/var` state updates, and audio/wake-word latency under contention;
- correctness, checksums, reboot/power-loss recovery, Btrfs scrub/check behaviour and successful image provisioning.

Within the root filesystem, report `/var` workload measurements separately from other root activity so that its write-heavy behaviour is visible, while making clear that both use the same filesystem compression mount option. Use a fresh equivalent filesystem for each candidate or ensure the test data has been rewritten under that candidate's compression policy. Merely remounting an existing filesystem with a different `compress=` option does not recompress existing extents. Avoid running destructive tests against a device containing valuable data. Repeat tests enough to report variance, and keep temperatures, CPU governor, free space, storage media and workload fixed.

**Initial hypothesis, not a decision:** begin with no compression, `lzo`, `zstd:-5`, `zstd:1`, and `zstd:3` on the root Btrfs filesystem (including `/var`) and on the separate `/home` filesystem. The best policy for the root filesystem must account for both general root activity and the write-heavy `/var` workload; `/home` can be evaluated independently. On an embedded Cortex-A72, the best default may be a fast Zstandard level or LZO rather than a high level; however, read-side decompression, actual data mix, storage bandwidth, and compression ratio can reverse that result.

### 2.3 Initrd/UKI — one compressed early-boot payload

Treat the initrd independently from EROFS. The initrd is a compressed archive unpacked during boot; it is not a random-access filesystem read workload.

Compare:

- the exact currently generated Zstandard artifact and level;
- Zstandard levels 1, 3 and 6, where supported by the build path;
- LZ4, only after verifying that the produced initrd format and the pinned kernel/boot chain support it end to end.

Record both compressed initrd size and final UKI size. Measure the entire boot chain, not just a userspace decompression microbenchmark. A smaller archive may take less time to read from boot storage, while a faster decoder may reduce CPU time once its bytes have been loaded. The balance depends on the actual storage path and kernel/initrd handoff.

Do **not** assume reducing Zstandard from a higher level to level 1 will materially speed up decompression. Zstandard documents decompression speed as broadly similar across compression levels, although it is not identical or strictly monotonic for every input. Changing codec from Zstandard to LZ4 is a different experiment and is more likely to produce a clear decoder-throughput change.

Keep the current Zstandard initrd until a complete A/B test shows that another option improves the target boot result within the image-size budget. Verify the exact kernel configuration for `CONFIG_RD_ZSTD` and/or `CONFIG_RD_LZ4` as appropriate; the relevant setting must be proven in the pinned kernel artifact, not inferred from a fragment.

### 2.4 Runtime and Portable Service images

The Layer 2 Runtime and Layer 3 Portable Service artifact format is not yet accepted as a production implementation. Do not pre-commit its compression algorithm before the format, integrity checks, update mechanism and activation path are fixed.

If these payloads are EROFS at runtime, reuse the EROFS random-read experiment rather than the archive experiment. If they are delivered as compressed archives or whole images, benchmark the actual installation/activation workflow. Keep compression metadata and tool/version information in their artifact manifests.

### 2.5 Download, release and update archives

For artifacts whose dominant concern is transfer/storage size and whose decompression is not on a latency-critical boot or audio path, Zstandard remains a strong candidate. Since compression occurs on the build machine, a higher compression level may be appropriate if it saves material bytes and the build-time cost is acceptable. Choose the level based on measured archive size and build cost; do not choose level 1 solely on the theory that its output necessarily decompresses much faster.

If an update is decompressed on-device, also measure installation CPU time, peak memory, write volume, activation time and recovery/rollback. Update integrity and signature/Verity validation are independent of the compression choice.

### 2.6 Kernel compression and swap compression are separate decisions

Do not conflate any of these with:

- the kernel Image compression/build setting, if used by the pinned boot path;
- Zstandard or LZ4 used to encode the initrd archive;
- EROFS data compression;
- zswap's runtime in-memory page compressor.

The current zswap investigation has its own LZO baseline and LZ4 alternative. It remains governed by `PERFORMANCE.md` and `ENCRYPTION.md`; this document must not silently change that policy.

## 3. What `lzbench` tells us — and what it does not

The supplied reference is [`inikep/lzbench`](https://github.com/inikep/lzbench). It is useful as a shortlist generator because the tool compresses and decompresses in memory and checks that the decoded content matches the input. The current README benchmark describes `lzbench 2.4`, built with GCC 15.2.0, running single-threaded on an AMD EPYC 9555P at 3.20 GHz under Ubuntu 26.04, with the Silesia corpus stored as `silesia.tar`.

A snapshot of selected rows from the README benchmark is below. The published `Ratio` is compressed size relative to the original input size, expressed as a percentage; lower is smaller. MB/s figures are from that benchmark machine, not the Raspberry Pi 4.

| Codec / setting | Compression MB/s | Decompression MB/s | Compressed ratio (%) | Interpretation |
|---|---:|---:|---:|---|
| LZ4 1.10.0 default | 550 | 3,832 | 47.60 | Very fast decode; larger output |
| LZ4HC 1.10.0 level 9 | 31.9 | 3,703 | 36.75 | Much smaller output; similar decode throughput; slower build |
| LZ4HC 1.10.0 level 12 | 10.4 | 3,813 | 36.45 | Only 0.30 percentage points smaller than level 9 in this corpus, at much lower build throughput |
| Zstandard 1.5.7 `--fast --1` | 453 | 1,707 | 41.01 | Fast mode; larger output than normal zstd level 1 |
| Zstandard 1.5.7 level 1 | 411 | 1,351 | 34.53 | Good ratio; slower decode than LZ4 in this test |
| Zstandard 1.5.7 level 5 | 126 | 1,172 | 29.60 | Smaller output; decompression in a similar order of magnitude to level 1 |
| Zstandard 1.5.7 level 8 | 61.8 | 1,301 | 28.17 | Smaller output; decode result is not monotonic with level |
| Zstandard 1.5.7 level 11 | 36.1 | 1,320 | 27.35 | Further size reduction; similar decode rate in this test |
| Zstandard 1.5.7 level 22 | 1.99 | 1,087 | 24.67 | Smallest of these outputs; very expensive to encode and not the fastest decode row |

### Evidence interpretation

1. In this benchmark, LZ4/LZ4HC decode throughput is around 2.7–2.8 times the Zstandard level-1 throughput. This is a useful reason to test LZ4 for latency-sensitive decompression, **not** a prediction of RPi4 speedup.
2. LZ4HC level 9 and level 12 decode at essentially the same speed in this test, while moving from level 9 to level 12 reduces the ratio only from 36.75% to 36.45%. That is a small gain in this dataset for a large build-time penalty. Level 9 is therefore a sensible starting candidate; the target image decides whether a higher level is worth retaining.
3. Zstandard compression levels change the compressed size substantially, but the displayed decompression results remain in the same broad range and are not monotonic. A lower zstd level should not be treated as a guaranteed decompression-latency optimisation.
4. This is an in-memory test of a large tarred corpus on a high-end x86-64 CPU. It does not measure filesystem metadata lookup, the open/stat/exec path for many small files, cold/warm page-cache effects, dm-verity, bootloader read speed or kernel initrd extraction. The numbers cannot be used as OVOS acceptance evidence.
5. `lzbench` supports ARM64 builds, but an ARM64 build capability is not the same thing as a published Raspberry Pi 4 result. Build/run it on the target (or use an equivalent native ARM64 test environment) before using it as target-specific evidence.

Independent upstream references (accessed 2026-10-18): [systemd-repart Compression=/CompressionLevel= documentation](https://www.freedesktop.org/software/systemd/man/262/repart.d.html), [systemd mkfs implementation showing `-z` construction](https://github.com/systemd/systemd/blob/main/src/shared/mkfs-util.c), [EROFS mkfs options](https://erofs.docs.kernel.org/en/latest/mkfs.html), [EROFS random-access and cluster-size guidance](https://erofs.docs.kernel.org/en/latest/faq.html), [Linux EROFS codec support](https://www.kernel.org/doc/html/latest/filesystems/erofs.html), [current erofs-utils `--compress-hints` documentation](https://kernel.googlesource.com/pub/scm/linux/kernel/git/xiang/erofs-utils/%2B/88fc3faa57f711e3900db0692489552c4883212c/man/mkfs.erofs.1), [lzbench README](https://github.com/inikep/lzbench/blob/master/README.md), and [Linux initramfs compression configuration](https://github.com/torvalds/linux/blob/master/usr/Kconfig). For Btrfs, see the [upstream compression guide](https://btrfs.readthedocs.io/en/latest/Compression.html), [mount options](https://btrfs.readthedocs.io/en/latest/ch-mount-options.html), [subvolume mount-option behaviour](https://btrfs.readthedocs.io/en/latest/Subvolumes.html), [inode compression properties](https://btrfs.readthedocs.io/en/latest/btrfs-property.html), [mkfs.btrfs compression documentation](https://btrfs.readthedocs.io/en/latest/mkfs.btrfs.html), [systemd-repart compression settings](https://www.freedesktop.org/software/systemd/man/262/repart.d.html), and [systemd Btrfs mkfs argument construction](https://github.com/systemd/systemd/blob/main/src/shared/mkfs-util.c). The historical OVOS Buildroot commit is not used as evidence for current capabilities. Pin the actual deployed revisions and versions in the experiment report.

## 4. Measurement programme

### 4.1 Freeze the baseline

For each run, record:

- exact Buildroot and `br2-external` revisions;
- exact kernel source revision, merged kernel config and kernel/UKI hashes;
- exact systemd, mkosi, `mkfs.erofs`/`erofs-utils`, zstd and lz4 versions;
- actual compression algorithm, level, cluster size and any dictionary/window-related setting;
- source-tree/rootfs manifest and file count;
- final EROFS, initrd, UKI and full-disk-image byte sizes and SHA-256 hashes;
- physical RPi4 model/RAM, storage medium and interface (test SD and USB separately), firmware, cooling/thermal state and CPU governor;
- for Btrfs: exact `mkfs.btrfs`/`btrfs-progs` version, effective mount options for the root filesystem (including `/var`) and `/home`, compression level, filesystem identity/UUID for `/`, `/var` and `/home`, whether compression applies only during image population or also at runtime, and the dataset rewrite method;
- whether the cache was cold or warm and how that state was produced.

Do not compare images built from different contents, kernel configs, verity states, filesystem sizing or storage media and then attribute the difference to compression.

### 4.2 EROFS candidates

Build each candidate from the same immutable `/usr` input and leave dm-verity and other image-integrity mechanisms enabled for every candidate. First reproduce the currently reported `Compression=zstd` baseline, then use the current `systemd-repart` path for the primary codec comparison, and record the exact mkfs invocation and versions. Before each run, verify that the deployed systemd-repart accepts the selected `Compression=` value, that the actual `mkfs.erofs` build contains that codec, and that the target kernel has its decoder enabled.

| Variant | Algorithm/level | Cluster size | Purpose |
|---|---|---|---|
| E0 | Current reported baseline: `Compression=zstd`, no explicit level | Default | Capture actual mkfs command and implicit default level first |
| E1 | No compression (`Compression=` omitted) | Default | Establish raw-size and no-decompression baseline |
| E2 | LZ4 | Default | Low-decompression-latency baseline |
| E3 | LZ4HC level 9 | Default | Build-time effort vs image-size savings while retaining LZ4 decoding |
| E4 | Zstandard level 1 | Default | Compare against current Zstandard baseline and LZ4/LZ4HC |
| E5 | Zstandard at a selected higher level (e.g. 3) | Default | Quantify incremental size savings and build cost |
| E6 | LZ4HC higher level (only if worthwhile) | Default | Quantify diminishing returns |
| E7 | LZMA or DEFLATE/libdeflate (optional) | Default | Explore only if image-size pressure warrants higher decoder cost |
| E8 | Winning codec(s), non-default cluster | Only via a separately controlled mkfs path | Not a documented direct `repart.d` setting; isolate cluster-size effects |

The documented systemd-repart interface supports the codec and level through `Compression=` and `CompressionLevel=`; it does not directly expose every `mkfs.erofs` option. For each build, inspect the actual `systemd-repart` log and confirm the exact `mkfs.erofs -z...` command. Per-file hints, explicit `-C` cluster sizing, and advanced `-E` options need a separately reviewed path and must not be presumed active. The complete EROFS/Verity image path remains only partially accepted.

### 4.3 Workloads for EROFS

Measure both cold and warm cache because compression is mainly paid when compressed blocks must be read/decompressed, while cached pages can hide codec differences. Include:

- systemd boot and service activation from cold boot;
- repeated `stat`, `open`, short `read`, dynamic-loader and execute paths for the exact small files touched during startup;
- a traversal/open/read of the complete Host `/usr` tree with a recorded, stable file list;
- cold startup of representative Layer 2 Python modules/services when a Runtime test image exists (Layer 1 itself intentionally has no Python);
- normal boot and service starts with dm-verity enabled;
- a representative contention case with CPU and storage activity, while protecting audio/wake-word measurements.

Record at least median and p95 for file-operation batches, service start, and boot milestones, plus CPU cycles/task-clock where available, page faults, physical read bytes, EROFS image size, memory/peak memory, and audio/wake latency. Use at least 20 repeated cold-boot observations per candidate where feasible; record sample count, outliers, temperature and governor. If the difference is smaller than run-to-run variance, do not promote a winner based on the mean alone.

Use a temporary diagnostics/test image or an external tool environment. Do not add `lzbench`, `perf`, debuggers or other benchmark utilities to production Layer 1 merely to conduct the experiment.

### 4.4 Initrd/UKI candidates

Hold all other build inputs constant. For each candidate, record:

- uncompressed cpio size and file count;
- compressed initrd size and final UKI size;
- the actual decoder feature selected in the pinned kernel configuration;
- boot-stage timings from firmware/UKI entry through initrd, PID 1, `basic.target`, audio readiness and OVOS-ready;
- CPU/time attributable to kernel/initrd startup where instrumentation permits;
- physical cold boot, repeated enough to separate small improvements from storage/thermal noise;
- successful normal boot, recovery and Secure Boot/Verity checks.

Compare end-to-end boot outcomes. A synthetic decompressor benchmark is a supporting signal only. Preserve a bootable known-good artifact and ensure every candidate can be rolled back.

### 4.5 Btrfs benchmark

Use the Btrfs matrix in §2.2. Test the persistent root filesystem and `/home` independently because they are separate Btrfs filesystems. Within the root filesystem, measure `/var` workloads separately from other root workloads, while applying the same mount-level compression setting to both subvolumes. Keep compression as the only changed variable for each filesystem-level A/B comparison. Verify both the populated filesystem and runtime mount options; the build-time `Compression=` setting is not evidence of runtime compression. Confirm that `/` and `/var` identify the same Btrfs filesystem and that `/home` identifies a separate one. Use `compsize` where available plus `btrfs filesystem usage`/`du` and I/O counters to distinguish logical size, compressed data, metadata and physical writes. Ensure test data is rewritten under each variant. Include the actual application workload and storage device; generic codec throughput alone is insufficient.

### 4.6 Native codec benchmark

Run `lzbench` on the RPi4 (or an equivalent ARM64 target with matching compiler/runtime constraints) to compare codec behaviour on:

1. `silesia.tar`, for a comparable public corpus;
2. the actual uncompressed initrd cpio payload;
3. a representative archive/corpus made from the exact Host `/usr` tree and, once available, the Layer 2 Runtime tree.

This is still a codec microbenchmark: it does not replace the EROFS and boot tests. Include the exact lzbench and codec revisions, build flags, single/multi-thread mode and raw output with the issue evidence.

## 5. Promotion and rollback gate

- [ ] The candidate payloads are identical across variants and the build inputs are pinned.
- [ ] The root Btrfs filesystem (including `/var` workloads) and separate `/home` Btrfs filesystem have independent filesystem-level results for compression ratio, write/read latency, CPU cost and storage I/O. `/var` workload results are reported separately but are not presented as a separate subvolume mount-option policy; image-population and runtime settings are recorded separately.
- [ ] The current partition definition, `systemd-repart` version, exact `mkfs.erofs` version/help, and generated mkfs invocation prove support for the selected codec and level; no capability is inferred from the historical Buildroot link.
- [ ] EROFS integrity checks succeed; dm-verity and boot trust checks still pass.
- [ ] Codec comparison is separated from optional fragments, ztailpacking, dedupe, metadata compression, per-file hints and cluster-size experiments; settings not exposed by systemd-repart are clearly identified as custom-path experiments.
- [ ] The merged target kernel config/artifact demonstrably supports the chosen EROFS and initrd decoders.
- [ ] Cold and warm small-file workloads have been measured, rather than inferred from `lzbench` throughput alone.
- [ ] Boot, service-start, image-size and audio/wake results are reported as a comparison matrix with sample counts and p50/p95 where applicable.
- [ ] The team has set acceptable regression/size thresholds **before** choosing the winner.
- [ ] The winning artifact is reproducibly built, hashed and boot-tested; the previous artifact remains available for rollback.
- [ ] The chosen parameters and rationale are recorded in the artifact manifest and canonical project docs.

Do not mark compression research complete merely because an image builds or `lzbench` completes. A codec is promoted only if it meets the project's previously declared size budget and does not introduce unacceptable regressions in the actual target's cold-path latency, responsiveness, integrity validation or recovery.

## 6. Current conclusion

- Do not retain a blanket policy of Zstandard everywhere simply because it compresses well.
- Do not blanket-switch every artifact to LZ4 either.
- **For EROFS `/usr`, start with LZ4/LZ4HC and small 4 KiB physical clusters as the read-latency hypothesis.**
- **For the initrd, benchmark the existing Zstandard settings against LZ4 in the full boot path; changing zstd level alone is unlikely to be the most reliable decode-speed lever.**
- **For Btrfs, no compression policy is selected yet.** Benchmark the persistent root filesystem (including `/var` workloads) and separate `/home` filesystem independently, beginning with no compression, LZO and low-level Zstandard. `/var` shares the root filesystem's mount-level compression policy; do not treat it as an independently configurable Btrfs filesystem. Test runtime mount compression separately from build-time image population.
- **For release/update archives, select Zstandard level by size/build-cost tradeoff unless on-device decompression is shown to be latency-critical.**
- Keep the final algorithm/level open until measured with the exact OVOS artifacts on the physical target.

---

## 7. New image-format decision — 2026-10-20

The project selected raw EROFS + Verity images for distributed Layer 2 Runtime and Layer 3 Portable Service artefacts (Decision A2). This fixes the image-form direction but does **not** select the EROFS compression codec/level, cluster tuning, or the final storage/update partitioning. Retain the artifact-specific EROFS comparisons above; the current Host `/usr` compression winner and Runtime/service image settings must be measured independently on the target.

The seed source and installed image copies have different storage roles. A boot-side seed duplicates the payload while it is being installed; A/B retains multiple installed versions; update staging can require additional temporary space. Measure compressed/uncompressed image payload, Verity overhead, source and target filesystem space, download/acquire size, install I/O and cold Portable Service start. Do not remove seeds automatically until factory reset/offline recovery is defined, but do not reserve an undersized ESP for large images without an explicit sizing test.
