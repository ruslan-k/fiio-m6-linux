# Packet capture replaces nonce and settle-delay guesses

Status: Wi-Fi is NOT stable. No firmware or kernel fix is claimed.

## Current experiment

RAM boot `cc0e2139-c9a8-4c22-8ff7-a588f24a3cc8`, image SHA-256
`b41510204e2a9ab92dc71300571f7cd4bc17d5d89458809410f29ec0cf309392`.
SSH host key obtained independently by ADB pull and pinned in a per-boot
known_hosts file. `/run/m6-boot-accepted` was created and read back immediately.
The guard already supports this marker: rebuilding a RAM image merely to
extend its timeout is unnecessary for an accepted diagnostic boot.
No stock partition writes or router configuration changes were made.

Upstream wpa_supplicant 2.11 and wpa_cli hashes:

- `138a34116ce06e5879ab2399be42bab59b5614f749cbe2a70fd0e55c4367d047`
- `32be76bdc9b961f35ea434a2a897f76e15e3833a7a4e0d018b0f9cbc7aafc7c2`

The profile had global `ap_scan=1` and network `disabled=1` at process start.
The network was enabled only after 14 seconds. Several attempts still returned
`Connect failed. FAPI code:32780`. Thus a startup delay is NOT a demonstrated
fix, and the earlier claim that it closes an initialization race is withdrawn.

## Direct EAPOL evidence

A static ARM AF_PACKET recorder captured Ethernet frames on wlan0. The completed
120-second window contained 9 frames, of which 8 were EAPOL, with zero socket
capture drops. tcpdump independently parsed the resulting pcap.

The EAPOL frames are four M1/M2 pairs with replay counters 1, 2, 3, 4.
For each M2, an offline verifier derived the PMK from the saved host PSK,
computed the WPA2 PTK from the captured MAC addresses and nonces, zeroed the
MIC field, and recomputed HMAC-SHA1-128 over the EAPOL packet.

**All four M2 MICs matched. All four contained 22 bytes of key data (RSN IE).**
Only boolean receipts are published in `wifi-eapol-mic-check-20261202.json`.
The PSK, PMK, PTK, raw capture and nonce/MIC material remain private.

This disproves the earlier claim that repeated SNonce necessarily corrupts M2.
It does not establish delivery to the AP: AF_PACKET observes the local frame,
not its successful over-the-air reception. No M3 was captured in this window.
Router tcpdump was not found at the probed paths, so AP-side receipt is unknown.

## Host sleep A/B

A separate 65-second window held an Android-style host wake lock named
`m6-diag-host-awake`, without changing WLAN power-save settings. The lock was
read back. During that window the supplicant still failed a CONNECT with
`0x800C` and did not reach COMPLETED. The capture recorded zero packets and
zero drops; the earlier nonempty capture is a positive instrumentation control.
The lock was released and its absence from the active wake-lock list verified.

This does not test an associated datapath and cannot rule out all sleep-related
traffic failures. It does rule out claiming this trial as a working fix.

## Corrections to prior chat conclusions

- `0x800C` names HOST_REQUEST_FAILED; it does not by itself identify a race,
  missing transmitted authentication frame, firmware defect or hardware defect.
- Reusing SNonce on retransmitted M1 is not itself a bug. Capture verification
  is stronger evidence than a repeated nonce in a debug log.
- A last-frame rate of 1 Mbps does not inherently explain massive ICMP loss;
  it may describe a control frame. No rate-control root cause was established.
- Empty procfs `vifs` after failure is not proof that ADD_VIF never succeeded.
- Codec mixer state `134,134` proves configuration, not audible analog playback.
- HCI_WORKING plus inquiry proves controller discovery, not pairing/A2DP audio.
- The two prior full network successes do not establish reproducibility on two
  fresh boots; later attempts failed. The project goal remains open.

## Next evidence gate

Once association succeeds, capture the M6 and wired host simultaneously for
bidirectional ICMP with static-neighbour controls and compare ICMP IDs and
sequence numbers. Correlate those captures with HIP4/FCQ queue progress.
Preserve the accepted boot instead of rebooting merely because ping fails.
