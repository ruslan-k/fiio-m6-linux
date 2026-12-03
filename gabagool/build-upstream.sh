#!/bin/sh
# Host-only checkout and simulator build. No device access, no firmware packaging.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PIN=$(cat "$here/upstream.lock")
[ "${#PIN}" -eq 40 ] || { echo 'Invalid upstream.lock' >&2; exit 1; }
case "$PIN" in *[!0-9a-f]*) echo 'Invalid upstream.lock' >&2; exit 1;; esac
URL=https://github.com/SmallGaps/gabagoolOS.git
usage() { printf '%s\n' "Usage: $0 WORKDIR [fetch|sim]" >&2; exit 2; }
[ "$#" -ge 1 ] && [ "$#" -le 2 ] || usage
mode=${2:-sim}
case "$mode" in fetch|sim) ;; *) usage ;; esac
mkdir -p "$1"
work=$(cd "$1" && pwd -P)
src=$work/source-$PIN
build=$work/simulator-$PIN
if [ ! -e "$src" ]; then
    git init "$src"
    git -C "$src" remote add origin "$URL"
    git -C "$src" fetch --depth=1 origin "$PIN"
    git -C "$src" checkout --detach FETCH_HEAD
fi
[ "$(git -C "$src" remote get-url origin)" = "$URL" ]
[ "$(git -C "$src" rev-parse HEAD)" = "$PIN" ]
[ -z "$(git -C "$src" status --porcelain --untracked-files=all)" ] || {
    echo 'Refusing modified upstream checkout; use a new WORKDIR' >&2; exit 1;
}
[ "$mode" = sim ] || exit 0
jobs=${JOBS:-4}
case "$jobs" in ''|*[!0-9]*|0) echo 'Invalid JOBS' >&2; exit 2;; esac
mkdir -p "$build"
cd "$build"
"$src/tools/configure" --target=hibyr1 --type=s
make -j"$jobs"
make install
test -x ./rockboxui
printf 'Simulator: %s/rockboxui\nRun from %s; test music goes in simdisk.\n' "$build" "$build"
