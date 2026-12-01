# Wi-Fi scan: IRQ 408 rises on every scan attempt — the request reaches the firmware

Boot `14e37346-b2e9-4265-b0df-18c1db831308`, hw9 RAM image, 2026-12-02.

## Instrumentation that finally worked

The SLSI debug gate is a plain decimal module parameter, not hex:

```
echo 5 > /sys/module/scsc_wlan/parameters/slsi_dbg_lvl_all     # RC=0, reads back 5
echo 0xffff > ...                                              # silently ignored
```
(Driver: `debug.c:246` `slsi_dbg_set_param_cb`, `slsi_decstr_to_int` accepts only `[+-]?[0-9]+`.)

## Measured: interrupt counter as a liveness probe

```
/proc/interrupts, GIC 408 scsc_wlbt
  after boot + service start .......... 25
  after 1st TRIGGER_SCAN attempt ...... 37   (+12)
  after 2nd TRIGGER_SCAN attempt ...... 44   (+7)
```

So each `NL80211_CMD_TRIGGER_SCAN` produces a burst of `scsc_wlbt` interrupts: the command
does reach the WLBT firmware and the firmware does interrupt the AP. Combined with
`slsi_start` reporting `HW Version 0xA102` and `sap_mlme_version_supported: Reported version: 13.2`,
the scan path is alive end-to-end on the wire.

## What is still broken

The netlink request never gets a reply (`recv()` stays blocked, no `NLMSG_ERROR`, no
`NLMSG_DONE`). `wlan0` RX/TX counters stay at zero, but that is expected for a scan (no data
frames yet). So the failure is in the **cfg80211 → netlink reply direction**, or in whatever
synchronises the scan completion on this old kernel (3.18.14, backported cfg80211), not in the
firmware or the service bring-up.

Note: the kernel is `3.18.14-user-g70eb6b8-dirty #102`. Old cfg80211 + newer userspace
expectations is a classic source of "request accepted, dump never completes". Next check is
whether the same TRIGGER_SCAN works through a host tool compiled against this kernel's
nl80211 UAPI (e.g. `iw` from the era), which would separate a malformed probe from a real
driver bug.

## Note on probes

`wscan_nl` sends the correct attributes for `TRIGGER_SCAN` (nested `SCAN_SSIDS` with one
zero-length wildcard SSID). If `iw scan` on the same boot also hangs, the probe is exonerated.
