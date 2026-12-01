# Wi-Fi scan: `slsi_scan()` never runs — the request dies in cfg80211, not in the firmware

Boot `14e37346-b2e9-4265-b0df-18c1db831308`, hw9 RAM image. SLSI debug set to 5.

## The decisive negative

`slsi_scan()` (`cfg80211_ops.c:398`) logs at DBG3 on entry:

```c
SLSI_MUTEX_LOCK(ndev_vif->scan_mutex);
SLSI_NET_DBG3(dev, SLSI_CFG80211, "channels:%d, ssids:%d, ie_len:%d\n", ...);
```

With `slsi_dbg_lvl_all=5` and a `TRIGGER_SCAN` issued, **this line never appears**. The driver
also arms a watchdog on every accepted scan: `slsi_scan_ind_timeout_handle()` after
`SLSI_FW_SCAN_DONE_TIMEOUT_MSEC` (15 s, `dev.h:218`) warns
`"Mlme_scan_done_ind not received"` and completes the scan. Waiting 30 s produces **no such
warning either**. So:

- `slsi_scan()` body never executed -> the cfg80211 scan request was never dispatched to the driver.
- Therefore no FAPI `ADD_SCAN` was built, and the `scsc_wlbt` IRQ counts (+12, +7, +21 over three
  attempts) cannot be scan traffic — they are the HIP/mxlog keepalive that runs continuously.
  Retract the earlier reading of IRQ deltas as proof of scan traffic.

## Where the request is lost

Between `nl80211_trigger_scan()` and `rdev->ops->scan`: the usual suspects on this kernel are
`cfg80211_scan()`'s pre-checks — `wdev->scan_req` already set from a previous unfinished scan,
`!netif_running(dev)`, or the `NL80211_EXT_FEATURE_SCAN_RANDOM_SN` handling in a newer
`nl80211` UAPI than the 3.18 cfg80211 accepts. The very first scan of the boot also fails, so a
stale `scan_req` is unlikely; `netif_running` is the cheap one to exclude.

## Next single step

`ip link show wlan0` right before the scan, plus one scan attempt with `n_ssids=0` and no
`SCAN_SSIDS` attribute at all (some backported cfg80211 versions reject an empty nested
attribute with `-EINVAL` and return it only to the *dump* client, which a blocking `recv()`
never sees if the reply is `NLMSG_ERROR` with the wrong sequence match). If `netif_running` is
false, the fix is in our bring-up (we start the service and leave the netdev down).
