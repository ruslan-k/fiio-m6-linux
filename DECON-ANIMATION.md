# M6: fenced two-buffer animation — measured result

Evidence: `/home/ruslan/m6-build/evidence/animate-20261130_183908/`.
This is a working native animation probe, not CompasOS/LVGL acceptance.

## Physical and timing result

- The real Brio 101 recording shows a yellow, black-bordered rectangle moving
  across the existing RGB/checkerboard/gradient image. Sampled camera frames
  show no obvious stale rectangle trails or broken background.
- 1800 submissions and 1800 successfully retired fences; 1800 contiguous
  monotonic timestamps were parsed and checked. Payload and supervisor exit 0.
- Runtime: 60.003173073 s; 29.998413547 frames/s over total runtime.
  Consecutive submission timestamps give 29.999111638 frames/s.
- Frame intervals: median 33.324538 ms, p95 34.936231 ms, p99 40.105077 ms,
  maximum 63.664 ms. One interval exceeded 50 ms, around elapsed 25.399 s.
- Sample-window rates ranged from 29.713662 to 30.198221 frames/s.
  This proves nominal ~30 FPS, NOT a strict never-below-30 guarantee.
- The camera clip is visual evidence of motion, not the timing source for the
  program statistics. The source camera ran at 1920x1080/30 FPS. The delivered
  H.264 excerpt is 1280x720, 179 frames, 5.966667 seconds, without audio.

## CPU and resource ownership

- CPU during the probe: user 0.28 s + system 4.67 s, 8.249564% of one CPU core.
- In-run sampled RSS: 1584 KiB throughout. DMA-BUF memory must be considered
  separately from RSS: two allocations of 1536000 bytes, 3072000 bytes total.
- In-run sampled fd count: 9 throughout. After cleanup: only stdin/out/err
  remain (3 fd); final sampled RSS after unmapping was 84 KiB.
- Independent kernel dma_buf/bufinfo snapshots at video times 20/40/60 s each
  contain exactly two test-sized objects. Their reference counts are 2 and 3
  (which buffer is active alternates). Before and after the run: zero objects
  of that test-specific size. Native Android buffers use a different padded
  size on this firmware, so the baseline comparison is discriminating.
- The two DMA fd values have the SAME st_ino on this kernel's anonymous inode
  implementation. Do not use that inode as unique buffer identity. Allocation
  handles, live fd ownership and the kernel object listing provide the check.
- No fd/DMA-BUF growth was observed in this 60-second run. This is not a
  long-duration leak guarantee, nor a claim that ION's reusable page pools
  must shrink to their pre-run sizes.

## Implementation and safety

`tools/m6-decon.c` keeps static mode and adds `--animate` (1800 frames at a
30 Hz target). Each surface starts from the same immutable source image.
Before changing a reusable surface, its old retire fence must have signaled.
Only its previous rectangle is restored from the source; a new rectangle is
painted and ION-synced. Enqueueing the other surface precedes waiting for the
old retire fence, avoiding the single-buffer first-frame deadlock.

Pacing uses absolute monotonic deadlines computed from frame index, not a
cumulative relative sleep. There is a 65-second animation budget and bounded
2-second fence waits. On exit the window is disabled, remaining retire fences
are checked, mappings/fd/ION handles are released, then Android is restored.

The Android supervisor accepts only known binary/mode pairs, arms a detached
120-second watchdog for animation, stops zygote before SurfaceFlinger and waits
for real binder/window recovery. The watchdog exits once recovery is marked,
and rechecks the exact executable before TERM and again before KILL. An
independent non-multiplexed SSH guard stayed alive throughout. Final read-back
found the watchdog done, no test processes, both Android services running,
window service and focus present, and Awake/ON. Camera images confirm the
ordinary lockscreen after the FiiO framework-startup banner; uptime confirms
this was not a kernel reboot. No new crash-log entries were recorded.

Use the supervisor, not the naked payload, for another physical test:

```sh
# Only after independent SSH, camera and watchdog self-test are ready:
M6_TEST_BINARY=/data/local/tmp/m6-decon-buffer M6_TEST_MODE=animate \
  /system/bin/sh /data/local/tmp/m6-color-run.sh run UNIQUE_RUN_ID
```

## Clock ABI finding; frozen Buildroot retained

The frozen musl headers expose ARM32 clock_gettime32=263, but the libc clock
implementation still probes unsupported time64=403 before falling back. A
no-display timing self-test revealed that this would flood the kernel log in
a frame clock. The M6-only frame clock therefore directly invokes the
verified compat syscall 263 with two int32 fields; host tests use the host's
normal clock_gettime. Native self-test after this local change produced no new
probe syscall warnings. Kernel, libc, toolchain and rootfs were not rebuilt.

The full animation logged three startup statx=397 fallback warnings from the
frozen libc's metadata path, not a per-frame clock warning. Existing Dropbear
time64 fallback warnings are separate; this phase did not modify that frozen
stage or claim that those warnings were eliminated.

## Verification and reproducibility

- Six host tests pass: native request wire bytes, ARM32 ION compat layout,
  fd validation, image validation, no-device animation self-check, and invalid
  supervisor modes rejected before Android commands.
- The pixel self-check examines both ring slots over repeated partial redraws,
  verifies restored background, bounds, RGBA channels, pacing arithmetic and
  refusal to write a surface with an outstanding retire fence. It also ran
  natively before the display test.
- GCC -fanalyzer passed. Host ASan/UBSan could not link because the installed
  compiler lacks its runtime libraries; sanitizer execution is not claimed.
- Tested ARM32 musl-static binary SHA-256:
  `5cc736913319a42984b5c0f775827b49b7f4ced5e45436e764a4a93f43b4ed16`.
- Tested supervisor SHA-256:
  `b211b8a9855811c533b599c8225323aa92c9f73d1a32c4bd3204e8e12d66be9f`.
- Source, previous static baseline, deployed read-backs, raw logs, timestamps,
  resource snapshots, video, extracted frames and metrics.json are preserved
  together. The final source is reproducible with the existing Buildroot GCC
  and `-O2 -static -Wall -Wextra -Werror`; no new target libraries are needed.

Remaining acceptance: fine text/orientation inspection is camera-focus limited;
physical touch/buttons, CompasOS BOARD=fiio_m6/LVGL flush, longer leak testing,
and strictly bounded frame-time behavior have not been accepted.
