# FiiO M6 (Exynos 7270) — GabagoolOS migration

**New player target: GabagoolOS (Rockbox/LVGL).** Development is moving from
CompásOS to GabagoolOS. The existing CompásOS source and all hardware
bring-up/recovery evidence are retained as a baseline; the current boot
scripts still launch CompásOS. No working GabagoolOS M6 binary or flashable
image is available yet.

- [Migration plan and acceptance gates](docs/gabagoolos-m6-migration.md)
- [Pinned upstream checkout, simulator build and experimental DECON adapter](gabagool/README.md)
- [Latest persistent disk-root RAM probe](docs/compasos-diskroot-ram-probe-51.md)

**Current safety status:** the p43 ext4 root was proven through RAM transport;
stock p22 recovery was restored after the earlier installation experiment.
Historical reports below describe their respective test dates, not current
installed state. Do not flash or alter BCB/boot partitions for this migration.

---

# FiiO M6 (Exynos 7270) — Linux from RAM: audio + Wi-Fi

Diagnostic snapshot of a **RAM-booted BusyBox Linux** on a FiiO M6, running the
`compas-player` build outside the Android framework. Stock `kernel/ramdisk/dtb`
partitions are never flashed; the image is staged over fastboot and boots into
RAM. A successful restart returns to installed Android 1.0.4; an acknowledged
ADB reboot request alone is not proof that a restart occurred.

Current stage: **The reproduced RAM Android SError blocker is fixed: the adapter now preserves the native bootloader's 8 MiB reservation at 0x5f800000. Both the unchanged device archive and the in-place bootstrap handoff reach Android boot completion; 75 M6-specific tests pass. Earlier RAM images must be rebuilt with this fix. CompasOS previously booted its sandboxed player with microSD settings persistence, and Wi-Fi is accepted by the owner. This is still not an installable release: final CompasOS audio/BT, media-library/network Settings, physical screen/touch acceptance and independent flash recovery remain open.** See the [isolated A/B and actual handoff](docs/compasos-native-memreserve-fix-17-19.md).

**Installed in internal memory (probe 39):** [report](docs/compasos-internal-install-39.md).
CompasOS now boots from the **recovery partition `p22`** with no host: normal
power-on still boots Android 1.0.4 untouched (kernel/ramdisk/dtb/bootimg hashes
unchanged), `adb reboot recovery` boots CompasOS from eMMC. Verified twice, both
directions, 79 M6 tests. The installed init reboots into Android on any failure
instead of hanging. USB Storage (exit 127), Bluetooth, Wi-Fi integration and a
photographed physical pass remain open.

**Wi-Fi on the installed build (probes 40–41):** [report](docs/compasos-wifi-persistent-40-41.md).
`/etc/m6-wifi.sh start` now connects (this supplicant never issues `CONNECT`
itself) and the network is remembered on the card between boots: cold boot
`7ef64e3d…` reached `COMPLETED`, DHCP `192.168.50.226` and 3/3 ICMP with no
manual profile. The image still carries no credentials.

**USB Storage (probes 42–44):** [investigation](docs/compasos-usb-storage-investigation-44.md).
The kernel and hardware can expose a mass-storage drive (Android's own gadget
reports `08/06/50` + `usb-storage` on the same device), but CompasOS's configfs
attempts never get past `bNumInterfaces=1`, and linking the function kills the
UDC bind until reboot. Feature not delivered; the tree was reverted to the
working adb-only gadget. Out-of-band SSH (`0.0.0.0:2222`, key-only) was added
first, and it is what kept the device reachable through those failures.

**Media + recovery progress:** [tests 35–36](docs/compasos-media-recovery-35-36.md).
The microSD is now bound at the player's real media root `/data/mnt/sd_0`, the M6
board build validates `mmcblk1` (real SD slot, not the internal eMMC), and a
capability-free probe inside the player's namespace listed card audio through the
library walker (**77 tests pass**). An ordinary `adb reboot bootloader` from stock
Android landed in **firmware 1.0.4 stock recovery** (MTP); Power + Play returned to
Android. No boot partition written. Still open: physical UI/touch/audio on card
content, USB Storage (exit 127), Wi-Fi/BT integration, and one flash from recovery.

**Internal-carrier progress:** [tests 33–34](docs/compasos-auto-accept-33-34.md)
automatically accept stable sandboxed player startup and survive both 120-second
deadlines, without an agent-written acceptance marker. Failure still restores
Android and reaches fastboot. Player caps remain zero; no privileged control/log
FD leaks into the player, and installed ramdisk read-back matches backup.
75 tests pass. CompasOS is left running in RAM; original Android remains installed.
Native installed boot, old-root reclamation, late/independent recovery and
Wi-Fi/BT/audio/input/library/USB Storage acceptance remain open (Storage exit 127).
Startup liveness is not full functional health. No boot partition was flashed.

See the latest [SD persistence report](docs/compasos-sd-persistence-20261202.md) and [cross-boot receipt](docs/compasos-sd-persistence-20261202.json). Earlier: [CompasOS candidate report](docs/compasos-ram-candidate-20261202.md), [hardware receipt](docs/compasos-first-boot-20261202.json), and [actual-image emulator proof](docs/compasos-real-image-emulator-20261202.json).

Accepted networking baseline (2026-12-02): **Cold stock Android control and the following fresh RAM boot both passed WPA2/CCMP, DHCP, bidirectional LAN ICMP and Internet ICMP (70/70 probes each). The RAM boot then completed a 10-minute gateway check, 601/601 replies, zero disconnect events and zero 0x800C errors. Previous warm boots failed in both stock and RAM; startup reproducibility and retained combo-chip state remain unresolved. This is not a stable Wi-Fi/BT/audio firmware release. Analog audibility, Bluetooth pairing/A2DP and same-boot coexistence were not re-tested in this pass.**

Latest evidence: [cold recovery and RAM endurance](docs/wifi-cold-recovery-20261202.md), [cold stock receipt](docs/wifi-cold-stock-20261202.json), [fresh RAM receipt](docs/wifi-ram-after-cold-20261202.json), [10-minute receipt](docs/wifi-ram-10min-20261202.json). Earlier failure reports below are historical, not the current datapath result.

Historical failure evidence: [native WPA2/DHCP and ordinary-TX diagnosis](docs/wifi-native-wpa-data-path-20261202.md), [machine-readable receipt](docs/wifi-native-wpa-data-path-20261202.json), and [buildable diagnostic userspace](diag/native-wifi/README.md). Earlier corrections: [approved RAM reboot](docs/approved-ram-reboot-20261202.md). Register dumps for unsupported syscalls 403/397 are not kernel Oops; historical AP-log absence does not prove MCU-only failure.
Use the [round-4 consultation with local corrections](plans/2026-12-01-round4.md) and current [LOG.md](LOG.md). Earlier [bring-up](BRINGUP-PLAN.md) and [audio/Wi-Fi procedures](AUDIO-WIFI-FIX-PLAN.md) are historical references: retain their strict end-to-end acceptance gates, but superseded MIB-path and causal claims are not established facts.

### Stock Android Bluetooth reaches HCI-ready (2026-12-01, 16:33 UTC)

Bringing the stock stack up on the same Android boot shows why the RAM image has
no Bluetooth: `slsi_sm_bt_service_start` runs from `hci_thread`, uploads the stack
supplied address, and the userspace chain completes
`start_up -> event_finish_startup -> firmware_config_callback -> postload ->
sco_config_callback` with **`state: STATE_ON`**, 0 bonds, all profiles loaded
(GATT, HFP, A2DP, AVRCP, MAP, HID). The driver warns that
`/system/etc/wifi/mx140/conf/bluetooth/bt.hcf` is absent and that
`/efs/bluetooth/bt_addr` cannot be opened (`-13`) — both non-fatal.

This is the control the RAM image lacked: the controller itself comes up fine
under the vendor stack. **Bluetooth audio therefore depends on getting an HCI
stack up in RAM Linux** — the running RAM kernel registers no HCI/L2CAP/SCO
protocols, so either a kernel with `CONFIG_BT` or a self-contained userspace
stack driving `/dev/scsc_h4_0` is required. Bonded-device and pairing state live
in `/data/misc/bluedroid/bt_config.conf` (present, no bonds).

### Wi-Fi failure reproduced on stock Android (2026-12-01, 16:28 UTC)

The RAM session died during a supplicant experiment and the device returned to
**genuine Android 1.0.4** on its own. That gave the control we needed: stock
Android logs the **same** `FAULT_IND |cpu PHY|id 0x801A|arg 3` burst and the same
`slsi_rx_connect_ind: Connect failed. FAPI code:32780` when `wpa_supplicant`
associates. Fault census in one Android boot: `0x801A/arg 3` x8, `0x801A/arg 2` x3,
`0xC031` x1, `0x0053` x1; the optional `localmib.hcf` is simply absent on this unit.

**Withdrawn conclusion:** the old claim that this excluded RAM Linux and proved a
unit/RF-level defect was not justified. The owner reports working stock Wi-Fi;
these failing log lines are not a successful stock control. Initialization,
request construction and AP-fixture differences are still open.
Details: [stock Android Wi-Fi fault](docs/wifi-phy-fault-on-stock-android.md).

### Analog output measured (2026-12-01, evening)

The 3.5 mm jack **does produce audible sound** from the RAM Linux image. Earlier
"silence" readings were a measurement error, not a dead output:

- The Brio mic was recording at master gain 1.00 of 1.50 (effectively muted).
  Raised to 1.50, a host tone registered 3.4x above the silence floor.
- Headphones were lying on the desk at room distance; at that range nothing rose
  above noise. With the cup against the camera housing the M6 tone reached 5x the
  floor (peaks 39,740-67,493 against a ~500-15,000 floor).
- Default mixer (`DMIX_OUT`, volume 80, no Android parity) is sufficient. Sound is
  quiet because `Master Playback Volume` maps 0.5 dB/step from -127.5 dB: the RAM
  boot runs at -87.5 dB where Android uses -60.5 dB.
- Writing both channels at once during playback stores only channel 0 (`134,80`);
  change one channel per write. `AudioMixer CH1 DOUT Select` / `CH1 Mixer En`
  remain untested levers.

Details and numbers: [analog output measurements](docs/analog-output-measurements.md).
Status change: analog output is now **verified audible**, though its loudness
parity with Android (multi-channel volume writes) is still open.

### Stock Bluetooth HAL load gate (2026-12-01, 15:11 UTC)

The actual stock Bluetooth HAL loaded and exported `HMI` in this RAM Linux,
without Android framework or a kernel rebuild. All 49 staged files hash-matched;
the syscall trace showed no radio/EFS opens, writable opens or network calls.
Probe exited cleanly; **HAL init/enable, pairing and A2DP remain untested**.
This establishes a candidate reuse path, not working Bluetooth audio.
See [method/source/tests](diag/BT-HAL-LOAD.md) and [receipt](diag/evidence/bt-vendor-hal-load.json).
Full relevant regression: **45 tests passed, zero skips**.

### Fresh hw9 restart and headphone baseline (2026-12-01, 14:45 UTC)

- Found actual stock Android 1.0.4, boot complete, with a different boot UUID
  from the previously wedged RAM session. One serial-scoped `adb reboot fastboot`
  enumerated fastboot; `stage` and `boot` of the hash-verified, unchanged hw9
  image reached fresh RAM Linux. **The verified ADB entry route starts in
  Android, not the RAM image's adbd.** No repeated bootloader requests or
  button-based fastboot entry were needed.
- Independently pinned the exported SSH key over ADB, accepted the guard,
  verified BusyBox PID 1 and the same new boot UUID at 299.16 seconds uptime.
  Stock system remained `ro,norecovery,nosuid,nodev,noexec`.
- Played a freshly transferred and hash-verified 14-second stereo pilot on
  `hw:0,0`: 48 kHz/S16_LE, 523.25/997/1499 Hz, approximately -18.06 dBFS peak.
  No manual mixer, GPIO, driver binding or regmap-bypass write was made.
  During startup PCM moved from OPEN to RUNNING and `hw_ptr` from 0 to 42000;
  aplay exited 0. Master was `80,80`, both mute controls off, amp-test off.
  No aplay survived.
- An idle `amixer info` mixer-load error (`ENXIO`) was **not a deadlock**:
  raw control enumeration and selected getters worked; the active stream's
  volume and mute getters returned actual values. Do not unbind the codec
  to repair this diagnostic error. Resolve controls by name: tinyalsa indices
  and ALSA numids differ.
- **Analog sound is still unconfirmed**, pending the listener's response.
  This is a recovered test baseline, not a sound fix or a new Wi-Fi/A2DP PASS.
  Sanitized evidence: [fresh boot and pilot](diag/evidence/clean-hw9-headphone-baseline.json).

### Current checkpoint: hw9 (2026-12-01)

**Not a completed firmware.** HCI reads passed on fresh hw8 and hw9 boots.
An explicit, bounded Bluetooth Inquiry on hw9 discovered the controlled host
adapter over the air. Pairing and audio profiles remain untested. Wi-Fi still
has no association/four-way/DHCP/gateway PASS; analog headphone output has no
valid positive-control measurement.

- **Working mode entry from confirmed stock Android:** `adb -s 0000048df47627d4 reboot fastboot` enumerated
  the M6 in fastboot and was followed by a verified hw9 RAM boot. This is not
  `reboot bootloader`: the vendor kernel assigns `fastboot` to `0xFC` and
  `bootloader` to `0xFE`. The latter and the recovery bootloader menu returned
  to Android; do not repeat them. Wait for the exported SSH public key, not
  merely ADB enumeration; pin it independently and accept the 120-second guard.
- **Controlled Bluetooth RF discovery:** one 5.12-second GIAC Inquiry,
  matched Command Status 0 and Inquiry Complete 0, one response matching the
  known host adapter. No new PHY faults; service stop and process cleanup
  verified. Host discoverability/timeout were read back and restored exactly.
  The default probe still performs only its two read queries; RF mode requires
  an explicit `inquiry` argument. See [procedure and boundaries](diag/BT-INQUIRY.md).
- **Stock reference is not a successful Wi-Fi control:** rooted Android 1.0.4
  also logged `PHY 0x801A arg 3` and `FAPI 32780`. This does not identify a
  hardware, calibration or AP cause; a successful cold stock control is missing.
  Device-side and host SHA-256 match for the existing partition backups; hw9
  kernel and DTB inputs are exact installed-component prefixes. The installed
  Magisk-enabled ramdisk differs from the signed-OTA input but still matches
  its verified backup; it was not modified by this work.

- Fixed a real WPA startup failure: the vendor binary calls `setresuid(1010)`
  before opening its config. A root-owned `0600` profile failed with `EACCES`.
  hw9 prepares protected UID-1010 state/control directories and includes
  `/etc/m6-wifi.sh start|status|stop`. A fresh hw9 boot then reached
  `M6_WPA_READY` and `PING -> PONG` with this helper.
- Controlled hostapd AP was isolated in a temporary network namespace, 2.4 GHz
  channel 1, WPA2/CCMP, PMF off, forwarding off. The fresh hw9 device saw it at
  -22 dBm. First connect attempt raised `FAULT_IND PHY 0x801A arg 3`; the
  experiment stopped immediately. No DHCP/gateway success is claimed.
- AP and monitor were removed, PHY returned to the host, prior Wi-Fi restored,
  Ethernet routing preserved. No independent known-good client positive control
  existed: the small capture is **not evidence that M6 never transmits**.
- Bluetooth probe: real matched Command Complete for opcodes `0x1001` and
  `0x1009`, status 0; returned address equals this unit's EFS on the second boot
  too. Service close and kernel stop completed. Nine real-PTY regressions cover
  default reads and explicit Inquiry, fragmentation, opcode matching and failures.
- Regression runs: 34 M6 tests (includes 20 boot tests), one WPA test, nine H4
  tests: **44 total**, zero skips. Passed in a fresh isolated environment in
  this published checkout after supplying the existing
  LVGL dependency and real private stock HCF fixture: no failures or skips.
- hw9 RAM adapter SHA-256:
  `cbc52f5b95b0bcf98750d0f0337848b4f1a75ba40a64824302523304c2ef2810`.
- Consulted ChatGPT with **High** visibly selected. The actual new plan is
  [round 3](plans/2026-12-01-round3.md), verified commit `967d324`.
- The approved recovery visit exposed no USB interface. The user selected its
  bootloader menu and confirmed the known return to Android. Source-traced
  `reboot fastboot` subsequently resolved entry without another recovery visit.
  Current verified state: accepted hw9 RAM Linux, BusyBox PID 1, strict pinned
  SSH, stock system mounted `ro,norecovery`, no test probe process left running.
  No installation, wipe or partition flash was performed.

### Reproducing the offline checks

Run from the repository root in a Python 3 test virtual environment with
the existing build/test dependencies from `requirements-m6-tests.txt` installed.
The recorded verification used a fresh uv environment, without a PYTHONPATH override.
Also supply a native C compiler, OpenSSL and `M6_CC` set to the real ARM32 musl
cross compiler used for the M6 build.
Initialize the existing LVGL dependency from `player/Makefile` if absent:

```sh
git clone --depth 1 --branch v9.5.0 https://github.com/lvgl/lvgl.git player/lvgl
git -C player/lvgl rev-parse HEAD
```

The pinned LVGL commit is `85aa60d18b3d5e5588d7b247abf90198f07c8a63`.
The stock-fixture test additionally needs your own extracted file at
`boot-inputs/usb-firmware/mx140/conf/wlan/wlan.hcf`, SHA-256
`91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342`.
LVGL and `boot-inputs/` remain ignored; vendor bytes and credentials are not
redistributed. Without the private HCF, that test reports a skip, not a pass.

```sh
python3 -m unittest discover -s player/tests -p 'test_*m6*.py' -v
python3 player/tests/test_wifi_ctrl.py
python3 diag/test_h4_probe.py
```

These are offline regression checks, not a full player build or an end-to-end
Wi-Fi/Bluetooth/audio acceptance test. Machine-readable results are in
`diag/evidence/inquiry-published-test-results.json` (latest) and
`diag/evidence/hw9-published-test-results.json` (earlier checkpoint).

### Previous checkpoint: hw8 (2026-12-01)

- The 120-second reboot guard explains the repeated returns to fastboot when a
  session was not accepted. After independently reading the RAM identity and
  temporary SSH public key over ADB, strict pinned SSH wrote the acceptance
  marker; the hw7 session remained reachable beyond 500 seconds.
- **Correction:** the actual MIB input is
  `/system/etc/wifi/mx140/conf/wlan/wlan.hcf` (`mgt.c:631-634`,
  `mx140_file.c:120-130`), not the flat path previously claimed below.
  That stock file already exists and matches the audited SHA-256. hw8 removes
  the unrelated flat-file bind mount. A causal missing-MIB fix is not established.
- hw8 bundles the local vendor WPA runtime and static control helpers, with an
  ARM-ELF-only input allowlist and no network profiles/PSKs. First fresh RAM boot
  verified identical packaged/staged supplicant hashes and its `v2.6` banner.
- Bluetooth first bring-up: stock kernel exposes
  `/sys/class/scsc_char/scsc_h4_0/dev`. hw8 creates `/dev/scsc_h4_0` from that
  device number and stages **this unit's** EFS `bluetooth/bt_addr` into RAM.
  This is transport preparation, not working pairing, RF or Bluetooth audio.
- Unit checks: 19 boot tests; 33 M6-pattern tests (includes boot tests); one WPA
  control test. No skips in these runs. Runtime acceptance is separate.
- RAM adapter SHA-256:
  `09a1250c5d11ed7695462f8dbf1280cf3a5bb6dd93a2aa1bf8867030fa19dc75`.

### Historical findings (update 2; path/cause superseded above)

**Wi-Fi — stock MIB loads; association still fails.**
- The actual variant/conf MIB is 2348 B, SHA-256
  `91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342`.
  The flat-file overlay previously added was not this driver's MIB input.
  These logs confirm a load, not the overlay's causal effect:
  `hip4_init: Loading MIB into shared memory, size (2340)`,
  `sap_mlme_version_supported: Reported version: 13.2`,
  `slsi_start: HW Version : 0xA102`.
- Association still fails, now with firmware-side codes:
  `wlan0: slsi_rx_connect_ind: Connect failed. FAPI code:32780` (0x800C) and
  `FAULT_IND |cpu PHY|id 0x801A|arg 0x00000003|` (sometimes arg 2);
  rarer `id 0x00F7 arg 0x00020045/0x0002008C`, `id 0x8016 arg 6`, `id 0x8022 arg 6`.
- The driver names the missing input itself:
  `mx140_request_file: vfs_stat() failed for /system/etc/wifi/mx140/conf/wlan/platform.txt`
  and `slsi_print_platform_id: Platform ID file NOT found`. `platform.txt`,
  `localmib.hcf` and `conf/wlan/mac.txt` are absent from the image *and* from
  the OTA zip; whether stock generates or needs them at runtime remains unverified.
- EFS MAC is picked up correctly (`slsi_get_hw_mac_address: MAC address loaded
  from /efs/wifi/.mac.info`), so identity is not the problem.

**Audio — regmap bypass suggests live access; physical transport and routing remain unresolved.**
- `/sys/kernel/debug/regmap/4-0048-codec_es9018_regmap/registers` is readable and
  with `cache_bypass=1` it reports values consistent with live reads (physical bus transactions not independently confirmed). Idle: `00:00 01:80
  02:18 03:10 04:00 05:68 06:4a 07:83 08:88 09:22 0a:02 0b:02 0c:5a 0d:40 0e:8a
  0f:50`. While a stream is RUNNING register `07` goes `0x83 -> 0x80` and returns
  to `0x83` after stop. Register `0e` was `0x09` in one boot and remained
  `0x8a` in another: no consistent cross-boot transition is established.
- A parallel raw read through `/dev/i2c-4` (address 0x48) returns `ENXIO` for
  every register even while regmap serves values. The reason is unresolved;
  this does not prove a dead chip. Prefer driver-owned regmap reads.
- `out_sel` writes during a running stream produce no new `OUT MUX` line in
  dmesg; before the first PCM open they change `line_out_flags`. Neither
  observation establishes physical mux state.
- `h2w` reports `state=1` (headset inserted), yet no headset event is ever
  logged. Whether this prevents analog routing remains unknown.


---

## 1. Platform facts

| Item | Value |
|---|---|
| SoC | Exynos 7270 (ARM64 kernel, 32-bit userspace) |
| Kernel | `3.18.14-user-g70eb6b8-dirty #102`, Samsung/FiiO vendor tree permissive |
| Boot path | fastboot → `stage`/`boot` of a RAM image (BusyBox PID 1, dropbear on USB) |
| Storage | `mmcblk0p21` factory/EFS, `p40..p42` system (ext4, mounted `ro,noload`) |
| Display | `samsung-decon`, `/dev/graphics/fb0`, ioctl `WIN_CONFIG`; backlight `pwm_backlight` |
| Audio codec | `es9018_codec` @ I2C `4-0048`; card `universal7270-largo`; driver log prefix `es9018-audio 148a0000.i2s:sound` |
| I2S | `148a0000.i2s` (primary), `samsung-i2s-sec` (secondary, `hw:0,1`) |
| Audio clocks | `p1_aud_pll`, `d1_dispaud_mi2s`, `gate_dispaud_mi2s_aud`, `gate_dispaud_mi2s_amp`, `pxmxdx_oscclk_aud` |
| Wi-Fi | Samsung SCSC (`mx140`), `wlan0`, kernel-generated MAC from EFS/`mmcblk0p21` |
| Wi-Fi userspace | vendor `wpa_supplicant v2.6-devel-7.0` (bionic, patched linker), ctrl socket `/var/run/wpa_supplicant` |

Driver source for the codec is **not available** — the vendor kernel tree in hand
has no `sound/soc/codecs/es9018*.c`. Behaviour below was reconstructed from the
kernel image string table (`sound/soc/codecs/es9018q2c_m6.c`, `audio_bridge`) and
from `dmesg` per run.

---

## 2. Audio: what happens on one `aplay`

`aplay -D hw:0,0 file.wav` (48 kHz/16-bit stereo) → `dmesg`, in order:

```
es9018_pcm_startup
es9018_codec 4-0048: es9018q2c-aif: can't unset tristate -22
es9018-audio 148a0000.i2s:sound: ap: (P) es9018q2c_pt_startup called
es9018-audio 148a0000.i2s:sound: ap: 2ch, 48000Hz, 96000bytes
es9018_set_dai_fmt ---- fmt 4001
regmap_read cached vol 80
regmap_read cached amp 0x60
LINK Ctrl:   -------------- POWER Enable !!!
LINK Ctrl:   MCLK Enable  48 FS  IO 62 61
LINK Ctrl:   ----HW Rest level High-------------
LINK Ctrl:   OUT MUX Enable  AM_OUT          <-- route meaning unverified
es9018_out_sel: line_out_flags == 0          <-- flag state
Enter::es9018_mute----969--mute=0
[es9018] Trigger CMD SNDRV_PCM_TRIGGER_START
config_setup: bfs=64
config_setup: rfs=256
samsung-i2s samsung-i2s-sec: RCLK_SRC=98303970Hz PSR=8, RCLK=256fs, BCLK=64fs
... (stream plays, no error at ALSA level) ...
es9018_trigger STOP
es9018_shutdown
es9018q2c_pt_shutdown: MCLK1 is used for FLL1
es9018q2c_pt_shutdown: Failed to start FLL: -22
es9018q2c_pt_shutdown: MCLK1 is used for FLL1_REFCLK
es9018q2c_pt_shutdown: Failed to start FLL_REFCLK: -22
es9018q2c-aif: can't set tristate -22
```

Readings that matter:

1. **Codec register state changes during playback.** The cached volume/amp
   messages alone do not establish physical I2C access; update 2 adds cache-bypass
   readbacks that suggest live access.
2. **The driver logs AM_OUT.** The actual hardware mux state and whether
   AM_OUT is the correct headphone route are not established; compare stock playback.
3. **`line_out_flags` is writable from userspace** through the codec's debug
   attribute: `/sys/class/es9018/debug/out_sel` (0/1). Writing `1` changes the
   *flag* (`line_out_flags == 1` appears in dmesg) but `OUT MUX Enable` still
   logged `AM_OUT` on the next stream — the mux write path ignores it, or the
   value must be set before the link init and re-read is cached.
4. **Headphone event handling is unresolved.** `h2w` reads `state=1`,
   `enable=0`; no headset event appears in dmesg. The relationship to
   `line_out_flags` and physical routing needs a stock comparison.
5. **The logged 48 kHz divider is correct.** `RCLK_SRC=98303970Hz PSR=8`
   yields 12,287,996.25 Hz, versus 12,288,000 Hz expected at 256fs
   (about -0.305 ppm). The separate `p1_aud_pll=90316796` reading needs a
   clock-parent comparison; neither value proves a physical DAC MCLK signal.
6. **`pxmxdx_oscclk_aud` never enables** (clk_enable_count 0 while streaming),
   yet FLL shutdown insists `MCLK1 is used for FLL1`, then fails `-EINVAL`.
7. **Tristate returns `-EINVAL`** on startup and shutdown. Published ASoC core
   returns this when a callback is absent; a callback may also reject arguments.
   The same distinction applies to FLL/PLL operations. Cause not yet confirmed.

### Amixer controls present on this board

```
Master Playback Volume   (0..255, -127.5 dB .. 0 dB, mute=1)
Playback Left/Right mute
Filter Shape, bypass IIR/FIR, DPLL Bandwidth, THD/H2/H3 compensation
DAC_AMP_POWER__ / DAC_AMP_POWER_TEST
AudioMixer Mixer En, SRC2/SRC3 En, CH1..CH4 Mixer En, CH1 DOUT Select
  (DMIX_OUT | AIF4IN | RMIX_OUT), MonoMix Mode, Chargepump Mode
Master=80,80 default. DAC_AMP_POWER_TEST, CH1 Mixer En, DOUT Select default 0/DMIX_OUT.
```
`Speaker Volume`, `Headphone Volume`, `Line Out` controls from the stock
`mixer_paths.xml` **do not exist** on this ASoC card.

### Previous changes without a verified audio fix (reversible A/B, each restored)

| Change | Result |
|---|---|
| `Master Playback Volume` 80→255 | no change in measured level |
| `DAC_AMP_POWER_TEST` On | no change |
| `AudioMixer CH1 Mixer En` On + `CH1 DOUT Select AIF4IN` | brief level rise, unordered (hum/click), no tone |
| `h2w enable` 0↔1 | no change |
| `hw:0,1` (samsung-i2s-sec, RCLK 98 303 970) | opens, plays, silent |
| `/sys/class/es9018/debug/out_sel` 0→1 | dmesg flag flips, mux still `AM_OUT` |
| `/sys/audio_bridge/debug` writes ("FPGA Bridge Enable", prefixed form) | `dmesg` accepts (`debug store get fw size NN`) but `fpga_en` stays `fpga not enabled`; attribute is read-only (`0444`) |
| `/sys/audio_bridge/boot` write | returns 0, read stays `-EIO` |

The FPGA audio bridge (`FPGA_OEM_V1`) reports disabled. Its role on the M6,
activation interface and whether it is required for DAC playback remain unverified.
Do not attempt arbitrary debug/boot writes.

### Microphone measurement harness

Reference recordings use a USB webcam mic (host, PulseAudio) and a three-tone
pilot (523.25 / 997 / 1499 Hz, 250 ms of silence between) with ordered-run
detection; source self-test passes on the generated WAV and fails on all device
recordings so far. Peak levels of 600–2900 LSB on the 523 Hz bin appeared but
never as an ordered sequence → treated as spuriae.

---

## 3. Wi-Fi: SCSC association rejected

Driver and firmware load, scan works, association fails:

```
wpa_state=SCANNING -> ASSOCIATING
CTRL-EVENT-ASSOC-REJECT status_code=1
CTRL-EVENT-NETWORK-TEMP-DISABLED ... CONN_FAILED
```

- AP: 2.4 GHz ch5, RSSI −26 dBm, WPA2.
- `NL80211_CMD_GET_REG` → `NL80211_GLOBAL_COUNTRY=00` (world regulatory domain; not by itself a fault).
- `wpa_supplicant SET country GE` → same reject; unsupported overrides:
  `GET_NETWORK 0 disable_ht` returns `FAIL`.
- Changing the interface MAC → same reject. Pinning BSSID → same reject.
- Daemon restart, `ip link down/up`, EFS MAC re-applied → same reject.
- Vendor strings contain `mm_confirm_probe_req`. Update 2 records actual FAPI
  and PHY faults, but their precise meaning and the first failing over-the-air
  stage remain unknown. Status 1 alone does not identify the origin.

MIB loading is verified, but the earlier claim that a flat-path HCF overlay
fixed a missing driver input is withdrawn. Remaining priorities: compare
successful stock association with RAM failure over the air and inspect
stock-specific PHY, firmware and WLAN initialization. See [LOG.md](LOG.md).

---

## 4. Repository layout

```
player/                       # compas-player sources, unmodified upstream layout
player/boards/fiio_m6/        # board: inittab, early boot, guard, dropbear, initramfs build
player/src/audio/output/      # ALSA output path
player/src/network/wifi/      # wpa_ctrl wrapper (abstract socket reply fix)
player/scripts/device/        # m6_chroot sandbox, launch helpers
player/tests/                 # test_fiio_m6.py, test_m6_boot_image.py, test_wifi_ctrl.py
BRINGUP-PLAN.md              # primary recovery plan
AUDIO-WIFI-FIX-PLAN.md        # supplemental diagnostic procedures
DECON-ANIMATION.md            # display pipeline notes
BUILDROOT-STAGE-FROZEN.md     # frozen cross toolchain stage
```

Boot assets (`kernel`, `ramdisk`, `dtb`, OTA fixture, built images) and the
vendor toolchain are **not** in this repo — they are FiiO/Samsung firmware.

---

## 5. Open technical questions (see recovery plan)

1. **Audio:** given `OUT MUX Enable AM_OUT` + `line_out_flags == 0` + MCLK at
   98 303 970 Hz and `pxmxdx_oscclk_aud` never enabled — what is the most likely
   ordering bug, and what is the minimal non-destructive way to prove it
   (userspace-visible attributes only; no kernel rebuild available)?
2. **Audio:** is `-EINVAL` from FLL start on *shutdown* only a symptom of the
   clock being stopped before the FLL, or does it also poison the next stream?
3. **Wi-Fi:** with `status_code=1` and firmware-side probe drop while scan works,
   which EFS/mx140 parameters are most often missing on a non-Android boot, and
   how would you verify them read-only?
