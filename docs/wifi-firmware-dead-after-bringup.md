# Firmware is dead after bring-up: IRQ 408 stops counting, and that explains the empty scan

Boot `14e37346`. SLSI service starts fully (see `wifi-service-starts-scan-fails.md`), then:

```
grep scsc /proc/interrupts      -> 408: 97
sleep 5; grep scsc /proc/interrupts -> 408: 97     # zero interrupts in 5 s
```

A live WLBT link with HIP traffic produces interrupts continuously. It does not, so after
service start the WLBT firmware/hip path stops communicating **before any scan is issued**.
Every scan therefore ACKs and completes with zero results in microseconds — not because the
regulatory domain is empty (all 14 channels are enabled and none `DISABLED`, see
`wifi-regdomain-excluded.md`), but because the radio side is not answering.

Earlier readings of IRQ deltas as "scan traffic" were wrong; the counter only moves during
service start and firmware download, then freezes.

## Also measured

- `wscan_freqs` (TRIGGER_SCAN with an explicit `SCAN_FREQUENCIES=[2412]`) is ACKed the same way
  and produces no events: the shape of the request is irrelevant.
- `/opt/m6-wpa` (stock Android's WPA runtime closure) is present on the device from earlier
  work but is **not needed to reproduce anything here**.

## Next

Confirm whether the freeze is real firmware death or a stalled hip reader: check
`hip4_sampler` counters (`/sys/module/scsc_wlan/parameters/hip4_sampler_*`) before and after a
scan, and check whether `mxman` still receives `MM_*` indications at debug level 5. If the
firmware is dead, the bring-up order is what kills it — likely a missing step stock performs
(`slsi_dev_init`/`MM_START` handshake before the driver is asked to scan).
