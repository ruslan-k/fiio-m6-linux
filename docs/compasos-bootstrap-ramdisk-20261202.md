# M6 bootstrap ramdisk: what fits, what does not, and the recovery gate

Date: 2026-12-02. Device: FiiO M6, stock Android 1.0.4, kernel 3.18.14 (Exynos 7570),
USB serial `048df47627d4`. Nothing in this document was flashed.

## Audit correction after physical restart

Android 1.0.4 recovered with `sys.boot_completed=1`, boot UUID
`0b6baca8-3e84-40bc-9c80-2f95c59c3d20`. USB enumeration failure did not prove
permanent hardware damage. No further RAM boot was performed during this audit.

Parsing both actual old `present.img` and `absent.img` found the digest token in
the Android header but **not** in the DTB handed to Linux. Both DTBs therefore
lacked it; the old `absent` header also contained a zero digest rather than no
token. These were not valid present-versus-missing-digest experiments.

The corrected builder uses one bootargs string for header and DTB, with argument
validation and two regression tests. The full suite passes 39 tests. The default
large-initrd image remains byte-identical to SHA-256
`181c195a22706f9e248e0da8b5bc011f47d78155fff121ade6ff96de7d1d9f95`.
New `present` and genuinely missing-token transports pass relocation emulation,
but neither has been booted on hardware. This fixes a proven transport defect,
not the unknown cause of every previous hang.

The previous `zonelists_mutex` attribution was invalid: captured kallsyms
addresses were zero. No controlled evidence establishes that `switch_root`
itself caused the reported external abort. Saved pstore has no bootstrap
markers; their absence does not establish that bootstrap never ran.

## The partition is the constraint

`/sys/class/block/mmcblk0p28` (ramdisk) is **5 242 880 bytes**. The CompasOS
rootfs alone is **24 667 024 bytes** compressed (55 MB unpacked), so the RAM
candidate image cannot be written into the ramdisk partition at all. Two-step
delivery is the only option: a small ramdisk that boots, plus the rootfs on a
carrier it can read.

Measured sizes (all read from the live device):

| Piece | Bytes | Fits p28 |
| --- | --- | --- |
| bootstrap uImage | 3 478 069 | yes |
| CompasOS rootfs cpio.gz | 24 667 024 | no |
| cache partition `p43` free | ~287 MB | n/a |

## What the bootstrap is

`boards/fiio_m6/boot/build_internal_ramdisk.py` emits a stock-format uImage that
contains BusyBox, musl, `/init` and **a byte-identical copy of the vendor
Android init as `/stock-init`**. `/init`:

1. mounts `p43` read-only with `noload`;
2. runs `sha256sum -c` against `/etc/rootfs.sha256`; the script checks only the
   presence of a cmdline digest token, not equality of its value (unfixed);
3. streams the rootfs into a tmpfs and calls `switch_root` into `/sbin/init`;
4. attempts a fallback by unpacking the complete stock archive into tmpfs and
   switching to its init. A later direct `/stock-init` exec does not restore the
   missing Android support files in the outer root. Neither path is proven safe.

Carrying a byte-identical vendor init does **not** establish a working Android
fallback or make a failed flash survivable. PID checking currently happens
after mounts; some PID-1 error paths exit; `exec switch_root` has no guaranteed
return path. Do not run this bootstrap as a child or flash it. The next gate is
offline instrumentation and error-path testing, not another blind RAM boot.

## Carrier placement: verified on hardware

The rootfs was written to `mmcblk0p43` (cache) from a live RAM session and read
back read-only:

- write: `24 667 024` bytes streamed to `compasos/rootfs.cpio.gz`;
- read-back digest `037fe6c2aacd9f85cdde6c8567045cdb8de1b6d91b8fb208ed07dfa002005cca`,
  identical before and after the remount;
- `gzip -t` clean;
- only the new `compasos/` files were explicitly targeted; no complete before/
  after inventory proves all existing files unchanged, including journal replay.

Two mount rules the kernel enforces here, both discovered the hard way:

- `noload` suppresses journal replay, not writes by itself. On this dirty p43,
  `-o rw,noload` returned `EINVAL`
  (`EXT4-fs (mmcblk0p43): required journal recovery suppressed and not mounted read-only`).
  Routine boots use `ro,noload`; writing needs `-o rw` **without** `noload`.
- Mounting the same block device a second time while the first mount still
  exists succeeds but keeps the old (read-only) superblock. Unmount first.

## What failed on hardware

`fastboot boot` of the adapter transport was attempted four times. Every attempt
ended without a CompasOS session:

| Attempt | Image | Observed |
| --- | --- | --- |
| absent digest | adapter, stub digest | silent: no adb forward, no SSH answer |
| present digest | adapter, real digest | device reappeared in fastboot |
| absent digest (retry) | adapter | silent |
| present digest | adapter, after `/stock-init` path fix | silent / fastboot |

After the second attempt the USB port stopped enumerating at all
(`usb 3-2: device descriptor read/64, error -71`, `Device not responding to setup
address`), so the last state was not recoverable from the host side.

Some bootstrap trials with `stage` failed; that does not invalidate the earlier
successful stage-plus-boot RAM sessions. No controlled experiment isolates stage
as their cause. Boot-command success alone is not proof of userspace startup.

## Why this is not flashing-ready

`fastboot boot` loads a ramdisk into RAM. A ramdisk **written to p28** is only
reached through the bootloader's normal boot path, and this device has no
volume-key entry into fastboot — recovery requires a working Android session
(`adb reboot fastboot`) or a live RAM session (`reboot -f`). So a ramdisk that
fails to start CompasOS *and* fails its Android fallback would leave no remote
path back.

Before p28 can be written, require hardware-proven handoff and Android fallback,
and an independently proven recovery path. A standalone uImage is not a verified
`fastboot boot` transport on this device: the proven RAM entry is Android-v0 plus
the AArch64 adapter, with gzip-cpio initrd. Physical restart recovered stock
Android while p28 was untouched; that does not prove recovery after overwriting
p28. Flash remains NO-GO. See `plans/compasos-offline-gate-07.md` for the
consultant's scoped offline-only next step.

## Reproduce

```sh
python3 boards/fiio_m6/boot/build_internal_ramdisk.py \
  --base-rootfs output/images/rootfs.tar \
  --stock-ramdisk <stock ramdisk partition image> \
  --compas-rootfs <CompasOS initramfs.cpio.gz> \
  --output boot-output/internal-bootstrap
```

The builder refuses to emit an image larger than 5 242 880 bytes and asserts that
the embedded Android init is byte-identical to the one in the stock partition.
