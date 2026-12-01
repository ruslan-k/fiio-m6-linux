"""Exercise the real H4 probe over a raw PTY, not a mocked parser."""
import errno
import json
import os
import pathlib
import pty
import select
import subprocess
import tempfile
import threading
import time
import tty
import unittest

SOURCE = pathlib.Path(__file__).with_name('h4-probe.c')


class H4ProbeTests(unittest.TestCase):
    def exercise(self, replies, timeout_ms=300):
        self.assertTrue(SOURCE.is_file(), 'bounded H4 query client missing')
        with tempfile.TemporaryDirectory() as work:
            binary = pathlib.Path(work) / 'probe'
            subprocess.run(['cc', '-std=c11', '-D_GNU_SOURCE', '-Wall', '-Wextra',
                            '-Werror', '-O2', str(SOURCE), '-o', str(binary)], check=True)
            master, slave = pty.openpty()
            tty.setraw(slave)
            seen = []
            errors = []
            def controller():
                try:
                    for expected, frames in replies:
                        buf = b''
                        end = time.monotonic() + 3
                        while len(buf) < len(expected):
                            if time.monotonic() > end:
                                raise AssertionError('controller did not receive query')
                            ready, _, _ = select.select([master], [], [], .1)
                            if ready:
                                buf += os.read(master, len(expected) - len(buf))
                        seen.append(buf)
                        if buf != expected:
                            raise AssertionError((buf, expected))
                        for frame in frames:
                            os.write(master, frame)
                            time.sleep(.01)
                except Exception as e:
                    errors.append(e)
            thread = threading.Thread(target=controller, daemon=True)
            thread.start()
            try:
                result = subprocess.run([str(binary), os.ttyname(slave), str(timeout_ms)],
                                        capture_output=True, text=True, timeout=5)
                thread.join(timeout=4)
                self.assertFalse(thread.is_alive(), 'fake controller still running')
                self.assertEqual(errors, [])
                return result, seen
            finally:
                os.close(master)
                os.close(slave)

    def test_two_read_only_queries_match_command_complete(self):
        version = bytes.fromhex('040e0c010110000634120675007856')
        address = bytes.fromhex('040e0a01091000060504030201')
        p, seen = self.exercise([(bytes.fromhex('01011000'), [version[:3], version[3:]]),
                                 (bytes.fromhex('01091000'), [address])])
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual([x['opcode'] for x in rows], [4097, 4105])
        self.assertTrue(all(x['status'] == 0 for x in rows))
        self.assertEqual(rows[0]['return_hex'], '0634120675007856')
        self.assertEqual(len(seen), 2)

    def test_unrelated_event_is_not_a_command_success(self):
        unrelated = bytes.fromhex('040e0401030c00')
        version = bytes.fromhex('040e0c010110000634120675007856')
        address = bytes.fromhex('040e0a01091000060504030201')
        p, _ = self.exercise([(bytes.fromhex('01011000'), [unrelated, version]),
                              (bytes.fromhex('01091000'), [address])])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(p.stdout.splitlines()), 2)

    def test_controller_error_fails_without_second_query(self):
        p, seen = self.exercise([(bytes.fromhex('01011000'),
                                 [bytes.fromhex('040e0401011001')])])
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)['status'], 1)
        self.assertEqual(len(seen), 1)

    def test_silence_times_out_instead_of_reporting_pass(self):
        p, _ = self.exercise([(bytes.fromhex('01011000'), [])], timeout_ms=150)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('timeout', p.stderr.lower())
        self.assertEqual(p.stdout, '')


if __name__ == '__main__':
    unittest.main(verbosity=2)
