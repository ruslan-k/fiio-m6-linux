# Recovery 23: Android restored; reproduce the carrier mount bug offline

## Device and scope

After the owner's power cycle, native Android 1.0.4 completed startup, boot UUID
`4bf4d6c4-2ec6-4f2d-8299-a7425ece84a3`. No new RAM boot or partition write was
performed in this pass. The device remains available over ADB.

Saved pstore using `toybox xxd -p` and decoded the bytes on the host, not through
Python text-mode newline conversion. Raw console SHA-256:
`1da25c828881a8eca38702262073e701263e422cba006d93b2200ea99afc6faf`.
Its cmdline identifies **bootstrap 22**, and the log reaches 1131.714028 kernel
seconds. It has no `M6_BOOTSTRAP` or Android first-stage markers. The retained
panic slot still includes earlier 26.610973/48.075174 panic records; these do not
establish a new panic in 22.

## Reproduced defect and smallest fix

`mount_or_present()` returned success whenever `statfs(target)` succeeded.
The archive already contains `/proc`, `/sys`, and `/dev` directories, so this
skipped all three mounts. Reading `/proc/cmdline` could then fail with ENOENT;
PID 1 parks forever **before** the watchdog is started and before USB setup.

A new test executes the real C source, compiled natively, as PID 1 in private
bubblewrap user/PID/mount namespaces. Before the fix it prints exactly:

```
M6_BOOTSTRAP_START
M6_BOOTSTRAP_STOP_CMDLINE
errno=2
```

Deleted the helper and use explicit mount calls on the bootstrap's known-empty
mountpoints. The same namespace test now passes. Another test verifies the
non-PID-1 guard. These are host execution results, **not device acceptance**.
The carrier archive also lacked `/dev/kmsg`; add and test character node 1:11
so early markers can reach the kernel log before devtmpfs exists.

## Corrections to reports 21–22

- **The target BusyBox ash supports pipefail.** Executed the hosted ARM32 binary
  on Android with `set -o pipefail; false | true`: shell status 0 for the test,
  pipeline status 1 as required. That BusyBox is byte-identical to bootstrap
  22's binary (SHA-256 `fdbcf3f73ebdce5033debb1431a0fb2784f83215f70d1e3a09797c71762e8824`).
  The earlier attribution to unsupported ash syntax was false.
- The C carrier source **never calls switch_root or execs the target init**.
  It waits for its watchdog child instead. Claims that it already implemented
  the CompasOS handoff were false; source/header and CLI help now say incomplete.
- The next digest check is also wrong: it searches for `rootfs_sha256=` while the
  supplied token contains `rootfs_sha256]=`. It is not corrected or accepted here.
- Kernel charging/workqueue logs can continue without Android userspace.
  A long console log is not evidence of a mixed/stale record or stock Android
  startup. The matching cmdline identifies the test epoch, not successful exec.
- `/m6-bootstrap-test` is in RAM: power cycling loses it. It cannot prove entry
  when read from the following Android boot.
- USB absence does not prove a USB-controller defect. The host-reproduced early
  pause explains how the gadget can remain unconfigured, but the exact on-device
  stopping instruction remains unobserved without its marker.

## Verification and remaining gate

60 M6-specific tests pass, zero skipped. Updated C source cross-compiles with
`-static -Os -Wall -Wextra -Werror` to ARM32 EABI5. This pass deliberately does
not boot another carrier image: the digest predicate, early watchdog coverage
and actual handoff still need offline implementation/testing first. No automatic
Android fallback or installable firmware is claimed.

Machine-readable results: [recovery checks](compasos-carrier-recovery-23.json).
