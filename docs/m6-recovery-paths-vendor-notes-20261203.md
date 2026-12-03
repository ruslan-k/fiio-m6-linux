# Untangling the recovery paths with the vendor's own notes (2026-12-03)

Source: [FiiO kernel issue #1](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/issues/1),
sploders101 (2020-11-19) and stevetuc (2021). This is the direct M6 precedent, read in
full today.

## What it says, verbatim in substance

- Boot image contents: "the ramdisk (cpio archive wrapped in a uboot header, used as
  initramfs), the recovery (another uboot-wrapped cpio archive that includes the recovery
  binary and supporting files). These can all be flashed via fastboot using their
  **filenames as the partition names**."
- Key combinations: **Volume Up + Power** (release power at the red light) → fastboot;
  **Volume Down + Power** (same release timing) → recovery; **Play/Pause + Volume Up +
  Power** → forced restart.
- "The recovery verifies a FiiO signature when installing zips." Fastboot verifies nothing.
- "fastboot boot does not work... If a reboot is requested via fastboot reboot, this will
  also silently fail... fastboot reboot ignores the second argument."
- Third-party precedent: WETA ROM with a Magisk-patched ramdisk boots, dm-verity handled in
  `default.prop`, not the kernel.

## How this resolves today's contradiction

Our p22 and p28 are both "cpio wrapped in a U-Boot header" — exactly the container FiiO
uses for both. The `recovery` partition therefore *is* the right place for a custom
recovery, and `adb reboot recovery` does boot ours from there.

The key path produced a **2019-12-13 Android 7.0 recovery** whose runtime is not the
bytes in `kernel` (stock, byte-identical to OTA) nor in `ramdisk` (= p28). Two readings
remain, and the source does not decide between them:

1. The loader keeps its own built-in emergency recovery and uses it for the key path,
   ignoring the `recovery` partition entirely.
2. Something restores a stock recovery into `recovery` between our boots — but our reads
   during Android sessions show our image there, and the 2019 build date matches the
   third-party root recovery that probe 39 found in p22 originally, which points at a
   *loader-level* copy, not a restoration.

Reading 1 is the one that explains all observations: our image boots only when the
*kernel* is told to load recovery (misc BCB), while the key path never asks the kernel.

## Practical consequences

- **Fastboot is the untouched door**: "flashing images/kernels/dtbs" works and is
  unverified by the loader. `fastboot flash recovery <file>` with our own file is the
  vendor-documented tool, as long as it is used for *flashing*, never for `boot`.
- Partitions can be flashed by filename; `recovery`, `kernel`, `ramdisk`, `dtb` are all
  flashable. That gives an independent restore path we have not yet used: any host with
  `fastboot` can write the stock p22/p28 image back — no Android, no p22 runtime needed.
- The red-light release timing is the documented key behaviour; today's attempt may have
  failed on timing, not on capability.

## What this changes in the plan

I1 ("independent rescue") is now much cheaper than assumed: physical **Volume Up + Power →
fastboot**, with a host, is documented and previously observed on this unit (Next+Power
reached `18d1:0002`). Fastboot `flash` is the restore mechanism the vendor itself
describes; what remains unproven is only whether *this* build's fastboot implements
`flash` — and that is testable with a partition write we must be willing to make, with the
stock image ready on the host.

No write was performed to reach these conclusions.
