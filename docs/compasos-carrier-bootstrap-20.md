# Carrier bootstrap path 20: non-Android handoff still fails (eMMC stall)

## Scope

First hardware attempt of the actual CompasOS launcher path, rebuilt with the
native-memreserve fix. Uses the production shell `/init`, which verifies the
pinned rootfs digest, streams it to tmpfs and enters `/sbin/init` with one
`switch_root`. This is the path the earlier Android-only tests never exercised.

Carrier re-verified read-only from the device before the run: `/cache/compasos/
rootfs.cpio.gz`, 24,667,024 bytes, SHA-256
`037fe6c2…`, gzip fully decompresses to 52,934,504 bytes, contains `/sbin/init`
and launcher. **The stored rootfs is intact.**

Bootstrap uImage 3,478,039 bytes; RAM transport SHA-256
`4dcfbc65162af03c464e9fb39950024bf0b92e34fc4869fe2c4a2991fade0639` passed
real-instruction relocation emulation. Bootargs carry the pinned digest.

One shell-code fix, written first as a failing test: the PID-1 guard ran **after**
`mount -t proc/sysfs/devtmpfs`. A non-PID-1 launch would have mounted over the
running system. It now exits before any mount. **57/57 tests pass.**

## Result: FAIL, no CompasOS

| Event | Kernel/host time | State |
| --- | --- | --- |
| boot | 0 | fastboot leaves |
| | 10.09 s | USB absent |
| first `dwmmc_exynos 13540000.dwmmc0: Timeout waiting for hardware interrupt` | 33.050076 | eMMC stalled |
| `mmcblk0: error -123 sending status command` | 44.448 | I/O failing |
| `INFO: rcu_sched detected stalls` | 44.257 | |
| `BUG: soft lockup - CPU#0 stuck for 22s` | 48.069602 | |
| `Kernel panic - not syncing: softlockup: hung tasks` | 48.075174 | panic |
| | 68.55 s | USB back as fastboot (known 18d1:0002 path) |
| `fastboot reboot` | | native Android 1.0.4, completed startup, UUID `385eea93-3630-43cf-9eab-4b1236181d99` |

**No `M6_BOOTSTRAP_*` marker appears in the crash log**, and no `switch_root`
message. Either the shell produced no output before the hang or the panic record
dropped it. The log therefore does **not** prove the digest check passed, the
rootfs was unpacked, or CompasOS started.

The hung-task fact shows `jbd2/mmcblk0p43` (cache) waiting on block I/O, i.e. a
mount that existed was stuck on the eMMC. Concurrent `mal`, `buck`, and other
vendor subsystems logged `Call trace` messages earlier; their relevance is not
established.

## What this means

The non-Android runtime path is **not** accepted. A single boot cannot distinguish:

1. custom-bootstrap interaction with eMMC/mount/clocks,
2. an unstable eMMC controller state under this boot mode, or
3. the earlier Magisk/system services still touching `mmcblk0` concurrently.

Nothing about this run justifies a driver change, kernel rebuild or ramdisk flash.
Android RAM boot (the path needed for the rollback story) remains the verified PASS
from [tests 17–19](compasos-native-memreserve-fix-17-19.md).

Next diagnostic must be offline plus instrumented, e.g. keep the bootstrap as a
supervising process with markers before/after each mount, boot without the custom
critter, or compare a mount-only variant. Scope: no boot-partition writes.

[Boot events, read-only carrier proof, 57-test and crash receipts](compasos-carrier-bootstrap-20.json).
