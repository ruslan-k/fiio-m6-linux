# Stage I0 — storage and ramdisk inventory (read-only)

**2026-12-03.** Device: FiiO M6, Android 1.0.4, `NRD90M`, build
`eng.FiiO.20200519.165027`, boot `e2a255a0-5bd1-4dfc-868a-842fc4403f2b`,
`sys.boot_completed=1`, rooted (Magisk), USB `0000048df47627d4`.
No partition was written in this stage. Receipt:
[`m6-stage-i0-inventory-20261203.json`](m6-stage-i0-inventory-20261203.json).

## Partition identity (live by-name map)

| name | dev | size |
| --- | --- | --- |
| kernel | mmcblk0p27 | 20,971,520 B |
| ramdisk | mmcblk0p28 | 5,242,880 B |
| dtb | mmcblk0p29 | 4,194,304 B |
| bootimg | mmcblk0p32 | 20,971,520 B |
| recovery | mmcblk0p22 | 27,262,976 B |
| misc | mmcblk0p3 | 4,194,304 B |

Read back this session (full-partition, twice where it mattered):

- p27 `7d4076296427c32228d334d99493f497c91d5567ba9d52c7ee345f2d67bbfca7`
- p28 `df64444ec89a10a743583ac911b288699e402463d2d81148ab48f978154d447d`
- p29 `7eb22d046a1333758015a9a8d3c4e3bc693c53d987be18a3dc99fb8985b05850`
- p32 `cd52d81e25f372e6fa4db2c0dfceb59862c1969cab17096da352b34950c973cc`
- p22 `ff2dc01bd297ae160a7a35471c5c32c4aaf7485dd0ec5269a3b4c794bf8eb762`
- p3  `bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8` (all zero)
- p42 SHA-256 `72e811ea09c5b04d9c5a7a971189202db5faf57a49ab229668bff468e6635444`
  (1,073,741,824 B read; image not retained on host)

p27/p29/p32/p22/p3 match `backups/pre-internal-install-44971bd3` and the
27,262,976-byte p22 already accepted by the P0.4 gate. p28 matches the recorded
5,242,880-byte size and hash of that backup.

## p28 (Android boot ramdisk) — live vs official FW1.0.4

Official OTA `m6-ota-1.0.4.zip` (`18aade002af1f2822c27fa3d55a76b980e628a864aceb0ada4c52b8977fece9c`)
ships `ramdisk` = 2,130,405 B, SHA-256 `89a7f5c4…aaaccec1`. The live p28 is
5,242,880 B, SHA-256 `df64444e…154d447d`: **it is not the factory image.**

- The 64-byte legacy header has magic `0x27051956` and a valid header CRC. The
  words after it are NOT size/load/entry: payload is `\x05\x16\x03\x00ramdisk`,
  `w4=w5=0x41000000`, `w6=0x2c027b3a`, and one big-endian CRC (`w2=0x5ec39dea`)
  that equals the official OTA ramdisk CRC even though the payload differs. The
  header is a fixed template copied from a vendor tool; do not derive payload
  length from it.
- Payload: one gzip member at offset 64, inflating to 20,037,120 B of newc CPIO,
  2,840,874 B of zero padding after it.
- CPIO: 58 entries vs 54 in the OTA. Added: `.backup`, `.backup/.magisk`,
  `.backup/fstab.samsungexynos7570`, `.backup/init`, `.backup/verity_key`.
  Removed: `verity_key`. Changed: `default.prop`, `fstab.goldfish`,
  `fstab.ranchu`, `fstab.samsungexynos7570`, `init`.
- `.backup/init` (810,720 B, `912d43b3…`) is **byte-identical to the official
  1.0.4 `init`**, and `.backup/verity_key` equals the OTA `verity_key`. The live
  `init` is 378,264 B, `e5a5d004…`, contains `magiskinit`/`.magisk` machinery.
- `default.prop` is the patch marker: `ro.secure=0`, `ro.adb.secure=0`,
  `ro.debuggable=1`, `security.perf_harden=0` (official: all inverted), plus the
  build fingerprint appended. `fstab.samsungexynos7570`: `/system` `ro` → `rw`.

**Conclusive:** the live p28 is a Magisk-patched ramdisk built on the official
1.0.4 ramdisk, with the stock init preserved in `.backup/init`. The old
`fiio-m6-stock-backup-20260827/ramdisk.bin` (5,254,588 B) is the same patch
family but a different build: it shares header, CPIO size and compressed length
with something that does not inflate as a contiguous gzip stream, and its
variable content differs; it is not a usable "stock" reference.

## Header format correction (2026-12-03, later in the same session)

The first reading of this inventory said all four words after the magic were an
"opaque vendor template" with no computable meaning. Re-measured, two of them
are meaningful and one is checkable against every sample:

- **offset 4** — CRC32 of the 64-byte header with this field zeroed (all four
  images match).
- **offset 24** — **CRC32 of the gzip member** at offset 64, including its
  own trailer and excluding the vendor padding after it. Verified on p28
  (`0x2c027b3a`), p22 (`0x67ba8654`), OTA ramdisk (`0x4e1a80e9`) and OTA
  recovery (`0x4b4439f8`).
- **offset 12** — not the payload length: p28 stores `0x24a696` for a
  `0x4fffc0`-byte payload. It must not be treated as the payload boundary.
- **offset 8** — differs per image (`5ec39dea`, `5df34024`, `5ec39dd1`,
  `5ec39dea`) and matches no variant we computed (CRC32/Adler32 of header,
  payload, member; lengths). Two images share the value `0x5ec39dea`
  (p28 and OTA recovery), so it is a build-family constant, not a checksum of
  this image. Kept verbatim from the template.

What this changes: `read_uimage` now locates the payload by the gzip member,
validates the header CRC and the member CRC, and `make_uimage` recomputes
offsets 4 and 24 while copying every other stock word. Rebuilding p22, the OTA
ramdisk and the OTA recovery from their own payloads now reproduces all three
byte for byte. p28 cannot be reproduced byte-exactly because its vendor
trailer past the member is real data, not zeros; the loader's copy loop reads a
fixed length, so the rebuilt p28 keeps the member intact and zero-fills the
trailer — a difference that has never been exercised on hardware.


## p22 (recovery) — heritage

- Live p22 header is a different template (`w2=0x5df34024`, `w3=0x482a7e`,
  `w4=w5=0x40800000`, `w6=0x67ba8654`) — not the official OTA recovery
  (3,959,327 B, `8e34b515…`, `w2=0x5ec39dea`).
- Its gzip member inflates to 7,827,912 B of CPIO followed by 22.5 MB of zeros;
  the 27,262,976-byte partition therefore has ~4.7 MB of non-zero bytes the
  in-place CPIO never reaches.
- CPIO has 399 names: the full Magisk flavour — `sbin/busybox` plus ~300 busybox
  applets, `sbin/magisk`, `sbin/su`, `.backup/*` — versus 149 entries in the
  official recovery. `.backup/init` equals the official recovery `init`.
- Content: live `init` 382,384 B differs from the official recovery `init`
  (810,720 B); `sbin/recovery`, `sbin/adbd`, `default.prop`, `sepolicy`,
  `init.rc` also differ.

**Conclusion:** p22 is **not factory recovery**. It is a third-party root
recovery, consistent with the probe-39 description of a 1.0.3 root recovery
(its `.backup` init is not the 1.0.4 one, so it was built from an earlier
release). The factory recovery is available offline in the OTA and is the only
correct "stock recovery" reference.

## Kernel / bootloader

- `/proc/version`: `3.18.14-user-g70eb6b8-dirty … #102 SMP PREEMPT Tue May 19 16:38:25 CST 2020`
  — kernel is dirty-built relative to whatever source tag exists; no symbol
  table is published.
- No `/proc/config.gz`; with `kptr_restrict=2` even root sees zeros in
  `/proc/kallsyms`. `kexec` symbols that do appear are weak/compat stubs.
  **No kexec capability demonstrated**; nothing was invoked.
- `/sys/kernel/config/usb_gadget` exists (configfs), matching earlier
  gadget experiments.

## OTA installer (offline reading only)

`META-INF/com/google/android/updater-script` writes: `system.patch.dat` into
p42 via `block_image_update`, then extracts `recovery→p22`, `dtb→p29`,
`kernel→p27`, `ldfw→p30`, `bootloader→mmcblk0boot0`, `ramdisk→p28`.
`update-binary` (statically linked ARM) references `/cache/recovery/...` and
`/cache/saved.file` but no `last_command` reference — recovery command
consumption cannot be inferred from strings. Strings also cannot prove whether
the **bootloader** clears the BCB; the boot0 disassembly already showed it does
not.

## Gate I0 status

- [x] Live partition map, sizes, full readback and hashes recorded.
- [x] p28 provenance settled: Magisk-patched on official 1.0.4, stock init kept
      in `.backup/init`.
- [x] p22 provenance settled: not factory; third-party root recovery.
- [x] Official ramdisk/recovery/updater-script captured offline with hashes.
- [ ] No explicit dumb `last_command` string (README says `/tmp/recovery.log`);
      a definitive answer needs one physical recovery boot or a `last_command`
      search in the binary's rodata by disassembly — deferred to I1.
- [ ] Kernel config for `KEXEC` unprovable on device (no config, symbols
      masked); treated as unsupported.

**Implication for I2/I3:** the p28 canary must be built by replacing only the
`init` entry in the *official* 1.0.4 CPIO (or in the live Magisk CPIO, keeping
`.backup/init`), and the image must be emitted in the legacy header + single
gzip format this loader accepts. A hand-edited size/CRC field, as tried before,
cannot work: the header carries a fixed template, and the parser must derive the
payload boundary from the gzip member, not from header words.

## Standard-uImage semantics restored (final reading)

A consultation pushed back on the earlier claim that offset 12 is not the
payload length. It is: the header is **ordinary legacy U-Boot uImage** —
`ih_hcrc` at 4, `ih_time` at 8, `ih_size` at 12, `ih_load`/`ih_ep` at 16/20,
`ih_dcrc` at 24 — and U-Boot 2012.07 checks `ih_size` against the payload and
uses it as the ramdisk length. Checked against the gzip member:

| image | `ih_size` (offset 12) | gzip member bytes | equal |
| --- | --- | --- | --- |
| p28 | 0x24a696 = 2,401,942 | 2,401,942 | yes |
| p22 | 0x482a7e = 4,729,470 | 4,729,470 | yes |
| OTA ramdisk | 0x2081a5 = 2,130,341 | 2,130,341 | yes |
| OTA recovery | 0x3c69df = 3,959,263 | 3,959,263 | yes |

So the earlier "0x4fffc0 payload" figure was the whole partition payload
(member + vendor trailer), not the image data. `ih_size` equals the member
everywhere, which is exactly what the CRC at offset 24 covers.

What remains genuinely unexplained: the 883,893 non-zero bytes between the end
of p28's member and the end of the partition, and offset 8, which differs per
image (`0x5ec39dea`, `0x5df34024`, `0x5ec39dd1`, `0x5ec39dea`) and is not a
CRC32 or Adler32 of any part we tried — timestamp or vendor tag, not a
checkable value. The live `ramdisk.bin` from 2026-08-27 (5,254,588 B) is the
same image plus that junk, which fits "leftovers from a larger earlier image"
better than "vendor data the loader needs".

Builder state: `make_uimage` writes `ih_size` = member length, `ih_dcrc` =
CRC32 of the member, `ih_time` copied from the template, and pads to the
template length; `read_uimage` locates the payload by those two fields. The
first canary must use the **exact live p28 payload including its trailer**, and
any partition-bound image must be exactly 5,242,880 B.
