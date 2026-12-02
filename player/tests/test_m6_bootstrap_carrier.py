"""Exercise carrier init in private host PID/mount namespaces, not on the M6."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import threading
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
        cls.fast_binary = Path(cls.temp.name) / 'fast-guard'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', '-DBOOT_GUARD_SECONDS=1',
                        str(BOOT / 'm6-bootstrap-carrier.c'), '-o', str(cls.fast_binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_child_guard(self):
        p = subprocess.run([str(self.binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout.strip(), 'M6_BOOTSTRAP_NOT_PID1')

    def run_mount_probe(self, binary):
        cmd = ['bwrap', '--unshare-all', '--as-pid-1', '--uid', '0', '--gid', '0',
               '--cap-add', 'CAP_SYS_ADMIN',
               '--tmpfs', '/', '--dir', '/proc', '--dir', '/sys', '--dev', '/dev',
               '--ro-bind', str(binary), '/init']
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
        return out, err

    def test_watchdog_covers_early_mount_failure(self):
        out, err = self.run_mount_probe(self.fast_binary)
        self.assertIn('M6_BOOTSTRAP_GUARD_REBOOT_FASTBOOT', out, err)

    def test_existing_directories_are_not_mounted_filesystems(self):
        out, err = self.run_mount_probe(self.binary)
        self.assertIn('M6_BOOTSTRAP_START', out, err)
        self.assertIn('M6_BOOTSTRAP_GUARD_ARMED', out, err)
        # A real proc mount must either succeed or report a mount failure;
        # statfs on the pre-created directory does not establish that mount.
        self.assertNotIn('M6_BOOTSTRAP_STOP_CMDLINE', out, err)
        self.assertTrue(any(s in out for s in ('M6_BOOTSTRAP_STOP_PROC',
                                             'M6_BOOTSTRAP_STOP_SYS',
                                             'M6_BOOTSTRAP_STOP_DEV',
                                             'M6_BOOTSTRAP_STOP_NO_DIGEST')), out + err)

    def test_optional_digest_selector_is_exact_and_pin_stays_validated(self):
        source = BOOT / 'm6-bootstrap-carrier.c'
        self.assertTrue('static int digest_matches_cmdline(' in source.read_text(), 'missing exact-token digest validator')
        wrapper = Path(self.temp.name) / 'digest-check.c'
        binary = Path(self.temp.name) / 'digest-check'
        wrapper.write_text('#define main carrier_main\n#include "' + str(source) + '"\n'
                           '#undef main\nint main(int argc,char **argv){'
                           'return argc==3 && digest_matches_cmdline(argv[1],argv[2]) ? 0 : 1;}\n')
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', str(wrapper), '-o', str(binary)], check=True)
        digest = 'a' * 64
        token = 'm6.comp[rootfs_sha256]=' + digest
        for cmdline, valid in [(token, True), ('console=x ' + token + '\n', True),
                               ('console=x', True), ('', True), (token + 'b', False),
                               (token.replace(']=', '='), False), ('x' + token, False),
                               (token + ' ' + token, False),
                               (token.replace(digest, 'b' * 64), False)]:
            with self.subTest(cmdline=cmdline):
                result = subprocess.run([str(binary), cmdline, digest], timeout=5)
                self.assertEqual(result.returncode, 0 if valid else 1)
        result = subprocess.run([str(binary), 'console=x', 'g' * 64], timeout=5)
        self.assertEqual(result.returncode, 1)

    def test_handoff_executes_new_init_as_pid_one(self):
        source = BOOT / 'm6-bootstrap-carrier.c'
        self.assertTrue('static void enter_compasos(' in source.read_text(), 'missing real root handoff')
        wrapper = Path(self.temp.name) / 'handoff.c'
        binary = Path(self.temp.name) / 'handoff'
        fixture = Path(self.temp.name) / 'fixture'
        wrapper.write_text('#define main carrier_main\n#include "' + str(source) + '"\n'
                           '#undef main\nint main(void){enter_compasos();return 1;}\n')
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', str(wrapper), '-o', str(binary)], check=True)
        subprocess.run(['cc', '-x', 'c', '-', '-o', str(fixture)], check=True,
                       input='#include <stdio.h>\n#include <unistd.h>\n'
                             'int main(void){if(getpid()!=1||access("/etc/m6-bootstrap-verified",R_OK))return 2;'
                             'puts("COMPAS_FIXTURE_PID1");return 0;}\n', text=True)
        cmd = ['bwrap', '--unshare-all', '--as-pid-1', '--uid', '0', '--gid', '0',
               '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SYS_CHROOT',
               '--tmpfs', '/', '--dev', '/dev', '--dir', '/proc', '--dir', '/sys',
               '--tmpfs', '/newroot', '--dir', '/newroot/etc',
               '--ro-bind', str(binary), '/init', '--ro-bind', str(fixture), '/newroot/sbin/init']
        for lib in sorted(self.libraries):
            cmd += ['--ro-bind', lib, lib, '--ro-bind', lib, '/newroot' + lib]
        cmd += ['--', '/init']
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            out, err = p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, err = p.communicate(timeout=5)
        self.assertIn('COMPAS_FIXTURE_PID1', out, err + out)

    def test_waits_for_late_carrier_path(self):
        source = BOOT / 'm6-bootstrap-carrier.c'
        self.assertTrue('static int wait_for_carrier(' in source.read_text(), 'carrier readiness wait missing')
        wrapper = Path(self.temp.name) / 'wait.c'
        binary = Path(self.temp.name) / 'wait'
        path = Path(self.temp.name) / 'late-carrier'
        wrapper.write_text('#define main carrier_main\n#include "' + str(source) + '"\n'
                           '#undef main\nint main(int argc,char **argv){'
                           'return argc==2 && wait_for_carrier(argv[1])==0 ? 0 : 1;}\n')
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', str(wrapper), '-o', str(binary)], check=True)
        timer = threading.Timer(0.2, path.touch)
        timer.start()
        try:
            result = subprocess.run([str(binary), str(path)], timeout=3)
        finally:
            timer.join()
        self.assertEqual(result.returncode, 0)
        result = subprocess.run([str(binary), str(path) + '-missing'], timeout=15)
        self.assertEqual(result.returncode, 1)


if __name__ == '__main__':
    unittest.main()
