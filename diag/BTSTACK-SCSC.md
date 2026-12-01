# BTstack on the M6: SCSC H4 transport works, HCI init stalls after Reset

Date: 2026-12-01, RAM image hw9, boot `d5acdff5-3b63-4432-9ba1-336ac338e141`.

## Why BTstack
The kernel has no Bluetooth subsystem (`/proc/net/protocols` has neither HCI,
L2CAP nor SCO; no `/sys/class/bluetooth`), yet stock Android drives the controller
entirely from userspace over `/dev/scsc_h4_0`. BlueZ needs `AF_BLUETOOTH` sockets
and an `N_HCI` line discipline, so it cannot run here. BTstack's `posix-h4` port
with a custom UART backend is the only realistic stack.

## What was built
- BTstack `HEAD` (bluekitchen/btstack), compiled with musl
  `arm-linux-musleabihf-gcc 11.2.1`; its libc is shipped alongside the binary.
- `platform/posix/btstack_uart_scsc.c` (`diag/btstack-scsc/btstack_uart_scsc.c`):
  `open("/dev/scsc_h4_0", O_RDWR|O_NOCTTY|O_NONBLOCK)`, `read`/`write`, no termios.
  One data source on the fd for both directions.
- `port/posix-h4/main-scsc.c` = upstream `main.c` with the uart driver swapped
  (`diag/btstack-scsc/main-scsc.patch`, `diag/btstack-scsc/Makefile.diff`).
- Binary `a2dp_source_demo`, 2 488 408 bytes, sha256
  `ed9364ce6f559503e1c7de807b8f6f98b87cfd38496dc41d01beb0f9433fd875`,
  delivered over SSH stdin, sha256 matched on the device.

## Proven: the H4 link works end to end
The driver hands out **H4 fragments** of 1, 2, N bytes, not whole packets. With
the transport buffering fragments and handing H4 exactly the bytes it asked for:

```
SCSC_RX 1 04 / SCSC_RX 2 0f04 / SCSC_RX 4 00010000   <- 04 0f 04 00 01 00 00
```

- `H4_COMPLETE type=04` — BTstack's own parser accepts the event.
- `handle_command_complete_event`: opcode `0x0c03` (Reset), status `0`, size 6,
  `num_cmd_packets` refreshed to 1.

Standalone control, `diag/hci-reset.c`: `04 0f 04 00 01 00 00 04 0e 04 01 03 0c 00`
(Command Complete + Command Status) — the controller is healthy.

## Where it stalls
`hci_initializing_run()` sits in `HCI_INIT_W4_SEND_RESET`: the 100 ms timeout fires
and re-sends Reset, but the substate never advances, so
`HCI_INIT_SEND_READ_LOCAL_VERSION` is never reached. Debug builds confirm the
Command Complete *is* parsed before the stall, so the suspects are the timeout being
re-armed endlessly and the `initialized_state` contract that decides the next step.

## Two transport bugs found and fixed on the way
1. Blocking the run loop inside `receive_block` while waiting for a partial packet
   → the fd data source spun and the loop starved.
2. `memmove(rx_buf, rx_buf + len, rx_len - len)` with `rx_len == len` read past the
   buffer; it now branches on `sx_len > len`.

## Reproducing
```
cd port/posix-h4 && make CC=<musl-gcc> a2dp_source_demo
LD_LIBRARY_PATH=<musl libc dir> ./a2dp_source_demo
```
The transport logs every block as `SCSC_RX <len> <hex>`.

## Next
Instrument the `hci_initializing_run` timeout path (is `hci_stack->timeout` re-armed
every cycle?) and the `initialized_state` contract; then fix the substate transition
and confirm Read Local Version.
