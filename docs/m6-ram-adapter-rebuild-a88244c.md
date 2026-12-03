# RAM adapter rebuilt with the corrected header builder

**2026-12-03.** Offline rebuild only: no device write, no boot.
Builder: `player/boards/fiio_m6/boot/build_ram_adapter.py` at `a88244c`.

## What was built

Input `~/m6-build/boot-output` (unchanged source tree, manifest hashes
verified inside the builder), output `~/m6-build/boot-output/ram-adapter-a88244c`.

| artifact | bytes | SHA-256 |
| --- | --- | --- |
| boot-linux-ram-adapter.img | 19,869,696 | `5e28a8b9462951148483c48ab58b714606d858eed17818e036b449fa4670483f` |
| ram-adapter-code.bin | 208 | `fd1af19064bc0616bd9b55dfd57e5bad20d3bd2ac5dac8cb5dd734622eb5965d` |
| dtb-ram-adapter.dtb | 80,413 | `20f16a7e307db3c9d38973074cba4ade0586087be7a2bb991e8dc54d8ee092a4` |

## Verified offline

- Android v0 header: kernel 13,369,696 B at 0x40080000, ramdisk 6,495,168 B
  at 0x42000000, tags 0x40000100, page 2048, header version 0.
- Adapter entry: branch `0x14000010` at the ARM64 `Image` head, zImage magic
  `0x016f2818` at offset 36, footprint (start, size) = (0, 13,369,696).
- Payload: stock `kernel` byte-identical at payload offset 4096; the patched
  DTB follows it byte-exactly; the initramfs blob appears intact.
- 10 adapter emulator tests pass (`unicorn`), including the memory-write
  assertion and the guard rail checks.

## Known imperfection found while verifying

The initramfs does not start at `2048 + kernel_size` (13,371,744) but at
13,373,440 — 1,696 bytes later. `build_ram_adapter.py` pads the payload with
`padded()` per component but the header records `len(payload)`, so the
`pagepad` of header+payload does not land on 2048 by construction; the stock
loader reads the ramdisk from its own offset arithmetic, so this is harmless
for the flash-less path as long as `fastboot` copies the file verbatim.

shortcut: no native acceptance claim; this file has never been booted.

## Not done

- No `fastboot stage/boot` run (owner must be at the device for the
  power-cycle fallback).
- The container build route is blocked on Bazzite (the host Python is 3.15,
  not available in `trixie-slim`); the builder runs in
  `~/.hermes/cache/m6-venv` instead.
- ChatGPT consultation still blocked: the `chatgpt-use` window is held by the
  owner's `long-r3` request.
