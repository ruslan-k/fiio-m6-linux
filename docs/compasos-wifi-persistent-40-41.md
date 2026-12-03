# M6 installed build: Wi-Fi connects and remembers its network

## What changed

`boards/fiio_m6/boot/m6-wifi.sh` (probes 40–41):

1. **The profile is remembered on the card.** The supplicant's config stays in
   tmpfs (`/run/m6-wpa/state/wpa.conf`) because it drops to `AID_WIFI` and vfat
   has no `chown`; on `start` the script copies the saved profile from
   `/usr/data/.wifi/wpa.conf` into tmpfs, and on `stop` it copies the live config
   back. `/usr/data` is the card's `.compasos-m6` state dir when a card is
   mounted, so a network survives reboots. The image never carries credentials.
2. **`start` now actually connects.** This wpa_supplicant build parses a profile
   but never issues `CONNECT` on its own: the interface sat at
   `wpa_state=DISCONNECTED` for 60 s while the scan showed the AP at −21 dBm.
   With `ENABLE_NETWORK all` + `REASSOCIATE` after readiness it goes
   `COMPLETED` on the first attempt.

## Why the chown moved

A first attempt put `CONFIG` straight on the card. It failed with
`chown: /usr/data/.wifi: Operation not permitted` (vfat) and, more importantly,
would have handed the supplicant a root-owned `0700` file it cannot read after
dropping to `AID_WIFI`. Keeping the live config in tmpfs and copying it fixes
both.

## Hardware evidence (installed build, `p22`)

| Step | Observed |
|---|---|
| radio | scan sees `hellyeah` at 2412 MHz, −21 dBm, `WPA2-PSK-CCMP`; `wlan0` up with factory MAC `40:ed:98:11:11:57` |
| manual start, profile supplied | `M6_WPA_READY`, `wpa_state=COMPLETED` |
| DHCP | lease `192.168.50.226/24`, DNS from the router |
| gateway | `ping -c 3 192.168.50.1` → 3/3, 0 % loss, 5.6/14.5/32.2 ms |
| HTTP | `wget http://192.168.50.1/` exit 0 |
| persistence | `stop` → `M6_WPA_PROFILE_REMEMBERED`, profile rewritten on the card |
| cold boot `7ef64e3d…` | `/etc/m6-wifi.sh start` with **no** profile injection → `COMPLETED`, DHCP `.226`, ping 3/3 |

Images: rootfs `24febf35…` (only `etc/m6-wifi.sh` differs from `385390…`),
`p22` partition reads back `76d77e0f…`; previous rootfs kept on device as
`rootfs.cpio.gz.before-wifi-41`.

## Scope and limits

- Not measured: throughput, coexistence, reconnect after the AP restarts, and
  the in-player Wi-Fi screen (it needs a physical tap).
- The player still starts Wi-Fi only from its own UI; the installed build boots
  with the radio down by design (battery), and now reconnects without retyping
  the passphrase.
- USB Storage is still `exit 127`: the player is capability-free with a
  read-only `/sys`, so reconfiguring the gadget is not something the vendor
  script can do from inside its sandbox.
