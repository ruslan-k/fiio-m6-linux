#!/bin/sh
# Usage: sh build.sh /absolute/work-dir /absolute/toolchain/bin/arm-linux-musleabihf-
# Host tools: curl, tar, make, pkg-config, flex, bison; no kernel build.
set -eu
[ "$#" -eq 2 ] || { printf '%s\n' "usage: $0 /absolute/work-dir /absolute/cross-prefix-" >&2; exit 2; }
R=$1
T=$2
case "$R" in /*) ;; *) printf '%s\n' 'work-dir must be absolute' >&2; exit 2;; esac
[ -x "${T}gcc" ] && [ -x "${T}ar" ] && [ -x "${T}ranlib" ]
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$R/src" "$R/prefix"
cd "$R/src"
if [ ! -f libnl-3.11.0.tar.gz ]; then
 curl --fail --location --retry 2 --connect-timeout 10 --max-time 100 -o libnl-3.11.0.tar.gz https://github.com/thom311/libnl/releases/download/libnl3_11_0/libnl-3.11.0.tar.gz
fi
if [ ! -f wpa_supplicant-2.11.tar.gz ]; then
 curl --fail --location --retry 2 --connect-timeout 10 --max-time 100 -o wpa_supplicant-2.11.tar.gz https://w1.fi/releases/wpa_supplicant-2.11.tar.gz
fi
printf '%s  %s\n' 2a56e1edefa3e68a7c00879496736fdbf62fc94ed3232c0baba127ecfa76874d libnl-3.11.0.tar.gz 912ea06f74e30a8e36fbb68064d6cdff218d8d591db0fc5d75dee6c81ac7fc0a wpa_supplicant-2.11.tar.gz | sha256sum -c -
[ -d libnl-3.11.0 ] || tar -xzf libnl-3.11.0.tar.gz
[ -d wpa_supplicant-2.11 ] || tar -xzf wpa_supplicant-2.11.tar.gz
cd libnl-3.11.0
if [ ! -f Makefile ]; then
 CC="${T}gcc" AR="${T}ar" RANLIB="${T}ranlib" CFLAGS=-Os ./configure --host=arm-linux-musleabihf --prefix="$R/prefix" --disable-shared --enable-static --disable-cli --disable-unit-tests
fi
make -j4
make install
# Resolve archives from the sources root: after `make install` the cwd is no
# longer $R/src, so relative paths land elsewhere silently.
cd "$R/src"
# iw 6.9: source-derived link/flags; the package Makefile names no link deps.
if [ ! -f iw-6.9.tar.xz ]; then
 curl --fail --location --retry 2 --connect-timeout 10 --max-time 100 -o iw-6.9.tar.xz https://www.kernel.org/pub/software/network/iw/iw-6.9.tar.xz
fi
printf '%s  %s\n' 3f2db22ad41c675242b98ae3942dbf3112548c60a42ff739210f2de4e98e4894 iw-6.9.tar.xz | sha256sum -c -
if [ ! -f iw-6.9/Makefile ]; then rm -rf iw-6.9; tar -xJf iw-6.9.tar.xz; fi
cd iw-6.9
PKG_CONFIG_LIBDIR="$R/prefix/lib/pkgconfig" make -j4 CC="${T}gcc" CFLAGS="-Os -I$R/prefix/include/libnl3" LDFLAGS="-static -L$R/prefix/lib"
cd "$R/src/wpa_supplicant-2.11/wpa_supplicant"
cp "$HERE/wpa-native.config" .config
export PKG_CONFIG_LIBDIR="$R/prefix/lib/pkgconfig"
export PKG_CONFIG_PATH=
# Environment assignments permit Makefile's required CFLAGS/LIBS additions.
CFLAGS="-Os -I$R/prefix/include/libnl3" LDFLAGS="-static -L$R/prefix/lib" LIBS="-lm -lpthread" make -j4 CC="${T}gcc" AR="${T}ar" wpa_supplicant wpa_cli
"${T}gcc" -static -O2 -Wall -Wextra -Werror "$HERE/scsc-host-awake.c" -o "$R/scsc-host-awake.arm"
file wpa_supplicant wpa_cli "$R/scsc-host-awake.arm"
sha256sum wpa_supplicant wpa_cli "$R/scsc-host-awake.arm" "$R/src/iw-6.9/iw"
"${T}readelf" -l wpa_supplicant
