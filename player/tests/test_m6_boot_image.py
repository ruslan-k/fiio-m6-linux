#!/usr/bin/env python3
"""Offline boot-container and RAM-only policy tests; never access a device."""
import base64
import gzip
import importlib.util
import pathlib
import stat
import struct
import unittest
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = ROOT / 'boards/fiio_m6/boot/build_initramfs.py'
BOOT = MODULE.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_builder():
    return load_module('m6_boot_image', MODULE)


class M6BootImageTest(unittest.TestCase):
    def setUp(self):
        self.m = load_builder()

    def test_compas_payload_is_sandboxed_and_rejects_unexpected_inputs(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            elf = bytearray(52)
            elf[:6] = b'\x7fELF\x01\x01'
            struct.pack_into('<H', elf, 18, 40)
            for name in ('compas_player_target_fiio_m6', 'compas-m6-launch'):
                (root / name).write_bytes(elf)
            fonts = root / 'usr/resource/fonts'
            fonts.mkdir(parents=True)
            (fonts / 'fixture.ttf').write_bytes(b'font format fixture, not a runtime asset')
            baseline = {'.': dict(mode=stat.S_IFDIR | 0o755, data=b''),
                        'bin/busybox': dict(mode=stat.S_IFREG | 0o755, data=b'baseline')}
            result = self.m.compas_runtime_overlay(baseline, root)
            self.assertNotIn('data/local/br/.', result)
            self.assertEqual(result['data/local/br/bin/busybox']['data'], b'baseline')
            self.assertEqual(result['data/local/br/opt/compas/compas_player_target_fiio_m6']['data'], bytes(elf))
            self.assertEqual(result['usr/sbin/m6-compas-launch']['data'], bytes(elf))
            self.assertIn('data/local/br/usr/data/tmp', result)
            (root / 'wifi.conf').write_text('must not enter image')
            with self.assertRaises(ValueError):
                self.m.compas_runtime_overlay(baseline, root)
            (root / 'wifi.conf').unlink()
            (fonts / 'escape').symlink_to('/etc/passwd')
            with self.assertRaises(ValueError):
                self.m.compas_runtime_overlay(baseline, root)

    def test_newc_is_reproducible_and_preserves_modes_links_and_devices(self):
        entries = {
            'init': {'mode': stat.S_IFLNK | 0o777, 'data': b'/sbin/init'},
            'dev/console': {'mode': stat.S_IFCHR | 0o600, 'data': b'', 'major': 5, 'minor': 1},
            'sbin/init': {'mode': stat.S_IFREG | 0o755, 'data': b'ELF-placeholder'},
        }
        data = self.m.pack_newc(entries)
        self.assertEqual(data, self.m.pack_newc(dict(reversed(list(entries.items())))))
        result = self.m.read_newc(data)
        self.assertEqual(result['init']['data'], b'/sbin/init')
        self.assertEqual(result['dev/console']['major'], 5)
        self.assertEqual(result['dev/console']['minor'], 1)
        self.assertEqual(result['sbin/init']['mode'], stat.S_IFREG | 0o755)
        self.assertTrue(all(e['uid'] == e['gid'] == e['mtime'] == 0 for e in result.values()))

    def test_cpio_rejects_traversal_duplicates_truncation_and_bad_magic(self):
        for name in ('../outside', '/outside', 'a/../../outside', 'a/../b', ''):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.m.pack_newc({name: {'mode': stat.S_IFREG | 0o644, 'data': b'x'}})
        valid = self.m.pack_newc({'init': {'mode': stat.S_IFREG | 0o755, 'data': b'init'}})
        for broken in (valid[:100], b'broken' + valid[6:]):
            with self.assertRaises(ValueError):
                self.m.read_newc(broken)
        duplicate = valid[:valid.find(b'070701', 110)]
        with self.assertRaises(ValueError):
            self.m.read_newc(duplicate + valid)

    def test_uimage_keeps_vendor_load_addresses_and_checks_both_crcs(self):
        template = bytearray(struct.pack('>7I4B32s', 0x27051956, 0, 0, 0,
                                         0x40800000, 0x40800000, 0,
                                         5, 22, 3, 0, b'ramdisk'))
        template[4:8] = struct.pack('>I', zlib.crc32(template) & 0xffffffff)
        payload = gzip.compress(b'newc-archive', mtime=0)
        image = self.m.make_uimage(payload, bytes(template) + b'\0' * (4096 - 23))
        header, result = self.m.read_uimage(image)
        # The payload boundary is the gzip member, not the vendor size field.
        self.assertEqual(result, payload)
        self.assertEqual(len(image), 64 + len(payload) + (4096 - 23 - len(payload)))
        self.assertEqual(header['load'], 0x40800000)
        self.assertEqual(header['entry'], 0x40800000)
        self.assertEqual(header['compression'], 0)
        self.assertEqual(struct.unpack('>I', image[24:28])[0], zlib.crc32(payload) & 0xffffffff)
        with self.assertRaises(ValueError):
            self.m.make_uimage(b'not-gzip', bytes(template) + b'\0' * 4096)
        bad = bytearray(image)
        bad[40] ^= 1
        with self.assertRaises(ValueError):
            self.m.read_uimage(bytes(bad))
        bad = bytearray(image)
        bad[70] ^= 1
        with self.assertRaises(ValueError):
            self.m.read_uimage(bytes(bad))
        with self.assertRaises(ValueError):
            self.m.read_uimage(struct.pack('>7I4B32s', *[0x27051956, 0, 0, 0, 0, 0, 0, 5, 22, 3, 0, b'ramdisk']))

    def test_android_container_uses_raw_gzip_and_byte_exact_stock_components(self):
        kernel = bytearray(4096)
        kernel[56:60] = b'ARM\x64'
        dtb = struct.pack('>II', 0xd00dfeed, 64) + b'\0' * 56
        ramdisk = gzip.compress(b'initramfs', mtime=0)
        image = self.m.make_android_boot(bytes(kernel), ramdisk, dtb)
        self.assertEqual(image[:8], b'ANDROID!')
        fields = struct.unpack_from('<10I', image, 8)
        self.assertEqual(fields[:8], (4096, 0x40080000, len(ramdisk), 0x42000000,
                                      len(dtb), 0x48000000, 0x40000100, 2048))
        self.assertEqual(fields[8:], (0, 0))
        self.assertEqual(image[2048:2048+4096], bytes(kernel))
        self.assertEqual(image[6144:6144+len(ramdisk)], ramdisk)
        self.assertEqual(image[8192:8192+len(dtb)], dtb)
        self.assertEqual(self.m.make_android_boot(bytes(kernel), ramdisk, dtb), image)
        with self.assertRaises(ValueError):
            self.m.make_android_boot(bytes(kernel), b'not gzip', dtb)
        with self.assertRaises(ValueError):
            self.m.make_android_boot(bytes(kernel), ramdisk, b'not FDT')

    def test_adb_public_key_input_preserves_android_wire_format_only(self):
        self.assertTrue(callable(getattr(self.m, 'validate_adb_public_key', None)),
                        'Android public-key validator missing')
        # Structural test packet, not an actual authentication key.
        packet = bytearray(524)
        struct.pack_into('<I', packet, 0, 64)
        struct.pack_into('<I', packet, 520, 65537)
        line = base64.b64encode(packet) + b' test-host\n'
        self.assertEqual(self.m.validate_adb_public_key(line), line)
        for bad in (b'', b'-----BEGIN PRIVATE KEY-----', b'ssh-ed25519 AAAA',
                    b'AAAA\n', line + line, base64.b64encode(packet[:-1])):
            with self.subTest(input_bytes=len(bad)), self.assertRaises(ValueError):
                self.m.validate_adb_public_key(bad)

    def test_vendor_android_usb_gate_is_set_before_udc_binding(self):
        body = (BOOT / 'm6-early-boot.sh').read_text()
        self.assertIn('a=/sys/class/android_usb/android0', body)
        self.assertTrue(body.index('>"$a/functions"') < body.index('>"$g/UDC"'))
        self.assertTrue(body.index('>"$g/UDC"') < body.rindex('>"$a/enable"'))
        self.assertIn('"$g/configs/c.1/adb.0"', body)

    def test_hardware_probe_is_one_shot_and_read_only(self):
        body = (BOOT / 'm6-hw-probe.sh').read_text()
        self.assertIn('/run/m6-hw-probed', body, 'probe would respawn forever')
        early = (BOOT / 'm6-early-boot.sh').read_text()
        for line in early.splitlines():
            if '/vendor' in line and line.startswith('mkdir'):
                self.assertIn('ro,', line, 'vendor must be mounted read-only')

    def test_storage_waits_for_real_device_and_never_replays_journals(self):
        body = (BOOT / 'm6-early-boot.sh').read_text()
        self.assertIn('while [ ! -r /sys/class/block/mmcblk0p42/dev ]', body)
        self.assertIn('cat "$part/dev"', body)
        mounts = [line for line in body.splitlines() if 'mount -t ext4' in line]
        self.assertTrue(mounts)
        for line in mounts:
            self.assertIn('ro,noload,nosuid,nodev,noexec', line)
        self.assertLess(body.index('while [ ! -r /sys/class/block/mmcblk0p42/dev ]'),
                        body.index('mount -t ext4'))

    def test_dropbear_exports_only_public_key_before_listening(self):
        body = (BOOT / 'm6-dropbear.sh').read_text()
        self.assertIn('set -eu', body)
        self.assertIn('dropbearkey -y -f "$key"', body)
        self.assertIn('> /run/m6-ssh-host-key.pub', body)
        self.assertLess(body.index('> /run/m6-ssh-host-key.pub'), body.index('exec /usr/sbin/dropbear'))
        self.assertIn('chmod 644 /run/m6-ssh-host-key.pub', body)
        self.assertNotIn('chmod 644 "$key"', body)

    def test_hardware_probe_script_is_packaged(self):
        self.assertIn("'m6-hw-probe.sh'", MODULE.read_text())

    def test_configfs_writes_have_no_separate_newline_store(self):
        body = (BOOT / 'm6-early-boot.sh').read_text()
        for line in body.splitlines():
            if 'printf' in line and '>' in line:
                self.assertNotIn(r'\n', line,
                                 'old configfs rejects the separate newline iovec store')

    def test_usb_firmware_overlay_excludes_credentials_and_unrelated_paths(self):
        self.assertTrue(callable(getattr(self.m, 'usb_firmware_overlay', None)),
                        'vendor clock-firmware overlay missing')
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / 'mx140.bin').write_bytes(b'clock firmware fixture')
            (root / 'mx140/conf').mkdir(parents=True)
            (root / 'mx140/conf/clock.hcf').write_bytes(b'clock config fixture')
            files = self.m.usb_firmware_overlay(root)
            self.assertEqual(files['system/etc/wifi/mx140.bin'], b'clock firmware fixture')
            self.assertEqual(len(files), 2)
            (root / 'wpa_supplicant.conf').write_bytes(b'non-firmware fixture, must not be included')
            with self.assertRaises(ValueError):
                self.m.usb_firmware_overlay(root)

    def test_signed_ota_manifest_is_verified_without_weakening_host_crypto_policy(self):
        fixture = ROOT / 'tests/fixtures/m6-ota-signature'
        rsa = (fixture / 'CERT.RSA').read_bytes()
        sf = (fixture / 'CERT.SF').read_bytes()
        trusted = [(fixture / 'testkey.x509.pem').read_bytes()]
        digest = self.m.verify_signed_sf(rsa, sf, trusted)
        self.assertEqual(digest, 'a40da80a59d170caa950cf15c18c454d47a39b26989d8b640ecd745ba71bf5dc')
        with self.assertRaises(ValueError):
            self.m.verify_signed_sf(rsa, sf + b'tampered', trusted)
        with self.assertRaises(ValueError):
            self.m.verify_signed_sf(rsa, sf, [])

    def test_early_boot_is_linux_init_with_no_internal_mount_or_gui_takeover(self):
        init = (BOOT / 'inittab').read_text()
        setup = (BOOT / 'm6-early-boot.sh').read_text()
        guard = (BOOT / 'm6-boot-guard.sh').read_text()
        self.assertIn('::sysinit:/bin/sh /etc/m6-early-boot.sh', init)
        self.assertIn('m6-dropbear', init)
        self.assertIn('m6-adbd', init)
        # Only system and factory MAC are read; neither mount may replay a journal.
        vendor = [l for l in setup.splitlines() if 'mount -t ext4' in l]
        self.assertEqual(len(vendor), 2)
        self.assertTrue(any('/dev/mmcblk0p42 /system' in line for line in vendor))
        self.assertTrue(any('/dev/mmcblk0p21 /run/m6-efs' in line for line in vendor))
        readonly = setup
        for line in vendor:
            self.assertIn('ro,noload,nosuid,nodev,noexec', line)
            readonly = readonly.replace(line, '')
        for bad in ('mount -a', '/dev/block/', '/dev/mem', 'FBIO_WAITFORVSYNC',
                    'stop zygote', 'stop surfaceflinger', 'setenforce'):
            self.assertNotIn(bad, readonly + init)
        self.assertIn('M6_LINUX_RAM_BOOT', setup)
        self.assertIn('test "$PPID" -eq 1', setup)
        self.assertIn('test -f /etc/m6-boot-id', setup)
        self.assertLess(setup.index('m6-boot-guard.sh &'), setup.index('mount -t proc'))
        self.assertIn('m6.boot=ramdiag', setup)
        self.assertIn('/run/m6-boot-accepted', guard)
        self.assertIn('reboot -f', guard)
        self.assertNotIn('compas_player_target_fiio_m6', init)
        dropbear = (BOOT / 'm6-dropbear.sh').read_text()
        self.assertIn('-s', dropbear)
        # Out-of-band access: the USB link is what disappears during USB-mode
        # work, so the listener must not be loopback-only.
        self.assertIn('-p 0.0.0.0:2222', dropbear)
        self.assertNotIn('-p 127.0.0.1:2222', dropbear)

    def test_wlan_mib_matches_the_driver_variant_conf_path(self):
        # mgt.c supplies wlan/wlan.hcf; mx140_file_request_conf prepends
        # base_dir/firmware_variant/conf. A flat file is not a driver input.
        helper = load_module('m6_system_overlay', BOOT / 'm6_system_overlay.py')
        early = (BOOT / 'm6-early-boot.sh').read_text()
        self.assertTrue(hasattr(helper, 'WLAN_HCF_PATH'), 'driver MIB path missing')
        self.assertEqual(helper.WLAN_HCF_PATH,
                         'system/etc/wifi/mx140/conf/wlan/wlan.hcf')
        self.assertNotIn('m6-system-overlay', early)
        self.assertIn('/system/etc/wifi/mx140/conf/wlan/wlan.hcf', early)
        self.assertNotIn('mount -o remount,rw /system', early)

    def test_runtime_tmpfs_mounts_precede_factory_staging(self):
        early = (BOOT / 'm6-early-boot.sh').read_text()
        for mountpoint in ('tmpfs /run', 'tmpfs /tmp'):
            self.assertLess(early.index(mountpoint), early.index('/dev/mmcblk0p21'))
        self.assertIn('/run/m6-efs/wifi/.mac.info', early)
        self.assertIn('/run/m6-efs/bluetooth/bt_addr', early)
        self.assertIn('/efs/bluetooth/bt_addr', early)

    def test_scsc_h4_node_uses_its_sysfs_device_number(self):
        early = (BOOT / 'm6-early-boot.sh').read_text()
        self.assertIn('/sys/class/scsc_char/scsc_h4_0/dev', early)
        self.assertIn('mknod -m 600 /dev/scsc_h4_0 c', early)

    def test_wifi_runtime_rejects_profiles_and_packs_only_arm_elf(self):
        import tempfile
        b = load_builder()
        self.assertTrue(hasattr(b, 'wifi_runtime_overlay'), 'runtime packer missing')
        elf = bytearray(96)
        elf[:6] = b'\x7fELF\x01\x01'
        struct.pack_into('<H', elf, 18, 40)
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            for name in ('wpa_supplicant', 'ld.so', 'libc.so'):
                (root/name).write_bytes(elf)
            packed = b.wifi_runtime_overlay(root)
            self.assertEqual(packed['opt/m6-wpa/wpa_supplicant'], bytes(elf))
            (root/'wpa.conf').write_text('psk=must-not-be-packaged')
            with self.assertRaises(ValueError):
                b.wifi_runtime_overlay(root)

    def test_vendor_wifi_state_matches_its_self_drop_uid(self):
        early = (BOOT / 'm6-early-boot.sh').read_text()
        self.assertIn('/run/m6-wpa/state', early)
        self.assertIn('chown 1010:1010 /run/m6-wpa/state /var/run/wpa_supplicant', early)
        self.assertIn('chmod 700 /run/m6-wpa/state /var/run/wpa_supplicant', early)
        helper = BOOT / 'm6-wifi.sh'
        self.assertTrue(helper.is_file(), 'vendor Wi-Fi lifecycle helper missing')
        text = helper.read_text()
        self.assertIn('STATE=/usr/data/.wifi', text)
        self.assertIn('PERSIST=$STATE/wpa.conf', text)
        self.assertIn('CONFIG=$R/state/wpa.conf', text)
        self.assertIn('chown 1010:1010 "$CONFIG"', text)
        self.assertIn('chmod 600 "$CONFIG"', text)
        self.assertIn('wpa-command PING', text)
        # A supplied profile must actually connect: this build never issues
        # CONNECT on its own, and the profile is remembered on the card.
        self.assertIn('ENABLE_NETWORK all', text)
        self.assertIn('REASSOCIATE', text)
        self.assertIn('M6_WPA_PROFILE_REMEMBERED', text)
        self.assertNotIn('chown 1010:1010 "$STATE"', text)
        self.assertIn('m6-wifi.sh', (BOOT / 'build_initramfs.py').read_text())

    def test_stock_hcf_fixture_matches_the_audited_hash(self):
        import hashlib
        overlay = load_module('m6_system_overlay', BOOT / 'm6_system_overlay.py')
        fixture = ROOT.parent / 'boot-inputs/usb-firmware/mx140/conf/wlan/wlan.hcf'
        if not fixture.exists():
            self.skipTest('stock firmware fixture not present')
        data = overlay.load_stock_hcf(fixture)
        self.assertEqual(hashlib.sha256(data).hexdigest(), overlay.WLAN_HCF_SHA256)



if __name__ == '__main__':
    unittest.main(verbosity=2)
