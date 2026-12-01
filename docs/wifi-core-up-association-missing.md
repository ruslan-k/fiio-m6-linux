# Wi-Fi state on hw9 (2026-12-01): core is up, association is what fails

Boot `d5acdff5-3b63-4432-9ba1-336ac338e141`, kernel `3.18.14-user-g70eb6b8-dirty`,
uptime ~8300 s at probe time.

## Measured, this boot

```
/sys/module/scsc_wlan, scsc_mx, scsc_bt, scsc_mx140_clk, scsc_platform_mif   present
/proc/driver/mxman_info/mx_rf_hw_ver   RF version: 0x20b0
/proc/driver/mxman_info/mx_release     O|3288|2018-09-25|maxwell_dXX_dXX_univ3|java-dualb
dmesg: mxman_print_versions  RF_CHIP_VERSION 0x20b0: S610 (0xb0), EVT2.0
dmesg: __mxman_open           Already opened: users=3      <- STARTED state
wlan0: <NO-CARRIER,BROADCAST,MULTICAST,UP> link/ether 40:ed:98:11:11:57
/sys/class/ieee80211: phy0
/system/etc/wifi/mx140.bin            1 360 044 B
/system/etc/wifi/mx140/conf/wlan/wlan.hcf  2348 B sha256 91954717...b342 (matches Android)
localmib.hcf                          absent (same as working Android)
ifconfig wlan0 up                     RC=0, no new SCSC/slsi/MIB lines
```

## What this changes

The earlier note "dmesg has zero driver lines, the driver never runs" was wrong for this
boot: the SCSC core is **STARTED** (`users=3`, BT had opened it) and WLAN has a live wiphy
with the stock MAC. Firmware, RF version and configuration files are all present and match
stock.

So the failure is **not** firmware loading and **not** driver bring-up. What never happens
is scan → association. That makes the E2 premise in
`plans/2026-12-01-wifi-analysis.md` (too-early `wlan0 up` competing with the shared core)
weaker than assumed: here the core was already up for another user, and the interface still
never turned into an associated station.

## Next probe (single, reversible)

Run the vendor supplicant against this already-open interface and read `SCAN` /
`SCAN_RESULTS` / `STATUS` — if scan returns results, the PHY path works and the problem is
MLME/WPA; if scan returns nothing while the core is healthy, compare the exact scan command
with the stock Android trace (E1) before touching anything else.
