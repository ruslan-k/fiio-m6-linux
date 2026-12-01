# Wi-Fi on hw9: the full WLAN service DOES start — earlier "no slsi_net_open" was a stale observation

Boot `14e37346-b2e9-4265-b0df-18c1db831308` (2026-12-02, `fastboot boot` hw9 RAM image).
Driver stack: `slsi_dev_load` -> `slsi_wlan_service_probe` -> `slsi_dev_load: Maxwell Wi-Fi
driver loaded successfully`.

## `ifconfig wlan0 up` produces the complete stock sequence

```
14.527  slsi_net_open: wlan0 -- Recovery Status:0
14.527  /data/.psm.info is not exist.
14.528  mx140_request_file: .../platform.txt  -> NOT FOUND   (tolerated)
14.545  slsi_sm_wlan_service_open: Open WLAN service
14.553  scsc_mx_service_open
14.590  platform_mif_map: virt ... phys 58800000
14.606  platform_mif_register_irq: MBOX irq 408, WDOG irq 508
14.625  __mx140_file_download_fw: firmware_variant=mx140 ()
14.648  fwhdr_parse_v02 / FW HEADER v0.2
14.749  fw_init: Firmware BUILD_ID: O|3288|2018-09-25|maxwell_dXX_dXX_univ3|java-dualb
14.755  mxlog_thread_start
14.765  mxlog_init: Loaded 234637 bytes of log-strings from common/log-strings.bin
14.787  platform_mif_reset: AP: product_i...
14.868  slsi_sm_wlan_service_start: Recovery -- Status:0 In_Progress:0 -- cm_if_state:2
14.892  Allocate mifram
14.899  Start HIP
14.906  hip4_init: Loading MIB into shared memory, size (2340)
14.923  Starting WLAN service
15.013  mx140_request_file: .../localmib.hcf -> NOT FOUND   (tolerated)
15.029  FAULT_IND 0xC031 arg 0x2004   <- same line stock prints, harmless
15.030  slsi_start: HW Version : 0xA102 (41218)
15.030  slsi_cfg80211_update_wiphy: BANDS 2.4:'Y' 5:'N'; HT:'Y' VHT:'N'; HT cap 0x016f
58.027  slsi_get_hw_mac_address: MAC loaded from /efs/wifi/.mac.info: 40:ED:98:11:11:57
58.117  FAULT_IND 0x0053 arg 0x13C3 count 35
```

This is byte-for-byte the same service sequence stock Android runs, including both FAULT_IND
lines. **The WLAN service is up and cfg80211 has been programmed.**

## Correction of two earlier claims

- "In RAM `ifconfig wlan0 up` never reaches `slsi_net_open`" — **wrong**. It does, from the
  very first attempt in this boot. The earlier negative came from a session whose ring buffer
  had already rolled over / where the call predated `dmesg -C`.
- "The scan hangs because the service never starts" — invalid now: the service starts.

## What still fails

`NL80211_CMD_TRIGGER_SCAN` gets no ACK (probe prints `wlan0 ifindex=2 family=19` and then the
10 s kill fires). So the failure is **below cfg80211**, in the SLSI scan path or the firmware's
response to it — not in service bring-up and not in WEXT/netlink plumbing.

## Next

Trigger a scan and dump the *driver's* view: `slsi_scan_*` trace plus whether firmware any
response arrives (`SCSC_RX`-equivalent), i.e. whether the MBOX IRQ (408) fires at all after
the scan request. If no interrupt arrives, the next suspect is the shared-memory/HIP path in
our boot, not Wi-Fi logic.
