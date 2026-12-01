# Wi-Fi: WEXT is unsupported, scan returns EINVAL, radio unblocked

Boot `d5acdff5-...`, 2026-12-01. Probe `diag/btstack-scsc/wscan.c` (static musl, no deps).

## Result

```
SIOCGIWRANGE rc=-1 errno=22 (Invalid argument) len=568
SIOCSIWSCAN rc=-1 errno=22 (Invalid argument)
SIOCGIWSCAN rc=-1 errno=22 (Invalid argument) len=4096
```

## What that means

- The interface exists (`DRIVER=scsc_wlbt`, OF node `/scsc_wifibt@10580000`) and has a live
  `phy0`, but the driver exposes **no WEXT handlers** — every legacy ioctl returns
  `EINVAL`. So the old `ifconfig`/`iwconfig` route (and the vendor `wpa_supplicant -Dwext`)
  is a dead end on this kernel; only nl80211 (`-Dnl80211`) can drive it.
- `/sys/kernel/debug/ieee80211/phy0/` does not exist (debugfs not mounted or cfg80211 debug
  not enabled), so there is no out-of-band scan trigger to use instead.
- rfkill is **not** the cause: `rfkill0 phy0 soft=0 hard=0`.
- `/proc/driver/mxman_info` reports the core STARTED with `RF version 0x20b0` and WLBT FW
  `O|3288|2018-09-25|maxwell_dXX_dXX_univ3`, so firmware and RF are up.

## Consequence for the plan

The only remaining software path is nl80211: run the vendor `wpa_supplicant -Dnl80211`
with a RAM-only profile and read `SCAN`/`SCAN_RESULTS` over its control socket. A scan that
returns BSS entries proves PHY/MLME is functional and reduces the problem to credentials and
association; a scan that returns nothing with the core healthy and rfkill clear points at the
SLSI/cfg80211 side, for which we have **no driver sources** in the kernel tree we hold
(`drivers/misc/samsung/scsc` has SCSC core only, no `slsi_*.c`).
