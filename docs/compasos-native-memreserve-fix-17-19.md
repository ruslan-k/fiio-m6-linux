# Native memreserve fix 17–19: Android RAM boot and handoff now complete

## Root-cause evidence

Startup comparison found regulator/clock/USB warnings in both failed RAM and
successful native boots. Those shared warnings did not justify a driver patch.
Instead, recover the missing **live native FDT header**, not just its properties.

Using shipped `early_init_dt_verify` and `unflatten_device_tree` instructions,
identify the same persistent `initial_boot_params` slot at physical `0x41929678`.
Its live pointer resolves to physical FDT `0x48000000`. Read known DRAM only through
root `/dev/mem`; validate FDT magic/length before reading the complete 81,920 bytes.
No MMIO scan or write. A first attempt at the old `__fdt_pointer` init-data slot
returned stale data; it was not followed.

The native bootloader's live memreserve table contains:

- `0x48000000 + 0x14000`: native FDT itself;
- **`0x5f800000 + 0x800000`: an additional 8 MiB native-reserved range**.

The static partition DTB and old RAM transport had empty tables. Property-only
comparisons missed this difference. The precise purpose/owner of the 8 MiB range
and the original faulting bus transaction are not established by these checks.

## Isolated A/B 18

Reuse the exact kernel, unchanged compressed device archive, adapter, bootargs
and even the `m6.control=stock15` tag from failed control 15. Add **only the 8 MiB
reservation**, not the FDT-self entry. All logical properties remain identical;
real-instruction relocation emulation passes. Epochs are distinguished by new
boot UUIDs, not by interpreting the deliberately unchanged tag as a new test ID.

- Without the entry: SError at 26.376539, then panic; no RAM boot completion.
- With it: RAM Android UUID `dcf4ca32-968e-4ed9-98de-a576529d0ce4` reaches
  `sys.boot_completed=1` at host elapsed 48.09 s and remains completed with the
  same UUID for another **121.53 s**. Privileged cmdline proves this is RAM Android,
  not post-panic native recovery.

Transport SHA-256:
`53deb36f685612f5331742469bdc01293f1436853644f6c74fc4da88c3f15286`.

## Small shared-code fix

The M6-only RAM adapter now ensures coverage of `[0x5f800000, 0x60000000)` in the
memreserve map. Preserve all input reservations and do not add duplicates when
an existing entry already covers the range. No new CLI flag/config, dependency,
cache toggle, kernel rebuild, per-device data transplant or driver workaround.
The corrected normal builder reproduces the hardware-passed A/B image byte for
byte from the original static DTB.

The installed FDT parser also has a shared constructor-default entries list.
Read original reservation pairs directly, let its node parser see a terminated
empty map, then attach a private preserved list. This avoids cross-parse leakage
without monkey-patching the package or dropping other reservations.

Two new regression tests fail before the fix. **56/56 tests pass** after it:
mandatory reservation, round-trip idempotence, source-entry preservation and
absence of shared-list contamination. Removing the parser isolation in an
in-memory mutation makes the shared-list regression fail, as intended.

## Bootstrap handoff 19: actual Android completion

Reuse the **exact C/bootstrap archive from failed in-place test 13**, including
its unchanged 120-second watchdog; change only the DTB reservation through the
fixed builder. RAM UUID `6475e15a-ce54-4700-9c11-6c6df87172d6` reaches Android 1.0.4
boot completion at host 48.19 s. Capture its privileged RAM identity and live
log while it is running. The live FDT header independently confirms the 8 MiB
entry; no SError/panic appears in the captured live log.

Fresh persistent console:

```text
13.668879 M6_BOOTSTRAP_START
13.668915 M6_BOOTSTRAP_PID1_OK
13.669830 M6_BOOTSTRAP_DIGEST_ABSENT
13.670045 M6_BOOTSTRAP_ANDROID_RESTORE_IN_PLACE
14.563036 M6_BOOTSTRAP_STOCK_UNPACK_OK
14.619521 M6_BOOTSTRAP_HANDOFF_ANDROID
133.674944 M6_BOOTSTRAP_REBOOT_FASTBOOT
```

Fastboot returns at host 143.52 s through the known watchdog path, not a panic.
The crash-only ramoops slot is byte-identical to old failed control 15; do not
count it as a new failure. Restore ordinary Android with `fastboot reboot`:
UUID `583ca89e-2a2e-4de2-9411-c155453f60ef`, build 1.0.4, completed startup.

## Scope and remaining gate

This removes the reproduced SError blocker and establishes actual RAM Android
completion, including the tested in-place diagnostic handoff. It does **not**
accept the production shell bootstrap/rootfs-carrier path or the tmpfs-switch
Android variant, neither of which was rerun here. It is not a final CompasOS
Wi-Fi/Bluetooth/audio release or independent recovery after a persistent boot
partition overwrite. No boot-partition flash; two RAM runs.

**Rebuild earlier RAM images with the corrected adapter before final acceptance.**
Raw device FDT, ELF and full logs stay private. Publish only source changes and
[derived A/B, handoff and partition-state receipts](compasos-native-memreserve-fix-17-19.json).
