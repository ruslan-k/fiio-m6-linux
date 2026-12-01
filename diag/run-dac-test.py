"""One-shot on-headphone test: record the mic for a fixed window, play soft, loud, then soft.

Run this and tell me only if the recording should start; tones are not audible to the
device UI, so nothing on the M6 screen changes during the test.
"""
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


HEADPHONE_PATH = "; ".join([
    "amixer -D hw:0 cset name='AudioMixer Mixer En' 'On'",
    "amixer -D hw:0 cset name='AudioMixer SRC2 En' 'Off'",
    "amixer -D hw:0 cset name='AudioMixer SRC3 En' 'Off'",
    "amixer -D hw:0 cset name='AudioMixer CH1 Mixer En' 'On'",
    "amixer -D hw:0 cset name='AudioMixer CH2 Mixer En' 'Off'",
    "amixer -D hw:0 cset name='AudioMixer CH4 Mixer En' 'Off'",
    "amixer -D hw:0 cset name='AudioMixer CH1 DOUT Select' 'AIF4IN'",
    "amixer -D hw:0 cset name='MonoMix Mode' 'Disable'",
])

try:
    script, seconds = sys.argv[1], float(sys.argv[2])
except IndexError:
    print('usage: run-dac-test.py <name> <seconds>', file=sys.stderr)
    raise SystemExit(2)

wav = A/f'dac-{script}.wav'
R("amixer -D hw:0 cset name='Master Playback Volume' 80,80")
with (A/f'dac-{script}-capture.log').open('w') as log:
    cap = subprocess.Popen(['ffmpeg','-nostdin','-hide_banner','-loglevel','warning','-f','pulse',
                            '-i',SOURCE,'-t',str(seconds),'-ac','1','-ar','48000','-c:a','pcm_s16le',
                            '-y',str(wav)], stdout=log, stderr=log)
    try:
        time.sleep(1.0)
        rc, out = R(HEADPHONE_PATH + "; amixer -D hw:0 cget name='DAC_AMP_POWER_TEST' | tail -1")
        (A/f'dac-{script}-path.log').write_text(out)
        # soft -> loud -> soft, all inside the stream so the mixer stays powered
        aplay = subprocess.Popen([S, 'export PATH=/bin:/sbin:/usr/bin:/usr/sbin; aplay -D hw:0,0 /run/alsa-probe/routed-pilot.wav'],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(1.0)
        R("amixer -D hw:0 cset name='Master Playback Volume' 140,140")
        time.sleep(4.0)
        R("amixer -D hw:0 cset name='Master Playback Volume' 220,220")
        time.sleep(6.0)
        R("amixer -D hw:0 cset name='Master Playback Volume' 90,90")
        aplay.wait(timeout=30)
        cap.wait(timeout=20)
    finally:
        if cap.poll() is None:
            cap.terminate(); cap.wait(timeout=5)
        R(HEADPHONE_PATH + "; amixer -D hw:0 cset name='DAC_AMP_POWER_TEST' 'Off'; "
          "amixer -D hw:0 cset name='AudioMixer CH1 DOUT Select' 'DMIX_OUT'; "
          "amixer -D hw:0 cset name='AudioMixer CH1 Mixer En' 'Off'; "
          "amixer -D hw:0 cset name='Master Playback Volume' 80,80")
result = pilot.analyze(wav, A/'room-baseline.wav')
(A/f'dac-{script}.analysis.json').write_text(json.dumps(result, indent=2)+'\n')
rows = result['windows']
loud = [r for r in rows if max(r['amplitudes_lsb']) > 800]
print(json.dumps({'detected': result['ordered_pilot_detected'],
                  'peak': [round(x) for x in result['peak_tone_amplitude_lsb']],
                  'windows_over_800_lsb': len(loud)}, indent=2), flush=True)
