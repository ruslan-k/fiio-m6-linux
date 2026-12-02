# Remove diagnostic-specific boot argument dependency: probes 31–32

## Scope and result

CompasOS starts on M6 without `m6.boot=ramdiag` and without a command-line rootfs
selector. The bootstrap's embedded manifest still pins and verifies the carrier
archive before extraction. **These are RAM probes, not an installed OS.** The
transport still uses standard rdinit/loglevel/panic safety arguments and a finite
test watchdog. No kernel/ramdisk/dtb/recovery partition was written.

## Small code changes and trust boundary

- Early hardware setup retains the PID-1-child and `/etc/m6-boot-id` guards.
  It accepts either the existing RAM diagnostic tag or the exact
  `M6_BOOTSTRAP_VERIFIED_V1` marker written by the bootstrap after verified unpack.
  Stock/untagged roots without that marker are rejected; arbitrary marker versions
  do not work. Tests execute the actual shell case with private input files,
  not hardware mounts or a substitute implementation.
- Native boot need not carry `m6.comp[rootfs_sha256]=...`: the immutable bootstrap
  manifest supplies the pin. Invalid/duplicate/malformed/mismatching supplied
  selectors are still rejected; an invalid embedded digest is not accepted just
  because a selector is absent. The sha256sum-before-unpack gate is unchanged.
- No new runtime option or dependency. The test producer temporarily removes the
  existing transport constant's RAM-specific tag, builds normally and restores
  that constant. Header and DTB argument equality and actual-image emulation pass.

## Carrier file update, not a partition flash

Only `etc/m6-early-boot.sh` changes inside the runtime archive. Read/pack initially
appeared non-identical because the parser deliberately drops the `.` root entry.
Restoring that original 0755 directory entry produces a **byte-exact round trip**
before editing. All other entries and their metadata compare equal afterwards;
there are no hardlinked regular files or pre-existing verification marker.

New archive: 25,280,022 bytes, SHA-256
`ac0f38b35c8a1c0dcdbae177cd316353de676129ca4bf625a511940d86918d68`.
The previous archive remains at
`/cache/compasos/rootfs.cpio.gz.before-native-gate-31`, SHA-256
`037fe6c2aacd9f85cdde6c8567045cdb8de1b6d91b8fb208ed07dfa002005cca`.
The previous SHA sidecar is retained too.

Upload used stdin to a new file, staged checksum readback, a verified backup
hardlink and atomic rename. The caller timed out during redundant final hex
readback **after activation**; it was not rerun blindly. Actual target files were
inspected, then the existing native BusyBox SHA implementation passed an `abc`
self-check and verified the new archive, backup and sidecar. Both archive hashes
were checked again after reboot. No password/profile was added; the update targets
only these carrier files.
Old carrier bootstraps pin the old hash and need that backup or a new bootstrap.

## Hardware evidence

- **31:** `m6.boot=ramdiag` absent in actual kernel cmdline; explicit selector still
  present. Pinned SSH confirms UUID `ac517e27-05b1-4194-ac41-4a1acccf758b`, actual
  updated early-script hash, live player and zero Inh/Prm/Eff/Bnd capabilities.
- **32:** both diagnostic tag and command-line selector absent in actual cmdline.
  Embedded pin accepted; unpack 19.813801 kernel seconds, carrier released
  19.886668, CompasOS handoff 19.991471. Pinned SSH confirms UUID
  `11b7e2d6-f68f-4b73-9d35-479c7cf2f7e0`, live player and all cap masks zero.
- Full 5,242,880-byte installed `mmcblk0p28` readback still matches pre-install
  backup SHA `df64444ec89a10a743583ac911b288699e402463d2d81148ab48f978154d447d`.
- Returned via fastboot to the original installed Android 1.0.4; startup completed
  in UUID `6933735b-e1d4-41d9-b8e4-3f599e48b616`. Updated carrier and backup persist.

70 tests pass, zero skipped, including absent/incorrect markers, unchanged RAM
entry, optional selector, duplicate/suffix/malformed/wrong selectors and invalid
pin without a selector. Binaries cross-compile static ARM32 with warnings-as-errors.

## Remaining installation gate

The diagnostic-argument dependency is removed, but native installation is not
proved. Healthy-boot watchdog acceptance/cancellation, late-failure recovery,
old-root reclamation and independent recovery still need work. Physical screen,
input, audible playback, Wi-Fi/BT, library and USB Storage acceptance in this
CompasOS runtime remain separate; Storage exit 127 has not been fixed here.

[Machine-readable receipt](compasos-native-argument-gate-31-32.json).
