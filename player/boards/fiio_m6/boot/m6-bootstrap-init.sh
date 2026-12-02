#!/bin/sh
# M6 bootstrap /init.
#
# The stock ramdisk partition holds at most 5 MiB, so CompasOS cannot live in it.
# This bootstrap is emitted in the stock Android ramdisk format, carries a
# byte-identical copy of the Android 1.0.4 init as /stock-init, and is a valid
# gzip'd cpio that BusyBox init can run directly.
#
# The compressed CompasOS rootfs lives on internal eMMC in an ext4 partition
# (cache, or any carrier holding compasos/rootfs.cpio.gz). It is digest-verified
# from the command line, streamed into tmpfs and entered with one switch_root.
# Every failure path returns control to stock init, i.e. ordinary Android.
set -o pipefail
export PATH=/bin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
bootargs=' '
[ -r /proc/cmdline ] && bootargs=" $(cat /proc/cmdline) "
start_android() {
    mkdir -p /newroot
    mount -t tmpfs -o size=320m,mode=0755 tmpfs /newroot 2>/dev/null || return 1
    (cd /newroot && gzip -dc /stock.cpio.gz | cpio -idm --quiet) || return 1
    umount /sys || exit 1
    umount /proc || exit 1
    umount /dev || exit 1
    exec switch_root -c /dev/console /newroot /init
}
run_stock_init() {
    echo 'M6_BOOTSTRAP_HANDOFF=android'
    start_android
    echo 'M6_BOOTSTRAP: Android handoff failed; continuing with /stock-init'
    umount /sys 2>/dev/null
    umount /proc 2>/dev/null
    umount /dev 2>/dev/null
    exec /stock-init
}
echo 'M6_BOOTSTRAP_START'
# Only the init machine can be started by Linux's cpio loader.
[ "$$" = "1" ] || {
    echo 'M6_BOOTSTRAP: not PID 1'
    exec /stock-init
}
case "$bootargs" in
    *' m6.comp[rootfs_sha256]='*) ;;
    *)
        echo 'M6_BOOTSTRAP: no pinned rootfs digest on the command line'
        run_stock_init
        ;;
esac
carrier=''
mkdir -p /mnt /newroot
for dev in /dev/loop* /dev/mmcblk0p43; do
    [ -b "$dev" ] || continue
    mount -t ext4 -o ro,noload,nosuid,nodev,noexec "$dev" /mnt 2>/dev/null || continue
    if [ -f /mnt/compasos/rootfs.cpio.gz ] && sha256sum -c /etc/rootfs.sha256 >/dev/null 2>&1; then
        carrier=$dev
        break
    fi
    umount /mnt || exit 1
done
if [ -z "$carrier" ]; then
    echo 'M6_BOOTSTRAP: no verified CompasOS rootfs carrier'
    run_stock_init
fi
echo "M6_BOOTSTRAP_CARRIER=$carrier"
mount -t tmpfs -o size=192m,mode=0755 tmpfs /newroot || exit 1
if ! (cd /newroot && gzip -dc /mnt/compasos/rootfs.cpio.gz | cpio -idm --quiet); then
    echo 'M6_BOOTSTRAP: rootfs unpack failed'
    umount /mnt
    run_stock_init
fi
umount /mnt || exit 1
test -x /newroot/sbin/init || {
    echo 'M6_BOOTSTRAP: rootfs has no /sbin/init'
    run_stock_init
}
# CompasOS expects /usr/data to be writable; without a state carrier it gets a
# tmpfs so nothing is silently written into RAM and lost.
mkdir -p /newroot/usr/data
grep -q '^tmpfs /usr/data ' /proc/mounts ||
    mount -t tmpfs -o size=32m,mode=0755 tmpfs /newroot/usr/data 2>/dev/null ||
    echo 'M6_BOOTSTRAP: /usr/data not mounted'
printf '%s\n' M6_BOOTSTRAP_VERIFIED_V1 > /newroot/etc/m6-bootstrap-verified
echo 'M6_BOOTSTRAP_HANDOFF=compas'
umount /sys || exit 1
umount /proc || exit 1
umount /dev || exit 1
exec switch_root -c /dev/console /newroot /sbin/init
