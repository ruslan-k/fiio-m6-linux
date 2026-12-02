# Android in-place probe 13: SError persists without replacing root

## Question and scope

Probe 11 replaced the initial root with a new tmpfs before Android/Magisk init.
Probe 13 tests whether retaining the original RAM root prevents the failure.
One RAM boot only; no kernel rebuild or boot-partition writes.

The diagnostic Android compile mode now validates that `/` is RAM-backed,
renames its running `/init` to avoid overwriting an executing inode, restores
the same device-backup archive directly into `/`, and execs the restored init.
There is no new tmpfs, root move or chroot in this branch. The independent
120-second reboot watchdog and archive/error checks remain. The default
non-Android diagnostic binary rebuilds **byte-identically to probe 09**.

This is a diagnostic change, not the accepted production bootstrap. The
preserved archive is Magisk-patched device data, not a pristine factory archive.
Android/Magisk can perform their usual persistent startup writes; the full
experiment is not claimed to be all-filesystems-read-only.

## Checks before hardware

- Host PID-1 fixture requires an original-root-only marker to remain accessible.
  A writable private RAM `/init` is copied using `bwrap --file`; binding the
  running executable read-only would make the rename test invalid. Host `/usr`
  remains read-only, and the fixture never gets host reboot capability.
- Corrupt archive and missing init.rc both park before Android handoff.
- **53 tests pass, zero skipped.** The ARM32 static payload builds with warnings
  as errors, and the actual transport passes relocation emulation.
- The backed and live Android init are also ELF32/EM_ARM; no ELF-width mismatch
  was found. An attempted static host fixture could not link with the host's
  installed libraries; the working fixture uses existing dynamic host libraries.

## Actual M6 result: FAIL

Recorded kernel markers:

```text
13.668525  M6_BOOTSTRAP_ANDROID_RESTORE_IN_PLACE
14.545211  M6_BOOTSTRAP_STOCK_UNPACK_OK
14.589074  M6_BOOTSTRAP_HANDOFF_ANDROID
14.592682  magiskinit: RootFSInit
15.689010  ueventd started!
26.886048  Error handler 0xbf000000 (SError), interrupted iptables/CPU1
26.886433  Synchronous Abort 0x86000005
26.906763  Kernel panic - not syncing: Fatal exception
```

ADB appeared at host elapsed 26.44 seconds. The observed RAM boot UUID was
`38797d2c-da3e-4d0b-af31-0767fe84d840`, but `sys.boot_completed` was empty. It was
never counted as a PASS. USB disappeared again and fastboot returned at 48.40 s,
before the watchdog deadline; there is no watchdog-return marker in this log.
Do not attribute that recovery to the watchdog.

The host then issued `fastboot reboot`. Normal Android 1.0.4 completed startup
with boot UUID `ed3069c4-4be2-49cf-99a3-47da491ea1ff`; privileged cmdline readback
has no ramdiag flag. No physical recovery was requested. Stop further trials
of this image after the reproduced panic.

## Conclusion

Keeping the initial RAM root is insufficient to prevent the observed SError.
The tmpfs/root-move transition alone does not explain the crash. This does not
prove a netfilter bug, defective hardware or a particular faulting peripheral.
The SError source remains unresolved and internal flashing remains blocked.

[Build, device events, selected pstore markers and syndrome report](compasos-android-inplace-13.json).
Transport SHA-256: `bdb8ff41d10d12b5bcc5191abd3bf59a1585f71389eb7f4824829a4cdadc4b78`.
The uImage is 3,509,205 bytes; this fit is not hardware fallback acceptance.
