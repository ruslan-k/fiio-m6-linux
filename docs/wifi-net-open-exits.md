# Wi-Fi: where `slsi_net_open` can short-circuit, from the driver source

Driver sources **are** in the tree: `drivers/net/wireless/scsc/` (the earlier "no slsi_*.c"
note was wrong — the directory exists, just not under `drivers/misc/samsung/scsc`).

## `slsi_net_open()` (netif.c:133) — the exact exits

```c
SLSI_INFO(sdev, "%s -- Recovery Status:%d", netdev_name(dev), sdev->recovery_status);  // dev_info -> ALWAYS printed

if (WARN_ON(ndev_vif->is_available))   return -EINVAL;   // second open
if (sdev->mlme_blocked)                return -EIO;      // SCSC_WIFI_STOP notified
slsi_check_rf_test_mode();
err = slsi_start(sdev);                if (WARN_ON(err)) return err;
if (!sdev->netdev_up_count) { slsi_get_hw_mac_address(...); sdev->initial_scan = true; }
ndev_vif->is_available = true; sdev->netdev_up_count++;
```

## What this means for our RAM boot

- The first line of `slsi_net_open` is a plain `dev_info`, not debug-gated, and it carries the
  `phy.:` label. In stock it appears as `slsi_net_open: wlan0 -- Recovery Status:0`.
- In our RAM boot no such line exists, so **the netdev's `ndo_open` never reached line 1**. The
  likely reason is that our `ifconfig wlan0 up` acted on a netdev whose `ndo_open` is not
  SLSI's — or the driver never registered this netdev in this boot at all (wiphy/netdev
  ordering), since `wlan0` was already present with the EFS MAC before any WLAN service ran.
- `mlme_blocked` and `is_available` cannot explain it: both would log a line anyway.

## The single test to run on the next RAM boot

1. `dmesg -C` then `ifconfig wlan0 up`, and grep for `slsi_net_open` (not for "slsi" generally —
   the boot ring may already have wrapped past it).
2. If absent, read `readlink -f /sys/class/net/wlan0/device` and `cat /sys/class/net/wlan0/uevent`;
   if the device path is not `.../scsc_wifibt/...` then we are driving a stale netdev, and the
   fix is to bring down/up after the SLSI service registered — not to change any config file.
3. Only if step 2 shows a genuine SLSI netdev should we look at `cm_if_state` / recovery flags,
   which stock reports as `Recovery -- Status:0 In_Progress:0 -- cm_if_state:2`.
