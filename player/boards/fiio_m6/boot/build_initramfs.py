#!/usr/bin/env python3
"""Build an M6 RAM-only Linux prototype; contains no device-write operations."""
import argparse
import base64
import gzip
import hashlib
import json
import pathlib
import stat
import struct
import sys
import tarfile
import zipfile
import zlib

HERE = pathlib.Path(__file__).resolve().parent
OTA_SHA256 = '18aade002af1f2822c27fa3d55a76b980e628a864aceb0ada4c52b8977fece9c'
ROOTFS_SHA256 = 'c43495b8d4d77a1d14669123a94cf441ab4b03b76b3a55346d29042d377565f1'

sys.path.insert(0, str(HERE))
from m6_system_overlay import load_stock_hcf  # noqa: E402



def sha256(data):
    return hashlib.sha256(data).hexdigest()


def validate_adb_public_key(data):
    line = data.strip()
    if not line or len(line.splitlines()) != 1 or b'\x00' in line:
        raise ValueError('expected one Android ADB public-key line')
    try:
        packet = base64.b64decode(line.split()[0], validate=True)
    except ValueError as error:
        raise ValueError('invalid Android ADB public-key encoding') from error
    # Android RSAPublicKey wire record, not OpenSSH or PEM private-key data.
    if (len(packet) != 524 or struct.unpack_from('<I', packet)[0] != 64 or
            struct.unpack_from('<I', packet, 520)[0] != 65537):
        raise ValueError('expected a 2048-bit Android ADB public key')
    return line + b'\n'


def usb_firmware_overlay(root):
    files = {}
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root).as_posix()
        checked_path(relative)
        if path.is_symlink():
            raise ValueError('firmware overlay must not contain symlinks')
        if path.is_dir():
            continue
        if relative == 'mx140/conf/wlan/wlan.hcf':
            # mgt.c adds wlan/ and mx140_file_request_conf adds variant/conf/.
            load_stock_hcf(path)
        if relative != 'mx140.bin' and not relative.startswith('mx140/'):
            raise ValueError('only production mx140 firmware is permitted, not credentials')
        files['system/etc/wifi/' + relative] = path.read_bytes()
    if 'system/etc/wifi/mx140.bin' not in files:
        raise ValueError('production mx140.bin clock firmware missing')
    return files


def wifi_runtime_overlay(root):
    """Allow only local ARM ELF executables/libraries, never saved profiles."""
    files = {}
    for path in sorted(root.iterdir()):
        name = path.name
        if (path.is_symlink() or not path.is_file() or
                not (name in ('wpa_supplicant', 'ld.so', 'wpa-command', 'wpa-monitor') or
                     (name.startswith('lib') and name.endswith('.so')))):
            raise ValueError('Wi-Fi runtime accepts only binaries, never profiles/credentials')
        data = path.read_bytes()
        if (len(data) < 52 or len(data) > 8*1024*1024 or
                data[:6] != b'\x7fELF\x01\x01' or
                struct.unpack_from('<H', data, 18)[0] != 40):
            raise ValueError('Wi-Fi runtime must contain ARM32 little-endian ELF')
        files['opt/m6-wpa/' + name] = data
    for required in ('wpa_supplicant', 'ld.so', 'libc.so'):
        if 'opt/m6-wpa/' + required not in files:
            raise ValueError('Wi-Fi runtime missing ' + required)
    return files


def checked_path(name):
    if not name or name.startswith('/') or '\x00' in name:
        raise ValueError('unsafe archive path: ' + repr(name))
    p = pathlib.PurePosixPath(name)
    if '..' in p.parts or str(p) != name:
        raise ValueError('unsafe archive path: ' + repr(name))
    return name


def pack_newc(entries):
    result = bytearray()
    for ino, name in enumerate([*sorted(entries), 'TRAILER!!!'], 1):
        if name == 'TRAILER!!!':
            e = {'mode': 0, 'data': b''}
        else:
            checked_path(name)
            e = entries[name]
        data = e.get('data', b'')
        encoded = name.encode() + b'\0'
        fields = (ino, e['mode'], 0, 0, 1, 0, len(data), 0, 0,
                  e.get('major', 0), e.get('minor', 0), len(encoded), 0)
        result += b'070701' + ''.join(f'{x:08x}' for x in fields).encode() + encoded
        result += b'\0' * (-len(result) % 4)
        result += data
        result += b'\0' * (-len(result) % 4)
    return bytes(result)


def read_newc(data):
    result = {}
    pos = 0
    while pos + 110 <= len(data):
        if data[pos:pos+6] not in (b'070701', b'070702'):
            raise ValueError('bad newc magic')
        try:
            f = [int(data[pos+6+i*8:pos+14+i*8], 16) for i in range(13)]
        except ValueError as error:
            raise ValueError('bad newc header') from error
        if f[11] < 1:
            raise ValueError('empty newc name')
        start = pos + 110
        end = start + f[11]
        if end > len(data) or data[end-1] != 0:
            raise ValueError('truncated newc name')
        name = data[start:end-1].decode()
        start = (end + 3) & ~3
        if start + f[6] > len(data):
            raise ValueError('truncated newc data')
        body = data[start:start+f[6]]
        pos = (start + f[6] + 3) & ~3
        if name == 'TRAILER!!!':
            return result
        if name in ('.', './'):
            continue
        name = name.removeprefix('./')
        checked_path(name)
        if name in result:
            raise ValueError('duplicate newc path: ' + name)
        result[name] = dict(mode=f[1], uid=f[2], gid=f[3], mtime=f[5], data=body,
                            major=f[9], minor=f[10])
    raise ValueError('newc trailer missing')


def read_uimage(image):
    """Header fields plus the payload bytes the header actually describes.

    The vendor header is not stock U-Boot: offset 4 is a CRC32 of the 64-byte
    header with its own field zeroed, offset 24 is CRC32 of the gzip member at
    offset 64, and offset 8 is an opaque per-build value that matches nothing
    we can compute. `size` at offset 12 is NOT the payload length (p28 stores
    0x24a696 for a 0x4fffc0-byte payload), so the payload ends where the gzip
    member ends and the rest is a vendor trailer.
    """
    if len(image) < 64:
        raise ValueError('short uImage')
    f = struct.unpack('>7I4B32s', image[:64])
    header = bytearray(image[:64])
    header[4:8] = b'\0' * 4
    if f[0] != 0x27051956 or zlib.crc32(header) & 0xffffffff != f[1]:
        raise ValueError('bad uImage magic or header CRC')
    if f[7:10] != (5, 22, 3):
        raise ValueError('not an M6 Linux/ARM64/ramdisk uImage')
    if not image.startswith(b'\x1f\x8b', 64):
        raise ValueError('ramdisk payload is not gzip')
    inflate = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        inflate.decompress(image[64:])
    except zlib.error as error:
        raise ValueError('ramdisk payload does not inflate') from error
    if not inflate.eof:
        raise ValueError('short uImage: gzip member is truncated')
    data = image[64:len(image) - len(inflate.unused_data)]
    if zlib.crc32(data) & 0xffffffff != f[6]:
        raise ValueError('payload CRC mismatch')
    return dict(size=len(data), load=f[4], entry=f[5], os=f[7], arch=f[8],
                image_type=f[9], compression=f[10]), data


def make_uimage(payload, template):
    """Wrap a gzip payload in the vendor header of `template`.

    Every word of the stock header is preserved except the two the format
    actually defines: offset 4 (header CRC32) and offset 24 (CRC32 of the gzip
    member). Offset 12 is a vendor length-like value the loader does not use for
    the payload boundary, so the stock value is kept; the image is padded to the
    template length with zeros, which is what the stock trailer holds past the
    member (p28: 2,840,810 zero bytes).
    """
    if len(template) < 64:
        raise ValueError('short uImage template')
    f = list(struct.unpack('>7I4B32s', template[:64]))
    if f[0] != 0x27051956 or f[7:10] != [5, 22, 3]:
        raise ValueError('not an M6 Linux/ARM64/ramdisk template')
    if not payload.startswith(b'\x1f\x8b') or len(template) < 64 + len(payload):
        raise ValueError('payload must be a gzip member that fits the stock image')
    f[6] = zlib.crc32(payload) & 0xffffffff
    f[1] = 0
    f[1] = zlib.crc32(struct.pack('>7I4B32s', *f)) & 0xffffffff
    image = struct.pack('>7I4B32s', *f) + payload
    return image + bytes(len(template) - len(image))


def make_android_boot(kernel, ramdisk, dtb):
    if len(kernel) < 64 or kernel[56:60] != b'ARM\x64':
        raise ValueError('not a stock ARM64 Image')
    if not ramdisk.startswith(b'\x1f\x8b'):
        raise ValueError('Android ramdisk field must be raw gzip, not legacy uImage')
    if len(dtb) < 8 or dtb[:4] != b'\xd0\x0d\xfe\xed' or struct.unpack('>I', dtb[4:8])[0] != len(dtb):
        raise ValueError('not a complete stock DTB')
    page = 2048
    digest = hashlib.sha1()
    for part in (kernel, ramdisk, dtb):
        digest.update(part)
        digest.update(struct.pack('<I', len(part)))
    command = b'rdinit=/init m6.boot=ramdiag panic=10'
    header = (b'ANDROID!' + struct.pack('<10I', len(kernel), 0x40080000,
              len(ramdisk), 0x42000000, len(dtb), 0x48000000, 0x40000100,
              page, 0, 0) + b'm6-linux-ramdiag'.ljust(16, b'\0') +
              command.ljust(512, b'\0') + digest.digest().ljust(32, b'\0'))
    result = bytearray(header.ljust(page, b'\0'))
    for part in (kernel, ramdisk, dtb):
        result += part
        result += b'\0' * (-len(result) % page)
    return bytes(result)


def manifest_sections(data):
    sections = []
    for block in data.decode('utf-8').replace('\r\n', '\n').split('\n\n'):
        fields = {}
        current = None
        for line in block.splitlines():
            if line.startswith(' ') and current:
                fields[current] += line[1:]
            elif ': ' in line:
                current, value = line.split(': ', 1)
                fields[current] = value
        if fields:
            sections.append(fields)
    return sections


def verify_signed_sf(rsa, sf, trusted_pems):
    # Fedora rejects legacy SHA-1 signatures system-wide. Verify this historical
    # format with the installed Python crypto backend; do not change OS policy.
    from cryptography import x509
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa as rsa_keys
    from cryptography.hazmat.primitives.serialization import pkcs7
    from pyasn1.codec.der.decoder import decode
    from pyasn1_modules import rfc2315
    certs = pkcs7.load_der_pkcs7_certificates(rsa)
    if len(certs) != 1:
        raise ValueError('expected one stock OTA signing certificate')
    cert = certs[0]
    signer = cert.public_bytes(serialization.Encoding.DER)
    trusted = [x509.load_pem_x509_certificate(c).public_bytes(serialization.Encoding.DER)
               for c in trusted_pems]
    if signer not in trusted:
        raise ValueError('OTA signing certificate differs from device trust store')
    outer, rest = decode(rsa, asn1Spec=rfc2315.ContentInfo())
    if rest or str(outer['contentType']) != '1.2.840.113549.1.7.2':
        raise ValueError('not a complete PKCS#7 SignedData record')
    signed, rest = decode(outer['content'].asOctets(), asn1Spec=rfc2315.SignedData())
    if rest or len(signed['signerInfos']) != 1:
        raise ValueError('unexpected PKCS#7 signer count')
    info = signed['signerInfos'][0]
    if (str(info['digestAlgorithm']['algorithm']) != '1.3.14.3.2.26' or
        str(info['digestEncryptionAlgorithm']['algorithm']) != '1.2.840.113549.1.1.1' or
        info['authenticatedAttributes'].hasValue()):
        raise ValueError('unsupported stock OTA signature shape')
    public_key = cert.public_key()
    if not isinstance(public_key, rsa_keys.RSAPublicKey):
        raise ValueError('stock OTA signer is not RSA')
    try:
        public_key.verify(info['encryptedDigest'].asOctets(), sf,
                          padding.PKCS1v15(), hashes.SHA1())
    except InvalidSignature as error:
        raise ValueError('OTA signed-manifest signature mismatch') from error
    return sha256(signer)


def audited_stock(ota, trusted_zip):
    data = ota.read_bytes()
    if sha256(data) != OTA_SHA256:
        raise ValueError('stock OTA SHA-256 differs from pinned official download')
    with zipfile.ZipFile(ota) as z, zipfile.ZipFile(trusted_zip) as trusted:
        sf, mf, rsa = (z.read(n) for n in ('META-INF/CERT.SF', 'META-INF/MANIFEST.MF', 'META-INF/CERT.RSA'))
        signer = verify_signed_sf(rsa, sf, [trusted.read(n) for n in trusted.namelist()])
        expected = manifest_sections(sf)[0]['SHA1-Digest-Manifest']
        if base64.b64encode(hashlib.sha1(mf).digest()).decode() != expected:
            raise ValueError('signed manifest digest mismatch')
        sections = {x['Name']: x for x in manifest_sections(mf) if 'Name' in x}
        selected = {}
        for name in ('kernel', 'dtb', 'ramdisk', 'recovery', 'bootloader'):
            payload = z.read(name)
            if base64.b64encode(hashlib.sha1(payload).digest()).decode() != sections[name]['SHA1-Digest']:
                raise ValueError('signed component digest mismatch: ' + name)
            selected[name] = payload
        return selected, signer


def tar_entries(path):
    result = {}
    with tarfile.open(path) as archive:
        for m in archive:
            name = m.name.removeprefix('./').rstrip('/')
            if not name:
                continue
            checked_path(name)
            if name in result:
                raise ValueError('duplicate tar path: ' + name)
            if m.isdir():
                result[name] = dict(mode=stat.S_IFDIR | 0o755, data=b'')
            elif m.issym():
                result[name] = dict(mode=stat.S_IFLNK | 0o777, data=m.linkname.encode())
            elif m.isfile():
                source = archive.extractfile(m)
                if source is None:
                    raise ValueError('missing tar file body')
                # Never carry setuid bits into the prototype.
                result[name] = dict(mode=stat.S_IFREG | (m.mode & 0o777), data=source.read())
            else:
                raise ValueError('unsupported tar member: ' + name)
    return result


def compas_runtime_overlay(baseline, root):
    """Bundle the existing hosted sandbox, never a privileged player process."""
    files = {}
    binaries = ('compas_player_target_fiio_m6', 'compas-m6-launch')
    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix()
        checked_path(name)
        if path.is_symlink():
            raise ValueError('Compas runtime must not contain symlinks')
        if path.is_dir():
            continue
        if not path.is_file() or not (name in binaries or name.startswith('usr/resource/')):
            raise ValueError('unexpected Compas runtime input: ' + name)
        data = path.read_bytes()
        if name in binaries and (len(data) < 52 or data[:6] != b'\x7fELF\x01\x01' or
                                 struct.unpack_from('<H', data, 18)[0] != 40):
            raise ValueError('Compas player and sandbox must be ARM32 ELF')
        files[name] = data
    if not all(name in files for name in binaries) or not any(
            name.startswith('usr/resource/fonts/') for name in files):
        raise ValueError('Compas runtime requires player, sandbox and fonts')
    prefix = 'data/local/br/'
    result = {prefix + name: dict(entry) for name, entry in baseline.items() if name != '.'}
    for name in ('dev', 'proc', 'sys', 'usr/data', 'usr/data/tmp'):
        result[prefix + name] = dict(mode=stat.S_IFDIR | 0o755, data=b'')
    for name, data in files.items():
        destination = ('usr/sbin/m6-compas-launch' if name == 'compas-m6-launch' else
                       prefix + ('opt/compas/' + name if name in binaries else name))
        result[destination] = dict(mode=stat.S_IFREG | (0o755 if name in binaries else 0o644), data=data)
    return result


def build(args):
    rootfs = args.rootfs.read_bytes()
    if sha256(rootfs) != ROOTFS_SHA256:
        raise ValueError('frozen Buildroot rootfs SHA-256 mismatch')
    stock, signer = audited_stock(args.ota, args.trusted_certs)
    # Kernel/DTB identity is stronger than a public Android test-key signature.
    for name in ('kernel', 'dtb'):
        backup = (args.backup_dir / (name + '.img')).read_bytes()
        if not backup.startswith(stock[name]):
            raise ValueError('OTA component differs from the running-device backup: ' + name)
    _, recovery = read_uimage(stock['recovery'])
    recovery = read_newc(gzip.decompress(recovery) if recovery.startswith(b'\x1f\x8b') else recovery)
    adbd = recovery['sbin/adbd']['data']
    if adbd[:6] != b'\x7fELF\x01\x01' or struct.unpack_from('<H', adbd, 18)[0] != 40:
        raise ValueError('recovery adbd is not ARM32 ELF')
    phoff = struct.unpack_from('<I', adbd, 28)[0]
    phentsize, phnum = struct.unpack_from('<HH', adbd, 42)
    if any(struct.unpack_from('<I', adbd, phoff+i*phentsize)[0] == 3 for i in range(phnum)):
        raise ValueError('recovery adbd needs an unbundled ELF interpreter')
    entries = tar_entries(args.rootfs)
    # Credentials and host keys from the old chroot must not ship in this image.
    for name in list(entries):
        if name.startswith(('etc/dropbear/', 'root/.ssh/', 'usr/data/')) or name in ('etc/shadow', 'etc/shadow-', 'etc/passwd-', 'etc/group-'):
            del entries[name]
    compas = compas_runtime_overlay(entries, args.compas_runtime_dir) if args.compas_runtime_dir else {}
    entries.update(compas)
    def regular(name, data, mode=0o644):
        entries[name] = dict(mode=stat.S_IFREG | mode, data=data)
    for directory in ('dev', 'dev/pts', 'dev/usb-ffs', 'proc', 'sys', 'run', 'tmp', 'root',
                      'root/.ssh', 'etc/dropbear', 'system', 'system/bin', 'usr/data', 'usr/data/tmp'):
        entries[directory] = dict(mode=stat.S_IFDIR | (0o700 if directory == 'root/.ssh' else 0o755), data=b'')
    entries['dev/console'] = dict(mode=stat.S_IFCHR | 0o600, data=b'', major=5, minor=1)
    entries['dev/null'] = dict(mode=stat.S_IFCHR | 0o666, data=b'', major=1, minor=3)
    entries['dev/zero'] = dict(mode=stat.S_IFCHR | 0o666, data=b'', major=1, minor=5)
    entries['dev/urandom'] = dict(mode=stat.S_IFCHR | 0o666, data=b'', major=1, minor=9)
    entries['dev/random'] = dict(mode=stat.S_IFCHR | 0o666, data=b'', major=1, minor=8)
    entries['init'] = dict(mode=stat.S_IFLNK | 0o777, data=b'/sbin/init')
    entries['system/bin/sh'] = dict(mode=stat.S_IFLNK | 0o777, data=b'/bin/busybox')
    inittab = (HERE / 'inittab').read_bytes()
    if compas:
        regular('etc/m6-compas.sh', (HERE / 'm6-compas.sh').read_bytes(), 0o755)
        inittab += b'::once:/etc/m6-compas.sh\n'
    regular('etc/inittab', inittab)
    for name in ('m6-early-boot.sh', 'm6-boot-guard.sh', 'm6-adbd.sh', 'm6-dropbear.sh', 'm6-hw-probe.sh', 'm6-wifi.sh'):
        regular('etc/' + name, (HERE / name).read_bytes(), 0o755)
    for name in ('adbd', 'dropbear'):
        entries['usr/sbin/m6-' + name] = dict(mode=stat.S_IFLNK | 0o777, data=('/etc/m6-' + name + '.sh').encode())
    regular('sbin/adbd', adbd, 0o755)
    regular('etc/passwd', b'root:x:0:0:root:/root:/bin/sh\nshell:x:2000:2000:adb shell:/tmp:/bin/sh\n')
    regular('etc/shadow', b'root:*:0:0:99999:7:::\nshell:*:0:0:99999:7:::\n', 0o600)
    regular('etc/group', b'root:x:0:\nshell:x:2000:\n')
    public = args.public_key.read_bytes().strip()
    if not public.startswith(b'ssh-ed25519 ') or b'PRIVATE KEY' in public or b'\n' in public:
        raise ValueError('expected exactly one Ed25519 public key, never a private key')
    regular('root/.ssh/authorized_keys', public + b'\n', 0o600)
    regular('adb_keys', validate_adb_public_key(args.adb_public_key.read_bytes()))
    firmware = usb_firmware_overlay(args.usb_firmware_dir) if args.usb_firmware_dir else {}
    for name, data in firmware.items():
        regular(name, data)
    runtime = wifi_runtime_overlay(args.wifi_runtime_dir) if args.wifi_runtime_dir else {}
    for name, data in runtime.items():
        regular(name, data, 0o755)
    regular('etc/m6-boot-id', b'M6_LINUX_RAM_BOOT stage=A bootloader-format-not-runtime-verified\n')
    regular('etc/fstab', b'# RAM-only prototype: internal storage must remain unmounted.\n')
    regular('etc/hostname', b'm6-linux-ramdiag\n')
    regular('etc/profile', b'export PATH=/bin:/sbin:/usr/bin:/usr/sbin\nexport HOME=/root\n')

    # Ensure all parent directory entries exist without relying on extraction order.
    for name in list(entries):
        for parent in pathlib.PurePosixPath(name).parents:
            if str(parent) != '.':
                entries.setdefault(str(parent), dict(mode=stat.S_IFDIR | 0o755, data=b''))
    cpio = pack_newc(entries)
    compressed = gzip.compress(cpio, compresslevel=9, mtime=0)
    legacy = make_uimage(compressed, stock['ramdisk'])
    image = make_android_boot(stock['kernel'], compressed, stock['dtb'])
    if image != make_android_boot(stock['kernel'], gzip.compress(pack_newc(entries), compresslevel=9, mtime=0), stock['dtb']):
        raise ValueError('reproducibility check failed')
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    artifacts = {'initramfs.cpio.gz': compressed, 'ramdisk-linux.uimg': legacy,
                 'boot-linux-android-v0.img': image}
    for name, data in artifacts.items():
        (out / name).write_bytes(data)
    (out / 'stock').mkdir(exist_ok=True)
    for name, data in stock.items():
        (out / 'stock' / name).write_bytes(data)
    report = dict(stage='offline_candidate_not_booted_not_flashable',
        kernel_unchanged=True, dtb_unchanged=True, partition_writes=False,
        stock_ota_sha256=OTA_SHA256, ota_signer_der_sha256=signer,
        trust_note='Android public test-key; matching live-backup kernel/DTB is required; not unique vendor authentication',
        rootfs_sha256=ROOTFS_SHA256, entries=len(entries), unpacked_cpio_bytes=len(cpio),
        ramdisk_partition_bytes=5*1024*1024, fits_ramdisk_partition=len(legacy)<=5*1024*1024,
        stock_components={name:dict(bytes=len(data),sha256=sha256(data)) for name,data in stock.items()},
        artifacts={name:dict(bytes=len(data),sha256=sha256(data)) for name,data in artifacts.items()},
        adb_public_key_sha256=sha256(entries['adb_keys']['data']),
        usb_clock_firmware={name:dict(bytes=len(data),sha256=sha256(data))
                            for name,data in firmware.items()},
        wifi_runtime={name:dict(bytes=len(data),sha256=sha256(data))
                      for name,data in runtime.items()},
        compas_bundled=bool(compas), gui_autostart=bool(compas),
        compas_runtime={name: dict(bytes=len(entry['data']), sha256=sha256(entry['data']))
                        for name, entry in compas.items() if stat.S_ISREG(entry['mode'])},
        transport='vendor static adbd + loopback-only key-authenticated Dropbear; runtime unverified',
        automatic_return='reboot after 120 s unless /run/m6-boot-accepted exists; runtime unverified')
    (out / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('ota', 'trusted-certs', 'rootfs', 'backup-dir', 'public-key', 'adb-public-key', 'output'):
        parser.add_argument('--' + name, type=pathlib.Path, required=True)
    parser.add_argument('--usb-firmware-dir', type=pathlib.Path)
    parser.add_argument('--wifi-runtime-dir', type=pathlib.Path)
    parser.add_argument('--compas-runtime-dir', type=pathlib.Path)
    args = parser.parse_args()
    build(args)


if __name__ == '__main__':
    main()
