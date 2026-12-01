# Stock Android positive Wi-Fi trace (working association)

Captured 2026-12-01 ~19:2x from Android 1.0.4 with Wi-Fi connected to `hellyeah`
(BSSID `fc:34:97:8b:0a:c0`, ch 2432 MHz, RSSI -43, DHCP complete at t+0.3 s).
Full `dmesg` is private; the SL/JSC lines below are the useful extract.

## The exact WLAN bring-up sequence Android performs

```
32.032  slsi_net_open: wlan0 -- Recovery Status:0
32.035  mx140_request_file: /system/etc/wifi/mx140/conf/wlan/platform.txt  -> NOT FOUND
32.035  slsi_print_platform_id: Platform ID file NOT found      <- tolerated
32.037  slsi_sm_wlan_service_open: Open WLAN service
32.037  __mxman_open: Already opened: users=2
32.067  slsi_sm_wlan_service_start: Recovery -- Status:0 In_Progress:0 -- cm_if_state:2
32.067  slsi_sm_wlan_service_start: Allocate mifram
32.067  slsi_sm_wlan_service_start: Start HIP
32.067  slsi_sm_wlan_service_start: Starting WLAN service
32.074  scsc_mx_service_start:
32.119  mx140_request_file: .../localmib.hcf -> NOT FOUND   <- tolerated
32.123  FAULT_IND |id 0xC031|arg 0x2004|   and   |id 0x0053|arg 0x13C3|count 35  <- before assoc
32.126  slsi_start: === Version info from the [MIB] ===
32.126  slsi_start: HW Version : 0xA102 (41218)
32.126  slsi_cfg80211_update_wiphy: BANDS 2.4:'Y' 5:'N'
32.126  slsi_cfg80211_update_wiphy: HT:'Y' VHT:'N' HT cap 0x016f ampdu_density 5 factor 3
32.129  mx140_request_file: /system/etc/wifi/conf/wlan/mac.txt -> NOT FOUND
32.144  slsi_get_hw_mac_address: loaded from /efs/wifi/.mac.info: 40:ED:98:11:11:57
33.371  slsi_lls_set_stats: mpdu_size_threshold:128, aggr_stat_gathering:1
35.669  FAULT_IND 0x801A arg 3 count 1      <- AFTER association, during traffic
37.856  FAULT_IND 0x801A arg 3 count 6
45..    FAULT_IND 0x00F7 arg 0x20045/0x2008E/0x2008B
```

## The two conclusions that matter

1. **`0x801A arg 3` is not the failure.** In a working association it appears only
   *after* `slsi_net_open`/service start and during traffic. So our earlier read of it as a
   defect signal was wrong, and the owner's "Wi-Fi works in Android" is fully consistent
   with every log line we have.

2. **The WLAN service is entered by `slsi_net_open` (opening the netdev), and the whole
   `slsi_sm_wlan_service_*` sequence plus `slsi_start` MIB programming happens inside it.**
   In our RAM boot `ifconfig wlan0 up` returned 0 with **no** `slsi_net_open` line and no
   `slsi_start` — i.e. the netdev was flipped up without the SLSI service sequence running.
   That is the concrete difference to chase: something between `dev_open` and
   `slsi_net_open` short-circuits in our boot.

Also note the files Android *does not* need: `platform.txt`, `mac.txt`, `localmib.hcf` are
all missing and tolerated; MAC comes from `/efs/wifi/.mac.info` (SELinux denies the read but
the value still loads). So our boot does not lack any config file — do not chase MIB/mac
files again.

## Next single step

In RAM Linux: bring `wlan0` up and read `dmesg` for `slsi_net_open`; if absent, check
whether the netdev's `dev_open` path in this kernel requires `scsc_wlbt` state that our
minimal init never sets (`cm_if_state`), then trigger a scan while watching whether
`slsi_start` appears at all. This is now a narrow, one-variable question.
