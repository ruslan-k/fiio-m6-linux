# Native WPA2 diagnostic client for the M6 RAM image

This is **diagnostic userspace, not a firmware release**. The unmodified hw11 RAM
image can run these ARM32 static-PIE musl programs. No Android framework or kernel
rebuild is required. WPA2/CCMP and DHCP have been observed once, but on a later
fresh boot the same image was **rejected at association** and ordinary TX still
fails; see the [data-path receipt](../../docs/wifi-native-wpa-data-path-20261202.md).

## Build

Prerequisites: the working `arm-linux-musleabihf-` cross toolchain, make,
pkg-config, curl, tar, flex and bison. Keep the build outside the public tree:

```sh
sh diag/native-wifi/build.sh /absolute/private-build-dir /absolute/toolchain/bin/arm-linux-musleabihf-
```

The script checks pinned upstream release hashes, builds static libnl 3.11.0,
wpa_supplicant/wpa_cli 2.11, iw 6.9 from the kernel.org tarball and the narrow
SCSC ioctl helper. Internal crypto avoids an OpenSSL dependency. It does **not**
publish source archives, binary outputs, vendor firmware or credentials.
Buildroot's host-tools directory may need to be on PATH for flex/bison/pkg-config.

The script `cd`s out of libnl after `make install`; a relative `curl -o` there
silently writes the wrong file. Keep downloads anchored to `$R/src`, and give iw
both `PKG_CONFIG_LIBDIR` and an explicit `-I$R/prefix/include/libnl3` — its
Makefile finds libnl through pkg-config but not the headers.

## RAM-only use

Transfer each binary through the established pinned SSH stdin path, set mode
0700 and compare target byte count/SHA-256. Start with a mode-0600 empty profile
in `/run` containing only:

```ini
ctrl_interface=/run/m6-native-ctrl
```

Run a single owned process in the foreground, with stdout/stderr redirected to
a private `/run` log, and record its exact PID. Then require `wpa_cli
-p/run/m6-native-ctrl -iwlan0 ping` to return `PONG`.

Do not pass `update_config=0`: this build disables config writes at compile time
and rejects that parser field. Do not use `-f`: file-debug support is not enabled.
Version/help output is not daemon readiness. Do not use `-K` or print credentials.

Inject the real credential-bearing profile only through pinned SSH stdin into a
0600 tmpfs file. Replace the profile and call `reconfigure`; never put a PSK/PMK
in argv or publish the file or its hash. A normal client handles association
retries and EAPOL; a temporary failure is not proof of an MCU-only defect.

`iw` is the only way to toggle `power_save` and to run `station get`; WEXT is
dead on this driver. Power save off, PMF off and a legacy hostapd profile were
each tested and did **not** fix association — do not put them in a boot script.

DHCP is a separate stage. The installed BusyBox `udhcpc` and default hook can be
used, with `TMPDIR=/run` and an exact owned PID. Renew leases for tests longer
than a short pilot. A DHCP lease is not a gateway/PASS result.

## What `ASSOC-REJECT status_code=1` means here

The M6's own `wpa_cli` reports `CTRL-EVENT-ASSOC-REJECT` with `status_code=1` for
both the home router and an isolated hostapd. Code 1 is "unspecified failure", so
it does **not** prove a wrong passphrase (that arrives later as EAPOL failure).
It also reproduces with PMF off, 802.11n off and power save off.

Two things follow. The control runs the client's retry loop, so one rejected
CONNECT is not a dead end. And an AP-side log with no line for the client MAC
cannot clear the client — the firmware may stop before transmitting, as it does
for ordinary IP TX.

## SCSC private ioctl helper

`scsc-host-awake` defaults to read-only `GETCOUNTRYREV`; `--self-test` validates
the inner request layout without touching a socket. Only `--awake` writes
`SETSUSPENDMODE 0`. It cannot issue arbitrary RF/calibration commands.

This kernel's `netif.c` dispatches **SIOCDEVPRIVATE + 2**, not the generic Android
backend's `+1`. Its inner command uses the native ARM64 layout (64-bit pointer,
two 32-bit lengths) even for a compat ARM32 caller. GETCOUNTRYREV was validated
against the running kernel before any write. The awake command returned success
but did **not** restore ping, and is not added to any boot path.

## Acceptance

Require WPA2 completion, DHCP/default route, actual gateway replies, reconnect
and repetition on two fresh RAM boots. Confirm analog sound and Bluetooth/A2DP
on those boots separately. This directory alone does not satisfy those gates.
