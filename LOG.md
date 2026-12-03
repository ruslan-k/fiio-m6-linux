# FiiO M6 Linux — working log

Chronological record of what was tried on the device and what it produced.
Newest entry first. Every entry states: change, evidence, outcome, rollback.

## Carrier 33–34: automatic startup acceptance, no periodic test reboot

- **Change:** protected one-byte RAM inode shared across root handoff; existing
  launcher parent checks its own child against the pre-fork expected ELF inode and
  all four capability masks for ten consecutive samples, then writes acceptance.
  Both 120-second guards honor the shared state. No new service/dependency/option.
- **Target correction:** M6 has no NoNewPrivs proc-status field; mandatory pre-exec
  SET_NO_NEW_PRIVS still enforces it, with direct GET_NO_NEW_PRIVS in the device
  self-test. A legacy-formatter regression prevents host-kernel assumptions.
- **Security:** control file regular/root-owned/0600/one byte, no symlink following;
  control FD closed in child, kmsg FD CLOEXEC. Actual player FD inspection passes.
- **34 first, failure:** Android completed `39c0e1b9-f143-4c1e-8796-6fb9ed9f8d3b`,
  state remained 0, automatic fastboot observed 142.37 s after host boot command.
- **33 last, success:** automatic readiness observed uptime 39.20; kernel guard
  accepted at 133.328334. Same boot `c5d0a291-8678-40ff-9fd2-f19d2e4eda0d`,
  same player 1575, caps zero at uptime 180.04, both deadlines survived. No manual
  /run acceptance marker. Later live recheck uptime 553.64, RSS 13980 KiB.
- **Verification:** 75 tests pass/no skips; state failure and malformed states,
  inode sharing, early child exit, capability/legacy proc format, unsafe metadata,
  CLOEXEC; actual-image emulation; device sandbox self-test. Full p28 unchanged.
- **Carrier/rollback:** new SHA
  `a5b291de48a24824dbfd3f6a8e29c6f48d64d97fc3cf83c38309935079bfe101`;
  only launcher and shell guard differ inside archive. Staged/backup/activated
  hashes verified, previous version retained as `.before-boot-accept-33`.
  CompasOS left running, original Android still installed; no boot partition write.
- **Limit:** one-shot startup liveness, not frame/full-feature/late-crash health.
  Native installation, late/independent recovery and previous functional gates
  remain open. [Report](docs/compasos-auto-accept-33-34.md) and
  [receipt](docs/compasos-auto-accept-33-34.json).

## Carrier 31–32: diagnostic-specific argument dependency removed

- **Change:** early hardware setup still checks PID-1 parent and rootfs identity,
  but accepts verified carrier handoff without `m6.boot=ramdiag`. Bootstrap can
  use its embedded manifest pin without a command-line selector; supplied bad,
  duplicate or malformed selectors still fail, as does an invalid pin.
- **Carrier update:** only `etc/m6-early-boot.sh` differs inside runtime archive;
  byte-exact original roundtrip established with its original `.` root entry.
  Atomic staged replacement in p43 filesystem; verified previous archive/sidecar
  retained. New SHA `ac0f38b35c8a1c0dcdbae177cd316353de676129ca4bf625a511940d86918d68`.
- **31:** actual cmdline lacks RAM tag; updated script hash and live player/caps
  verified over pinned SSH, boot `ac517e27-05b1-4194-ac41-4a1acccf758b`.
- **32:** actual cmdline lacks both RAM tag and digest selector; pinned manifest
  still verifies archive. CompasOS boot `11b7e2d6-f68f-4b73-9d35-479c7cf2f7e0`,
  all player cap masks zero. Full installed p28 read-back unchanged (5242880 B).
- **Verification:** 70 tests pass, no skips; actual-image relocation emulation,
  header/DTB args agree, static ARM32 builds. No boot-partition write. Caller
  timeout during redundant hex verification was handled by inspecting activated
  files and self-tested native BusyBox hashes, not blind re-execution.
- **Recovery/gate:** original installed Android completed after test, UUID
  `6933735b-e1d4-41d9-b8e4-3f599e48b616`; new carrier and old backup persist.
  Permanent startup/watchdog, late/independent recovery and functional acceptance
  remain open. This is not a flashed or fully functional release.
- **Evidence:** [report](docs/compasos-native-argument-gate-31-32.md),
  [receipt](docs/compasos-native-argument-gate-31-32.json).

## Carrier fallback 27–30: automatic Android restore before handoff

- **Change:** reuse the tested Android-restore binary as `/android-init` on carrier
  errors; explicitly detach partial newroot/carrier and pseudo-filesystems first.
  Android-restore mode ignores CompasOS selection arguments; default diagnostic
  binary remains byte-identical. Common static ARM32 validation covers all helpers.
- **28:** wrong command-line digest -> Android 1.0.4 completed, privileged identity
  and protected kernel cmdline checked in boot `46476ff1-9422-404e-8d68-6621baae107f`.
  Probe 27's observer lacked permission to read cmdline; completion was not proved
  until the corrected repeat. Do not call 27 an Android startup failure.
- **29:** wrong expected checksum, unchanged carrier -> carrier mounted ro/noload,
  mismatch rejected -> Android completed `ffaf511f-0b59-4723-a46b-d5387077c303`.
  Android `/cache` mounted RW; no retained read-only carrier mount.
- **30:** positive control runs CompasOS with fallback helper packaged, all player
  cap masks zero, UUID `7b4ef666-84d9-44ba-9531-fc0f2b966b61`. Read-back of installed
  p28, all 5242880 bytes, SHA-256 matches backup. Probe timer -> fastboot; host
  reboot restored original Android completed `415072e1-935e-4ff2-ae71-5ccb31f229d7`.
- **Verification:** 66 tests pass, zero skipped; actual-image emulation; all new
  binaries static ARM32. No partition flash, no carrier file modification.
- **Gate:** RAM pre-handoff fallback only, not native/permanent firmware or all
  features acceptance. Startup watchdog/args, late/independent recovery and
  previously listed Wi-Fi/BT/audio/input/Storage issues still open.
- **Evidence:** [report](docs/compasos-android-fallback-27-30.md),
  [receipt](docs/compasos-android-fallback-27-30.json).

## Internal carrier 24–25: actual CompasOS handoff PASS, installation not accepted

- **Change:** exact pinned-token parser; watchdog before mounts; implemented
  root move/chroot/exec; bounded 10-second device-node wait. Native host PID-1
  and parser/watchdog/readiness tests: 64 pass. Static ARM32 cross-build and
  actual-image relocation emulator pass.
- **24:** expected digest accepted, mount failed ENOENT at 13.334576 while eMMC
  was still tuning. Watchdog returned to fastboot at 133.335313; Android restored.
- **25:** carrier mounted 13.607728, unpacked 19.759453, unmounted 19.822340,
  handoff 19.918011. Pinned SSH proves boot `35bc9111-bea7-4ab7-ad88-dc4de1a66891`;
  player PID 1573, RSS 13980 KiB, all four cap masks zero; SD state mounted;
  Master 134,134. ION display first-present and touch registration logged, but
  physical display/input and audibility not accepted. ION screenshot read failed.
  USB Storage helper exits 127; all features are NOT ready.
- **Recovery:** early watchdog returned at 133.390517; host fastboot reboot
  restored native Android 1.0.4 completed, UUID
  `91f1161e-b3ca-4e63-83ce-8ee526175d4a`. No manual reset and no flash commands.
- **Gate:** no installed/native boot, production fallback or complete functional
  acceptance. RAM-only tags and unconditional probe timer prohibit flashing as-is.
- **Evidence:** [report](docs/compasos-carrier-handoff-24-25.md),
  [receipt](docs/compasos-carrier-handoff-24-25.json).

## Recovery 23 (Android available; carrier mount bug reproduced offline)

- **Device:** native Android 1.0.4 completed, boot UUID
  `4bf4d6c4-2ec6-4f2d-8299-a7425ece84a3`. Saved raw pstore via hex transport;
  console cmdline tags bootstrap 22, final kernel time 1131.714028 s. No new
  RAM boot or partition write. RAM breadcrumb is correctly absent after restart.
- **Fix:** deleted `mount_or_present`: statfs succeeded on the archive's plain
  directories and skipped proc/sys/dev mounts. Real PID-1 namespace test failed
  with STOP_CMDLINE/ENOENT before the fix, passes with explicit mount calls.
  Added/tested carrier `/dev/kmsg` character 1:11. 60/60 tests, zero skipped;
  static ARM32 cross-build passes warnings-as-errors.
- **Corrections:** the exact target BusyBox supports pipefail (hosted ARM test,
  identical hash to boot 22). Previous ash-cause claims were false. Carrier C
  init has no switch_root/exec, its watchdog starts after early failures, and its
  digest predicate has a bracket mismatch. Charging logs alone do not establish
  stock Android execution or a stale console epoch. Earlier 21/22 reports now
  carry correction notices. Source/header/CLI mark the prototype incomplete.
- **Gate:** do not boot the carrier variant until those remaining paths are
  implemented and exercised offline. Device left in working Android, not a hang.
- **Report:** [recovery and source audit](docs/compasos-carrier-recovery-23.md),
  [checks](docs/compasos-carrier-recovery-23.json).

## Carrier bootstrap 21–22 (USB loss reproducible, rootfs-dependent)

- **Change:** static ARM32 C carrier init + `/m6-bootstrap-test` breadcrumb
  written before any mount; both images built by the standard builder, 58/58.
- **Device:** two RAM boots of the same transport. USB disappears at 9.07 s and
  10.1 s and never returns (150 s, then 100 s + 180 s polling). Zero flash
  commands, zero boot-partition writes. Same transport with the stock Android
  archive still boots fine (17–19), so the discriminator is the CompasOS rootfs
  path.
- **Logs:** after the power cycle `console-ramoops` carries the boot-21 cmdline
  but 6,204 kernel s of stock charging output and no `M6_` markers; the new
  `dmesg-ramoops-0` retains control-15 panic text. Neither is a boot-21 record —
  the failing step is NOT established.
- **Blocker:** M6 is not enumerating; every further bisect boot needs a manual
  power cycle first.
- **Report:** [USB loss details](docs/compasos-carrier-cinit-22.md),
  [receipt](docs/compasos-carrier-cinit-22.json).

## Carrier bootstrap 21 (C init; USB never returned, needs power cycle)

- **Change:** replace the shell carrier bootstrap with static ARM32 C init.
  Reason: test 20's log shows stock Android init as PID 1 — the shell died at
  its first `set -o pipefail` (ash) and its "fallbacks" switched into a stock
  copy. C init reports each stage with a marker and distinguishable child exit
  codes (10 = digest mismatch), mounts carrier `ro,noload`, sets panic=10 and
  arms a detached 900 s reboot guard before switch_root. 58/58 tests.
- **Device:** one RAM boot; USB left at 9 s and did not return for ~195 s (no
  ADB, no SSH, no 04e8/18d1 device). No marker readable, so neither pass nor
  failure is established. Host sees no device — same controller state as the
  earlier `error -71`, which needed a full power cycle.
- **Blocker:** needs the owner to power-cycle the M6 and reconnect USB; then
  read console-ramoops before any other action.
- **Rollback:** no boot-partition writes; last verified native Android identity
  was UUID `385eea93-3630-43cf-9eab-4b1236181d99`.
- **Report:** [C init and USB loss](docs/compasos-carrier-cinit-21.md),
  [receipt](docs/compasos-carrier-cinit-21.json).

## Carrier bootstrap 20 (first real CompasOS launch attempt: FAIL, eMMC stall)

- **Change:** fix shell PID-1 guard to exit before any mount (regression test RED
  first), rebuild production shell bootstrap on the validated RAM builder.
  57/57 tests. Carrier `/cache/compasos/rootfs.cpio.gz` re-verified read-only:
  24,667,024 B, sha256 matches, gzip OK, `/sbin/init` present.
- **Device:** one RAM boot. USB disappears at 10 s; first dwmmc0 hardware-interrupt
  timeout 33.050076; mmcblk0 status error -123; soft lockup 48.069602; panic
  48.075174 (hung tasks, `jbd2/mmcblk0p43`). No `M6_BOOTSTRAP_*` marker and no
  switch_root message in the crash record, so digest check/unpack/handoff are
  NOT proven. Vendor Mali/buck traces earlier; relevance unproven.
- **Outcome:** non-Android runtime path still not accepted. No driver/kernel edit;
  no flash. Next step is instrumented or mount-only differential, offline first.
- **Recovery:** known fastboot state, `fastboot reboot` -> native Android 1.0.4
  completed, UUID `385eea93-3630-43cf-9eab-4b1236181d99`. All five boot partitions
  re-hashed after the run: identical to backups. One RAM boot, zero flash.
- **Report:** [carrier path failure](docs/compasos-carrier-bootstrap-20.md),
  [events/carrier/tests receipts](docs/compasos-carrier-bootstrap-20.json).

## Native memreserve fix 17–19 (RAM Android completion; prior SError blocker removed)

- **Discovery 17:** read the native FDT through shipped-code-identified persistent
  initial_boot_params, using known DRAM only. Native memreserve adds FDT-self
  0x48000000/0x14000 and a missing 0x5f800000/0x800000 range; static properties
  alone differed only in chosen arguments/initrd and concealed this header map.
- **A/B 18:** exact failed control-15 kernel/archive/args/adapter, add only the
  8 MiB reservation. UUID `dcf4ca32-968e-4ed9-98de-a576529d0ce4` completes RAM
  Android at host 48.09 s, then 121.53 s completed-boot soak with same identity.
- **Fix:** shared M6 RAM builder preserves source reservations and ensures this
  native range without duplicate coverage. Isolate the FDT dependency's shared
  default entries list; preserve input entries rather than inheriting other
  parses. No new option/dependency. Fixed normal builder exactly reproduces the
  hardware-passed control image. Two regressions RED before, 56/56 GREEN after;
  removing parser isolation is caught by the regression.
- **Handoff 19:** unchanged in-place C/bootstrap archive from failed 13 now
  completes RAM Android, UUID `6475e15a-ce54-4700-9c11-6c6df87172d6`. Live FDT
  and privileged identity verified. Expected watchdog marker at 133.674944;
  no fresh SError/panic, retained crash slot is old control 15.
- **Recovery/state:** ordinary Android 1.0.4 restored, completed UUID
  `583ca89e-2a2e-4de2-9411-c155453f60ef`. Full five boot-partition sizes/hashes
  match original backups again. Two RAM runs; no kernel rebuild or flash.
- **Limits:** exact reserved-range owner/faulting access not measured; no final
  CompasOS integration or production carrier/shell bootstrap acceptance, and no
  independent recovery proof after a permanent overwrite. Rebuild older images.
- **Report:** [root-cause A/B and handoff](docs/compasos-native-memreserve-fix-17-19.md),
  [56-test/two-boot/readback receipts](docs/compasos-native-memreserve-fix-17-19.json).

## Kernel boundary audit 16 (offline: initialized data intact, symbols validated)

- **Change:** no production code or kernel rebuild. Isolated tooling recovered
  identical symbol tables from the actual RAM-input kernel and full device
  partition backup: 71,530 nonzero entries, 70,398 distinct names. Preserve
  repeated-name address candidates; 695 parsed crash addresses match.
- **Boundary proof:** disassemble shipped __mmap_switched and read its actual
  literal pair: BSS starts exactly at copied input length 13,285,184 bytes.
  All 191 omitted nonzero partition bytes lie inside that kernel-zeroed range.
  Reconstructed ELF sections are not original linker-boundary evidence.
- **Execution:** original BSS-clearing instructions zero 12,965,976 poisoned
  bytes in Unicorn, preserving guards before/after. Actual Image footprint
  covers BSS. Exact control-15 transport rebuilt; source/adapter FDT memreserve
  maps are both empty. The live native bootloader's raw map is not captured.
- **Outcome:** no evidence for initialized-data truncation or lost source
  reservations; do not expand copy lengths or change cache flags on this theory.
  Validated binary symbols now support targeted follow-up. SError remains open.
- **Device/rollback:** no device writes or new RAM boots; native Android 1.0.4
  verified unchanged at UUID `af77b06b-4fd9-422b-a851-b865b08ebed9`.
- **Report:** [boundary and symbol audit](docs/compasos-kernel-boundaries-16.md),
  [machine receipts](docs/compasos-kernel-boundaries-16.json).

## Stock-archive control 15 (SError without our bootstrap; boot partitions intact)

- **Change:** no production code. Use the exact CRC-verified device ramdisk gzip
  (57 entries, existing Magisk init) directly in the existing RAM adapter. No
  custom C init, Linux overlay, unpacker/root switch, watchdog or entry audit.
  Unique stock15 cmdline tag in header and DTB; actual relocation emulated.
- **Hardware:** one run; ADB appears but boot completion remains empty, UUID
  `fbf06aef-ae56-4097-bb06-7f99ab75e669`. Fresh tagged crash record begins with
  SError 0xbf000000 in interrupted ip6tables/CPU1 at 26.376539; more records in
  transport/adbd contexts, then panic 26.610973. Those names are not provenance.
- **Outcome:** custom bootstrap machinery is not required for this failure in
  the tested RAM path. This neither proves the adapter alone is faulty nor
  clears internal-flash safety. No additional control attempt after panic.
- **Recovery:** automatic native Android 1.0.4, boot completion and non-RAM
  cmdline verified, UUID `af77b06b-4fd9-422b-a851-b865b08ebed9`.
- **Readback:** all five full p27/p28/p29/p22/p32 byte counts and SHA-256 match
  full backups, including unchanged zero-filled bootimg. Native kernel code
  starts at 0x40080000, the adapter entry. Zero flash commands. Ordinary Android
  startup writes elsewhere were not measured.
- **Report:** [unchanged-archive control](docs/compasos-stock-control-15.md),
  [control and partition receipts](docs/compasos-stock-control-15.json).

## Entry audit 14 (EL1/MMU/cache flags measured; bounded diagnostic PASS only)

- **Change:** opt-in RAM-adapter entry record, read-only CurrentEL/DAIF and
  SCTLR low words, transported in a stamped DTB property. EL2 register read is
  guarded by CurrentEL. A compile-only diagnostic reader prints the valid record
  through kmsg; no Android services or hardware-control changes are added.
- **Hardware:** CurrentEL=4 (EL1), original DAIF=0x2c0, SCTLR_EL1=0x30c50838:
  M/C/I bits all clear. Original A was unmasked, but the adapter masks DAIF before
  relocation; no claim that the kernel enters with A unmasked. EL2 field zero is
  an unread sentinel. This does not prove system-cache/DMA/coherency readiness.
- **Checks:** 54 tests pass, zero skipped. Default diagnostic and default actual
  probe-13 adapter rebuild byte-identically. Emulation verifies record/immutable
  data and final DAIF mask at EL1; EL2 PSTATE injection did not establish actual
  Unicorn EL2 execution and is not claimed as coverage.
- **Recovery:** fresh console shows diagnostic root PASS and watchdog fastboot.
  Retained dmesg-ramoops is byte-identical to probe-13's old panic, not a new one.
  Android 1.0.4 restored and native identity read back, boot UUID
  `88172ec8-f1a6-4f28-bb8a-72cc3f67c1c2`. One RAM boot, no flash.
- **Report:** [entry audit](docs/compasos-entry-audit-14.md),
  [register/build receipts](docs/compasos-entry-audit-14.json).

## Android in-place probe 13 (same SError; original RAM root retained)

- **Change:** diagnostic Android branch restores its exact backed-up archive
  in the initial RAM root instead of creating tmpfs/moving root. Require RAM
  filesystem before writes and rename the running init before replacement.
  Watchdog and unpack/exec errors remain. Default probe-09 diagnostic rebuilds
  byte-identically; no kernel or production shell-bootstrap change.
- **Checks:** original-root host fixture and corrupt/missing-rc stops; 53 tests
  pass, zero skipped; actual ARM payload and transport build/emulate correctly.
- **Hardware:** one RAM run. In-place restore and Android handoff markers appear,
  then ueventd and ADB; boot UUID `38797d2c-da3e-4d0b-af31-0767fe84d840`.
  sys.boot_completed remains empty. SError 0xbf000000 at 26.886048, then IABT
  and panic at 26.906763. Retaining original root does not prevent the failure.
- **Recovery:** fastboot returns before watchdog deadline (no watchdog marker),
  then host fastboot reboot restores Android 1.0.4 with completed startup,
  native cmdline and UUID `ed3069c4-4be2-49cf-99a3-47da491ea1ff`.
  No physical recovery or boot-partition write. Further attempts stopped.
- **Outcome:** fallback FAIL; cause unresolved. No blame assigned to netfilter
  merely from interrupted process. Android/Magisk startup writes not measured.
- **Report:** [in-place A/B](docs/compasos-android-inplace-13.md),
  [build and marker receipts](docs/compasos-android-inplace-13.json).

## Offline gate 12 (SError ordering; DT-property control; no device reboot)

- **Finding:** earliest recorded exception is Error handler `0xbf000000`
  (EC=0x2f, SError) in interrupted getprop/CPU0 at 27.737232, then the same
  syndrome in iptables/CPU1. Later IABT/PC=0 is not primary-cause evidence.
  Neither a netfilter cause nor defective hardware has been established.
- **Checks:** add a small offline syndrome reporter with replay/order/non-panic
  register-dump regression cases. 51 M6 tests pass, zero skipped. Current kernel
  addresses are hidden and were not symbolized; reference bad_mode format does
  not match the binary exactly, so no exact-source control-flow claim is made.
- **DT control:** root read-only live-tree capture has 3,243 properties, including
  445 synthesized names. The byte-identically rebuilt failed adapter has 2,798.
  Only three non-name properties differ: chosen bootargs and initrd start/end.
  Memory/reserved-memory/peripheral properties match. Native raw FDT header
  memreserve remains unavailable, so this is not whole-FDT equivalence.
- **Device:** no new RAM boot or flash. Normal Android 1.0.4 completion and
  native cmdline read back; boot UUID stays
  `1912c7d8-9527-4e52-85f9-313aea6d9d06`. Root cause unresolved; no bypass applied.
- **Report:** [offline SError analysis](docs/compasos-serror-offline-12.md),
  [derived findings](docs/compasos-serror-offline-12.json).

## Android handoff probes 10–11 (nosuid fix; full fallback remains FAIL)

- **Change:** opt-in diagnostic compile mode execs the device archive's `/init`
  with a 120-second watchdog. Default diagnostic destination is unchanged.
- **Probe 10:** Android init ran but ueventd exec failed with EACCES under
  MS_NOSUID. Watchdog returned fastboot; normal Android was restored.
- **Fix/probe 11:** Android-only tmpfs flags changed to 0. Kernel nosuid/SELinux
  exec handling explains the denial; a host PID-1 fixture checking ST_NOSUID
  fails before the change and passes afterward. M6 ueventd now starts and ADB
  appears, but kernel panics at 27.831519 in iptables context (PC/LR zero).
  Do not infer a netfilter cause merely from comm. Stop RAM retries after panic.
- **Acceptance correction:** the monitor's combined non-root cmdline read was
  denied, so it cannot establish RAM boot completion. Current completed Android
  has native rootfs, no ramdiag flag and boot UUID
  `1912c7d8-9527-4e52-85f9-313aea6d9d06`: it is post-panic recovery, NOT a PASS.
- **Origin correction:** backup /init is a 378,264-byte Magisk wrapper, not a
  pristine vendor init. Keep the original backup intact. Ordinary Android/Magisk
  startup writes were not measured; no boot partition was flashed.
- **Checks:** 49 host tests pass, zero skipped; both actual RAM transports pass
  relocation emulation. The raw adapter kernel equals the native backup prefix.
- **Report:** [Android handoff failures](docs/compasos-android-handoff-10-11.md),
  [sanitized receipts](docs/compasos-android-handoff-10-11.json).

## Bounded bootstrap probe 09 (M6 PID-1 tmpfs handoff confirmed)

- **Change:** fork a 30-second userspace watchdog in the diagnostic init; it
  survives PID-1 exec and requests the kernel's `fastboot` reboot command.
  Console markers now use emergency kmsg priority. No production handoff change.
- **Evidence:** 48 tests pass, zero skipped, including a namespace-local test
  observing the watchdog after root exec with reboot denied. On M6 the static
  ARM child guard returned 2 after byte-verified temporary `/dev` upload.
  One emulated/checked RAM image was then booted on the device.
- **Hardware:** pstore confirms START/PID1_OK/DIGEST_ABSENT/STOCK_UNPACK_OK/
  SWITCH_ROOT_BEGIN/DIAG_ROOT_OK (`pid=1 root=tmpfs`)/REBOOT_FASTBOOT. New root
  was confirmed 0.902124 seconds after START; watchdog marker after 30.006110 s.
  USB left fastboot and returned. No manual recovery was requested.
- **End state:** host issued `fastboot reboot`; stock Android 1.0.4 completed
  startup with new boot UUID `1a55720e-01c4-4f2f-abf2-06788a0d8cbe`.
  Zero flash commands; diagnostic never mounted a carrier. Ordinary Android
  startup writes were not measured. Kernel-hang recovery, Android fallback and
  CompasOS integration remain unproven; the internal-flash gate stays closed.
- **Report:** [bounded hardware probe](docs/compasos-bootstrap-bounded-09.md),
  [raw marker receipt](docs/compasos-bootstrap-bounded-09.json).

## Bootstrap offline gate 08 (host PID-1 probe; not device acceptance)

- **Change:** optional `--diagnostic-init` packages a static ARM32 C init in the
  existing bootstrap builder. It never opens a carrier, unpacks the original
  stock archive into tmpfs, moves/chroots the root, execs itself and checks
  `pid=1 root=tmpfs`. It does not execute vendor Android or CompasOS init.
- **Evidence:** all 47 board tests pass, zero skipped. Host-native C executed
  real namespace-local mount/root/exec operations; corrupt archive, missing
  files, invalid mount target, digest present and post-root-move exec failure
  leave PID 1 alive. This is not ARM/M6 kernel execution evidence.
- **Artifact:** diagnostic uImage 3,508,796 bytes below 5,242,880; Android-v0 RAM
  transport 16,883,712 bytes. Header/DTB agree and have no digest token. Actual
  transport relocation emulation passes. Ordinary bootstrap and embedded stock
  archive remain byte-identical to their prior artifacts.
- **Outcome/end state:** no new device boot or internal write; keep stock
  Android running. Diagnostic has no USB/SSH or automatic reboot, deliberately
  retains old RAM-root contents, and is not production firmware. Physical
  recovery and observable device markers remain prerequisites for a RAM trial.
- **Report:** [offline gate](docs/compasos-bootstrap-offline-gate-08.md),
  [exact artifact proof](docs/compasos-bootstrap-offline-gate-08.json).


## Bootstrap audit after physical restart (0b6baca8)

- **Recovery:** Android 1.0.4 reached `sys.boot_completed=1`, fresh boot UUID
  `0b6baca8-3e84-40bc-9c80-2f95c59c3d20`. No new RAM boot, filesystem write on
  the M6, or flash was performed during this audit. Pstore was copied privately.
- **Proven defect:** both old present/absent image headers contained a digest,
  but neither handoff DTB did. The experimental builder omitted `extra_args`
  from `/chosen/bootargs`. Old A/B labels do not establish the tested branch.
- **Change:** one validated bootargs string now feeds the Android header and
  DTB; remove the unused experimental runtime branch from the working builder,
  retaining its source privately. No kernel/assembly/relocation changes.
- **Evidence:** regression tests first failed on the actual working builder;
  after correction all 39 M6 tests pass. Both new real transports pass emulation
  and header/DTB equality. The missing-token image now truly has no token. The
  default large-initrd image is byte-identical to its previously booted baseline.
- **Corrections:** vendor-init byte identity does not prove a working Android
  fallback. Zeroed kallsyms cannot identify `zonelists_mutex`. The script checks
  token presence, not its value, and still has unsafe PID/mount/error ordering.
  Previous claims that all failures return safely to Android are withdrawn.
- **Consultation:** high-level `m6-dtb-correction-07` review selects an offline
  instrumentation/error-path gate, not another immediate RAM boot. Response is
  saved at [plans/compasos-offline-gate-07.md](plans/compasos-offline-gate-07.md).
- **Result:** fixed transports are built/emulated, NOT hardware-accepted and NOT
  flashed. Leave stock Android running. Parsed evidence:
  [DTB audit](docs/compasos-bootstrap-dtb-audit-0b6baca8.json).


## 2026-12-03 (USB Storage investigated, not delivered)

- **Control:** on Android the same device enumerates **three** interfaces,
  including `08/06/50` bound to `usb-storage`; `/init.samsungexynos7570.usb.rc`
  holds the vendor recipe (`stall`, ISO LUN, `enable 0` → ids → `functions` →
  `UDC` → `enable 1`).
- **In CompasOS:** every variant — late link, boot-time link, legacy shim,
  mass_storage alone, both functions in either order — ends at
  `bNumInterfaces=1`; the bind fails with `write error: Not supported` and the
  UDC stays `not attached` until reboot. `soft_connect` re-enumerates but cannot
  re-run the bind.
- **Safety work that paid off:** `m6-dropbear.sh` now listens on `0.0.0.0:2222`
  (key-only) instead of loopback only, so the LAN kept the device reachable when
  USB dropped (and once took the player down with it).
- **Reverted** the boot-time `mass_storage.0` staging in the tree; the installed
  image is unchanged in behaviour (adb-only gadget) and boots normally.
- **Report:** [USB Storage investigation](docs/compasos-usb-storage-investigation-44.md).

## 2026-12-03 (Wi-Fi connects and remembers its network)

- **Root cause of `wpa_state=DISCONNECTED`**: this build parses a profile but
  never issues `CONNECT`; the scan saw the AP at −21 dBm for a minute while the
  interface stayed idle. `ENABLE_NETWORK all` + `REASSOCIATE` after readiness
  fixes it.
- **Persistence**: live config stays in tmpfs (`/run/m6-wpa/state/wpa.conf`) —
  the supplicant drops to `AID_WIFI` and vfat has no `chown` (first attempt died
  with `chown: Operation not permitted`). `start` copies it from
  `/usr/data/.wifi/wpa.conf` (card state dir), `stop` writes it back.
- **Evidence**: `COMPLETED`, DHCP `192.168.50.226`, ping gateway 3/3 0 % loss,
  `wget` to the router exit 0, `M6_WPA_PROFILE_REMEMBERED`, and a cold boot
  (`7ef64e3d…`) reconnects with no manual profile.
- **Install**: rootfs `24febf35…` (only `etc/m6-wifi.sh` changed), p22 reads
  back `76d77e0f…`; **79/79** M6 tests.
- **Report:** [Wi-Fi persistent](docs/compasos-wifi-persistent-40-41.md).

## 2026-12-03 (CompasOS installed in the recovery partition)

- **Change:** `m6-bootstrap-carrier.c` gained an `M6_INSTALLED` variant: panic
  timeout 10 s, watchdog reboots to Android instead of fastboot, every failure
  path reboots after 5 s, and the rootfs may come from the microSD copy when the
  eMMC carrier fails its digest. New `test_m6_installed_variant.py`; **79/79**.
- **Install:** 868,014-byte uImage (header copied from the original p22, load
  0x40800000, CRCs valid, SHA-256 `1d03c321…`) written over p22 from rooted
  Android after zero-fill; whole partition reads back `ebe532c5…`. Android boot
  partitions (p27/p28/p29/p32) still match the pre-work backup exactly. Restore
  image staged at `/data/local/tmp/m6-p22-backup.img` (`ff2dc01b…`).
- **Evidence:** `adb reboot recovery` → boot `c5a178cf…`, our USB gadget
  (`FiiO_M6_Linux_RAM_diagnostic…`), `M6_MEDIA_READY`, caps 0, accepted at 77 s,
  alive at 183 s; normal reboot → Android 1.0.4 complete; second recovery boot
  `7889d2f9…` with the same self-test, accepted at 77 s.
- **Outcome:** CompasOS is persistent in internal memory while Android remains
  the default, independent rescue. USB Storage 127, Bluetooth, Wi-Fi integration
  and physical screen/touch/audio acceptance remain open.
- **Report:** [internal install](docs/compasos-internal-install-39.md).

## 2026-12-03 (media bound at the player root; recovery proven reachable)

- **Change:** board SD sysfs nodes (`mmcblk1`/`mmcblk1p1` on M6, `mmcblk0`
  elsewhere) plus an M6-only rule that only an `mmcblk` mount counts as the card;
  `m6-compas.sh` binds the validated FAT32 slot at `/data/mnt/sd_0`. New
  `test_m6_media.py` compiles the real predicates; **77/77** M6 tests pass.
- **Evidence:** carrier `/cache/compasos/rootfs.cpio.gz` `385390575d13…` (prior
  `a5b291de48a2…` kept as `.before-media-35`, staged/final read back); RAM probe
  `m6.bootstrap=35`, boot UUID `2f0c2c56…`, player stable past 478 s, caps 0;
  capability-free probe in the player namespace read the card through the real
  library walker (1 WAV, 0 skipped, whole-disk nodes absent).
- **Recovery:** ordinary `adb reboot bootloader` from stock Android reached
  firmware 1.0.4 stock recovery (MTP `04e8:6860`, ≥150 s); recovery adb shell
  denied as expected. Power + Play ≈10 s returned to Android. Boot partitions
  untouched; no update/wipe requested.
- **Outcome:** media path and a non-key recovery route are proven; physical
  UI/touch/audio, USB Storage (exit 127), Wi-Fi/BT and a first flash from recovery
  remain open. No image was flashed.
- **Report:** [media + recovery](docs/compasos-media-recovery-35-36.md).

## 2026-12-02 (bootstrap ramdisk built; internal flash blocked by recovery gate)

- **Change:** the stocks' `mmcblk0p28` is 5 242 880 B and the CompasOS rootfs is
  24 667 024 B, so the RAM candidate cannot be written into the ramdisk
  partition. New `build_internal_ramdisk.py` emits a 3 478 069 B stock-format
  uImage holding BusyBox, musl, `/init` and a byte-identical vendor Android init
  as `/stock-init`; `/init` verifies the rootfs digest from the command line,
  streams the rootfs from an ext4 carrier into tmpfs and `switch_root`s into it,
  and otherwise runs `/stock-init`.
- **Evidence:** rootfs written to `p43` (cache) and read back read-only with the
  same SHA-256 `037fe6c2…` before and after remount, `gzip -t` clean, no
  pre-existing file changed. 37 M6 tests pass. `fastboot boot` of the adapter
  transport reached userspace four times without a CompasOS session: two silent
  boots, two returns to fastboot; the port then stopped enumerating
  (`error -71`). Prior boot backups of `kernel/ramdisk/dtb/recovery/bootimg`
  hash-matched the live device.
- **Outcome:** nothing flashed. p28 was not written, so the flash decision is
  unchanged: the Android-fallback path of this uImage is not yet proven on
  hardware, and the device has no key-based fastboot entry to fall back on.
- **Rollback/end state:** stock partitions untouched; the only device-side change
  is the added `compasos/` directory on `p43`.
- **Report:** [bootstrap ramdisk](docs/compasos-bootstrap-ramdisk-20261202.md).

## 2026-12-02 (microSD settings survive a fresh RAM boot)

## 2026-12-02 (microSD settings survive a fresh RAM boot)

- **Change:** after owner inserted the card, inspect FAT32 read-only, then add
  `m6-compas.sh` as the Compas-only startup. It mounts only the SD slot, creates
  `.compasos-m6`, and binds that state directory into the existing sandbox.
  No GUI changes, formatter access or capability expansion.
- **Evidence:** 36 tests and actual-image relocation emulation pass. New image
  SHA-256 `181c195a22706f9e248e0da8b5bc011f47d78155fff121ade6ff96de7d1d9f95`
  actually boots as `44971bd3`, automatically mounts state and starts the player.
  A random file created on `4af06a97` survives this reboot; removed after test.
  All 8 original top-level regular-file hashes match. Sandbox self-test passes,
  raw SD nodes absent, CapEff/CapBnd zero; Master 134,134 remains automatic.
- **Outcome:** persistent settings storage, not yet a tested GUI preference save
  or music library. Media remains outside the sandbox; audio/BT unchanged.
- **Rollback/end state:** no format/flash, internal `/system` read-only. Card is
  now intentionally mounted read-write for its isolated state directory. Stop
  player, sync, unmount state bind and card before removal. No owner files were
  deleted or replaced; only the dedicated state folder was added.
- **Report:** [SD persistence](docs/compasos-sd-persistence-20261202.md).

## 2026-12-02 (first CompasOS RAM image booted; publication verified)

- **Scope:** owner accepted Wi-Fi and requested CompasOS preparation. Stop further
  Wi-Fi experiments; retain its measured baseline and limitations as history.
- **Change:** optional sanitized Compas runtime packaging and one-shot sandbox
  autostart; backwards ramdisk relocation for compressed payloads over 16 MiB.
  Stock kernel and partitions unchanged. Exact image: 38,041,600 bytes,
  SHA-256 `eda927949ad9344278f762173ce8f30a041752db26064c37e6e0341038153df2`.
- **Evidence:** overlapping relocation regression and actual-image emulator pass;
  all 36 board-specific tests pass again from the publication tree with zero
  skips. Serial-scoped stage/boot succeeded. Fresh boot `4af06a97`, automatic
  sandbox/player PIDs 1536/1540; same boot and player still live at uptime 11 min.
  Sandbox self-test passed, CapEff/CapBnd zero. Mixer fresh-boot readback 134,134,
  PCM closed, player RSS 13,992 KiB and 11 threads in the follow-up check.
- **Outcome:** bootable UI candidate, not an installable or acoustically accepted
  release. No SD block device was enumerated; media/settings persistence and
  network Settings provisioning remain integration work. No physical panel,
  touch, analog playback or BT/coexistence acceptance was performed in this pass.
- **Rollback/end state:** RAM-only; no flash/format, no internal userdata mount.
  Leave the sandboxed Compas player running. Source changes, sanitized hardware
  and emulator receipts, and build dependencies are included in this snapshot.
- **Report:** [CompasOS RAM candidate](docs/compasos-ram-candidate-20261202.md).

## 2026-12-02 (cold stock control, fresh RAM pass and 10-minute endurance)

- **Change:** owner cold-powered the player; verified new stock Android boot
  `90f6a8b9`. No Wi-Fi profile or router edits. Then staged/booted unchanged hw12
  RAM image, new boot `46c02ec0`, pinned SSH key and accepted the guard.
- **Evidence:** stock and RAM each passed 70/70 ICMP probes across gateway, wired
  host, Internet and reverse LAN paths. RAM then passed 601/601 gateway probes
  over 600 seconds, zero disconnect events, one key negotiation, zero 0x800C.
  Long RTT min/avg/max 1.931/96.115/880.497 ms; jitter remains substantial.
- **Instrumentation:** matched kernel-timestamp pcaps and 70 HIP4 samples per
  short comparison; Q1W=Q1R in each sample. No capture drops. Module parameter
  snapshots matched stock/RAM. Raw logs and captures stay private.
- **Outcome:** measured recovery on one fresh RAM boot, NOT a startup fix or
  release acceptance. Retained combo-chip state is still only a hypothesis.
  Two fresh-RAM passes and BT/audio coexistence remain unverified.
- **Rollback/end state:** no image/partition writes; host monitor removed,
  NetworkManager ownership restored. Accepted RAM boot remains connected;
  bounded diagnostic captures, queue samplers and long ping completed.
- **Receipts:** [report](docs/wifi-cold-recovery-20261202.md),
  [stock](docs/wifi-cold-stock-20261202.json),
  [RAM](docs/wifi-ram-after-cold-20261202.json),
  [10 minutes](docs/wifi-ram-10min-20261202.json).

## 2026-12-02 (fresh boot: association rejected; BT and mixer still fine)

- **Change:** none to the image. Fresh RAM boot of the same hash-verified hw11
  image; native wpa_supplicant 2.11 + wpa_cli 2.11 + iw 6.9 re-delivered over
  pinned SSH with SHA-256 read-back.
- **Evidence:** home router rejected 4 association attempts with
  `status_code=1`; an isolated WPA2 AP and a legacy hostapd (no PMF, no HT) also
  rejected. 230 status samples: 0 `COMPLETED`. power_save off, PMF off and the
  legacy AP each failed separately. Ordinary TX was already failing.
- **Correction:** the client does retry — earlier "one CONNECT per boot" was
  wrong. An AP log without a client-MAC line is not proof of AP-side health,
  because the firmware may stop before transmitting.
- **BT/audio:** rebuilt A2DP binary (`c37224e6…`, Makefile object order; the old
  `11f8d2fb…` is not reproducible) reached `HCI_STATE_WORKING` on this boot;
  master volume auto-applied `134,134`. Neither is a full acceptance run.
- **Build:** `diag/native-wifi/build.sh` now also builds iw 6.9 and no longer
  loses its cwd after `make install`; `diag/btstack-scsc/build-a2dp-scsc.sh`
  adds a reproducible link.
- **Rollback:** isolated AP unit, DHCP unit, hostapd profile, secret file and
  test address all removed; host radio managed and disconnected; Ethernet
  default route preserved. Device untouched outside RAM; native daemon retained
  idle with no networks.
- **Details:** [assoc reject on boot 2](docs/wifi-assoc-reject-boot2-20261202.md).

## 2026-12-02 (native WPA2 + DHCP; ordinary TX narrowed, not fixed)

- **Change:** build target-native musl wpa_supplicant/wpa_cli 2.11 with libnl
  3.11.0 and internal crypto; run in tmpfs on preserved hw11. No kernel rebuild,
  partition flash, foreign calibration or persistent device credential.
- **Verified gates:** native control PONG, WPA2/CCMP COMPLETED, AP authenticated /
  associated / authorized, DHCP lease/default route on an isolated secured AP.
  Stock logs also show a key negotiation and DHCP ACK, not durable gateway PASS.
- **Missing gate:** ping FAILS in both directions. With temporary static
  neighbours, target ICMP InEchos +5 / OutEchoReps +5 / OutEchos +5 and HIP4 Q1R
  +10; AP Ethernet capture sees only its own five requests, not the ten M6 TXs.
  This narrows the ordinary TX investigation; it is not proof of an MCU defect.
- **Reversible probes:** Controlled port is Opened; test modes disabled.
  SCSC ioctl +2 / native64 inner ABI read-back succeeds. SETSUSPENDMODE 0 ACKs
  but leaves ping at 0/5 (baseline 0/3); not installed as a boot fix. Static ARP
  bypass also fails and its entries are removed.
- **RF correction:** QBSS 100% was not a validated congestion measurement;
  router CCA sampled 96% idle / 0% OBSS. Primary channel/SSID/PSK/5 GHz unchanged.
- **Build check:** published recipe exercised in a fresh build directory; all
  three new ARM static-PIE binaries re-staged/hash-verified, version / PONG /
  helper self-test / read-only GETCOUNTRYREV exercised on the real M6.
- **Cleanup:** exact DHCP client and isolated server stopped, AP profile and
  private password file removed, host radio managed/disconnected, wired default
  preserved. Target runtime networks removed; native daemon intentionally idle.
  Master read-back remains 134,134; no new audible/A2DP acceptance claim.
- **Details/source:** [receipt](docs/wifi-native-wpa-data-path-20261202.md),
  [diagnostic build](diag/native-wifi/README.md). Two fresh-boot end-to-end Wi-Fi
  and same-boot BT/audio coexistence remain unpassed.

## 2026-12-02 (approved clean RAM reboot; ENOSYS correction; fresh scan PASS)

- **Change:** approved `reboot -f`, then serial-scoped fastboot stage/boot of
  preserved hw11 `final.img` (SHA-256 `c634d59c1e9bbb3d08c56678e04a7c4aaafb19773efbc8522601fd186d027859`).
- **Evidence:** boot UUID changed to `9c9b791a-4a74-46c5-88de-9508427ca3c6`;
  newly ADB-pinned SSH, guard accepted, `/system` remained ro/norecovery,
  volume `134,134` without manual cset, same boot alive at 277.47 s.
- **Tool repair:** added missing `<stdlib.h>` for sampler `atof`; strict compile
  changed from error to success. Live 2-second check took 2.121 s, READY secs=2,
  eio=0. Re-staged four tools with byte-count/SHA-256 read-back.
- **Scan evidence:** nl80211 ACK err=0 and NEW_SCAN_RESULTS; FAPI ADD_SCAN/CFM,
  five SCAN_IND and SCAN_DONE at t=0.782 s; cfg80211 independently counted five
  inform_bss and one scan_done. Exact sampler/scan processes exited.
- **Retraction:** earlier register dumps were attributed to Oops, process death
  and pkill. Source proves the matching lines are `do_ni_syscall` returning ENOSYS
  for ARM clock_gettime64 (403)/statx (397); the pre-reboot log had 170/38 such
  messages and no Internal error/Kernel panic/Unable to handle kernel markers.
- **Qualification:** no CONNECT in this step. Existing hostapd BSSID and interface
  MAC disagreed; neither matched the historical hardcoded target. Re-qualify the
  AP before using log absence as air evidence. Hardware/MCU-only conclusions
  below are historical and unproven; the owner reports working stock Wi-Fi.
- **Rollback:** RAM-only boot of preserved hw9; no partition flash/write.
- **Details:** [approved reboot receipt](docs/approved-ram-reboot-20261202.md).

---

## 2026-12-01 (stock Bluetooth brings the controller to HCI-ready)

- **Change:** enabled Bluetooth on the recovered stock Android boot
  (`service call bluetooth_manager 6`); no pairing, no scanning, no config edits.
- **Evidence:** `slsi_sm_bt_service_start` from `hci_thread` with
  `using stack supplied Bluetooth address`; userspace chain
  `start_up -> event_finish_startup -> firmware_config_callback -> do_postload ->
  event_postload -> sco_config_callback postload finished`; `dumpsys
  bluetooth_manager` reports `state: STATE_ON`, address `22:22:F5:CA:0C:8C`,
  name `FiiO M6`, 0 bonded devices, GATT/HFP/A2DP/AVRCP/MAP/HID loaded.
- **Non-fatal driver warnings:** `bt.hcf` absent under
  `/system/etc/wifi/mx140/conf/bluetooth/`; `/efs/bluetooth/bt_addr` open fails `-13`;
  SELinux permissive denials for `scsc_h4_0` and `bluetooth_address`.
- **Meaning for the RAM image:** the radio and vendor stack can bring the
  controller up, so the missing piece in RAM Linux is the HCI stack itself
  (kernel registers no HCI/L2CAP/SCO protocols). Either a `CONFIG_BT` kernel or a
  self-contained userspace stack over `/dev/scsc_h4_0` is required; stock
  `bluetooth.default.so` is now proven loadable there.
- **State:** no partition write, no bond created, Bluetooth left enabled on the
  stock boot.

---

## 2026-12-01 (historical Wi-Fi fault comparison — causal conclusion withdrawn)

**Correction:** this was not a successful stock connection control. It does not
exclude RAM/userspace initialization or prove a hardware defect. The owner reports
Wi-Fi working in stock Android. See the 2026-12-02 receipt above.

- **Unexpected recovery:** while cleaning a stale supplicant control socket the RAM
  session dropped; the device came back as genuine **Android 1.0.4** (release 7.0,
  `sys.boot_completed=1`, Magisk uid 0, boot_id `5712cead-96ca-41e2-b0ad-f4893f079afb`).
  Cause of the drop is not established; no partition write occurred at any point.
- **Verified supplicant behaviour in RAM Linux before the drop:** the vendor
  `wpa_supplicant` only starts when a config is passed with `-c` (`-C` alone
  prints usage and exits); it drops to uid 1010 and needs that uid to own both the
  config and the control directory, otherwise it exits silently. With those fixed
  it ran, auto-selected driver `nl80211`, opened `nl80211`/`AF_PACKET` sockets on
  `wlan0`, bound the control socket — and then exited `EADDRINUSE` because the ctrl
  directory was served by a dead process. The `wpa-command` helper hardcodes
  `/var/run/wpa_supplicant/wlan0` and ignores `-p`, so it cannot talk to a custom
  control directory.
- **The decisive control:** stock Android logs `FAULT_IND 0x801A` (arg 3 x8, arg 2 x3),
  `slsi_rx_connect_ind: Connect failed. FAPI code:32780` x4 and
  `slsi_mib_decode_get_list: Could not find psid:2200`; the firmware-load retries
  (`-11` then `-2`) are only the pre-mount filesystem race. `localmib.hcf` does not
  exist on this unit in Android either.
- **Outcome:** Wi-Fi association fails identically in stock Android and RAM Linux →
  not a userspace/MIB/framework problem. Remaining candidates are unit/RF level
  (PHY calibration, antenna path, failing module). Wi-Fi status on this unit is now
  "hardware-side fault, reproduce on stock Android first".

---

## 2026-12-01 (analog output proven audible; measurement error corrected)

- **Correction:** the earlier "headphones silent" conclusion was wrong. The Brio
  mic has a master volume capped at 1.00/1.50 — effectively muted. Raised to 1.50,
  the host analog speaker control tone measured 61,975 vs 18,095 silence (ratio 3.4).
  Separately the headphones sat on the desk at room distance; at that range the M6
  produced nothing above the floor (ratio 0.56).
- **Measurement:** with a headphone cup against the camera housing and the default
  mixer (`DMIX_OUT`, Master 80/80, `DAC_AMP_POWER__ On`), the transferred 1 kHz
  fixture (SHA-256 verified on device) measured peaks 39,740-67,493 at 1 kHz against
  a 500-15,000 floor — up to 5x. PCM ran to completion, aplay exit 0, 14 s file.
- **Level causality:** `Master Playback Volume` is 0.5 dB/step from -127.5 dB, so
  RAM's 80 = -87.5 dB against Android's 134 = -60.5 dB. The output is quiet by
  setting, not broken. A multi-channel `cset 134,134` during playback stored
  `134,80` and reverted after stop: only channel 0 is written while streaming —
  change one channel per write and re-read.
- **Still open:** loudness parity with Android (validated two-channel write path),
  `AudioMixer CH1 DOUT Select` / `CH1 Mixer En` (Android idle uses AIF4IN / On),
  and a second fresh-boot repetition. Wi-Fi and Bluetooth audio are unchanged.
- **State:** no partition write, no kernel rebuild, no mixer value left modified
  (idle 80,80; route 0 = DMIX_OUT; amp On), no aplay/amixer survivors, same RAM boot.
  Numbers: `docs/analog-output-measurements.md`.

---

## 2026-12-01 (stock Bluetooth HAL load gate, without Android framework)

- **Change:** added a bounded preload that only dlopens the declared stock HAL,
  resolves `HMI`, and exits; no HAL open/init/enable/profile callback. Real native
  fixtures cover load success, absent library/symbol and a blocked ELF constructor.
  Observed RED before implementation and for the missing deadline, then GREEN.
- **Actual M6:** SHA-verified 47-file stock dependency closure; staged 49 files /
  13,909,381 bytes in `/run/m6-bt`, using copied Bionic toybox/linker and a small
  ARM32 soft-float-ABI preload. No SDK installation or kernel rebuild.
- **Result:** `M6_BT_HAL_HMI_OK_CALLBACKS_NOT_CALLED`, exit 0, empty stderr.
  ELF constructors did run. The 106-line trace recorded zero radio/EFS opens,
  writable opens or network syscalls. Probe processes exited; same RAM boot at
  1952.36 s and system `ro,norecovery,nosuid,nodev,noexec` verified independently.
- **Regression:** published-tree clean venv, no PYTHONPATH: 34 M6 + 1 WPA +
  10 diagnostics = 45 passing tests, zero skips. Native HAL-probe test contains
  four real-library subcases. No vendor binaries, private traces or keys published.
- **Boundary:** this is loadability, not callback ABI or working A2DP. Standard
  HCI/L2CAP/SCO protocols are not registered in this running kernel; exact kernel
  CONFIG_BT remains unconfirmed. Stock userspace reuse is now a tested candidate
  instead of assuming a new stack/kernel is mandatory. Wi-Fi and analog sound
  remain unverified at their end-to-end gates.
- **State/rollback:** no radio enable, partition flash, calibration write or
  persistent change. Temporary runtime files remain only in `/run`; no probe
  process survives. Method: `diag/BT-HAL-LOAD.md`; receipt:
  `diag/evidence/bt-vendor-hal-load.json`.

---

## 2026-12-01 (fresh hw9 after the codec-wedge episode)

- **Recovery observation:** actual Android 1.0.4 was found boot-complete with
  boot UUID `7bfb324c-dc73-4895-88d4-9495a91d4d90`, different from the stuck
  RAM boot. This does not establish which preceding action caused recovery.
  Saved stock mixer settings without modifying them: Master `134 134`,
  `DAC_AMP_POWER__ On`, `DAC_AMP_POWER_TEST Off`.
- **Verified route:** issued one `adb -s 0000048df47627d4 reboot fastboot`
  from that Android session and required actual fastboot enumeration.
  Hash-verified the unchanged hw9 image, then used only `fastboot stage` and
  `fastboot boot`. Fresh RAM boot UUID is `27e56af2-d46c-428d-840b-2c243d8a18eb`.
  No partition flash, recovery-menu action, codec unbind/rebind or manual GPIO write.
- **Session:** independently exported/pinned the new SSH key via ADB; forward
  and Dropbear listener are loopback-only. Accepted the guard. Separate readback
  found BusyBox PID 1, the same UUID at 299.16 s and system `ro,norecovery`.
- **Probe correction:** idle `amixer info` printed card/62 controls then failed
  mixer load with ENXIO; raw `controls` still succeeded. During playback the
  actual Master/mute/power getters worked. A returning ENXIO is not the earlier
  D-state control-lock wedge. tinyalsa index 47 and ALSA numid 47 identify
  different controls; subsequently discovered numids from names in this boot.
- **Unmodified audio baseline:** SSH-stdin transfer, device/host SHA-256 and
  length verification; 14 s/48 kHz/S16_LE stereo pilot, -18.0615 dBFS peak.
  PCM OPEN -> RUNNING, hw_ptr 0 -> 42000, aplay exit 0. Master `80,80`, left/right
  mute off, amp-test off. No mixer writes; exact test process exited, no aplay
  remained. FLL errors in this run were logged during shutdown, not startup.
- **Outcome:** control/PCM test baseline recovered; physical headphone output
  still awaits listener confirmation. Wi-Fi association and Bluetooth audio
  were not retested or promoted to PASS. Sanitized receipt:
  `diag/evidence/clean-hw9-headphone-baseline.json`. Raw logs, keys and fixtures
  remain private/local. No partition changes; accepted RAM session retained,
  with no speculative remote reboot issued from it.

---

## 2026-12-01 (verified fastboot reason and controlled Bluetooth RF discovery)

- **Entry correction:** after the user-selected recovery bootloader action
  returned to Android, traced `drivers/soc/samsung/exynos-reboot.c`:
  `fastboot` selects `0xFC`, whereas `bootloader` selects `0xFE`. One
  `adb -s 0000048df47627d4 reboot fastboot` actually enumerated fastboot;
  a non-writing boot of the unchanged hw9 image then reached RAM Linux.
  Recovery/bootloader guessing is superseded by this verified entry path.
- **Protected stock baseline:** rooted Android 1.0.4 already logged
  `FAULT_IND PHY 0x801A arg 3` and `FAPI 32780` without a Wi-Fi-setting change
  in this observation. It is not a successful stock control and does not prove
  a hardware, calibration or AP cause. Partition SHA-256 values computed on
  the device with existing Termux coreutils matched ordinary ADB pulls of the
  same-unit backups. Kernel and DTB hw9 inputs are exact installed prefixes;
  the installed Magisk ramdisk differs from the signed-OTA input as expected.
- **Binary-read pitfall:** this MagiskSU allocates a newline-translating PTY.
  A non-secret byte probe expected `000a0d0aff` but root exec-out returned
  `000d0a0d0d0aff`. Invalid raw partition captures were quarantined and never
  used for a mismatch conclusion. Ordinary ADB-sync transfers with independent
  device/host SHA-256 were used instead; no partition data was changed.
- **Fresh RAM evidence:** ADB became visible before the SSH public-key file.
  Waited for the key, pinned it independently over ADB, used a localhost-only
  forward, and accepted the guard. Same boot UUID remained reachable beyond
  the deadline. Stock system was `ro,norecovery`; no Android framework ran.
  `universal7270-largo` is the card in both environments; `es9018-audio` is a
  driver prefix, not evidence of a different DTB/card.
- **HCI repeated:** unchanged read-only probe returned matched Command
  Complete for `0x1001` and `0x1009`, status 0, 8/6 return bytes, with this
  unit's factory BD_ADDR. Closed the device and verified service stop.
- **New explicit Inquiry mode:** RED test rejected the missing CLI mode;
  implementation then passed nine real-PTY tests. Default invocation remains
  two read-only queries. Optional `inquiry` adds only one 5.12-second GIAC
  Inquiry; no Reset, vendor command, identity/calibration write or pairing.
- **Actual RF result:** temporarily made the powered host adapter discoverable,
  then verified M6 Command Status 0, one known-host response and Inquiry
  Complete 0. No new PHY faults. Probe exited, driver service stopped, no
  probe survived; host discoverability/timeout matched their prior values.
  This is Bluetooth RF discovery PASS, not pairing/A2DP or analog sound PASS.
- **Regression:** fresh isolated Python environment, no PYTHONPATH override,
  34 M6 + 1 WPA + 9 H4 = 44 passing tests, zero skips. Vendor inputs, LVGL,
  private profiles/keys and captures remain outside the published tree.
- **Evidence:** `diag/evidence/{fastboot-reason-entry-summary,
  stock-android-radio-reference,h4-second-boot-summary,h4-inquiry-summary,
  inquiry-published-test-results}.json`; method: `diag/BT-INQUIRY.md`.
- **Rollback/current state:** all radio probe processes closed; host temporary
  properties restored and read back. M6 remains in accepted hw9 RAM Linux.
  No kernel rebuild, partition flash, wipe or permanent radio configuration
  change. Physical audio positive control, successful cold stock Wi-Fi,
  pairing and Bluetooth audio profiles remain open.

---

## 2026-12-01 (approved recovery entry: physical-screen gate)

- After publishing hw9 source/tests/evidence in `8c0d3d1`, read back all 17
  changed files through GitHub; worktree clean. The clean test environment passed
  39 offline tests without skips. This is not full firmware acceptance.
- Reconfirmed stock Android 1.0.4, boot complete, shell UID 2000, no fastboot;
  host Ethernet route and managed Wi-Fi restored, no test namespace/forward.
- User explicitly approved recovery entry only and confirmed physical access.
  No permission for installation, wipe or partition changes was requested or used.
- Manufacturer recovery-from-freeze reference was checked before the mode change:
  https://www.fiio.com/newsinfo/139036.html specifies Power + Play around 10 s.
  This is a physical fallback, not an action executed remotely.
- Executed only `adb -s 0000048df47627d4 reboot recovery`, exit 0. Fifteen bounded
  observations from 10:41:46Z through 10:42:16Z found no ADB or fastboot target;
  recognized Samsung/Google USB identifiers were absent from the final inventory.
  Exit 0 proves the reboot request, not successful recovery/fastboot entry.
- Current physical screen/boot mode is unknown. No menu selection, installation,
  wipe, repeated reboot, raw framebuffer read or flash was attempted. Need a
  photo of the device screen before selecting a safe return/bootloader item.
- Sanitized transport observations: `diag/evidence/recovery-entry-summary.json`.
  Full host USB inventory stays in private local evidence, not the public repo.

## 2026-12-01 (published-tree verification completed)

- Reproduced the previous published-tree failure: its clock-compatibility test
  compiled `m6_decon.c` without the existing LVGL dependency. The real stock HCF
  fixture was also absent, so its identity test skipped. No hardware conclusion
  follows from either test-environment failure.
- Supplied unmodified pinned LVGL v9.5.0 (`85aa60d18b3d5e5588d7b247abf90198f07c8a63`)
  from the existing local upstream cache and this unit's previously audited stock
  HCF fixture. Added `/boot-inputs/` to root ignore rules before copying it;
  both dependency/fixture paths were independently checked as ignored.
- Published-tree checks now pass: 34 M6 tests, 1 WPA test, 4 native H4 tests,
  zero skips. Shell syntax checks pass. No production-code workaround, test
  disabling, synthetic vendor fixture or new dependency was needed.
- Added exact prerequisites and commands to README; actual result receipt is
  `diag/evidence/hw9-published-test-results.json`. This does not claim a full
  player build, repeat hardware pass or a fix for the PHY/audio blockers.
- A clean virtual environment exposed additional undeclared Python prerequisites
  previously supplied by the working host: FDT, Unicorn/Keystone, cryptography
  and ASN.1 packages. Added only those existing imports, pinned to the working
  versions in `requirements-m6-tests.txt`, and repeated all checks in the clean
  environment without a PYTHONPATH override.
- Corrected the plan commit reference from a previously recorded wrong SHA to
  the actual remote `967d324`, read back through GitHub.
- Device remains on stock Android with ADB; fastboot is absent. No new reboot,
  recovery entry, flash, codec, GPIO or radio change in this verification phase.

## 2026-12-01 (hw9: real WPA permission fix; first Bluetooth HCI PASS)

- **Bluetooth HCI transport PASS, one fresh hw8 boot only:** static bounded
  `diag/h4-probe.c` sent Read Local Version (0x1001) then Read BD_ADDR (0x1009).
  Both matched Command Complete events returned status 0, respectively 8 and 6
  return bytes. BD_ADDR matched this unit's EFS; actual address is not published.
  Kernel logged `scsc_bt_release` and `scsc_bt_service_stop` after close; no probe
  remained. No Reset/vendor writes/inquiry/pairing were issued. This is not an
  RF-discovery, pairing or profile PASS. Four native PTY regression tests passed.
- **WPA startup defect reproduced and fixed:** fresh hw8 `-v` worked but daemon
  startup exited 255. `strace` on an empty, non-secret profile showed
  `setresuid(1010,1010,1010)` before `open(...wpa.conf) = -1 EACCES`.
  Protected state/profile ownership must be AID_WIFI, not root. A live correction
  produced PONG and UID/GID 1010. hw9 now stages protected 1010-owned state/control
  dirs and `/etc/m6-wifi.sh`, which fixes profile ownership, refuses duplicate
  starts and waits for PONG. No profile or PSK is included in the image.
- **hw9 fresh boot verified:** guard accepted after ADB-derived strict SSH pin;
  the kernel boot UUID was recorded. Image SHA-256
  `cbc52f5b95b0bcf98750d0f0337848b4f1a75ba40a64824302523304c2ef2810`.
  Tests: 34 M6 tests including 20 boot tests, WPA test 1, native H4 tests 4;
  no skips in the fixture-equipped source-tree runs. Do not sum overlapping suites.
- **First AP trial invalid:** NM/shared AP + monitor did not retain a proven
  AP channel/state; root-owned WPA config could not start. No network verdict.
- **Controlled trial:** a fresh hw9 boot, isolated hostapd namespace, channel 1,
  WPA2/CCMP/PMF-off, namespace forwarding disabled, private random temporary PSK.
  The packaged helper produced `M6_WPA_READY`/PONG. M6 saw the exact test BSSID
  at 2412 MHz/-22 dBm before enabling network 0. At uptime 164.78 seconds the
  first connect attempt raised PHY fault 0x801A/arg3; stopped immediately.
  AP stayed on channel 1. No association/four-way/DHCP/gateway PASS.
- **RF evidence limit:** synchronized capture contained only six other probe
  requests, no target/EAPOL frames. No independent known-good client positive
  control existed, so neither no-TX nor the AP's interoperability is proved.
- **Cleanup verified:** exact supplicant stopped, test PSK removed, hostapd,
  dnsmasq and capture processes ended, monitor and namespace removed, physical
  Wi-Fi PHY returned, prior home connection restored, Ethernet route preserved.
- **High consultation:** UI read-back showed High, actual consultant commit
  `967d324` added only `plans/2026-12-01-round3.md`; fetched and read it back.
  Applied its bounded HCI queries and fresh-boot/isolated AP/fault stop gates.
- **Stock reference attempted:** normal `fastboot reboot` booted stock Android
  1.0.4/7.0 with framework ready. Same stock MIB hash as RAM. Saved network was
  unsuitable, so stock link was SCANNING/DISCONNECTED: not a Wi-Fi positive
  control. Fresh uniquely named UI dumps remained behind keyguard; compositor
  capture was black even after framework state became Awake/ON. This is not
  physical screen evidence. No test network was added and no credentials changed.
- **Current stop gate:** `adb reboot bootloader` returned to normal Android;
  bounded subsequent fastboot queries were empty. Need authorized recovery-menu
  entry or physical fastboot entry before another RAM boot. Device currently on
  stock Android with ADB, not hw9. No kernel/ramdisk/dtb writes or format occurred.
- **Audio:** no synchronized, positive-controlled headphone measurement in this
  phase. Need physical test-rig confirmation and stock positive baseline before
  more route/clock/codec changes. No analog fix claimed.

## 2026-12-01 (hw8: recovery harness and corrected evidence)

This entry supersedes earlier path/causality claims; older entries remain as history.

- **Guard:** source requests a reboot after 120 seconds unless a verified SSH
  session writes `/run/m6-boot-accepted`. Accepted hw7 session survived beyond
  500 seconds with the same kernel boot UUID. Repeated prior fastboot returns
  are not evidence of a load-induced USB defect.
- **MIB:** traced `mgt.c:631-634` into `mx140_file.c:120-130`. Actual input is
  `/system/etc/wifi/mx140/conf/wlan/wlan.hcf`, already present on read-only stock
  system; SHA-256 is `91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342`.
  Removed flat `/system/etc/wifi/wlan.hcf` overlay. `platform.txt` is used for
  a printed platform ID (`mgt.c`), not proof of missing RF calibration.
- **RAM lifecycle:** mount `/run` and `/tmp` before staging files. Old Wi-Fi
  factory MAC copy was independently equal to this unit's EFS source, so a bad
  Wi-Fi MAC is not established by the mount-order finding.
- **WPA:** package local ARM32 vendor libraries, loader, supplicant and static
  control helpers into `/opt/m6-wpa`, stage them to `/run/m6-wpa` on every boot.
  The packer rejects profiles, symlinks and non-ARM ELF; no PSK is bundled.
- **Bluetooth:** node missing from `/dev` despite existing `scsc_h4_0` sysfs
  class. Create it from `dev_t` (observed 246:0) and copy only this unit's own
  EFS Bluetooth address into `/efs/bluetooth/bt_addr` in RAM. HCI/RF/pairing not
  tested yet at this checkpoint; no Bluetooth success claimed.
- **Offline:** four regression tests failed before changes; then boot suite
  19/19, M6-pattern suite 33/33 (includes boot suite), WPA suite 1/1; no skips.
- **Fresh hw8 boot:** strict SSH pin taken from a fresh successful ADB pull,
  PID 1/image/cmdline checked, guard accepted at 34.51 s uptime. Runtime present
  without manual restaging; packaged/staged supplicant SHA-256 both
  `8a0ea67f5542c8915582e0e697293f73b835477e5e5d8170cdbe757456be3c5b`.
  MIB payload 2340 bytes loads; Bluetooth device node and own address are present.
- **Image:** RAM adapter SHA-256
  `09a1250c5d11ed7695462f8dbf1280cf3a5bb6dd93a2aa1bf8867030fa19dc75`.
- **PCAP reanalysis:** parsed radiotap + 802.11 address fields directly: old
  capture has 393 packets (332 beacons, 45 probe requests, 16 probe responses),
  zero frames mentioning the target address. Capture overlap with an actual
  connect attempt and a positive RF capture control were not proved; do not
  extrapolate to "M6 never transmits". Counts are not EAPOL/association proof.
- **Audio corrections:** one early test had no fixture and PCM stayed closed.
  Two valid tests reached RUNNING and changed 07/40, but 00/0e differed across
  boots. Line 41 was register 0x28, not 0x2a. Zero amp-named gate count and a
  nominal DAC lock bit do not prove either analog amplifier power or sample data.
  The microphone recording was not proven synchronized; physical output remains
  unverified, not conclusively disproved by that recording.
- **Rollback:** boot preserved hw7 RAM adapter or reboot to stock. No partition
  flashing, formatting, kernel rebuild or cross-unit calibration/IDs.

## 2026-12-01 (update 3)

### Audio

| Change | Evidence | Outcome | Reverted |
|---|---|---|---|
| Live codec registers via regmap `cache_bypass=1` | idle `07:83 0e:8a 40:42`; streaming `07:80 40:41` | chip answers real I2C reads and changes with stream state | no change made |
| Raw `/dev/i2c-4` probe to 0x48 | `ENXIO` on every register while regmap works | bus owned by driver; raw probes must go through regmap | none |
| `out_sel=1` written before first PCM open | dmesg still `OUT MUX Enable AM_OUT`, `line_flags == 0` | debug attribute does not take part in mux selection | `out_sel=0` |
| Stock `media-headset` path (DAC_AMP_POWER_TEST On, route-ap, mute off) | mic recording | no audible tone | controls restored |

Note: earlier this session an earlier `0e:8a -> 09` transition was observed while
a stream was active; the later careful run (bypass enabled) shows `0e` stable at
`8a` and only `07` and `40` moving. The `09` reading is not reproduced.

### Wi-Fi

| Change | Evidence | Outcome | Reverted |
|---|---|---|---|
| Stage stock `wlan.hcf` via bind-mounted rootfs | `Loading MIB into shared memory, size (2340)`, `MLME 13.2`, `HW 0xA102` | MIB loads; association still rejected | bind mount kept for the session |
| Restart supplicant | `Connect failed. FAPI code:32780` every attempt, `FAULT_IND id 0x801A arg 3` | firmware-side rejection | daemon restarted |
| Raise `slsi_dbg_lvl_all` | no new detail | not useful at this level | restored |

Missing per the driver's own log: `mx140/conf/wlan/platform.txt`,
`conf/wlan/localmib.hcf`, `conf/wlan/mac.txt` — none ship in the OTA.

## 2026-12-01 (update 2)

- `scsc_mx` MIB path confirmed; `wlan.hcf` absent from the mounted image.
- EFS MAC pickup confirmed (`/efs/wifi/.mac.info` → `40:ED:98:11:11:57`).
- Ruled out: MAC change, BSSID pinning, `SET country`, daemon restart, link down/up.

## 2026-12-01 (update 1)

- Audio ruled out: Master volume 80..255, `DAC_AMP_POWER_TEST`, `AudioMixer CH1`
  (Mixer En + `DOUT Select AIF4IN`), `h2w`, `hw:0,1`, `out_sel`.
- `aplay` exits 0 and PCM reaches RUNNING; nothing audible.
- Measured with a USB webcam mic and a three-tone pilot; ordered detection never fired.

## 2026-12-01 — Wi-Fi premise corrected

Owner confirms **Wi-Fi works normally in Android on this unit**. That falsifies the
earlier "unit-level hardware defect" conclusion derived from `FAULT_IND 0x801A`
lines shared with stock Android. Bluetooth and analog audio are now proven working
(A2DP to a speaker audible, 3.5 mm audible at Master 134 = Android parity).

## 2026-12-02 — Wi-Fi: наблюдатель исправлен, скан завершается, но BSS ноль

Дефект пробника (атрибуты SCAN_SSIDS=7/KEY_DATA, SCAN_FREQUENCIES=118, нет подписки на
multicast scan) подтверждён по `include/uapi/linux/nl80211.h`: реальные значения 45 и 44,
группа `scan` id=3. Исправленный `wscan_full.c` показывает штатное завершение:
`EVT TRIGGER_SCAN` -> `ACK err=0` -> `EVT NEW_SCAN_RESULTS`, `total events=2`.
`GET_SCAN` сразу после: `DONE, bss=0`.

То есть гипотеза H2 плана `plans/2026-12-02-wifi-association.md` подтверждена измерением:
скан доходит до конца и возвращает ноль BSS. Все прежние выводы «скан висит/не доходит до
драйвера/прошивка мертва» — артефакты наблюдателя и отозваны.

Следующее по плану: получить `MLME_ADD_SCAN_CFM`/`MLME_SCAN_IND` через hip4 sampler.
Sampler включён (`hip4_sampler_enable=Y`), узлы `/sys/devices/virtual/hip4_sampler/*` и
char-устройство 244:0 существуют, но чтение отдаёт 0 байт — нужен правильный reader
(проверить, не требует ли sampler `hip4_sampler_start_stop_q`/`bot` активации).
