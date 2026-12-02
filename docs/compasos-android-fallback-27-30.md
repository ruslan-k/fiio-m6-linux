# Carrier error → automatic Android restore, probes 27–30

## Result

Two negative hardware cases now automatically restore the complete device-backup
Android initramfs and reach Android 1.0.4 `sys.boot_completed=1`. The positive
control still runs CompasOS from internal cache. All probes are **RAM-only**;
there were zero flash commands. These are pre-handoff fallback tests, not native
installed-firmware or all-functions acceptance.

## Minimal implementation

- Reuse `m6-bootstrap-diag.c` compiled with its existing Android-handoff mode as
  `/android-init`; do not introduce another implementation of stock restoration.
- Android-handoff mode ignores the CompasOS selection token because it always
  restores the supplied stock archive. The default diagnostic binary remains
  byte-identical to the previous version under the same compiler/flags.
- Carrier error paths detach `/newroot`, `/mnt`, `/sys`, `/dev`, `/proc` before
  executing the helper as PID 1. The helper validates RAM root, renames the old
  init before extraction, checks `init.rc`, restores in place and execs stock init.
- Both 120-second probe watchdogs remain active. A failed fallback still has a
  bounded route to fastboot when kernel/userspace scheduling remains functional.
- The packager explicitly accepts `--android-fallback-init` with `--carrier-init`
  and checks all executable payloads with the existing static ARM32 validator.

## Actual hardware cases

### 28: reject command-line selection before touching carrier

The manifest retains the actual rootfs hash; the command line requests a different
hash. `STOP_NO_DIGEST` → `FALLBACK_ANDROID` → `STOCK_UNPACK_OK` → `HANDOFF_ANDROID`.
Android boot completed, root identity and kernel tag `m6.bootstrap=28` were checked
in that same boot UUID `46476ff1-9422-404e-8d68-6621baae107f`.

Probe 27 already logged the Android handoff, but its observer incorrectly read
`/proc/cmdline` without privilege. On this stock build that fails with Permission
denied. Thus 27's completion was not established; it was repeated as 28 with
privileged cmdline reads and failed-query recording. This was an observer failure,
not evidence that Android startup failed.

### 29: reject rootfs checksum after mounting carrier

The command line and injected manifest both request an intentionally wrong hash;
the actual carrier file is **unchanged**. Carrier mounts read-only/noload at
13.597976 kernel seconds, checksum validation fails at 14.815059, Android handoff
occurs at 16.808222. Android boot completes in UUID
`ffaf511f-0b59-4723-a46b-d5387077c303`, with root identity and kernel tag 29.
Importantly, Android mounts its own `/cache` ext4 **read-write**: the previous
read-only carrier mount is not retained. A namespace regression first reproduced
retained carrier/newroot mounts and then passed after both were detached.

### 30: positive control with fallback helper included

Real pinned hash, same new carrier/helper code. Unpack completes 19.570910,
carrier releases 19.662787, CompasOS handoff 19.758286. Pinned SSH confirms UUID
`7b4ef666-84d9-44ba-9531-fc0f2b966b61`, the root-verification marker and a live
player with zero Inh/Prm/Eff/Bnd caps.

Read-back of all 5,242,880 bytes of installed `mmcblk0p28` matches the pre-install
backup SHA-256 `df64444ec89a10a743583ac911b288699e402463d2d81148ab48f978154d447d`.
Its watchdog returns to fastboot at 133.335321; host fastboot reboot restores the
original installed Android, completed UUID `415072e1-935e-4ff2-ae71-5ccb31f229d7`.

## Verification and remaining gate

66 tests pass, zero skipped: actual namespace PID-1 restore/exec, stale-mount
rejection, corrupt/missing archive paths, protected early child rejection,
watchdog coverage, late carrier appearance and token boundaries. All new hardware
images pass actual-image relocation emulation. The helper is 32-bit ARM static ELF;
CRC/uImage size and default diagnostic preservation are checked before boot.

No permanent startup is claimed. Native command-line compatibility, a non-expiring
healthy-boot watchdog policy, old-root reclamation and late/independent recovery
remain open. Wi-Fi/BT, physical display/input, audible playback, library and USB
Storage acceptance in CompasOS remain open; earlier USB Storage exit 127 is not
silently reclassified as fixed.

[Machine-readable receipt](compasos-android-fallback-27-30.json).
