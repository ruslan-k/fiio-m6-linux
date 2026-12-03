# Android-to-Linux and DAP references for FiiO M6

2026-12-03. Complement to [related Exynos ports](exynos-related-linux-ports-20261203.md)
and [installation and migration plan](../LINUX-INSTALLATION-PLAN.md).
This is a source/architecture study, not a collection of flashable images.
The following GitHub repository descriptions and selected READMEs/source
files were retrieved in this review. Hardware status is the projects'
reported evidence, not independently reproduced on our device.

| Project | Original device and actual approach | What to reuse | What not to infer |
| --- | --- | --- | --- |
| [AsteroidOS medaka](https://github.com/AsteroidOS/meta-smartwatch/tree/a24a6ad2e0636afcb2417bb98ed67e269ff4a9af/meta-medaka) | Wear OS Casio WSD-F21HR, Exynos7270, native Linux with Android HALs and patched vendor 4.4 kernel | Mixed AArch64 kernel/ARM32 userspace, initrd root validation, early USB rescue, board-specific config | M6 can use Casio image, kernel, partition layout or key mapping |
| [NW-A306 Open](https://github.com/gblongiu/nw-a306-open) | Android Sony Walkman; ARM64 Linux/Rockbox with Alpine kernel and BusyBox verified only on QEMU virt | Dual profile boot, deterministic builds, codec and application tests, measured evidence and restore gates | Native physical Walkman boot or installer exists; virtio DRM works on M6 DECON |
| [Rockbox iBasso DX50/DX90](https://github.com/Rockbox/rockbox/tree/master/firmware/target/hosted/ibasso) | Android-based ARM DAPs, hosted Rockbox port and device-specific loader | Native ARM target, PCM/tinyalsa, input, sysfs, power and loader architecture | Independent Linux PID1 replacement, identical mixer routing or ABI |
| [Sony NW-A30 Rockbox](https://github.com/unlimish/rockbox-nwa30) | Linux-based MediaTek MT8127, 3.10, hard-float glibc; replaces stock application from user partition | 480x800 touchscreen, board-specific target, startup/fallback design, codec volume, SD, USB storage | Android origin, M6 boot compatibility, Bluetooth/true power-off fully working |
| [Nexus Q Reloaded](https://github.com/petronijus/nexusQ-reloaded) | Originally Android media appliance, TI OMAP4460, reports postmarketOS/systemd native flash with new mainline 6.18 kernel | Boot/restore acceptance, audio/network/USB DAC service separation, power and endurance evidence | M6 has its rescue method or can replace kernel under project constraints |
| [diskOS](https://github.com/b0hemia/diskos) | FiiO Snowsky Disc, Linux/stock audio engine, Ingenic mask-ROM installer | Backup-first UX, verification, original UI fallback, documented restoration | Samsung M6 uses Ingenic mask-ROM protocol or Disc firmware |
| [OreBolt OS](https://github.com/dcosnet/OreBolt-OS) | HiFiWalker H2/Surfans F20 family, Ingenic X1000E, existing Linux/LVGL extension | Isolated UI/modules and device-specific resource packaging | Android conversion or M6 native boot proof |
| [GabagoolOS](https://github.com/SmallGaps/gabagoolOS) | HiBy R1 hosted Rockbox/LVGL, MIPS upstream target | Core player, library, audiobook UX, upstream patch workflow | Its MIPS codecs, hardware scripts or OTA are suitable for M6 |
| [Sonix Player Audiobooks](https://github.com/vetka925/sonix-player-audiobooks) | HiBy R1 audiobook-oriented fork | Resume, chapter navigation, sleep fade, per-book speed/EQ | Direct compatible implementation; audit license first |

Other Android/Exynos leads (not all file-level reviewed): Galaxy J4/Xcover4
postmarketOS, [Exynos Linux device template](https://github.com/exynos-linux/device-template),
and the Casio GPL U-Boot archives in the Exynos comparison. Android firmware
add-ons such as [DX160 Firmware Add-on](https://github.com/Lurker00/DX160-Firmware-Add-on)
and [DX200 firmware](https://github.com/Lurker00/DX200-firmware) are lower-priority
references for stock-hosted fallback, not proof of Android-free boot.
A previously suggested HiBy custom-kernel GitHub repo returned 404 during
this review; do not depend on it until the correct public source is located.

## Concrete source-review tasks

### R2 — Rockbox ARM hosted implementation (G1–G4, highest player priority)

Compare the pinned GabagoolOS tree with Rockbox's
[ibasso hosted source](https://github.com/Rockbox/rockbox/tree/master/firmware/target/hosted/ibasso).
Directly inspected [pcm-ibasso.c](https://github.com/Rockbox/rockbox/blob/master/firmware/target/hosted/ibasso/pcm-ibasso.c):
it uses tinyalsa, a playback thread with lock/stop states, completion/status
callbacks, and pcm_write. Audit its buffer sizing, thread synchronization,
rate changes and error handling against the pinned Gabagool APIs and measured
M6 ALSA hardware. Do not copy the device PCM number, mixer values, or
assumptions about buffer size. Locate configure/target headers, LCD, buttons,
power and loader source; record file paths and exact revision. Prefer the
portable ARM infrastructure plus our measured hardware implementation
over copying the MIPS HiBy target wholesale. Review licensing first.

### R3 — Evidence and regression harness (G0/G1/G6/G7)

[NW-A306 Open README](https://github.com/gblongiu/nw-a306-open)
and [current status](https://github.com/gblongiu/nw-a306-open/blob/main/docs/current-status.md)
explicitly distinguish QEMU acceptance from actual Walkman boot. Study
its pinned Rockbox patches, playback/codec tests, reproducibility manifests
and BusyBox boot profile design. Create host tests for music/audiobook
resume, codec transitions, and malformed media; keep actual DECON and
physical audio checks separate. If using QEMU, mark those results virtual
only. Do not import its Alpine kernel or AArch64 glibc runtime.

### R4 — Old vendor-kernel audio and startup (G2–G6, interim fallback)

Study the [NW-A30 port](https://github.com/unlimish/rockbox-nwa30)
target and original-player startup/fallback. Its README reports a real
32bpp display and native codec volume, and documents an important mistake:
a wrong PCM path sounded quieter until the published codec source identified
the right music path. Reuse the method of measuring and consulting the
actual M6 codec sources; never use Sony's PCM values. Review the original
application fallback without introducing a second installed boot mechanism.
The M6 cap-free player must not receive shutdown privileges or raw storage
access; use narrowly scoped, audited parent services.

### R5 — Installation/release workflow (I4/I6/J0)

Read [diskOS installation](https://github.com/b0hemia/diskos/blob/main/docs/INSTALL.md)
and [Nexus Q installation](https://github.com/petronijus/nexusQ-reloaded/blob/main/INSTALL.md)
for backup manifests, device identity, staged write/readback, abort/rollback
and release evidence. Borrow only the workflow and receipt format. Both use
different hardware and restoration mechanisms; neither provides independent
M6 restore proof. No foreign firmware image, downloader, flashing tool,
kernel, DTB or bootloader should be executed against the M6.

Keep R2/R3 running on the host while boot I-stage work awaits recovery
verification. R4/R5 are short targeted source reviews, not new porting
projects. Stop a line of research once it cannot contribute a specific
test or implementation improvement. Deliver code and measured evidence,
not another generic architecture document.
