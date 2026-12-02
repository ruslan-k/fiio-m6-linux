# Entry audit 14: actual CPU flags measured; no MMU/cache-mode fix justified

## Change and boundary

Add an opt-in `build_adapter(..., entry_audit=True)` path. Default callers and
CLI behavior are unchanged. Before relocation it captures CurrentEL, original
DAIF and the low 32 bits of SCTLR_EL1. SCTLR_EL2 is read only if CurrentEL is EL2;
otherwise its field is zero, explicitly a sentinel. The adapter still masks
DAIF before copying and entering the unchanged kernel.

The record is written as five big-endian words in `/chosen/m6,entry-state` of
the relocated DTB; a final `M6ES` stamp distinguishes a completed write from the
`UNRD` placeholder. Only this known field may change in the emulated DTB; kernel,
ramdisk and all other DTB bytes remain checked. Bootargs still match the image
header before execution and are not changed by this diagnostic.

`DIAG_ENTRY_AUDIT` builds a read-only sysfs reader into the bounded C diagnostic.
It validates record length/stamp, prints it into the persistent console and
continues the already-tested diagnostic handoff. It does **not** start Android,
Wi-Fi, Bluetooth or audio. No new CPU mode, MMU/cache setting or hardware register
write is introduced; existing DAIF masking remains.

The ordinary C diagnostic rebuilds byte-identically to probe 09. The default
adapter rebuilds the actual probe-13 image byte-identically. **54 tests pass,
zero skipped**. Unicorn validates the emitted record and masked handoff in its
EL1 model. An attempted EL2 PSTATE injection did not alter MRS CurrentEL, so EL2
execution is not claimed as emulated coverage; zero EL2 field at EL1 is tested.

## Actual M6 observation

One bounded, non-Android RAM run produced this fresh console marker:

```text
13.611910 M6_BOOTSTRAP_ENTRY_STATE el=4 daif=2c0 sctlr_el1=30c50838 sctlr_el2=00000000
```

Interpretation:

- `CurrentEL=4`: **EL1**.
- Original `DAIF=0x2c0`: D/I/F masked; A was unmasked on entry to the adapter.
  This is before the adapter's existing `msr daifset, #0xf`, not a claim that
  the kernel was entered with A unmasked. Final DAIF masking is checked by the
  real-instruction emulator; it was not separately captured on hardware.
- Active `SCTLR_EL1[31:0]=0x30c50838`: **M=0, C=0, I=0**.
  The obvious MMU-enabled / cache-control-bit-enabled hypothesis is not supported
  by this run. No SCTLR adjustment is made on the strength of this observation.
- `SCTLR_EL2=0`: not read at EL1; not an observed EL2 register value.

The same fresh console confirms `DIAG_ROOT_OK pid=1 root=tmpfs`, then the watchdog
fastboot marker at 43.595479. USB left and returned to fastboot. Host
`fastboot reboot` restored ordinary Android 1.0.4; completed startup and native
cmdline verified, UUID `88172ec8-f1a6-4f28-bb8a-72cc3f67c1c2`.

## Stale crash-slot control

`dmesg-ramoops-0` still contains probe-13's panic. It is **byte-identical** to
that saved record; normal watchdog reboot did not replace the last-crash slot.
Fresh `console-ramoops` contains probe-14's unique entry-state marker, successful
diagnostic root handoff and watchdog, with no panic marker. The old crash record
is not evidence of a new panic in this test. Raw files remain private.

## Unresolved

CPU flag checks do not prove system-cache clean-to-PoC state, DMA quiescence,
secondary-CPU/coherency state or equivalence to the native bootloader path.
No SError root cause, full Android fallback or integrated CompasOS acceptance is
claimed. No kernel rebuild or boot-partition write; one RAM boot only.

[Build, emulation, hardware flags and epoch-aware evidence](compasos-entry-audit-14.json).
RAM transport SHA-256:
`af84532933cbfe828e8a25e3d055ff70c8ba426b3d51b7406fa1ec039dbde018`.
