# Related Exynos Linux ports — source review (2026-12-03)

Purpose: find precedents for autonomous boot on FiiO M6 without replacing its
kernel, DTB or bootloader. These are architectural/source references, never
donor images. Same SoC name is not evidence of compatible board, CPU topology,
boot addresses, signatures, partition layout or firmware. Confirm actual M6
silicon/board identity using its own DTB, chip IDs and live CPU information;
the public FiiO kernel is labeled Exynos7270 but do not assume every Exynos7270
device has the M6's CPU configuration.

## 1. Highest-priority reference: Casio WSD-F21HR (medaka)

- [AsteroidOS hardware table](https://wiki.asteroidos.org/index.php/Technical_Details_of_AsteroidOS_Watches):
  Exynos7270, Android Pie, downstream 4.4; supported.
- [Device status and physical fastboot notes](https://wiki.asteroidos.org/index.php/Medaka):
  working display, touch, Bluetooth, partial USB/WLAN; GPS and some peripherals
  incomplete. Disassembly is required for USB on the watch. These physical
  key mappings and USB access details are not M6 instructions.
- Source inspected at [meta-smartwatch a24a6ad](https://github.com/AsteroidOS/meta-smartwatch/tree/a24a6ad2e0636afcb2417bb98ed67e269ff4a9af/meta-medaka):
  `conf/machine/medaka.conf` selects ARMv7 hard-float userspace even though
  the kernel is AArch64; `recipes-kernel/linux/linux-medaka_p.bb` explicitly
  describes this split. It builds a patched downstream 4.4.133 kernel from
  [android-exynos-medaka-4.4-pie-wear-dr](https://android.googlesource.com/kernel/exynos/+/6115e9fa122a3d1d38af5696b34fdd2c7364d7f9)
  at the stated pinned revision. It is a native Linux distribution with
  systemd PID1, but uses Android HAL components via libhybris; it is not
  evidence of an entirely Android-blob-free OS or unchanged stock kernel.
- `recipes-kernel/linux/linux-medaka/img_info` uses Android boot-image
  metadata, 2048-byte pages and gzip. M6's native p28 instead has a legacy
  U-Boot uImage; the Android container used by our RAM adapter is not
  interchangeable. Do not copy Casio addresses or cmdline.
- `recipes-core/initrdscripts/initramfs-scripts-android/machine.conf`
  supplies board-specific block-device mapping; `init.machine.sh` starts
  a USB ADB diagnostic path when the root lacks its expected machine marker,
  and offers a short physical-key selection window before root handoff.
  It sets gadget identity from its own board, and reads 16-byte ARM32 input
  event records. The principle is useful; the watch partition numbers,
  event codes, permissions, signal handling, USB commands and literal timing
  must not be imported. The comment says 5 seconds but implementation sleeps
  1 second: measure actual behavior, not comments.
- [Issue #352, open when inspected](https://github.com/AsteroidOS/meta-smartwatch/issues/352)
  explicitly documents a rootfs image stored inside userdata's existing
  filesystem, with a proposed conversion to direct sparse-rootfs installation.
  This supports keeping a small boot payload separate from the large root.
  The proposal does not establish that sparse installation is complete, nor
  that it is appropriate to write M6 userdata. We already proved direct ext4
  p43 bind-root, so retain that baseline rather than switching to loop images
  just because the watch uses them.

## 2. Casio WSD-F30 (kingyo) and WSD-F10/F20 (koi/ayu)

[AsteroidOS hardware table](https://wiki.asteroidos.org/index.php/Technical_Details_of_AsteroidOS_Watches)
lists kingyo as Exynos7270, 4.4/Pie, port in progress. The medaka wiki
describes substantial common internals. Koi/ayu are older Exynos3250 watches,
with an experimental 3.18-era port; not the same SoC. At the above
meta-smartwatch revision, the koi initrd hook also offers an early ADB path
when the root marker is absent.

**Important new source lead:** [Casio's official GPL download page](https://support.casio.com/wsd/en/download/code/)
lists U-Boot source tarballs for
[MEDAKA00D](https://support.casio.com/wsd/common/file/download/code/u-boot_MEDAKA00D.tgz)
and [KINGYO00D](https://support.casio.com/wsd/common/file/download/code/u-boot_KINGYO00D.tgz),
and Android source links for the older [koi U-Boot](https://android.googlesource.com/device/casio/koi-uboot/).
These are manufacturer-listed archives; archive contents and exact versions
have not been fetched or inspected in this research pass. Do not assert
that they match the FiiO U-Boot or contain any particular function until
verified. They are the best new candidate for offline source comparison with
our read-only M6 boot0 disassembly. No Casio binary or build output may be
booted/flashed on M6.

## 3. Adjacent Exynos7570: postmarketOS on Galaxy J4 / Xcover4

- [Galaxy J4 aport MR 5936](https://gitlab.postmarketos.org/postmarketOS/pmaports/-/merge_requests/5936)
  / [indexed commit mirror](https://git.mrlokop.dev/MRLokop/pmaports/compare/anjandev/binsh..jane400/systemd/util-linux)
  records a 2024-12-24 port by Hendra Manudinata reporting internal-storage
  boot, framebuffer, touch, RNDIS and Wi-Fi; framebuffer console caused
  kernel panic. The commit references
  [Galaxy Xcover4 (xcover4lte)](https://wiki.postmarketos.org/wiki/Samsung_Galaxy_Xcover_4_(samsung-xcover4lte)).
  The upstream MR and exact aport contents have not been inspected here.
  Treat the J4 report as community evidence, not device-independent proof.
  Next inspect the historical deviceinfo and APKBUILD at the accepted
  revision for boot container format, kernel version/config, DTB handling,
  USB diagnostic setup and root handoff. These are adjacent chips, not
  same-board images.
- [J3 2017 recovery project](https://github.com/DirazCoder/twrp_device_samsung_j3y17lte)
  documents an Exynos7570 3.18.91 source release and device tree. This is
  Android recovery engineering, not a native Linux distribution. Useful
  for comparing legacy kernel interfaces and initramfs build conventions,
  not a substitute for M6 recovery.

## 4. Same-family kernel reference and less-direct projects

- [Tizen Exynos7270 kernel mirror](https://github.com/HonestlyAnnoying/tizen_kernel_exynos7270)
  describes an Exynos7270 kernel tree; master reported
  696b8db1a2c718220b05d61d60e9bf0ed5c4c918. Recursive tree fetch failed
  (404), so no file-level compatibility or provenance claim is made.
  Compare PMU/restart, MMC, DECON, clocks, watchdog and compat ABI sources
  against the [FiiO kernel release](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9)
  only after obtaining and authenticating the tree. Tizen watches are not
  Android-to-Linux installation proof.
- [AsteroidOS boot process](https://wiki.asteroidos.org/index.php/Boot_Process)
  and [porting guide](https://wiki.asteroidos.org/index.php/Porting_Guide)
  document separate initramfs/rootfs and early diagnostic USB. They describe
  a common Android boot container on other boards, not our U-Boot partition
  layout. Some AsteroidOS ports fail even after apparent bootloader unlock.
- [exynos-linux/device-template](https://github.com/exynos-linux/device-template)
  has a backup/undo-oriented installer and staged verification for newer
  Exynos mainline Linux devices. Borrow the state/receipt design, not
  commands or kernel.
- [AsteroidOS/ragnaroek](https://github.com/AsteroidOS/ragnaroek)
  is a Samsung protocol research tool. Samsung download/Odin mode is not
  demonstrated on the M6. No protocol probes, writes or arbitrary OEM
  commands are authorized by this research.
- No independent Exynos7270 M6/M7/M9 native Linux cold-boot implementation,
  M6 BootROM USB rescue, or known compatible replacement bootloader was
  verified.

## 5. Concrete agent deliverables

**R0 (parallel host-only, time-box to one focused analysis session):**
download the manufacturer-listed Casio source archives into a scratch
directory (no execution), record URL, SHA256, source version and relevant
license. Safely list and extract regular source files. Locate native boot
image parsing/CRC validation, bootm/movi/mmc readers, partition lookup,
fastboot dispatch/reboot reason, recovery selection and physical key/PMU
handling. Compare only matching code patterns to the existing M6 boot0
disassembly; document exact file/function, matching evidence and differences.
Use a confidence table: source analogy, matching strings, matching control
flow, M6 hardware observation. Do not assume addresses, partition IDs,
protocols or PMU constants transfer. If no useful match, stop rather than
expand into bootloader replacement research. No rebuilding or flashing.

**R1 (host-only source review):** inspect Medaka's common initrd and board
hook, and the J4/Xcover4 device recipes if obtainable. Make a short matrix
of boot container, root discovery, early ADB, root validation, handoff,
recovery dependency and what is proven on each board. Keep the M6 solution
as a small native p28 payload, not a port of their kernel/build system.

**I2/I3 extension:** design an independently testable early rescue mode
in the future Linux bootstrap. First prototype as a RAM-only experiment
using M6's already-proven static adbd/key-only Dropbear USB path and M6
evdev mapping. Use a bounded selection window, no raw storage access from
the player, no unauthenticated debug service. Separate from the Android-only
native canary: do not alter the canary's original init chain merely to add
a rescue feature. Test missing/invalid root and selected diagnostic path
without touching partitions. Early USB can aid post-PID1 diagnosis, but
does not provide independent restore after a malformed image/pre-PID1 hang.
Do not claim it satisfies I1/I4.

**I6 extension:** adopt the external projects' separation of small boot
payload, versioned root and user state. Keep our proven p43 ext4 root;
document cache-wipe risk, backup and root recovery from a verified host or
SD copy. Do not write userdata, change partition layouts or import sparse
flashing procedures. Future root updates can have a separate transaction/
rollback mechanism; do not tie them to a bootloader write.

**Ordering:** R0/R1 can proceed on the host while I0/I1 evidence is gathered.
The highest-value local evidence remains the live p28 and independent
fastboot restoration. Foreign source similarity never supersedes M6 evidence
or the no-flash gate. Continue GabagoolOS development independently.
