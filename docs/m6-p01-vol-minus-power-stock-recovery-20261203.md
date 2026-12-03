# P0.1 result: VOL− + POWER starts stock Android recovery, not our p22 (2026-12-03)

Owner, one cold attempt from power-off with USB unplugged: **VOL− + POWER loads
stock Android recovery**, not our CompasOS bootstrap.

## Everything checked after that boot (read-only)

| check | result |
| --- | --- |
| `androidboot.bootreason` path / Android state | booted normally afterwards, new boot_id `44603107-…` |
| p22 (`recovery` → `mmcblk0p22`) | md5 `4112b75b…` — unchanged, still our CompasOS |
| p22 head bytes | legacy uImage `27 05 19 56`, `ih_size` `0x482a7e`, load/entry `0x40800000`, `ih_dcrc` `0x67ba8654`, name `ramdisk` |
| p3 (misc) | md5 `b5cfa9d6…`, sector 0 all zero — the loader did not leave `boot-recovery` behind |
| partition table | `recovery` is a symlink to `mmcblk0p22`; only one recovery-sized partition (27,262,976 B); `bootimg`/`kernel`/`ramdisk` are 5–20 MB slices |

So there is no second recovery partition our image could be sitting in: the loader
read p22 and still rendered a stock recovery UI. The bytes on p22 are ours.

## What that means

The bootloader does not execute our uImage *as uImage*. Where the Casio-derived
source helps: `boot_kernel(recovery)` does not `bootm` the partition. It reads the
partition as an **Android boot image** (`fastboot_boot_img_hdr`: kernel_size,
ramdisk_size, page size), copies kernel and ramdisk to fixed addresses, and runs
`CONFIG_KERNEL_BOOT_CMD` — a `bootm` list with three arguments. Our p22 is a plain
legacy U-Boot uImage (`0x27051956`), not an Android boot image, so a vendor loader
built the same way would not find a kernel header in it and would show its stock
recovery path. That is consistent with everything observed. It remains a source
analogy, not proof about M6's own loader.

## Consequence for the plan

Installing into p22 is the wrong target if the loader wants an Android boot image
there. Two candidates, both needing evidence before any write:

1. Put a proper **Android boot image** in p22 (kernel + our ramdisk as the Android
   boot-img fields) — this is what earlier "probe 39" claimed worked with our own
   uImage though, so the claim and the format conflict and one of them is wrong.
2. Keep Linux out of p22 entirely and use p28 (Android boot image today) with a
   selector that hands off — the route the current plan's P0.3/P0.4 already prefers.

No write was performed. p22, p28 and p3 are byte-identical to the pre-test backups.
