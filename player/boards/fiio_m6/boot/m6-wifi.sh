#!/bin/sh
# Explicit, RAM-only lifecycle; never autostart or save a network credential.
set -eu
R=/run/m6-wpa
CONFIG=$R/state/wpa.conf
PID=$R/state/wpa.pid
export LD_LIBRARY_PATH=$R
case ${1:-status} in
    start)
        [ -f "$CONFIG" ] && [ ! -L "$CONFIG" ] || {
            echo "Supply the private RAM profile at $CONFIG" >&2; exit 2;
        }
        [ ! -L "$R/state" ] && [ ! -L /var/run/wpa_supplicant ] || exit 2
        mkdir -p "$R/state" /var/run/wpa_supplicant
        chown 1010:1010 "$R/state" /var/run/wpa_supplicant
        chmod 700 "$R/state" /var/run/wpa_supplicant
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
        "$R/wpa-command" TERMINATE
        ;;
    *) echo 'Usage: m6-wifi.sh start|status|stop' >&2; exit 2 ;;
esac
