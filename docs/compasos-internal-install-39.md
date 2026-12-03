# M6: CompasOS installed in internal memory (probe 39)

> **Superseded installation recommendation (2026-12-03):** see the
> [active installation plan](../LINUX-INSTALLATION-PLAN.md) and
> [later recovery/disk-root evidence](compasos-diskroot-ram-probe-51.md).
> This is a historical probe, not the current installed state. The subsequent
> persistent BCB loop disproved the universal fallback claim below; p22 was
> restored to the pre-experiment backup (identified here as third-party recovery).
> Do not repeat the historical write procedure or use M6_INSTALLED.

## Result

CompasOS now lives on the device and boots **without any host or USB image**.
It is written into the **recovery partition `p22`**, not the Android boot path:

- normal power-on → **Android 1.0.4**, untouched (`p27`/`p28`/`p29`/`p32` still
  byte-identical to the pre-work backup);
- `adb reboot recovery` (or the bootloader's recovery reason) → **CompasOS from
  eMMC**, its own player, its own USB/ADB/SSH, microSD media.

Both directions were exercised twice. This is a real install, and a failed
CompasOS boot cannot strand the device: the ramdisk either reboots into Android
by itself or is bypassed by an ordinary power cycle.

## Why p22 and not p28

`p28` is the Android boot ramdisk (5 MiB, Magisk-patched). Writing it makes
CompasOS the default OS and removes the only discovery-free way back. `p22`
recovery (26 MiB) is not part of a normal boot, so Android remains a complete,
independent rescue channel — and `dd` from rooted Android is the restore path
(proven: every partition was read, written and verified this way).

The partition previously held a third-party 1.0.3 "root recovery" (2019-12-13)
that answered `adb reboot recovery` with a screen but **no USB at all**, so it
was unusable as a rescue channel. Its exact bytes are preserved in
`backups/pre-internal-install-44971bd3/recovery.partition.img`
(`ff2dc01bd297ae16…`).

## What was built

`boards/fiio_m6/boot/m6-bootstrap-carrier.c` gained an `M6_INSTALLED` variant of
the already hardware-accepted carrier handoff:

- writes `10` to `/proc/sys/kernel/panic` so a PID-1 crash reboots instead of
  hanging;
- the 120 s watchdog reboots to **Android** (`LINUX_REBOOT_CMD_RESTART`) instead
  of to host-only fastboot;
- every failure path reboots after 5 s instead of `pause()`-ing forever;
- rootfs source order: eMMC carrier `p43` (pinned SHA-256) → microSD copy at
  `/card/compasos/rootfs.cpio.gz` verified against its own `.sha256` → fail.

The RAM variant is unchanged (test asserts it still reboots to fastboot and has
no SD fallback). `player/tests/test_m6_installed_variant.py`;

Suite: **79/79** M6 tests.

## Image and install

- uImage: 868,014 bytes, header copied from the original `p22` (load
  `0x40800000`, OS/arch/type `5/22/3`), header and data CRCs valid;
  SHA-256 `1d03c321b61f4e9680c5a859de759f6471357888dbff607114f65b199b2614da`.
- `init` = installed carrier init (`050d01ba…`), rootfs pin
  `385390575d13…` (the media build from probes 35).
- Written from rooted Android: zero 26 MiB → `dd` image → `sync`; the whole
  partition reads back as `ebe532c5d827f895…`, exactly image+zeros.
- Restore: `dd if=/data/local/tmp/m6-p22-backup.img of=/dev/block/mmcblk0p22`
  (`ff2dc01b…`, 27,262,976 bytes, already staged on the device).

## Hardware evidence

| Step | Observed |
|---|---|
| `adb reboot recovery` #1 | USB `04e8:6860`, `ID_SERIAL=FiiO_M6_Linux_RAM_diagnostic…` (our gadget), boot `c5a178cf…`, `/run/compasos.log` shows `M6_STATE_PERSISTENT`, `M6_MEDIA_READY`, `M6_BOOT_READY player=stable caps=0` |
| Media | `/data/local/br/data/mnt/sd_0` = `mmcblk1p1`; `CompasOS-Test/pilot-35.wav` and `compasos/rootfs.cpio.gz` present |
| Sandbox | self-test OK, `CapEff/CapBnd=0`, `/dev/mmcblk*` absent |
| Stability | accepted at uptime 76 s; same boot UUID still alive at 182 s (past the 120 s watchdog) |
| Normal reboot | Android 1.0.4, `sys.boot_completed=1`, new boot UUID — **fallback proven** |
| `adb reboot recovery` #2 | boot `7889d2f9…`, self-test OK, media ready, accepted at 76 s — **repeatable** |

## Not proven / open

- Physical screen, touch and analog audio on the installed build: this host has
  no camera. Player log shows display/framebuffer/evdev init and
  `M6_PRESENT frames=1`, not a photographed frame.
- USB Storage mode still exits 127 (`usb_dev_mass_storage.sh` is absent and the
  player is capability-free); Wi-Fi stays the owner-accepted RAM-only state;
  Bluetooth is not integrated.
- The bootloader reports `androidboot.mode=normal` for the recovery reason; the
  image does not depend on that flag.
- `p22` is not a normal-boot dependency, but a factory reset or vendor OTA would
  replace it: re-run this install after either.

## Next

1. USB mass-storage mode with a capability-scoped helper (the only failing
   subsystem in the player log).
2. Bluetooth stack on `scsc_h4_0`; Wi-Fi integration into the installed build.
3. Physical acceptance pass (screen, touch, analog out) with a camera.

[Machine-readable receipt](compasos-internal-install-39.json).
