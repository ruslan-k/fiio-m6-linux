#!/usr/bin/env python3
"""Exercise the image's rootfs/Dropbear on M6 without starting its boot scripts."""
import gzip
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import shlex
import stat
import subprocess
import tarfile
import time

BASE = pathlib.Path(__file__).resolve().parents[4]
SOURCE = pathlib.Path(__file__).with_name('build_initramfs.py')
OUT = BASE / 'boot-output'
ROOT = '/data/local/tmp/m6-linux-rootfs-smoke'
ADB = ['adb', '-s', '0000048df47627d4']
PORT = 12225
LOCAL = 22325


def adb(args, timeout=30):
    p = subprocess.run(ADB + args, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f'ADB failed rc={p.returncode}: {p.stdout} {p.stderr}')
    return p.stdout


def root(command, timeout=30):
    return adb(['shell', 'su -c ' + shlex.quote(command)], timeout)


spec = importlib.util.spec_from_file_location('m6boot', SOURCE)
assert spec is not None and spec.loader is not None
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
entries = m.read_newc(gzip.decompress((OUT / 'initramfs.cpio.gz').read_bytes()))
archive = OUT / 'rootfs-smoke.tar'
with tarfile.open(archive, 'w') as tar:
    for name, e in entries.items():
        t = tarfile.TarInfo(name)
        mode = e['mode']
        t.mode = mode & 0o777
        t.uid = t.gid = t.mtime = 0
        if stat.S_ISDIR(mode):
            t.type = tarfile.DIRTYPE
        elif stat.S_ISLNK(mode):
            t.type = tarfile.SYMTYPE
            t.linkname = e['data'].decode()
        elif stat.S_ISCHR(mode):
            t.type = tarfile.CHRTYPE
            t.devmajor, t.devminor = e['major'], e['minor']
        elif stat.S_ISREG(mode):
            t.type = tarfile.REGTYPE
            t.size = len(e['data'])
        else:
            raise RuntimeError('unexpected image member type')
        tar.addfile(t, io.BytesIO(e['data']) if t.isreg() else None)
report = {'test_type': 'hosted_rootfs_compatibility_not_boot', 'image_sha256':
          hashlib.sha256((OUT/'initramfs.cpio.gz').read_bytes()).hexdigest()}
forwarded = False
started = False
pid = None
try:
    before = root('getprop init.svc.surfaceflinger; getprop init.svc.zygote; cat /proc/uptime')
    report['android_before'] = before.strip()
    assert before.splitlines()[:2] == ['running', 'running']
    absent = root('if test -e '+ROOT+'; then echo EXISTS; else echo ABSENT; fi').strip()
    if absent == 'ABSENT':
        adb(['push', str(archive), '/data/local/tmp/m6-linux-rootfs-smoke.tar'])
        root('mkdir '+ROOT+'; chmod 700 '+ROOT+'; tar -xf /data/local/tmp/m6-linux-rootfs-smoke.tar -C '+ROOT)
    else:
        identity = root('cat '+ROOT+'/etc/m6-boot-id')
        if identity.encode() != entries['etc/m6-boot-id']['data']:
            raise RuntimeError('existing staging path has a different identity')
        if root('if test -f '+ROOT+'/run/smoke.pid; then echo LIVE_PIDFILE; fi').strip():
            raise RuntimeError('existing smoke pid file requires inspection')
    checked = root('/system/bin/chroot '+ROOT+' /bin/busybox sha256sum /usr/sbin/dropbear /bin/busybox /lib/libc.so')
    for name in ('usr/sbin/dropbear', 'bin/busybox', 'lib/libc.so'):
        assert hashlib.sha256(entries[name]['data']).hexdigest() in checked
    report['deployed_hashes'] = checked.strip()
    report['busybox'] = root('/system/bin/chroot '+ROOT+' /bin/busybox uname -r').strip()
    # No init scripts, USB gadget operations, display actions, or storage mounts.
    command = ('/system/bin/chroot '+ROOT+' /usr/sbin/dropbear -F -E -R -s -j -k '
               '-p 127.0.0.1:'+str(PORT)+' -P /run/smoke.pid '
               '</dev/null >'+ROOT+'/run/dropbear.log 2>&1 &')
    root(command)
    started = True
    for _ in range(20):
        pid_text = root('if test -f '+ROOT+'/run/smoke.pid; then cat '+ROOT+'/run/smoke.pid; fi').strip()
        if pid_text.isdigit():
            pid = int(pid_text)
            break
        time.sleep(.2)
    if not pid:
        raise RuntimeError('no smoke Dropbear pid: '+root('cat '+ROOT+'/run/dropbear.log'))
    expected = ROOT+'/usr/sbin/dropbear'
    assert root('readlink /proc/'+str(pid)+'/exe').strip() == expected
    adb(['forward', '--no-rebind', 'tcp:'+str(LOCAL), 'tcp:'+str(PORT)])
    forwarded = True
    # -R creates an ephemeral host key on first connection, even without auth.
    first = subprocess.run(['ssh', '-T', '-p', str(LOCAL), '-o', 'BatchMode=yes',
              '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile=/dev/null',
              '-o', 'ConnectTimeout=5', 'root@127.0.0.1', 'true'], capture_output=True, text=True, timeout=10)
    keys = root('ls '+ROOT+'/etc/dropbear').splitlines()
    public = None
    for key in keys:
        if re.fullmatch(r'dropbear_\w+_host_key', key):
            text = root('/system/bin/chroot '+ROOT+' /usr/bin/dropbearkey -y -f /etc/dropbear/'+key)
            public = next((line for line in text.splitlines() if line.startswith('ssh-ed25519 ')), None)
            if public:
                break
    if public is None:
        raise RuntimeError('could not independently read ephemeral public host key')
    known = OUT / 'smoke-known-hosts'
    known.write_text('[127.0.0.1]:'+str(LOCAL)+' '+public+'\n')
    cmd = ['ssh', '-T', '-i', str(pathlib.Path.home()/'.ssh/m6_buildroot'),
           '-p', str(LOCAL), '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
           '-o', 'ControlMaster=no', '-o', 'ControlPath=none', '-o', 'ConnectTimeout=8',
           '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile='+str(known),
           'root@127.0.0.1', 'echo M6_IMAGE_ROOTFS_SSH_OK; id; /bin/busybox uname -r; cat /etc/m6-boot-id']
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    report['ssh_rc'], report['ssh_stdout'], report['ssh_stderr'] = p.returncode, p.stdout, p.stderr
    report['dropbear_log'] = root('cat '+ROOT+'/run/dropbear.log')
    if p.returncode or 'M6_IMAGE_ROOTFS_SSH_OK' not in p.stdout:
        raise RuntimeError('image SSH authentication/execution failed: '+p.stdout+' '+p.stderr+' '+report['dropbear_log'])
    report['result'] = 'PASS'
finally:
    if pid is not None:
        actual = root('readlink /proc/'+str(pid)+'/exe 2>/dev/null; true').strip()
        if actual == ROOT+'/usr/sbin/dropbear':
            root('kill -TERM '+str(pid))
            time.sleep(.5)
        report['smoke_listener_after_cleanup'] = root('readlink /proc/'+str(pid)+'/exe 2>/dev/null; true').strip()
    if forwarded:
        adb(['forward', '--remove', 'tcp:'+str(LOCAL)])
    report['android_after'] = root('getprop init.svc.surfaceflinger; getprop init.svc.zygote; cat /proc/uptime').strip()
    report['boot_scripts_executed'] = False
    report['usb_gadget_changed'] = False
    remaining = root('for f in /proc/[0-9]*/exe; do e=$(readlink "$f" 2>/dev/null); case "$e" in '+ROOT+'/*) echo "$f:$e";; esac; done').strip()
    report['remaining_test_processes'] = remaining
    if not remaining and root('cat '+ROOT+'/etc/m6-boot-id 2>/dev/null; true').encode() == entries['etc/m6-boot-id']['data']:
        root('rm -rf '+ROOT+'; rm -f /data/local/tmp/m6-linux-rootfs-smoke.tar')
        report['temporary_files_removed'] = root('if test ! -e '+ROOT+' && test ! -e /data/local/tmp/m6-linux-rootfs-smoke.tar; then echo REMOVED; fi').strip() == 'REMOVED'
    (OUT/'hosted-rootfs-smoke.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
