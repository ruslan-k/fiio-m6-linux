#!/bin/sh
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
export HOME=/root
exec 2>/dev/kmsg
echo 'M6_DROPBEAR_START' >&2
mkdir -p /run /etc/dropbear
# ADB's unprivileged shell can read the public key to pin SSH independently.
key=/etc/dropbear/dropbear_ed25519_host_key
test -s "$key" || dropbearkey -t ed25519 -f "$key" >/dev/null
dropbearkey -y -f "$key" | grep '^ssh-ed25519 ' > /run/m6-ssh-host-key.pub
chmod 644 /run/m6-ssh-host-key.pub
# Key-only, no passwords. 0.0.0.0 also serves the adb-forwarded loopback path,
# and keeps an out-of-band way in when the USB gadget is being reconfigured --
# the case where the USB link itself is what disappears. The radio is down at
# boot, so this is reachable only after the owner turns Wi-Fi on.
exec /usr/sbin/dropbear -F -E -r "$key" -s -j -k -p 0.0.0.0:2222 -P /run/dropbear.pid
