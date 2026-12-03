#!/bin/sh
# 3.5mm loudness parity with Android (Master 80 = -87.5 dB, 134 = -60.5 dB);
# one channel per write, the codec returns ENXIO on a two-value write.
# Executed only in standalone early userspace, never the stock Android root.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
# Refuse accidental execution in a hosted chroot or the stock Android root.
test "$PPID" -eq 1
test -f /etc/m6-boot-id
# Start the return timer before any mount/USB operation can block.
/bin/sh /etc/m6-boot-guard.sh &
mount -t proc -o nosuid,nodev,noexec proc /proc
case " $(cat /proc/cmdline) " in
    *' m6.boot=ramdiag '*) ;;
    *) [ "$(cat /etc/m6-bootstrap-verified 2>/dev/null)" = M6_BOOTSTRAP_VERIFIED_V1 ] || {
           echo 'neither RAM diagnostic nor verified carrier boot; refusing hardware setup'; exit 1;
       };;
esac
mount -t sysfs -o nosuid,nodev,noexec sysfs /sys
# Wi-Fi driver logs its firmware/PHY path during late boot; keep those messages.
echo 8 > /proc/sys/kernel/printk
mount -t tmpfs -o mode=0755,nosuid tmpfs /dev
mkdir -p /dev/pts /run /tmp /root/.ssh /etc/dropbear
mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs /run
mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs /tmp
mknod /dev/console c 5 1
mknod /dev/null c 1 3
mknod /dev/zero c 1 5
mknod /dev/random c 1 8
mknod /dev/urandom c 1 9
mknod /dev/tty c 5 0
mknod /dev/kmsg c 1 11
# DEON framebuffer is a misc device (10:29); no /dev nodes exist until we make them.
mkdir -p /dev/graphics /dev/input /dev/snd
# Event minors follow registration order; read them from sysfs, not from a guess.
for e in /sys/class/input/event*; do
    [ -e "$e/dev" ] || continue
    set -- $(tr ':' ' ' < "$e/dev")
    mknod "/dev/input/${e##*/}" c "$1" "$2"
done
mknod /dev/snd/controlC0 c 116 0
mknod /dev/snd/pcmC0D0p c 116 16
mknod /dev/snd/pcmC0D0c c 116 24
mknod /dev/snd/pcmC0D1p c 116 17
mknod /dev/snd/timer c 116 33
# eMMC finishes tuning after init starts; wait for the actual system partition.
i=0
while [ ! -r /sys/class/block/mmcblk0p42/dev ] && [ "$i" -lt 20 ]; do
    sleep 1
    i=$((i + 1))
done
for part in /sys/class/block/mmcblk0p*; do
    [ -r "$part/dev" ] || continue
    dev=$(cat "$part/dev")
    mknod "/dev/${part##*/}" b "${dev%:*}" "${dev#*:}"
done
for node in /sys/class/graphics/fb0 /sys/class/misc/ion; do
    dev=$(cat "$node/dev")
    mknod "/dev/${node##*/}" c "${dev%:*}" "${dev#*:}"
done
ln -sf /dev/fb0 /dev/graphics/fb0
if [ -r /sys/class/scsc_char/scsc_h4_0/dev ]; then
    dev=$(cat /sys/class/scsc_char/scsc_h4_0/dev)
    mknod -m 600 /dev/scsc_h4_0 c "${dev%:*}" "${dev#*:}"
fi
# noload prevents journal replay even on a read-only ext4 mount.
mount -t ext4 -o ro,noload,nosuid,nodev,noexec /dev/mmcblk0p42 /system || echo 'M6_SYSTEM_MOUNT_SKIPPED'
# mgt.c + mx140_file_request_conf use the production variant/conf path.
# The read-only stock system already contains it; do not overlay unrelated paths.
[ ! -r /system/etc/wifi/mx140/conf/wlan/wlan.hcf ] || echo 'M6_WLAN_HCF_PRESENT'
mkdir -p /etc/alsa
[ ! -r /system/etc/mixer_paths.xml ] || cp /system/etc/mixer_paths.xml /etc/alsa/mixer_paths.xml
mkdir -p /run/m6-efs /efs/wifi /efs/bluetooth
if mount -t ext4 -o ro,noload,nosuid,nodev,noexec /dev/mmcblk0p21 /run/m6-efs; then
    cp /run/m6-efs/wifi/.mac.info /efs/wifi/.mac.info || echo 'M6_FACTORY_MAC_UNAVAILABLE'
    cp /run/m6-efs/bluetooth/bt_addr /efs/bluetooth/bt_addr || echo 'M6_FACTORY_BT_ADDR_UNAVAILABLE'
    chmod 600 /efs/bluetooth/bt_addr 2>/dev/null || true
    umount /run/m6-efs
fi
# Runtime is optional and never includes a network profile or PSK.
if [ -x /opt/m6-wpa/wpa_supplicant ]; then
    mkdir -p /run/m6-wpa/state /var/run/wpa_supplicant
    cp /opt/m6-wpa/* /run/m6-wpa/
    chmod 700 /run/m6-wpa/wpa_supplicant /run/m6-wpa/ld.so
    # The Android binary drops to AID_WIFI before opening its profile/pid/socket.
    chown 1010:1010 /run/m6-wpa/state /var/run/wpa_supplicant
    chmod 700 /run/m6-wpa/state /var/run/wpa_supplicant
fi
# Load the factory MAC before bringing the interface up.
ifconfig wlan0 up 2>/dev/null && echo 'M6_WLAN_IFACE_UP'
echo 'M6_HARDWARE: system mounted read-only; mixer paths copied to RAM'
chmod 666 /dev/null /dev/zero /dev/random /dev/urandom /dev/tty
mount -t devpts -o mode=0620 devpts /dev/pts
exec >/dev/console 2>&1
exec 3>/dev/kmsg
exec 2>&3
trap 'rc=$?; echo "M6_EARLY_EXIT rc=$rc" >&3' EXIT
set -x
echo 'M6_LINUX_RAM_BOOT: BusyBox init; no Android framework; storage unmounted'
cat /etc/m6-boot-id >/dev/kmsg
hostname m6-linux-ramdiag
ifconfig lo 127.0.0.1 up
# The live kernel exposes legacy adb.0, NOT FunctionFS ffs.adb.
mkdir -p /sys/kernel/config
mount -t configfs -o nosuid,nodev,noexec configfs /sys/kernel/config
g=/sys/kernel/config/usb_gadget/g1
mkdir -p "$g"
a=/sys/class/android_usb/android0
test -d "$a"
printf '%s' '0' >"$a/enable"
printf '%s' '0x04e8' >"$g/idVendor"
printf '%s' '0x6860' >"$g/idProduct"
mkdir -p "$g/strings/0x409" "$g/configs/c.1/strings/0x409"
printf '%s' '0x3f' >"$g/configs/c.1/MaxPower"
printf '%s' '0000048df47627d4' >"$g/strings/0x409/serialnumber"
printf '%s' 'FiiO' >"$g/strings/0x409/manufacturer"
printf '%s' 'M6 Linux RAM diagnostic' >"$g/strings/0x409/product"
printf '%s' 'adb' >"$g/configs/c.1/strings/0x409/configuration"
mkdir -p "$g/functions/adb.0"
ln -s "$g/functions/adb.0" "$g/configs/c.1/adb.0"

dev=$(cat /sys/class/misc/android_adb/dev)
case "$dev" in ''|*[!0-9:]*|:*|*:) echo 'invalid android_adb dev_t'; exit 1;; esac
mknod /dev/android_adb c "${dev%:*}" "${dev#*:}"
chmod 666 /dev/android_adb
# UDC identity is read from the same stock kernel/DTB, not guessed or probed.
test -d /sys/class/udc/13600000.dwc3
printf '%s' 'adb' >"$a/functions"
printf '%s' '13600000.dwc3' >"$g/UDC"
printf '%s' '1' >"$a/enable"
echo 'M6_LINUX_RAM_BOOT: USB adb configured; loopback SSH will start'

# Codec may probe after this script: retry until /dev/snd/controlC0 answers (max ~10 s).
i=0
while [ "$i" -lt 20 ]; do
    if amixer -c 0 cset numid=48 134 >/dev/null 2>&1; then break; fi
    sleep 0.5; i=$((i+1))
done
