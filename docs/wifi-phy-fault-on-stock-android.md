# Wi-Fi PHY fault reproduced on stock Android (M6)

Captured from genuine Android 1.0.4 (build 1.0.4, release 7.0, `sys.boot_completed=1`,
Magisk root, boot_id `5712cead-96ca-41e2-b0ad-f4893f079afb`) on 2026-12-01 ~16:28 UTC.
Raw dmesg/logcat stay private; only derived lines are published here.

## Correction (owner evidence, 2026-12-01)

The owner states Wi-Fi **works normally in Android on this unit** — it associates and
browses. So the `FAULT_IND 0x801A` lines above are **not** proof of a hardware defect:

- the radio, firmware and RF calibration are fine (Android uses them);
- the same fault lines appearing under Android only mean Android tolerates or
  retries past them;
- the earlier "unit-level defect / needs another unit" conclusion in this file is
  **falsified** and must not be used as a premise.

What remains true and useful here: the boot-time firmware retries
(`Error Loading FW, error -11` then `-2`) and the missing `localmib.hcf` are real
observations about *ordering* — they say the firmware load in stock depends on
`/system` becoming available, which is exactly the kind of step a RAM-booted
initramfs can get wrong.

## What stock Android itself logs

- Firmware load for the Maxwell/MX140 core is retried for ~14 s because `/system`
  is not mounted yet (`Error Loading FW, error -11` then `-2`) — expected boot noise,
  not the failure.
- `mx140_request_file: vfs_stat() failed for /system/etc/wifi/mx140/conf/wlan/localmib.hcf`
  — the optional local MIB is simply absent on this unit.
- Then, when `wpa_supplicant` associates:

```
slsi_rx_debug: FAULT_IND: |cpu PHY|id 0x801A|arg 0x00000003|count 1..14
slsi_rx_debug: FAULT_IND: |cpu PHY|id 0x801A|arg 0x00000002|count 1
wlan0: - slsi_rx_connect_ind: Connect failed. FAPI code:32780   (4 occurrences)
```

- Fault census in one Android boot: `0x801A/arg 3` x8, `0x801A/arg 2` x3,
  `0xC031/arg 0x2004` x1, `0x0053/arg 0x13C3` x1.
- `slsi_mib_decode_get_list: Could not find psid:2200` follows the faults.

## Why this matters

The same `FAULT_IND 0x801A` and the same `FAPI code:32780` appear in our RAM
image. **The Wi-Fi connection failure is therefore not caused by the RAM Linux
environment, our MIB overlay, or the missing Android framework**: stock Android
with its own mounted `/system`, its own firmware variant `mx140` and its own
supplicant fails identically.

Remaining candidate causes are hardware/RF-side or unit-specific state:
PHY calibration data, antenna path, or a failing radio module. Testing those
needs a different unit or vendor service, not more userspace work.

## Not established

- Whether Wi-Fi ever worked on this unit (user statement only, not measured here).
- Which of the four fault IDs is causal; only correlation is proven.
- Whether firmware image selection (`_11/_10/_00`) succeeded — the log shows
  retries, not the final variant actually running.
