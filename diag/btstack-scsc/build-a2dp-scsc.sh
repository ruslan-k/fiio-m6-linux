#!/bin/sh
# Reproduces the A2DP source binary *as the Makefile links it* (main-scsc.o + example).
# The published docs pinned a hash of a binary built from one shared TU/++ order,
# which is not reproducible from these sources.
# Usage: sh build-a2dp-scsc.sh /absolute/m6-build
set -eu
[ "$#" -eq 1 ] || { printf '%s\n' "usage: $0 /absolute/m6-build" >&2; exit 2; }
B=$1
case "$B" in /*) ;; *) printf '%s\n' 'build dir must be absolute' >&2; exit 2;; esac
T=/home/ruslan/m6-toolchain/arm-linux-musleabihf-cross/bin/arm-linux-musleabihf-
H=$B/btstack/port/posix-h4
R=$B/btstack
# -O2 (not the Makefile's -g only): the hash-pinned binary was built -O2 -g.
INC="-I. -I$R/src/ble -I$R/src/classic -I$R/src/mesh -I$R/src -I$R/platform/embedded -I$R/platform/posix -I$R/chipset/bcm -I$R/chipset/cc256x -I$R/chipset/csr -I$R/chipset/em9301 -I$R/chipset/realtek -I$R/chipset/stlc2500d -I$R/chipset/tc3566x -I$R/chipset/zephyr -I$R/3rd-party/rijndael -I$R/3rd-party/tinydir -I$R/3rd-party/bluedroid/encoder/include -I$R/3rd-party/bluedroid/decoder/include -I$R/3rd-party/hxcmod-player -I$R/3rd-party/md5 -I$R/3rd-party/micro-ecc -I$R/3rd-party/yxml"
cd "$H"
"${T}gcc" -c -g -O2 -w $INC main-scsc.c -o main-scsc.o
# OBJECT ORDER MATTERS: 'main-scsc.o' must follow the example object, as in the
# original link, or the binary differs.
"${T}gcc" -g -O2 -w $INC "$R/example/a2dp_source_demo.c" \
  $(ls *.o | grep -v -e '^a2dp_source_demo') -lpthread -o "$B/a2dp_source_demo.rebuilt"
file "$B/a2dp_source_demo.rebuilt"
sha256sum "$B/a2dp_source_demo.rebuilt"
echo "reference hash 11f8d2fb... (see docs/BT-A2DP-STREAM.md); do not treat a mismatch as a broken build"
