# BTstack reaches HCI_STATE_WORKING on the M6

Date: 2026-12-01, RAM image hw9. Binary `a2dp_source_demo` 2 489 372 bytes,
sha256 `8078f194ceb4964e1235a68995b422a9159afa80f6b6dd588fd0f2978381cfae`.

## Root cause of the five-step stall

`btstack_uart_posix.c` (the reference transport) keeps the *outstanding request*
across readable events: `receive_block()` records `(data, len)` and
`process_read()` subtracts what it read, calling `block_received()` only when the
count reaches zero. My SCSC transport instead re-read on every call and always
answered `block_received()`, which desynchronised h4's `read_pos`: the header of
the next event was parsed at offset 3 instead of 1, `bytes_to_read` became
`0x0e04`'s low byte and the state machine never saw the payload.

Rewritten to the reference contract (`diag/btstack-scsc/btstack_uart_scsc.c`):

```c
static uint8_t *rx_data; static uint16_t rx_len;
static int scsc_rx_pump(void){          /* 1 when the request is satisfied */
    if (!rx_len) return 0;
    ssize_t n = read(ds.source.fd, rx_data, rx_len);
    if (n <= 0) return 0;               /* EAGAIN */
    rx_data += n; rx_len -= n;
    return rx_len == 0;
}
```
and both the data-source handler and `receive_block` loop `while (scsc_rx_pump())`,
so a whole 128-byte event queued by the driver completes in one go.

## Verified initialisation (device log, `vi.txt`)

```
hci_power_control: 1, current mode 0
scsc h4 open fd 8
Manufacturer: 0x0075            <- Samsung, unknown to BTstack (harmless)
HCI Version 0x0008 / LMP 0x0008
local name:                     <- name is unset, hence the 0x12 write
Command 0x.. supported ...      <- 64-byte supported-commands table parsed
Local supported commands summary 0000eb5d
Local Address, Status: 0x00: Addr: 40:ED:98:11:11:4D
ACL size module 1021 -> used 1021, count 26
BR/EDR support 1, LE support 1
le_read_maximum_data_length: tx octets 251, tx time 2120 us
hci_init_done -> HCI_STATE_WORKING
HCI Working!
BTstack up and running on 40:ED:98:11:11:4D.
```

The stack then starts its SM key generation (IRK `C7CF41E7...`, DHK `B54FC673...`)
and creates `/tmp/btstack_40-ED-98-11-11-4D.tlv`.

## Diagnostics added

`main-scsc.c` installs a one-line `hci_dump_t` that prints stack log messages to
stderr; without it `log_info` was swallowed by the packet-logger impl and the
console showed only transport hex.

## Next

Classic discovery + pairing + A2DP source streaming; the controller reports
BR/EDR support and 26 ACL buffers, so the path is open.
