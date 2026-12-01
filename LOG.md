# FiiO M6 Linux — working log

Chronological record of what was tried on the device and what it produced.
Newest entry first. Every entry states: change, evidence, outcome, rollback.

---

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
