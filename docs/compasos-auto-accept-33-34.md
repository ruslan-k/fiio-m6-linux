# Automatic one-shot startup acceptance: probes 33–34

## Result and scope

The running CompasOS session now automatically survives both 120-second startup
deadlines. No agent-created `/run/m6-boot-accepted` marker was used. A negative
probe still restores Android and reaches fastboot on its deadline. Both are RAM
transports; **no installed boot partition was flashed**.

## Smallest shared mechanism

Reuse the existing sandbox launcher's privileged parent; no new service, player
protocol, runtime option or dependency. It captures the expected player inode
before fork, then samples its own child once per second. Ten consecutive samples
must show that exact executable and zero Inh/Prm/Eff/Bnd capability masks before
startup is accepted. After acceptance the parent returns to blocking waitpid.
Early child exit returns its status without accepting the boot.

A root-owned 0600, one-byte RAM file starts at `0`. The bootstrap watchdog retains
its FD; a bind of that same inode becomes `/etc/m6-boot-accepted` in the new root.
The privileged launcher parent writes `1`; the C watchdog exits at its deadline
instead of rebooting and the existing shell guard accepts the same state. The
shell guard preserves its previous diagnostic `/run` marker route too.

Files must be regular, root-owned, one byte and inaccessible to group/other;
symlinks are not followed. Watchdog coverage remains armed even if state-file
creation fails. The control FD is explicitly closed in the sandbox child; kernel
logging FD 3 is now CLOEXEC, so neither privileged descriptor reaches the player.

**Target-kernel correction:** M6 omits `NoNewPrivs` from `/proc/PID/status`.
Readiness cannot require a nonexistent proc field. The trusted launcher already
requires `PR_SET_NO_NEW_PRIVS` to succeed before exec, and it cannot be unset by
that executed child. If the proc field exists it is checked too. A fixture for
the actual legacy formatter caught this issue; the on-device sandbox self-test
also directly confirms `PR_GET_NO_NEW_PRIVS=1`.

This is **startup liveness**, not frame/functional health or late-crash recovery.
An alive but stalled application is not excluded by the present predicate.

## Hardware execution: 34 first, then 33

- **34, invalid selector:** full Android 1.0.4 startup completes in boot UUID
  `39c0e1b9-f143-4c1e-8796-6fb9ed9f8d3b`, with privileged same-boot identity and
  kernel tag checked. State remains `0`. USB fastboot returns without an agent
  reboot, observed 142.37 seconds after the host boot command. Failure does not
  accidentally cancel the deadline.
- **33, valid embedded pin:** CompasOS handoff at 19.719667 kernel seconds; automatic
  acceptance observed at uptime 39.20. C guard logs `GUARD_ACCEPTED` at 133.328334.
  Same boot `c5d0a291-8678-40ff-9fd2-f19d2e4eda0d` and same player PID 1575 remain
  alive at uptime 180.04, beyond both deadlines, with all four capability masks zero.
  `/run/m6-boot-accepted` stays absent throughout: no manual acceptance shortcut.
- Actual sandbox self-test passes PID/namespace, capabilities, no-new-privileges,
  read-only sys/proc, absent raw devices and writable backlight checks. Actual
  player FDs contain neither the acceptance channel nor `/dev/kmsg`.
- All 5,242,880 bytes of installed p28 still match the pre-install backup SHA-256
  `df64444ec89a10a743583ac911b288699e402463d2d81148ab48f978154d447d`.

CompasOS is left running; it is not routinely rebooted into Android after this
successful case. Original Android remains installed for recovery.

## Carrier and verification

Only the launcher ELF and `etc/m6-boot-guard.sh` change in the runtime archive;
other entry bytes/metadata are compared unchanged after an original byte-exact
roundtrip. New carrier: 24,668,467 bytes, SHA-256
`a5b291de48a24824dbfd3f6a8e29c6f48d64d97fc3cf83c38309935079bfe101`.
Previous carrier/sidecar remain under their `.before-boot-accept-33` names; earlier
backup also remains. Staged, backup, activated and sidecar hashes were checked.

75 tests pass, zero skipped. Regression cases include shared-inode handoff,
incorrect/multi-byte state, read-only root/state creation failure, child exit,
wrong executable, capability/NoNewPrivs checks, legacy status format, unsafe file
mode and privileged-FD CLOEXEC. All images pass actual-image relocation emulation.

Native installed boot, old-root reclamation and late/independent recovery remain
open. Physical display/input/audio, Wi-Fi/BT/library and USB Storage acceptance are
not implied by this startup flag; the previous Storage exit 127 is not fixed here.

[Machine-readable receipt](compasos-auto-accept-33-34.json).
