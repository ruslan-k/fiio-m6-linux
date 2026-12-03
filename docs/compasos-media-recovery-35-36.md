# M6: media fix and a proven recovery route (probes 35–36)

## Result and scope

Two things were learned on hardware, no boot partition was written.

1. **Media fix (35).** CompasOS booted from RAM, the microSD card was bound at the
   player's real media root `/data/mnt/sd_0`, and a capability-free native probe
   inside the player's own mount namespace enumerated it through the **real
   library walker**: one WAV delivered, zero skipped, whole-disk nodes still
   absent. The player owned no capabilities before and none during the probe.
2. **Recovery is reachable.** After the 35 session was closed by an ordinary
   reboot, the unit came back in **Android firmware 1.0.4 stock recovery**
   (MTP mode, `04e8:6860`), not normal Android. `adb reboot bootloader` — the
   route previously reported as "returns to Android" — therefore does reach the
   recovery image on this unit; Android was simply not allowed by the menu.
   Android remains reachable by the documented forced restart (Power + Play
   ≈10 s), which is what ended this test.

So the boot path is not one-way: recovery and Android are both reachable without
keys. That is the minimum independent path a permanent ramdisk install needs.

## Why media did not exist before

`m6-compas.sh` mounted the card only to create `.compasos-m6` state and bound that
state into the sandbox. The player mounts media at `/data/mnt/sd_0` and nothing
was ever mounted there, so library, file browser, artwork and queue all saw an
empty, unmounted card. Separately, on this board `mmcblk0` is the internal eMMC,
so the shared SD-slot sysfs nodes would have reported the card present forever;
the M6 build now uses `mmcblk1`/`mmcblk1p1` and accepts only an `mmcblk`-major
mount as the card.

## Smallest shared mechanism

- Board macro `SD_SYSFS_DISK`/`SD_SYSFS_PARTITION` (`mmcblk1`/`mmcblk1p1` on
  `BOARD_FIIO_M6`, unchanged `mmcblk0`/`mmcblk0p1` elsewhere) used by every SD
  probe, CID read and presence check in `gui_library_sd.c`.
- M6-only: a mounted root whose device is not an `mmcblk` device is not the card.
- `m6-compas.sh` bind-mounts the validated FAT32 slot partition at
  `/data/mnt/sd_0` after the state bind and requires the mountpoint, logging
  `M6_MEDIA_READY`.

Tests: `player/tests/test_m6_media.py` compiles the real predicates and calls the
real walker; both cases failed before the change. Suite: **77/77** M6 tests.

## Verification

| Step | Evidence |
|---|---|
| Offline | 77/77 M6 tests; only `etc/m6-compas.sh` and the player ELF differ in the rootfs; actual-image relocation emulation passes |
| Carrier update | `/cache/compasos/rootfs.cpio.gz` `385390575d13…`, prior `a5b291de48a2…` kept as `.before-media-35`, staged/backup/final hashes read back on device |
| RAM boot 35 | `fastboot boot`, boot UUID `2f0c2c56-e13a-418d-939c-e1945389c78e`, `/run/compasos.log` shows `M6_MEDIA_READY`; player PID stable past 478 s, caps 0 |
| Media (native) | `/data/mnt/sd_0` is the card partition; card CID read; probe in `/proc/1587/root/tmp` with caps 0 found `CompasOS-Test/pilot-35.wav`; file read back byte-identical to the host copy |
| Recovery reach | `adb reboot bootloader` from stock Android → recovery image; MTP `04e8:6860` observed ≥150 s; recovery adb shell denied as expected (`/system` ro/noexec, `ro.debuggable=0`) |
| Return | Power + Play ≈10 s → Android 1.0.4 `a8e26ab7…` (earlier boot) |

## Limits (not proven)

- No physical confirmation of the player's UI, touch or audio on the card
  content: this host has no camera. Settings + media mounts, card identity and
  the library walker are proven; pad/touch/list screens are not.
- USB Storage still fails (`usb_dev_mass_storage.sh` absent; the player is
  capability-free), Wi-Fi remains the owner-accepted RAM-only state, and
  Bluetooth has not been integrated.
- Recovery was entered only via the bootloader reason. The stock recovery menu's
  own items (apply update, wipe) were never exercised, and no image has been
  flashed from it yet.
- Cache/misc may be written by stock recovery; no update or wipe was requested.

## End state

Carrier at 35 (`385390…`, `.before-media-35` retained), RAM session closed,
Android 1.0.4 running. Next: one recovery run that actually installs the
ramdisk from the card and proves the normal boot plus a recovery fallback.

[Machine-readable receipt](compasos-media-recovery-35-36.json).
