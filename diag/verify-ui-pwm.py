"""Exercise the RAM-only M6 GUI, event routing and backlight sleep."""
from pathlib import Path
import hashlib
import subprocess
import time

E = Path(__file__).resolve().parent
S = str(E / 'ssh-wrap.sh')
BIN = E.parents[1] / 'compas-player/compas_player_target_fiio_m6'
DEST = '/data/local/br/opt/compas/compas_player_target_fiio_m6'


def remote(command, timeout=30):
    p = subprocess.run([S, 'export PATH=/bin:/sbin:/usr/bin:/usr/sbin; ' + command],
                       capture_output=True, text=True, timeout=timeout)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout + p.stderr


def stop():
    output = remote('''
for file in /run/compas-nav/launcher.pid /run/compas-pwm-test/launcher.pid; do
  p=$(cat "$file" 2>/dev/null)
  [ -n "$p" ] || continue
  if [ "$(readlink /proc/$p/exe)" = /run/compas-m6-launch ]; then kill -TERM "$p"; fi
  for i in $(seq 1 40); do [ -e /proc/$p/exe ] || break; sleep 0.25; done
done
for f in /proc/[0-9]*/exe; do
  x=$(readlink "$f")
  case "$x" in *compas_player_target_fiio_m6*|/run/compas-m6-launch) echo REMAINS:$f:$x;; esac
done
cat /sys/kernel/debug/dma_buf/bufinfo
''')
    assert 'REMAINS:' not in output and 'Total 0 objects, 0 bytes' in output, output
    return output


def camera(stage):
    p = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-f', 'v4l2',
                        '-video_size', '1280x720', '-i', '/dev/video1',
                        '-vf', 'select=gte(n\\,30)', '-frames:v', '1', '-y',
                        str(E / f'pwm-{stage}.jpg')], capture_output=True, text=True, timeout=20)
    assert p.returncode == 0, p.stderr


def power():
    return remote('cat /run/compas-input/power-down.bin > /dev/input/event0; sleep 0.12; '
                  'cat /run/compas-input/power-up.bin > /dev/input/event0; sleep 3; '
                  'printf "PWM="; cat /sys/class/backlight/pwm_backlight/brightness; echo; '
                  'tail -8 /run/compas-pwm-test/player.log')


(E / 'pwm-before-cleanup.log').write_text(stop())
p = subprocess.run([S, f'set -e; cat > {DEST}.new; chmod 755 {DEST}.new; '
                        f'mv {DEST}.new {DEST}; sha256sum {DEST}'],
                   input=BIN.read_bytes(), capture_output=True, timeout=40)
assert p.returncode == 0 and hashlib.sha256(BIN.read_bytes()).hexdigest() in p.stdout.decode(), p.stderr
(E / 'pwm-deploy-hash.log').write_bytes(p.stdout + p.stderr)
try:
    output = remote('''
mkdir -p /run/compas-pwm-test
/run/compas-m6-launch --self-test
/run/compas-m6-launch </dev/null >/run/compas-pwm-test/player.log 2>&1 &
echo $! >/run/compas-pwm-test/launcher.pid
sleep 3
LD_LIBRARY_PATH=/run/m6-wpa /run/m6-wpa/getevent -lt -c 5 /dev/input/event1 >/run/compas-pwm-test/events.log 2>&1 &
e=$!
sleep 0.5
cat /run/compas-input/touch-down.bin > /dev/input/event1
sleep 0.15
cat /run/compas-input/touch-up.bin > /dev/input/event1
sleep 2
if [ "$(readlink /proc/$e/exe)" = /run/m6-wpa/getevent ]; then kill -TERM "$e"; fi
wait "$e"
cat /run/compas-pwm-test/events.log
cat /run/compas-pwm-test/player.log
''')
    (E / 'pwm-navigation.log').write_text(output)
    assert 'ABS_MT_POSITION_X' in output and 'ABS_MT_POSITION_Y' in output, output
    camera('navigation')
    off = power()
    (E / 'pwm-off.log').write_text(off)
    assert 'PWM=0\n' in off, off
    camera('off')
    on = power()
    (E / 'pwm-on.log').write_text(on)
    assert 'PWM=0\n' not in on and 'failed' not in on, on
    camera('on')
    time.sleep(3)
    print('PWM_GUI_TEST_PASSED: kernel touch coordinates, power off=0, power wake restored', flush=True)
finally:
    (E / 'pwm-player.log').write_text(remote('cat /run/compas-pwm-test/player.log'))
    (E / 'pwm-cleanup.log').write_text(stop())
    final = remote('cat /run/compas-pwm-test/player.log')
    (E / 'pwm-player-final.log').write_text(final)
    assert 'M6_DISPLAY_CLOSED' in final and 'failed=0' in final, final
print('PWM_GUI_CLEANUP_PASSED: all fences retired, exact-process cleanup, DMA objects zero', flush=True)
