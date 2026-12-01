# Bluetooth on the FiiO M6: what is proven

Everything below is measured on the unit (fastboot `048df47627d4` / adb
`0000048df47627d4`), either in the RAM Linux image or in the stock Android 1.0.4
boot that the device returned to on 2026-12-01. Raw dumps stay private.

## Hardware and kernel transport

- Kernel driver `scsc_bt` probes at boot: `scsc_bt_module_init: SCSC MX BT Driver`
  then `slsi_bt_service_probe: BT service probe`.
- The H4 character device `/dev/scsc_h4_0` exists and answers HCI commands from
  the RAM image: our own `h4-probe` (static musl ARM binary, no BlueZ) gets a
  valid HCI version response and the controller's BD_ADDR, and a single 5.12 s
  GIAC Inquiry returns `Command Status 0` and `Inquiry Complete 0`.
- The running RAM kernel registers **no** HCI/L2CAP/SCO protocols and has no
  `/sys/class/bluetooth`, so there is no Bluetooth subsystem in that kernel.

## The stock stack does bring the controller up

Enabled in the recovered stock Android boot (`service call bluetooth_manager 6`);
no pairing, no scanning, no configuration edits:

- `scsc_bt_h4_open: (h4_users=0)`, `slsi_sm_bt_service_start: using stack supplied Bluetooth address`
- userspace chain completes:
  `start_up -> event_finish_startup -> firmware_config_callback -> do_postload ->
  event_postload -> sco_config_callback postload finished`
- `dumpsys bluetooth_manager`: `state: STATE_ON`, `name: FiiO M6`, 0 bonded
  devices, profiles GATT/HFP/A2DP/AVRCP/MAP/HID loaded.

Non-fatal driver warnings seen there:

- `/system/etc/wifi/mx140/conf/bluetooth/bt.hcf` does not exist on this unit
  (the driver requests it, then continues).
- `/efs/bluetooth/bt_addr` cannot be opened by the `bluetooth` domain
  (`filp_open() failed ... with -13`, AVC `getattr` denial, `permissive=1`).

## Where the Bluetooth address comes from

Three different values exist on this unit and they must not be confused:

| source | value |
|---|---|
| EFS file `/efs/bluetooth/bt_addr` (0600 root:system) | `40:ED:98:11:11:4d` |
| `/sys/module/scsc_bt/parameters/bluetooth_address` | 37533547891852 = `22:22:F5:CA:0C:8C` |
| address reported by the stock stack | `22:22:F5:CA:0C:8C` |

The driver prefers the `bluetooth_address` module parameter when it is non-zero,
otherwise the SoC unique-id byte layout, then the EFS file — but only if the file
can be opened. Stock Android's `bluetooth` domain cannot open EFS, so the stack
ends up using the module-parameter value.

Our RAM image runs as root on initmountns without SELinux, reads the EFS file
fine, and the HCI probe reports **the EFS address** — so the RAM path takes the
EFS branch of the same driver.

## What is missing for Bluetooth audio in RAM Linux

Not the controller, not the firmware loader, not the vendor HAL: all proven. The
missing piece is the HCI stack itself.

Two viable routes:

1. **Kernel with `CONFIG_BT`** — excluded by the project rules (no kernel rebuild).
2. **Self-contained userspace stack** over `/dev/scsc_h4_0` (BlueZ mini or the
   stock BTstack). Stock `bluetooth.default.so` loads in a copied Bionic runtime
   (`M6_BT_HAL_HMI_OK_CALLBACKS_NOT_CALLED`), but no HAL callbacks were invoked,
   so the next step is driving the H4 device from a real stack rather than the HAL.

## Not established

- That A2DP playback works on this unit at all (only stack enable was tested).
- Whether `bt.hcf` matters on the M6 — driver continues without it.
- Any emberton/other speaker discovery: not attempted here.
