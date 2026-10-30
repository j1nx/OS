# OpenVoiceOS Immutable OS Performance Architecture

**Document type:** GitHub issue body  
**Status:** PARTIAL — promotion policy defined; workload evidence remains incomplete  
**Primary target:** Raspberry Pi 4 / BCM2711, aarch64 / Cortex-A72  
**Kernel status:** `7.3.0-rc7-ovos-rt` PREEMPT_RT candidate clean-built and booted in QEMU; exact config/artifact provenance, physical RPi4 and performance acceptance remain open  
**Userspace:** Buildroot + systemd + mkosi + UKI; glibc  
**OVOS application:** Python; CPython optimisation is a separate track  
**Milestone:** Parallel performance and resource-management track  
**Reviewed:** 2026-10-30  
**Related documents:** [README](README.md), [development status](DEVELOPMENT.md), [architecture](ARCHITECTURE.md), [roadmap](ROADMAP.md), [security](SECURITY.md), [encryption](ENCRYPTION.md), [compression](COMPRESSION.md), [TODO index](TODO/README.md), [service hardening](TODO/SYSTEMD-SERVICE-HARDENING.md), [image/update chain](TODO/IMAGE-UPDATE-CHAIN.md)

---

## 1. Performance objective

OVOS is a voice appliance. Its critical performance requirement is not maximum benchmark throughput in isolation; it is reliable responsiveness after long idle periods and under system contention.

Performance priorities are:

1. wake-word responsiveness;
2. deterministic progress of audio and command paths;
3. protection of critical services under contention;
4. useful total throughput outside the critical path;
5. early detection of resource pressure;
6. workload containment;
7. automatic recovery;
8. low idle overhead;
9. predictable long-duration behaviour.

The governing principle is:

> **Optimise the critical voice path first, then maximise useful throughput everywhere else.**

---

## 2. Workload classes

```text
HARD / LOW-LATENCY
    audio ingress
    wake-word detection
    selected low-level native event threads

SOFT REAL-TIME / INTERACTIVE
    message dispatch
    STT startup
    intent handling
    TTS startup
    GUI interaction

THROUGHPUT
    LLM inference
    embeddings
    indexing
    large transformations

BACKGROUND
    downloads
    cache rebuilds
    maintenance
    logging / housekeeping
```

Only a small subset belongs in hard real-time scheduling.

---

## 3. Linux 7.3 + PREEMPT_RT

The project has clean-built and booted a `7.3.0-rc7-ovos-rt` PREEMPT_RT candidate in QEMU. System-wide PipeWire/WirePlumber service and machine-profile smoke tests have also been exercised in QEMU. These are useful implementation results, but they do not establish physical audio capture/playback, XRUN behaviour or a latency improvement: the QEMU environment does not provide the physical RPi4 audio path. Exact source/configuration-to-kernel/UKI provenance still requires reconciliation, and physical RPi4, comparative latency, throughput, thermal and long-duration acceptance remain open. Record exact source and artifact hashes for each test.

The objective is not to make all OVOS processes real-time. It is to ensure that critical native paths can get bounded latency while normal services retain scheduler fairness and total throughput.

The intended combination is:

```text
Linux 7.3
  + PREEMPT_RT
  + normal scheduler / EEVDF
  + cgroup v2
  + uclamp
  + cpusets / affinity
  + PSI
  + systemd-oomd
  + watchdogs
  + measured recovery
```

### Production rule

Keep a reproducible known-good non-RT image as the **pre-RT baseline** and preserve the currently booting PREEMPT_RT candidate as a separate artifact. The RT candidate has been built and booted in QEMU, but its exact effective configuration must still be tied to the tested kernel/UKI and reconciled with the separately supplied merged `.config`. Do not claim that RT is “faster” from a kernel identity, one scheduling-priority observation or a synthetic benchmark alone. After provenance and physical hardware acceptance, compare identical workloads across the non-RT baseline, PREEMPT_RT alone, and PREEMPT_RT plus measured OVOS policy.

---

## 4. Real-time scheduling policy

### Do not make Python globally SCHED_FIFO

The application layer is Python. Global real-time scheduling would create unacceptable risks around blocking I/O, memory allocation, locks, garbage collection and third-party native extensions.

Preferred policy:

```text
Python services
    -> normal scheduler + cgroup controls + uclamp

small native critical thread
    -> RT policy only where measured and justified
```

### SCHED_FIFO / SCHED_RR

Use only for bounded, measured work with clear resource ownership. Never assign a FIFO/RR policy to an entire Python service by default. An RT task that loops or blocks can starve ordinary userspace; normal fair-class CPU weights/quotas are not a universal safety mechanism for RT tasks. Keep the RT execution context minimal and retain a global non-RT execution reserve.

### SCHED_DEADLINE

Keep as a later research topic after the simpler cgroup/uclamp/RT model is instrumented and understood.

### RT hot-path constraints

A true low-latency thread should avoid unbounded:

- filesystem I/O;
- network I/O;
- memory allocation;
- locks with unknown contention;
- long-running computation.

---

## 5. CPU-specific compilation

Raspberry Pi 4 uses Cortex-A72-class cores. The target image should therefore be CPU-specific rather than generic AArch64.

C/C++:

```text
-mcpu=cortex-a72
```

Rust:

```text
-C target-cpu=cortex-a72
```

Do not use `-mcpu=native` in cross compilation because that would couple the artifact to the build machine.

### Baseline optimisation

The project source policy is:

```text
Cortex-A72
+ O2
+ hardening
```

Then benchmark:

```text
O3
ThinLTO
PGO
BOLT
```

only where a component justifies them.

Global O3 is deliberately avoided because larger code can increase instruction-cache and memory pressure and may worsen startup-heavy workloads even where hot loops improve.

---

## 6. LLVM / Clang / LLD

The userspace performance research recommends Clang/LLVM and LLD where they are compatible with the Buildroot package and toolchain requirements.

The adoption sequence should be:

```text
current GCC path
      |
      v
Clang/LLD compatibility test
      |
      v
representative package benchmark
      |
      v
service/runtime validation
      |
      v
selective production adoption
```

Do not switch every package merely because Clang is attractive. The decision should be based on generated code, build reproducibility, diagnostics, LTO compatibility, binary size and runtime measurements.

---

## 7. C/C++ policy

Existing mature C/C++ components are not automatic Rust rewrite targets.

The default is:

```text
KEEP + HARDEN + OPTIMISE
```

Use compiler/linker hardening where Buildroot does not already supply the equivalent:

```text
-fstack-protector-strong
-D_FORTIFY_SOURCE=3
-fPIE / -pie
-Wl,-z,relro
-Wl,-z,now
-Wl,--as-needed
```

Avoid duplicate flag injection when the Buildroot toolchain already provides the same protection.

Selective experiments include:

```text
-fno-semantic-interposition
-ftrivial-auto-var-init=zero
-fsanitize=cfi
-fsanitize=shadow-call-stack
```

These require per-package ABI/runtime testing.

---

## 8. Rust policy

Rust is the preferred language for suitable **new low-level OS components** where safety and maintainability benefit from it.

It is not a target for converting OVOS application code.

Production Rust baseline:

```toml
[profile.release]
opt-level = 3
lto = "thin"
codegen-units = 1
panic = "abort"
strip = "symbols"
debug = false
```

Benchmark against O2 + ThinLTO as well. Do not assume O3 wins.

For new OVOS Rust OS components:

```rust
#![deny(unsafe_code)]
```

by default, with narrowly scoped and justified unsafe sections where unavoidable.

Use Buildroot's Cargo infrastructure rather than creating a separate build universe.

---

## 9. uutils strategy

The most relevant first Rust replacement is coreutils.

Current policy:

```text
GNU -> uutils
```

only after:

1. exact Buildroot support/version is checked;
2. the package is built reproducibly;
3. compatibility is tested;
4. startup/RSS/I/O performance is measured;
5. boot and recovery scripts pass.

The safe migration path is:

```text
private install path
      |
      v
compatibility tests
      |
      v
selected command replacement
      |
      v
production PATH switch
```

Do not replace every utility in one build.

The latest stable uutils/coreutils release listed by upstream at this review (2026-10-18) is [0.12.0, released 2026-09-17](https://github.com/uutils/coreutils/releases). It is a realistic candidate for selective adoption, but the project must pin the exact release and pass OVOS-specific GNU-compatibility, script, performance and security tests before switching production paths.

---

## 10. Userspace minimisation as performance work

Removing code is often more valuable than optimising it.

The production image should exclude:

```text
compiler toolchains
headers
Cargo / rustc tooling
git
build systems
debuggers
tracing utilities
unused shells
duplicate admin utilities
GPU demos
package managers
development libraries
```

unless a real runtime dependency proves otherwise.

The BusyBox removal programme should be staged:

1. keep alternatives and verify the dependency graph;
2. build without BusyBox;
3. remove duplicate implementations;
4. measure and validate the production image.

The goal is not the smallest possible byte count; it is the smallest coherent set of runtime capabilities.

---

## 11. cgroup v2 and service resource classes

Use explicit systemd slices/service resource control.

**Implementation status:** the slice names below are an intended design. Do not treat the hierarchy, numeric weights, memory reservations, oomd policy or RT priorities as already deployed. Verify what the current image exposes through `/sys/fs/cgroup` and the actual unit properties before adding drop-ins.

Suggested classes:

```text
ovos-critical
    wakeword / critical audio / core control path

ovos-interactive
    message dispatch / STT startup / TTS startup

ovos-ai
    LLM / inference / embeddings

ovos-background
    downloads / cache / maintenance
```

Resource controls should be introduced in this order:

1. resource accounting;
2. CPU weighting;
3. memory accounting;
4. memory protection;
5. IO weighting/containment;
6. hard caps only where justified.

The baseline principle is to prevent a runaway background workload from starving the critical voice path without making the entire machine artificially underutilised. Introduce accounting first, then weights and limits in separate commits. Use `CPUWeight=` for relative fair-class priority and `CPUQuota=` only when there is a measured need for a hard ceiling. `CPUUClampMin=`/`CPUUClampMax=` are targeted tuning knobs, not substitutes for RT scheduling. Validate that the selected directives exist in the pinned Buildroot/systemd version. Keep the default scheduler topology and all four Pi 4 cores available initially; do not begin with isolated CPU partitions.

---

## 12. Memory policy

Use cgroup v2 memory controls with explicit intent.

```text
memory.min
    tiny reservation for truly critical buffers

memory.low
    important but reclaimable services

memory.high
    runaway brake

memory.max
    hard containment for selected AI/background workloads
```

Do not disable swap globally as a blanket rule. Keep critical working sets resident through measured limits while allowing lower-priority workloads to use swap/zswap under pressure where that improves overall resilience.

Keep an OS recovery reserve so that systemd, journald and recovery services retain enough memory to act.

### 12.1 zswap-first policy

**Architecture direction:** enable Linux zswap as the compressed in-memory tier ahead of a disk-backed swap device. Do not add zram as a second tier. The design prioritises useful memory reclamation and graceful degradation under pressure, not a claim that disk swap will never be used.

Zswap can avoid writing a page to the backing device while that page is stored in its compressed pool. It can still write pages to backing swap when a page is incompressible, when the pool cannot accept more entries, or when reclaim/shrinker policy evicts cold data. A full pool is therefore a trigger for fallback, not a reason to disable swap or assume the system is protected from OOM.

The current prototype defines a 1 GiB raw GPT backing partition labelled `OVOS-SWAP-RAW`. It is not intended to be used directly as plaintext swap. A source-controlled `ovos-swap-cryptsetup.service` creates a per-boot dm-crypt mapping using ephemeral key material from `/dev/urandom`; the corresponding mapper device is then activated as swap. Activation, reboot, stop and restart behaviour have been exercised in QEMU. Physical-device behaviour, failure-path coverage and production acceptance remain open. Partition capacity is not a write-rate control: resizing it does not itself reduce write traffic, so measure actual backing writes and peak swap use before changing the 1 GiB baseline.

### 12.2 Initial cap and kernel configuration

Use a percentage of kernel-managed RAM rather than a fixed zswap pool size. The current QEMU observation is zswap enabled with LZ4, a 20% pool cap, a 90% accept threshold and the shrinker disabled. These are observed prototype values, not a production selection. The candidate comparison remains 10%, 15% and 20%, using the same representative workload and backing-swap configuration. No reduction in block-device swap writes has yet been demonstrated. The following values describe the observed QEMU state, not an accepted default:

```text
zswap.enabled=1
zswap.max_pool_percent=20
zswap.accept_threshold_percent=90
```

`max_pool_percent` limits the compressed pool's memory consumption as a percentage of `totalram_pages()`; it is not the maximum amount of original, uncompressed application data that can be represented. It scales with the RAM the kernel manages, not with moment-to-moment free memory. Firmware/GPU reservations and other kernel reservations mean the number can be lower than the board's advertised physical RAM.

For intuition only, a 20% cap is approximately 410 MiB on 2 GiB of kernel-managed RAM, 819 MiB on 4 GiB, or 1.64 GiB on 8 GiB. The pool is a ceiling, not a reservation or an instruction to fill that much RAM. Compare 10%, 15% and 20% on the actual RPi4 workload before locking a production value. Do not assume compression ratios from other deployments will match OVOS.

The current QEMU observation uses LZ4. Keep that as the observed prototype baseline and compare other supported compressors only as separate experiments. Choose based on CPU time, compression ratio, memory pressure, backing-swap writeback and audio/wake latency together—not compression ratio alone. Avoid changing several compression parameters in one experiment.

Kernel-fragment/configuration candidates to inspect against the exact `rpi-7.3.y` checkout:

```text
CONFIG_ZSWAP=y
CONFIG_ZSWAP_DEFAULT_ON=y
# The current QEMU prototype uses LZ4; verify the effective runtime setting.
# The shrinker is currently disabled; benchmark it separately where supported.
```

The pressure-aware zswap shrinker is distinct from the static pool cap and remains disabled in the current QEMU observation. Test it as a separate variant where the pinned kernel supports it. Confirm symbols, dependencies, supported compressor names and effective values in the target kernel's merged `.config`, extracted kernel config and runtime sysfs; do not trust a fragment alone. The kernel command line should contain only parameters supported by the pinned kernel.

Keep `accept_threshold_percent=90` initially. This is hysteresis: after the pool has reached its maximum, zswap waits until the pool has drained to the specified fraction of the limit before accepting new pages again. It is not a desired steady-state pool target.

### 12.3 Backing swap, confidentiality and critical services

Zswap is compression, **not encryption**. Pages that leave the pool can still be written to the backing swap device. The QEMU prototype uses the per-boot randomized dm-crypt mapping described above, so the raw `OVOS-SWAP-RAW` partition is not directly activated as swap. The mapping key is ephemeral and is not persisted. This is a prototype, not yet production acceptance: test missing/failed mapping, service restart, reboot, shutdown, corrupted partition, swap activation ordering and physical RPi4 behaviour. Do not replace the project-owned service/unit flow with a generic `crypttab` assumption without a separate implementation decision.

Do not globally set `memory.zswap.writeback=0` as a shortcut to eliminate swap writes. Cgroup writeback-disabled mode can prevent forward progress for repeatedly rejected or incompressible pages under high pressure. A per-cgroup trial for a latency-critical service is a later option only if real traces show backing-swap I/O harms the voice path, and only with a tested memory ceiling, pressure response and failure-recovery plan.

`systemd-oomd` and PSI remain required parts of the memory-pressure design, not substitutes for swap. Validate the exact systemd build, cgroup-v2 controllers, PSI availability, monitored slices and kill policy. Keep enough swap for pressure handling unless workload testing proves a different configuration is safer.

### 12.4 Measurement plan and promotion gate

Compare at minimum:

1. Baseline: current disk swap without zswap tuning.
2. Current observed QEMU prototype: LZ4, 20% cap, 90% accept threshold, shrinker disabled, with the same encrypted backing-swap prototype.
3. Sensitivity runs: 10%, 15% and 20% caps; test the shrinker as a separate factor, then compare other supported compressors if there is a reason to do so.
4. Optional diagnostic only: no disk swap or per-cgroup writeback-disabled mode, used to characterise failure behaviour—not as a production default.

Record before/after deltas for `/proc/vmstat` (`pswpin`, `pswpout`, and zswap counters where exported), per-cgroup `memory.stat` (`zswap`, `zswapped` where available), swap use, zswap statistics, PSI, cgroup `memory.events`, storage writes/latencies and CPU time. Correlate the counters with wake-word p95/p99/p99.9, audio XRUNs, PipeWire/WirePlumber health, service readiness and thermal/frequency state. Some counters are only available when supported by the kernel; do not add debugfs to production just to obtain a metric.

Exercise idle operation, startup bursts, STT/TTS, representative LLM/model loads, page-cache churn, incompressible allocations, prolonged memory pressure, rapid swap-in/out and recovery after the offending workload is shed. Run the required soak tests. Accept the change only if disk writes meaningfully decrease without unacceptable CPU cost, voice/audio latency regression, reclaim stalls, OOM containment failures or loss of recovery reserve.

References:
- Chris Down, [*Debunking zswap and zram myths* (24 March 2026)](https://chrisdown.name/2026/03/24/zswap-vs-zram-when-to-use-what.html)
- Linux kernel documentation, [zswap](https://www.kernel.org/doc/html/latest/admin-guide/mm/zswap.html)
- Linux kernel documentation, [zram](https://www.kernel.org/doc/html/latest/admin-guide/blockdev/zram.html)
- Linux kernel documentation, [cgroup v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html)
- systemd 262, [systemd-oomd](https://www.freedesktop.org/software/systemd/man/262/systemd-oomd.service.html), [oomd.conf](https://www.freedesktop.org/software/systemd/man/262/oomd.conf.html)
- systemd 262, [crypttab](https://www.freedesktop.org/software/systemd/man/262/crypttab.html), [systemd-repart](https://www.freedesktop.org/software/systemd/man/262/systemd-repart.html)

---

## 13. PSI and systemd-oomd

Pressure Stall Information should be treated as a control signal rather than a debugging curiosity.

Use it to observe:

- CPU pressure;
- memory pressure;
- IO pressure.

Combine PSI with `systemd-oomd` and cgroup boundaries so the system reacts before global collapse.

The key performance question is not merely “did OOM happen?” but:

> **Did the system remain responsive enough to recover?**

---

## 14. Audio path performance

The audio path is the most latency-sensitive subsystem.

Target chain:

```text
kernel / ALSA
     |
     v
PipeWire
     |
     v
WirePlumber
     |
     v
logical OVOS audio role
```

Measure:

- ALSA/PipeWire startup;
- audio device open time;
- first audio frame;
- steady-state playback;
- steady-state capture;
- XRUN count;
- CPU usage;
- memory usage;
- scheduler latency under contention.

Compare standard and PREEMPT_RT images using identical workloads. The system-wide PipeWire/WirePlumber service startup and machine-profile gating have passed QEMU smoke tests on the RT candidate; the VM has no emulated ALSA sound card, so these tests do not establish capture/playback or latency improvement.

Do not infer RT benefit from a synthetic benchmark without real audio measurements.

---

## 15. Boot performance

Measure timestamps for:

```text
firmware
UKI/kernel entry
initrd
systemd PID 1
basic.target
audio stack
network-online
OVOS service start
OVOS ready
```

The headline metric is:

```text
power-on -> OVOS ready
```

Also record:

- initrd size;
- compressed UKI size;
- rootfs size;
- file count;
- ELF binary count;
- shared library count.

Startup-heavy improvements should not be evaluated only on steady-state throughput.

---

## 16. Messagebus-adjacent OS performance

The OVOS messagebus implementation itself is outside this OS performance document. The surrounding operating-system path should still be measured:

```text
Unix sockets
network sockets
systemd activation
D-Bus interactions
epoll
timerfd
eventfd
pipe
shared memory
```

Targets:

- minimum median latency;
- predictable p95/p99 latency;
- low CPU overhead;
- stable behaviour under contention.

---

## 17. Filesystem performance

The filesystem roles are no longer an open `ext4 + integrity` versus `EROFS + Verity` choice. The selected immutable Host `/usr` direction is EROFS + dm-verity. The persistent root is Btrfs and contains `/var` as a Btrfs subvolume; `/home` is a separate Btrfs filesystem/partition. Compression and storage-performance testing must keep these roles distinct:

- **Host `/usr`:** compare supported EROFS compression modes and levels while retaining the selected Verity/integrity contract.
- **Persistent root `/` and `/var`:** benchmark the Btrfs root filesystem and representative `/var` workloads separately, without treating `/var` as an independent partition or filesystem.
- **`/home`:** benchmark the separate Btrfs filesystem independently.

Measure cold reads, startup-heavy small-file access, page-cache behaviour, image size, update transfer size, write amplification, compression CPU cost and recovery behaviour. See [`COMPRESSION.md`](COMPRESSION.md) for the detailed matrix. Do not reopen the selected filesystem layout through a benchmark result alone; any architectural change requires an explicit decision.

---

## 18. Allocator strategy

Do not assume one allocator is best for every workload.

The benchmark matrix should compare, where technically feasible:

```text
glibc allocator
jemalloc
mimalloc
Scudo
```

The comparison should measure:

- RSS;
- peak RSS;
- allocation-heavy CPU time;
- fragmentation;
- tail latency;
- startup cost;
- long-duration stability.

The default should remain glibc until the evidence supports an alternative. For OVOS, allocator experiments should be performed as isolated Layer 2 Runtime variants and promoted only after measurements on representative Python service workloads, not by changing Layer 1 globally.

---

## 19. Selective LTO / PGO / BOLT

Use an optimisation escalation ladder:

```text
A72 + O2
    |
    v
A72 + ThinLTO
    |
    v
A72 + PGO
    |
    v
A72 + PGO + BOLT
```

Good PGO/BOLT candidates are:

- large hot binaries;
- long-lived processes;
- stable workloads;
- high CPU consumers.

Poor candidates are:

- tiny one-shot tools;
- rarely used binaries;
- unpredictable workloads.

Every optimisation stage must retain reproducibility and security properties.

---

## 20. Benchmark dimensions

Every candidate must be compared against the current baseline.

| Dimension | Measurement |
|---|---|
| Startup | mean / median / p95 / p99 |
| CPU | steady state and contention |
| RSS | 1 s / 10 s / 60 s / long-duration |
| Peak RSS | maximum resident set |
| Page faults | minor / major |
| Syscalls | count + latency where useful |
| Binary size | stripped and installed |
| Shared libs | count / size / duplication |
| Boot | power-on -> OVOS ready |
| Service startup | unit start -> ready |
| I/O | throughput + CPU |
| Audio | first frame + XRUNs |
| Long run | 24h / 72h / 7d / 14d where appropriate |
| Security | hardening/sandbox regression |
| Reproducibility | artifact identity / deterministic outputs |

---

## 21. Utility benchmark set

Startup:

```text
true
false
echo
cat /dev/null
ls /tmp
mkdir /tmp/testdir
rm -rf /tmp/testdir
```

I/O:

```text
cat
cp
mv
tee
wc
sort
head
tail
dd
```

Data sizes:

```text
4 KiB
64 KiB
1 MiB
64 MiB
1 GiB
```

Record throughput, CPU%, syscalls and RSS.

---

## 22. Security-aware performance benchmarking

Optimisation is not accepted if it weakens security.

For every candidate binary, check:

```text
PIE
RELRO
NOW
GNU_STACK
stack protector
FORTIFY
CFI where enabled
ShadowCallStack where enabled
SUID/SGID surface
file capabilities
systemd sandboxing
syscall policy
```

For services, `systemd-analyze security` is a diagnostic input, not the optimisation objective. The target is minimum required privilege with correct functionality. The detailed acceptance contract for Portable Services, sysext and confext is in [`TODO/SYSTEMD-SERVICE-HARDENING.md`](TODO/SYSTEMD-SERVICE-HARDENING.md).

Hardening directives must be evaluated together with the separate PREEMPT_RT and voice-path requirements. `RestrictRealtime=yes` is the baseline for ordinary daemons, but it must be explicitly reviewed/relaxed for the small set of approved audio/listener/native services that genuinely require real-time scheduling. Do not globally relax real-time controls or broadly grant `CAP_SYS_NICE`, hide devices, or narrow syscalls without validating the actual service role. Audio/listener exceptions must remain per-service, capability-minimal and validated with physical RPi4 latency/XRUN tests. Conversely, do not grant RT privileges to general Python/application services just to improve the kernel's apparent responsiveness.

---

## 23. Long-duration performance / self-healing

Voice appliances spend much of their life idle. Therefore the project must test:

- idle for days;
- repeated wake/command cycles;
- network interruption and recovery;
- audio device resets;
- memory pressure;
- high CPU background inference;
- repeated service restarts;
- update / rollback cycles.

The performance objective includes stability after long idle periods, not only the first five minutes after boot.

---

## 24. Promotion rule

A userspace or kernel change can become the production baseline when all are true:

```text
performance is neutral or better
AND
memory is not unacceptably worse
AND
security is not worse
AND
reliability is not worse
AND
boot/recovery compatibility is preserved
AND
results are reproducible
```

The process is:

```text
measure
  |
compare
  |
understand
  |
choose
  |
promote
```

This prevents optimisation ideology from overriding empirical results.

---

## 25. Runtime-specific and adjacent performance work

### OVOS Python / CPython — Layer 2 Runtime

CPython is part of the Layer 2 Runtime, not the Layer 1 host base image. Its optimisation work must therefore be evaluated against the exact Buildroot Runtime configuration, target ABI and representative OVOS workloads. The goal is a tuned shared runtime, not a compiler or profiling environment installed on the production appliance.

#### Baseline and build variants

- Establish a repeatable baseline for the exact target CPython version and Buildroot package configuration.
- Record compiler, linker, Python configuration, shared/static libpython choice, CPU flags and build options in the Runtime manifest.
- Compare the supported baseline against PGO and, where the Buildroot package/toolchain supports it, PGO plus LTO/ThinLTO.
- Do not assume an upstream CPython configure flag is wired correctly into a cross-compiled Buildroot package. First prove that profile generation actually executes the instrumented target Python, generates useful profile data and produces a valid target binary.
- For Clang PGO, verify `llvm-profdata` availability and compatibility; for LTO, verify `llvm-ar` and an LTO-capable linker such as LLD where applicable.
- Keep the baseline build reproducible and retain a direct baseline artifact for A/B comparison.

Upstream CPython documents `--enable-optimizations` as enabling PGO and `--with-lto` as enabling LTO, and recommends evaluating them together for performance. This is a candidate configuration, not a presumption that every Buildroot cross-build supports the same flow.

#### Profile workload

Use target hardware where feasible, or a validated QEMU execution path, to generate a profile representative of the intended service mix. Include:

- interpreter startup and import-heavy startup;
- common standard-library and `asyncio` activity;
- OVOS utilities and message serialization/dispatch;
- representative messagebus and service startup/steady-state behaviour;
- the native modules actually used, including `cryptography`, NumPy or ONNX Runtime only where selected for the product.

Generic CPython test-suite profiles may be useful as a baseline, but they do not substitute for an OVOS profile. Document the workload and test it for stability; avoid profile workloads dominated by one optional module or a test not representative of deployed services.

#### Profiling versus PGO

Runtime profiling and compiler PGO are related but different activities. Performance diagnosis may use sampling, tracing, allocation profiling or timing builds. PGO requires an instrumented build to run a controlled workload and collect compiler profile data, followed by a production rebuild using that profile. Keep three output classes distinct:

```text
production Runtime
    optimised, minimal, no unnecessary diagnostic tooling

profile-generation Runtime
    instrumented for controlled workload/profile collection

debug/diagnostic Runtime
    symbols and tools for troubleshooting; not a production artifact
```

Do not ship profilers, debug interpreters, headers or build tools merely because they were used to tune CPython.

#### Allocator evaluation

Keep the glibc allocator as the default baseline. Evaluate jemalloc only as a separate Runtime variant and only if the Python/process-level benchmark indicates a reason. Measure steady and peak RSS, fragmentation, allocation-heavy CPU time, startup cost, p95/p99 latency and long-duration stability under the actual cgroup/memory-pressure policy. Record how the allocator is selected and verify that every relevant process uses the intended allocator; do not infer success from a single microbenchmark.

#### Promotion gate

Promote PGO/LTO or jemalloc into the standard Runtime only when repeatable measurements show a useful gain for the intended workload without unacceptable regressions in memory, tail latency, startup, reliability, security or reproducibility. Keep the same Runtime ABI contract across variants unless an intentional ABI change is documented and tested.

### OVOS messagebus implementation

The messagebus implementation itself has a separate implementation/performance track. The current architecture includes `ovos-rust-messagebus`; benchmark the deployed Rust implementation and retain comparisons with the earlier Python implementation only where they answer a concrete regression or design question. This document measures the operating-system effects around the messagebus: scheduling, IPC, socket readiness, service activation, CPU time and tail latency.

### Hardware-specific DSP

DSP/firmware optimisations belong with the hardware profile and audio architecture, but their latency and failure characteristics are part of the OS acceptance suite.

---

## 26. Industry lessons applied conservatively

Current performance-oriented Linux research is useful as technique guidance, not as a ranking exercise.

The most relevant principles are:

```text
CPU-aware packages
selective LTO
PGO / AutoFDO where justified
BOLT where justified
LLVM/Clang where compatible
careful scheduler/resource tuning
minimal runtime overhead
```

For a fixed appliance target, CPU-specific compilation is especially practical.

The project deliberately keeps glibc despite examining distributions such as Chimera Linux as a source of ideas; compatibility is more important than copying a distribution's libc choice.

---

## 27. Encryption and storage performance

LUKS2/dm-crypt is the accepted target policy for persistent confidential data, but production root and `/home` encryption are **blocked** until unattended per-device unlock, provisioning and recovery are designed and tested. The selected topology is one Btrfs root filesystem containing `/etc` and the `/var` subvolume, plus a separate Btrfs `/home` filesystem; root LUKS2 would therefore protect both `/etc` and `/var`. Do not describe the current `/var` subvolume as a separate filesystem or as already encrypted.

The current per-boot encrypted swap mapping is a separate QEMU prototype and does not prove root/home encryption. Once the device-unlock design is selected, measure: boot time; unlock/mount time; sequential and random I/O; CPU/memory overhead under pressure; wake/audio latency and XRUNs during encrypted I/O; and missing/wrong key recovery behaviour. Benchmark the actual on-device configuration, not just mkosi build-time image encryption.

No persistent path should leak sensitive memory or credentials into plaintext swap, logs, coredumps, initrd or factory defaults. Do not relax the accepted encryption policy to improve a benchmark without an explicit architecture decision and documented threat trade-off. See [`ENCRYPTION.md`](ENCRYPTION.md) and [`TODO/IMAGE-UPDATE-CHAIN.md`](TODO/IMAGE-UPDATE-CHAIN.md).

---

## 28. Performance release checklist

- [ ] Cortex-A72 CPU flags are applied consistently.
- [ ] No accidental `-mcpu=native` appears in cross-built artifacts.
- [ ] Buildroot hardening is not duplicated unnecessarily.
- [ ] Clang/LLD path is tested on representative packages before adoption.
- [ ] Rust release profiles are benchmarked.
- [ ] CPython Runtime baseline and toolchain options are recorded.
- [ ] PGO profile generation is proven for the target/cross-build path before claiming PGO enabled.
- [ ] CPython PGO/LTO candidates are measured with representative OVOS workloads.
- [ ] jemalloc is retained only if it beats the glibc baseline within memory/latency/reliability gates.
- [ ] Production/profile-generation/debug Runtime artifacts are kept separate.
- [ ] uutils replacements pass compatibility tests.
- [ ] BusyBox removal does not add startup regressions.
- [ ] cgroup v2 resource accounting is enabled and observed.
- [ ] PSI signals are visible.
- [ ] OOM/recovery behaviour is measured.
- [ ] zswap is tested with 10% / 15% / 20% candidate pool caps and actual backing-swap write counts.
- [ ] The pressure-aware zswap shrinker is enabled only after confirming kernel support and passing reclaim/latency tests.
- [ ] Production backing swap is encrypted or otherwise proven not to persist plaintext memory; only the intended swap device/mapping is active.
- [ ] Audio XRUN behaviour is measured on the current non-RT kernel and a PREEMPT_RT candidate (not yet done).
- [ ] Boot-to-OVOS-ready time is recorded.
- [ ] 24h/72h/long-duration runs pass appropriate gates.
- [ ] Security hardening is not regressed.
- [ ] Results are stored as machine-readable benchmark artifacts.
- [ ] Encrypted-volume unlock and I/O overhead are measured on RPi4 target storage.
- [ ] Audio/wake latency remains within the agreed gates under encrypted-storage load.
- [ ] Production promotion is traceable to a benchmark report.

---


---

## 29. PREEMPT_RT implementation contract and current reality

This section consolidates the project's PREEMPT_RT scheduler, CPU, memory, I/O, recovery, instrumentation and test requirements. The current project-wide milestone and acceptance status is maintained in the KRT track of [`ROADMAP.md`](ROADMAP.md).

### Current evidence — 2026-10-30

- [x] A `7.3.0-rc7-ovos-rt` PREEMPT_RT candidate has clean-built and booted in QEMU.
- [x] PipeWire 1.6.9 and WirePlumber 0.5.18, including machine-profile-driven system-service activation, have passed QEMU smoke tests. This is service-stack evidence only; it is not an audio-latency or XRUN benchmark.
- [ ] Reconcile exact kernel source SHA, active fragments, merged `.config`, embedded kernel configuration and resulting UKI/image hashes for the RT candidate. Do not infer configuration from the release string alone.
- [ ] Boot the same RT candidate on physical Raspberry Pi 4 hardware.
- [ ] Verify required cgroup controllers, PSI and runtime resource policies on the pinned target build.
- [ ] Implement and validate the OVOS slice, pressure-response, recovery and watchdog policies.
- [ ] Validate physical audio drivers, capture/playback, wake-word latency and XRUN behaviour under PREEMPT_RT.
- [ ] Compare non-RT baseline, RT-only and RT plus OVOS resource policy using identical workloads.
- [ ] Complete fault-injection, thermal, long-idle and soak-test acceptance.

**Do not claim RT performance or production acceptance from a successful build and QEMU boot alone.** The RT candidate exists and boots in QEMU; source/config provenance, physical driver/audio validation and comparative measurements remain open.

## 30. Kernel source, configuration and reproducibility

Use the project Raspberry Pi kernel source: [`raspberrypi/linux`, branch `rpi-7.3.y`](https://github.com/raspberrypi/linux/tree/rpi-7.3.y). The branch moves; every build/test report must capture the exact commit SHA, dirty-tree state, Buildroot revision, compiler/toolchain identifiers, merged kernel configuration and resulting kernel/UKI hashes. Upstream mainline Linux 7.3-rc7 was published on 12 October 2026 ([kernel.org](https://www.kernel.org/)); that date is a cross-check, not a substitute for pinning the Raspberry Pi branch.

Before changing the current configuration:

1. Preserve and archive the configuration for the already booting kernel.
2. Obtain the current `bcm2711_rt_defconfig` from the exact Raspberry Pi commit.
3. Compare it with the actual active OVOS kernel fragments. The supplied diagnostic files include `ovos.config`, `virtual.config`, `device-drivers.config` and `wireless-usb.config`; verify the real `BR2_LINUX_KERNEL_CONFIG_FRAGMENT_FILES` value and order, and inspect whether `container.config`/`platform-rpi4` or any other fragments are active in the current checkout.
4. Generate and review an explicit config diff. Do not silently replace the existing target configuration with the upstream RT defconfig; it may remove required OVOS, audio, storage, UEFI, network or debug options.
5. Use Buildroot's established kernel configuration/fragment flow. Keep RT, cgroups/memory pressure, platform drivers, wireless and debug options in logically separate fragments where the repository supports that structure.
6. Save the final merged `.config` and verify critical options in the built kernel, not merely in an unmerged fragment.


Earlier diagnostic captures recorded candidate source/configuration hashes. Treat those as historical fingerprints only; they do not establish that the current running QEMU kernel or UKI embeds the same source/configuration. For every new comparison, record the exact checkout SHA, dirty-tree state, Buildroot/toolchain identifiers, merged `.config` hash, embedded-config extraction and kernel/UKI/image hashes.

Any differences between fragments and the merged configuration must be resolved against the Kconfig symbols and merge log from the pinned source before changing them; they are review items, not confirmed defects. Do not replace the existing OVOS config wholesale with `bcm2711_rt_defconfig`.

Required features to inspect (not every option should automatically be enabled):

```text
CONFIG_PREEMPT_RT
CONFIG_HIGH_RES_TIMERS
CONFIG_PSI
CONFIG_PSI_DEFAULT_DISABLED
CONFIG_MEMCG
CONFIG_BLK_CGROUP
CONFIG_CGROUP_PIDS
CONFIG_CPUSETS
CONFIG_CGROUP_BPF
CONFIG_BPF_SYSCALL
CONFIG_BPF_JIT
CONFIG_SCHED_CLASS_EXT
CONFIG_RT_GROUP_SCHED
CONFIG_NO_HZ_FULL
CONFIG_RCU_NOCB_CPU
CONFIG_IKCONFIG_PROC
CONFIG_FUSE_FS
CONFIG_CONFIGFS_FS
CONFIG_BLK_DEV_LOOP
CONFIG_DRM
CONFIG_AUDIT
```

`CONFIG_SCHED_CLASS_EXT`, full CPU isolation and RCU offloading are later research topics, not initial requirements. Do not rely on `CONFIG_RT_GROUP_SCHED` as the primary safety boundary for OVOS RT work. If the selected Raspberry Pi RT defconfig has `CONFIG_PSI_DEFAULT_DISABLED=y`, explicitly enable PSI at runtime (initial candidate: `psi=1`) and verify the `/proc/pressure/*` files actually expose usable metrics.

Compare the available preemption configurations where supported by the source/configuration:

```text
PREEMPT_RT + PREEMPT
PREEMPT_RT + PREEMPT_LAZY
```

Choose from actual wake latency, scheduler jitter, throughput, power, thermals, driver compatibility and stability—not ideology.

## 31. RT bandwidth and hard real-time boundaries

Use PREEMPT_RT first to reduce kernel and interrupt latency. Do not turn the entire OVOS application into a real-time workload.

- Keep Python services on the normal fair scheduler by default.
- Use `SCHED_FIFO` only for a small, measured native thread with bounded execution and clear ownership.
- Consider `SCHED_RR` only if equal-priority RT workers require rotation.
- Defer `SCHED_DEADLINE` until a periodic workload has measured execution time `C`, period `T`, and deadline `D`.
- Measure and document `sched_rt_period_us` and `sched_rt_runtime_us`; retain capacity for non-RT recovery work. Do not remove the global RT throttling safety reserve or set RT execution to consume the whole CPU.
- RT threads must avoid unbounded loops, blocking filesystem/network I/O, memory allocation, page faults, database work, Python callbacks, large log writes and locks with unknown contention.
- Prefer preallocated buffers, bounded queues/ring buffers and predictable synchronization. Evaluate `mlockall()` and prefaulting only for a demonstrated critical path; they must not be used to pin arbitrary amounts of memory.
- A critical thread must hand off quickly to the normal OVOS service layer rather than perform user-facing orchestration itself.

CPU weights/quotas for fair-class tasks and cgroup placement do not automatically contain a runaway `SCHED_FIFO` task. RT CPU consumption must therefore be bounded by design, audited and tested separately.

## 32. CPU classes, weights and utilization clamping

Create a proposed systemd slice hierarchy only after recording baseline service topology:

```text
system.slice
├── ovos-critical.slice       audio ingress / wake detection / minimal event path
├── ovos-interactive.slice    message dispatch / command response / STT-TTS startup
├── ovos-ai.slice             LLM / model inference / embeddings / indexing workers
├── ovos-background.slice     downloads / cache rebuild / maintenance / housekeeping
└── ovos-recovery.slice       bounded OS/OVOS recovery support where appropriate
```

The intended protection order is audio/wake first, message dispatch second, interactive work next, then AI, then disposable background work. Place services based on their real dependency and failure behaviour; do not put a whole large mixed-workload service in `ovos-critical` merely because it contains a critical operation.

Apply in this order:

1. Enable accounting and record actual CPU usage.
2. Apply measured `CPUWeight=` values for fair-class workloads.
3. Consider `CPUQuota=` only where a useful hard cap is justified.
4. Test targeted `CPUUClampMin=` and `CPUUClampMax=` for wake/interactive paths using the actual governor/frequency behaviour.
5. Tune affinity only after tracing migrations, wakeups, IRQs and thermal behaviour.

Start with normal scheduler topology and all available Pi 4 cores. Do not start with a global `performance` governor. CPU isolation may reduce throughput and create contention on the remaining cores; prove an unresolved bottleneck before using `AllowedCPUs=`, cpuset partitions, `isolcpus=`, `nohz_full=` or `rcu_nocbs=`.

## 33. CPU affinity and interrupt affinity

Capture the baseline before making changes:

```text
/proc/interrupts
/proc/softirqs
/proc/schedstat (where configured)
/sys/devices/system/cpu/cpu*/cpufreq/
CPU migrations and scheduler wakeups from ftrace/perf/tracepoints
```

Investigate IRQs generated by I2S/audio, USB, Wi-Fi/Ethernet, Bluetooth, storage, GPIO and wake hardware. Tune IRQ affinity and process affinity one variable at a time. Verify that moving an IRQ doesn't increase latency for network, timers, USB/audio DMA, storage or kernel housekeeping. Use affinity controls only when the measured jitter improves reproducibly.

## 34. Memory protection, swap and OOM groups

Use cgroup v2 controls with their distinct intended semantics:

| Control | Intended role | Guardrail |
|---|---|---|
| `memory.min` | Hard protection for a small critical resident working set | Keep tiny and measured; overcommit can harm the rest of the OS. |
| `memory.low` | Best-effort protection of important reclaimable workloads | Use for interactive services only where evidence supports it. |
| `memory.high` | Main early pressure/throttling brake | Use for AI/background first, and observe latency/reclaim effects. |
| `memory.max` | Hard containment ceiling | Set on selected AI/background groups after peak working-set tests. |
| `memory.oom.group` | Treat a multi-process workload as a coherent OOM unit | Consider for isolated model/worker groups to avoid half-alive process trees. |
| `memory.swap.max` / systemd `MemorySwapMax=` | Limit swap exposure for latency-critical work | Do not disable system-wide swap by reflex. |
| zswap + backing swap | Compressed in-RAM tier with encrypted per-boot backing mapping | Current QEMU observation: LZ4, 20% cap, 90% accept threshold, shrinker disabled. Benchmark 10/15/20%, shrinker policy and actual block writes before selecting production values. |

A sensible initial policy intent is: critical audio/wake state has a small measured resident reserve; interactive services get best-effort protection; AI workloads receive a `memory.high` brake and, where needed, `memory.max`; background tasks receive the least protection and can be stopped first. Do not assign large reservations to whole OVOS services without measuring working sets.

Reserve enough operating headroom for systemd, journald, `systemd-oomd`, logging, administration and recovery. OOM containment must not kill the only process capable of recovering the voice path. Validate which systemd unit properties are supported by the exact pinned Buildroot/systemd version before deploying drop-ins.

## 35. PSI, systemd-oomd and pressure-aware load shedding

Enable and verify CPU, memory and I/O PSI. Collect system-wide readings and cgroup-local readings for the five service/resource classes where available:

```text
/proc/pressure/{cpu,memory,io}
/sys/fs/cgroup/<slice>/cpu.pressure
/sys/fs/cgroup/<slice>/memory.pressure
/sys/fs/cgroup/<slice>/io.pressure
```

`systemd-oomd` requires a functioning cgroup v2/PSI setup and a policy that identifies eligible workloads. Verify its actual state and decisions; it is an early-response layer, not a replacement for kernel OOM, good limits or recovery reserve. Explicitly account for the case where `systemd-oomd` reports that no swap is configured and pressure usage may be degraded; decide based on the selected OS swap/zram/zswap policy, not by adding swap blindly.

Use measured PSI threshold notifications/pressure watches where the deployed systemd version supports them. A pressure-aware workload manager should first reduce nonessential work: lower LLM worker count, stop model prefetch, drop optional caches, postpone indexing/downloads, or terminate/restart a leaking workload. Establish thresholds by correlating pressure signals to wake/audio p95/p99 degradation; no numeric threshold is accepted before that measurement.

Record `memory.current`, `memory.peak`, `memory.events`, `memory.stat`, swap/zswap statistics and `oom`, `oom_kill`, `high` and `max` events. Correlate these with journal and service health events.

## 36. I/O containment and disposable workloads

Use cgroup v2 I/O controls where supported by the target block device and kernel:

```text
io.weight
io.max
io.latency (only where scheduler/device semantics make it effective)
```

Give the critical voice path appropriate priority, constrain AI and background activity, and test model downloads/extraction, indexing, cache rebuilds, log storms and large writes concurrently with wake-word/audio capture. Measure effective device behaviour rather than assuming every I/O control applies to every SD/USB storage stack.

Mark background work as restartable/disposable where the service design permits it. Downloads, cache rebuilding, indexing, telemetry aggregation, model housekeeping and update preparation must tolerate throttling, cancellation, restart and loss of cache. Recovery should start with the least destructive action and preserve useful work when it is cheap to do so.

## 37. Self-healing, restart policy and watchdogs

Use layered recovery rather than one universal restart mechanism:

1. Application detects its own degraded state and sheds work.
2. systemd restarts a failed service (`Restart=on-failure` where appropriate).
3. Start-rate limits (`RestartSec=`, `StartLimitIntervalSec=`, `StartLimitBurst=`) prevent restart storms.
4. PSI/OOM policy kills eligible runaway workloads.
5. A resource supervisor sheds optional load.
6. A `WatchdogSec=`-based heartbeat detects a genuinely stuck critical service.
7. A hardware watchdog is the last-resort recovery mechanism if the platform and watchdog driver support it.

Watchdog heartbeats must only be sent when the service's actual event loop is healthy. A separate helper thread blindly emitting heartbeats can conceal a deadlock. Do not put every short-lived helper under a watchdog. Validate the selected Pi hardware watchdog and the full reset path before relying on it.

## 38. Long-idle behaviour and idle-exit latency

The acceptance contract is responsiveness after 1 hour, 24 hours, 72 hours, 7 days and 14 days of idle or appropriate soak. Keep the minimal wake path resident (audio ingress, wake detector and minimal event dispatch); start STT/TTS/LLM and large plugins on demand unless a measured product requirement says otherwise. Do not keep the whole AI stack hot just to optimise wake response.

Measure separately:

```text
last activity -> wake stimulus
wake stimulus -> first relevant hardware/IRQ/userspace event
first userspace event -> wake-word decision
wake-word decision -> OVOS event
OVOS event -> command response / first audible output
```

Record p50, p95, p99, p99.9 and maximum observed latency, CPU frequency, temperature and thermal-throttling status. PREEMPT_RT does not remove CPU idle-exit, frequency transition, USB wake, DMA/buffer or thermal limits.

## 39. Native latency shim and messagebus scheduling

A small native latency shim between hardware/audio capture and the Python OVOS ecosystem is a **candidate architecture**, not yet an implementation mandate. Its job would be bounded capture/processing, preallocated buffers and a bounded queue handing events to normal OVOS services. It must have a documented API, failure behaviour and measurable benefit before adoption; do not rewrite the application architecture merely to claim RT support.

Do not place the entire OVOS messagebus under `SCHED_FIFO`. First measure message dispatch latency, serialization/transport cost, Unix socket overhead, event-loop delays, D-Bus interactions, epoll/timerfd/eventfd use, CPU time and p95/p99 under contention. Prefer measured CPU weights, targeted uclamp and service priority. Only consider an RT policy for a small native dispatcher thread if profiling proves the normal scheduler cannot satisfy the latency budget.

## 40. sched_ext and CPU isolation — deferred research

`sched_ext`/BPF scheduling can be explored for AI/background subtrees after the native scheduler + PREEMPT_RT + cgroup model is measured and stable. The default scheduler must remain a safe fallback; the critical voice path is explicitly excluded from the first `sched_ext` experiment. Similarly defer cpuset partitions, `isolcpus`, `nohz_full` and RCU offloading until measurements prove normal topology plus cgroup weights, uclamp and targeted IRQ/CPU affinity are insufficient.

These are explicitly deferred optimisations, not missing baseline requirements.

## 41. Audio and device-driver PREEMPT_RT audit

When enabling PREEMPT_RT, rebuild and test the project-specific audio stack against the selected Linux source; do not assume a driver that works on the non-RT kernel has correct latency or locking behaviour under RT. Prioritise the existing OVOS hardware path, including the XMOS XVF3510 and TAS5805M design where applicable, as well as ALSA/I2S/TDM, DMA, GPIO, USB and network interactions.

Audit for:

- spinlock assumptions and conversions to RT mutex behaviour;
- hard/threaded IRQ split and threaded handler priority;
- code that sleeps or blocks in inappropriate contexts;
- workqueues, completions, regmap/GPIO/clock operations and DMA callbacks;
- lock priority inversion and unbounded critical sections;
- driver-specific warnings, splats, stalls, XRUNs or device resets.

Measure ALSA/PipeWire startup, open time, first frame, capture/playback jitter, XRUN count, CPU, memory, IRQ/scheduler latency and recovery under simultaneous CPU, memory, I/O, network and USB pressure. A successful boot is not acceptance of the audio driver stack.

## 42. Instrumentation and evidence format

Every test report should include:

```text
hardware / board revision / storage medium / power supply
kernel source URL + exact commit SHA + dirty state
kernel version string + merged .config hash
Buildroot revision/config + compiler/toolchain version
systemd version/build features + UKI/image hash
command line + relevant module/driver inventory
workload version / input / duration / stress conditions
ambient/device temperature + CPU frequency / throttling state
p50 / p95 / p99 / p99.9 / maximum latency
CPU / RSS / peak RSS / page faults / context switches
PSI CPU/memory/I/O + cgroup memory/oom counters
/proc/interrupts + relevant scheduler/trace evidence
XRUN / missed-deadline / error / restart counts
throughput and power observations where measurable
```

Use ftrace/perf/scheduler tracepoints only when enabled and needed; keep tracing overhead documented. At minimum collect `/proc/interrupts`, `/proc/softirqs`, pressure files, memory events, service journal and CPU-frequency/thermal data. Preserve machine-readable raw artifacts alongside a short human-readable conclusion.

## 43. Buildroot and UKI integration gates

The RT kernel is part of the normal Buildroot -> mkosi -> systemd-repart -> UKI pipeline. Do not tune through ad-hoc runtime scripts that aren't reproducibly encoded in source-controlled kernel fragments, systemd units or the deliberate kernel command line.

Acceptance requires:

- source branch and commit pinned for each test artifact;
- documented difference between upstream `bcm2711_rt_defconfig` and OVOS merged config;
- actual built config proves `CONFIG_PREEMPT_RT=y` and required cgroup/PSI capabilities;
- `psi=1` is included only when required by the selected config and validated at runtime;
- output manifest links kernel, initrd, DTBs, UKI and complete disk-image hash;
- the current bootable non-RT image remains available as a comparison/recovery artifact;
- both physical RPi4 and QEMU are used for appropriate coverage, while real audio/latency acceptance remains a physical-hardware test.

## 44. Comparison matrix and measurable acceptance

Compare at least:

| Variant | Purpose |
|---|---|
| A — currently booting Raspberry Pi 7.3 build, effective RT status captured | Establish the actual baseline; do not infer config from the release string. |
| B — same base with PREEMPT_RT, no tuned OVOS resource policy | Isolate the kernel RT effect. |
| C — PREEMPT_RT plus source-controlled OVOS cgroup/PSI/recovery policy | Validate the intended architecture. |
| D — optional PREEMPT_RT + `PREEMPT_LAZY`, where supported | Compare preemption model without other simultaneous changes. |

Keep storage image, workload versions, audio settings, thermals, kernel source revision where comparisons permit, and measurement process as comparable as possible. Change one policy category per iteration.

The research does not yet provide an agreed numeric product latency budget. First record a repeatable baseline and observed distribution, then agree explicit budgets before promotion. Always report p50/p95/p99/p99.9/max rather than only an average.

## 45. Fault-injection and soak test contract

Run at least these hostile workloads while repeatedly exercising wake word, normal commands, STT and TTS:

- CPU saturation and scheduler churn;
- gradual memory leak, rapid allocations, process/thread explosion, model allocation and cache growth;
- controlled swap/zswap pressure;
- large sequential and random I/O, model extraction and log storms;
- network traffic, loss/reconnect and USB activity;
- service kills, blocked event loops, deadlock and repeated restart storms;
- audio device/driver reset and missing device;
- thermal throttling and return to normal frequency;
- normal-idle, long-idle and cold-boot scenarios.

Required soak stages are 24h baseline, 72h stress, 7-day soak and 14-day pre-release soak, with targeted wake tests after 1h, 24h, 72h, 7d and 14d idle. Stage progression depends on prior results; failures must be investigated rather than waived because the system eventually returned to login.

## 46. Implementation order and go/no-go rule

Follow the phases in `ROADMAP.md` section **KRT — Linux 7.3 + PREEMPT_RT resource management**. In compact form:

1. Capture current boot/config/log baseline and resolve the initrd/host diagnostic questions.
2. Pin source; diff current kernel configuration against `bcm2711_rt_defconfig`; implement and verify RT config.
3. Build and boot RT UKI; prove `CONFIG_PREEMPT_RT=y`, inspect the complete boot log and driver health.
4. Measure the non-RT baseline, then RT-only, then RT + OVOS policy.
5. Implement resource accounting/slices, PSI and pressure response, then restart/watchdog behaviour.
6. Validate audio drivers; only then trial any tiny RT native thread.
7. Tune uclamp, CPU/IRQ affinity, memory and I/O controls one at a time.
8. Run fault injection, thermal tests, long-idle tests and soak stages.
9. Defer CPU isolation and `sched_ext` unless evidence warrants them.

**Go/no-go:** never promote a candidate when it improves synthetic scheduler numbers but regresses wake/audio p99, XRUNs, recovery, thermals, useful throughput, security or reproducibility. No numeric control value is accepted merely because it appears in an example. All values must be measured on representative RPi4 hardware and committed with evidence.

## 47. Original research traceability

The 68-section research source remains a useful detailed evidence document. Its topics are preserved in this consolidated issue and the roadmap as follows:

| Source research sections | Consolidated destination |
|---|---|
| 1–5: goals, workload model, Linux 7.3, RT configuration/preemption | Sections 1–4, 29–30, ROADMAP KRT phases 0–2 |
| 6–10: Python scheduling boundary, FIFO/RR/Deadline, RT bandwidth, cgroups and CPU classes | Sections 4, 11, 31–32 |
| 11–13: uclamp, CPU affinity/cpuset and IRQ affinity | Sections 32–33 |
| 14–21: `memory.min/low/high/max`, OOM groups, swap/zswap and recovery reserve | Sections 12, 34 |
| 22–25: PSI, RT defconfig PSI behaviour, systemd-oomd and pressure watches | Sections 13, 35 |
| 26–27: I/O controls and disposable background workloads | Sections 36 |
| 28–31: self-healing, restart policy, service watchdog and hardware watchdog | Section 37 |
| 32–33: long-idle requirement and idle exit latency | Section 38 |
| 34–38: RT userspace discipline, native latency shim, messagebus, `sched_ext`, avoid over-isolation | Sections 39–40 |
| 39–42: kernel fragments/options, command line and Buildroot integration | Sections 30, 43 |
| 43–45: systemd slices, protection order and failure escalation | Sections 32, 34–37 |
| 46–49: latency, PSI, memory and scheduler metrics | Sections 38, 42, 44 |
| 50–51: audio-specific RT testing and driver audit | Section 41 |
| 52–59: hostile load, long idle, memory/service/watchdog/I/O/thermal and throughput tests | Sections 41, 44–45 |
| 60–61: phased implementation and acceptance | Sections 46, ROADMAP KRT |
| 62–67: non-goals, risks, policy summary, references and success definition | Sections 31, 40, 44–46; ROADMAP KRT acceptance |
| 68: immediate engineering tasks | ROADMAP KRT implementation order |

The original file should be retained as a dated research source, not edited to pretend its proposed RT plan has already been implemented.
