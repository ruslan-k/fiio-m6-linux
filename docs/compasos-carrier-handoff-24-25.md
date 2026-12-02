# Internal-carrier handoff 24–25: first successful CompasOS runtime

## Scope: RAM bootstrap, rootfs from internal cache, zero flash commands

The small bootstrap now successfully loads the pinned rootfs from internal eMMC
cache, releases that filesystem, moves into tmpfs and executes the actual
CompasOS `/sbin/init` as PID 1. This is **not an installed firmware release**.

Changes are limited to the carrier init and its tests:

- Exact digest token validation, including missing/wrong/trailing/duplicate tokens.
- Watchdog forked before mounts, returning to fastboot after 120 seconds even
  when PID 1 stops on an early failure. No fictitious acceptance marker.
- Actual root-move/chroot/exec using the previously exercised diagnostic sequence.
- Wait up to ten seconds for the carrier device to appear. Test 24 reached
  `DIGEST_ARG_OK` but mounted before eMMC enumeration completed (`errno=2`).
  Its watchdog returned to fastboot automatically; no manual power cycle needed.

## Test 25, device evidence

Rootfs re-read before test 24: 24,667,024 bytes, SHA-256
`037fe6c2aacd9f85cdde6c8567045cdb8de1b6d91b8fb208ed07dfa002005cca`.
Test 25's only subsequent functional change is the bounded device wait.

- `CARRIER_MOUNTED` at 13.607728 kernel seconds, ext4 read-only/noload.
- `UNPACK_OK` at 19.759453; `CARRIER_RELEASED` at 19.822340.
- `HANDOFF_COMPAS` at 19.918011.
- Independently pinned SSH connection: boot UUID
  `35bc9111-bea7-4ab7-ad88-dc4de1a66891`, marker `M6_BOOTSTRAP_VERIFIED_V1`.
- Player PID 1573 alive, 13,980 KiB RSS, 10 threads; Inh/Prm/Eff/Bnd caps all zero.
- Actual SD state bind mounted to `/data/local/br/usr/data`, `.compasos-m6`.
- Mixer Master `134,134`. This is a control-setting check, not an audibility test.
- Driver logged 480x800 RGB565-to-RGBA ION display initialization, first present,
  event1 touch registration and entry to the main loop. Physical screen/touch
  acceptance is still separate. Reading the ION mapping through `/proc/PID/mem`
  failed with no data, so **no screenshot was captured**.
- USB Storage initialization failed with exit 127. Do not label all features ready.
- Watchdog returned to fastboot at 133.390517 (120.002554 seconds after arming).
  Host `fastboot reboot` restored original Android 1.0.4, completed startup,
  UUID `91f1161e-b3ca-4e63-83ce-8ee526175d4a`.

64 tests pass, zero skipped. Tests execute a real host PID-1 root handoff into a
fixture init, early-watchdog attempt, late carrier arrival/deadline, and exact
cmdline parsing. Source cross-compiles as static ARM32 with warnings-as-errors;
actual-image relocation is instruction-emulated before each hardware run.

## Installation is NOT yet accepted

The present image always returns to fastboot after its test timer. Native boot
also lacks the RAM-only tag expected by the diagnostic early scripts. Automatic
Android fallback from a modified installed ramdisk, old-root reclamation and an
independent recovery route are not established. Thus this artifact must not be
flashed as-is. Existing native Android remains installed.

Wi-Fi/BT, audible playback, physical input, media-library paths, power management
and USB Storage need functional acceptance in this rootfs; prior diagnostic-radio
passes are not same-boot CompasOS acceptance.

[Machine-readable hardware and test receipt](compasos-carrier-handoff-24-25.json).
