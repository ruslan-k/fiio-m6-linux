# Kernel boundary audit 16: initialized data intact; symbol map recovered

**Update:** [tests 17–19](compasos-native-memreserve-fix-17-19.md) use these
validated symbols to recover the live native FDT and its missing 8 MiB reserve.
That raw-header gap is now measured and corrected; the offline boundary results
below remain valid, but their unresolved SError/live-reservation status is historical.

Offline follow-up to the unchanged-ramdisk SError control. **No new RAM run,
no flash, no kernel rebuild or production code change.** M6 remains in verified
native Android 1.0.4, boot UUID `af77b06b-4fd9-422b-a851-b865b08ebed9`.

## Exact shipped binary, not an assumed source build

`vmlinux-to-elf` 1.4.0 recovered the built-in kallsyms from both the actual
13,285,184-byte adapter kernel input and the full device partition backup.
Both yield **71,530 nonzero symbol entries / 70,398 distinct names**, with identical
ordered name/address tables. Raw binaries and reconstructed ELF files stay private.

The tool initially infers base `0xffffffc000080000`; **695 symbol+offset addresses
in control-15's crash record match** the recovered addresses. Preserve the
1,132 extra entries with repeated names: collapsing them to one dict value per
name caused false mismatches in the initial check. Keeping all address candidates
resolved those mismatches; no mismatching parsed anchors remain.

Generated ELF sections are reconstruction metadata, not proof of the original
linker's data/BSS boundaries. The actual raw instructions and their literal
pool provide the boundary evidence below. Symbol recovery also does not identify
which asynchronous access caused SError.

## Kernel copy stops exactly where the actual BSS clear begins

Capstone 5.0.9 decoded shipped `__mmap_switched` at file offset `0x458`.
It obtains x6/x7 from the literal pair at file offset `0x428`, then executes:

```asm
cmp x6, x7
b.hs done
str xzr, [x6], #8
b compare
```

Observed literals:

- BSS start: `0xffffffc000d2b740`, file-relative offset **13,285,184**;
- BSS stop: `0xffffffc001988f98`, file-relative offset **26,251,160**;
- Image header footprint: **26,267,648** bytes, covering that BSS range.

The RAM input is byte-identical to the device-backup prefix and ends **exactly
at BSS start**, not inside initialized data. All 191 omitted nonzero bytes from
the remaining partition are inside the actual kernel-zeroed range. They are not
a justified reason to extend the copied kernel or patch its image.

## Actual-instruction emulation

Execute the original bytes at `0xffffffc000080458`, stopping at
`0xffffffc000080470`, with BSS poisoned by nonzero bytes and the actual omitted
partition tail injected at its beginning. Unicorn executes the literal loads,
comparisons, branches and stores; this is not a rewritten Python memset.

Result: **12,965,976 bytes all zero**. Both the initialized-data guard before BSS
and the guard immediately after BSS remain unchanged. Zero-range SHA-256:
`2ff72fdea35c02330ee275fe0d593500453f17f5da2a9263214ec57c57b62f15`.
This tests that code fragment in emulation, not a complete live kernel boot.

## Static FDT reservation check

Rebuild the exact control-15 transport and verify its bytes against the executed
image. Parse raw FDT header memreserve maps: **source and adapter maps are both
empty and equal**. This closes the source-to-adapter reservation-preservation
question for this image, but **does not capture the live native bootloader's raw
FDT reservation map**, which remains unverified.

## Outcome

No initialized-kernel-data truncation or source-FDT reservation loss is found.
Do not change copy lengths, cache controls or flash the ramdisk on that theory.
A validated binary symbol map is now available for focused follow-up without
relying on zeroed live kallsyms or mismatched vendor source. The SError source,
native/RAM bootloader equivalence, recovery gate and final Linux firmware remain
unresolved. Tooling was installed only into an isolated scratch venv, not the
project/runtime dependencies.

[Boundary, anchor-count and real-instruction-emulation receipts](compasos-kernel-boundaries-16.json).
