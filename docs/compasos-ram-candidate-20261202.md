# First bootable CompasOS candidate for FiiO M6

The owner accepted Wi-Fi as working and directed preparation of CompasOS.
Networking investigation is no longer the blocker for this stage. This is a
**RAM-only candidate**, not an installable firmware release or OTA ZIP.

## Built and actually booted

- Image: `boot-linux-ram-adapter.img`, **38,041,600 bytes**.
- SHA-256: `eda927949ad9344278f762173ce8f30a041752db26064c37e6e0341038153df2`.
- Ramdisk: 24,662,699 compressed bytes, 55,515,648 unpacked cpio bytes.
- Player SHA-256: `86b1e02cb48d92569a0d5f9d49e210bd7d0c2d73f1d5f5ecb04805935fd40bd4`.
- Stock kernel reused unchanged; stock OTA signatures and backup payload identity
  passed the existing builder checks.
- Serial-scoped `fastboot stage` and `fastboot boot` both succeeded.
- Fresh boot ID: `4af06a97-5960-4d54-beb2-7230cf290e3d`.
- Compas sandbox PID 1536 and player PID 1540 started automatically from inittab.
- New ADB-derived SSH host key was pinned and `/run/m6-boot-accepted` read back.
- `/system` remained `ro,nosuid,nodev,noexec,norecovery`; no userdata mount or
  partition flashing was performed.

The player is intentionally left running for physical inspection. SSH/process
proof does not establish that the panel looks correct or that a finger tap works.
Receipt: `compasos-first-boot-20261202.json`.

## Packaging

`build_initramfs.py --compas-runtime-dir DIR` optionally accepts exactly:

- `compas_player_target_fiio_m6`: ARM32 player ELF;
- `compas-m6-launch`: the existing static capability-dropping sandbox launcher;
- `usr/resource/**`: the staged fonts and image assets.

Unexpected files and symlinks are rejected. Both executable inputs are checked
for ARM32 ELF headers. Credentials and mutable user state are removed from the
pinned rootfs before it is copied into `/data/local/br`. The tar root member `.`
is skipped when prefixing the nested tree. No user PSK/private SSH or ADB key is
included. Operator public keys remain the existing access mechanism.

The outer init starts `/usr/sbin/m6-compas-launch` once. The player runs inside the
existing mount/PID sandbox, not as a privileged process next to BusyBox init.
CapEff and CapBnd were both zero on the fresh-boot player. A separate sandbox
self-test on that same image reported:

```
M6_SANDBOX_SELF_TEST_OK pid=1 ppid=0 caps=0 no_new_privs=1 sys=ro proc=ro raw_devices=absent brightness=file-rw
```

Before the complete image was booted, the exact packaged player/runtime was also
staged into the earlier accepted RAM boot and started through this sandbox:
14 external bitmap fonts loaded, `M6_DISPLAY_READY 480x800 RGB565->RGBA ION=2`,
touch event1 and hardware buttons opened, main event loop entered and
`M6_PRESENT frames=100` observed. After the new image boot, open descriptors
confirmed ION, fb0, touch/button inputs, fonts and ALSA control in the sandbox.

## Relocation bug found and fixed before hardware boot

The previous adapter copied the ramdisk forward from 0x41000000 to 0x42000000.
The old diagnostic ramdisk was below the 16 MiB separation; the new GUI ramdisk
exceeds it. Forward relocation overwrites unread source bytes.

A 17 MiB non-periodic regression fixture first failed against the old adapter.
The RAM adapter now copies the padded ramdisk backwards from its end, like its
existing overlapping kernel copy. No kernel rebuilding or ready-image byte
patching was used.

- All **36 M6-specific tests passed**, zero skips, in a clean build venv.
- The actual complete image was additionally run through the Unicorn handoff
  harness: 4,754,048 writes stayed inside permitted destination ranges, kernel
  and ramdisk full hashes matched, PC=0x40080000 and x0/FDT=0x48000000.
- Hardware boot of that exact image then succeeded, as recorded above.

Emulator receipt: `compasos-real-image-emulator-20261202.json`.

## Reproduction inputs

Use the existing pinned stock OTA, device OTA certificates, byte-identical backup
payloads, frozen rootfs, stock USB/WLAN runtime staging and operator public keys.
Keep proprietary blobs, toolchains, generated images and private credentials out
of the public repository.

```
uv venv .venv-m6
uv pip install --python .venv-m6/bin/python -r player/boards/fiio_m6/boot/requirements-m6-build.txt
PATH="$BUILDROOT/output/host/bin:$PATH" make -C player BOARD=fiio_m6 target
"$BUILDROOT/output/host/bin/arm-buildroot-linux-musleabihf-gcc" -O2 -static -Wall -Wextra -Werror player/scripts/device/m6_chroot.c -o "$RUNTIME/compas-m6-launch"
# Stage the resulting player ELF and licensed resource tree in $RUNTIME.
# Invoke build_initramfs.py with the usual verified inputs plus:
#   --compas-runtime-dir "$RUNTIME"
# Rebuild the adapter with build_ram_adapter.py; never splice its bytes manually.
```

The local artifact is under
`/home/ruslan/m6-build/boot-output/compasos-prep/ram-adapter/`.

## Explicitly unfinished

- Physical panel/touch confirmation on the newly booted image.
- Music media mounting, persistent settings, and Wi-Fi management/provisioning
  integrated into CompasOS. The accepted native Wi-Fi baseline was on the prior
  boot; it is not claimed to have been packaged as a complete Settings flow.
- Analog playback, BT pairing/A2DP and coexistence on this candidate.
- Vendor USB storage helper is absent (`Storage start exit=127` in the hosted
  smoke); inline-remote sysfs node is absent. No broad host USB changes were made.
- Audio mlock reports an allocation/locking warning while the UI continues;
  audio reliability is untested. Do not grant capabilities merely to hide it.
- Autostart stdout/stderr currently go to the console, not a persistent app log.
- Permanent installation and stock rollback from an installed image remain
  separate approval/engineering gates. No flash command has been executed.
