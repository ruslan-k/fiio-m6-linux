"""Host checks for M6 carrier variants; installed boot is NOT flash-approved."""
from pathlib import Path
import subprocess
import tempfile
import unittest
import os

BOOT = Path(__file__).resolve().parents[1] / 'boards/fiio_m6/boot'
SOURCE = BOOT / 'm6-bootstrap-carrier.c'


def build(extra):
    d = tempfile.mkdtemp(prefix='m6-inst-', dir=os.environ['TMPDIR'])
    out = Path(d) / 'init'
    subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', *extra, str(SOURCE), '-o', str(out)],
                   check=True)
    return out.read_bytes()


class InstalledVariantTest(unittest.TestCase):
    def test_installed_variant_requires_explicit_test_only_override(self):
        result = subprocess.run(['cc', '-DM6_INSTALLED', '-c', str(SOURCE), '-o', os.devnull],
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'not flash-safe', result.stderr)

    def test_installed_variant_reuses_existing_disk_root_only(self):
        installed = build(['-DM6_INSTALLED', '-DM6_UNSAFE_TEST_ONLY'])
        for marker in (b'M6_DISKROOT_SEED_REUSED', b'M6_BOOTSTRAP_ROOT_ON_DISK',
                       b'M6_DISKROOT_DEV_BIND', b'M6_DISKROOT_BEFORE_MOVE',
                       b'/mnt/compasos/root/.m6-seed', b'/etc/rootfs.sha256'):
            self.assertIn(marker, installed, marker.decode())
        for forbidden in (b'rm -rf', b'M6_ROOTFS_SEEDED', b'/card/compasos/', b'size=192m'):
            self.assertNotIn(forbidden, installed, forbidden.decode())

    def test_disk_probe_reuses_eMMC_root_without_touching_boot_selector(self):
        probe = build(['-DM6_DISK_PROBE'])
        for marker in (b'M6_PROBE_ENTER id=diskroot-01-20261203',
                       b'M6_DISKROOT_SEED_REUSED', b'M6_DISKROOT_BEFORE_MOVE',
                       b'M6_DISKROOT_AFTER_CHROOT', b'M6_BOOTSTRAP_ROOT_ON_DISK'):
            self.assertIn(marker, probe, marker.decode())
        for forbidden in (b'/dev/mmcblk0p3', b'rm -rf', b'size=192m'):
            self.assertNotIn(forbidden, probe, forbidden.decode())

    def test_precarrier_probe_forces_android_without_touching_emmc(self):
        canary = build(['-DM6_PRE_CARRIER_PROBE'])
        for marker in (b'M6_PROBE50_PID1_EXECUTED', b'M6_PROBE50_CMDLINE_OK',
                       b'M6_PROBE50_FORCED_ANDROID_FALLBACK', b'M6_BOOTSTRAP_FALLBACK_ANDROID'):
            self.assertIn(marker, canary, marker.decode())
        for forbidden in (b'/dev/mmcblk0p3', b'rm -rf', b'M6_DISKROOT_SEED_REUSED'):
            self.assertNotIn(forbidden, canary, forbidden.decode())

    def test_ram_variant_still_reaches_fastboot(self):
        ram = build([])
        self.assertIn(b'M6_BOOTSTRAP_GUARD_REBOOT_FASTBOOT', ram)
        self.assertNotIn(b'M6_BOOTSTRAP_GUARD_REBOOT_ANDROID', ram)
        self.assertNotIn(b'/card/compasos/rootfs.cpio.gz', ram)


if __name__ == '__main__':
    unittest.main()
