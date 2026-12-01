# `netif_running()` is false: wlan0 is UP in flags but `state DOWN` without carrier

Boot `14e37346-b2e9-4265-b0df-18c1db831308`.

```
ip link show wlan0
2: wlan0: <NO-CARRIER,BROADCAST,MULTICAST,UP> mtu 1500 qdisc mq state DOWN
    link/ether 40:ed:98:11:11:57
/sys/class/net/wlan0/operstate -> down
/sys/class/net/wlan0/flags     -> 0x1003   (IFF_UP|IFF_BROADCAST|IFF_MULTICAST)
```

`IFF_UP` is set, so `netif_running(wlan0)` is **true** — this is not the cause. The `state DOWN`
shown by `ip` is `netif_carrier_off()`, which is normal for an unassociated station (stock
behaves identically). So the scan-rejection cause is *not* the netdev being down.

With `netif_running` excluded and `slsi_scan()` provably not entered, the remaining gap is the
nl80211 layer itself: kernel `3.18.14-user-g70eb6b8-dirty #102` with a cfg80211/nl80211 that
predates several attributes our probe sends. The reply is most likely an `NLMSG_ERROR` whose
sequence number does not match ours (cfg80211's "ignored" notifications use seq 0), so a
blocking `recv()` keeps waiting forever while the error sits in the socket.

## Cheap decisive test (no kernel work)

Send `TRIGGER_SCAN` and then **read with `MSG_DONTWAIT` in a loop for 3 s, printing every
message's `nlmsg_seq`, `nlmsg_type` and any embedded `NLMSG_ERROR.error`**, instead of blocking
on one `recv()`. If an `NLMSG_ERROR` with `seq=0` and `error=-EOPNOTSUPP/-EINVAL` shows up, the
driver rejected an unsupported attribute and the probe — not the driver — needs fixing. This
is the next thing to run.
