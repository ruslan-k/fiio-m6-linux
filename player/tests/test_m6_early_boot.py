"""Exercise the actual shell boot-mode gate with private input files; no mounts."""
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1] / 'boards/fiio_m6/boot'


class EarlyBootGateTests(unittest.TestCase):
    def check_gate(self, cmdline, marker, expected):
        source = (BOOT / 'm6-early-boot.sh').read_text()
        start = source.index('case " $(cat /proc/cmdline) " in')
        end = source.index('\nesac', start) + len('\nesac')
        with tempfile.TemporaryDirectory(prefix='m6-mode-') as temp:
            root = Path(temp)
            (root / 'cmdline').write_text(cmdline)
            if marker is not None:
                (root / 'verified').write_text(marker)
            gate = source[start:end].replace('/proc/cmdline', shlex.quote(str(root / 'cmdline')))
            gate = gate.replace('/etc/m6-bootstrap-verified', shlex.quote(str(root / 'verified')))
            result = subprocess.run(['/bin/sh', '-eu', '-c', gate], capture_output=True, text=True, timeout=3)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_verified_carrier_does_not_need_ramdiag_tag(self):
        self.check_gate('console=ttySAC0\n', 'M6_BOOTSTRAP_VERIFIED_V1\n', 0)

    def test_untagged_root_without_marker_is_rejected(self):
        self.check_gate('console=ttySAC0\n', None, 1)

    def test_wrong_marker_is_rejected(self):
        self.check_gate('console=ttySAC0\n', 'M6_BOOTSTRAP_VERIFIED_V2\n', 1)

    def test_existing_ramdiag_boot_is_accepted(self):
        self.check_gate('console=ttySAC0 m6.boot=ramdiag\n', None, 0)


if __name__ == '__main__':
    unittest.main()
