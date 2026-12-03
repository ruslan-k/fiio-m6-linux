# Historical hypothesis: key-triggered recovery source (2026-12-03)

**Superseded:** [direct inspection of the live p22 archive](m6-current-recovery-identity.md) shows this image is Android recovery, not CompásOS. Its `sbin/recovery` and `sbin/magisk` were misidentified as a Linux bootstrap. The claimed dual dispatch path and built-in stock recovery source were never demonstrated. Do not use the hypotheses below for flashing decisions.

Two boots compared, both read-only.

## Boot A — `adb reboot recovery` (23:15)

Our CompasOS ran from p22: USB gadget, ADB + dropbear.

## Boot B — VOL− + POWER (23:16, owner saw the legacy menu)

`/cache/recovery/last_log` was written by an **Android 7.0 recovery**:

```
[0.000716] Starting recovery (pid 1845) on Thu Dec  3 15:15:11 2026
[0.000762]   3 /kernel  emmc /dev/block/platform/13540000.dwmmc0/by-name/kernel
[0.000805]   4 /ramdisk emmc /dev/block/platform/13540000.dwmmc0/by-name/ramdisk
[0.596018] Command: "/sbin/recovery"
[0.599003] ro.bootimage.build.date=Fri Dec 13 15:39:19 CST 2019
[0.599039] ro.bootimage.build.fingerprint=Android/m6/smdk7270:7.0/NRD90M/FiiO12131539:user/test-keys
[66.544211] -- No package file selected.
```

`ro.boot.mode=normal`, `ro.bootmode=normal` — the loader told the kernel nothing
about recovery. There is **no** USB mode in that boot, which is why the host saw
nothing.

The recovery image itself is dated **2019-12-13** — the same build date the earlier
probe-39 notes recorded for the third-party root recovery found in p22 before we
replaced it. So the legacy menu is very plausibly *that* image, running from the
kernel/ramdisk partitions rather than from `recovery`.

## What this explains

- `adb reboot recovery` writes `boot-recovery` into misc, and the kernel then loads the
  payload at the `recovery` partition (p22) — which is ours, so our Linux runs.
- VOL− + POWER is handled **before** the Android kernel boots at all: the loader reads a
  **kernel** partition image which, on this unit, carries the 2019 recovery ramdisk.
  Nothing in p22 is consulted.
- That also explains why the same combination worked once and then not: it depends on
  timing/state of the loader's key sampling, not on anything we control.

## Consequence for the plan

p22 is not the key-path payload. Installing Linux there gives a Linux that only Android
can select — which is exactly the state we are in and why probe 39's "universal
fallback" claim collapsed.

Two facts now stand:

1. A key-triggered, host-free recovery **does exist** on this device (VOL− + POWER,
   loader-level), and it renders the 2019 recovery menu. That is a real independent
   rescue path, just one we have not yet aimed at.
2. The kernel-side recovery payload is `kernel` (20,971,520 B) and/or `ramdisk`
   (5,242,880 B) — dumps not yet compared with the OTA's kernel/ramdisk.

## Next read-only step

Dump `kernel` and `ramdisk` read-only and compare against the OTA 1.0.4 kernel and
ramdisk, and against the OTA recovery. If the legacy menu's payload is found there, we
know which partition to aim a canary at; if the sizes match the OTA stock bytes, the
menu comes from somewhere else and the loader's own fallback is the explanation.

No partition was written. p22 `4112b75b…`, p28 `6383e695…`, p3 `b5cfa9d6…` unchanged
after both boots; Android boot_completed=1, new boot_id `11c194a0-…`.

## Correction after scanning the kernel partition

The header of this report was wrong: the key-triggered recovery payload is **not** in the
`kernel` partition. Scan results:

- `kernel` (20,971,520 B, md5 `f17198ff…`) is the stock 1.0.4 kernel — its first
  13,285,184 bytes are **byte-identical** to the OTA `kernel` entry, then zero padding.
- `ramdisk` (5,242,880 B) is byte-identical to **p28** (uImage at 0, `ih_size` 2,401,942,
  load/entry `0x41000000`) — i.e. the Android boot ramdisk, not a recovery.
- The `070701` hit inside `kernel` at `0x96a901` is the cpio usage string inside a gzip
  decompressor's error text, not an archive. No recovery ramdisk exists in either.

So the loader does not take the recovery payload from `kernel`/`ramdisk`; those hold the
stock kernel and the stock Android ramdisk. Where the 2019 recovery comes from is still
unresolved — the remaining candidates are the loader's own built-in copy, `engmode`, or a
restore of `recovery` that our reads do not see.

What is now solidly established, and useful:

- VOL− + POWER starts a **real, host-free, nonpersistent recovery** whose runtime is
  Android 7.0 recovery built 2019-12-13 (same build date as the third-party root recovery
  probe 39 found in p22 originally).
- `adb reboot recovery` starts **our p22 CompasOS** — the kernel-side path honours p22.
- The two paths do not share a payload. Installing Linux in p22 therefore cannot serve the
  key path, and vice versa.
