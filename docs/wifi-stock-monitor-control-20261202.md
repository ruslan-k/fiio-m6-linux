# Stock Android RF positive control reproduces current 0x800C failure

Status: goal NOT reached. This is a warm-transition control, not a clean cold-boot
baseline and not evidence of a hardware defect. Earlier stock Wi-Fi successes
remain valid historical observations.

## Transition and preservation

Saved the RAM supplicant log, dmesg and HIP4 state privately. Issued `reboot -f`
from the pinned RAM SSH session, observed fastboot, then `fastboot reboot` into
the installed Android. `sys.boot_completed=1`, build display ID `1.0.4`.
No image was flashed and no partition was formatted or directly written.
Android boots normally and may write its ordinary system state; this control
is not described as globally read-only.

The existing supplicant control socket was queried using the previously built
static control helper, transferred to `/dev` and byte-verified by ADB read-back.
No supplicant socket was removed and no saved network was added, deleted, edited
or saved. The private SHA-256 of `/data/misc/wifi/wpa_supplicant.conf` was identical
before the control, after it, after Wi-Fi toggling, and at the final check.
Configuration bytes and their digest remain private.

## Radio monitor positive control

With the host still using Ethernet, temporarily released its disconnected WLAN
from NetworkManager and created `m6mon` on channel 1. Captured 1592 frames with
zero kernel drops. The target-specific parsed frames were:

- Probe Request transmitted by M6 `40:ed:98:11:11:57` for `hellyeah`.
- Probe Response from the target AP `fc:34:97:8b:0a:c0` to M6, 3.051 ms later.

This establishes positive visibility of M6 probe transmission and the AP response
in this fixture. It does not prove that every frame subtype/retry is observable,
or prove successful authentication/association. No M6 authentication or association
management frame was found in this captured window.
Raw radiotap pcaps remain private because they also contain other clients' traffic.

## Stock control did not connect

The saved network was present and not marked disabled. `SCAN` and `REASSOCIATE`
returned OK. Across 18 bounded status polls the state alternated among ASSOCIATING,
SCANNING and DISCONNECTED, never COMPLETED. Gateway ping returned `Network is
unreachable`; therefore it is not a packet-loss measurement.

Stock dmesg showed `slsi_rx_connect_ind: Connect failed. FAPI code:32780`.
At the final collected snapshot there were 13 such lines in the Android boot log.
The same code in stock and native userspace prevents attributing the current
failure exclusively to the native wpa_supplicant. It does NOT identify a common
root cause: retained combo-chip state, RF/AP conditions, and other shared state
remain unresolved. Firmware-internal behavior is not directly observed.

## Reversible Android Wi-Fi toggle

The original Android setting `wifi_on` was 1. Used `svc wifi disable`, read back
0, waited, then `svc wifi enable`, read back 1. Driver logs confirmed WLAN service
stop/close and subsequent open/start. The Bluetooth service was also active in
stock, so this is NOT a demonstrated reset of the entire combo chip.

Fifteen post-enable status polls stayed DISCONNECTED. A later explicit
REASSOCIATE returned OK; a subsequent SCAN request returned nonzero, and the next
status read was SCANNING. Further 0x800C lines appeared. No claim of successful
recovery is made. The saved supplicant file hash remained identical.

The toggle capture saved 1637 frames with zero kernel drops, but it was not a
successful association/data-path trial. No failure percentage is inferred from it.

## End state and remaining gate

Left M6 in its stock Android 1.0.4, Wi-Fi enabled but not connected at final check.
The monitor interface was removed, host NetworkManager ownership restored, and
the default route retained on Ethernet. No router configuration was changed.

A true cold-power stock control is still missing; a warm reboot and WLAN-only
toggle do not substitute for it. Do not repeatedly change native supplicant
settings on the premise that the stock control currently passes. Bluetooth
pairing/A2DP and audible analog output were not tested in this increment.
