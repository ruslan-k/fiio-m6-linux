"""Locate the three ordered pilot tones in actual webcam recordings."""
import array
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys

FREQUENCIES = (523.25, 997.0, 1499.0)
RATE = 8000
SIZE = 800
WEIGHTS = [0.5 - 0.5 * math.cos(2 * math.pi * i / (SIZE - 1)) for i in range(SIZE)]
GAIN = sum(WEIGHTS)


def amplitude(samples, frequency):
    coeff = 2 * math.cos(2 * math.pi * frequency / RATE)
    s1 = s2 = 0.0
    for x in samples:
        s = x + coeff * s1 - s2
        s2, s1 = s1, s
    return 2 * math.sqrt(max(0, s1*s1 + s2*s2 - coeff*s1*s2)) / GAIN


def windows(path):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(RATE),
                        '-f', 's16le', '-'], capture_output=True, timeout=20)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace'))
    values = array.array('h', p.stdout)
    if sys.byteorder != 'little':
        values.byteswap()
    rows = []
    for start in range(0, len(values) - SIZE + 1, SIZE):
        raw = values[start:start+SIZE]
        mean = sum(raw) / SIZE
        x = [(v-mean)*w for v,w in zip(raw, WEIGHTS)]
        levels = [amplitude(x, f) for f in FREQUENCIES]
        neighbors = [max(amplitude(x, f-70), amplitude(x, f+70)) for f in FREQUENCIES]
        rows.append({'time_s': start/RATE, 'amplitudes_lsb': levels,
                     'spectral_snr_db': [20*math.log10(max(a,1e-12)/max(n,1e-12)) for a,n in zip(levels,neighbors)]})
    return rows


def analyze(path, baseline):
    noise = windows(baseline)
    floors = [max(0.1,statistics.median(r['amplitudes_lsb'][i] for r in noise)) for i in range(3)]
    rows = windows(path)
    hits = [[] for _ in FREQUENCIES]
    for r in rows:
        winner = max(range(3), key=lambda i:r['amplitudes_lsb'][i])
        for i in range(3):
            if (i == winner and r['spectral_snr_db'][i] >= 9 and
                    r['amplitudes_lsb'][i] >= floors[i]*4):
                hits[i].append(r['time_s'])
    segments = []
    for i, times in enumerate(hits):
        runs = []
        for t in times:
            if not runs or t-runs[-1][-1] > 0.15:
                runs.append([t])
            else:
                runs[-1].append(t)
        long = [r for r in runs if len(r) >= 5]
        segments.append({'frequency_hz': FREQUENCIES[i], 'runs_s': [[r[0],r[-1]+0.1] for r in long]})
    ordered = any(a[1] <= b[0] and b[1] <= c[0]
                  for a in segments[0]['runs_s'] for b in segments[1]['runs_s'] for c in segments[2]['runs_s'])
    return {'recording': str(path), 'baseline': str(baseline), 'baseline_tone_floor_lsb': floors,
            'ordered_pilot_detected': ordered, 'segments': segments,
            'peak_tone_amplitude_lsb': [max((r['amplitudes_lsb'][i] for r in rows),default=0) for i in range(3)],
            'windows': rows}


if __name__ == '__main__':
    path, baseline = map(Path, sys.argv[1:3])
    result = analyze(path, baseline)
    output = path.with_suffix('.analysis.json')
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='windows'},indent=2))
