# BT: A2DP stream established on the M6

Date: 2026-12-01, RAM image hw9, BTstack binary 2 493 888 bytes,
sha256 `11f8d2fb1545cd9fc73680da39154e6194f87f14bf30002ff74965a9bf7efdef`.

## What happened

The stack came up (`HCI_STATE_WORKING`, `40:ED:98:11:11:4D`), then a peer
connected to us instead of the other way round — no pairing needed:

```
hci.c: Connection_incoming: 50:5E:5C:2D:4C:02, type 1
Connection_complete (status=0) 50:5E:5C:2D:4C:02       <- no link-key / IO cap exchange
L2CAP_EVENT_INCOMING_CONNECTION psm 0x1   (SDP)
L2CAP_EVENT_INCOMING_CONNECTION psm 0x19  (AVDTP)
avdtp.c: Connection opened, avdtp_cid 0x01
a2dp.c: A2DP Source: Connected to 50:5E:5C:2D:4C:02, local seid 0x01
a2dp.c: Found sep: remote seid 0x01, sep type sink
a2dp.c: AVDTP_SI_DISCOVER accepted
CAPABILITY - MEDIA_CODEC: SBC, remote seid 1
A2DP source streaming connection established --- avdtp_cid 0x01
AVDTP_STREAM_ENDPOINT_OPENED, l2cap_media_cid 0x83
A2DP cmd AVDTP_SI_START accepted, global state 17
A2DP Source: Configure audio generator: type Mod, frequency 44100 hz
A2DP Source: Stream started
```

So: L2CAP signalling, SDP, AVDTP signalling, stream open, codec negotiation
(SBC 44.1 kHz) and START all work on this controller through `/dev/scsc_h4_0`.

## Corrections to earlier notes

- **The transport was never the problem.** Reverting `receive_block()` to a
  `while (scsc_rx_pump())` loop (upstream posix behaviour) reproduces the full
  working path. A "do not read in receive_block" variant caused `HCI 0x13`
  framing garbage — wrong fix, reverted.
- `SCSC_RX 2 1305` / `0106000100` in the trace are legitimate ACL fragments
  (handle `0x0006`, L2CAP signalling on cid 1), not corrupt events. The
  0x13 is the H4 ACL packet type, misread earlier.
- `gap_inquiry_start()` reported `INQUIRY_COMPLETE status=0x00` with zero
  responses because the peer had already connected; it was not a discovery
  failure. A raw probe (`inq_probe4.c`) does return `Inquiry Result` with a peer.

## Reproduce

```
/run/m6-bt2/a2dp_src        # A2DP source demo; peer connects in
```

Watch `a2dp.c` lines in the log; the generator drives SBC at 44.1 kHz.
