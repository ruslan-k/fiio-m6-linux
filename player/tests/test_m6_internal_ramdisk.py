import gzip
from pathlib import Path
import stat
import struct
import subprocess
import sys
import unittest

BOOT = Path(__file__).resolve().parents[1] / 'boards/fiio_m6/boot'
sys.path.insert(0, str(BOOT))
from build_initramfs import make_uimage, pack_newc, read_newc  # pyright: ignore[reportMissingImports]
from build_internal_ramdisk import build_bootstrap, LIMIT  # pyright: ignore[reportMissingImports]

DIGEST = 'a' * 64


class InternalRamdiskTests(unittest.TestCase):
    def test_shell_rejects_children_before_any_mount(self):
        script = BOOT / 'm6-bootstrap-init.sh'
        source = script.read_text()
        self.assertLess(source.index('[ "$$" = "1" ]'), source.index('mount -t proc'))
        result = subprocess.run(['/bin/sh', str(script)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 1)
        self.assertIn('not PID 1', result.stdout)
        self.assertNotIn('mount:', result.stderr)

    def test_bootstrap_fits_and_retains_exact_android_fallback(self):
        fixture = gzip.compress(pack_newc({'init': dict(mode=stat.S_IFREG | 0o755, data=b'stock-init-fixture')}), mtime=0)
        template = struct.pack('>7I4B32s', 0x27051956, 0, 0, 0, 0x41000000, 0x41000000, 0, 5, 22, 3, 0, b'ramdisk') + b'\0' * 65536
        stock = make_uimage(fixture, template)
        baseline = {name: dict(mode=stat.S_IFREG | 0o755, data=b'unit-test-runtime-fixture')
                    for name in ('bin/busybox', 'lib/libc.so', 'lib/ld-musl-armhf.so.1')}
        compressed, image = build_bootstrap(baseline, stock, DIGEST)
        entries = read_newc(gzip.decompress(compressed))
        # The Android fallback must be the vendor init, byte for byte.
        self.assertEqual(entries['stock.cpio.gz']['data'], fixture)
        self.assertEqual(entries['stock-init']['data'], b'stock-init-fixture')
        self.assertIn(DIGEST.encode(), entries['etc/rootfs.sha256']['data'])
        self.assertEqual(len(image), len(stock))
        self.assertEqual((compressed, image), build_bootstrap(baseline, stock, DIGEST))
        corrupt = bytearray(stock)
        corrupt[90] ^= 1  # inside the compressed data; the tail is vendor padding
        with self.assertRaises(ValueError):
            build_bootstrap(baseline, bytes(corrupt), DIGEST)
        with self.assertRaises(ValueError):
            build_bootstrap(baseline, stock, 'short')

    def test_carrier_init_replaces_shell_and_rejects_bad_variants(self):
        fixture = gzip.compress(pack_newc({'init': dict(mode=stat.S_IFREG | 0o755, data=b'stock')}), mtime=0)
        template = struct.pack('>7I4B32s', 0x27051956, 0, 0, 0, 0x41000000, 0x41000000, 0, 5, 22, 3, 0, b'ramdisk') + b'\0' * 65536
        stock = make_uimage(fixture, template)
        baseline = {n: dict(mode=stat.S_IFREG | 0o755, data=b'dep') for n in
                    ('bin/busybox', 'lib/libc.so', 'lib/ld-musl-armhf.so.1')}
        elf = bytearray(84)
        elf[:6] = b'\x7fELF\x01\x01'
        struct.pack_into('<H', elf, 18, 40)
        struct.pack_into('<I', elf, 28, 52)
        struct.pack_into('<HH', elf, 42, 32, 1)
        compressed, _ = build_bootstrap(baseline, stock, DIGEST, carrier_init=bytes(elf))
        entries = read_newc(gzip.decompress(compressed))
        self.assertEqual(entries['init']['data'], bytes(elf))
        self.assertEqual(entries['dev/kmsg']['mode'], stat.S_IFCHR | 0o600)
        self.assertEqual((entries['dev/kmsg']['major'], entries['dev/kmsg']['minor']), (1, 11))
        # The C init unpacks and verifies through busybox applets.
        for applet in ('sha256sum', 'gzip', 'cpio', 'umount', 'sleep'):
            self.assertEqual(entries['bin/' + applet]['data'], b'busybox')
        with self.assertRaises(ValueError):
            build_bootstrap(baseline, stock, DIGEST, carrier_init=b'#!/bin/sh\n')
        with self.assertRaises(ValueError):
            build_bootstrap(baseline, stock, DIGEST, carrier_init=bytes(elf), diagnostic_init=bytes(elf))
        compressed, _ = build_bootstrap(baseline, stock, DIGEST, carrier_init=bytes(elf),
                                         android_fallback_init=bytes(elf))
        entries = read_newc(gzip.decompress(compressed))
        self.assertEqual(entries['android-init']['data'], bytes(elf))
        dynamic = bytearray(elf)
        struct.pack_into('<I', dynamic, 52, 3)
        with self.assertRaises(ValueError):
            build_bootstrap(baseline, stock, DIGEST, carrier_init=bytes(elf),
                            android_fallback_init=bytes(dynamic))
        with self.assertRaises(ValueError):
            build_bootstrap(baseline, stock, DIGEST, android_fallback_init=bytes(elf))


if __name__ == '__main__':
    unittest.main()
