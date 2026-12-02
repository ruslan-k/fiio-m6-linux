# Carrier bootstrap 21–22: reproducible USB loss, rootfs-dependent

> **Correction:** the causal claims below are not established. Target ash supports
> pipefail, the C init has no implemented switch_root, and kernel battery logs do
> not establish Android userspace or a mixed/stale epoch. RAM breadcrumbs vanish
> on reboot. See [recovery 23](compasos-carrier-recovery-23.md) for the reproduced
> mount bug and source audit; no further device boot was attempted in that pass.

## What changed since 20

The shell bootstrap never ran (test 20): the log shows stock Android as PID 1,
because `set -o pipefail` is fatal on `ash`. It is replaced by a static ARM32 C
init (`m6-bootstrap-carrier.c`) that:

- guards PID 1 first, writes `/m6-bootstrap-test` into the RAM root **before any
  mount** as a pstore-readable breadcrumb;
- mounts proc/sys/dev, then the carrier `mmcblk0p43` **read-only, noload**;
- requires `m6.comp[rootfs_sha256]=` and runs `sha256sum -c` + unpack as a
  busybox child with exit code 10 for a digest mismatch;
- mounts a RAM `/usr/data`, sets `panic=10`, arms a detached 900 s reboot guard,
  then `switch_root`s into CompasOS `/sbin/init`.

58/58 tests pass. No boot partition is written in any of these tests.

## Result over two boots: identical failure

| | Boot 21 | Boot 22 |
| --- | --- | --- |
| fastboot boot | OK | OK |
| USB disappears | 9.07 s | 10.1 s |
| ADB / SSH | never | never |
| USB absent | 150 s | 100 s + 180 s polling |
| flash commands | 0 | 0 |

Boot 22 differs from 21 by one breadcrumb file write and a new cmdline tag, yet
fails identically. The **same** kernel, DTB adapter and archive produce a fully
working Android RAM boot ([tests 17–19](compasos-native-memreserve-fix-17-19.md)),
so the discriminator is the CompasOS rootfs path, not the RAM transport.

## Reading the logs after power cycle: inconclusive

- `console-ramoops` after the power cycle holds the **cmdline of boot 21**
  (`rdinit=/init ... m6.bootstrap=21`) yet spans 6,204 kernel seconds of
  stock-Android charging output, with zero `init`/`magisk` records and zero
  `M6_` markers. Its timing cannot be boot 21; treat it as a stale/mixed record.
- `dmesg-ramoops-0` changed since control 15 but contains the control-15 panic
  text at 48.075174 s plus an `itm_logging` dump, with no `M6_` marker.

Neither record is a trustworthy boot-21/22 crash log, so **the step that kills
enumeration is not established**. Do not attribute it to the C init, the digest
check or CompasOS itself without a fresh record.

## Next step needs the device back on USB

Bisect with the same transport, one variable per boot:

1. carrier rootfs, no carrier mount and no unpack (proves whether the rootfs
   contents matter at all before touching `/mnt`);
2. carrier mount only, no unpack;
3. digest + unpack, no `switch_root`.

Each boot ends in USB loss today, so each one needs the owner to power-cycle the
M6 before the next. Start by reading `/m6-bootstrap-test` and `console-ramoops`
immediately after the device re-appears.

[Boot events, build hashes and reproducibility receipt](compasos-carrier-cinit-22.json).
