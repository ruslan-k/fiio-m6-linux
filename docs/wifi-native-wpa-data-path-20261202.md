# Native WPA2 and DHCP work; ordinary M6 TX is not delivered

## Status and scope

This is a diagnostic result, **not a stable firmware release**. A target-native
musl/nl80211 supplicant reaches WPA2/CCMP and DHCP in RAM Linux, but gateway
traffic still fails. The latest controlled test narrows the missing path to
ordinary transmission from the M6; it does not identify a unique MCU/RF cause.

- RAM boot UUID: `2a23d61c-2fbe-411c-893e-16d9548089fb`.
- Preserved hw11 image SHA-256:
  `c634d59c1e9bbb3d08c56678e04a7c4aaafb19773efbc8522601fd186d027859`.
- PID 1 remains `/bin/busybox`; no Android framework is used for the RAM test.
- Stock `/system` remains `ro,nosuid,nodev,noexec,norecovery`. No kernel rebuild,
  partition flash, foreign RF calibration or per-device data import.
- [Machine-readable receipt](wifi-native-wpa-data-path-20261202.json).

## Maintained userspace instead of more CONNECT probes

Built libnl 3.11.0 and wpa_supplicant/wpa_cli 2.11 for ARM32 musl, with static
linking and internal crypto. The daemon completes real nl80211 initialization
and its control socket returns `PONG`; this is more than `-v`/`-h` output.
A genuine stock Android control also produced key negotiation and a DHCP ACK,
but durable stock gateway traffic was not captured.

The [published recipe and configuration](../diag/native-wifi/README.md) were
exercised again in a fresh build directory using hash-checked release archives.
All three fresh binaries were transferred by pinned SSH stdin and checked by
byte count/SHA-256. On the M6, the fresh daemon reports v2.11, the fresh CLI
returns PONG from the live control endpoint, and the ioctl helper passes its
layout self-test and a read-only driver query. The JSON receipt distinguishes
these fresh build checks from the original live-handshake binary hashes.

The native client handles failed-association retries and EAPOL. It has reached
`COMPLETED` after earlier association failures; `0x800C` is therefore not proof
that this device can never join. Reconnects still occur, so no durability PASS
is claimed.

## Qualified secured test fixture

The host keeps its Ethernet uplink. A dedicated ephemeral NetworkManager AP
profile uses:

- SSID `M6NATIVEWPA`, actual BSSID/interface MAC `74:3a:f4:1d:2d:29`;
- channel 1 / 2412 MHz, WPA2/RSN and CCMP, fresh private test passphrase;
- test subnet `192.0.2.0/24`, gateway `192.0.2.1`, no new host default route;
- scoped DHCP-only dnsmasq with `--port=0`, not a replacement production DNS.

NetworkManager shared-mode DNS initially conflicted with an existing port-53
listener. That resolver was not stopped. The owned AP was recreated with a
manual test address and a separate bounded DHCP-only server. The client
actually obtained `192.0.2.14`, applied its mask and installed the default route.
Its WPA status showed CCMP and `COMPLETED`; the AP independently showed
`authenticated`, `associated`, `authorized`.

Credentials were not placed in argv or the public tree. The credential-bearing
profile stayed in target tmpfs. No saved home-network profile was altered by
the RAM test.

## Ordinary RX succeeds; ordinary TX still fails

A normal gateway ping failed. Because unresolved neighbours can prevent any
ordinary IP packet from being submitted, both endpoints were then temporarily
given their already-confirmed static MAC/IP neighbours. These entries were
removed and their absence verified after each probe.

During the observed static-neighbour window:

```text
M6 ping:   5 transmitted, 0 received, 100% loss
Host ping: 5 transmitted, 0 received, 100% loss

M6 /proc/net/snmp deltas:
  InMsgs       +5
  InEchos      +5
  InEchoReps   +0
  OutMsgs     +10
  OutEchos     +5
  OutEchoReps  +5

HIP4 queue-frame deltas:
  Q0R  +0
  Q1R +10
```

Thus the M6 kernel received the host's five ICMP echo requests and generated
five replies, in addition to its own five requests. The ordinary-data HIP4
queue advanced by ten. This is stronger than an interface TX counter alone.

The simultaneous AP Ethernet capture saw its five host-to-M6 echo requests and
**none of the ten M6-originated IP packets**. Capture statistics were five
captured / five received by filter / zero dropped. No other controlled client
was transmitting these ICMP requests.

This places the missing delivery after host-side ordinary TX submission and
before delivery to the AP's decrypted Ethernet capture. Firmware transmission,
802.11 framing/encryption and AP-side reception are not separated by this test;
an Ethernet capture is not an over-the-air monitor. Do not promote it to
“nothing left the antenna” or an established MCU defect.

Source explains why DHCP/ARP are insufficient data-plane controls:
`drivers/net/wireless/scsc/tx.c` routes EAPOL, DHCP and ARP through priority MLME
handling; ordinary IP uses `MA_UNITDATA`. These paths must be tested separately.

## Narrow exclusions, not blanket fixes

- `/proc/driver/unifi0/fcq` reports **Controlled port: Opened**. The generic
  nl80211 STA-flags operation returns `-95`, but that alone is not evidence of
  a closed vendor port.
- `EnableTestMode` and `EnableRfTestMode` read false; a test-only/WlanLite path
  has not been demonstrated.
- A source-derived private ioctl helper first validated `GETCOUNTRYREV`:
  `ret=18 errno=0`, response `GETCOUNTRYREV 00 0`. This kernel dispatches
  `SIOCDEVPRIVATE + 2`, and expects a native ARM64 inner struct even from the
  ARM32 compat caller. Generic Android `+1` returns `EOPNOTSUPP` here.
- `SETSUSPENDMODE 0` then returned `ret=0 errno=0`. Ping remained 0/5 after a
  baseline 0/3. Merely marking the WLAN host awake is **not** the fix and is not
  installed in any boot path.
- Static ARP bypass also left both ping directions at 0/5; neighbour discovery
  alone does not explain the missing ordinary TX.

## Router measurement correction

A `wl status` QBSS field displayed 100% utilisation. A subsequent direct
`wl chanim_stats` sample reported **96% idle and 0% OBSS** on the primary router's
channel 7. The QBSS field alone was not evidence of permanent congestion.
Although a channel change was authorized, the primary router channel, width,
SSID, password and 5 GHz radio were left unchanged. The diagnostic AP used
channel 1 independently. No claim is made that the home RF environment is
always idle or that changing channel fixed this defect.

## Cleanup and remaining gates

Read-back verified: isolated DHCP server stopped; exact owned M6 DHCP client
stopped; ephemeral AP profile and private password file removed; host adapter
managed/disconnected; test subnet and static neighbours removed; Ethernet
default preserved. The M6's runtime networks were removed and its profile reset
to a non-secret control-only file. The native daemon is intentionally retained
idle/disconnected with its binaries in tmpfs for further diagnosis.

Master volume still reads `134,134` without another manual cset. Audible output
and Bluetooth/A2DP were not re-tested on this boot and are not inferred from
that mixer read-back. A working ordinary TX path, sustained gateway/application
traffic, two fresh-boot repetitions, and same-boot Wi-Fi/BT/audio coexistence
remain required before calling the goal complete.
