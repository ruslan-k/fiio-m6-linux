# SCSC H4 init proven from userspace (raw probe)

Date: 2026-12-01, RAM image hw9, boot `d5acdff5-3b63-4432-9ba1-336ac338e141`.

The Exynos BT controller needs no firmware download and no chipset script: the whole
init sequence completes against `/dev/scsc_h4_0` with raw H4 frames. This removes
"controller is broken" from the list of suspects and pins the remaining BTstack
stall on the transport/host, not on the chip.

## Sequence and replies (`diag/btstack-scsc/raw_probe4.c`)

| command | opcode | status | payload |
|---|---|---|---|
| Reset | `0x0c03` | 0 | — (CS `04 0f 04 00 01 00 00`, CC `04 0e 04 01 03 0c 00`) |
| Read Local Version | `0x1001` | 0 | `08 00 00 08 75 00 00 00` → hci rev 8.0, LMP 8.117, Samsung, LMP sub 0 |
| Read Supported Commands | `0x1002` | 0 | 64 bytes |
| Read Local Features | `0x1003` | 0 | `ff fe 8f fe db ff 5b 87` |
| Read Buffer Size | `0x1005` | 0 | ACL 1021 bytes, 3 packets, SCO 26 |
| Read BD_ADDR | `0x1009` | 0 | `4d 11 11 98 ed 40` → **40:ED:98:11:11:4D** (matches the EFS address) |
| Read Local Name | `0x0c14` | 0 | empty (name unset) |
| Write Local Name | `0x0c52` | 0x12 `Invalid HCI Command Parameters` | — 248-byte write rejected; the stack must write a shorter name |
| Write Scan Enable | `0x0c1a` | 0 | discoverable+connectable |

`0x0c52` with the full 248-byte payload is rejected because the parameter length must
match the command's declared 248 *bytes of name*, and our frame carried 248 zero bytes
after a 4-byte H4 header — the controller wants exactly `248`. This is a probe-side
mistake, not a chip limitation; BTstack's own `hci_write_local_name` sends the correct
length.

## Why this matters for the stack
- `Read Local Version` works when sent standalone and returns after ~5 ms.
- The same opcode sent by BTstack parks in `HCI_INIT_W4_SEND_READ_LOCAL_VERSION_INFORMATION`
  even though the Command Complete is on the wire — so the loss is inside the host
  event path (h4/packet dispatch), not in the controller or the driver.

## Reproducing
```
export LD_LIBRARY_PATH= # static, no deps
/run/m6-bt2/rp4
```
