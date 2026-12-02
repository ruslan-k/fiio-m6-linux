# Carrier bootstrap 21: C init, no USB, device needs a physical power cycle

> **Correction:** the explanations below are historical, not verified results.
> Target BusyBox ash supports pipefail; this C init never implemented switch_root
> and its mounts were incorrectly skipped. A RAM breadcrumb does not survive a
> reboot. See [recovery 23](compasos-carrier-recovery-23.md) for execution evidence
> and the mount fix. Do not boot this prototype as a working handoff.

## Why re-do the carrier path at all

Test 20 was supposed to run the CompasOS launcher but never did. Its crash log
shows the **stock Android `init`** as PID 1 (`magiskinit`, `init first stage
started!`), i.e. Android booted from the flashable path, which then hung on
`jbd2/mmcblk0p43` and panicked. The custom bootstrap produced no marker at all.

Two shell-level defects explain a dead bootstrap:

1. its first statement was `set -o pipefail`, which `ash` rejects as an invalid
   option and exits — the same trap that bit the launcher script before;
2. every "failure to find a verified carrier" path called `switch_root` into a
   stock copy, which is not a fallback on the real device.

The shell bootstrap is therefore replaced by a **static ARM32 C init** that does
the same job with explicit, reportable failure labels instead of silently dying.

## New init (`m6-bootstrap-carrier.c`)

- PID-1 guard first; every step logs to `/dev/kmsg` at emergency priority.
- Mounts proc/sys/devtmpfs only if not already present, then the carrier
  (`mmcblk0p43`) **read-only, noload, nosuid, nodev, noexec**.
- Requires `m6.comp[rootfs_sha256]=` on the command line.
- Runs the digest check and unpack as a busybox child with distinguishable exit
  codes: 10 = digest mismatch, other = unpack failure. Every stage has its own
  marker (`CARRIER_MOUNTED`, `ROOTFS_TMPFS`, `DIGEST_OK`, `UNPACK_OK`,
  `CARRIER_RELEASED`, `GUARD_ARMED`).
- Mounts a RAM `/usr/data`, writes `/m6-bootstrap-verified`, sets
  `panic=10` so a kernel panic reboots instead of parking.
- Arms a detached `m6-boot-guard` child (900 s) that reboots unless CompasOS
  disarms it, then `switch_root`s into the real CompasOS `/sbin/init`.
- Unmounts the carrier before entering CompasOS, so the eMMC is not left with a
  live journal.

No boot partition is written; the image is a RAM transport only. **58/58 tests
pass**, including a new test for the carrier-init variant and the rejection of a
script masquerading as init.

## Hardware result: no USB at all

One RAM boot. USB left fastboot at 9 s and **never came back**: no
`04e8`/`18d1` device for ~195 s, no ADB, no SSH. Logs cannot be read while the
device is in this state, so none of the bootstrap markers could be confirmed.

The device is now not enumerating on the host bus at all. The same controller
state was observed before after `usb 3-2: error -71`, and was only cleared by a
full power cycle. **This run cannot be classified as pass or fail; the M6 must be
power-cycled by hand before any further step.**

Most likely outcome of the run, given the above: the bootstrap reached the
handoff and CompasOS started without a working USB/ADB gadget. That is a
hypothesis, not an observation.

## Next step, after physical recovery

1. Read `/sys/fs/pstore/console-ramoops` first, before anything else, and
   classify the earliest fault by timestamp.
2. If the log shows `GUARD_ARMED`/`HANDOFF` markers, the carrier path works and
   the remaining issue is the USB gadget inside CompasOS — instrument that.
3. If the log is empty, treat it as a silent hang and add early markers only.

[Build, test count and device events](compasos-carrier-cinit-21.json).
