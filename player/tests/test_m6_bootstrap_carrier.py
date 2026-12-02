"""Exercise carrier init in private host PID/mount namespaces, not on the M6."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1] / 'boards/fiio_m6/boot'


@unittest.skipUnless(shutil.which('bwrap') and shutil.which('cc'), 'needs bubblewrap and C compiler')
class CarrierNamespaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='m6-carrier-', dir=os.environ.get('TMPDIR'))
        cls.binary = Path(cls.temp.name) / 'carrier-init'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror',
                        str(BOOT / 'm6-bootstrap-carrier.c'), '-o', str(cls.binary)],
                       check=True)
        cls.libraries = {s for s in subprocess.check_output(['ldd', str(cls.binary)], text=True).split()
                         if s.startswith('/')}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_child_guard(self):
        p = subprocess.run([str(self.binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout.strip(), 'M6_BOOTSTRAP_NOT_PID1')

    def test_existing_directories_are_not_mounted_filesystems(self):
        cmd = ['bwrap', '--unshare-all', '--as-pid-1', '--cap-add', 'CAP_SYS_ADMIN',
               '--tmpfs', '/', '--dir', '/proc', '--dir', '/sys', '--dev', '/dev',
               '--ro-bind', str(self.binary), '/init']
        for library in sorted(self.libraries):
            cmd += ['--ro-bind', library, library]
        cmd += ['--', '/init']
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, start_new_session=True)
        try:
            out, err = p.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, err = p.communicate(timeout=5)
        self.assertIn('M6_BOOTSTRAP_START', out, err)
        # A real proc mount must either succeed or report a mount failure;
        # statfs on the pre-created directory does not establish that mount.
        self.assertNotIn('M6_BOOTSTRAP_STOP_CMDLINE', out, err)
        self.assertTrue(any(s in out for s in ('M6_BOOTSTRAP_STOP_PROC',
                                             'M6_BOOTSTRAP_STOP_SYS',
                                             'M6_BOOTSTRAP_STOP_DEV',
                                             'M6_BOOTSTRAP_STOP_NO_DIGEST')), out + err)


if __name__ == '__main__':
    unittest.main()
