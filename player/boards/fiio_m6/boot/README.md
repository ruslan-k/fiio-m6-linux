# FiiO M6: stage-A standalone Linux RAM-boot candidate

> **Installation status:** see [active plan](../../../../LINUX-INSTALLATION-PLAN.md). No installed variant is approved. The historical shell/bootstrap and RAM adapter are diagnostic tools, not a native p28 install recipe.

## Optional CompasOS RAM candidate

The default build below remains diagnostic Stage A. Add
`--compas-runtime-dir DIR` to include the ARM32 player, the existing static
sandbox launcher and `usr/resource/**` assets, with one-shot GUI autostart.
The staging directory must contain `compas_player_target_fiio_m6`,
`compas-m6-launch`, and the resource tree; unexpected files/symlinks are rejected.
On the M6's first FAT32 SD partition, startup persists `/usr/data` in the
isolated `.compasos-m6` directory. No supported card or a failed mount falls
back to RAM; conflicting existing state is rejected rather than overwritten.
Do not pull the card while running. Media-library and network management
integration are separate gates. The default-stage notes below are
historical; see the public CompasOS candidate report for current hardware proof.

Use a clean venv with `requirements-m6-build.txt`, not a local fdt shim. GUI
ramdisks exceed the 16 MiB source/destination separation: use the current
backwards-copy adapter, run the overlapping-ramdisk test and emulate the actual
image before hardware boot. Never patch a finished image's header or DTB bytes.

This is a real offline-built initramfs and Android-v0 transport container, **not
an accepted boot recipe or a flashable release**. The actual M6 has not booted
this candidate yet. It must first pass a non-writing boot and return-to-stock
check. No partition-write command is part of this directory.

## What changes and what does not

- Reuse the frozen ARMv7/musl Buildroot rootfs and its existing toolchain. Neither
  the rootfs baseline nor the kernel is rebuilt.
- Use the original 1.0.4 kernel and DTB, byte-identical to the corresponding
  prefixes of the verified running-device backups.
- `/init` runs BusyBox init. There is no Android init, zygote, SurfaceFlinger,
  package manager, fstab mounting, updater, or automatic player launch.
- Use the stock recovery's static ARM32 `adbd` for the first USB transport.
- Start key-only Dropbear on **127.0.0.1:2222**, reachable through an ADB forward.
  It is not a LAN SSH service and does not prove that Linux Wi-Fi works.
- Generate temporary SSH host keys in RAM; never embed old private host keys.
  Only the user's public login key is an input.
- Startup deadlines remain 120 seconds. In a carrier boot the existing launcher's
  privileged parent accepts a protected RAM state file after ten consecutive
  samples of the expected executable and all capability masks zero; both guards
  then exit without rebooting. The legacy `/run/m6-boot-accepted` route remains
  available to the shell guard. [Probes 33–34](../../../../docs/compasos-auto-accept-33-34.md)
  verify automatic acceptance beyond both deadlines and retained fastboot recovery
  on failure. This proves startup liveness, not frame/functional or late-crash
  health. A kernel/bootloader hard hang still requires physical power control;
  `panic=10` is not a tested recovery guarantee.

The player and music are deliberately absent from stage A. First establish
control of a standalone Linux boot; only then add display/input/audio/storage
and CompasOS startup. Do not describe a successful hosted rootfs test as a boot.

## Trusted inputs and limits of trust

The official download chain is:

- `https://www.fiio.com/m6_faq`
- `https://forum.fiio.com/note/showNoteContent.do?id=202105171712474610816&tid=74`
- `http://m6pack.fiio.net/1.0.3/m6-ota-1.0.4.zip`

The `1.0.3` directory is the actual official link for the `1.0.4` ZIP; do not
normalize or change it. The stock ZIP SHA-256 is pinned in the builder. The JAR
signature, whole manifest digest, and each selected component's digest are
verified. The signer certificate must match the device's OTA certificate store.

**The certificate is a public Android test-key, not unique manufacturer
identity.** Signature verification proves self-consistency, not exclusive FiiO
origin. Official-link provenance and byte equality with the live-backup
kernel/DTB are separately required. Fedora's system OpenSSL rejects historical
SHA-1 signatures. The builder verifies this exact legacy signature with the
installed `cryptography`, `pyasn1`, and `pyasn1_modules` packages instead;
system crypto policy is not changed.

Never use the older `fiio-m6-stock-backup-20260827` files as interchangeable
inputs: several have unexpected non-partition-aligned lengths. Use the later
verified manifest and backups under `m6/backups`.

## Build

Run from any directory; all output stays outside the application source tree:

```sh
python3 /home/ruslan/m6-build/compas-player/boards/fiio_m6/boot/build_initramfs.py \
  --ota /home/ruslan/m6-build/boot-inputs/stock/m6-ota-1.0.4.zip \
  --trusted-certs /home/ruslan/m6-build/boot-inputs/stock/device-otacerts.zip \
  --rootfs /home/ruslan/m6-build/m6-rootfs-20261130.tar \
  --backup-dir /mnt/external/Hermes/m6/backups \
  --public-key /home/ruslan/.ssh/m6_buildroot.pub \
  --adb-public-key /home/ruslan/.android/adbkey.pub \
  --usb-firmware-dir /home/ruslan/m6-build/boot-inputs/usb-firmware \
  --output /home/ruslan/m6-build/boot-output
python3 /home/ruslan/m6-build/compas-player/boards/fiio_m6/boot/build_ram_adapter.py \
  --input-dir /home/ruslan/m6-build/boot-output \
  --stock-cmdline-file /home/ruslan/m6-build/boot-output/stock-cmdline.txt \
  --output-dir /home/ruslan/m6-build/boot-output/ram-adapter
```

Verified on hardware 2026-12-01: `fastboot stage` + `fastboot boot` of
`ram-adapter/boot-linux-ram-adapter.img` reaches BusyBox init in RAM, `adbd`
plus key-only Dropbear come up over USB, `root` SSH and rsync into `/run`
succeed, and after the 120 s guard plus `fastboot reboot` stock Android 1.0.4
returns. `kernel`, `ramdisk` and `dtb` partitions hash-match their backups.
`--usb-firmware-dir` carries only the production `mx140*` clock firmware:
without it the kernel logs `ref_clk request timeout` and the USB gadget never
enumerates.

The builder creates:

- `initramfs.cpio.gz`: normalized newc entries, owner 0:0, zero mtimes, no
  preserved setuid bits, deterministic gzip.
- `ramdisk-linux.uimg`: exact stock legacy uImage metadata with updated size and
  CRCs. A size fit does **not** authorize writing it to the ramdisk partition.
- `boot-linux-android-v0.img`: candidate `fastboot boot` transport container.
  Its ramdisk field is the raw gzip cpio, **not** the legacy uImage.
- `manifest.json`: input and output SHA-256, sizes, rootfs identity, partition
  fit, and explicit runtime-unverified status.
- `stock/`: the signed original components, preserved separately.

The candidate uses stock boot-chain addresses: kernel `0x40080000`, compressed
ramdisk `0x42000000`, DTB second stage `0x48000000`, tags `0x40000100`, and
2048-byte Android pages. Offline validation is not proof that the vendor's
fastboot handler consumes the DTB/command line as assumed.

## USB detail: derive from the board file, not a generic Android template

The stock `init.samsungexynos7570.usb.rc` and the running device agree on:

- configfs gadget `g1`, configuration `c.1`, function `adb.0`;
- legacy `/dev/android_adb`, whose major/minor must be read from sysfs;
- UDC `13600000.dwc3`;
- vendor/product IDs `04e8:6860`.

The generic `init.usb.configfs.rc` mentions `ffs.adb` and `b.1`, but those are not
the active M6 layout. Stage A does not switch to FunctionFS, RNDIS, MTP, or USB
mass storage. Its early script refuses execution unless it is a PID-1 child in
this rootfs and either the kernel command line includes `m6.boot=ramdiag` or the
verified carrier bootstrap supplied `/etc/m6-bootstrap-verified` with
`M6_BOOTSTRAP_VERIFIED_V1`. A native boot can use the embedded rootfs pin without
a command-line selector; a supplied selector must still match exactly.

## Verification already performed

- Newc, legacy uImage CRCs, stock header preservation, Android-v0 offsets,
  deterministic packing, archive path rejection, signature tamper rejection,
  and early-boot safety-policy unit tests.
- Independently extracted the actual image rootfs on the physical M6 and
  checked BusyBox/libc/Dropbear hashes after deployment.
- Authenticated to that image's Dropbear with the authorized public key and
  an independently read/pinned temporary host key. The exact result was
  `M6_IMAGE_ROOTFS_SSH_OK`, uid 0, with the expected image identity.
- Stopped only the exact test listener, removed its ADB forward, and checked
  that Android's zygote and SurfaceFlinger remained running. No boot script,
  display takeover, Wi-Fi toggle, USB gadget mutation, or reboot was used.

This last check is **hosted rootfs compatibility**, not standalone boot, PID-1
validation, USB gadget validation, or acceptance of the reboot timer. Evidence
is saved as `boot-output/hosted-rootfs-smoke.json`. Re-run it explicitly with:

```sh
python3 boards/fiio_m6/boot/check_hosted_rootfs.py
```

The harness requires normal rooted Android, stages files only under its exact
`/data/local/tmp/m6-linux-rootfs-smoke` path, never runs the early-boot scripts,
pins the temporary SSH host key via ADB, and verifies listener/forward/file
cleanup. Run board and boot tests with the host Python, not the Buildroot host
Python that would shadow it if the entire cross-toolchain PATH were prepended:

```sh
M6_CC=/home/ruslan/m6-build/output/host/bin/arm-buildroot-linux-musleabihf-gcc \
  python3 -m unittest discover -s tests -p 'test_*m6*.py' -v
```

A second independent CLI build was byte-equal for both ramdisk formats, the
Android transport image and manifest. GNU cpio independently listed the image;
all early shell scripts passed syntax checks. See
`boot-output/offline-verification.json` for exact sizes and checks.

## Next hardware gate

1. Verify actual stock Android (boot-complete plus a recorded boot UUID), then
   issue one serial-scoped `adb reboot fastboot` and require actual fastboot
   enumeration. This route is verified from Android, not the RAM image's adbd.
   `adb reboot bootloader`, its recovery menu equivalent and button-based
   fastboot entry are known-broken routes on this unit; do not repeat them.
2. Read only `fastboot devices` and bounded `getvar product`, `serialno`, and
   `downloadsize`. Confirm the actual download limit exceeds the image size.
3. Confirm physical help and the stock backups again. FiiO's documented forced
   restart is Power + Play for about 10 seconds, not Power alone:
   https://www.fiio.com/newsinfo/139036.html . It is not a fastboot command.
4. Only then attempt one non-writing boot. Never substitute a raw partition
   write for an unavailable fastboot transport.
5. Require actual image identity, PID 1, ADB, key-authenticated SSH, unmounted
   internal storage, and an ordinary return to stock Android before any
   permanent-install work.

The bootloader strings distinguish previous-key-only fastboot, next-key-only
recovery, and both-key engineering mode. The physical mapping must be confirmed
rather than guessing which labelled button corresponds to each internal name.
