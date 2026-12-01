# FiiO M6 Buildroot — working baseline (frozen 2026-11-30)

Do NOT rebuild unless the files below change.

rootfs:        m6-rootfs-20261130.tar  sha256 c43495b8d4d77a1d14669123a94cf441ab4b03b76b3a55346d29042d377565f1
defconfig:     m6_defconfig.working    sha256 1a48a4e45bd3d69954c62c08109a625effc2419ee8d47a37cf039e112dfd7c91
musl patch:    patches/musl/0001-arm-no-time64-syscalls.patch
                                sha256 8fecc928ec58e7afb9702cb6dc5776b065c5056d2a36446dc099a5d293073fd4
toolchain:     ~/m6-build/output/host/bin/arm-buildroot-linux-musleabihf-{gcc,objdump,nm,readelf}
               gcc 13.4.0, musl 1.2.5, headers 3.18.14, cortex-A53 EABIhf VFPv4 thumb2
device root:   /data/local/br  (chroot), Dropbear on :2222, key ~/.ssh/m6_buildroot
verified:      syscall 403 gone from dmesg, ssh pubkey, rsync sha match, alsa hw:0,0, evdev 0/1/2
