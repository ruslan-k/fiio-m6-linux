# Paired endpoint capture: delayed uplink delivery

Status: stable Wi-Fi NOT achieved. No firmware fix claimed.

Timestamp qualification: the original M6 recorder stamped packets with userspace
`gettimeofday()` after `recv()`, not kernel packet timestamps. Its M6-side spans
and derived relative transit variations are therefore approximate and may include
recorder scheduling delay. The wired-host burst is real in the host pcap, but
precise attribution against M6 queue timing requires a repeat with the verified
kernel-timestamp recorder in `diag/native-wifi/m6-packet-capture.c`.
See `wifi-monitor-and-kernel-timestamps-20261202.md`.

## Scope

Continued the accepted RAM boot `cc0e2139-c9a8-4c22-8ff7-a588f24a3cc8`
without restarting the device or supplicant. It eventually reached WPA2
COMPLETED and obtained DHCP address 192.168.50.226. The acceptance marker kept
this same boot alive beyond the guard's 900-second deadline; the later readback
showed uptime over 15 minutes. No image change is needed to extend an accepted
RAM diagnostic session.

## Matched capture experiment

Recorded concurrently:

- M6 wlan0: static AF_PACKET recorder, Ethernet pcap; 533 recorded frames,
  zero socket drops. The kernel socket counter includes additional packets
  near shutdown and was 542; do not confuse that with saved-frame count.
- Wired host enp100s0f4u1: tcpdump; 72 captured frames, zero kernel drops.
- Twenty ICMP probes each way between M6 (.226) and wired host (.253), plus
  ten probes M6 to router (.1).
- Positive control: wired host to router, five replies out of five,
  RTT 0.507/0.723/1.134 ms min/avg/max.

M6 to wired host ping: 8/20 received, RTT 589.759/5010.938/8819.658 ms.
Wired host to M6 ping: 9/20 received, RTT 652.774/7451.246/11894.062 ms.
M6 to gateway: 0/10 received. Do not claim stable local traffic or Internet.

Frames were matched using source, destination, ICMP type, identifier and sequence.
The sanitized machine-readable result is
`wifi-paired-capture-20261202.json`; raw pcaps remain private.

Eight M6 echo replies, matching host probe sequences 1 through 8, span
**1.552661 seconds at M6's local TX tap**, but **0.000111 seconds at the wired
host's RX capture**. Constant clock offset does not affect these spans.
This is direct evidence of delayed/batched delivery after the local TX tap;
it is not evidence that the application waited to formulate all replies.

Across matched packets, relative transit-time variation was 6.209242 seconds
uplink and 4.477812 seconds downlink. These calculations cancel constant clock
offsets, but do not correct clock drift. The captures cannot separate firmware
TX, HIP4 behavior, AP buffering, radio retries and downstream host reception.

The host capture contained 24 unique host-to-M6 echo requests/replies; all 24
were found at M6. Of 31 unique M6-to-host echo requests/replies seen at M6, 17
were matched at the host in this captured experiment. These are capture counts,
not an assertion of radio loss percentage.

## Wake-lock trial: inconclusive as an associated A/B

A subsequent phase acquired and read back `m6-diag-host-awake`, retaining Wi-Fi
power-save settings. That phase yielded 0/20 replies each way, but the
supplicant left COMPLETED and was later SCANNING. Neighbour entries also failed.
It is not a matched associated datapath A/B and cannot prove wake-lock benefit,
harm or irrelevance. The lock was released and absence from the active list
read back. No permanent neighbour or router setting was changed.

## Consultation and next gate

See `plans/2026-12-02-burst-consultation.md`. Advisory recommendation: sample
HIP4 Q1W/Q1R locally alongside a future paired capture. Q1R progression is
firmware consumption, not proof of over-the-air transmission. Queue-stall vs
queue-drain followed by delayed wired delivery is the next separation to make.

This boot exposes the indices in `/proc/driver/hip4/info`; a later disconnected
snapshot had Q1W = Q1R = 0x2d. That unmatched snapshot does not establish what
those indices were doing during the burst, so it is not used to assign blame.

Bluetooth pairing/A2DP and audible analog playback were not tested in this phase.
