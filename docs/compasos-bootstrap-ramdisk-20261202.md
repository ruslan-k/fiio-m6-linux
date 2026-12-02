# M6 bootstrap ramdisk: what fits, what does not, and the recovery gate

Date: 2026-12-02. Device: FiiO M6, stock Android 1.0.4, kernel 3.18.14 (Exynos 7570),
USB serial `048df47627d4`. Nothing in this document was flashed.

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
2. runs `sha256sum -c` against the pinned rootfs digest, which is also passed on
   the kernel command line as `m6.comp[rootfs_sha256]=<64 hex>`;
3. streams the rootfs into a tmpfs and calls `switch_root` into `/sbin/init`;
4. on any failure — no digest on the command line, no carrier, digest mismatch,
   unpack error, missing `/sbin/init`, or `$$ != 1` — executes `/stock-init`,
   i.e. ordinary Android.

The fallback is what makes a bad flash survivable: the checksummed ramdisk is
carrying the vendor init with it.

## Carrier placement: verified on hardware

The rootfs was written to `mmcblk0p43` (cache) from a live RAM session and read
back read-only:

- write: `24 667 024` bytes streamed to `compasos/rootfs.cpio.gz`;
- read-back digest `037fe6c2aacd9f85cdde6c8567045cdb8de1b6d91b8fb208ed07dfa002005cca`,
  identical before and after the remount;
- `gzip -t` clean;
- no pre-existing file on p43 was modified.

Two mount rules the kernel enforces here, both discovered the hard way:

- `-o noload` means read-only; `-o rw,noload` returns `EINVAL`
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

`fastboot stage` followed by `fastboot boot` always ends in fastboot; plain
`fastboot boot` is the only transport that ever reached userspace.

## Why this is not flashing-ready

`fastboot boot` loads a ramdisk into RAM. A ramdisk **written to p28** is only
reached through the bootloader's normal boot path, and this device has no
volume-key entry into fastboot — recovery requires a working Android session
(`adb reboot fastboot`) or a live RAM session (`reboot -f`). So a ramdisk that
fails to start CompasOS *and* fails its Android fallback would leave no remote
path back.

Evidence needed before p28 is written:

1. the same uImage proven to reach `sys.boot_completed=1` on Android 1.0.4 via
   `fastboot boot` (the checksum path, not the adapter);
2. a proven way into fastboot without Android, or
3. acceptance that recovery means physical intervention.

None of the three is satisfied as of this document.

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
