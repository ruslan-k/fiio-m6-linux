# P0.1 result: VOL− + POWER enters stock Android recovery on the M6 (2026-12-03)

Owner observation, one attempt, from power-off with USB unplugged:

> VOL− + POWER загружает android recovery

Meaning: the combination is a **working, host-free, nonpersistent recovery selector**.
The M6 bootloader sends that boot to the recovery partition, which today holds our
CompasOS bootstrap (p22, `ff2dc01b…`).

## The important consequence

Either the screen the owner saw *is* our CompasOS (p22), or the bootloader uses a
different recovery partition than `mmcblk0p22` and our image was never what started.

Distinguishing them needs no write and no UART: wait for the screen to show what it
shows, then plug USB in and check `lsusb`/`adb`.

- `FiiO_M6_Linux…` gadget and no `adb` → our p22 ran: P0.1's selection requirement is
  satisfied, and the SD restore path becomes independent of Android.
- Android recovery UI, `adb` present, `boot_completed` normal, p22 hash unchanged →
  the bootloader boots a recovery we are not installed in; the next read-only step is
  to hash every candidate partition (`recovery`, `bootimg`, `ubootupload`) and dump the
  `bootloader` partition to grep for its recovery dispatch.

After the boot, re-read p3: the BCB must still be all zero in sector 0
(`bb9f8df6…`), because the loader derives `INFORM_RECOVERY` from `boot-recovery` in the
misc partition and a consumed/written BCB here would matter.

## State at the moment of reporting

No USB device attached to the host (`lsusb` shows nothing with FiiO/Google IDs, `adb`
returns an empty list), so the platform is verified only from the owner's eyes. Nothing
was written; no partition has been touched today.
