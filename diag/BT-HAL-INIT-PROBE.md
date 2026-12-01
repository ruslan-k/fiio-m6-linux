# Bluetooth HAL init probe (stock bluedroid on plain ARM Linux)

## What the stock stack proves about the kernel

On the recovered stock Android boot (1.0.4, kernel `3.7.5`, same kernel the RAM
image boots):

- `/proc/net/protocols` has **17 lines and no HCI/L2CAP/SCO/RFCOMM**;
  `/sys/class/bluetooth` does not exist; no `bluetooth`/`hci` module is loaded.
- `com.android.bluetooth` (pid 3069) has **`/dev/scsc_h4_0` open on fd 76**, and
  `bluetooth.default.so` contains `system/bt/hci/src/hci_hal_h4.c` / `bt_hci_h4`.

Conclusion: this platform's Bluetooth runs **entirely in userspace over the H4
character device**. The missing kernel `CONFIG_BT` is therefore *not* a blocker
for BT audio in RAM Linux — which removes the only reason a kernel rebuild was
considered.

## HAL interface layout (static analysis, armv7 ELF)

`HMI` is a `hw_module_t` at `0x14c248` in `.data`:

| word | value | meaning |
|---|---|---|
| 0 | `0x48574d54` | `HARDWARE_MODULE_TAG` |
| 1 | `1` | `HARDWARE_MODULE_ID_BLUETOOTH` |
| 2 | `0x10f747` | name `"bluetooth"` |
| 3 | `0x10f751` | author `"Bluetooth Stack"` |
| 4 | `0x10f761` | author `"The Android Open Source Project"` |
| 5 | `0x14c244` | `dso` — **points into `.data`, not `.data.rel.ro`** |

`0x14c244` holds the `bt_interface_t` words (`size`, `init`, `cleanup`, `enable`,
`disable`, …). Because the dso pointer lands in writable `.data`, its first word
`0x46da5` (290 213) is *not* a plausible struct size (`sizeof(bt_interface_t)`
for Android 7 is `0x12d` = 301). The table is therefore **relocated at load
time**, and the file's raw words cannot be trusted for offsets — the probe must
read the structure from the loaded library in memory.

## What the probe does

`bt_init_probe.c`: `dlopen(RTLD_NOW|RTLD_LOCAL)` the stock HAL under a 40 s
`alarm()`, print the `hw_module_t` and `bt_interface_t` fields read through the
real pointers, then call `init()` with a callbacks array and report the return
code plus which callbacks fired. It runs from the buildroot musl userspace of the
RAM image using a matching musl `libc.so`/`ld-musl-armhf.so.1` shipped alongside.

## Not yet established

- Whether `init()` succeeds in RAM Linux (requires a RAM boot).
- Whether the A2DP path additionally needs Android framework audio services —
  `audio.a2dp.default.so` exists on the unit but is a separate HAL.
