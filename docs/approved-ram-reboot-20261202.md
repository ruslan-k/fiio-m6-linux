# Approved RAM reboot: transport restored, scan re-verified, crash claim withdrawn

## Result on 2026-12-02

The owner explicitly approved a clean RAM reboot. No partitions were flashed,
formatted or mounted writable. The current image is still diagnostic, not a
finished firmware release.

- Image: `hw11/final.img`, 22,726,656 bytes.
- SHA-256: `c634d59c1e9bbb3d08c56678e04a7c4aaafb19773efbc8522601fd186d027859`.
- Previous boot: `7203313f-8f24-457f-97a2-d2ae2862a059`.
- New boot: `9c9b791a-4a74-46c5-88de-9508427ca3c6`.
- Sequence: RAM SSH `busybox reboot -f` → observed fastboot serial →
  serial-scoped `fastboot stage` and `fastboot boot`.
- SSH host key was pulled afresh through ADB and pinned for each boot; no
  password authentication. The RAM acceptance marker was written after checking
  PID 1 was `/bin/busybox`.
- `/system`: ext4 `ro,nosuid,nodev,noexec,norecovery` (no journal replay).
- Master volume was **134,134 without a manual volume write** after this reboot.
- At the final scan read-back the same boot was alive at uptime **277.47 s**,
  beyond the 120-second acceptance guard.

Local raw evidence is under
`m6-build/evidence/ram-remaining-20261201/approved-reboot-20261202-091651/`.
Do not publish its raw kernel/scan captures or SSH key files.

## Correction: register dumps were not evidence of kernel Oops or killed userspace

The preserved pre-reboot log contains:

- 170 occurrences of `syscall 403`;
- 38 occurrences of `syscall 397`;
- zero occurrences of `Internal error:`, `Kernel panic`, or `Unable to handle kernel`.

The exact vendor source, `arch/arm64/kernel/traps.c:370-389`, explains these dumps:
`do_ni_syscall()` prints the syscall number, instructions and registers, then
returns `sys_ni_syscall()`. `kernel/sys_ni.c:14-17` returns `-ENOSYS`.
The cross-toolchain's ARM syscall definitions identify 403 as `clock_gettime64`
and 397 as `statx`.

This is a legacy-kernel/new-userspace compatibility diagnostic, **not itself a
segfault or Oops**. Repeated pinned SSH sessions, successful transfers with matching
SHA-256, and a completed nl80211 scan also contradict the earlier assertion that
the session could not execute reliable tools. This does not classify every future
register dump: always inspect its preceding line and handler.

Likewise `adb shell` trying `/system/bin/sh` on a read-only/noexec stock `/system`
is not a usable RAM shell; use the RAM SSH service. A Samsung `04e8:6860` USB ID
is not proof that Android framework is running: this RAM gadget uses that ID too.
An empty `/run` after a fresh boot is normal tmpfs lifecycle, not evidence that a
`pkill` deleted executables.

## Tool restoration and sampler repair

`wo_open`, `wscan_full`, `getscan3` and `hipsam3` were streamed through SSH stdin
into `/run`; their target byte counts and SHA-256 matched the host files.

A strict compile of the existing sampler source failed:

```
hipsam3.c:13:28: error: implicit declaration of function 'atof'
```

The minimal repair is `#include <stdlib.h>`. The corrected source is published as
[`diag/btstack-scsc/hipsam3.c`](../diag/btstack-scsc/hipsam3.c).
It compiles with `-Wall -Wextra -Werror=implicit-function-declaration`.
This fixes a declaration error; it does not retrospectively validate or invalidate
every old binary/capture. Build flags and binary provenance matter.

Real device self-check with argument `2`:

```
READY pid=1656 fd=3 secs=2
done bytes=0 kept=0 eagain=98 eint=0 eio=0
host elapsed: 2.121 s
```

New sampler binary SHA-256:
`4144ab32dac9e4abd1d8f14beccd7e0294bc21852bc30f442068190f120abb1d`.

## Wi-Fi scan on the accepted fresh boot

Sampler gates were read back: enable=Y, sample_fapi=Y; noisy gates were disabled.
The streaming device's major/minor was derived from sysfs. cfg80211 tracing was
enabled and read back before the scan, then disabled afterwards.

```
scan group id=3
nl80211 family id=19
joined scan group
trigger send=36
EVT TRIGGER_SCAN cmd=33 seq=0 len=164
ACK seq=4001 err=0
EVT NEW_SCAN_RESULTS cmd=34 seq=0 len=164
```

FAPI records relative to sampler start:

```
0.020  TX 0x2005 ADD_SCAN_REQ
0.020  RX 0x2105 ADD_SCAN_CFM
0.080  RX 0x2300 SCAN_IND
0.308  RX 0x2300 SCAN_IND
0.329  RX 0x2300 SCAN_IND
0.513  RX 0x2300 SCAN_IND
0.513  RX 0x2300 SCAN_IND
0.782  RX 0x2301 SCAN_DONE_IND
```

cfg80211 independently recorded **5 inform_bss events and 1 scan_done event**.
The sampler completed a 46-second capture with 128 bytes, 8 retained records and
`eio=0`. That capture length is not the scan duration: completion arrived at 0.782 s.
Both test processes exited; the same boot and acceptance marker were read back.

## Claims not established

No CONNECT, WPA handshake, DHCP, gateway test, audible headphone test or Bluetooth
stream was run in this reboot step. Mixer read-back is not acoustic verification;
HCI-ready logs from an earlier boot are not a fresh A2DP acceptance test.

Before further controlled-AP inference, re-qualify the AP. On inspection,
`iw`/`ip link` showed interface MAC `ea:d8:37:ad:d8:14`, while the existing hostapd
control socket reported BSSID `7e:c5:6e:85:66:77`. Both differ from the historical
hardcoded `be:72:be:fb:e8:a9`; NetworkManager still managed the disconnected Wi-Fi
interface. This discrepancy is a fixture problem to resolve, not proof that it
caused the previous join failures.

Old AP-log counts without a matched host-clock window and a known-good client
control do **not** prove no transmission or uniquely localize the cause inside
MCU firmware. `0x800C` remains an observed generic firmware failure result, not a
root-cause decode. The earlier hardware/PHY-defect and fully-excluded-driver
claims remain withdrawn. The owner reports Wi-Fi working in stock Android.

Rollback remains RAM-only: boot the preserved hw9 diagnostic image or return to
stock through the already verified boot path. No flash command is part of it.
