# Cold stock control followed by a fresh RAM Wi-Fi pass

## Acceptance decision

The owner explicitly accepted Wi-Fi as working and directed preparation of a
CompasOS image. Treat the measurements below as the accepted networking baseline,
not as a blocker requiring further Wi-Fi experiments. The remaining startup and
latency caveats are preserved, not promoted to release guarantees.

This is measured recovery, not a firmware fix or stable release. No image,
router configuration, kernel or per-device RF calibration was changed.

## Cold stock control

The owner reported powering off with USB disconnected and switching the player
back on. Independently verified a new Android boot ID:
`90f6a8b9-464c-40b6-8a60-7ea20c2551e2`, build 1.0.4.

Stock Wi-Fi was already COMPLETED with WPA2-PSK/CCMP on hellyeah, channel 1,
address 192.168.50.226/24. A short preliminary gateway check passed 5/5.
Then the synchronized comparison experiment passed all four paths:

- M6 to gateway: 20/20; RTT min/avg/max 1.659/12.911/53.845 ms.
- M6 to wired host: 20/20; 2.452/23.391/60.210 ms.
- M6 to 1.1.1.1: 10/10; 6.740/26.507/45.551 ms.
- Wired host to M6: 20/20; 10.386/89.018/168.912 ms.

Total for the matched experiment: 70/70 replies. WPA stayed COMPLETED. Stock
boot dmesg had zero `Connect failed. FAPI code:32780` lines. Saved Wi-Fi profile
SHA-256 was unchanged before/after; configuration and digest remain private.

Captures and HIP4 observations:

- Kernel-timestamp AF_PACKET target capture: 520 saved frames, zero socket drops.
- Wired tcpdump: 92 frames, zero kernel drops.
- Radiotap monitor: 2823 frames, zero kernel drops.
- 70 one-second HIP4 samples, Q1W=Q1R in all 70; indices progressed from
  25/25 to 96/96. This does not resolve sub-second queue stalls.

Raw captures, raw driver logs and module parameter dumps remain private.
Sanitized receipt: `wifi-cold-stock-20261202.json`.

## Fresh RAM transition

After preserving the successful stock evidence, used serial-scoped ADB reboot
to fastboot, fastboot stage, then fastboot boot of the unchanged hw12 adapter.
Image SHA-256:
`b41510204e2a9ab92dc71300571f7cd4bc17d5d89458809410f29ec0cf309392`.
New RAM boot: `46c02ec0-d423-43d6-9575-c52ccf8344c9`.

Obtained the SSH host public key separately over ADB, pinned it, and immediately
created/read back `/run/m6-boot-accepted`. No timeout-driven reboot is needed.
Re-delivered hash-verified native wpa_supplicant 2.11, wpa_cli, iw and the kernel-
timestamp recorder over pinned SSH stdin. PSK remained in RAM and was never
placed in arguments or published.

Held the same known test configuration: global ap_scan=1, network disabled at
supplicant start, enable after 14 seconds. The first observed status poll was
COMPLETED. This does not prove the delay caused success. DHCP obtained
192.168.50.226/24 with an 86400-second lease.

The same four-path comparison passed:

- M6 to gateway: 20/20; RTT 1.693/29.220/135.594 ms.
- M6 to wired host: 20/20; 2.292/37.883/136.973 ms.
- M6 to 1.1.1.1: 10/10; 9.188/46.716/136.039 ms.
- Wired host to M6: 20/20; 18.511/78.928/131.723 ms.

Total: 70/70 replies, zero packet loss on each path. WPA stayed COMPLETED,
zero 0x800C lines in the collected dmesg. The target pcap contained 518 frames,
zero socket drops. HIP4 Q1W=Q1R in 70/70 one-second samples, 9/9 to 79/79.
Exposed scsc_wlan module parameters compared equal between working stock and
this fresh RAM boot; this is not a comparison of all kernel/firmware state.

Explicit A-record queries for example.com returned IPv4 answers through both
192.168.50.253 and 192.168.50.1. An earlier default mixed-family BusyBox query
printed FORMERR plus AAAA answers; that query is not presented as an IPv4 DNS
PASS. Mixer readback was 134,134, which does not establish audible playback.

Sanitized short-pass receipt: `wifi-ram-after-cold-20261202.json`.
A separate bounded gateway endurance test completed: **601/601 replies over
600 seconds nominal first-to-last probe spacing, 0% loss**, RTT
1.931/96.115/880.497 ms min/avg/max. WPA remained COMPLETED at the end,
0x800C count stayed zero, and the full supplicant log contained one successful
key negotiation and zero disconnect events. Endurance receipt:
`wifi-ram-10min-20261202.json`. This is not a throughput or coexistence test.
The SSH wait supervisor itself timed out after 420 seconds; the separately
bounded device-side ping continued, and its completed log was read back later.

## Interpretation and remaining gates

The failing warm stock control and the successful cold stock/RAM sequence make
retained combo-chip state a reasonable hypothesis, not an established cause.
Power cycling was a physical owner action, not independently measurable, and
other time/RF/position differences were not perfectly controlled. Never restore
the withdrawn claim that stock failure proves a defective unit.

This remains one successful fresh RAM boot after stock initialization, not two
reproducible fresh-RAM passes and not a direct cold-to-RAM boot proof. No startup
fix was committed and automatic credential provisioning was not integrated.
Bluetooth pairing/A2DP, audible analog output and simultaneous Wi-Fi/BT/audio
acceptance were not exercised in this increment. Temporary host monitor
interfaces were removed and NetworkManager ownership restored after captures.
