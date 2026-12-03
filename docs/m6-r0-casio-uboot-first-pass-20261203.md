# R0 — Casio U-Boot (Expresso7270/7570) vs the M6 bootloader: first pass

Source: `https://support.casio.com/wsd/common/file/download/code/u-boot_MEDAKA00D.tgz`,
13,555,643 bytes, sha256 `fbd4f6f8…a435118`, archive dated 2019-07-01, 8,522 files,
Samsung proprietary-then-GPLv2 header. Extracted to `~/m6-build/casio-src/src/u-boot` (no
execution). `u-boot_KINGYO00B.tgz` on the same page is an HTML error page, not a source
archive — not used.

This is Samsung's U-Boot for Espresso boards (Exynos7250/7270/7570/7870, 2017 era), the same
code lineage as what FiiO would have been given for Exynos 7270. It is **not** M6 U-Boot, and
nothing here has been confirmed against an M6 binary yet.

## What the source actually does

`board/samsung/espresso7570/espresso7570.c` is the board late-init and is the only place that
selects a boot target. Established control flow, in order:

1. Read `rst_stat`, classify reason: watchdog (`0x0ff00000` mask), kernel panic
   (`POWER_INFORM4 == INFORM_PANIC`), `SWRESET` → "reboot", `PINRESET` → "pin_reset",
   otherwise "undefined". The reason is passed to the sub-CPU and into the kernel command
   line as `androidboot.bootreason=`.
2. **Physical key branch**, only when `inform4 == INFORM_NONE` (i.e. no earlier stage asked
   for something): if volume-up is held, show a two-item menu — FASTBOOT MODE / RECOVERY MODE
   — where vol-up/vol-down toggles and **power selects**; power on the first item sets
   `INFORM_BOOTLOADER`, on the second `INFORM_RECOVERY`. `INFORM_BOOTLOADER` **erases misc**
   and then runs the `fastboot` command.
3. **MISC branch**: `check_recovery_in_misc()` reads the first sector of the misc partition
   and compares the first 13 bytes with `boot-recovery`. Matching sets
   `INFORM_RECOVERY` for this boot only.
4. `boot_kernel(1)` for recovery, `boot_kernel(0)` otherwise;
   `rw_img_hdr(get_booting_start_blk(...))` reads the legacy U-Boot header of the chosen
   partition before that.

`board/samsung/espresso7570/boot_mode.c` (compiled with `#define KINGYO`) picks the boot
device from OMC pins and, when it is not eMMC-boot, writes `INFORM_BOOTLOADER` — that is the
"button held at power-on → fastboot" path at the earlier stage.

`get_key()` in `espresso7570.c` samples three physical sources: `S2MPW01 PMIC STATUS1` bit 0
(power), `GPA0.7` (one key, inverted) and `GPA0.4` (another key, inverted).

## Confidence table

| Claim | Basis |
| --- | --- |
| Recovery can be selected without touching misc, by a key-combination menu in U-Boot | matching control flow in Samsung's own source, one board |
| Recovery can be selected by writing `boot-recovery` to misc | source, `check_recovery_in_misc()` |
| Selection happens once and is cleared (`writel(INFORM_NONE)`) for the misc path | source |
| The M6 bootloader behaves the same | **not established** — no M6 bootloader binary compared yet |

## What this changes for us

- The misc/BCB route exists in this lineage but is **not needed**: the key-menu route is
  non-persistent and self-clearing, which is exactly what the repo plan wants for a
  nonpersistent selector. Note the plan also forbids arming BCB, so the key route is the
  only one that fits.
- The menu is entered by **holding volume-up through power-on**. On this code the later menu
  needs a key release first, then waits up to 5 s for a press — a "hold" is what gets you in,
  not a timed tap.
- These are Casio's GPIO/PMIC assignments, not the M6's. Before any physical test, the M6
  bootloader must be shown to contain the same menu strings and the same key sampling.

## Not done in this pass

No M6 bootloader disassembly comparison (that needs the P0.1 boot0/bootloader image on the
host, which we have not extracted), no 7570-native boot_mode re-read beyond Kingyo, no
`boot_kernel()` / `rw_img_hdr()` CRC semantics comparison with the legacy uImage we already
characterised on p22/p28.
