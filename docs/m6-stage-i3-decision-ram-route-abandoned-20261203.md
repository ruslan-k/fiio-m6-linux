# Stage I3 outcome: the RAM route is not a validation channel

**2026-12-03.** Consultation: `chatgpt-use` requests `m6-r5`, `m6-r6`, `m6-r7`,
`m6-r8`. It reverses the earlier "keep going through the adapter" advice, and
the hardware evidence agrees with it.

## Findings

| run | image | result |
| --- | --- | --- |
| control ×2 | stock Android ramdisk via adapter | Android boots, `boot_completed=1` |
| control again ×3 | same bytes, same sha256 | once `remote: 'invalid boot image'`, once `Booting FAILED (Status read failed)`, then OKAY |
| selector canary ×3 | 5 MiB legacy uImage | Android boots, selector never runs, no dmesg marker, `/proc/1` is the stock Magisk init |
| Linux canary ×1 | v0 busybox userspace | hangs; recovered only by re-booting the control image |

So: `fastboot boot` transfers the image to a bootloader buffer and the vendor
implementation may do anything with it; `Booting OKAY` does not prove the
downloaded image executed. Identical bytes were both accepted and rejected, so
neither our packer nor the transport is trustworthy enough to attribute a
failure. No Linux payload was ever observed running from RAM.

## Decision (consultant + evidence)

Stop using the RAM route as a validation or installation mechanism. The
installed p22 path is already proven on this unit: CompasOS in the recovery
partition boots reliably through `adb reboot recovery`, normal power-on boots
Android, and the restore is a single `dd` of a verified backup.

Next work happens on that path:

1. Keep the verified stock p22 backup and the current CompasOS p22 image as the
   only two artefacts needed for recovery.
2. Put the selector inside the recovery environment userspace, where it is
   testable without an unobservable transport.
3. Leave p28, the bootloader and misc untouched. A power-on boot menu stays a
   separate future enhancement, not a prerequisite.

## Constraints that remain

- Never exit PID 1 on error; every failure returns to Android.
- No persistent BCB writes, no misc access.
- Acceptance gate for any future change: three consecutive Linux boots and
  three Android cold boots with unchanged boot-partition hashes.

## Not attempted

No `fastboot flash`, no erase, no p28 write, no misc access in this stage.
