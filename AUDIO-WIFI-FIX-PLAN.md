# Audio and Wi-Fi bring-up plan

Updated: 2026-12-01. Status: OPEN — no fix claimed.

This is a procedural supplement to [BRINGUP-PLAN.md](BRINGUP-PLAN.md), the primary recovery plan. The A1–A3 and W1–W3 labels below are local to this supplement. Follow the primary plan's HCF persistence check and stricter repeatability/acceptance requirements; use these procedures for additional commands and decision gates. The two plans are not independent workstreams.

## Constraints and acceptance criteria

- RAM boot only; preserve stock kernel, ramdisk, DTB, system and EFS. Mount persistent partitions read-only (ext4 ro,noload). Stage changes in RAM; reboot to restore baseline.
- Use stock Android 1.0.4 on the same M6 as the golden reference. Record kernel/build, firmware hashes, PCM format, AP configuration and dmesg per trial. Keep device identifiers and credentials out of public logs.
- Audio PASS: ordered three-tone pilot detected at the physical 3.5 mm output at safe volume, on two fresh RAM boots; playback stop/restart works. ALSA RUNNING or a cache update alone is not PASS.
- Wi-Fi PASS: association, WPA2 four-way handshake (wpa_state=COMPLETED), DHCP and gateway reachability on two fresh RAM boots; no recurrent PHY faults during the test.
- No arbitrary GPIO overrides, guessed calibration/platform IDs, regulatory bypasses, or firmware variant substitution. No kernel rebuild unless the reference comparison establishes a missing kernel operation.

## Current evidence

| Observation | Established | Not established |
|---|---|---|
| PCM opens, RUNNING, mute cache/state changes 0x83 to 0x80 | Software playback path and mute transition | Audible output or valid I2S at DAC |
| Latest README update: regmap cache_bypass=1 yields values including 0x00=0x00 and 0x0e change | Strong evidence of a live driver access path if bypass is honored | Actual bus transaction, correct raw adapter/address, reason for ENXIO |
| Raw I2C_RDWR at 4-0048 returns ENXIO | Raw access fails | Dead chip or transfer race; neither proven |
| AM_OUT and line_out_flags logs; h2w=1 | Software flags and switch state | Physical jack route; AM_OUT may be amplifier output |
| MIB restored, firmware reports MLME 13.2/HW 0xA102 | Missing wlan.hcf was a real defect, now corrected | Root cause of association failure |
| platform.txt, localmib.hcf, mac.txt absent from mounted image and OTA per latest README | Static package inventory did not find them | Whether stock generates/loads them, or they are optional |
| FAPI 0x800C and PHY fault 0x801A (arg 2/3) | Firmware reports failure | Exact PHY assertion or RF/coexistence root cause |

## Audio — three steps

### A1 — Verify physical codec access (P0)

- [ ] On stock Android with confirmed audible playback and on RAM Linux during the same 48 kHz stereo pilot, collect the snapshots below. If stock playback itself fails, stop and establish a working reference.
- [ ] Check the adapter name and DT node, regmap debugfs path, codec reset/power resources, and available I2C trace events. Compare idle, RUNNING and stopped.
- [ ] Verify that cache_bypass is actually supported and enabled; restore its previous value after a short targeted read. Prefer the bound driver's serialized regmap access over concurrent forced raw transfers. If available, correlate regmap reads with physical I2C trace results or a logic analyzer. A read-only volatile status register is a stronger probe than cached control registers.
- [ ] Improve diag/es9018-i2c-read.c separately: configurable slave address, require exactly two completed messages, propagate failures through exit status. Avoid repeated forced I2C access while the driver is active. Check DT/strap before testing alternate address 0x49.

```sh
D=/sys/kernel/debug
C=/sys/bus/i2c/devices/4-0048
cat "$D/gpio"
cat "$D/regulator/regulator_summary"
cat "$D/clk/clk_summary"
cat "$C/power/runtime_status" "$C/power/control"
cat /sys/class/i2c-adapter/i2c-4/name
readlink -f "$C/driver"
ls -l "$D/regmap/4-0048-codec_es9018_regmap"
ls "$D/tracing/events/i2c" 2>/dev/null
for f in "$D"/pinctrl/*/pinmux-pins; do
    [ -r "$f" ] && { echo "=== $f ==="; cat "$f"; }
done
```

Target ES9018Q2C register addresses (hex): 0x07 digital mute bits 1:0; 0x2a amplifier control (bit 6 amp enable, bit 5 internal regulator enable, bit 4 strong charge pump); 0x40 status (bit 0 lock, bit 1 automute); 0x42–0x45 DPLL ratio. Register numbers in the ESS datasheet are decimal. Confirm against the exact Q2C revision before interpreting; do not write these registers directly. The existing raw reader accepts **decimal** register arguments (7, 42, 64, 66).

**Gate:** prove successful physical access via driver or raw transport, or isolate why both fail. If stock ACKs and RAM does not, proceed to A2 power/reset. If driver reads are confirmed live in RAM, do not treat raw ENXIO as evidence of missing power; proceed to A2 to compare link state, then A3.

### A2 — Find the missing stock initialization or link state (P0)

- [ ] Compare stock vs RAM regulator enable/use counts, GPIO/pinctrl, reset polarity, runtime PM, MCLK and amplifier/bridge resources during actual playback.
- [ ] Decompile the stock DTB and inspect the original Android init scripts, mixer paths, audio HAL and FiiO services for codec-specific sysfs accesses. Reproduce only verified stock operations in RAM, one at a time, restoring baseline each time.
- [ ] If DAC access is genuinely absent, verify supply/clock stabilization before reset release; never force driver-owned GPIOs or regulators. If access is live, prioritize DPLL lock, amp control and external mux/bridge state instead.

```sh
dtc -I dtb -O dts stock.dtb > stock.dts
grep -inE 'es9018|dac.*1v8|dac.*reset|dac.*rest|audio.bridge|mclk' stock.dts
grep -RinE 'es9018|audio_bridge|dac_1v8|out_sel|fpga_en' \
    extracted-ramdisk/ extracted-system/etc/
```

Reported 98,303,970 Hz / 8 = 12,287,996.25 Hz, effectively the correct 256fs clock for 48 kHz (12.288 MHz). BCLK at 64fs is 3.072 MHz. The 90.316796 MHz PLL is in the 44.1 kHz family; determine actual parent selection and physical MCLK, not just enable counts. The FLL/tristate shutdown errors need comparison with stock; they are not proven causal.

**Gate:** reproduce a missing stock initialization that restores access/lock, or show that those states already match stock and move to output routing.

### A3 — First-open output routing and signal verification (P1)

- [ ] Stop compas-player and all automatic PCM clients. Run two fresh RAM boots with identical mixer state, PCM device and pilot, setting out_sel=0 vs 1 before the first PCM open. Include the stock Android working route as reference.
- [ ] Record dmesg, h2w state, actual output switch/amp state, live mute/lock registers and the ordered pilot detector. Run at conservative output level. Compare a second PCM open to the first to isolate state-dependent initialization.
- [ ] If lock is absent, inspect physical LRCLK/BCLK/MCLK and I2S data; if locked/unmuted and amp enabled, compare analog supply, external switch and vendor bridge against stock. No repeated blind mixer writes.

Interpretation: a change only at first open supports an ordering issue; missing dmesg alone does not prove a cached mux. AM_OUT may be correct for headphones. Do not force LINE_OUT without stock evidence. If a verified initialization operation fixes the problem, integrate it into board startup before the player opens PCM and test stop/restart.

**Gate:** physical pilot PASS on two cold RAM boots, or a documented single remaining failing hardware stage.

## Wi-Fi — three steps

### W1 — Establish the real stock configuration (P0)

- [ ] Boot stock Android, associate successfully to the same AP and capture logs plus scsc_mx parameters, firmware file paths/hashes, mount layout and relevant vendor HAL operations. Check for successful stock operation despite missing optional files.
- [ ] Inventory /system/etc/wifi, /system/vendor/etc/wifi, /vendor/etc/wifi, /efs/wifi, /data/misc/wifi and relevant firmware mounts; inspect stock init scripts for generated/copied files. Do not upload EFS contents or credentials.
- [ ] Keep the restored 2348-byte wlan.hcf (2340-byte MIB payload, SHA256 91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342) and mx140.bin constant; verify the HCF loads before association on a fresh RAM boot; identify genuine board-matched platform.txt/localmib.hcf only if they exist or are generated by stock. If successful stock has no platform.txt, downgrade that hypothesis and do not synthesize one.
- [ ] Locate an exact MLME 13.2 fapi.h and firmware assertion metadata (symbols.dbg, unitab.dbg, hydra_config.sdb if available). A newer [Samsung SCSC FAPI header](https://github.com/Exynos9611Development/android_kernel_samsung_universal9611/blob/AOSP/drivers/net/wireless/scsc/fapi.h) defines 0x800C as HOST_REQUEST_FAILED, 0x800E as INVALID_FREQUENCY, 0x800F as PROBE_TIMEOUT. This is a reference, not a confirmed M6 mapping. PHY fault IDs are a separate namespace; 0x801A arg 2/3 remains undecoded.

```sh
for d in /system/etc/wifi /system/vendor/etc/wifi /vendor/etc/wifi \
         /efs/wifi /data/misc/wifi /firmware /mnt/vendor; do
    [ -d "$d" ] && { echo "=== $d ==="; ls -ld "$d"; find "$d" -type f -o -type l; }
done
grep -RinE 'platform\.txt|localmib|wlan\.hcf|mx140|/efs/wifi' \
    extracted-ramdisk/ extracted-system/etc/
```

**Gate:** establish the effective configuration for a working stock connection, not merely the contents of an OTA ZIP.

### W2 — Platform/channel A/B plus management frame capture (P0)

- [ ] Configure an AP for locally permitted 2.4 GHz channels 1, 6 and 11, 20 MHz, WPA2-PSK/AES. Keep BSSID, security, MAC, firmware, wlan.hcf and distance constant.
- [ ] Run A (current RAM config) on all three channels; if W1 yields a genuine platform file, run B (same config plus only that file) on the same three channels. Otherwise omit B and explicitly record it as blocked. Cold-start firmware for each configuration; a supplicant restart is not proof of firmware reload.
- [ ] Capture dmesg, wpa_cli status, and independent monitor-mode or AP management-frame logs. Use stock as a reference at the same AP. Determine whether authentication/association requests are transmitted, whether AP responses arrive, and their actual status codes.

| Config | Channel 1 | Channel 6 | Channel 11 |
|---|---|---|---|
| A: current RAM | pending | pending | pending |
| B: genuine platform file, if available | pending | pending | pending |
| Stock reference | pending | pending | pending |

```sh
dmesg | grep -iE 'platform|mib|FAULT_IND|slsi_start|connect_ind|coex|regulatory'
wpa_cli -i wlan0 status
```

If B alone works, platform dependence is established. If A works on some channels, investigate channel-dependent behavior (not necessarily regulatory restrictions). If no management frames leave RAM Linux but stock transmits, prioritize firmware TX/RF initialization. If AP rejects a received request, inspect actual response. If all fail, platform vs coex is still unresolved. Country 00 is a world-domain indicator, not proof of no usable channels.

**Gate:** classify the failure as local TX, response/association, or later WPA stage; identify any reproducible configuration/channel dependency.

### W3 — Isolate coexistence and stock-only vendor initialization (P1)

- [ ] Compare stock and RAM with Bluetooth off/on if supported, keeping W1 configuration and AP fixed. Inventory rfkill, scsc/mif/coex debug interfaces and kernel logs. Compare stock's actual vendor netlink/MIB transactions and daemon startup ordering to RAM.
- [ ] Inspect the available vendor kernel for legitimate board/no-modem coex initialization and relevant platform parsing. Do not infer a missing cellular handshake from fault IDs; this DAP lacks a modem. Bluetooth-off success on stock does not by itself exclude a software coex initialization dependency.
- [ ] Reproduce only a specific observed stock operation with a controlled A/B. If that fixes association, integrate it before firmware startup or association as required and verify WPA completion, DHCP, gateway reachability and reconnect after reboot.

```sh
ls /sys/module | grep -iE 'scsc|mif|modem|wlan'
for d in /sys/class/rfkill/rfkill*; do
    [ -d "$d" ] && { echo "=== $d ==="; cat "$d/name" "$d/type" "$d/state"; }
done
```

**Gate:** association PASS or a documented missing vendor operation supported by the stock comparison.

## Execution order and reporting

Verify the HCF cold-boot load first as specified in the primary plan. A1 and W1 next (collect both during the same stock session); A2 and W2 next; A3 and W3 only as indicated by their respective gates. All six steps are pending; the known restored MIB is not a new fix.

For each experiment record: trial ID, boot/build, exact changed variable, expected result, actual result, relevant log excerpt, interpretation (proven vs unknown), rollback and next step. Save sanitized logs under diag/ or reference external captures. Do not commit vendor binaries, private MACs, credentials or EFS dumps.

After a successful A/B, implement the smallest board-specific initialization change, add a regression test where practical, and rerun both acceptance criteria. Do not label either subsystem fixed on the strength of a software-only state change.
