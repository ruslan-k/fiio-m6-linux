# Wi-Fi scan: ACK comes back clean, and `slsi_scan()` still never runs

Boot `14e37346-b2e9-4265-b0df-18c1db831308`. Probe rewritten to send `TRIGGER_SCAN` with
`NLM_F_ACK` and then **drain non-blocking**, printing every netlink message:

```
send=28 errno=0 seq=500
MSG NLMSG_ERROR seq=500 err=0 (ACK)      <- the kernel accepted the request
drain done
```

mac80211/cfg80211 only sends the ACK **after** `rdev_scan()` returns (`scan.c:1297` ->
`nl80211_send_scan_start()`), and `rdev_scan()` is a direct call into
`rdev->ops->scan == slsi_scan`. So:

1. `slsi_scan()` really is being invoked — my previous "never enters slsi_scan" reading was
   wrong, because the ACK proves the opposite.
2. It evidently takes the early-out path that returns without logging, or logs at a level that
   is not compiled in here:
   - `SLSI_NET_WARN` / `SLSI_NET_INFO` are `dev_warn`/`dev_info` and would print — so it is
     not "Rejecting scan request as last scan is still running" (`scan_req` non-NULL);
   - the DBG3 line needs `CONFIG_SCSC_WLAN_DEBUG`; the `slsi_dbg_lvl_*` params react to decimal
     writes (`echo 9` accepted, hex rejected with "failed to convert"), but no DBG3 line appears
     for a clean scan, so **the debug build is not what is running** (`#102` stock image).
3. Result: the scan is accepted, the 15 s watchdog (`slsi_scan_ind_timeout_handle`,
   `Mlme_scan_done_ind not received`) never fires either — which means `scan_req` is **NULL**
   when the timeout runs, i.e. `ndev_vif->scan[SLSI_SCAN_HW_ID].scan_req` was never set, i.e.
   `slsi_mlme_add_scan()` returned a non-zero, positive value ("nothing to be done") and
   cfg80211 got `cfg80211_scan_done(request, false)` immediately.

## Consequence

The scan completes instantly with zero results, which is exactly what an empty-result `iw scan`
looks like — and our probe then blocks in a `recv()` waiting for a dump that cfg80211 already
delivered on a different socket state. **The Wi-Fi scan path is not hung; it returns empty.**

That reframes the task: an empty scan on a working radio usually means the band is not enabled
for the active regulatory domain. Check `cfg80211: Calling CRDA to update world regulatory
domain` from boot — if CRDA never supplied a domain, `IEEE80211_CHAN_DISABLED` is set on every
channel and SLSI's `slsi_update_supported_channels_regd_flags()` disables the whole band.

## Next single test

Read `/sys/class/ieee80211/phy0/...` regulatory state and `iw reg get`-equivalent: dump the
wiphy's channel flags via `NL80211_CMD_GET_WIPHY`; if the 2.4 GHz channels are `DISABLED`,
set the regdomain (`iw reg set <country>` equivalent, `NL80211_CMD_REQ_SET_REG`) and repeat the
scan. That is a userspace action, allowed by the project rules.
