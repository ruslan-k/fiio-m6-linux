#!/system/bin/sh
# Run under Android's shell: musl system() cannot find /bin/sh here.
export PATH=/system/bin:/system/xbin:/sbin
BASE=/data/local/tmp/m6-color-run
SELF=/data/local/tmp/m6-color-run.sh
BIN=${M6_TEST_BINARY:-/data/local/tmp/m6-color-test}
case "$BIN" in
    /data/local/tmp/m6-color-test|/data/local/tmp/m6-decon-buffer|/data/local/tmp/compas-m6-launch) ;;
    *) echo 'Unsupported display payload' >&2; exit 2 ;;
esac
case "${M6_TEST_MODE:-static}:$BIN" in
    static:*) limit=60 ;;
    animate:/data/local/tmp/m6-decon-buffer) limit=120 ;;
    compas:/data/local/tmp/compas-m6-launch) limit=120 ;;
    compas-bench:/data/local/tmp/compas-m6-launch) limit=420 ;;
    *) echo 'Unsupported test mode' >&2; exit 2 ;;
esac

recover() {
    /system/bin/start surfaceflinger
    i=0
    while ! /system/bin/service check SurfaceFlinger | grep -q ': found'; do
        [ "$i" -lt 10 ] || return 1
        /system/bin/sleep 1
        i=$((i+1))
    done
    /system/bin/start zygote
    i=0
    while [ "$i" -lt 35 ]; do
        if /system/bin/service check window | grep -q ': found'; then
            focus=$(/system/bin/dumpsys window | grep mCurrentFocus)
            case "$focus" in
                *Window\{*)
                    /system/bin/input keyevent KEYCODE_WAKEUP
                    /system/bin/input keyevent KEYCODE_HOME
                    echo "RECOVERY_WINDOW_OK $focus"
                    return 0
                    ;;
            esac
        fi
        /system/bin/sleep 1
        i=$((i+1))
    done
    echo RECOVERY_WINDOW_FAILED
    return 1
}

case "$1" in
watchdog)
    trap '' HUP
    run=$2
    delay=$3
    echo $$ > "$run/watchdog.pid"
    echo ready > "$run/watchdog.ready"
    while [ "$delay" -gt 0 ] && [ ! -f "$run/recovered" ]; do
        /system/bin/sleep 1
        delay=$((delay-1))
    done
    if [ ! -f "$run/recovered" ]; then
        if [ -f "$run/probe.pid" ]; then
            read p < "$run/probe.pid"
            case "$p" in ''|*[!0-9]*) ;; *)
                exe=$(/system/bin/readlink "/proc/$p/exe")
                if [ "$exe" = "$BIN" ]; then
                    kill -TERM "$p"
                    /system/bin/sleep 1
                    if [ "$(/system/bin/readlink "/proc/$p/exe")" = "$BIN" ]; then kill -KILL "$p" 2>/dev/null; fi
                fi
            esac
        fi
        echo WATCHDOG_RECOVERY
        recover && echo restored > "$run/recovered"
    fi
    echo WATCHDOG_DONE
    exit 0
    ;;
self-test)
    run="$BASE/self-test"
    /system/bin/mkdir -p "$run"
    /system/bin/rm -f "$run/recovered" "$run/watchdog.ready"
    /system/bin/setsid /system/bin/sh "$SELF" watchdog "$run" 1 </dev/null > "$run/watchdog.log" 2>&1 &
    i=0
    while [ ! -f "$run/recovered" ] && [ "$i" -lt 15 ]; do
        /system/bin/sleep 1
        i=$((i+1))
    done
    test -f "$run/recovered" || exit 1
    echo WATCHDOG_SELF_TEST_OK
    exit 0
    ;;
run)
    run="$BASE/$2"
    test "$(id -u)" = 0 || exit 1
    test "$(/system/bin/getprop init.svc.surfaceflinger)" = running || exit 1
    test "$(/system/bin/getprop init.svc.zygote)" = running || exit 1
    /system/bin/mkdir "$run" || exit 1
    echo $$ > "$run/supervisor.pid"
    /system/bin/input keyevent KEYCODE_WAKEUP
    /system/bin/setsid /system/bin/sh "$SELF" watchdog "$run" "$limit" </dev/null > "$run/watchdog.log" 2>&1 &
    /system/bin/sleep 1
    test -f "$run/watchdog.ready" || exit 1
    trap '/system/bin/sh "$SELF" watchdog "$run" 0 >> "$run/recovery.log" 2>&1' EXIT
    trap 'exit 130' INT TERM HUP
    echo "WATCHDOG_ARMED; display test starts in 5 seconds"
    /system/bin/sleep 5
    # Stop framework clients first: power-manager EGL can crash across an SF stop.
    /system/bin/stop zygote || exit 1
    /system/bin/sleep 1
    test "$(/system/bin/getprop init.svc.zygote)" = stopped || exit 1
    /system/bin/stop surfaceflinger || exit 1
    /system/bin/sleep 1
    test "$(/system/bin/getprop init.svc.surfaceflinger)" = stopped || exit 1
    /system/bin/cat /sys/kernel/debug/dma_buf/bufinfo > "$run/dmabuf-before.log" 2> "$run/dmabuf-before.err"
    if [ "${M6_TEST_MODE:-static}" = animate ]; then
        "$BIN" --animate > "$run/probe.log" 2>&1 &
    elif [ "${M6_TEST_MODE:-static}" = compas-bench ]; then
        COMPAS_M6_BENCH=1 "$BIN" > "$run/probe.log" 2>&1 &
    else
        "$BIN" > "$run/probe.log" 2>&1 &
    fi
    p=$!
    echo "$p" > "$run/probe.pid"
    wait "$p"
    rc=$?
    /system/bin/cat /sys/kernel/debug/dma_buf/bufinfo > "$run/dmabuf-after.log" 2> "$run/dmabuf-after.err"
    echo "PAYLOAD_EXIT=$rc"
    exit "$rc"
    ;;
*) echo 'use: self-test | run RUN_ID'; exit 2 ;;
esac
