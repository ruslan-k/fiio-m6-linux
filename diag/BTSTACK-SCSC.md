# BTstack on the M6: SCSC H4 transport works, HCI init stalls after Reset

Date: 2026-12-01, RAM image hw9, boot `d5acdff5-3b63-4432-9ba1-336ac338e141`.

## Why BTstack
The kernel has no Bluetooth subsystem (`/proc/net/protocols` has no HCI/L2CAP/SCO,
no `/sys/class/bluetooth`), yet stock Android drives the controller entirely from
userspace over `/dev/scsc_h4_0`. BlueZ needs `AF_BLUETOOTH` sockets and an `N_HCI`
line discipline, so it cannot run here. BTstack's `posix-h4` port with a custom
UART backend is the only realistic stack.

## What was built
- BTstack at `HEAD` of bluekitchen/btstack, built with the musl cross compiler
  `arm-linux-musleabihf-gcc 11.2.1` (startup code + libc shipped alongside).
- `platform/posix/btstack_uart_scsc.c`: `open("/dev/scsc_h4_0", O_RDWR|O_NOCTTY|O_NONBLOCK)`,
  `read`/`write`, no termios. Registered as a read+write data source on the fd.
- `port/posix-h4/main-scsc.c` = upstream `main.c` with the uart driver swapped.
- Binary: `a2dp_source_demo`, 2 488 440 bytes, sha256
  `84497ce5fbbf0ab0739db6c71bc3a6fd8f58a3f131c8ffceff021af6c5bd4c6c`,
  delivered over SSH stdin, sha256 matched on device.

## Proven
- HCI Reset reaches the controller and is answered:
  `SCSC_RX 1 04`, `SCSC_RX 2 0f04`, `SCSC_RX 4 00010000`
  → one complete `04 0f 04 00 01 00 00` (Command Complete, status 0).
- BTstack's own H4 parser accepts it: `H4_COMPLETE type=04`.
- Standalone proof that the device is healthy: `diag/hci-reset.c` gets
  `04 0f 04 00 01 00 00 04 0e 04 01 03 0c 00` (Command Complete + Command Status).

## Where it stalls
After the first Reset complete, no further HCI command is issued: `hci_init()` never
advances to Read Local Version / Read Buffer Size, and the run loop goes idle.
`btstack_uart_config_t.device_name` defaults to `ttyACM0`, and BTstack's chipset
detection runs before the first command, so the init state machine appears to be
waiting on something that never arrives. Not yet determined whether it is chipset
detection, a missing `btstack_chipset_t`, or flow-control setup.

## Reproducing
```
cd port/posix-h4 && make CC=<musl-gcc> a2dp_source_demo
LD_LIBRARY_PATH=<musl libc dir> ./a2dp_source_demo
```
The transport logs every received block as `SCSC_RX <len> <hex>`.

## Next
Wire `log_info` output (`ENABLE_LOG_INFO`/`ENABLE_LOG_ERROR`) into stderr to see the
init state machine's own trace, then pick the chipset explicitly
(`hci_set_chipset(NULL)` / a no-op chipset) so no Android-specific init script is
requested.
