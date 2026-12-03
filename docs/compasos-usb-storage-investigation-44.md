# USB Storage on the M6: what the kernel will and will not do

## Verdict

**Not delivered.** The player's `USB Storage` entry still exits 127, and the
kernel route that should replace it does not work from CompasOS as built.
Nothing was left half-configured: the installed image still boots with an
adb-only gadget, and the change that staged `mass_storage.0` was reverted in the
tree.

## What is proven

**The hardware and this kernel can do it** — Android's own gadget on the same
device reports three interfaces to the host:

```
3-2:1.0  cls=ff/ff/00   (MTP)
3-2:1.1  cls=08/06/50   usb-storage     <- the SD/ISO as a drive
3-2:1.2  cls=ff/42/01   usbfs (adb)
bNumInterfaces=3
```

and `/init.samsungexynos7570.usb.rc` gives the vendor recipe: create
`mtp.0`, `adb.0`, `mass_storage.0`, `uac2.0` at init, symlink all four into
`configs/c.1` at boot, then per mode `enable 0` → ids → function settings →
`android_usb/functions` → `UDC` bind → `enable 1`. In MTP mode the LUN file is
always `/system/etc/fiio_mtp_driver.iso` (41,943,040 B — the 40 MiB disk that
appeared on the host in an earlier probe).

**In CompasOS the same steps produce one interface only** (`ff/42/01`, adb):

| Attempt | Result |
|---|---|
| create `mass_storage.0`, link into `c.1`, UDC unbind/rebind | host still `bNumInterfaces=1`; device re-enumerated, so descriptors were re-read |
| boot-time creation + link before the UDC bind | same |
| `enable 0` → ids → `functions "mass_storage,adb"` → UDC → `enable 1` | `android_usb/functions` stays empty; the shim is a no-op here, no symlink appears |
| set `lun.0/file` to the ISO, `stall 0`, link only `mass_storage`, rebind | UDC refuses: `write error: Not supported`, `state=not attached` |
| both functions linked, order varied, rebind | UDC again `not attached` — the link drops off USB until a reboot |
| **whole gadget rebuilt from scratch** (`rmdir g1`, recreate `adb.0` + `mass_storage.0`, LUN = the vendor ISO, `stall 0`) | `UDC` write returns `write error: Not supported`, `state=not attached` — this is the decisive one: a fresh gadget with the vendor's own ISO still refuses to bind |

`soft_connect` (`/sys/class/udc/13600000.dwc3/soft_connect`) does force a real
re-enumeration — that is the only way to make the host re-read descriptors
without a cable pull — but it cannot re-run the function bind, so it does not
help.

Gadget attributes were compared field by field with Android's working gadget
(`bDeviceClass=0`, `bcdUSB=0x0210`, `bcdDevice=0x0318`, `MaxPower=63`,
`bmAttributes=0x80`, `idVendor/idProduct=04e8:6860`): identical. The difference
is in how the composite assembles the configuration, not in the settings.

## Cost

Each failed bind drops the USB link until reboot. One drop also took the player
down (register dump from `compas_player_t` in `dmesg`); the session was still
reachable over Wi-Fi, which is exactly why the LAN listener was added first
(probes 42–43).

## What a future attempt needs

1. Reproduce Android's gadget exactly: all four functions (`mtp.0`, `adb.0`,
   `mass_storage.0`, `uac2.0`) created at the same point and linked in the same
   order, with the vendor ISO as the boot-time medium.
2. If the composite still refuses, read the vendor's `usb_f_*` sources against
   this kernel's `composite.c` — the fork likely requires the function set to be
   fixed before the first `UDC` write, which is what the rc does and we do too,
   so the remaining difference is elsewhere.
3. Only then build the sandbox-side switch: the player is capability-free with a
   read-only `/sys`, so the write must come from the supervisor
   (`m6_chroot.c`), which also has to unmount the card in both mount namespaces
   before the LUN can be backed by `/dev/mmcblk1p1`.

Until that exists, files reach the player through `adb push/pull`, SSH, or a
card reader.

## State of the installed image

The device still runs the probe-43 image, whose boot script creates and links
`mass_storage.0` with an empty LUN. That is inert on this kernel (the host sees
one adb interface, the player boots and plays normally), so it was left in place
rather than spending another p22 rewrite; the tree no longer contains it.
