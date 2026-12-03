# p28 canary image built (offline, not flashed, not booted)

**2026-12-03.** Implements the design in
[`m6-p28-selector-design-20261203.md`](m6-p28-selector-design-20261203.md).
Artefacts in `~/m6-build/boot-output/p28-canary-selector/`.

| file | bytes | SHA-256 |
| --- | --- | --- |
| `ramdisk-canary.uimg` | 5,242,880 | `407f7efacfdf6a6960997a84a0538d8e5f52511f486f40e23adb2c9b0c418a97` |
| `init-selector` (source: `m6-p28-selector.c`) | 39,944 | `6e1d3414c7ff6917bb80684340f585082fadb4b90f7d51ec350c1085daefaf56` |

## What changed relative to the live p28

Only two CPIO entries: the live Magisk `init` is preserved byte for byte as
`init.magisk` (SHA-256 `e5a5d004…`, identical to the live `init`), and `init`
is the selector. Every other entry — `.backup/init`, `.backup/.verity_key`,
fstab, props, sepolicy — is unchanged; the build asserts this.

Image format: standard legacy uImage header from the live p28, `ih_size` =
gzip member length (2,415,906 B), `ih_dcrc` = CRC32 of that member. The live
p28 vendor trailer was preserved from offset `64 + 2,415,906` and the image is
exactly 5,242,880 B, i.e. the whole p28 partition.

## Selector behaviour (static ARM32, no dynamic interpreter)

- Not PID 1 → exit 1, nothing touched.
- No `m6_linux=1` in the inherited environment (must appear exactly once):
  `rename("/init.magisk", "/init")` then `execve("/init", argv, envp)`. No
  mounts, no forks, no writes. This is the normal Android path.
- With the opt-in: mount p43 ext4 `nosuid,nodev`, require
  `/compasos/root/sbin/init` executable, bind devtmpfs into the new root,
  `MS_MOVE` + chroot + `execve`. Any failure unmounts and falls back to the
  Magisk init with the opt-in stripped, so a failed attempt cannot loop.
- After any failure the process pauses rather than exiting PID 1.

## Verification done

- Compiles with `-static -Wall -Wextra -Werror` on
  `arm-buildroot-linux-musleabihf-gcc`; ELF32 ARM `e_machine=40`, `e_type=2`,
  no `PT_INTERP`.
- Round-trip: re-parsing the built image yields the selector at `init`, the
  original Magisk binary at `init.magisk`, and no other entry differences.
- Image is exactly the partition size and both header CRCs validate.

## Not done

- No device run of any kind: no `fastboot`, no partition write, no boot.
- No emulated PID1 run yet (`unicorn` harness for the rename/exec path).
- U-Boot acceptance of a rebuilt p28 is still unproven; the vendor trailer is
  preserved but its purpose is unknown.
