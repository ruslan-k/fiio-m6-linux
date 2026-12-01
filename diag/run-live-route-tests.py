"""Record reversible, one-control-group ALSA routing experiments."""
from pathlib import Path
import importlib.util
import json
import subprocess
import time
import wave
import hashlib

A = Path(__file__).resolve().parent
S = str(A.parent / 'ssh-wrap.sh')
SOURCE = 'alsa_input.usb-046d_Brio_101_2438APCDDFQ8-02.mono-fallback'
spec = importlib.util.spec_from_file_location('pilot', A / 'analyze-pilot.py')
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
with wave.open(str(A/'pilot-48k.wav'), 'rb') as w:
    params = w.getparams()
    raw = w.readframes(w.getnframes())
with wave.open(str(A/'routed-pilot.wav'), 'wb') as w:
    w.setparams(params)
    w.writeframes(bytes(48000*4*4) + raw + bytes(48000*4*4))
b = (A/'routed-pilot.wav').read_bytes()
p = subprocess.run([S, 'cat > /run/alsa-probe/routed-pilot.wav; sha256sum /run/alsa-probe/routed-pilot.wav'],
                   input=b, capture_output=True, timeout=30)
assert p.returncode == 0 and hashlib.sha256(b).hexdigest() in p.stdout.decode()

stages = [('gain175-live',175,0,0,0), ('amp-live',175,1,0,0),
          ('dout-live',175,1,1,0), ('ch1-live',175,1,1,1), ('gain195-live',195,1,1,1)]
for stage,gain,amp,dout,mix in stages:
    command = f'''export PATH=/bin:/sbin:/usr/bin:/usr/sbin
set -e
restore() {{
 amixer -D hw:0 cset name='Master Playback Volume' 80,80 || true
 amixer -D hw:0 cset name='DAC_AMP_POWER_TEST' 0 || true
 amixer -D hw:0 cset name='AudioMixer CH1 DOUT Select' 0 || true
 amixer -D hw:0 cset name='AudioMixer CH1 Mixer En' 0 || true
}}
aplay -D hw:0,0 /run/alsa-probe/routed-pilot.wav >/run/alsa-probe/route-play.log 2>&1 &
p=$!
trap 'restore; wait "$p" || true' EXIT
sleep 0.8
cat /proc/asound/card0/pcm0p/sub0/status
amixer -D hw:0 cset name='Master Playback Volume' {gain},{gain}
amixer -D hw:0 cset name='DAC_AMP_POWER_TEST' {amp}
amixer -D hw:0 cset name='AudioMixer CH1 DOUT Select' {dout}
amixer -D hw:0 cset name='AudioMixer CH1 Mixer En' {mix}
amixer -D hw:0 cget name='Master Playback Volume'
amixer -D hw:0 cget name='DAC_AMP_POWER_TEST'
sleep 8
printf '\\n--RESTORE WHILE CODEC CLOCK IS ACTIVE--\\n'
restore
trap - EXIT
wait "$p"
cat /run/alsa-probe/route-play.log
cat /proc/asound/card0/pcm0p/sub0/status
amixer -D hw:0 cget name='Master Playback Volume'
amixer -D hw:0 cget name='DAC_AMP_POWER_TEST'
'''
    with (A/f'{stage}-capture.log').open('w') as log:
        cap = subprocess.Popen(['ffmpeg','-nostdin','-hide_banner','-loglevel','warning',
                                '-f','pulse','-i',SOURCE,'-t','19','-ac','1','-ar','48000',
                                '-c:a','pcm_s16le','-y',str(A/f'{stage}.wav')],stdout=log,stderr=log)
        try:
            time.sleep(1.5)
            p = subprocess.run([S,command],capture_output=True,text=True,timeout=28)
            (A/f'{stage}-device.log').write_text(p.stdout+p.stderr)
            assert p.returncode == 0, p.stdout+p.stderr
            assert cap.wait(timeout=15) == 0
        finally:
            if cap.poll() is None:
                cap.terminate()
                cap.wait(timeout=5)
    r = pilot.analyze(A/f'{stage}.wav', A/'room-baseline.wav')
    (A/f'{stage}.analysis.json').write_text(json.dumps(r,indent=2)+'\n')
    brief = {k:v for k,v in r.items() if k!='windows'}
    with (A/'live-route-experiments.jsonl').open('a') as f:
        f.write(json.dumps({'stage':stage,'gain':gain,'amp':amp,'dout':dout,'mix':mix,'result':brief})+'\n')
    print(json.dumps(brief),flush=True)
    if r['ordered_pilot_detected']:
        print('ACOUSTIC_OUTPUT_FOUND '+stage,flush=True)
        break
p = subprocess.run([S,"export PATH=/bin:/sbin:/usr/bin:/usr/sbin; amixer -D hw:0 cget name='Master Playback Volume'; amixer -D hw:0 cget name='DAC_AMP_POWER_TEST'; amixer -D hw:0 cget name='AudioMixer CH1 DOUT Select'; amixer -D hw:0 cget name='AudioMixer CH1 Mixer En'; cat /proc/asound/card0/pcm0p/sub0/status"],capture_output=True,text=True,timeout=20)
(A/'live-route-final-state.log').write_text(p.stdout+p.stderr)
assert p.returncode == 0 and 'values=80,80' in p.stdout and p.stdout.count(': values=0') == 3 and 'closed' in p.stdout,p.stdout+p.stderr
print('LIVE_ROUTE_BASELINE_RESTORED',flush=True)
