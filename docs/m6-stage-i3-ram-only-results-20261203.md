# Stage I3: RAM-only boots against the live unit (2026-12-03)

Owner authorised booting. Every run below used `fastboot boot` only: **no
`flash`, no erase, no partition write**. p28 and p22 were hashed before and
after every run and never changed.

## What the device actually does

| run | image | result |
| --- | --- | --- |
| control ×2 | `ram-control-a88244c/boot-linux-ram-control.img` | Android boots, `boot_completed=1`, new boot id |
| canary selector ×1 | `p28-canary-selector/boot-linux-canary.img` | hangs; recovered by re-booting the control image |
| canary selector ×3 | rebuilt with DTB bootargs | Android boots, **selector never ran** |
| Linux canary ×1 | `linux-ram-canary/boot-linux-canary-v1.img` | hangs; recovered by re-booting the control image |

## What the runs proved

1. **A successful RAM boot is not observable as our boot.** In every run that
   reached Android, `/proc/cmdline` was the stock Android ramdisk's
   (`rdinit=/init m6.boot=ramdiag`), `/proc/1/cmdline` was
   `/init --second-stage` from a 810,720-byte Magisk init, and dmesg held no
   marker of ours. The kernel never parsed the cmdline of the image we sent.
2. **Image acceptance is not reproducible.** The identical control image was
   accepted twice and later rejected with `remote: 'invalid boot image'`; one
   more time `Booting FAILED (Status read failed (No such device))` after a
   successful transfer. Whether the vendor U-Boot ever boots the image we sent
   is therefore unproven for every transport built here.
3. **A Linux userspace in RAM has never been observed booting in this
   session.** The 2026-12-01 note that `boot-linux-android-v0.img` reached
   BusyBox init is not reproduced today: its reboot produced no adb or dropbear
   session and the device stayed in fastboot.
4. **The p28 selector image is a valid p28 replacement but has never
   executed.** Its DTB bootargs were verified offline (`m6.boot=canary` present
   in `/chosen/bootargs`), and the runs that used it booted Android, i.e. some
   other ramdisk, with a previous run's cmdline.

## Consequences for the plan

- Stage I3 as written ("RAM-only canary, then partition write") cannot be
  completed while the transport is not demonstrably ours. The gating question is
  no longer the selector — it is whether this unit accepts any legacy uImage
  through `fastboot boot` reproducibly.
- The recovery path that works is: power cycle → Next-key fastboot →
  `fastboot boot ram-control-*.img` → healthy Android. That is the only rescue
  established on hardware.
- `linux-ram-canary/boot-linux-canary-v1.img` (v0 userspace, `/init` marker that
  logs `m6-linux-canary-up` then execs `/sbin/init`) is the smallest thing that
  could prove Linux-in-RAM. It hung once and must be retried only with serial or
  a second observable channel, because a black screen proves nothing.

## Not attempted

No `fastboot flash`, no erase, no p28 write, no misc/BCB access.
