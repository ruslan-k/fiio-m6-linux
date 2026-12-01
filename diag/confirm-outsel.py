"""Confirm: es9018 debug out_sel = 1 routes to the phone jack; measure on the mic."""
import importlib.util
import json
import subprocess
import time
from pathlib import Path

A = Path(__file__).resolve().parent
E = A.parent
S = str(E/'ssh-wrap.sh')
OUTSEL = '/sys/class/es9018/debug/out_sel'
SOURCE = 'alsa_input.usb-046d_Brio_101_2438APCDDFQ8-02.mono-fallback'
sp = importlib.util.spec_from_file_location('pilot', A/'analyze-pilot.py')
pilot = importlib.util.module_from_spec(sp)
sp.loader.exec_module(pilot)


def R(cmd, timeout=40):
    p = subprocess.run([S, 'export PATH=/bin:/sbin:/usr/bin:/usr/sbin; ' + cmd],
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


before = R(f'cat {OUTSEL}')[1].strip()
print('out_sel before', before, flush=True)
wav = A/'outsel-gain.wav'
try:
    with (A/'outsel-gain-capture.log').open('w') as log:
        cap = subprocess.Popen(['ffmpeg','-nostdin','-hide_banner','-loglevel','warning','-f','pulse',
                                '-i',SOURCE,'-t','17','-ac','1','-ar','48000','-c:a','pcm_s16le',
                                '-y',str(wav)], stdout=log, stderr=log)
        try:
            time.sleep(1.0)
            print('set out_sel=1 ->', R(f'echo 1 > {OUTSEL}; cat {OUTSEL}')[1].strip(), flush=True)
            # separate streams: each one re-reads the mixer as it opens
            for gain in (100, 180, 255):
                R(f"amixer -D hw:0 cset name='Master Playback Volume' {gain},{gain}")
                print(gain, R(f'aplay -D hw:0,0 /run/alsa-probe/routed-pilot.wav; echo APP=$?')[1].strip()[-6:], flush=True)
                time.sleep(0.5)
            R("amixer -D hw:0 cset name='Master Playback Volume' 80,80")
            cap.wait(timeout=25)
        finally:
            if cap.poll() is None:
                cap.terminate(); cap.wait(timeout=5)
finally:
    R(f'echo {before} > {OUTSEL}')
    print('out_sel restored ->', R(f'cat {OUTSEL}')[1].strip(), flush=True)
result = pilot.analyze(wav, A/'room-baseline.wav')
(A/'outsel-gain.analysis.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps({k: v for k, v in result.items() if k != 'windows'}, indent=2), flush=True)
