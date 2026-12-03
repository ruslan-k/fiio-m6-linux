#!/bin/sh
# Explicit lifecycle. The profile lives in RAM; when a card is mounted it is
# copied to and from the card's state dir so a network survives reboots. The
# image itself never carries credentials.
set -eu
R=/run/m6-wpa
STATE=/usr/data/.wifi          # .compasos-m6 when a card is mounted, tmpfs otherwise
PERSIST=$STATE/wpa.conf
CONFIG=$R/state/wpa.conf       # tmpfs: the supplicant drops to AID_WIFI, vfat has no chown
PID=$R/state/wpa.pid
export LD_LIBRARY_PATH=$R
case ${1:-status} in
    start)
        [ ! -L "$R/state" ] && [ ! -L /var/run/wpa_supplicant ] || exit 2
        mkdir -p "$R/state" /var/run/wpa_supplicant
        chown 1010:1010 "$R/state" /var/run/wpa_supplicant
        chmod 700 "$R/state" /var/run/wpa_supplicant
        if [ ! -f "$CONFIG" ] && [ -f "$PERSIST" ] && [ ! -L "$PERSIST" ]; then
            cp "$PERSIST" "$CONFIG" || echo 'Remembered profile is unreadable' >&2
        fi
        [ -f "$CONFIG" ] && [ ! -L "$CONFIG" ] || {
            echo "Supply the private profile at $PERSIST (or $CONFIG)" >&2; exit 2;
        }
        chown 1010:1010 "$CONFIG"
        chmod 600 "$CONFIG"
        if "$R/wpa-command" PING 2>/dev/null | grep -qx PONG; then
            echo 'Existing supplicant is running; use status/stop, not duplicate start' >&2
            exit 3
        fi
        if [ -s "$PID" ]; then
            p=$(cat "$PID")
            case $p in ''|*[!0-9]*) exit 3 ;; esac
            [ ! -d "/proc/$p" ] || { echo 'Live prior PID; refusing duplicate' >&2; exit 3; }
            rm -f "$PID"
        fi
        "$R/wpa_supplicant" -B -Dnl80211 -iwlan0 -c"$CONFIG" -P"$PID"
        n=0
        while [ "$n" -lt 15 ]; do
            if /run/m6-wpa/wpa-command PING 2>/dev/null | grep -qx PONG; then
                # This build parses the profile but never issues CONNECT itself;
                # without these two a supplied profile stays DISCONNECTED.
                "$R/wpa-command" ENABLE_NETWORK all >/dev/null 2>&1 || true
                "$R/wpa-command" REASSOCIATE >/dev/null 2>&1 || true
                echo 'M6_WPA_READY'; exit 0
            fi
            n=$((n+1)); sleep 1
        done
        echo 'Supplicant did not become ready; inspect owned process/state' >&2
        exit 4
        ;;
    status)
        "$R/wpa-command" STATUS
        ;;
    stop)
        "$R/wpa-command" TERMINATE || true
        # save_config writes into the RAM copy, so remember it while the card lasts.
        if [ -s "$CONFIG" ] && [ ! -L "$CONFIG" ]; then
            mkdir -p "$STATE" 2>/dev/null && cp "$CONFIG" "$PERSIST" 2>/dev/null &&
                chmod 600 "$PERSIST" 2>/dev/null && echo 'M6_WPA_PROFILE_REMEMBERED' || true
        fi
        ;;
    *) echo 'Usage: m6-wifi.sh start|status|stop' >&2; exit 2 ;;
esac
