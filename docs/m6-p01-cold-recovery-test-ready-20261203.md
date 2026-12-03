# P0.1 ready: cold-boot recovery test is fully reversible now (2026-12-03)

Consultation `chatgpt-use` `m6-r12`: test the officially documented **POWER + VOL−**
combination before any bootloader reverse engineering. FiiO's own M6 recovery
instructions document holding both for ~5 s from power-off, corroborated by 1.0.4
users. If it launches p22, we have the host-independent entry path without touching
p28, misc or the bootloader.

Correction to earlier reasoning: the Espresso source menu is entered with volume-up,
but that is Casio's board, not the M6. The M6 uses **VOL− + POWER**.

## Preconditions verified today (all read-only)

| item | value |
| --- | --- |
| Android | `sys.boot_completed=1`, boot_id `fdd6c8e8-337c-410b-b841-493166fa325f` |
| p3 (misc) | md5 `b5cfa9d6c8febd618f91ac2843d50a1c`, sha256 `bb9f8df6…3af8` |
| p3 sector 0 | all zero, no `boot-recovery` string — the BCB is clear |
| p22 | md5 `4112b75b…`, sha256 `ff2dc01b…` (our Linux bootstrap) |
| p28 | md5 `6383e695…`, sha256 `df64444e…` (stock+Magisk Android) |
| partition names | `misc`, `recovery`, `bootimg`, `kernel`, `ramdisk`, `ldfw`, `ubootupload` under `/dev/block/platform/13540000.dwmmc0/by-name/` |

Backups on the device (`/sdcard/m6-recovery/`, internal storage) and on the host
(`~/.hermes/cache/m6-i0/restore-p22/`): `p28.img`, `p22.img`, `p3.img`, all
cross-checked readback-against-host.

## The test (needs the owner and the device, ~10 minutes)

Per attempt:

1. `adb reboot -p` (full power-off, not reboot) or hold power → power off.
2. Unplug USB — the whole point is a host-free start.
3. Hold **VOL− + POWER** for ~5 s.
4. To prove p22 actually ran, watch for our USB gadget: the M6 should appear as
   `FiiO_M6_Linux…` with SSH, and after reconnecting USB `adb` should be absent
   (our bootstrap, not Android). Screen behaviour is secondary evidence.
5. Long-press power for ~10 s to get out; let Android boot normally; confirm
   `boot_completed=1` and a new boot_id.
6. Re-read p3: md5 must still be `b5cfa9d6…` and sector 0 still zero.

Repeat three times, at least one from a genuinely cold (battery-idle) state.

## Pass / fail

- **Pass**: p22 runs from power-off three times, p3 unchanged each time. That closes
  P0.1's key requirement and makes the SD-restore path genuinely independent of
  Android.
- **Fail** (Android boots normally, or nothing happens): dump the named `bootloader`
  partition next and grep it offline for `FASTBOOT MODE`, `RECOVERY MODE`,
  `boot-recovery`, inform constants — read-only, no writes. Do not try random
  combinations.

Nothing was written to any partition to prepare this.
