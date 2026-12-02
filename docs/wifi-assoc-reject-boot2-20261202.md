# Association is rejected on a fresh boot while TX was already broken

## Status

Diagnostic result, **not a firmware release**. On RAM boot
`0b7208d5-e3ff-4d6f-8e03-d5d460015379` (preserved hw11 image, no flash) the M6
never associated: its own supplicant reported association rejection against both
the home router and isolated access points. Bluetooth HCI came up on the same
boot and analog master volume auto-applied. Ordinary IP TX was already known to
be broken from the previous receipt, so Wi-Fi is not acceptance-ready.

Evidence directory: `approved-reboot-20261202-115012` (private logs stay local).

## Facts

| Probe | Result |
|---|---|
| `wpa_cli status`, empty profile | `DISCONNECTED`, MAC `40:ed:98:11:11:57` |
| Home `hellyeah`, 4 attempts | `CTRL-EVENT-ASSOC-REJECT bssid=fc:34:97:8b:0a:c0 status_code=1`, then SSID temp-disabled |
| Isolated WPA2 AP, 230 samples | SCANNING 94 / ASSOCIATING 53 / DISCONNECTED 83, 0 COMPLETED |
| Legacy hostapd (no PMF, no HT, channel 1, manual IP) | same rejection, no M6 MAC line in AP log |
| power_save off, separate attempt | not completed; `iw` read-back confirmed `off` then restored `on` |
| PMF disabled on the NM profile | no association |
| Bluetooth, same boot | `HCI_STATE_WORKING`, `40:ED:98:11:11:4D`, process alive, then stopped |
| Analog master | `numid=48` = `134,134` without manual cset |

`status_code=1` is "unspecified failure". It is not the wrong-passphrase code:
a bad PSK fails later, inside EAPOL. The rejection also survives PMF off,
802.11n off, a different BSSID, a different channel and a fresh radio.
Behaviour differs from the earlier session where the same image reached
`COMPLETED` and a DHCP lease on `192.0.2.14`, so whatever varies between boots is
still unidentified.

An AP log without a client-MAC line cannot clear the client. The firmware can
stop before transmitting anything, which is exactly what the ordinary-TX probe
showed, so both symptoms may share one cause.

## Corrections to earlier reports

- **"One CONNECT attempt per boot" is false.** The client retries; the home AP
  logged four rejections and the temp-disable/re-enable cycle.
- **BT/A2DP binary is not reproducible from the pinned hash.** The documented
  `11f8d2fb…` binary was built from a single translation unit with a different
  object order. Objects linked in Makefile order give `c37224e6…`; that binary was
  delivered to the device by pinned stdin/SHA-256 and again reached
  `HCI_STATE_WORKING`. Treat the old hash as identifying the historical artifact
  only, not as a build check.
- **`iw` was missing from the recipe.** It is now built from the hash-pinned
  kernel.org tarball; its Makefile needs `PKG_CONFIG_LIBDIR` **and** the explicit
  libnl include path.

## Not established

- Whether rejection depends on firmware state left over from `reboot -f`.
- Whether the AP's own reason is RF, MLME or a firmware-only path.
- Any fix. Power save, PMF, channel and driver variant are all excluded as
  sufficient changes.

## Next probe (needs a reboot approval)

Compare the FAPI association timeline of two consecutive fresh boots, and read
the AP's rejection counter and RSSI for the client MAC at the moment of the
rejection. That separates "the client never transmits" from "the AP rejects what
it receives" and decides whether the shared cause is the same one that drops
ordinary TX.
