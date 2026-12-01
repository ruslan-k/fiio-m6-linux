"""Bit-exact write/read-back probe for the ES9018Q2C via /dev/i2c-4 (short, reversible)."""
import json
import subprocess
from pathlib import Path

E = Path(__file__).resolve().parent
S = str(E/'ssh-wrap.sh')


def R(cmd, timeout=40):
    p = subprocess.run([S, 'export PATH=/bin:/sbin:/usr/bin:/usr/sbin; ' + cmd],
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


steps = [
    ('read', '/run/es9018-i2c-read /dev/i2c-4 0 16'),
    ('amp_on', "amixer -D hw:0 cset name='DAC_AMP_POWER_TEST' On"),
    ('read_after_amp', '/run/es9018-i2c-read /dev/i2c-4 0 16'),
    ('amp_off', "amixer -D hw:0 cset name='DAC_AMP_POWER_TEST' Off"),
    ('read_after_off', '/run/es9018-i2c-read /dev/i2c-4 0 16'),
    ('regmap', 'cat /sys/kernel/debug/regmap/4-0048-codec_es9018_regmap/registers 2>&1 | head -20'),
]
out = {}
for name, cmd in steps:
    rc, text = R(cmd)
    out[name] = {'rc': rc, 'text': text}
    print('==', name, 'rc', rc)
    print(text[:1200], flush=True)
(E/'es9018-write-readback.json').write_text(json.dumps(out, indent=2)+'\n')
