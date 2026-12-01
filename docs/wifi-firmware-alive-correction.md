# Correction: the WLBT firmware is alive — IRQ 408 moves on every scan request

Boot `14e37346`, fresh measurement with the counter read correctly (`awk '{print $2}'`, the
first column is `408:`).

```
idle:   t0=103  t6=103  t12=103      <- no traffic when nothing is asked
scan:   before=103  ->  after=107    <- +4 interrupts caused by one TRIGGER_SCAN
```

So `docs/wifi-firmware-dead-after-bringup.md` is **wrong** and is superseded by this file: the
HIP channel is not frozen, it is simply idle-and-quiet, and it wakes on demand. Every
`TRIGGER_SCAN` reaches the firmware and produces interrupt activity.

`hip4_sampler_enable=N` by default — the sampler that would let us read FAPI traffic is off,
which is why there is nothing else to observe.

## What is now the only open question

The scan request reaches firmware (IRQ moves, ACK comes back, `slsi_scan()` runs) but **no BSS
is ever reported and no MLME indication is consumed by the driver** (no watchdog warning, no
results). The remaining candidates, in order of cheapness:

1. The driver discards the firmware's scan indication because it arrives before
   `ndev_vif->scan[...].scan_req` is set in this boot's timing (a race that never happens on
   Android because the service is started much later, after the framework settles).
2. The firmware needs an RF/channel config that only `platform.txt`/`localmib.hcf` would supply;
   both are absent here *and* in stock, so this is unlikely but cheap to test by copying the
   stock `localmib_dbg_ena.hcf` variant into place.
3. `radar`/DFS state: ch 14 has `flags=0x60008` but 1-13 are clean, so unlikely.

## Most valuable next probe

Turn on `hip4_sampler_enable=Y` and read the sampler kfifo after a scan: it records FAPI
messages at the HIP boundary, which tells us whether the firmware *sent* a scan-confirm at all.
That is a single sysfs write plus a read, no kernel work.
