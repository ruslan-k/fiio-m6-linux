# Association observability consultation

Request `m6-assoc-regain-03`. Advisory; not device evidence. CLI requested high, but live composer effort was not independently verified.

**Proposed next action: passive over-the-air MLME capture during three existing automatic association retries.** Do not trigger additional retries or change settings.

Use a separate monitor-capable Wi-Fi adapter on channel 1:

```bash
tcpdump -i mon0 -s 0 -U -w m6-mlme.pcap
```

Simultaneously preserve M6 FAPI timestamps and supplicant events. Capture all frames, including ACKs; filter offline.

| Observed sequence | Interpretation |
|---|---|
| Probes visible, AUTH absent | Failure before observable authentication transmission |
| AUTH transmitted, response absent | Investigate RF/AP delivery |
| Successful AUTH/ASSOC responses, followed by `0x800C` | Investigate firmware receive processing or MLME state |
| AP sends explicit rejection | Decode actual 802.11 status |

The [previous diagnostic report](https://github.com/ruslan-k/fiio-m6-linux/blob/9624f3b/docs/wifi-800c-is-firmware-verdict-corrected.md) establishes that `HOST_REQUEST_FAILED` is a nonspecific firmware verdict. Repeating supplicant configuration experiments provides little new information.

**Stop conditions:** three failures or 120 seconds. If association recovers, immediately proceed with paired ICMP/HIP4 sampling.

**Limitations:** monitor hardware availability is unverified. Missing captured frames are meaningful only with adequate capture coverage and positive controls.

Preserve the current boot. No reboot, supplicant restart, power-save changes, private ioctl changes or firmware modifications.
