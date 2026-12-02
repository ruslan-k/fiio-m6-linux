# M6 bounded bootstrap probe 09: hardware root handoff confirmed

## Hardware result

One RAM-only diagnostic boot reached **PID 1 with root=tmpfs on the M6**.
The independent userspace watchdog issued `reboot(..., "fastboot")` after
30 seconds. USB was observed leaving fastboot and returning; the host then used
`fastboot reboot` to restore stock Android 1.0.4. Its `sys.boot_completed=1` and
new boot UUID were read back. No physical intervention was requested.

Evidence from `/sys/fs/pstore/console-ramoops`, retrieved after Android boot:

```text
13.670758  M6_BOOTSTRAP_START
13.670792  M6_BOOTSTRAP_PID1_OK
13.671707  M6_BOOTSTRAP_DIGEST_ABSENT
14.542813  M6_BOOTSTRAP_STOCK_UNPACK_OK
14.571941  M6_BOOTSTRAP_SWITCH_ROOT_BEGIN
14.572882  M6_BOOTSTRAP_DIAG_ROOT_OK pid=1 root=tmpfs
43.676868  M6_BOOTSTRAP_REBOOT_FASTBOOT
```

Elapsed from bootstrap START to new-root confirmation: **0.902124 seconds**.
Elapsed from START to watchdog marker: **30.006110 seconds**. Host enumeration
returned to fastboot at 51.86 seconds after the boot command completed; this
includes kernel startup and reboot/USB delays, not just the watchdog interval.

Before: `0b6baca8-3e84-40bc-9c80-2f95c59c3d20`.
Restored Android: `1a55720e-01c4-4f2f-abf2-06788a0d8cbe`.

## Small change from offline gate 08

The same diagnostic C init now forks a 30-second watchdog before root extraction.
A separate process preserves the timer across PID-1 exec and a failed handoff;
there is no signal-handler window around exec. Kmsg markers use emergency
priority so a restrictive console loglevel does not silently filter them.

The watchdog only requests transient fastboot reboot; it does not write a boot
partition. The kernel source's `fastboot` restart command selects mode 0xFC
(`drivers/soc/samsung/exynos-reboot.c`); no kernel rebuild or PMU access was used.

All **48 tests pass, zero skipped**. The new test compiles the watchdog interval
to one second, performs the root handoff in host namespaces and observes the
watchdog's real reboot syscall fail without CAP_SYS_BOOT; the host is never
rebooted. On M6 the hash-verified static ARM binary first passed its non-PID-1
guard (`exit 2`, no watchdog or mounts); the temporary `/dev` file was removed.
The actual RAM image passed relocation emulation before its single hardware run.

Diagnostic uImage: **3,509,326 bytes**, below the 5,242,880-byte p28 limit.
RAM transport SHA-256:
`80a6bcdd6237c95140e1e6626bb301744005f1eaa087225428611ea178780c89`.
Full markers, transport events, boot IDs and image proof:
[bounded probe receipt](compasos-bootstrap-bounded-09.json).

## What this does not prove

This is a custom diagnostic `MS_MOVE/chroot/exec` probe, not a boot of Android
fallback or CompasOS from p43. It starts neither Wi-Fi, Bluetooth nor audio.
The existing production shell bootstrap is still unaccepted. No flash command,
carrier mount or diagnostic write to an internal filesystem was performed;
ordinary Android startup filesystem activity was not measured.

A userspace watchdog cannot recover a kernel hang or a failure before the
watchdog starts. This RAM result is not independent recovery after overwriting
p28 and does not clear the internal-flash gate. Stable integrated firmware is
still unfinished.
