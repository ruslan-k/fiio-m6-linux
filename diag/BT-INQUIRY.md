# Bounded Bluetooth H4 and controlled RF Inquiry

## What is verified

On RAM-booted hw9, the probe received Command Status 0 for HCI Inquiry
(`0x0401`), one Inquiry Result matching the separate host controller, and
Inquiry Complete 0. The requested radio search lasts 4 × 1.28 s = 5.12 s.
This is a positive, controlled over-the-air discovery result, not just a
version banner or an empty successful scan.

The host's original discoverability and timeout were read back after restoration.
The M6 probe exited, its kernel service stopped, and no probe process remained.
There were no new PHY fault indications during this test. Receipts:

- `evidence/h4-second-boot-summary.json`
- `evidence/h4-inquiry-summary.json`
- `evidence/inquiry-published-test-results.json`

**Not verified:** pairing, link authentication, ACL/L2CAP traffic, A2DP/AVRCP,
Bluetooth audio quality, analog headphone output or full firmware stability.
RF discovery was tested on one fresh hw9 boot; read-only HCI transport was
also verified on the earlier fresh hw8 boot.

## Probe modes

Default invocation is unchanged: Read Local Version (`0x1001`) followed by
Read BD_ADDR (`0x1009`). Only matched Command Complete with status 0 and
correct return lengths succeeds. Compare the address privately to this unit's
own EFS copy. Do not use another unit's identity or calibration.

```sh
/run/h4-probe /dev/scsc_h4_0 3000
```

RF action requires an explicit final argument. It first performs those same
two read queries, then sends exactly one GIAC Inquiry; **Inquiry is not a
read-only radio operation**, although it does not persist controller settings.

```sh
/run/h4-probe /dev/scsc_h4_0 9000 inquiry
```

No mode sends Reset, vendor opcodes, Write BD_ADDR, calibration writes or
pairing requests. Inquiry success requires a matching successful Command
Status followed by successful Inquiry Complete. A timeout, wrong opcode,
truncated event, rejected command or nonzero completion is not PASS. The
25-second process alarm also bounds kernel open/close stalls. Closing this
SCSC device stops its volatile Bluetooth service.

## Reproduce the controlled test

1. Use an accepted, independently identified RAM boot. Keep stock mounts
   read-only with `noload`/`norecovery`. Do not open the controller concurrently
   with an Android Bluetooth service or another probe.
2. Compile `diag/h4-probe.c` with the established ARM32 musl cross compiler,
   `-std=c11 -static -O2 -Wall -Wextra -Werror`. The tested Inquiry binary
   SHA-256 is `dd596006d60ed95dc5e2705963828e47f8251184010ac1784c7d3f595c461dec`.
3. Transfer the executable using SSH stdin to `/run`, not encoded chunks or
   a stock partition. Verify file size and SHA-256 independently on both ends.
4. Identify a separate, controlled host Bluetooth adapter. Save its Powered,
   Discoverable, DiscoverableTimeout and Discovering properties. The tested
   adapter was already powered: no power cycling, pairing or scanning was used
   on the host. Briefly set a bounded discoverable interval and read it back.
5. Capture the M6 kernel log before the probe. Run one explicit Inquiry and
   retain its JSON stdout privately. Decode the actual Inquiry Result address
   fields and match the known controlled adapter; do not substitute arbitrary
   byte searches or unknown nearby devices for this positive control.
6. In a `finally` block restore the host's exact previous properties and read
   them back. Close the probe; independently check process cleanup and driver
   service stop, then compare the same-boot kernel delta for new PHY faults.

Raw stdout includes Bluetooth addresses. Do not publish it or factory bytes;
publish status, event codes, response counts, known-peer-match boolean and
cleanup results instead. Absence of a response in one short window is not
proof of broken RF or of a calibration problem.

## Host regression tests

```sh
python3 diag/test_h4_probe.py
```

Nine tests exercise the compiled C program through a real raw PTY. The new
Inquiry fixtures are explicitly synthetic test inputs, separate from device
evidence. They cover fragmented/coalesced events, opcode matching, rejected
status, missing completion and error completion; default-read tests remain.
