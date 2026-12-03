# FiiO M6 — audio and Wi-Fi recovery plan

> For installation work, use the [active autonomous boot plan](LINUX-INSTALLATION-PLAN.md). This historical hardware bring-up plan retains its no-write rules.

Updated: 2026-12-01, based on README update 2. Status: neither headphone playback nor Wi-Fi association has passed acceptance. This is a diagnostic and implementation plan, not a claim that either issue is fixed.

## Constraints and acceptance

- Keep stock kernel, ramdisk, DTB and factory/EFS partitions unmodified. All changes belong in the RAM image or host-side tools. Mount stock ext4 read-only with noload; never write factory data.
- Change one variable per experiment; save full timestamped logs and revert changes after each A/B. Use stock Android 1.0.4 as the known-good comparator, ideally the same kernel build, same AP and same audio file. Verify that stock actually passes both tests before using it as reference.
- Audio PASS: repeated ordered three-tone pilot detection at the 3.5 mm jack, then audible stereo music, correct volume/mute, successful stop/reopen. Use a known-good headphone or attenuated line recording setup, initially low volume; validate the capture path on stock first. ALSA RUNNING alone is not PASS.
- Wi-Fi PASS: association, WPA2 handshake (COMPLETED), DHCP address and local gateway connectivity, followed by three reconnects and a cold RAM boot. Test association separately from DHCP.
- No arbitrary GPIO writes, forced I2C operations, firmware replacements from other devices, fake calibration data or speculative FPGA programming.

## Current evidence and ranked hypotheses

| ID | Finding / hypothesis | Status |
|---|---|---|
| A1 | Missing stock HAL/mixer/board analog enable sequence | Highest-priority hypothesis |
| A2 | Codec receives no valid digital signal or DPLL lock; I2S clock/pin/DMA path differs from stock | Open |
| A3 | out_sel only stores a flag or is consumed at a different lifecycle stage; AM_OUT may be normal | Flag changes proven; mux meaning and gate unknown |
| A4 | Shutdown FLL/tristate errors are unsupported ASoC operations or rejected arguments | Plausible; not established as cause of first-stream silence |
| A5 | FPGA bridge required for M6 headphone playback | Low priority; not demonstrated |
| W0 | Main HCF absent from RAM rootfs | Confirmed defect; stock HCF now loads (2348 B file, 2340 B payload); not sufficient for association |
| W1 | PHY/MLME failure (RF initialization, firmware parameters, board state or association request) | Highest priority; FAPI 0x800C and PHY fault 0x801A observed, exact semantics unknown |
| W2 | Stock Android WLAN startup operations missing | Open |
| W3 | AP/security/IE incompatibility | Open until air capture and controlled AP test |
| W4 | Missing optional platform.txt/localmib.hcf/mac.txt | Low priority: absent even in OTA; platform.txt is informational in published source |
| W5 | Country 00 or wrong MAC alone | Low priority: world domain is a valid default; EFS MAC load confirmed |

Clock correction: 98,303,970 / 8 = 12,287,996.25 Hz, versus 12,288,000 Hz at 48 kHz x 256 (about -0.305 ppm). BCLK target is 3.072 MHz (64fs). The separate 90,316,796 Hz PLL reading is not proof that the selected external clock is wrong. The logged rate is a programmed source/divider, not a physical pin measurement.

## Phase 1 — Wi-Fi: retain the fix and localize the remaining fault

### W1. Preserve and verify the HCF fix [P0]

- [ ] Record the actual runtime module parameter locations and values (search /sys/module/*/parameters for base_dir, firmware_variant, firmware_hw_ver, mib_file, local_mib_file, maddr_file).
- [ ] Stage the exact stock HCF in the RAM rootfs before the first WLAN service start, at the path demonstrated by this binary: /system/etc/wifi/wlan.hcf. Preserve the other stock firmware files and directory layout. Do not assume the published source's nested HCF path matches this binary.
- [ ] Verify size 2348 B and SHA256 91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342. Keep its source as a local stock firmware input; do not add proprietary firmware or device-specific files to git.
- [ ] Capture boot-to-scan log confirming HCF payload 2340 B, MLME version 13.2 and hardware version 0xA102. Verify the same on a fresh boot; a supplicant restart need not restart firmware service.
- [ ] Integrate this as a board staging/mount dependency only after reproducing it on a clean RAM boot.

**Exit gate:** HCF load reliably demonstrated. Do not mark Wi-Fi fixed on this evidence alone.

### W2. Obtain a stock-vs-RAM association differential [P0]

- [ ] On stock Android, connect to the same known-good AP. Record kernel build, command line (redact sensitive values), firmware versions/hashes, WLAN init order, relevant module parameters, regulatory/channel flags, and full dmesg from Wi-Fi enable through association.
- [ ] Collect the equivalent RAM logs, including FAPI connect request/confirm/indication where supported. Discover SCSC debug/UDI/proc interfaces from the actual kernel; do not assume a particular node exists.
- [ ] Capture the exchange using an independent monitor-mode adapter on the AP channel, plus AP logs if possible. Match frames by MAC and timestamp; record authentication, association, response status, retries and EAPOL.
- [ ] Correlate FAPI 32780 (0x800C) and PHY fault 0x801A args 2/3 with the actual transaction. Do not assign meaning to numeric firmware fault IDs without a matching decoder or reference.

Decision:
- AP sends status 1: inspect association request IEs against the stock request and AP policy.
- No authentication or association transmission while stock works: investigate firmware/PHY setup and WLAN start sequencing, not passwords.
- Authentication succeeds but association is not transmitted: inspect MLME connect request and firmware result.
- AP sends success but client fails: investigate driver indication parsing, firmware state and security setup.
- Association succeeds but EAPOL fails: inspect WPA parameters; DHCP is a later stage.

**Exit gate:** Identify the first divergent stage using positive stock capture and negative RAM capture, not supplicant status alone.

### W3. Isolate AP/security and reproduce stock WLAN initialization [P1]

- [ ] A/B same AP with isolated test SSID: 2.4 GHz, 20 MHz, channel 1 or 6, WPA2-PSK/CCMP only, PMF off, no WPA3 transition. Then a temporary isolated open SSID; remove after testing.
- [ ] Compare PHY capabilities and actual channel flags (iw reg get, iw phy if available); global 00 alone is not a fault. Do not force unsupported or unlawful regulatory settings.
- [ ] Inspect stock init scripts, vendor Wi-Fi HAL and supplicant invocation for power/rfkill, country, vendor nl80211/private commands, firmware selection and startup ordering. Compare with the current RAM board launcher.
- [ ] Replay only identified, necessary and reversible stock operations, one at a time. If a stock-only MIB or RF configuration is demonstrated, stage the exact original file read-only before service startup.
- [ ] Do not invent platform.txt, localmib.hcf or mac.txt: published slsi_print_platform_id only logs identification; missing optional files present in neither OTA nor stock runtime are not a demonstrated cause.

**Exit gate:** first successful association, then handshake, DHCP and repeatability. If still failing, preserve paired traces and investigate the matching firmware/driver MLME path before modifying the player.

## Phase 2 — Audio: compare known-good analog/digital state

### A1. Obtain a stock Android playback baseline [P0]

- [ ] Play the same ordered pilot on stock Android at safe volume, using the same jack/capture setup. Record which PCM endpoint and format AudioFlinger/HAL actually uses (dumpsys media.audio_flinger, /proc/asound/card*/pcm*p/sub*/hw_params and status when accessible).
- [ ] Snapshot idle, RUNNING and post-stop: all ALSA controls (tinymix/amixer), dmesg, clock parent/rate/enable counts, GPIO/pinctrl and regulator summaries where exposed, DAPM widgets/routes, codec sysfs attributes and register readbacks. Repeat the same snapshots on RAM Linux.
- [ ] Inspect stock audio HAL binaries, init rc files, mixer_paths and audio policy for out_sel, es9018, audio_bridge, DAC_AMP_POWER__, mute and jack routing. Trace opens/ioctls/sysfs writes from the relevant stock audio process if permissions and tools allow; correlate with playback.
- [ ] Determine whether AM_OUT is normal, whether the jack event is necessary, whether fpga_en is disabled even during audible stock playback, and whether stock logs the same FLL/tristate failures.

**Exit gate:** a known-good stock recording and a state differential with at least one concrete candidate. If stock cannot be instrumented or does not play, record that limitation explicitly.

### A2. Identify codec lock, mute and power differences [P0]

- [ ] Use /sys/kernel/debug/regmap/4-0048-codec_es9018_regmap/registers. The RAM driver reports readable changing values (07: 83->80->83, 0e: 8a->09 while running). These are observations, not decoded register meanings.
- [ ] Inspect cache_bypass semantics in the running kernel; prefer driver-owned reads. If using bypass, save the original setting and restore it immediately; avoid changing a driver-wide flag during concurrent transactions. Use only documented readable, non-destructive registers. Do not repeat the raw /dev/i2c-4 I2C_SLAVE_FORCE dump: ENXIO is real, its cause is not established.
- [ ] Compare known-good stock vs RAM reset, power, soft mute, amplifier/charge pump, input selection and digital clock/lock state using a verified ES9018Q2C register map or stock differential. If clock status is not exposed, use a properly referenced high-impedance scope/logic analyzer only at identified test points.
- [ ] Compare I2S data, BCLK, LRCLK and actual DAC MCLK if needed. Validate 48 kHz first, then 44.1 kHz as a separate controlled experiment. Do not enable unrelated clock gates based on names.
- [ ] Check actual mixer control DAC_AMP_POWER__ and left/right mute values against stock. Record numeric control IDs, types, access and values; do not brute-force registers or set maximum volume.

Decision: digital lock/data missing -> investigate PCM endpoint, clock parent/pinmux and DAI format; digital signal valid but analog state differs -> reproduce the stock power/mute/routing sequence. No differential -> inspect external jack mux/amp and capture path.

### A3. Reconstruct and implement the minimum stock sequence [P1]

- [ ] The existing pre-open and RUNNING out_sel tests only changed/logged the flag, not the mux. Do not repeat identical writes as a proposed fix. Compare stock and RAM out_sel behavior; only if a distinct lifecycle question remains, perform a separate fresh-boot 0/1 A/B and open/configure/start/stop-separated PCM test with identical pilot.
- [ ] If available, use function tracing or offline disassembly of the stock kernel image to locate the out_sel store handler, link enable, mute and GPIO/regmap writes. Establish whether flag is read at probe, stream startup or only in a separate analog stage.
- [ ] Verify FLL and tristate callback availability/arguments. Published soc-core.c returns -EINVAL when callbacks are absent; this is a plausible explanation, not proof. Compare first playback after a fresh boot with subsequent playback. A failure occurring only at shutdown cannot explain prior first-stream silence.
- [ ] Reproduce the smallest observed stock operation sequence via an opt-in board-specific RAM script, with exact rollback, before integrating into ALSA player startup/shutdown. Keep low gain and mute during power sequencing, unmute only after successful preparation.
- [ ] FPGA remains out of scope unless stock proves dependency. Search M6 DTB and stock init/HAL for real consumers and sysfs/ioctl ABI. Never send arbitrary strings or firmware to debug/boot. A read-only fpga_en and accepted debug write do not establish that bridge is required or enabled.

**Exit gate:** ordered pilot PASS on RAM, followed by music, left/right output, mute/volume, three stop/reopen cycles and cold boot. If no userspace-visible control can reproduce the proven missing operation, document the exact unavailable interface as a blocker; do not flash or claim a software fix.

## Evidence and integration

- Save one evidence bundle per trial: test ID, boot type, kernel build, input hashes, command sequence, before/after state, full kernel log, capture result, and verdict (PASS / FAIL / INCONCLUSIVE).
- Keep raw MACs, SSIDs, credentials, factory contents and proprietary images out of public git. Commit redacted logs or summaries and scripts only.
- Proposed changes after evidence: board HCF staging and mount ordering; narrowly scoped stock-derived audio initialization; regression checks under player/tests if that source tree is available. Do not alter common audio/network code without proving the fault belongs there.
- Update README after each gate; distinguish measured results, upstream-source facts and hypotheses. No kernel rebuild or partition flashing is planned.

## Reference code

The public FiiO M6/M7/M9 tree is useful but is not proven byte-for-byte identical to the running kernel, and it omits the private ES9018 driver.

- [mx140_file.c](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/misc/samsung/scsc/mx140_file.c): direct filesystem loading, variant-specific paths.
- [mgt.c](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mgt.c): optional MIB load, MAC fallback, informational platform file, firmware country/capabilities.
- [dev.c](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/dev.c): default HCF names and world regulatory domain.
- [soc-core.c](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/sound/soc/soc-core.c): unsupported DAI callbacks can return -EINVAL.
- [i2s.c](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/sound/soc/samsung/i2s.c): RCLK/PSR configuration.
- [Existing diagnostic tools](diag/README.md).

**Immediate next session:** W1 cold-boot verification; W2 stock/RAM association capture; A1 stock audio baseline. These are independent and provide the highest information gain with the current evidence.
