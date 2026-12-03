#!/bin/sh
# shortcut: FAT32 on the M6 SD slot's first partition; add formats only when needed.
set -eu
exec >>/run/compasos.log 2>&1
ROOT=/data/local/br
CARD=/run/m6-sd
STATE=$CARD/.compasos-m6
if [ -f /sys/class/block/mmcblk1/device/type ] &&
   [ "$(cat /sys/class/block/mmcblk1/device/type)" = SD ] &&
   [ "$(cat /sys/class/block/mmcblk1p1/dev)" = 179:33 ]; then
    [ ! -e /dev/m6-sd-partition ] && [ ! -L /dev/m6-sd-partition ]
    mknod -m 600 /dev/m6-sd-partition b 179 33
    mkdir -p "$CARD"
    if mount -t vfat -o rw,nosuid,nodev,noexec,utf8,fmask=0077,dmask=0077 /dev/m6-sd-partition "$CARD"; then
        if [ ! -e "$STATE" ]; then
            staging=$(mktemp -d "$CARD/.compasos-m6.init.XXXXXX")
            cp -R "$ROOT/usr/data/." "$staging/"
            printf '%s\n' M6_COMPAS_STATE_V1 >"$staging/.m6-state-owner"
            mv "$staging" "$STATE"
            sync
        fi
        [ -d "$STATE" ] && [ ! -L "$STATE" ]
        [ ! -L "$STATE/.m6-state-owner" ]
        [ "$(cat "$STATE/.m6-state-owner")" = M6_COMPAS_STATE_V1 ]
        [ -w "$STATE" ]
        mount --bind "$STATE" "$ROOT/usr/data"
        mountpoint -q "$ROOT/usr/data"
        [ "$(cat "$ROOT/usr/data/.m6-state-owner")" = M6_COMPAS_STATE_V1 ]
        mkdir -p "$ROOT/data/mnt/sd_0"
        mount --bind "$CARD" "$ROOT/data/mnt/sd_0"
        mountpoint -q "$ROOT/data/mnt/sd_0"
        echo 'M6_STATE_PERSISTENT sd=mmcblk1p1 settings=.compasos-m6'
        echo 'M6_MEDIA_READY sd=mmcblk1p1 path=/data/mnt/sd_0'
    else
        echo 'M6_STATE_RAM_ONLY: card could not be mounted; existing card files untouched'
    fi
else
    echo 'M6_STATE_RAM_ONLY: no supported SD partition'
fi
exec /usr/sbin/m6-compas-launch
