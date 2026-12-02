# Offline gate 12: earliest exception is SError; DT properties checked

This is an offline/read-only investigation of the saved probe-11 panic, not
another RAM boot and not a firmware fix. Device remains normal Android 1.0.4,
boot UUID `1912c7d8-9527-4e52-85f9-313aea6d9d06`.

## Exception ordering correction

The saved log contains earlier exceptions than the PC=0 BUG highlighted by the
initial report. Decode EC as `(ESR >> 26) & 0x3f`:

- **27.737232**, CPU0, interrupted `getprop`: Error handler, `0xbf000000`,
  **EC=0x2f (SError)**.
- **27.805080**, CPU1, interrupted `iptables`: the same SError class and code.
- **27.805399**, CPU1: `0x86000005`, EC=0x21 (instruction abort at current EL).
- **27.808749**: NULL-PC BUG report, followed by panic at **27.831519**.

These are recorded timestamps, not a proof of cross-CPU causality. SError may
be asynchronous: the interrupted userspace process/PC does not identify the
originating access. The earliest *recorded* exception is not netfilter-specific,
and the later zero PC cannot be promoted to the primary cause. Hardware, RAM,
netfilter, Magisk and a particular peripheral have NOT been established as the
cause. Do not disable networking or the exception handler to hide the failure.

`scripts/m6_serror_report.py` regenerates a sanitized syndrome/event report from
a saved log, deduplicating replayed exception records and ordering by decimal
kernel timestamps. Regression tests cover two CPUs, a later instruction abort,
replayed records and unrelated `syscall N` register dumps. **51 M6 tests pass,
zero skipped**. The classifier is not a general crash-symbolization engine.

## Exact-source boundary

`/proc/kallsyms` on the recovered device exposes zero addresses with
`kptr_restrict=2`; no restriction was changed and zero values were not used as
symbols. The raw kernel's bad-mode format string also differs from the reference
vendor tree: the reference adds ` -- %s` but the shipped binary does not.
Consequently `traps.c` is not treated as exact binary-matched source. The ESR
class numbers agree with the architectural definitions in `asm/esr.h`; this is
classification, not proof of the compiled handler's complete control flow.

## Native-vs-adapter DT property control

Raw `/sys/firmware/fdt` is absent. Instead, root read access to the live
`/proc/device-tree` property files was captured as a private tar stream and
compared on the host. `toybox gzip` was unavailable, so capture was retried as
uncompressed tar with hex transport; both attempts were read-only. No property
was written and the native tree is not copied to another unit.

Counts verified by code:

- actual adapter: **2,798 properties**;
- native live tree: **3,243**, including **445 synthesized `name` properties**;
- differences excluding those names: exactly **3**, all under `/chosen`:
  `bootargs`, `linux,initrd-start`, `linux,initrd-end`.

Memory, reserved-memory and peripheral properties match. The adapter for the
actual failed probe was rebuilt byte-identically before this comparison.
Native bootargs match the RAM bootargs except for the intentional appended
`rdinit=/init m6.boot=ramdiag loglevel=7 panic=10`; the RAM log matches that build.

The static source and adapter FDT header reservation lists are both empty and
match. **Native raw-header memreserve entries remain unverified**: the live
property tree does not expose that header table. Therefore this result is not
called byte-identical native FDT or proof that all bootloader state matches.

## Outcome

No new RAM boots or flash commands. Current Android boot completion and native
cmdline identity were read back independently using root. The offline findings
remove a misleading netfilter attribution and check the DT-property mismatch
hypothesis; they do not explain the SError source. Android fallback, integrated
CompasOS Wi-Fi/Bluetooth/audio and internal-flash readiness remain unaccepted.

[Machine-readable findings](compasos-serror-offline-12.json). Full live device
properties and raw pstore remain private; only selected markers and derived
comparison results are published.
