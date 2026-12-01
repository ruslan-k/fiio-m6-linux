# BTstack on the M6: H4 transport works, HCI init stuck after the first Reset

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
- `diag/btstack-scsc/btstack_uart_scsc.c` — transport for the char device:
  `open(O_RDWR|O_NOCTTY|O_NONBLOCK)`, `read`/`write`, no termios, one data source
  for both directions, fragments reassembled with leftovers kept for the next packet.
- `diag/btstack-scsc/main-scsc.patch`, `Makefile.diff` — the port's `main.c` and
  `Makefile` swapped onto that transport.
- Binary `a2dp_source_demo`, 2 488 396 bytes, sha256
  `3a094cfb083beeb00c83820104405a8429d34e4f06c9306426c61d2695e707f4`,
  delivered over SSH stdin, sha256 matched on the device.

## Proven: the H4 link works end to end
The driver hands out **H4 fragments** of 1, 2, N bytes, not whole packets.
With the transport buffering fragments and handing H4 exactly the bytes it asked for:

```
SCSC_RX 1 04 / SCSC_RX 2 0f04 / SCSC_RX 4 00010000    <- 04 0f 04 00 01 00 00
```

- `H4_COMPLETE type=04` — BTstack's H4 parser accepts the event.
- `handle_command_complete_event`: opcode `0x0c03` (Reset), status `0`, size 6.
- `hci_initializing_event_handler_command_completed`: opcode matches
  `last_cmd_opcode` at substate 1 (`HCI_INIT_W4_SEND_RESET`) and the state machine
  advances to `HCI_INIT_SEND_READ_LOCAL_VERSION_INFORMATION`.

Standalone control, `diag/hci-reset.c`: `04 0f 04 00 01 00 00 04 0e 04 01 03 0c 00`
(Command Complete + Command Status) — the controller itself is healthy.

## Where it stalls
After the advance, `hci_initializing_run()` is reached with
`HCI_INIT_SEND_READ_LOCAL_VERSION_INFORMATION` and
`hci_can_send_command_packet_now()` returning 1, yet `hci_send_cmd()` never puts
`01 10 0c 00` on the wire — the device only ever sees the second `01 03 0c 00`
(the Reset resend). The loss is between `hci_send_cmd` and `scsc_send_block`,
not in the transport or the controller.

## Bugs found and fixed on the way
1. Blocking inside `receive_block` while waiting for a partial packet starved the
   run loop (fd data source spun without dispatching).
2. Read-until-EAGAIN consumed bytes belonging to the *next* packet: `h4` asks only
   for `bytes_to_read`, so a greedy read swallowed the tail of the Reset reply and
   the following event became garbage. Reading at most once per call, keeping
   leftovers, fixed reassembly.
3. `memmove(rx_buf, rx_buf + len, rx_len - len)` with `rx_len == len` read past the
   buffer; now branches on `sx_len > len`.

## Update: Read Local Version now goes out, init stops on the next step
The transport was the blocker after all. `hci_send_prepared_cmd_packet` →
`hci_send_cmd_packet` → `send_packet` runs (confirmed by instrumenting each
stage), but the bytes never reached the fd with the buffered-reassembly version.
After replacing `receive_block` with the single-read/leftover model the command
appears on the wire:

```
SCSC_RX 4 01030c00          <- Command Status for the (re-sent) Reset
SCSC_TX 4 01011000          <- Read Local Version Information, opcode 0x1001
SCSC_RX 2 040e              <- Command Complete follows
```

`hci_initializing_run` enters substate 2
(`HCI_INIT_W4_SEND_READ_LOCAL_VERSION_INFORMATION`) and stops there. So both the
outgoing path and the fragment reassembly are now correct, and the remaining work
is the event → substate transition for the Read Local Version Command Complete.

## Root cause of the stall: the fd flush called `receive_block(NULL, 0)`
A run-loop spin was hiding everything else: every readable event called
`scsc_receive_block(NULL, 0)`, which returned immediately, leaving h4's
`bytes_to_read` untouched. The stack was burning CPU in `R` state (95 124 calls in
4 s) and never handed the driver bytes to h4, so only the Reset got through by
accident of the timer path.

Fixed by flushing through h4's own callback:

```c
} else if (!tx_len && block_received) {
    block_received();   /* hand h4 whatever arrived; was a spin on len=0 */
}
```

With the flush, the full sequence runs every time (3/3 runs):

```
SCSC_TX 4 01030c00  Reset
SCSC_RX 2 040e / 04 / 0103 / 0c0004 / 0e / 04 / 0103   Command Status
SCSC_TX 4 01011000  Read Local Version (0x1001)
SCSC_RX 2 040e                                          Command Complete
```

## Next
Trace `hci_initializing_event_handler_command_completed` for opcode `0x1001`
(the `last_cmd_opcode` compare) and, if it matches, why
`hci_initializing_run` does not leave
`HCI_INIT_W4_SEND_READ_LOCAL_VERSION_INFORMATION`. Second suspect: the main loop
polls the fd data source for the *next* fragment only on a readable event, so a
complete Command Complete payload sitting in the leftover buffer must be delivered
without waiting for new bytes — check that `receive_block` is re-entered after
`block_received()` returns.

## Reproducing
```
cd port/posix-h4 && make CC=<musl-gcc> a2dp_source_demo
LD_LIBRARY_PATH=<musl libc dir> ./a2dp_source_demo
```
Every transfer is logged as `SCSC_RX`/`SCSC_TX <len> <hex>`.
