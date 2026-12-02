# Bootstrap offline gate 08: a PID-1 RAM-root probe

Historical gate 08 refers to source commit `fe92e4b` and the unbounded probe.
It is superseded by [bounded probe 09](compasos-bootstrap-bounded-09.md): a
watchdog was added and one M6 RAM run confirmed the diagnostic root handoff.
That does not validate the production bootstrap or Android fallback.

## Result and boundary

The diagnostic root handoff passed **on the host**, not on the M6. All **47 M6
board tests passed, zero skipped**. Eight tests cover the new probe/archive.
Stock Android on the device was not rebooted during this phase, and no internal
filesystem or partition was written by this diagnostic work.

The standalone diagnostic C init:

- refuses a non-PID-1 invocation before opening files or mounting anything;
- writes sequential markers to `/dev/kmsg` if available, otherwise stdout;
- rejects any cmdline containing the rootfs digest token before unpacking;
- opens no internal block device, loop device, Wi-Fi state or credentials;
- unpacks the complete original stock archive into a fresh tmpfs, verifies
  `init` and `init.rc`, and copies the diagnostic executable into that tmpfs;
- performs `MS_MOVE`, `chroot` and `exec` of **itself**, never stock Android init;
- confirms PID 1 and tmpfs in the new root, then waits;
- on checked failures prints the failing stage/errno and waits rather than
  exiting PID 1. Exec failure after the root move is explicitly tested.

This does not repair or validate the existing production shell bootstrap. It
also does not prove BusyBox `switch_root`, Android fallback, CompasOS startup,
or any M6 kernel/ARM runtime behavior. The diagnostic intentionally retains the
old RAM-root contents; memory reclamation is deferred until production handoff.

## Actual execution

Host-native C was compiled with `-Wall -Wextra -Werror` and run as real PID 1 in
isolated bubblewrap user/PID/mount namespaces. The host's `/usr` was read-only;
fixtures and root extraction were in temporary storage. No privileged host
service, stock M6 `/init`, or Android process was run.

The successful path produced the ordered markers START, PID1_OK, DIGEST_ABSENT,
STOCK_UNPACK_OK, SWITCH_ROOT_BEGIN and DIAG_ROOT_OK (`pid=1 root=tmpfs`). Checked
failure cases: digest present, corrupt gzip/cpio, missing init.rc, mount target
not a directory, and missing ELF loader after the root move. PID 1 stayed alive
in each checked error case. The exact test process group was killed afterward;
temporary namespaces/files were removed. The harness needs CAP_SYS_ADMIN and
CAP_SYS_CHROOT **inside its new user namespace**, not host root privileges.

The ARM build is ELF32 little-endian, ARM EABI5, statically linked. Its bootstrap
uImage is **3,508,796 bytes**, below p28's **5,242,880-byte** limit. The ordinary
non-diagnostic bootstrap remains byte-identical to the previous artifact. The
embedded original stock archive remains byte-identical, with 57 entries.

The actual Android-v0 + AArch64 adapter image was built with the raw diagnostic
gzip-cpio as initrd; header/DTB bootargs match and both lack the digest token.
Its kernel/initrd relocation passed the existing emulator. Exact sizes/hashes:
[offline proof](compasos-bootstrap-offline-gate-08.json).

## Reproduction (from `player/`)

With the existing M6 cross compiler and the already pinned stock/base inputs:

```sh
"$M6_CC" -static -Os -Wall -Wextra -Werror \
  boards/fiio_m6/boot/m6-bootstrap-diag.c -o "$DIAGNOSTIC_INIT"
python3 boards/fiio_m6/boot/build_internal_ramdisk.py \
  --base-rootfs "$BASE_ROOTFS" --stock-ramdisk "$STOCK_RAMDISK" \
  --compas-rootfs "$COMPAS_ROOTFS" --diagnostic-init "$DIAGNOSTIC_INIT" \
  --output "$NEW_OUTPUT_DIRECTORY"
python3 -m unittest discover -s tests -p 'test_*m6*.py'
```

The builder still emits the unchanged CompasOS archive as an artifact, but this
probe does not read a carrier or attempt to launch it. The diagnostic executable
is checked for ARM32/static ELF headers; the vendor init/archive retain their
existing CRC and byte-identity checks.

## Hardware gate still closed

No device boot or flash is claimed. This diagnostic has no USB/SSH service or
automatic reboot; success deliberately parks PID 1. A RAM test can therefore
require physical restart, and `/dev/kmsg` does not guarantee pstore survival.
Do not mistake fit/emulation/host-namespace success for flash readiness. Stable
CompasOS firmware with accepted Wi-Fi, Bluetooth and audio remains unfinished.
