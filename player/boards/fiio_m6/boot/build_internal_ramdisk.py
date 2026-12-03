#!/usr/bin/env python3
"""Build the M6 bootstrap ramdisk (the piece that must fit the 5 MiB ramdisk
partition) and the CompasOS rootfs archive that bootstraps it from eMMC.

The bootstrap is a stock-format uImage holding BusyBox, musl, `/init` and a
byte-identical copy of the backed-up device init as `/stock-init` (the device
backup may be Magisk-patched, not pristine vendor init). `/init` mounts
the ext4 carrier read-only, verifies the pinned digest of
`compasos/rootfs.cpio.gz`, then enters the CompasOS root. The static carrier
variant and its pre-handoff Android-restore helper have RAM hardware acceptance,
not permanent-install or all-functions acceptance. The diagnostic variant never
opens a carrier and only enters a tmpfs PID-1 probe (or explicitly restores Android).

This tool never writes a device or an internal filesystem.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import stat
import struct
import zlib

from build_initramfs import (ROOTFS_SHA256, make_uimage, pack_newc, read_newc, read_uimage,
                             tar_entries)

HERE = Path(__file__).resolve().parent
LIMIT = 5242880  # p28 partition bytes; the stock image and its template are this long


def validate_static_arm32_init(payload):
    if (len(payload) < 52 or payload[:6] != b'\x7fELF\x01\x01' or
            struct.unpack_from('<H', payload, 18)[0] != 40):
        raise ValueError('bootstrap init must be ARM32 little-endian ELF')
    phoff = struct.unpack_from('<I', payload, 28)[0]
    phsize, phnum = struct.unpack_from('<HH', payload, 42)
    if (phsize != 32 or not phnum or phoff < 52 or phoff + phsize * phnum > len(payload) or
            any(struct.unpack_from('<I', payload, phoff + i * phsize)[0] == 3 for i in range(phnum))):
        raise ValueError('bootstrap init must have valid static ELF program headers')


def build_bootstrap(baseline, stock_partition, rootfs_sha256, *, diagnostic_init=None, carrier_init=None,
                    android_fallback_init=None):
    if diagnostic_init is not None and carrier_init is not None:
        raise ValueError('diagnostic and carrier inits are separate variants')
    if android_fallback_init is not None and carrier_init is None:
        raise ValueError('Android fallback helper requires the carrier init')
    for payload in (diagnostic_init, carrier_init, android_fallback_init):
        if payload is not None:
            validate_static_arm32_init(payload)
    # The stock image is padded with vendor bytes after its single gzip member;
    # the member ends at EOF and those bytes are not part of the archive.
    padded = stock_partition[64:]
    try:
        cached = zlib.decompressobj(16 + zlib.MAX_WBITS)
        cached.decompress(padded)
        if not cached.eof:
            raise ValueError('stock ramdisk gzip member is truncated')
        fallback = padded[:len(padded) - len(cached.unused_data)]
    except zlib.error as error:
        raise ValueError('stock ramdisk payload is not a gzip member') from error
    stock_entries = read_newc(gzip.decompress(fallback))
    if 'init' not in stock_entries or len(rootfs_sha256) != 64:
        raise ValueError('missing stock init or rootfs digest')
    entries = {name: dict(baseline[name]) for name in ('bin/busybox', 'lib/libc.so', 'lib/ld-musl-armhf.so.1')}
    for name in ('bin', 'lib', 'dev', 'etc', 'proc', 'sys', 'mnt', 'newroot'):
        entries[name] = dict(mode=stat.S_IFDIR | 0o755, data=b'')
    for name in ('sh', 'mount', 'umount', 'mkdir', 'cat', 'sha256sum', 'gzip', 'cpio',
                 'switch_root', 'test', 'echo'):
        entries['bin/' + name] = dict(mode=stat.S_IFLNK | 0o777, data=b'busybox')
    entries['dev/console'] = dict(mode=stat.S_IFCHR | 0o600, data=b'', major=5, minor=1)
    if carrier_init is not None:
        entries['init'] = dict(mode=stat.S_IFREG | 0o755, data=carrier_init)
        entries['dev/kmsg'] = dict(mode=stat.S_IFCHR | 0o600, data=b'', major=1, minor=11)
        for name in ('sha256sum', 'gzip', 'cpio', 'umount', 'pause', 'sleep'):
            entries['bin/' + name] = dict(mode=stat.S_IFLNK | 0o777, data=b'busybox')
    else:
        entries['init'] = dict(mode=stat.S_IFREG | 0o755, data=(HERE / 'm6-bootstrap-init.sh').read_bytes())
    if diagnostic_init is not None:
        entries['init']['data'] = diagnostic_init
        entries['bin/cp'] = dict(mode=stat.S_IFLNK | 0o777, data=b'busybox')
        entries['dev/kmsg'] = dict(mode=stat.S_IFCHR | 0o600, data=b'', major=1, minor=11)
    if android_fallback_init is not None:
        entries['android-init'] = dict(mode=stat.S_IFREG | 0o755, data=android_fallback_init)
    entries['stock-init'] = stock_entries['init']
    entries['stock.cpio.gz'] = dict(mode=stat.S_IFREG | 0o600, data=fallback)
    entries['etc/rootfs.sha256'] = dict(mode=stat.S_IFREG | 0o644,
        data=(rootfs_sha256 + '  /mnt/compasos/rootfs.cpio.gz\n').encode())
    compressed = gzip.compress(pack_newc(entries), compresslevel=9, mtime=0)
    image = make_uimage(compressed, stock_partition)
    if len(image) > LIMIT:
        raise ValueError('bootstrap exceeds the actual ramdisk partition')
    decoded = read_newc(gzip.decompress(compressed))
    assert decoded['stock.cpio.gz']['data'] == fallback
    assert decoded['stock-init']['data'] == stock_entries['init']['data']
    assert decoded['init']['data'] == entries['init']['data']
    return compressed, image


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-rootfs', type=Path, required=True)
    p.add_argument('--stock-ramdisk', type=Path, required=True)
    p.add_argument('--compas-rootfs', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--diagnostic-init', type=Path, help='static ARM32 m6-bootstrap-diag binary; no carrier access')
    p.add_argument('--carrier-init', type=Path, help='bounded static ARM32 carrier handoff; RAM-only, not an installer')
    p.add_argument('--android-fallback-init', type=Path, help='static ARM32 Android-restore helper for carrier errors')
    a = p.parse_args()
    if hashlib.sha256(a.base_rootfs.read_bytes()).hexdigest() != ROOTFS_SHA256:
        raise ValueError('base rootfs differs from the pinned build')
    compas = a.compas_rootfs.read_bytes()
    if compas[:2] != b'\x1f\x8b' or 'sbin/init' not in read_newc(gzip.decompress(compas)):
        raise ValueError('CompasOS rootfs is not a gzip cpio with /sbin/init')
    digest = hashlib.sha256(compas).hexdigest()
    compressed, uimage = build_bootstrap(tar_entries(a.base_rootfs), a.stock_ramdisk.read_bytes(), digest,
        diagnostic_init=a.diagnostic_init.read_bytes() if a.diagnostic_init else None,
        carrier_init=a.carrier_init.read_bytes() if a.carrier_init else None,
        android_fallback_init=a.android_fallback_init.read_bytes() if a.android_fallback_init else None)
    a.output.mkdir(parents=True, exist_ok=False)
    artifacts = {'bootstrap.cpio.gz': compressed, 'ramdisk-bootstrap.uimg': uimage,
                 'compasos/rootfs.cpio.gz': compas,
                 'compasos/rootfs.cpio.gz.sha256': (digest + '  rootfs.cpio.gz\n').encode()}
    for name, data in artifacts.items():
        (a.output / name).parent.mkdir(parents=True, exist_ok=True)
        (a.output / name).write_bytes(data)
    report = {'partition_limit': LIMIT, 'fits_partition': len(uimage) <= LIMIT,
        'diagnostic_only': a.diagnostic_init is not None, 'carrier_handoff_init': a.carrier_init is not None,
        'android_fallback_helper': a.android_fallback_init is not None,
        'hardware_accepted': False,
        'partition_writes': False, 'rootfs_sha256': digest, 'rootfs_bytes': len(compas),
        'carrier': 'ext4 partition holding compasos/rootfs.cpio.gz',
        'artifacts': {n: {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()} for n, b in artifacts.items()}}
    (a.output / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
