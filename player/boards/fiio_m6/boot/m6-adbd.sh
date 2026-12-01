#!/bin/sh
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
export HOME=/root
exec 2>/dev/kmsg
echo 'M6_ADBD_START' >&2
# Legacy static recovery adbd uses /dev/android_adb; no RNDIS/FFS switch here.
exec /sbin/adbd
