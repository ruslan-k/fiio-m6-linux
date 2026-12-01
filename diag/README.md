# Diagnostic tools (static ARM musl builds on the device)

| file | purpose |
|---|---|
| `es9018-i2c-read.c` | raw I2C register dump of the ES9018Q2C at `4-0048` (`/dev/i2c-4`, read-only) |
| `wpa-command.c` | one-shot wpa_ctrl request/response against the vendor supplicant |
| `wpa-monitor.c` | ATTACH + REASSOCIATE then print events for 30 s |
| `read-wifi-regdomain.c` | `nl80211` `GET_REG` via raw generic netlink |
| `m6-gpio.c` | sysfs GPIO helper (export/get/set/dir) |
| `analyze-pilot.py` | ordered three-tone detector for webcam recordings |

Build (host cross toolchain): `arm-buildroot-linux-musleabihf-gcc -static -O2 file.c -o file`
