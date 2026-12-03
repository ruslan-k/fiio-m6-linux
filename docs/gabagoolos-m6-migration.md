# GabagoolOS replacement for the FiiO M6 — phase 1 (experimental)

## Decision and provenance

GabagoolOS is the sole **new player target**. CompásOS remains a frozen reference
and rollback path; its existing build/boot entry points are not repointed until
the new target meets the acceptance gates below. This is not a renamed
CompásOS binary or a working ARM Rockbox port.

Upstream: https://github.com/SmallGaps/gabagoolOS/tree/2a2d114a9768793a6202f561b052ad4407e13e7a
(pinned source, upstream README advertises 1.2.8). It is a Rockbox fork with
the LVGL UI under `apps/sloppy`, not a standalone LVGL frontend. Upstream
`tools/configure` target 301/hibyr1 is a hosted Linux MIPS build (8 MiB Rockbox
buffer); `firmware/export/config/hibyr1.h` already sets 480×800 RGB565.
Do not use its firmware updater, R1 bootloader, USB gadget, power scripts,
MIPS binaries, prebuilt codecs/plugins or automatic OTA on the M6.

The M6 baseline is commit [a58ddc0b0a363408150b06b0f62150d08f34a52d](https://github.com/ruslan-k/fiio-m6-linux/commit/a58ddc0b0a363408150b06b0f62150d08f34a52d).
The latest [disk-root evidence](compasos-diskroot-ram-probe-51.md) proves a
persistent p43 ext4 root reached via RAM transport, not a safe installed boot.
The current p22 is the pre-existing Magisk/root-patched Android recovery, **not** CompásOS: its full-partition SHA-256 is `ff2dc01bd297ae160a7a35471c5c32c4aaf7485dd0ec5269a3b4c794bf8eb762`, and its unpacked cpio contains `sbin/recovery` and `sbin/magisk` but no CompásOS files. A past probe temporarily installed CompásOS there; that is not the current state. Preserve p3 misc and all boot partitions. The latest Next-key fastboot observation is not an independently tested restore.
Never enable M6_INSTALLED, write BCB, flash p22/p27/p28/p29/p32 or modify p30,
boot0, EFS or calibration as part of this migration.

## What this change actually adds

- `gabagool/build-upstream.sh`: pinned, host-only checkout and R1 SDL simulator
  build. It refuses a dirty or mismatched source tree. It does not produce
  firmware, access ADB/fastboot or install anything on a device.
- `gabagool/m6_display.[ch]`: an experimental standalone RGB565 rectangle /
  DECON present API derived from the existing LVGL display backend, without
  LVGL calls. Uses the existing M6 ABI and pixel headers. Not linked into
  Rockbox yet. Compile only using the audited M6 headers and ARM32 toolchain;
  the old player remains unchanged.
- `gabagool/README.md`: host commands and limitations.

## Implementation order and gates

| Stage | Work | Acceptance |
| --- | --- | --- |
| G0 | Pinned R1 simulator, reference screenshots, local files | Home/library/Now Playing and playback in host simulator; record commit/build log |
| G1 | New hosted ARM32 M6 Rockbox target, compiler configuration, ELF/codec/plugin ABI, legacy clock/stat wrappers | Frozen ARM hard-float musl compiler; readelf confirms ARM EABI, interpreter/dependencies match rootfs; no MIPS or updater binaries |
| G2 | Connect Rockbox LCD update and rectangle callbacks to standalone display backend; use contiguous or correctly strided RGB565 from the compositor | Exclusive display owner, camera color/orientation test, retired fences and clean shutdown; no generic fbdev mmap fallback |
| G3 | Port input to actual M6 event nodes and legacy 16-byte ARM32 evdev record | Physical taps, releases, volume, next/play/previous and power; no R1 event IDs |
| G4 | Hosted PCM through M6 ALSA/tinyalsa, reuse verified ES9018Q2C routing | Known WAV/FLAC/MP3, physical headphone output at safe gain, channel and underrun checks; no HiBy mixer scripts |
| G5 | Rockbox tree/resources/codecs, sandbox and SD settings | New isolated .gabagoolos-m6 state; do not change .compasos-m6 or existing .rockbox; music read-only initially; no root/caps/control FD leaks |
| G6 | RAM-only launch through existing USB/SSH-controlled transport | Preserve old PID1 and watchdog; acceptance tied to the actual new executable and observed first frame, not just a process name; >120 s liveness, clean return to stock |
| G7 | Optional Wi-Fi/power/BT integration and durable storage | Reuse audited native SCSC service; no HiBy network scripts; userspace H4 stack needed for BT; no stock partition writes |

### Hardware seams

Upstream hosted implementation references:
`firmware/target/hosted/hiby/r1/button-r1.c`,
`firmware/target/hosted/hiby/pcm-alsa-hiby.c`,
`firmware/target/hosted/hiby/r1/powermgmt-r1.c`,
`firmware/target/hosted/hiby/usb-hiby-gadget.c`.
These are porting references, not M6 drivers. Audit feature macros and source
selection to exclude HiBy-only code, including `apps/sloppy/sloppy_ota.c`.
Keep network/OTA, USB storage/DAC, poweroff/reboot hooks and Bluetooth disabled
until separately validated. Do not expose raw disks, /dev/mem, Android data or
private credentials to the player.

Reuse `player/src/hardware/display/m6_decon_abi.h` (0x458846d1, 1416 bytes,
8 windows, channel 1, RGBA8888=2) and the existing ION compat ABI; do not
replace them with guessed generic fbdev calls. Reuse
`player/boards/fiio_m6/include/linux/input.h` only for the M6 target.
Audit the original clock linker wrappers in m6_decon.c separately; the extracted
display adapter deliberately does not provide them.

Keep `player/scripts/device/m6_chroot.c` and the existing boot scripts untouched
until a separately named, audited Gabagool launcher exists. Current acceptance
and executable identity are CompásOS-specific. Do not use its existing marker
as proof that GabagoolOS works.

## Licensing and verification

Upstream Rockbox/GabagoolOS is GPL-2.0-or-later, with additional notices.
The existing CompásOS tree carries GPLv3; the extracted adapter is marked
GPL-3.0-only. Before integrating or distributing a combined build, audit
individual source/asset licenses, select compatible GPLv3 terms where allowed,
and provide corresponding source and notices. Do not distribute proprietary
FiiO blobs or private device material.

This commit is a source-level migration start, not a built, booted or accepted
firmware. No host build, ARM compile, physical display test or device change
is claimed. All gates above remain open.

## Upstream maintenance

Use the [pinned upstream + M6 patch stack workflow](../gabagool/UPSTREAM.md).
Keep native target changes as small ordered Git patches, separate from the
upstream tree. Each future pin bump must replay patches, pass host and M6
regressions and be reviewed independently; never auto-deploy upstream changes.
