"""One-term A/B: does h2w state drive the ES9018 out-mux away from AM_OUT?"""
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

A = Path(__file__).resolve().parent
E = A.parent
S = str(E/'ssh-wrap.sh')
SOURCE = 'alsa_input.usb-046d_Brio_101_2438APCDDFQ8-02.mono-fallback'
sp = importlib.util.spec_from_file_location('pilot', A/'analyze-pilot.py')
pilot = importlib.util.module_from_spec(sp)
sp.loader.exec_module(pilot)


def R(cmd, timeout=40):
    p = subprocess.run([S, 'export PATH=/bin:/sbin:/usr/bin:/usr/sbin; ' + cmd],
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def run(tag, h2w_before=None):
    steady = A/f'h2w-{tag}.wav'
    with (A/f'h2w-{tag}-capture.log').open('w') as log:
        cap = subprocess.Popen(['ffmpeg','-nostdin','-hide_banner','-loglevel','warning','-f','pulse',
                                '-i',SOURCE,'-t','14','-ac','1','-ar','48000','-c:a','pcm_s16le',
                                '-y',str(steady)], stdout=log, stderr=log)
        try:
            time.sleep(1.0)
            ap = subprocess.Popen([S, 'export PATH=/bin:/sbin:/usr/bin:/usr/sbin; '
                                   'aplay -D hw:0,0 /run/alsa-probe/quiet-bed.wav'],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            time.sleep(1.5)
            if h2w_before is not None:
                R(f'echo {h2w_before} > /sys/class/switch/h2w/enable; cat /sys/class/switch/h2w/state')
                time.sleep(1.0)
            R("amixer -D hw:0 cset name='Master Playback Volume' 255,255; aplay -D hw:0,0 /run/alsa-probe/routed-pilot.wav; echo APP=$?")
            ap.wait(timeout=30)
            cap.wait(timeout=20)
        finally:
            if cap.poll() is None:
                cap.terminate(); cap.wait(timeout=5)
    r = pilot.analyze(steady, A/'room-baseline.wav')
    (A/f'h2w-{tag}.analysis.json').write_text(json.dumps(r, indent=2)+'\n')
    return r


try:
    before = R('cat /sys/class/switch/h2w/state /sys/class/switch/h2w/enable')[1].split()
    print('h2w state/enable at start:', before, flush=True)
    for tag, value in (('A-h2w0', 0), ('B-h2w1', 1)):
        R("amixer -D hw:0 cset name='Master Playback Volume' 80,80")
        R("amixer -D hw:0 cset name='DAC_AMP_POWER_TEST' 'Off'; amixer -D hw:0 cset name='AudioMixer CH1 DOUT Select' 'DMIX_OUT'; amixer -D hw:0 cset name='AudioMixer CH1 Mixer En' 'Off'")
        r = run(tag, value)
        peak = [round(x) for x in r['peak_tone_amplitude_lsb']]
        print(tag, json.dumps({'detected': r['ordered_pilot_detected'], 'peak': peak,
                               'runs': r['segments']}), flush=True)
finally:
    R("amixer -D hw:0 cset name='Master Playback Volume' 80,80")
    R(f'echo {before[1] if isinstance(before, list) else 0} > /sys/class/switch/h2w/enable')
    print('restored', R('cat /sys/class/switch/h2w/state /sys/class/switch/h2w/enable')[1].split(), flush=True)
