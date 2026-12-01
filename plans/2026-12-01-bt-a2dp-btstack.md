# Plan: Bluetooth A2DP on FiiO M6 via BTstack (consultation, 2026-12-01)

Source: chatgpt-use `m6-bt-a2dp-20261201`, conversation `6b0f0472-6300-83ed-9de0-44cd026b0908`.
Verdict in short: **abandon the stock bluedroid HAL + musl shim; port BTstack's POSIX-H4 backend to
`/dev/scsc_h4_0`.** BlueZ is a dead end here (needs `AF_BLUETOOTH` kernel sockets and an `N_HCI`
line discipline, neither exists). No kernel rebuild needed.

## Verified on device before this plan
- Kernel has no HCI/L2CAP/SCO protocols; `/sys/class/bluetooth` absent; stock Android still has BT
  working with `/dev/scsc_h4_0` open from `com.android.bluetooth`.
- Our `h4-probe` gets valid HCI responses and completes a 5.12 s Inquiry in RAM Linux.

## Ordered steps

1. **Clone and pin BTstack**, build the posix-h4 port with the existing musl cross compiler
   (`~/m6-toolchain/arm-linux-musleabihf-cross/bin/arm-linux-musleabihf-gcc`), `-static` where possible.
2. **New transport backend** `btstack_uart_scsc.c`: plain `open(O_RDWR)`, `read`/`write`/`poll`,
   **no termios** (the upstream posix UART path requires `tcsetattr` and will not work on this char
   device). Keep BTstack's H4 parser untouched; if writes need whole packets, buffer them whole.
3. **HCI bring-up** with generic H4: Reset, Read Local Version/Features/Supported Commands,
   Read Buffer Size, Read BD_ADDR → `HCI_STATE_WORKING`. Log PacketLogger format; `h4-probe` is the
   positive control.
4. **ACL connection** to a known headphone address: Connection Complete status 0, valid handle,
   bidirectional ACL traffic, Completed Packets events. This is the first capability that HCI-only
   tests do not prove.
5. **Pairing/bonding** via Classic GAP security, link keys via `btstack_link_key_db_tlv`, state under
   `/run/m6-bt/`. Use the controller's reported address; do not touch EFS.
6. **`a2dp_source_demo`** as-is (sine): SDP Audio Sink 0x110B → AVDTP PSM 0x19 → Discover →
   Get Capabilities → Set Configuration → Open → Start → audible tone. SBC only, S16_LE, 44.1/48 kHz,
   16 blocks, 8 subbands.
7. **Real PCM**: replace the tone with `-f s16le -ar 44100 -ac 2` from a file or a Unix socket, with a
   bounded ring buffer paced by the sample clock and the controller's ACL credits.
8. **Player integration**: player never touches ALSA when BT is selected; the BT daemon owns
   `/dev/scsc_h4_0` exclusively and the player talks to it over `AF_UNIX`.

## Architecture note
A2DP source does not use SCO, the SCSC PCM path or the ES9018 DAC: PCM is SBC-encoded in userspace and
sent over HCI ACL; the headphones decode. So no audio-route work is required.

## Abandon order
1. BlueZ — stop immediately (no kernel BT sockets).
2. Musl HAL shim — stop (incompatibility tail is unbounded; see this session's log).
3. Stock bluedroid under genuine Bionic — keep as a fallback only; the correct HAL access sequence is
   `hw_get_module` → `module->methods->open` → `btdev->get_bluetooth_interface()`, **not** treating
   `HMI` itself as the interface and **not** `hw_module_t::dso`.
4. BTstack — diagnose ACL framing/init against a stock HCI capture if it stalls.

## Concrete correction to our probe
`diag/BT-HAL-INIT-PROBE.md` is wrong in one point: `HMI` is a `hw_module_t`, and the interface is
reached through `methods->open()` + `get_bluetooth_interface()`. That alone does not fix the approach,
but the document must not claim otherwise.

## Licensing
BTstack's license restricts commercial use; fine for personal experimentation, needs review before
redistribution.
