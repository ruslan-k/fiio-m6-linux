# p28 selector: accepted design (consultation m6-r4)

**2026-12-03.** Design decision, not an implementation and not a flash plan.
Consultations: `chatgpt-use` requests `m6-r1`, `m6-r2`, `m6-r3`, `m6-r4`.

## Design

`/init` in a replacement p28 becomes a small static ARM32 selector; the current
378,264 B Magisk init is preserved byte-for-byte as `/init.magisk` with its
original mode and ownership. `.backup/` is untouched.

1. Read the inherited environment for exactly one `m6_linux=1`. Linux 3.18
   passes unknown `key=value` kernel parameters into PID1's environment, so no
   extra storage or BCB write is needed for the opt-in.
2. Absent the opt-in: `rename("/init.magisk", "/init")` then
   `execve("/init", argv, envp)` with the inherited vectors. No mounts, no
   forks, no device setup, no writes — Magisk keeps PID1, its pathname and its
   environment.
3. With the opt-in: mount and validate p43, `chroot`/`switch_root` to
   `/sbin/init`. Any failure before the switch cleans up and executes Magisk
   with the opt-in removed.

## Why this shape

- It is the only design where the normal Android path is provably inert: the
  selector does not run during a normal boot — it renames itself out of the way
  and becomes the live Magisk binary.
- The rename makes the stock path identical to today's, so a failed Linux
  attempt has already restored Android by the time it can fail.
- No misc/BCB, no host image, no partition write in the normal path.

## Accepted failure modes

| failure | consequence |
| --- | --- |
| uImage packaging or a disturbed vendor trailer | bootloader rejects the image — falls back only via physical fastboot |
| failed rename/exec, or wrong ELF ABI | PID1 failure → bootloop |
| premature root switch or incomplete cleanup after it | neither Linux nor Android boot |

## Offline tests required before any hardware run

- ELF: static ARM32, compatible ISA flags, no dynamic interpreter.
- CPIO: extracted tree diff — only `/init` and `/init.magisk` may differ;
  Magisk binary SHA-256 and metadata preserved byte for byte.
- Behaviour: emulated ARM32 PID1 — default handoff, inherited argv/env, opt-in
  path, failed-mount fallback. Use the existing `unicorn` harness style from
  `player/tests/test_m6_ram_adapter.py`.
- Image: both CRC32 values, `ih_size` == member length, gzip EOF, exactly
  5,242,880 B for a partition-bound image.

## Gate

RAM-adapter results cannot prove U-Boot acceptance. Two open items block a
partition write: the unexplained 883,893-byte p28 vendor trailer (most likely
stale data from a larger earlier image — `m6-r3`) and whether the loader honours
a kernel parameter for the opt-in at all. Both must be resolved, and the owner
must approve a single p28 write with physical fastboot rescue at hand.
