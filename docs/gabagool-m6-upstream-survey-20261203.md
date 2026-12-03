# GabagoolOS on M6 — what the upstream source actually gives us (2026-12-03)

Cloned `https://github.com/SmallGaps/gabagoolOS` at the pinned commit
`2a2d114a9768793a6202f561b052ad4407e13e7a` (matches `gabagool/upstream.lock`) into
`/tmp/gabagool-src`. Read-only inspection; nothing built yet.

## There is already a FiiO hosted target

`firmware/target/hosted/fiio/` ships: `button-fiio.c`, `buttonlight-fiio.c`,
`debug-fiio.c`, `fiiolinux_codec.c`, `fiio.make`, `lcd-target.h`,
`powermgmt-fiio.c`, `system-fiio.c`, `usb-fiio.c`.

The only machine configured against it is **`fiiom3klinux`** (`tools/configure` line 244,
`app_type="fiio"`, Linux hosted). So GabagoolOS already has a working "FiiO Android/Linux
DAP as an app under the vendor Linux" target — exactly the shape we need for the M6,
whose kernel is the same family.

`firmware/target/hosted/hibyos.make` is the HiBy hosted target the migration plan
mentions as the reference (`uisimulator/buttonmap/hiby-r1.c` for the R1 button map).

## What that means for G1

The M6 target should start as a **copy of `fiiom3klinux`**, not as a port of HiBy:

- Same app type, same hosted subsystem, same ALSA/tinyalsa PCM path.
- M6 differences are the ones we already documented: 480×800 DECON display (not
  framebuffer), 16-byte ARM32 evdev, ES9018Q2C codec routing, no HiBy binaries.
- `firmware/target/hosted/fiio/fiio.make` is the file to branch, and `tools/configure`
  needs one new machine entry plus `tools/builds.pm`.

## Next host-side steps (no device)

1. `tools/configure` with the existing FiiO machine to prove the pinned tree builds at all.
2. Create `fiiom6linux` as a copy with the M6 model name, then point its LCD callbacks at
   `gabagool/m6_display.c` (the DECON adapter already in the repo) instead of
   `lcd-linuxfb.c`.
3. Only then wire codec/input; each step buildable on the host.

Nothing in this document has been compiled or run.
