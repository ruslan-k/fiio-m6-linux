# FiiO M6 Linux — working log

Chronological record of what was tried on the device and what it produced.
Newest entry first. Every entry states: change, evidence, outcome, rollback.

---

## 2026-12-01 (hw8: recovery harness and corrected evidence)

This entry supersedes earlier path/causality claims; older entries remain as history.

- **Guard:** source requests a reboot after 120 seconds unless a verified SSH
  session writes `/run/m6-boot-accepted`. Accepted hw7 session survived beyond
  500 seconds with the same kernel boot UUID. Repeated prior fastboot returns
  are not evidence of a load-induced USB defect.
- **MIB:** traced `mgt.c:631-634` into `mx140_file.c:120-130`. Actual input is
  `/system/etc/wifi/mx140/conf/wlan/wlan.hcf`, already present on read-only stock
  system; SHA-256 is `91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342`.
  Removed flat `/system/etc/wifi/wlan.hcf` overlay. `platform.txt` is used for
  a printed platform ID (`mgt.c`), not proof of missing RF calibration.
- **RAM lifecycle:** mount `/run` and `/tmp` before staging files. Old Wi-Fi
  factory MAC copy was independently equal to this unit's EFS source, so a bad
  Wi-Fi MAC is not established by the mount-order finding.
- **WPA:** package local ARM32 vendor libraries, loader, supplicant and static
  control helpers into `/opt/m6-wpa`, stage them to `/run/m6-wpa` on every boot.
  The packer rejects profiles, symlinks and non-ARM ELF; no PSK is bundled.
- **Bluetooth:** node missing from `/dev` despite existing `scsc_h4_0` sysfs
  class. Create it from `dev_t` (observed 246:0) and copy only this unit's own
  EFS Bluetooth address into `/efs/bluetooth/bt_addr` in RAM. HCI/RF/pairing not
  tested yet at this checkpoint; no Bluetooth success claimed.
- **Offline:** four regression tests failed before changes; then boot suite
  19/19, M6-pattern suite 33/33 (includes boot suite), WPA suite 1/1; no skips.
- **Fresh hw8 boot:** strict SSH pin taken from a fresh successful ADB pull,
  PID 1/image/cmdline checked, guard accepted at 34.51 s uptime. Runtime present
  without manual restaging; packaged/staged supplicant SHA-256 both
  `8a0ea67f5542c8915582e0e697293f73b835477e5e5d8170cdbe757456be3c5b`.
  MIB payload 2340 bytes loads; Bluetooth device node and own address are present.
- **Image:** RAM adapter SHA-256
  `09a1250c5d11ed7695462f8dbf1280cf3a5bb6dd93a2aa1bf8867030fa19dc75`.
- **PCAP reanalysis:** parsed radiotap + 802.11 address fields directly: old
  capture has 393 packets (332 beacons, 45 probe requests, 16 probe responses),
  zero frames mentioning the target address. Capture overlap with an actual
  connect attempt and a positive RF capture control were not proved; do not
  extrapolate to "M6 never transmits". Counts are not EAPOL/association proof.
- **Audio corrections:** one early test had no fixture and PCM stayed closed.
  Two valid tests reached RUNNING and changed 07/40, but 00/0e differed across
  boots. Line 41 was register 0x28, not 0x2a. Zero amp-named gate count and a
  nominal DAC lock bit do not prove either analog amplifier power or sample data.
  The microphone recording was not proven synchronized; physical output remains
  unverified, not conclusively disproved by that recording.
- **Rollback:** boot preserved hw7 RAM adapter or reboot to stock. No partition
  flashing, formatting, kernel rebuild or cross-unit calibration/IDs.

## 2026-12-01 (update 3)

### Audio

| Change | Evidence | Outcome | Reverted |
|---|---|---|---|
| Live codec registers via regmap `cache_bypass=1` | idle `07:83 0e:8a 40:42`; streaming `07:80 40:41` | chip answers real I2C reads and changes with stream state | no change made |
| Raw `/dev/i2c-4` probe to 0x48 | `ENXIO` on every register while regmap works | bus owned by driver; raw probes must go through regmap | none |
| `out_sel=1` written before first PCM open | dmesg still `OUT MUX Enable AM_OUT`, `line_flags == 0` | debug attribute does not take part in mux selection | `out_sel=0` |
| Stock `media-headset` path (DAC_AMP_POWER_TEST On, route-ap, mute off) | mic recording | no audible tone | controls restored |

Note: earlier this session an earlier `0e:8a -> 09` transition was observed while
a stream was active; the later careful run (bypass enabled) shows `0e` stable at
`8a` and only `07` and `40` moving. The `09` reading is not reproduced.

### Wi-Fi

| Change | Evidence | Outcome | Reverted |
|---|---|---|---|
| Stage stock `wlan.hcf` via bind-mounted rootfs | `Loading MIB into shared memory, size (2340)`, `MLME 13.2`, `HW 0xA102` | MIB loads; association still rejected | bind mount kept for the session |
| Restart supplicant | `Connect failed. FAPI code:32780` every attempt, `FAULT_IND id 0x801A arg 3` | firmware-side rejection | daemon restarted |
| Raise `slsi_dbg_lvl_all` | no new detail | not useful at this level | restored |

Missing per the driver's own log: `mx140/conf/wlan/platform.txt`,
`conf/wlan/localmib.hcf`, `conf/wlan/mac.txt` — none ship in the OTA.

## 2026-12-01 (update 2)

- `scsc_mx` MIB path confirmed; `wlan.hcf` absent from the mounted image.
- EFS MAC pickup confirmed (`/efs/wifi/.mac.info` → `40:ED:98:11:11:57`).
- Ruled out: MAC change, BSSID pinning, `SET country`, daemon restart, link down/up.

## 2026-12-01 (update 1)

- Audio ruled out: Master volume 80..255, `DAC_AMP_POWER_TEST`, `AudioMixer CH1`
  (Mixer En + `DOUT Select AIF4IN`), `h2w`, `hw:0,1`, `out_sel`.
- `aplay` exits 0 and PCM reaches RUNNING; nothing audible.
- Measured with a USB webcam mic and a three-tone pilot; ordered detection never fired.
