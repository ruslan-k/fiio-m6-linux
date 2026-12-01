# Wi-Fi: nl80211 present, TRIGGER_SCAN hangs the netlink recv, PHY fault fires

Boot `d5acdff5-...`, 2026-12-01 19:2x.

## Measured

```
nl80211      family id=19            (present; cfg80211 family absent, wildcard dump EINVAL)
wlan0 ifindex=2  rfkill soft=0 hard=0
NL80211_CMD_TRIGGER_SCAN sent -> no ACK, recv() blocked in __skb_recv_datagram
  /proc/<pid>/stack: __skb_recv_datagram <- netlink_recvmsg <- compat_SyS_recvfrom
dmesg at the same moment:
  slsi_rx_debug: FAULT_IND: |cpu PHY|id 0x801A|arg 0x00000003|count 1|timestamp 4261209746
```

## Reading

- nl80211 exists, so a raw `wpa_supplicant -Dnl80211` is *not* blocked by a missing family.
- But `TRIGGER_SCAN` never answers: the generic-netlink request gets no reply at all, and
  exactly then the driver emits `FAULT_IND 0x801A arg 3` from `slsi_rx_debug`
  (`kworker` context — i.e. on the RX path, not from our syscall). So the scan command
  reaches the WLBT firmware, the firmware hits a PHY fault, and the channel is never
  completed — the netlink request stays unanswered. `FAULT_IND` was a side effect we saw
  all along; here it correlates with the scan itself.
- This is why no supplicant has ever produced scan results on this unit under Linux.

## Correction to earlier notes

Earlier I wrote "the driver may stop after Read Local Version" / "transport desync" as
Wi-Fi causes. Both are false: the WLAN path is not stuck in HCI parsing, it is answered by
`slsi_rx_debug` with a PHY fault and a silent netlink request. Keep `docs/wifi-core-up-association-missing.md`
and this file together; treat `docs/wifi-phy-fault-on-stock-android.md` as corrected by the
owner's statement that Wi-Fi works in stock Android.

## Why scan hangs but Android works

Unknown, and this is the one question worth spending effort on. Candidates, ordered:
1. Stock starts the WLAN service with a different service sequence (`slsi_sm_wlan_service_start`)
   before any scan, and that sequence programs channel/RF config our path never runs.
2. Stock's first scan happens after a firmware download whose completion is awaited; ours
   races the WLBT core which is already up for Bluetooth.
3. The `localmib_dbg_ena.hcf` (14 bytes) or `hydra_config.sdb` (328 KB) that stock also has
   is loaded by the Android WLAN service, not by the kernel.

## Next single step

Capture the stock positive trace (E1): with Wi-Fi on in Android, record the `slsi_*` /
`FAULT_IND` / scan lines from `dmesg` while the phone associates, then diff the *sequence*
against this RAM boot. Nothing else is worth doing before that comparison exists.
