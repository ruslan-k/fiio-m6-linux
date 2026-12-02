import hashlib
import importlib.util
import pathlib
import struct
import unittest
from typing import Any

import fdt  # pyright: ignore[reportMissingImports]
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_MEM_WRITE  # pyright: ignore[reportMissingImports]
from unicorn.arm64_const import (UC_ARM64_REG_PC, UC_ARM64_REG_X0,  # pyright: ignore[reportMissingImports]
                                UC_ARM64_REG_X1, UC_ARM64_REG_X2,
                                UC_ARM64_REG_X3, UC_ARM64_REG_PSTATE)

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = ROOT / 'boards/fiio_m6/boot/build_ram_adapter.py'


def fdt_properties(blob):
    fields = struct.unpack_from('>10I', blob)
    strings = blob[fields[3]:fields[3] + fields[8]]
    offset = fields[2]
    path = []
    result = {}
    while True:
        token = struct.unpack_from('>I', blob, offset)[0]
        offset += 4
        if token == 1:
            end = blob.index(b'\0', offset)
            path.append(blob[offset:end].decode())
            offset = (end + 4) & ~3
        elif token == 2:
            path.pop()
        elif token == 3:
            size, nameoff = struct.unpack_from('>II', blob, offset)
            offset += 8
            name = strings[nameoff:strings.index(b'\0', nameoff)].decode()
            result[('/' + '/'.join(x for x in path if x), name)] = blob[offset:offset + size]
            offset = (offset + size + 3) & ~3
        elif token == 4:
            pass
        elif token == 9:
            return result
        else:
            raise AssertionError('invalid FDT structure token')


def emulate_adapter(bundle, kernel, ramdisk) -> dict[str, Any]:
    """Execute real AArch64 bytes up to the unmodified kernel entry."""
    u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    initial_pstate = u.reg_read(UC_ARM64_REG_PSTATE)
    u.mem_map(0x40000000, 0x06000000)
    u.mem_map(0x48000000, 0x00100000)
    u.mem_write(0x40008000, bundle['payload'])
    u.mem_write(0x41000000, bundle['ramdisk_padded'])
    layout = bundle['layout']
    allowed = [(layout[k], layout[k] + layout[n]) for k, n in
               [('kernel_destination', 'kernel_copy_bytes'),
                ('ramdisk_destination', 'ramdisk_copy_bytes'),
                ('dtb_destination', 'dtb_copy_bytes')]]
    writes = [0]

    def check_write(uc, access, address, size, value, context):
        if not any(lo <= address and address + size <= hi for lo, hi in allowed):
            raise AssertionError('adapter wrote outside declared RAM buffers: ' + hex(address))
        writes[0] += 1

    u.hook_add(UC_HOOK_MEM_WRITE, check_write)
    u.emu_start(0x40008000, 0x40080000, timeout=30_000_000, count=40_000_000)
    assert u.reg_read(UC_ARM64_REG_PC) == 0x40080000
    assert u.reg_read(UC_ARM64_REG_X0) == 0x48000000
    assert all(u.reg_read(r) == 0 for r in
               (UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3))
    assert bytes(u.mem_read(0x40080000, len(kernel))) == kernel
    assert bytes(u.mem_read(0x42000000, len(ramdisk))) == ramdisk
    observed = bytes(u.mem_read(0x48000000, len(bundle['dtb'])))
    expected = bytearray(bundle['dtb'])
    audit = {}
    if 'entry_state_offset' in layout:
        offset = layout['entry_state_offset']
        audit = dict(entry_state=struct.unpack_from('>5I', observed, offset),
                     initial_pstate=initial_pstate)
        expected[offset:offset + 20] = observed[offset:offset + 20]
    assert observed == bytes(expected)
    assert u.reg_read(UC_ARM64_REG_PSTATE) & 0x3c0 == 0x3c0
    return dict(**audit, memory_writes=writes[0], handoff_pc=hex(u.reg_read(UC_ARM64_REG_PC)),
                handoff_fdt=hex(u.reg_read(UC_ARM64_REG_X0)),
                kernel_sha256=hashlib.sha256(kernel).hexdigest(),
                ramdisk_sha256=hashlib.sha256(ramdisk).hexdigest())


class RamAdapterTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(MODULE.is_file(), 'M6 AArch64 RAM adapter builder missing')
        spec = importlib.util.spec_from_file_location('m6_adapter', MODULE)
        assert spec and spec.loader
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)
        # Synthetic format fixtures, deliberately large enough to overlap on relocation.
        kernel = bytearray(bytes(range(256)) * 4096)
        struct.pack_into('<Q', kernel, 8, 0x80000)
        struct.pack_into('<Q', kernel, 16, len(kernel))
        kernel[56:60] = b'ARMd'
        self.kernel = bytes(kernel)
        self.ramdisk = b'CPIO fixture only\n' * 501
        tree = fdt.FDT()
        tree.set_property('#address-cells', 2, '/')
        tree.set_property('#size-cells', 2, '/')
        tree.set_property('bootargs', 'stock arguments', '/chosen')
        tree.set_property('compatible', 'fixture,unchanged', '/soc/test@1000')
        tree.set_property('reg', [0, 0x1000, 0, 0x1000], '/soc/test@1000')
        self.dtb = tree.to_dtb(version=17, last_comp_version=16, boot_cpuid_phys=0)

    def test_adapter_executes_overlap_safe_copy_before_arm64_handoff(self):
        bundle = self.m.build_adapter(self.kernel, self.ramdisk, self.dtb,
                                      'stock arguments')
        self.assertEqual(struct.unpack_from('<I', bundle['payload'], 36)[0], 0x016f2818)
        self.assertEqual(struct.unpack_from('<II', bundle['payload'], 40),
                         (0, len(bundle['payload'])))
        self.assertEqual(bundle['payload'][4096:4096 + len(self.kernel)], self.kernel)
        self.assertGreater(int(emulate_adapter(bundle, self.kernel, self.ramdisk)['memory_writes']), 0)

    def test_large_ramdisk_survives_overlapping_relocation(self):
        # A non-periodic-by-16MiB fixture exposes forward-copy corruption.
        ramdisk = b''.join(bytes([i % 251]) * 4096
                           for i in range((17 * 1024 * 1024) // 4096))
        bundle = self.m.build_adapter(self.kernel, ramdisk, self.dtb, 'stock arguments')
        result = emulate_adapter(bundle, self.kernel, ramdisk)
        self.assertEqual(result['ramdisk_sha256'], hashlib.sha256(ramdisk).hexdigest())

    def test_entry_audit_records_original_cpu_state(self):
        bundle = self.m.build_adapter(self.kernel, self.ramdisk, self.dtb,
                                      'stock arguments', entry_audit=True)
        result = emulate_adapter(bundle, self.kernel, self.ramdisk)
        state = result['entry_state']
        self.assertEqual(state[0], 0x4d364553)
        self.assertEqual(state[1], result['initial_pstate'] & 0xc)
        self.assertEqual(state[2], result['initial_pstate'] & 0x3c0)
        self.assertEqual(state[4], 0)  # EL2 register is deliberately not read at EL1.

    def test_only_chosen_bootargs_and_initrd_properties_change(self):
        bundle = self.m.build_adapter(self.kernel, self.ramdisk, self.dtb,
                                      'stock arguments')
        before, after = fdt_properties(self.dtb), fdt_properties(bundle['dtb'])
        changed = {('/chosen', n) for n in ('bootargs', 'linux,initrd-start', 'linux,initrd-end')}
        self.assertTrue({k: v for k, v in before.items() if k not in changed} ==
                        {k: v for k, v in after.items() if k not in changed},
                        'non-chosen device-tree property changed')
        self.assertEqual(after[('/chosen', 'linux,initrd-start')], struct.pack('>Q', 0x42000000))
        self.assertEqual(after[('/chosen', 'linux,initrd-end')],
                         struct.pack('>Q', 0x42000000 + len(self.ramdisk)))
        self.assertIn(b'm6.boot=ramdiag', after[('/chosen', 'bootargs')])

    def test_native_firmware_reservation_is_mandatory_and_idempotent(self):
        first = self.m.build_adapter(self.kernel, self.ramdisk, self.dtb, 'stock arguments')
        offset = struct.unpack_from('>I', first['dtb'], 16)[0]
        self.assertEqual(struct.unpack_from('>4Q', first['dtb'], offset),
                         (0x5f800000, 0x800000, 0, 0))
        again = self.m.build_adapter(self.kernel, self.ramdisk, first['dtb'], 'stock arguments')
        self.assertEqual(first['image'], again['image'])

    def test_source_reservations_survive_without_cross_parse_leaks(self):
        tree = fdt.parse_dtb(self.dtb)
        tree.entries = [{'address': 0x48000000, 'size': 0x14000}]
        source = tree.to_dtb(version=17, last_comp_version=16, boot_cpuid_phys=0)
        first = self.m.build_adapter(self.kernel, self.ramdisk, source, 'stock arguments')
        self.assertEqual(fdt.FDT().entries, [])
        offset = struct.unpack_from('>I', first['dtb'], 16)[0]
        self.assertEqual(struct.unpack_from('>6Q', first['dtb'], offset),
                         (0x48000000, 0x14000, 0x5f800000, 0x800000, 0, 0))
        plain = self.m.build_adapter(self.kernel, self.ramdisk, self.dtb, 'stock arguments')
        offset = struct.unpack_from('>I', plain['dtb'], 16)[0]
        self.assertEqual(struct.unpack_from('>4Q', plain['dtb'], offset),
                         (0x5f800000, 0x800000, 0, 0))

    def test_android_container_matches_legacy_fastboot_offsets(self):
        bundle = self.m.build_adapter(self.kernel, self.ramdisk, self.dtb,
                                      'stock arguments')
        self.assertTrue('image' in bundle, 'RAM adapter Android transport missing')
        image = bundle['image']
        self.assertEqual(image[:8], b'ANDROID!')
        fields = struct.unpack_from('<10I', image, 8)
        self.assertEqual((fields[0], fields[2], fields[4], fields[7]),
                         (len(bundle['payload']), len(bundle['ramdisk_padded']), 0, 2048))
        self.assertEqual(image[2048:2048 + fields[0]], bundle['payload'])
        offset = 2048 + ((fields[0] + 2047) // 2048) * 2048
        self.assertEqual(image[offset:offset + fields[2]], bundle['ramdisk_padded'])

    def test_extra_arguments_match_in_header_and_kernel_dtb(self):
        extra = ' m6.comp[rootfs_sha256]=' + 'a' * 64
        bundle = self.m.build_adapter(self.kernel, self.ramdisk, self.dtb,
                                      'stock arguments', extra_args=extra)
        header = bundle['image'][64:576].split(b'\0', 1)[0]
        dtb_args = fdt_properties(bundle['dtb'])[('/chosen', 'bootargs')].rstrip(b'\0')
        self.assertEqual(header, dtb_args)
        self.assertTrue(dtb_args.endswith(extra.encode()))

    def test_invalid_extra_arguments_are_rejected(self):
        for extra in ('token-without-separator', ' x=1\n', ' x=1\r', ' x=\0', ' x=' + 'a' * 512):
            with self.subTest(extra=repr(extra)), self.assertRaises(ValueError):
                self.m.build_adapter(self.kernel, self.ramdisk, self.dtb,
                                     'stock arguments', extra_args=extra)

    def test_wrong_kernel_or_overlapping_payload_is_rejected(self):
        for bad in (b'not an ARM64 Image', self.kernel + bytes(20 * 1024 * 1024)):
            with self.assertRaises(ValueError):
                self.m.build_adapter(bad, self.ramdisk, self.dtb, 'stock arguments')


if __name__ == '__main__':
    unittest.main()
