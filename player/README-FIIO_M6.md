# FiiO M6 hosted bring-up (not a flashable firmware)

## What works

`BOARD=fiio_m6` builds the actual CompásOS application as 32-bit ARM EABIhf musl
for Cortex-A53 (AArch32),
using the existing Buildroot toolchain. The vendor kernel and frozen Buildroot
rootfs are not rebuilt. The portrait interface is 480x800.

Camera evidence confirms CompásOS Welcome on the physical panel, then Language
after a **software-injected evdev tap** on Get started. This is not a physical
finger/button test. Android's lock screen returns after each bounded run.

The latest tested player is 6,326,112 bytes, SHA-256:

```
b62882c932057979204f31fb63ce7832493b7d13e85a6d7e6567bb684fd869d9
```

No partitions, bootloader, kernel image, recovery or `/dev/mem` are written.
A stat/absence check for `/dev/mem` in the launcher self-test is not device I/O.

## Build

From this worktree, with the **frozen** toolchain on PATH:

```sh
export PATH="$HOME/m6-build/output/host/bin:$PATH"
make -j8 BOARD=fiio_m6 target
python3 tests/test_fiio_m6.py
arm-buildroot-linux-musleabihf-gcc -O2 -static -Wall -Wextra -Werror \
  scripts/device/m6_chroot.c -o compas-m6-launch
```

The tests need a native `cc`, GNU make, Python and the ARM compiler. `M6_CC` can
select a different location for the same ARM toolchain. Eight tests cover board
selection, unchanged MIPS flag selection, dimensions/non-HiBy hardware, the
16-byte input event ABI, RGB565/dirty-region logic, opt-in benchmark plumbing,
linked libc clock entry points, and stop-before-recover supervisor ordering.
`tests/m6_clock_check.c` additionally checks
the modern and legacy clock records, boundary canaries, clock errors and stat
fallback on the actual M6. Other boards' full builds
were **not** run. This validation used an isolated M6 worktree; existing target
object and CMake build directories remain board-specific.

`TARGET_CPU_FLAGS` and the CMake processor now follow the selected architecture.
The existing MIPS boards retain their original MIPS ABI flags. `LV_USE_LINUX_FBDEV`
is disabled only for M6; fbdev-specific page/RAM-stage optimizations are gated by
that capability, not by the assumption that every target uses fbdev.

## Graphics ownership

`src/hardware/display/m6_decon.c` is the LVGL backend. It keeps LVGL in RGB565
partial-render mode with one 40-row drawing buffer. A cached RGBA shadow receives
converted rectangles. Two ION slots accumulate their own dirty bounding boxes;
a retired inactive slot receives all changes since it was last used.

Only the final flush of a refresh submits the window. Submission uses the
previously camera-verified ABI, copied unchanged into `m6_decon_abi.h`:

- ARM32 ION allocation: 20 bytes, `ION_IOC_ALLOC=0xc0144900`, heap mask 1.
- `S3CFB_WIN_CONFIG=0x458846d1`, 1416-byte payload.
- Window 0, DMA channel 1, RGBA8888 format 2, no blending, alpha 255.
- Two surfaces of 1,536,000 bytes each, 480 pixels per row.
- Submit the next surface before waiting/closing the previous retire fence.
- Disable the window and retire buffers before unmap/free.

`m6_decon_destroy()` returns rendering/cleanup failure status through LVGL's
synchronous display-delete event. This prevents a successful process exit from
hiding a cleanup error. There is no fbdev mmap/read/write fallback, physical
address access, vsync ioctl, or ioctl-number/size discovery in this backend.

## ARM32 evdev ABI

The frozen musl headers produce a 24-byte `struct input_event`; the M6 ARM32
compat kernel produces **16 bytes**. Using the unmodified type misframes the
input stream. `boards/fiio_m6/include/linux/input.h` retains the kernel constants
via `include_next`, replacing only that record with its legacy 16-byte wire
layout. Static assertions check size and the type offset. It applies only to
ARM32 M6 compilation, not other boards or the frozen rootfs headers.

The running application opened:

- `/dev/input/event1`: `ft5x0x-ts`, ABS_MT X 0..480, Y 0..800.
- `/dev/input/event2`: `gpio_keys`, volume, wake, next/play/previous keys.
- `/dev/input/event0`: `s2mpw01-power-keys`, KEY_POWER.

The second run sent one Type-B tap at (240,748), including an explicit release,
through the real event1 node using Android's existing `sendevent`. A separate
`getevent` trace and camera sequence recorded Welcome -> Language. Physical
finger, button mappings, holds and combinations still need physical tests.

## Hosted execution and recovery

The deployed player is `/data/local/br/opt/compas/compas_player_target_fiio_m6`.
It is **not** launched as a privileged HiBy system replacement.

`scripts/device/m6_chroot.c` builds `compas-m6-launch`, installed at
`/data/local/tmp/compas-m6-launch`. It uses private mount/PID/UTS namespaces,
non-propagating mounts, a small character-device whitelist, read-only proc/sys,
zero effective/bounding capabilities and no-new-privileges. No block devices or
`/dev/mem` are exposed. Only ION, graphics/fb0, the three input nodes, ALSA card 0
playback/control/timer, and basic null/random devices are present. It chroots
into the existing Buildroot root and resets PATH. The parent forwards termination;
the child requests SIGKILL if its parent dies. Namespace mounts disappear on exit.

For standalone carrier boots only, a protected `/etc/m6-boot-accepted` channel
enables automatic one-shot startup acceptance after ten samples of the expected
player inode and four zero capability masks. NoNewPrivs remains mandatory before
exec; the M6 kernel does not expose that status field. The control FD is closed
in the child. Hosted mode without this channel and `--self-test` retain their
previous behavior. This is not a frame/functional-health or late-crash watchdog.

Run `compas-m6-launch --self-test` before stopping Android. Its native checks
require PID 1/PPID 0, capabilities zero, no-new-privileges, read-only proc/sys and
absence of raw devices. The original Android/SSH namespace must remain intact.

The supervisor is checked in as `scripts/device/m6-color-run.sh` and
is deployed at `/data/local/tmp/m6-color-run.sh`. Its
`compas:/data/local/tmp/compas-m6-launch` mode has a
120-second recovery watchdog. Arm it and keep an independent SSH guard **before**
stopping zygote then SurfaceFlinger. Terminate only the exact launcher PID after
checking its executable. Recovery starts SurfaceFlinger, checks its Binder
service, starts zygote, waits for `window`, then wakes Android. Check the real
camera and process/DMA-BUF cleanup, not just service properties.

Do not launch the player directly against a privileged, full Android `/dev`.
The HiBy firmware boot-combination check and SD mounting are skipped on M6.
Android, not a HiBy USB script, owns M6 USB/adbd. Some later legacy GUI paths still
attempt unsupported USB control and report failure inside the sandbox.

## Resources

Only fonts and theme images were extracted on the host from upstream CompásOS
v1.6.4 `r1.upt`. That release is an ISO containing numbered rootfs chunks; it is
not a single contiguous squashfs at a magic offset. The published whole-UPT
SHA-256 was verified:

```
11551d086b17ef9d2a7387688bceab111d7a2128c85652d348144021c40347f2
```

After host-only reconstruction/extraction, all 14 font sizes and SHA-256 values
matched the committed `ui_font_manifest.h`. The required path is
`/usr/resource/fonts`, **not** `/usr/resource/compas/fonts`. Firmware chunks,
MIPS executables and kernel images are not deployed. Original chunk suffixes
are retained verbatim as opaque metadata, not normalized or treated as verified
canonical MD5 tokens. Whole-UPT and individual-font SHA-256 are the trust checks.
Font license notices are retained with the runtime assets.

## Measured evidence

### Application-local clock compatibility

The frozen rootfs/toolchain remain unchanged. The application wraps both
`__clock_gettime64` and musl's internal `__clock_gettime` and converts the vendor
kernel's syscall-263 8-byte record into the modern 16-byte `struct timespec`.
Wrapping only the public time64 name left `time()`, `clock()` and internal waits
calling syscall 403. Native strace reproduced that before the fix and showed
only legacy `clock_gettime` after it.

Do **not** wrap the old public `clock_gettime` symbol with a time64 writer:
its ARM32 ABI is an 8-byte record. A native canary test reproduced a 16-byte
overwrite with the earlier wrapper (exit 42, no kernel crash). That wrapper was
removed. Musl's original time32 conversion stub now calls the wrapped time64
entry; both layouts and the surrounding canaries pass. The native fixture also
confirmed `CLK_TCK=100` and `statx -> ENOSYS -> successful stat64`. Thus syscall
397 is a real unsupported statx attempt with a working fallback, not a panic.
No claim is made that other time64 APIs or the separate Dropbear binary are fixed.

### Animated LVGL runs

`COMPAS_M6_BENCH=1` creates an actual LVGL scene (corner text, RGB swatches and a
moving yellow object) through the same flush/ION/DECON backend, not a native
framebuffer animation substituted for LVGL. It is off by default. The supervisor's
`compas-bench` mode selects it and arms a 420-second watchdog; ordinary `compas`
mode retains its 120-second bound. Terminate the verified launcher before the
watchdog deadline. Each successful presentation records `M6_FRAME seq=... ns=...`;
cleanup reports submitted and retired fence counts. Camera evidence remains
separate from the timestamp-derived presentation rate.

Longer-run evidence: `m6-build/evidence/lvgl-bench-20261130_211007/`:

- Binary `016f7c4755ae208a0d1ce1475a75d1a2043f6adb2a1f7650b3efb0cc80ed7453`
  (before the final, otherwise unused public-time32 wrapper removal).
- 14,345 frames submitted and retired, cleanup `failed=0`.
- Excluding five startup seconds: 267.333 s, mean 52.706 presents/s;
  minimum 38 presentations in a complete non-overlapping one-second bin.
- Median interval 16.881 ms, p99 49.727 ms, maximum 337.630 ms.
  This is **not** acceptance of stutter-free or hard-minimum 30 FPS.
- Process CPU about 37.02% of one core over the sampled interval; RSS
  13,592 -> 13,596 KiB, observed range 13,568..13,596 KiB. This bounds this run,
  not indefinite stability. fd samples varied 14/15/18; first 18, last 15,
  so fd count was not constant and must not be reported as such.
- Exactly two 1,536,000-byte port DMA-BUFs in all 21 samples, zero before/after;
  no launcher/player processes remained after recovery.
- The independent SSH guard acknowledged through 195 s but not its 260 s ping.
  The host stopped the test and recovered Android, rather than continuing without
  the independent guard. TCP disconnect versus delayed/unread response is not
  established; do not declare the display driver to be the cause.
- Reducing resource sampling from 5 s in the earlier run to 13 s did not eliminate
  the roughly 5-second stall cadence. Its exact owner remains unprofiled.
- An earlier camera displacement was reported by the user as a physical fall;
  uptime continued. A single Wi-Fi off/on restored association when it was lost.
  The later SSH timeout recurred after camera repositioning, so the fall does not
  explain the entire issue.

Final time32/time64 ABI-fix binary was separately deployed, pulled back byte-equal,
and display-smoke-tested in `m6-build/evidence/lvgl-bench-20261130_212712/`.
That short run and Android recovery completed with the SSH guard responding.
Do not attribute the earlier 267-second run to this final hash.

### Recovery hardening and current network gate

The supervisor's EXIT trap now invokes its existing immediate-watchdog path,
which checks the exact payload PID/executable, stops it, and only then restores
Android. Previously an interrupted supervisor could restore SurfaceFlinger
while leaving its payload alive. The ordering regression test failed first and
now passes. A fresh live supervisor-SIGTERM injection was attempted in
`m6-build/evidence/lvgl-bench-20261130_213241/`, but the independent LAN SSH
preflight failed **before** any display takeover. Do not report that injection
as passed; the new EXIT routing still needs that exact live test.

The LAN failure also reproduced on stock Android with no CompásOS process.
Waking Android alone did not clear it. Wi-Fi off/on sometimes restored association
but did not establish reliable LAN SSH. The original Dropbear listener was
restarted on port 2222 using the same persistent host keys, with `-s` explicitly
disabling password authentication. Rootfs, libc and toolchain artifacts were not
rebuilt or replaced. The new listener and key-authenticated SSH were independently
verified through a temporary USB-forwarded diagnostic connection, pinned to the
existing LAN host key; that forward was removed afterward. This proves that the
SSH server works, not that the Wi-Fi/LAN path is stable. The USB-forwarded session
was **not** substituted for the required independent LAN guard.

Final state: Android services/physical stock UI restored, no player/launcher
processes, USB ADB and USB-tunnel SSH working; Wi-Fi association/IP and LAN SSH
remain unreliable. The stock keyguard prevented the attempted Wi-Fi-settings
inspection. Further physical display takeovers are gated on restoring the
independent LAN SSH session, not on guessing credentials or bypassing that gate.

### Initial interactive UI evidence

Primary evidence: `m6-build/evidence/compas-final-20261130_200055/`.
First physical run: `m6-build/evidence/compas-20261130_194308/`.

The final run exited 0 with `M6_DISPLAY_CLOSED frames=6 failed=0`. It displayed
Welcome and Language. Six presentations on an otherwise idle setup screen are
not a frame-rate benchmark.

Two samples, separated by 10.87 seconds including the injected tap:

- CPU: 7.819687% of one core (`CLK_TCK=100`, read on M6).
- RSS: 13,936 -> 14,008 KiB. The small increase across two different screens is
  **not** sufficient evidence of either a leak or long-run stability.
- Open fds: 14 -> 14; all three input-node fds were present.
- ION surfaces are additional to the reported userspace RSS.
- After exit, no test-sized DMA-BUFs or launcher/player processes remained.
- No new kernel panic/BUG/Oops/OOM markers; kernel uptime continued.
- Android's physical lock screen returned, `window` was found, and a fresh
  non-multiplexed Buildroot SSH connection succeeded.

## Not accepted yet

- Physical finger/buttons, mapping/hold/release behavior.
- Stutter-free/hard-minimum >=30 FPS: the animated scene runs above 30 presents/s
  in full-second bins, but has visible-scale latency outliers. Longer stability
  beyond the bounded runs and the long-run SSH guard failure remain open.
- Playback/audio routing/volume inside CompásOS (card 0/device 0 is configured;
  the independent ALSA probe was previously verified).
- Native M6 brightness, suspend, USB mode and headphone/inline-remote policy.
- Static-libc compatibility beyond the tested clock paths is incomplete. The
  initial interactive log had printed syscall-403/397 diagnostics and suppressed
  callbacks. Clock aliases are now fixed and native statx fallback is verified,
  but syscall 397 and the separate Dropbear's syscall 403 can still be printed.
  Do not call these kernel crashes or claim a globally warning-free system.
- `code lock audio: 360 kB Out of memory` remains a startup warning in the
  capability-limited launcher. No kernel OOM was observed; the exact mlock
  failure cause and actual playback have not been accepted.

This is a real, camera-verified hosted UI port, not the completed lightweight
Linux firmware or proof that all original acceptance criteria are met.
