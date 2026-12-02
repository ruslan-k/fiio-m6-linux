# CompasOS settings persist on the M6 microSD

This increment follows the owner's microSD insertion. It does not revisit the
accepted Wi-Fi baseline or flash any internal partition.

## Measured result

- SD enumerated as mmcblk1, partition mmcblk1p1 (179:33), filesystem FAT32.
- Initial inspection was read-only. FAT clean-shutdown/no-hard-error bits were
  set; this is not a complete filesystem check.
- Created only the dedicated `.compasos-m6` state directory, initialized from
  the current RAM settings. Existing top-level regular files were not replaced.
- The outer root mounts the card rw,nosuid,nodev,noexec with owner-only masks,
  then binds only `.compasos-m6` to the sandbox's `/usr/data`.
- A random probe in the settings directory survived a real RAM reboot from
  `4af06a97-5960-4d54-beb2-7230cf290e3d` to
  `44971bd3-17e4-4aed-9ff4-d40f7e3da87f`. The probe was then removed and synced.
- SHA-256 checks of all eight pre-existing top-level regular files matched
  before and after. This is not a hash of the whole card or all subdirectories.
- New image automatically mounted state and started CompasOS; all 14 fonts,
  480x800 DECON rendering, touch input and buttons initialized in its log.
- Same-boot sandbox self-test passed. Player CapEff and CapBnd remain zero;
  neither the SD raw node nor its private host alias is visible inside `/dev`.
- Internal `/system` remains ro,nosuid,nodev,noexec,norecovery. No internal
  userdata mount, flash, format or fsck repair was performed.

## Small implementation

`m6-compas.sh` prepares state once, redirects startup diagnostics to
`/run/compasos.log`, and execs the existing sandbox launcher. The builder packages
this script and points Compas-only inittab autostart at it. No GUI, storage
formatter or capability whitelist was expanded.

The script requires the SD slot's sysfs type `SD` and partition ID 179:33, then
creates its own fresh block-node alias under `/dev`. It never reuses an
unvalidated device node. On this vendor driver `removable` is zero even for the
inserted SD, so it is not used as an eMMC/SD discriminator. `/run` is nodev and
must not contain the alias. The minimal rootfs lacks `stat`; no new dependency
was added to compensate.

First initialization uses an exclusive temporary directory, copies settings,
writes an ownership marker and renames into place. An existing unmarked state
directory is rejected rather than overwritten. Missing card or mount failure
falls back to RAM; malformed state fails closed. Mount/state checks run before
the privileged launcher drops all player capabilities.

## Image and checks

- Image bytes: 38,041,600.
- SHA-256: `181c195a22706f9e248e0da8b5bc011f47d78155fff121ade6ff96de7d1d9f95`.
- 36 board-specific tests passed, zero skips.
- The complete new image passed the relocation emulator, then actually booted.
- Packaged init/script contents were asserted; the runtime probe was asserted
  absent from the generated cpio. Settings are not baked into the firmware.

Receipts: [hardware/storage](compasos-sd-persistence-20261202.json),
[real-image emulator](compasos-sd-emulator-20261202.json).
Local image: `/home/ruslan/m6-build/boot-output/compasos-sd-state/ram-adapter/boot-linux-ram-adapter.img`.

## Limits and operating rules

- Current policy supports FAT32 on the first partition of this M6 SD slot only.
  It prepares state once at GUI startup, not hotplug or duplicate wrapper calls.
- State is plaintext on the card. Do not place credentials or private keys in
  ordinary application settings; future network provisioning needs its own
  credential policy.
- Do not pull the card while CompasOS is using it. Stop the exact player,
  sync, unmount the state bind and card, then shut down/reboot.
- Whole-card media browsing, GUI save/reload of a changed preference, physical
  display/touch, analog playback and BT/coexistence are not accepted by this
  storage-probe test. The media tree was not exposed to the sandbox.
- The persistent binding outlives this RAM boot; the operating system is still
  RAM-loaded, not permanently installed.
