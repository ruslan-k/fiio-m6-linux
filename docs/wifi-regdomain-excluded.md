# Regulatory domain is NOT the problem: all 14 channels enabled, 0 disabled

Boot `14e37346`, `NL80211_CMD_GET_WIPHY` dump decoded by hand (this kernel omits `NLA_F_NESTED`
on old attrs, so generic parsers and my first three attempts all read garbage).

```
ch  1 2412 MHz flags=0x0     maxpwr 2000
ch  2 2417 MHz flags=0x0     maxpwr 2000
...
ch 11 2462 MHz flags=0x0     maxpwr 2000
ch 12 2467 MHz flags=0x0     maxpwr 2000
ch 13 2472 MHz flags=0x0     maxpwr 2000
ch 14 2484 MHz flags=0x60008 maxpwr 1700
TOTAL=14  DISABLED=0
```

So the wiphy is fully populated: `BANDS SUPPORTED -> 2.4:'Y' 5:'N'`, 14 channels, none
`IEEE80211_CHAN_DISABLED`. **The "empty scan because of the regulatory domain" hypothesis is
dead**, and so is every channel/band theory. (For the record: `cfg80211: Calling CRDA to update
world regulatory domain` at boot is cosmetic on this kernel; CRDA is not what gates the scan.)

## Where this leaves the scan

Solid facts, in order:

1. `TRIGGER_SCAN` is accepted: `NLMSG_ERROR seq=500 err=0 (ACK)`.
2. cfg80211 only ACKs after `rdev->ops->scan()` returns, so `slsi_scan()` ran.
3. All channels are enabled, so it is not a channel filter rejecting everything.
4. The driver's 15 s `Mlme_scan_done_ind not received` watchdog never fires.

Point 4 is the one to explain. If `slsi_scan()` had taken its normal path,
`ndev_vif->scan[SLSI_SCAN_HW_ID].scan_req = request` would be set and the watchdog would be
armed — and it would have fired within 30 s of our test. It did not. So `slsi_mlme_add_scan()`
returned a positive "nothing to be done" and cfg80211 was told the scan finished immediately
with zero results.

`slsi_mlme_add_scan()` returning positive means the FAPI MLME add-scan was rejected *locally*
without an error code — most plausibly `sdev`/`ndev_vif` not in the state it expects: the
netdev was never `slsi_netdev_activate`d with an active `FAPI_MLME_IF` for scan. In other words
**we start the WLAN service but never activate the vif** (no `ACTIVATE`/`CONNECT` MLME was ever
sent — we only ping the scan API).

## Next single step

Send the FAPI vif activation the way a supplicant does it: bring the interface up, then issue
an `NL80211_CMD_AUTHENTICATE` or simply run a real `wpa_supplicant -Dnl80211` against the
control socket and watch `sap_mlme` for a non-scan MLME message. If `ACTIVATE` is what is
missing, the scan will start returning results immediately, and the association path opens too.
