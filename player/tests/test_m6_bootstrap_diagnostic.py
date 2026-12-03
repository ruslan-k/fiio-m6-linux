"""Host PID/mount namespaces exercise real syscalls, never the device or its /init."""
import gzip
import os
from pathlib import Path
import select
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
import unittest

BOOT = Path(__file__).resolve().parents[1] / 'boards/fiio_m6/boot'
sys.path.insert(0, str(BOOT))
from build_initramfs import make_uimage, pack_newc, read_newc  # pyright: ignore[reportMissingImports]
from build_internal_ramdisk import build_bootstrap, LIMIT  # pyright: ignore[reportMissingImports]


class DiagnosticImageTests(unittest.TestCase):
    def test_diagnostic_payload_validation_and_archive(self):
        fallback = gzip.compress(pack_newc({'init': dict(mode=stat.S_IFREG | 0o755, data=b'fixture')}), mtime=0)
        template = struct.pack('>7I4B32s', 0x27051956, 0, 0, 0, 0, 0, 0, 5, 22, 3, 0, b'ramdisk') + b'\0' * 65536
        stock = make_uimage(fallback, template)
        baseline = {n: dict(mode=stat.S_IFREG | 0o755, data=b'fixture')
                    for n in ('bin/busybox', 'lib/libc.so', 'lib/ld-musl-armhf.so.1')}
        elf = bytearray(84)
        elf[:6] = b'\x7fELF\x01\x01'
        struct.pack_into('<H', elf, 18, 40)
        struct.pack_into('<I', elf, 28, 52)
        struct.pack_into('<HH', elf, 42, 32, 1)
        struct.pack_into('<I', elf, 52, 1)
        compressed, image = build_bootstrap(baseline, stock, 'a' * 64, diagnostic_init=bytes(elf))
        entries = read_newc(gzip.decompress(compressed))
        self.assertEqual(entries['init']['data'], bytes(elf))
        self.assertEqual(entries['stock.cpio.gz']['data'], fallback)
        self.assertEqual(entries['dev/kmsg']['major'], 1)
        self.assertEqual(entries['dev/kmsg']['minor'], 11)
        self.assertIn('bin/cp', entries)
        self.assertLess(len(image), LIMIT)
        dynamic = bytearray(elf)
        struct.pack_into('<I', dynamic, 52, 3)
        for invalid in (b'', bytes(dynamic), bytes(elf[:60])):
            with self.subTest(size=len(invalid)), self.assertRaises(ValueError):
                build_bootstrap(baseline, stock, 'a' * 64, diagnostic_init=invalid)


@unittest.skipUnless(shutil.which('bwrap') and shutil.which('cc'), 'needs Linux bubblewrap and host C compiler')
class DiagnosticNamespaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='m6-diag-', dir=os.environ.get('TMPDIR'))
        cls.root = Path(cls.temp.name)
        cls.binary = cls.root / 'diagnostic-init'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', str(BOOT / 'm6-bootstrap-diag.c'),
                        '-o', str(cls.binary)], check=True, capture_output=True)
        cls.fast_watchdog = cls.root / 'watchdog-init'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', '-DDIAG_REBOOT_SECONDS=1',
                        str(BOOT / 'm6-bootstrap-diag.c'), '-o', str(cls.fast_watchdog)],
                       check=True, capture_output=True)
        cls.android_handoff = cls.root / 'android-handoff-init'
        cls.carrier = cls.root / 'carrier-init'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', str(BOOT / 'm6-bootstrap-carrier.c'),
                        '-o', str(cls.carrier)], check=True, capture_output=True)
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', '-DDIAG_ANDROID_HANDOFF',
                        str(BOOT / 'm6-bootstrap-diag.c'), '-o', str(cls.android_handoff)],
                       check=True, capture_output=True)
        cls.android_fixture = cls.root / 'android-fixture-init'
        subprocess.run(['cc', '-x', 'c', '-', '-o', str(cls.android_fixture)],
                       input='#include <stdio.h>\n#include <unistd.h>\n'
                             'int main(void){'
                             'if(getpid()!=1||access("/original-root-marker",R_OK))return 2;'
                             'if(!access("/mnt/m6-stale-mount",F_OK)||'
                             '!access("/newroot/m6-stale-mount",F_OK))return 3;'
                             'puts("M6_FIXTURE_ANDROID_INIT_PID1");fflush(stdout);'
                             'for(;;)pause();}\n', text=True, check=True, capture_output=True)
        cls.base = {
            'init': dict(mode=stat.S_IFREG | 0o755, data=b'fixture-not-executed'),
            'init.rc': dict(mode=stat.S_IFREG | 0o644, data=b'fixture-not-executed'),
            'lib64': dict(mode=stat.S_IFDIR | 0o755, data=b'')}
        # Host probe is dynamic; supply only its existing loader/libc in the RAM fixture.
        deps = subprocess.check_output(['ldd', str(cls.binary)], text=True)
        cls.libraries = set()
        for word in deps.split():
            if word.startswith('/'):
                p = Path(word)
                cls.base[str(p).lstrip('/')] = dict(mode=stat.S_IFREG | 0o755, data=p.read_bytes())
                cls.libraries.add(str(p).lstrip('/'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_child_guard(self):
        p = subprocess.run([str(self.binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout.strip(), 'M6_BOOTSTRAP_NOT_PID1')

    def run_probe(self, expected, *, cmdline='console=ttySAC0\n', corrupt=False,
                  missing_rc=False, missing_loader=False, mount_failure=False, watchdog_test=False,
                  android_handoff=False, carrier_fallback=False):
        android_handoff = android_handoff or carrier_fallback
        entries = dict(self.base)
        if android_handoff:
            entries = {n: e for n, e in entries.items() if n not in self.libraries and n != 'lib64'}
            entries['init'] = dict(mode=stat.S_IFREG | 0o755, data=self.android_fixture.read_bytes())
        if missing_rc:
            del entries['init.rc']
        if missing_loader:
            entries = {n: e for n, e in entries.items() if n not in self.libraries}
        archive = self.root / 'stock.cpio.gz'
        archive.write_bytes(b'corrupt' if corrupt else gzip.compress(pack_newc(entries), mtime=0))
        argsfile = self.root / 'cmdline'
        argsfile.write_text(cmdline)
        command = ['bwrap', '--unshare-all', '--uid', '0', '--gid', '0', '--as-pid-1',
                   '--die-with-parent', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SYS_CHROOT',
                   '--ro-bind', '/usr', '/usr',
                   '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib64', '/lib64',
                   '--symlink', 'usr/lib', '/lib', '--proc', '/proc', '--dev', '/dev',
                   '--perms', '0755', '--file', '0', '/init',
                   '--ro-bind', str(archive), '/stock.cpio.gz',
                   '--ro-bind', str(argsfile), '/proc/cmdline']
        command += (['--ro-bind', str(argsfile), '/newroot'] if mount_failure else ['--dir', '/newroot'])
        if android_handoff:
            command += ['--ro-bind', str(argsfile), '/original-root-marker']
        else:
            command += ['--remount-ro', '/']
        if carrier_fallback:
            command += ['--dir', '/sys', '--ro-bind', str(self.android_handoff), '/android-init']
            command += ['--tmpfs', '/mnt', '--ro-bind', str(argsfile), '/mnt/m6-stale-mount',
                        '--tmpfs', '/newroot', '--ro-bind', str(argsfile), '/newroot/m6-stale-mount']
        command += ['--', '/init']
        binary = self.carrier if carrier_fallback else self.android_handoff if android_handoff else self.fast_watchdog if watchdog_test else self.binary
        with binary.open('rb') as initfile:
            p = subprocess.Popen(command, stdin=initfile, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, start_new_session=True)
        assert p.stdout is not None
        output = b''
        try:
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if select.select([p.stdout], [], [], 0.1)[0]:
                    chunk = os.read(p.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    output += chunk
                    if expected.encode() in output:
                        break
            self.assertIn(expected, output.decode(errors='replace'))
            time.sleep(0.05)
            self.assertIsNone(p.poll(), 'PID 1 exited instead of parking')
            return output.decode(errors='replace')
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
            p.communicate(timeout=5)

    def test_root_handoff(self):
        out = self.run_probe('M6_BOOTSTRAP_DIAG_ROOT_OK pid=1 root=tmpfs')
        markers = ['START', 'PID1_OK', 'DIGEST_ABSENT', 'STOCK_UNPACK_OK', 'SWITCH_ROOT_BEGIN',
                   'DIAG_ROOT_OK pid=1 root=tmpfs']
        positions = [out.index('M6_BOOTSTRAP_' + n) for n in markers]
        self.assertEqual(positions, sorted(positions))

    def test_digest_present_stops_before_unpack(self):
        out = self.run_probe('M6_BOOTSTRAP_STOP_DIGEST_PRESENT',
                             cmdline='m6.comp[rootfs_sha256]=' + 'a' * 64 + '\n')
        self.assertNotIn('STOCK_UNPACK_OK', out)

    def test_corrupt_archive_parks_pid1(self):
        self.run_probe('M6_BOOTSTRAP_STOP_UNPACK', corrupt=True)

    def test_missing_root_contents_parks_pid1(self):
        self.run_probe('M6_BOOTSTRAP_STOP_ROOT_CONTENTS', missing_rc=True)

    def test_mount_failure_parks_pid1(self):
        self.run_probe('M6_BOOTSTRAP_STOP_TMPFS', mount_failure=True)

    def test_exec_failure_parks_pid1_after_root_move(self):
        self.run_probe('M6_BOOTSTRAP_STOP_EXEC', missing_loader=True)

    def test_watchdog_survives_root_exec(self):
        # No CAP_SYS_BOOT is granted: the real reboot syscall must fail in this namespace.
        out = self.run_probe('M6_BOOTSTRAP_REBOOT_FAILED', watchdog_test=True)
        self.assertIn('M6_BOOTSTRAP_DIAG_ROOT_OK pid=1 root=tmpfs', out)
        self.assertIn('M6_BOOTSTRAP_REBOOT_FASTBOOT', out)

    def test_android_init_destination_is_pid1(self):
        out = self.run_probe('M6_FIXTURE_ANDROID_INIT_PID1', android_handoff=True)
        self.assertIn('M6_BOOTSTRAP_HANDOFF_ANDROID', out)
        self.assertNotIn('M6_BOOTSTRAP_DIAG_ROOT_OK', out)
        self.assertNotIn('M6_BOOTSTRAP_SWITCH_ROOT_BEGIN', out)

    def test_android_fallback_ignores_compasos_selection_token(self):
        out = self.run_probe('M6_FIXTURE_ANDROID_INIT_PID1', android_handoff=True,
                             cmdline='m6.comp[rootfs_sha256]=' + 'a' * 64 + '\n')
        self.assertIn('M6_BOOTSTRAP_HANDOFF_ANDROID', out)

    def test_carrier_error_executes_android_restore_as_pid1(self):
        out = self.run_probe('M6_FIXTURE_ANDROID_INIT_PID1', carrier_fallback=True)
        self.assertIn('M6_BOOTSTRAP_FALLBACK_ANDROID', out)
        self.assertIn('M6_BOOTSTRAP_HANDOFF_ANDROID', out)

    def test_android_corrupt_archive_stops_before_handoff(self):
        out = self.run_probe('M6_BOOTSTRAP_STOP_UNPACK', android_handoff=True, corrupt=True)
        self.assertNotIn('M6_BOOTSTRAP_HANDOFF_ANDROID', out)

    def test_android_missing_rc_stops_before_handoff(self):
        out = self.run_probe('M6_BOOTSTRAP_STOP_ROOT_CONTENTS', android_handoff=True, missing_rc=True)
        self.assertNotIn('M6_BOOTSTRAP_HANDOFF_ANDROID', out)


if __name__ == '__main__':
    unittest.main()
