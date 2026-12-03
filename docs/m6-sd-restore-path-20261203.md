# SD restore path on the device, and what still blocks independence (2026-12-03)

Consultation: `chatgpt-use` `m6-r10` (answer read in full from the conversation
page; the CLI prints only the tail of long replies). Verdict, verbatim in
substance:

> No — as proposed, it is not an independent recovery path. Restoring p22 from a
> bootstrap running in p22 does nothing to repair a corrupted p28. The SD
> recovery menu should restore p28, not p22. Recommendation: build the SD-restore
> path first, targeting p28 exclusively. Android dd is a convenience, not a
> disaster-recovery mechanism.

## Done now (Android side, no partition written)

Backups staged on the internal SD card at `/sdcard/m6-recovery/`:

| file | bytes | md5 | role |
| --- | --- | --- | --- |
| `p28.img` | 5,242,880 | `6383e6953cbd783b780e090bbb2d1ccf` | live Android boot, byte-identical to the host copy `p28.run1.bin` (sha `df64444e…`) |
| `p22.img` | 27,262,976 | `4112b75b03619e0d3be2f9d4f4676078` | live Linux bootstrap, same bytes as the 46ed4f5 baseline |

Both were read from the live partitions today and cross-checked against the
host copies, so the SD now holds the same bytes as `~/.hermes/cache/m6-i0/`.

Note: this is **internal** storage (the SD view is `/dev/fuse` over
`/data/media`), not a removable card. A factory reset or OTA wipes it, so the
host copies stay authoritative.

## The two facts that decide independence

1. **Physical recovery entry from power-off is unproven.** Everything so far
   used `adb reboot recovery`, which requires a working Android. From a cold
   device the vendor selector is documented in historical strings as a key
   combination we have not established, and the repo plan (P0.1) explicitly
   forbids trying random combinations. Without this, "restore from recovery" is
   not independent of Android.
2. **Fastboot flash support is unproven, not disproven.** Protocol 0.4 answers
   `getvar` with an empty value for unknown variables, so
   `partition-size:recovery` returning nothing means nothing. Per the
   consultation, do not write p22 to find out.

## Consequence for the p22 selector image

The image (`b2f8ee78…`) stays unwritten. It is not on the critical path any
more either: the repo plan's P0.1/P0.4 wants nonpersistent selection plus
proven physical rescue *before* any p22 install, and per the ChatGPT thread the
p28 canary (Android-first, marker-only, always continues into Android) is the
next hardware experiment, not the Linux selector.

## Next step, no device risk

Build the p28 canary the plan asks for — stock Magisk ramdisk + a marker
written somewhere observable, Android boot preserved, 5,242,880 bytes, valid
header and CRCs — and prove it offline. It needs an install decision only after
physical recovery entry is demonstrated.
