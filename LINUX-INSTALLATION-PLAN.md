# FiiO M6 — autonomous Linux firmware installation plan
Updated 2026-12-03. **Current decision: NO-GO for partition writes; GO for read-only
audit and RAM-only canary development.** This is the active installation plan,
superseding the installation recommendations in probe 39 and older boot notes.
It is independent of the player (CompásOS baseline or future GabagoolOS/Rockbox).

## Objective and current facts

Deliver power-on from the device itself into a native Linux PID 1 and a persistent
internal root filesystem, without USB/host staging, without rebuilding the stock
kernel, and with a tested route back to the currently working Android 1.0.4.
Do not confuse a hostless Android-hosted player with autonomous native Linux.

- Stock Exynos 7270 kernel 3.18.14 (AArch64 kernel, ARM32 userspace); vendor U-Boot
  2012.07-g617bf92; keep kernel p27, DTB p29, bootimg p32, bootloader and factory
  material unchanged.
- [Probe 51](docs/compasos-diskroot-ram-probe-51.md) proves a persistent p43 ext4
  root and live BusyBox init via RAM transport, including the devtmpfs bind fix
  and USB SSH. Not a cold standalone boot. The previous p22 experiment did
  run without host image staging after Android selected recovery, but the later
  persistent BCB loop invalidates its claimed universal fallback.
- The last recorded p3 misc is all zero; p22 is restored to the pre-experiment
  full backup. Important provenance caveat: [probe 39](docs/compasos-internal-install-39.md)
  identifies that backup as a third-party 1.0.3 root recovery. Do not equate its
  readback hash with a factory OTA recovery until compared offline.
- Probe 39 also explicitly describes p28 as Magisk-patched. Confirm with the
  actual live bytes and OTA rather than assume. p28 is 5,242,880 bytes;
  the complete Linux archive does not fit. No new device observations were
  made in this research pass.
- Next+Power on this unit reached fastboot 18d1:0002; `fastboot reboot recovery`
  acknowledged but booted Android. Neither UI appearance nor OKAY proves
  selection. The prior rescue and latest readbacks are positive evidence,
  not proof of recovery from every early boot failure.

## External evidence and leads (ranked)

1. **Direct M6 ramdisk precedent:** [FiiO kernel issue #1](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/issues/1).
   sploders101 (2020-11-19, 2021-05-18) describes legacy U-Boot-wrapped ramdisk
   and recovery, successful modified ramdisk boot, physical fastboot access,
   and broken fastboot reboot destination behavior. stevetuc (2021-05-22)
   reports a Magisk-patched WETA ramdisk. This is independent community
   evidence for p28 modification, not an accepted native Linux installation.
   The same discussion reports a failed M7K kernel transplant; avoid
   cross-device images despite shared SoC.
2. **Manufacturer-confirmed recovery entry:** [M6 FAQ](https://www.fiio.com/m6_faq)
   links [M6 question 24](https://www.fiio.com/newsinfo/477750.html), which
   documents Power+Volume Down for about five seconds from power-off. Use
   only its entry step, never the wipe steps. Issue #1 separately reports
   Volume Up+Power for fastboot (release Power at red LED) and Volume Down
   for recovery. Test on this physical unit, distinguish Volume from
   track keys, log USB and actual mode. [M6 freeze FAQ](https://www.fiio.com/newsinfo/139036.html)
   is the official emergency-restart reference.
3. **Independent Russian community precedent:** [4PDA root thread](https://4pda.to/forum/index.php?showtopic=938097&st=1000),
   [FW1.0.4 modifications, 2021-10-22](https://4pda.to/forum/index.php?showtopic=938097&st=2320),
   [later recovery package discussion](https://4pda.to/forum/index.php?showtopic=938097&st=3260).
   Indexed posts describe modified ramdisks, Magisk and recovery ZIPs.
   Their binary attachments were not retrieved or audited; do not execute or
   flash them. If acquired, inspect locally only (headers, CPIO and updater
   metadata). Several published procedures wipe data/cache; incompatible with
   our persistent p43 root and non-destructive requirement.
4. **Official OTA**: [FW1.0.4 download](https://forum.fiio.com/phoneNote/showNoteContent.do?id=202105171712474610816)
   (firmware dated 2020-05-20) and [local upgrade guide](https://www.fiio.com/newsinfo/139030.html).
   Reuse the already pinned archive, device certificate and verified backups.
   Signature checking is not equivalent to vendor-exclusive provenance: the
   repository documents a public Android test-key. Do not change recovery
   trust policy or package installation mechanism.
5. **Stigward**: [2023-02-18](https://stigward.github.io/posts/fiio-m6-kernel-bug/)
   and [2023-03-27](https://stigward.github.io/posts/fiio-m6-exploit/) confirm
   missing vendor kernel source, native architecture and kernel symbol
   extraction from the OTA. The author did not succeed at bootloader
   modification. Local privilege escalation does not solve our boot path;
   already-rooted device needs no exploit. Use offline symbols for diagnostic
   analysis only. Do not run crash/exploit payloads.
6. **Generic references:** [U-Boot fastboot docs](https://github.com/u-boot/u-boot/blob/main/doc/android/fastboot.rst)
   explain platform-dependent reboot flags; this is a modern upstream version,
   not the M6 vendor implementation. [Magisk install docs](https://topjohnwu.github.io/Magisk/install.html)
   caution against third-party patched images; generic Android boot partition
   recipes are not appropriate for this separate legacy ramdisk.
   [Exynos mobile U-Boot](https://docs.u-boot.org/en/v2026.10/board/samsung/exynos-mobile.html)
   targets other Exynos boards, not evidence of M6 support. No verified M6
   BootROM USB rescue, SD bootloader, UART pinout or native Linux distribution
   was found. Do not infer a usable recovery from a similar SoC.

## Related Exynos projects — new source leads (2026-12-03)

See [the comparative source review and agent tasks](docs/exynos-related-linux-ports-20261203.md).
The closest working Linux distribution precedent is AsteroidOS on Casio
WSD-F21HR (medaka), nominal Exynos7270, Android Pie, patched downstream
4.4.133, AArch64 kernel and ARM32 hard-float userspace. Its board initramfs
hook offers early ADB if the expected root marker is absent, and has a short
physical-key selection path. It uses Android HAL components and a different
boot container; it is not an unchanged-kernel M6 solution. Casio also lists
manufacturer U-Boot source archives for medaka and kingyo (same nominal SoC,
kingyo port in progress). Inspect source offline against our boot0
disassembly, particularly native image parsing and reboot/selection semantics.
This is a higher-priority source lead than generic modern Exynos U-Boot.

Adjacent precedents: Exynos7570 Galaxy J4 postmarketOS internal-storage boot
report (MR 5936, December 2024), Xcover4, and J3 2017 recovery sources;
same-family Tizen Exynos7270 kernel mirror. They establish research directions,
not M6 compatibility. The [comparative document](docs/exynos-related-linux-ports-20261203.md)
distinguishes inspected files from unverified archive/MR leads.

Parallel host-only tasks R0/R1: inspect Casio bootloader sources and AsteroidOS
initrd/device recipes, then record exact source/disassembly comparisons.
Extend I2/I3 with a separately tested early USB rescue mode in RAM, using
the M6's proven USB transport and event ABI; never confuse post-PID1 rescue
with an independent restore path. Keep the first Android canary minimal.
Keep the proven disk-root scheme; no foreign flash commands, no userdata
writes, no sparse rootfs conversion, no replacement kernel or bootloader.

### Local evidence correction (latest agent commit)

[Latest p22 restore-baseline report](docs/m6-p22-restore-baseline-20261203.md)
supersedes earlier claims of stock recovery: the report identifies the
ff2dc01b... image as a Linux recovery, and the old backup as non-inflating
and unverified. It also records a later live p22 hash beginning 4112b75b...,
different from the stated ff2dc01b... baseline. Reconcile these two receipts
against fresh read-only full hashes before selecting any restore artifact.
Do not label either as factory OTA recovery. Plain fastboot reboot and
RAM control boot were observed to return to Android; fastboot partition
restore remains unproven. The hard stop on selector writes remains in force.
The [later offline p22 selector build](docs/m6-p22-selector-built-unwritten-20261203.md)
was deliberately left unwritten: an empty partition-size response still
leaves fastboot restoration unproven. Preserve that work as an offline
candidate, not an approved installation.

Reconciled: `ff2dc01b...` is the SHA-256 of the full 27,262,976-byte p22 readback
(the file `p22-live-20261203.bin`); `4112b75b...` is its MD5. Same bytes, two
digests, no drift. The SD restore path ([report](docs/m6-sd-restore-path-20261203.md))
targets p28 only: a bootstrap running inside p22 cannot repair p28, and rewriting
p22 from p22 risks the one working Linux environment. `p28.img` (`6383e695...`,
5,242,880 B, identical to the host copy) and `p22.img` now sit in
`/sdcard/m6-recovery/`. Physical recovery entry from power-off remains the
missing fact; until it is demonstrated, SD restore is not independent of Android.
No native p28 or p22 write is authorized by this update.

## Ranked architecture and explicit decision

| Route | Value | Status |
| --- | --- | --- |
| Normal p28 ramdisk, Android-first minimal selector | Native cold boot, no BCB dependency; strongest existing precedent | Primary candidate, not flash-approved |
| Existing Magisk Android-hosted startup | Hostless user experience, reversible, can validate player independently | Interim option only; Android PID1 remains |
| p22 via independently proven physical recovery | Leaves normal boot alone; previously ran Linux | Deferred until independent selector proven; preserve recovery now |
| kexec | Could avoid boot image writes if supported | Read-only capability audit only; no support confirmed |
| Bootloader replacement / foreign firmware / kernel exploit | No necessary benefit for current goal | Excluded |

Desired flow: original U-Boot → original kernel/DTB + minimal p28 selector →
either original live Android init environment (default) or verified p43 root
(explicit one-shot opt-in) → native BusyBox init. No custom command-line
argument may be required in normal native boot. No writes to misc. This is a
design, not evidence that the selector or native execution works.

## Stage I0 — next immediate experiment (read-only, no reboot)

Collect from healthy rooted Android, with the owner available. Reuse the
existing authorized read-only backup workflow; no raw partition output in
public Git. Capture actual by-name mapping, partition sizes, full p28 and p22
images twice, hash and compare each to the latest pre-experiment backups.
Confirm Android build, boot ID, boot_completed and root availability. Verify
p3 full hash is unchanged/all zero and p27/p29/p32 readbacks match. Keep two
verified host-side copies of every rollback image; distinguish OTA bytes,
partition prefix/padding and whole partition SHA.

Offline compare:
- Official 1.0.4 ramdisk.img, live p28, and the previous p28 backup. Verify
  legacy 64-byte big-endian header, magic, header CRC (with CRC field zero),
  data CRC, declared payload length, load/entry, OS/arch/type/compression,
  actual gzip and CPIO structure. Record tail/padding separately. A header
  architecture field is not proof of userspace ABI.
- Compare metadata-aware CPIO inventory (type, uid/gid, permissions, links,
  device nodes, content digest) and inspect init ELF and Magisk-specific
  files/backup entries. Do not run extracted programs. Identify the actual
  live original init chain and fstab/verity configuration. Do not change
  verification or Android mount policy.
- Compare official recovery to live p22 and pre-experiment backup; settle
  third-party versus factory provenance. Inspect official updater-script
  offline to determine which partitions it writes; never run a package to
  discover this. Preserve current known-working recovery.
- Read-only kernel config/symbol audit for CONFIG_KEXEC and relevant reboot/
  PMU callbacks; absence of /proc/config.gz or symbol alone is inconclusive.
  Do not invoke kexec, change PMU registers, or use arbitrary OEM commands.

**Gate I0:** byte-level inventory and a receipt with image hashes, provenance,
sizes, init-chain findings and explicit missing data. If p28 is already
modified and booting, report that fact; if not, downgrade the local precedent.
No device writes in this stage.

## Stage I1 — establish independent rescue (owner present, stock intact)

With battery charged, known-good cable, host fastboot ready and backup hashes
checked, cleanly power off from healthy Android. First test only the official
M6 Volume Down+Power recovery entry, from the real volume buttons, not Next.
Do not select wipe/update. Photograph recovery/version and record USB mode,
then normal exit and verify Android boot_completed=1, new boot ID, p3 hash.
On a separate cold cycle test community Volume Up+Power with release timing;
if it fails, retain the already observed Next-key fastboot route. Confirm
fastboot protocol, not just USB enumeration, then normal reboot. Repeat the
successful routes twice. If the stock/pre-experiment recovery is not
independently reachable, record that limitation instead of rewriting it.
A black screen can be valid fastboot, not necessarily a hang.

**Gate I1:** owner can physically enter functional fastboot without ADB,
return to healthy Android, and identify recovery separately. Read-only
getvar results are not evidence of write correctness. If recovery cannot be
established, no p28 write; pursue manufacturer rescue instructions or
noninvasive serial-console identification. Do not deliberately corrupt a
boot image to test rescue.

## Stage I2 — build a new Android-first native-format canary offline

Do not reuse the previous installed recovery carrier or shell as-is.
Source review at this plan's parent:
- `m6-bootstrap-init.sh` has several PID1 exit paths, including missing
  digest/carrier; no reliable automatic fallback there.
- `m6-bootstrap-carrier.c` explicitly blocks M6_INSTALLED without unsafe
  override. Current committed source validates the disk seed without deleting
  it and binds devtmpfs, unlike the earlier reported uncommitted variant;
  do not describe those fixed defects as present. It still clears 1024 bytes
  of misc in installed code, opens panic sysctl before mounting proc, can
  pause forever on failures, and assumes a normal reboot reaches Android.
  That assumption is false for a Linux-default p28. A fallback helper can
  race a still-running guard; after root move/chroot, access to original
  Android helper is not guaranteed. Do not merely flip M6_INSTALLED.
- `build_internal_ramdisk.py` checks stock uImage CRCs/size and packs a
  distinct bootstrap with a saved original archive. This is useful tooling,
  not proof of transparent Android startup. Preserve the actual live archive
  metadata and init chain, not just a copy of the /init binary.

Build an **independent, uniquely named normal-boot canary** from I0's verified
live p28, with minimal changes and a deterministic marker. First version must
always hand off to the original Android init in its original environment;
no disk-root handoff, boot selector, misc access, player, or persistent write.
Keep Android's existing Magisk/verity/fstab configuration intact. Prefer
transparent handoff before mounting anything; if wrapper is used, confirm
PID1, argv/env, path/metadata and no leaked FDs. Never exit PID1 on an error.
A separate Linux handoff candidate may later use existing validated disk-root
logic; do not conflate them.

Offline gates: deterministic build and exact parse/round-trip metadata
comparison, correct uImage CRC and <=5 MiB, ARM32 executable/interpreter
compatibility, archived full backup and manifests, fault-injection for
missing helper and invalid archive. Emulate the actual rebuilt RAM adapter
and validate relocation/DTB reservation/initrd bounds; don't hand-edit a
finished transport. A RAM boot cannot validate native U-Boot image acceptance.

## Stage I3 — RAM-only Android-first canary and failure tests

First boot the exact original live ramdisk payload via the accepted RAM
adapter as control (only if the existing adapter can preserve native layout
and bootargs); then the canary using identical kernel, DTB, cmdline and
transport except the intended payload and necessarily regenerated headers/
relocation. If original control fails, diagnose transport; do not infer
native image failure. Require marker in live dmesg, Android boot_completed,
working UI/ADB/root and unchanged p3/p22/p28/p27/p29/p32 hashes. Repeat twice.
Test the proposed Linux selector separately with missing/invalid seed and
missing carrier: Android remains default, no repeated reset, no disk damage.
No `fastboot flash`, erase, partition write or manual BCB operation.

## Stage I4 — decision checkpoint, not a flash instruction

Only after I0–I3 and a separate owner-reviewed recovery procedure, consider
a narrowly scoped native p28 Android-only canary write in a future explicitly
approved session. Verify the exact partition mapping, independent restore
path, full rollback image and size/header/padding policy against observed
device behavior. Do not change p22, p3, kernel, DTB or bootloader. First native
test would be Android-only, not a Linux-default image. Full readback, cold
boot marker, Android completion, root and repeated rescue are mandatory.
On any discrepancy stop; recover via the independently verified method and
compare hashes; do not retry different partition writes. This plan neither
authorizes nor provides a flash command.

## Stage I5 — native Linux opt-in after native canary acceptance

Design a one-shot selector independent of bootargs and BCB. Default Android
when request is absent, malformed, or storage unavailable. A proposed request
in a dedicated Linux-owned state directory must be consumed durably before
destructive root handoff; if consume/verification fails, stay Android.
No repeated Linux attempt after reset. A physical override must not depend
on a functional Linux UI. Verify a request cannot be armed by an untrusted
player process. Choose the selector mechanism only after I1/I4 evidence.
Before move: check expected p43 block identity, exact seed and root manifest,
exec mount flags and valid /sbin/init and loader, keep devtmpfs bind, preserve
original Android environment. Archive digest+seed is not proof that the
extracted tree remains intact; verify immutable executable contents separately
from mutable settings. Never delete/reseed on mismatch.

Test all errors first in RAM: absent/wrong digest, corrupt archive, missing
init/loader, mount/exec failure, stale acceptance and early/late player crash.
Distinguish pre-handoff Android fallback from post-handoff reset with consumed
request; guard must be disarmed on Android path. Boot acceptance must use
fresh RAM state and verify real PID1 root, expected executable/zero caps and
first frame, not stale disk markers. Separate bounded startup and ongoing
health; watchdog does not protect a pre-PID1 or kernel hard hang.
Only after repeated opt-in Linux and Android cold boots consider Linux default
with a separately demonstrated rescue override; no approval implied here.

## Stage I6 — persistence and release

p43 is Android cache, not dedicated storage: OTA/recovery cache wipe can erase
Linux root. Do not repartition or assume /data is suitable. Keep host backup
and optional verified SD root as a separately tested alternative; never
overwrite user's music. Document capacity, filesystem ownership, update and
rollback behavior; use versioned roots and atomic state changes if supported.
A/B root updates must never modify boot partitions automatically.

Final acceptance: repeated host-disconnected cold boots, actual ext4 /
mount, Linux PID1, correct GUI/input/physical headphone playback, independent
USB rescue, Android fallback with no BCB, preserved hashes of unrelated
partitions, persistent settings and audiobook state. Wi-Fi, Bluetooth, USB
storage and GabagoolOS migration remain separate functional gates.
Do not claim a production firmware before all relevant gates pass.

## Stop rules and ownership

No unattended reboot/flash, no M6_UNSAFE_TEST_ONLY install, no raw misc edits,
no p22/p27/p28/p29/p32 writes under current gate, no boot0/boot1, ldfw, EFS,
calibration, repartition, foreign images, exploit or signing-policy changes.
One variable per run, timestamped evidence and explicit stop on unexpected
mode or hash. If I0/I1 cannot be satisfied, prioritize reversible Android-hosted
player use and seek device-specific recovery evidence instead of escalating
bootloader modifications.

**Next action:** reconcile I0 p28/p22 read-only receipts and I1 independent
restore evidence; in parallel perform R0/R1 from the related-Exynos source
review. Do not repeat completed tests unless receipts conflict or are stale.
No flash or replacement bootloader build. Record results and unresolved
comparisons in a dated evidence report.
