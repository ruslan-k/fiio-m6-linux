# Data-path consultation

Request `m6-data-capture-review-01`, model high. Advisory, not verified findings.

The repository's [native WPA data-path report](https://github.com/ruslan-k/fiio-m6-linux/blob/main/docs/wifi-native-wpa-data-path-20261202.md) provides an important prior result: ten ordinary IP transmissions advanced HIP4 Q1R by ten, but none reached the test AP's Ethernet capture. DHCP, ARP and EAPOL use a different, priority MLME path from ordinary `MA_UNITDATA` traffic.

## Experiment 1 — simultaneous packet capture

Immediately accept the next RAM boot through pinned SSH:

```sh
touch /run/m6-boot-accepted
```

Capture locally on each endpoint, avoiding continuous SSH traffic over WLAN.

**Router**, if tcpdump is available:

```sh
tcpdump -ni eth6 -s0 -w /tmp/m6-eth6.pcap \
'ether host 40:ed:98:11:11:57 or arp'

tcpdump -ni br0 -s0 -w /tmp/m6-br0.pcap \
'host 192.168.50.226 or arp'
```

**M6:** capture `wlan0` using tcpdump or a static musl `AF_PACKET` probe.

**Ethernet host:** capture traffic involving the M6. Run 120 one-second ICMP probes in both directions between M6 and the wired host, alongside gateway probes. Use wired-host-to-gateway ping as a positive control.

Correlate ICMP identifiers, sequence numbers, MAC addresses and timestamps. Record ARP mappings throughout.

| Capture observation | Diagnostic implication |
|---|---|
| M6 TX visible; AP RX absent | Loss between client network stack and AP receive delivery |
| AP RX visible; reply absent | Router processing, checksum or forwarding problem |
| AP TX visible; M6 RX absent | Downlink delivery problem |
| M6 RX visible; ping reports loss | Client IP stack, checksum or scheduling problem |
| Conflicting ARP replies | Investigate duplicate IP |

Validate capture visibility using successful packets. Check capture-drop counters. Do not interpret outgoing checksum-offload artifacts as wire corruption.

## Experiment 2 — correlate ordinary TX loss with HIP4 and sleep state

On the same associated boot, collect synchronized snapshots of:

```text
/proc/driver/unifi0/fcq
/proc/net/snmp
/proc/interrupts
/sys/class/net/wlan0/statistics/*
```

Include available HIP4 queue indices, suspend/resume logs and AP per-station retry/failure counters.

Compare ordinary unicast ICMP against controlled ARP probes. Use temporary static neighbours on the M6 and wired host to eliminate neighbour resolution as a confounder.

Run three 60-second phases:

- A: normal idle behaviour.
- B: hold a temporary host wake lock, if supported.
- A: release the wake lock.

Keep WLAN power-save settings unchanged.

**Evidence gates:**

- Ordinary TX queue stalls → investigate FCQ/HIP4 flow control.
- Queue advances but AP receives nothing → investigate firmware TX, framing, encryption and AP reception.
- Repeatable improvement only under wake lock → investigate host suspend integration.
- ARP succeeds while ordinary IP fails → prioritize differences between MLME and `MA_UNITDATA`.

The previously unsuccessful `SETSUSPENDMODE 0` and static-neighbour tests argue against blindly repeating those as fixes.

## Stop conditions

Do not reboot merely because ping fails while association remains established. Preserve captures and queue snapshots first.

Without over-the-air capture, firmware transmission and AP radio reception cannot be conclusively separated. If router tcpdump is unavailable, Ethernet-host captures provide weaker but still useful localization.

**Next priority: instrument the `MA_UNITDATA` path, not the WPA handshake.** No root cause or firmware modification is justified yet.
