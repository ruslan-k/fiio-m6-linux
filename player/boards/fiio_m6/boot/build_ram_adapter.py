#!/usr/bin/env python3
"""RAM-only adapter for the M6's ARM32-zImage-shaped fastboot entry.

The stock U-Boot binary calls do_bootz, not its normal ARM64 bootm path.
This AArch64 adapter satisfies its zImage header check, then copies the
unmodified kernel and initramfs to the addresses used by normal stock boot,
and supplies a diagnostic copy of the stock DTB. No MMIO or block I/O.
"""
import argparse
import hashlib

import json
import pathlib
import struct
from typing import Any

import fdt  # pyright: ignore[reportMissingImports]
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN  # pyright: ignore[reportMissingImports]

BASE = 0x40008000
KERNEL_ENTRY = 0x40080000
RAMDISK_SOURCE = 0x41000000
RAMDISK_DESTINATION = 0x42000000
DTB_DESTINATION = 0x48000000
KERNEL_OFFSET = 4096
DIAGNOSTIC_ARGS = ' rdinit=/init m6.boot=ramdiag loglevel=7 panic=10'


def build_adapter(kernel, ramdisk, dtb, stock_cmdline, *, extra_args='', entry_audit=False) -> dict[str, Any]:
    if len(kernel) < 64 or kernel[56:60] != b'ARMd':
        raise ValueError('expected the unchanged stock ARM64 Linux Image')
    if not ramdisk or not stock_cmdline or '\n' in stock_cmdline or '\0' in stock_cmdline:
        raise ValueError('missing initramfs or invalid command line')
    if (any(c in extra_args for c in '\r\n\0') or
            (extra_args and not extra_args.startswith(' '))):
        raise ValueError('invalid extra kernel arguments')
    bootargs = stock_cmdline + DIAGNOSTIC_ARGS + extra_args
    cmdline = bootargs.encode()
    if len(cmdline) >= 512:
        raise ValueError('diagnostic command line exceeds Android v0 header')
    footprint = struct.unpack_from('<Q', kernel, 16)[0]
    if footprint and KERNEL_ENTRY + footprint > RAMDISK_DESTINATION:
        raise ValueError('kernel footprint overlaps stock ramdisk destination')
    offset = struct.unpack_from('>I', dtb, 16)[0]
    entries = []
    cursor = offset
    while True:
        address, size = struct.unpack_from('>QQ', dtb, cursor)
        cursor += 16
        if address == size == 0:
            break
        entries.append(dict(address=address, size=size))
    # fdt.parse_dtb appends to a constructor-default list shared across parses.
    tree = fdt.parse_dtb(dtb[:offset] + bytes(16) + dtb[offset + 16:])
    tree.entries = entries
    # Native bootloader reserves this range; omitting it causes SError.
    if not any(e['address'] <= 0x5f800000 and
               e['address'] + e['size'] >= 0x60000000 for e in entries):
        entries.append(dict(address=0x5f800000, size=0x800000))
    if entry_audit:
        tree.set_property('m6,entry-state', [0x554e5244, 0, 0, 0, 0], '/chosen')
    tree.set_property('bootargs', bootargs, '/chosen', create=False)
    tree.set_property('linux,initrd-start', [0, RAMDISK_DESTINATION], '/chosen', create=False)
    tree.set_property('linux,initrd-end', [0, RAMDISK_DESTINATION + len(ramdisk)],
                      '/chosen', create=False)
    patched = tree.to_dtb(version=17, last_comp_version=16,
                          boot_cpuid_phys=tree.header.boot_cpuid_phys)
    entry_setup = 'msr daifset, #0xf'
    entry_record = ''
    entry_literal = ''
    entry_offset = 0
    if entry_audit:
        marker = b'UNRD' + bytes(16)
        if patched.count(marker) != 1:
            raise ValueError('entry-state placeholder is not unique')
        entry_offset = patched.index(marker)
        entry_setup = '''mrs x11, daif
        msr daifset, #0xf
        mrs x10, CurrentEL
        mrs x12, sctlr_el1
        mov x13, xzr
        cmp x10, #8
        b.ne entry_not_el2
        mrs x13, sctlr_el2
    entry_not_el2: nop'''
        entry_record = '''ldr x4, entry_state_destination
        rev w14, w10
        str w14, [x4, #4]
        rev w14, w11
        str w14, [x4, #8]
        rev w14, w12
        str w14, [x4, #12]
        rev w14, w13
        str w14, [x4, #16]
        dsb sy
        mov w14, #0x4553
        movk w14, #0x4d36, lsl #16
        rev w14, w14
        str w14, [x4]'''
        entry_literal = f'entry_state_destination: .quad {DTB_DESTINATION + entry_offset}'
    padded = lambda data: data + bytes(-len(data) % 8)
    kp, rp, dp = padded(kernel), padded(ramdisk), padded(patched)
    dtb_offset = KERNEL_OFFSET + len(kp)
    total = dtb_offset + len(dp)
    if (BASE + total >= RAMDISK_SOURCE or
            KERNEL_ENTRY + len(kp) >= RAMDISK_SOURCE or
            RAMDISK_DESTINATION + len(rp) >= 0x46000000 or
            len(dp) > 0x00100000):
        raise ValueError('RAM adapter buffers overlap or exceed stock boot bounds')
    assembly = f'''
        {entry_setup}
        ldr x4, dtb_source
        ldr x5, dtb_destination
        ldr x6, dtb_words
    copy_dtb:
        ldr x7, [x4], #8
        str x7, [x5], #8
        subs x6, x6, #1
        b.ne copy_dtb
        {entry_record}
        ldr x4, ramdisk_source_end
        ldr x5, ramdisk_destination_end
        ldr x6, ramdisk_words
    copy_ramdisk:
        ldr x7, [x4, #-8]!
        str x7, [x5, #-8]!
        subs x6, x6, #1
        b.ne copy_ramdisk
        ldr x4, kernel_source_end
        ldr x5, kernel_destination_end
        ldr x6, kernel_words
    copy_kernel_backwards:
        ldr x7, [x4, #-8]!
        str x7, [x5, #-8]!
        subs x6, x6, #1
        b.ne copy_kernel_backwards
        dsb sy
        ic iallu
        dsb sy
        isb
        mov x1, xzr
        mov x2, xzr
        mov x3, xzr
        ldr x0, dtb_destination
        ldr x4, kernel_entry
        br x4
        .align 3
    dtb_source: .quad {BASE + dtb_offset}
    dtb_destination: .quad {DTB_DESTINATION}
    dtb_words: .quad {len(dp) // 8}
    ramdisk_source_end: .quad {RAMDISK_SOURCE + len(rp)}
    ramdisk_destination_end: .quad {RAMDISK_DESTINATION + len(rp)}
    ramdisk_words: .quad {len(rp) // 8}
    kernel_source_end: .quad {BASE + KERNEL_OFFSET + len(kp)}
    kernel_destination_end: .quad {KERNEL_ENTRY + len(kp)}
    kernel_words: .quad {len(kp) // 8}
    kernel_entry: .quad {KERNEL_ENTRY}
    {entry_literal}
    '''
    code, _ = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN).asm(
        assembly, addr=BASE + 64, as_bytes=True)
    if not code or len(code) > KERNEL_OFFSET - 64:
        raise ValueError('adapter code does not fit protected entry area')
    prefix = bytearray(KERNEL_OFFSET)
    struct.pack_into('<I', prefix, 0, 0x14000000 | (64 // 4))
    struct.pack_into('<III', prefix, 36, 0x016f2818, 0, total)
    prefix[64:64 + len(code)] = code
    payload = bytes(prefix) + kp + dp
    layout = dict(adapter_base=BASE, kernel_source=BASE + KERNEL_OFFSET,
                  kernel_destination=KERNEL_ENTRY, kernel_copy_bytes=len(kp),
                  ramdisk_source=RAMDISK_SOURCE, ramdisk_destination=RAMDISK_DESTINATION,
                  ramdisk_copy_bytes=len(rp), dtb_source=BASE + dtb_offset,
                  dtb_destination=DTB_DESTINATION, dtb_copy_bytes=len(dp),
                  kernel_entry=KERNEL_ENTRY, instruction_bytes=len(code))
    if entry_audit:
        layout['entry_state_offset'] = entry_offset
    # Dedicated transport: the stock-Image packer deliberately rejects adapters.
    identity = hashlib.sha1()
    for part in (payload, rp, b''):
        identity.update(part)
        identity.update(struct.pack('<I', len(part)))
    header = struct.pack('<8s10I16s512s32s', b'ANDROID!',
        len(payload), KERNEL_ENTRY, len(rp), RAMDISK_DESTINATION,
        0, DTB_DESTINATION, 0x40000100, 2048, 0, 0,
        b'm6-linux-ramdiag', cmdline, identity.digest() + bytes(12))
    # Stock layout: header, then payload padded to a page, then the ramdisk padded to a page.
    pagepad = lambda data: data + bytes(-len(data) % 2048)
    image = pagepad(header) + pagepad(payload) + pagepad(rp)
    return dict(image=image, payload=payload, ramdisk_padded=rp, dtb=patched,
                assembly=assembly, code=code, layout=layout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('input-dir', 'stock-cmdline-file', 'output-dir'):
        parser.add_argument('--' + name, required=True, type=pathlib.Path)
    args = parser.parse_args()
    source = args.input_dir
    receipt = json.loads((source / 'manifest.json').read_text())
    kernel = (source / 'stock/kernel').read_bytes()
    dtb = (source / 'stock/dtb').read_bytes()
    ramdisk = (source / 'initramfs.cpio.gz').read_bytes()
    digest = lambda data: hashlib.sha256(data).hexdigest()
    assert digest(kernel) == receipt['stock_components']['kernel']['sha256']
    assert digest(dtb) == receipt['stock_components']['dtb']['sha256']
    assert digest(ramdisk) == receipt['artifacts']['initramfs.cpio.gz']['sha256']
    cmdline = args.stock_cmdline_file.read_text().removesuffix('\n')
    bundle = build_adapter(kernel, ramdisk, dtb, cmdline)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    artifacts = {'boot-linux-ram-adapter.img': bundle['image'],
                 'ram-adapter-payload.bin': bundle['payload'],
                 'ram-adapter-code.bin': bundle['code'],
                 'dtb-ram-adapter.dtb': bundle['dtb'],
                 'ram-adapter.S': bundle['assembly'].encode()}
    for name, data in artifacts.items():
        (args.output_dir / name).write_bytes(data)
    report = dict(policy='RAM-only diagnostic; never flash',
                  bootloader_sha256=digest((source / 'stock/bootloader').read_bytes()),
                  source_kernel_sha256=digest(kernel), source_dtb_sha256=digest(dtb),
                  initramfs_sha256=digest(ramdisk), layout=bundle['layout'],
                  bootargs=cmdline + DIAGNOSTIC_ARGS,
                  artifacts={name:dict(bytes=len(data), sha256=digest(data))
                             for name, data in artifacts.items()},
                  emulator_verified=False, device_boot_verified=False)
    (args.output_dir / 'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
