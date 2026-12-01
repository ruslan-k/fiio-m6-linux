#!/bin/sh
# This guard changes only tmpfs state; a normal reboot returns to stock storage.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
sleep 120
if test ! -e /run/m6-boot-accepted; then
    echo 'M6_LINUX_RAM_BOOT: no acceptance marker; returning to stock' >/dev/console
    exec /sbin/reboot -f
fi
