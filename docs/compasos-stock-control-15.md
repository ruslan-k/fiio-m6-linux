# Stock-archive control 15: SError occurs without the custom bootstrap

**Update:** [tests 17–19](compasos-native-memreserve-fix-17-19.md) identify the
missing native 8 MiB reservation and obtain boot completion with this exact
archive after adding only that entry. The failed baseline below is historical.

## Missing control, no new production code

Build one RAM transport with the **exact compressed archive from this M6's
backed-up ramdisk partition**. Its 64-byte uImage header and compressed-data CRCs
were validated before extraction; compressed archive bytes were not repacked.
The archive contains 57 entries, including the existing Magisk-patched init.
It is unchanged device data, not a pristine vendor/other-unit image.

No custom C init, Linux overlay, root unpacker/switcher, entry-state audit or
watchdog is present in this control. Existing RAM-adapter/kernel/DTB code is used
unchanged, with the unique `m6.control=stock15` argument in both the image header
and DTB. Existing `panic=10` remains; without a custom watchdog, recovery from a
non-panic hang was not guaranteed. The real transport passed relocation emulation.

Compressed archive: 2,401,942 bytes, SHA-256
`cd0821127ffc82aebcfa1746691e749d3b355a53bbbfad763f1a6d8fb4162b3d`.
Transport: 15,775,744 bytes, SHA-256
`b57255022b89e94df2ded7385c001664477ddcf3b98e67222fa1178ed27a5029`.

## Device result: RAM Android FAIL

One RAM run only. ADB appeared at host elapsed 27.47 s with build 1.0.4 and boot
UUID `fbf06aef-ae56-4097-bb06-7f99ab75e669`; boot completion was still empty.
The device reset before completion. Fresh pstore contains the control tag and
new content hashes, unlike the retained probe-13 crash slot in test 14.

Earliest recorded exception:

```text
26.376539 CPU1/ip6tables  Error handler 0xbf000000 (SError)
26.545722 CPU0/transport Error handler 0xbf000000 (SError)
26.546003 CPU0/transport Synchronous Abort 0x86000007
26.610973 Kernel panic - not syncing: Fatal exception
```

Additional Error-handler records occur in adbd contexts. These are interrupted
contexts, not established originating accesses; no netfilter/USB/hardware cause
is assigned merely from process names.

The system automatically recovered into native Android. Boot UUID changed to
`af77b06b-4fd9-422b-a851-b865b08ebed9`; `sys.boot_completed=1`, build 1.0.4,
and privileged cmdline has neither the control tag nor ramdiag flag. This is
post-panic recovery, **not** a successful RAM Android boot. No manual recovery
or second control attempt was performed.

## Persistent-state verification

After the control, all five full boot-related partitions were read via root ADB
as hex streams and hashed without rewriting them:

- p27 kernel: 20,971,520 bytes;
- p28 ramdisk: 5,242,880 bytes;
- p29 DTB: 4,194,304 bytes;
- p22 recovery: 27,262,976 bytes;
- p32 bootimg: 20,971,520 bytes.

**5/5 sizes and SHA-256 values match the saved full backups.** This verifies the
post-test persistent state, not a claim about unmeasured transient writes.
Android/Magisk may perform normal startup writes elsewhere.

The bootimg backup is all zero and remains identical; it is not an alternative
Android boot header in this checked state. Native `/proc/iomem` reports kernel
code starting at `0x40080000`, matching the adapter's kernel entry. Neither fact
proves equivalence of all native bootloader preparation. Full receipts include
the sizes, hashes, exact transport events and syndrome classification.

## What this establishes

The custom bootstrap/unpacker/root switch/watchdog is **not necessary** to
reproduce the SError under the tested RAM-boot configuration. More changes to
those components alone are not a justified cure for this failure. Investigation
must also consider differences between normal internal boot and this RAM path
(adapter, bootloader state/preparation, arguments, and placement).

This is not proof that the adapter alone is faulty, nor that flashing a custom
ramdisk would be safe. Independent flash recovery, full fallback and integrated
CompasOS Wi-Fi/Bluetooth/audio acceptance remain unresolved. Do not flash p28
merely hoping the native path avoids the observed failure.

[Control image checks, fresh-log identity and all five partition readbacks](compasos-stock-control-15.json).
