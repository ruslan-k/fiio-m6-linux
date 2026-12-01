#!/bin/sh
# One-shot hardware evidence dump to the kernel log, then exit (never respawns).
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
test -e /run/m6-hw-probed && exec /bin/sleep 100000
touch /run/m6-hw-probed
exec >/dev/kmsg 2>&1
echo 'M6_HW_PROBE_BEGIN'
echo "PANEL $(cat /sys/class/graphics/fb0/virtual_size) bpp=$(cat /sys/class/graphics/fb0/bits_per_pixel) stride=$(cat /sys/class/graphics/fb0/stride)"
echo "INPUT $(ls /sys/class/input)"
echo "INPUT_NAMES $(cat /sys/class/input/event*/device/name 2>/dev/null | tr '\n' '|')"
echo "WLAN_PLATFORM $(ls /sys/bus/platform/drivers/scsc_wlbt 2>&1 | tr '\n' ' ')"
echo "WLAN_OF $(cat /proc/device-tree/scsc_wifibt@10580000/status 2>&1)"
echo "PCM $(cat /proc/asound/card0/pcm0p/info 2>&1 | tr '\n' ' ')"
echo "SDCARD $(ls /sys/class/scsi_host 2>&1 | tr '\n' ' ')"
echo "BLOCKS $(ls /dev/block/mmcblk0p* 2>&1 | tr '\n' ' ')"
echo 'M6_HW_PROBE_END'