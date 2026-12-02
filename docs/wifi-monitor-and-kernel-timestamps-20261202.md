# Monitor reception and kernel-timestamp recorder verified

Wi-Fi remains unstable. This increment adds tested observability, not a firmware fix.
No flash, kernel rebuild, RF calibration copy or router change was performed.

## HIP4 sample: no associated interval

On the preserved RAM boot `cc0e2139-c9a8-4c22-8ff7-a588f24a3cc8`, 60 local
samples one second apart recorded 51 SCANNING, 1 ASSOCIATING, 8 DISCONNECTED.
Q1W and Q1R both remained `0x2d` throughout. This is NOT evidence of a stalled
associated data queue: no sample was COMPLETED. A preceding foreground wait
expired after 215 seconds; it did not yield a successful association either.

## Actual monitor capture on host Intel phy0

The earlier categorical statement that this host cannot capture monitor traffic
is superseded. The live host phy advertises monitor support. With Ethernet
confirmed as the default route, temporary ownership and interface setup worked:

```sh
sudo nmcli device set wlp1s0 managed no
sudo ip link set wlp1s0 down
sudo iw phy phy0 interface add m6mon type monitor
sudo ip link set m6mon up
sudo iw dev m6mon set channel 1
sudo tcpdump -i m6mon -s 0 -U -w PRIVATE.pcap
# Stop exact capture process, then cleanup:
sudo iw dev m6mon del
sudo nmcli device set wlp1s0 managed yes
```

First capture: 2853 saved frames over 118.990 seconds; zero kernel drops.
Offline radiotap/802.11 parsing counted 1160 beacons from the target AP
`fc:34:97:8b:0a:c0`, plus its data/control/response traffic. No frames carrying
M6 MAC `40:ed:98:11:11:57` in the parsed 802.11 address fields were found.

A second monitor window covered an explicit target command:
`/run/iw dev wlan0 scan freq 2412 ssid hellyeah`. That command returned rc=0
and 9 BSS entries. The monitor saved 720 frames with zero kernel drops, but
again no M6-addressed frames were found using tcpdump's wlan-host filter.
A successful scan result alone does not prove probe transmission: cached/passive
results and capture coverage remain possibilities. AP beacon reception qualifies
the channel fixture, not visibility of M6 RF transmission. Do NOT infer a broken
transmitter or absent authentication from this negative capture alone.

Both monitor runs removed m6mon, restored NetworkManager ownership and retained
the wired default route. No host Wi-Fi connection was active before the trial.
Raw pcaps stay private because they contain unrelated network traffic.

## Recorder timestamp correction

The first endpoint recorder stamped frames after recv() with gettimeofday().
That is inadequate for precise queue-delay attribution under scheduling stalls.
The new `diag/native-wifi/m6-packet-capture.c` requests Linux old SO_TIMESTAMPNS
(option 35) and reads kernel packet timestamps from recvmsg ancillary data.
It accepts both old native-long and musl-translated time64 (type 64) payloads,
uses a bounded aligned control buffer, and fails closed on missing/truncated
or invalid timestamp metadata. Durations are limited to 1..3600 seconds.
It supports Ethernet AF_PACKET captures, not radiotap monitor output.

The initial ARM test exposed MSG_CTRUNC: modern musl expands the old kernel
ancillary timestamp to time64. Increasing the buffer and parsing the translated
ABI fixed the test. This was a recorder compatibility bug, not an M6 Wi-Fi error.

Both native x86-64 and static ARM musl builds passed
`-O2 -Wall -Wextra -Werror`. Host loopback capture parsed correctly. The final
ARM binary was transferred to RAM, hash-verified, then captured 8 loopback frames
for two echo requests/replies, zero socket drops. tcpdump independently parsed
all 8 and the ping reported 2/2 replies. Loopback duplicates are expected because
the AF_PACKET socket sees outgoing and incoming copies.

ARM binary SHA-256:
`54313de9c6f7fe39cf95c47e14ae6e550be99951b4519c2f0d27887766c3a17e`.

Build and run (replace compiler path with your installed toolchain):

```sh
arm-linux-musleabihf-gcc -O2 -static -Wall -Wextra -Werror \
  diag/native-wifi/m6-packet-capture.c -o m6-packet-capture
# Transfer through pinned SSH stdin, then verify SHA-256 on target.
/run/m6-packet-capture wlan0 60 /run/PRIVATE.pcap
```

## Remaining gate

Need a positive control proving visibility of M6 transmissions in the monitor
fixture, and a real COMPLETED interval for synchronized HIP4 Q1W/Q1R plus kernel-
timestamp packet capture. Current evidence does not assign the association
failure or delivery stalls to a specific firmware component. The same accepted
RAM boot remained alive beyond 31 minutes; analog audible output and Bluetooth
pairing/A2DP were not re-tested here.
