# Android handoff probes 10–11: nosuid blocker isolated, fallback NOT accepted

Follow-up [offline gate 12](compasos-serror-offline-12.md) finds earlier SError
records on CPU0/getprop and CPU1/iptables before the NULL-PC report. Do not
interpret the latter process or PC as the established source of the crash.

## Scope

Two bounded RAM tests used the same device-backup archive and kernel. No boot
partition was written and no kernel rebuilt. The C probe's Android-only compile
mode execs `/init` in the unpacked root rather than the diagnostic executable.
Its watchdog interval is 120 seconds. Default diagnostic mode and CompasOS
sandbox protections are not changed.

Host tests: **49 passed, zero skipped**. The Android-init host fixture now
requires PID 1 and a root mount without ST_NOSUID; it failed before the mount
flag fix and passes afterward. It is a synthetic fixture, not Android itself.

## Probe 10 — tmpfs with MS_NOSUID

Hardware logs confirm unpacking and `M6_BOOTSTRAP_HANDOFF_ANDROID`, then Android
first/second-stage init, but repeated `cannot execve('/sbin/ueventd'): Permission
denied`. No ADB session or completed RAM Android boot was observed. The
watchdog requested fastboot at kernel time 133.632617; host restored normal
Android 1.0.4, boot UUID `0b56a665-0bb4-48a3-81d3-2ed61d8326f9`.

Kernel source `security/selinux/hooks.c:2170–2202` explicitly rejects unbounded
SELinux credential transitions under nosuid with EACCES. This check is not a
generic permissive-mode AVC denial. The backed Android's ordinary root mount
does not have nosuid.

## Probe 11 — Android tmpfs flags changed to 0

Only the Android-probe root flags changed; the ordinary diagnostic root retains
MS_NOSUID. On M6 `ueventd started!` appeared at 16.549899 and coldboot completed.
ADB appeared at host elapsed 25.43 seconds. This isolates the previous exec
permission blocker; it does NOT establish full Android boot.

At kernel time **27.831519**, the log records `Kernel panic - not syncing: Fatal
exception`, after a real Kernel BUG/Oops with PC=0/LR=0 in process `iptables`.
The process name is not enough to assign a netfilter root cause. Earlier
userspace syscall register dumps are not being counted as panics.

The kernel restarted into the normal internal Android before the 120-second
userspace watchdog deadline. The recovered device reports:

- `sys.boot_completed=1`, build `1.0.4`;
- boot UUID `1912c7d8-9527-4e52-85f9-313aea6d9d06`;
- no `m6.boot=ramdiag` in privileged cmdline readback;
- `rootfs / rootfs ro,...`, not the RAM probe's tmpfs root.

Therefore this completed Android is **post-panic recovery**, not a successful
RAM Android fallback. Stop further device retries after this panic. Preserve
pstore privately and investigate offline before changing another variable.

## Acceptance-monitor correction

The monitoring command combined getprop with a non-root `/proc/cmdline` read.
That read was denied and made the entire shell command nonzero, masking earlier
property output. Do not use that command's exit status as boot-completion
proof. Read boot properties and privileged identity independently, and require
both the probe's unique boot identity/cmdline and completion from the same boot.
In this run full RAM Android completion was NOT established.

## Archive-origin correction

The saved device ramdisk is **Magisk-patched**, not a pristine vendor image.
Its 378,264-byte `/init` identifies itself as `magiskinit`, restores the original
init and injects Magisk services. The normal live Android `/init` after this is
810,720 bytes. Previous references to a byte-identical *vendor* init were too
strong: byte identity holds to the device backup only. Keep the backup intact;
do not remove Magisk or substitute another unit's files to force a result.

The adapter's raw kernel is byte-identical to the corresponding prefix of the
backed-up native kernel partition (SHA-256 `b52f28ea…`); identical version strings
alone were not used as proof. The panic cause remains unknown.

[Sanitized receipts and selected markers](compasos-android-handoff-10-11.json).
No Android fallback PASS or internal-flash readiness is claimed. Android/Magisk
startup can perform normal internal writes; the experiment is not described as
an all-filesystems-read-only run.
