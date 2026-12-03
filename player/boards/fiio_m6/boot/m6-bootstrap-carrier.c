/* Bounded RAM-only carrier handoff with tested pre-handoff Android restore.
 * Not an installer: native startup and old-root reclamation remain open. */
#include <errno.h>
#include <fcntl.h>
#include <linux/reboot.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef BOOT_GUARD_SECONDS
#define BOOT_GUARD_SECONDS 120
#endif

/* Experimental native variant: NOT flash-approved. Recovery selection and
 * failure handling are not proven safe across pre-PID1 hangs. */
#if defined(M6_INSTALLED) && !defined(M6_UNSAFE_TEST_ONLY)
#error M6_INSTALLED is not flash-safe: no proven one-shot selector or pre-PID1 rollback
#endif
#if defined(M6_INSTALLED) || defined(M6_DISK_PROBE)
#define ROOT_DIR "/mnt/compasos/root"
/* Disk root is seeded separately; a mismatch must not delete user state. */
#define UNPACK_CMD \
    "export PATH=/bin; sha256sum -c /etc/rootfs.sha256 >/dev/null 2>&1 || exit 10; " \
    "[ -x " ROOT_DIR "/sbin/init ] || exit 11; " \
    "[ \"$(cat " ROOT_DIR "/.m6-seed)\" = \"$(cut -d' ' -f1 /etc/rootfs.sha256)\" ] || exit 12; " \
    "echo M6_DISKROOT_SEED_REUSED"
#else
#define UNPACK_CMD \
    "set -o pipefail; export PATH=/bin; " \
    "sha256sum -c /etc/rootfs.sha256 >/dev/null 2>&1 || exit 10; " \
    "cd /newroot && gzip -dc /mnt/compasos/rootfs.cpio.gz | cpio -idm --quiet"
#endif
static int logfd = STDOUT_FILENO;
#ifdef M6_DISK_PROBE
static int diskroot_stage;
#endif

static void mark(const char *message) {
    dprintf(logfd, logfd == 3 ? "<0>%s\n" : "%s\n", message);
#ifdef M6_DISK_PROBE
    const char *path = diskroot_stage == 2 ? "/.m6-diskprobe-49.log" :
                       diskroot_stage == 1 ? "/newroot/.m6-diskprobe-49.log" :
                       "/mnt/compasos/root/.m6-diskprobe-49.log";
    int fd = open(path, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600);
    if (fd >= 0) { dprintf(fd, "%s\n", message); fsync(fd); close(fd); }
#endif
}

#ifdef M6_INSTALLED
/* An installed image has no host and no Android to fall back on if it hangs. */
static void reboot_now(int cmd) {
    sync();
    syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2, cmd, NULL);
}

/* A boot selector armed in misc must never outlive a failed Linux boot: the
 * next reset has to reach Android, not this same broken image again. */
static void clear_boot_selector(void) {
    int fd = open("/dev/mmcblk0p3", O_WRONLY | O_CLOEXEC);
    if (fd < 0) return;
    char zeros[1024] = {0};
    if (write(fd, zeros, sizeof(zeros)) != sizeof(zeros)) mark("M6_BOOT_SELECTOR_CLEAR_FAILED");
    else mark("M6_BOOT_SELECTOR_CLEARED");
    close(fd);
}
#endif

static void stop(const char *reason) {
    int saved_errno = errno;
    mark(reason);
    dprintf(logfd, "errno=%d\n", saved_errno);
    if (!access("/android-init", X_OK)) {
        const char *mounts[] = {"/newroot", "/mnt", "/sys", "/dev", "/proc"};
        for (unsigned i = 0; i < sizeof(mounts)/sizeof(mounts[0]); ++i) {
            if (umount2(mounts[i], MNT_DETACH) && errno != EINVAL && errno != ENOENT) {
                mark("M6_BOOTSTRAP_STOP_FALLBACK_DETACH");
                for (;;) pause();
            }
        }
        mark("M6_BOOTSTRAP_FALLBACK_ANDROID");
        execl("/android-init", "android-init", (char *)NULL);
        mark("M6_BOOTSTRAP_STOP_FALLBACK_EXEC");
    }
#ifdef M6_INSTALLED
    mark("M6_BOOTSTRAP_REBOOT_AFTER_FAILURE");
    clear_boot_selector();
    sleep(5);
    reboot_now(LINUX_REBOOT_CMD_RESTART);
#endif
    for (;;) pause();
}

static int digest_matches_cmdline(const char *cmdline, const char *digest) {
    const char prefix[] = "m6.comp[rootfs_sha256]=";
    const size_t prefix_len = sizeof(prefix) - 1;
    int found = 0;
    if (strlen(digest) != 64 || strspn(digest, "0123456789abcdef") != 64) return 0;
    for (const char *p = cmdline; *p;) {
        p += strspn(p, " \t\r\n");
        size_t len = strcspn(p, " \t\r\n");
        if (len >= prefix_len && !memcmp(p, prefix, prefix_len)) {
            if (found || len != prefix_len + 64 || memcmp(p + prefix_len, digest, 64)) return 0;
            found = 1;
        }
        p += len;
    }
    /* Native boot uses the embedded pin; a supplied selector must match it. */
    return found || !strstr(cmdline, "m6.comp");
}

static int wait_for_carrier(const char *path) {
    for (unsigned i = 0; i < 100; ++i) {
        if (!access(path, F_OK)) return 0;
        if (errno != ENOENT) return -1;
        usleep(100000);
    }
    errno = ETIMEDOUT;
    return -1;
}

static void enter_compasos(void) {
#if defined(M6_INSTALLED) || defined(M6_DISK_PROBE)
    /* Disk-root reboot reuses this file as the boot acceptance mount point. */
    int state = open("/newroot/etc/m6-boot-accepted", O_WRONLY | O_CREAT | O_CLOEXEC, 0600);
#else
    int state = open("/newroot/etc/m6-boot-accepted", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
#endif
    if (state < 0 || close(state) ||
        mount("/m6-boot-state", "/newroot/etc/m6-boot-accepted", NULL, MS_BIND, NULL))
        stop("M6_BOOTSTRAP_STOP_ACCEPT_BIND");
    int fd = open("/newroot/etc/m6-bootstrap-verified", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    const char marker[] = "M6_BOOTSTRAP_VERIFIED_V1\n";
    if (fd < 0 || write(fd, marker, sizeof(marker)-1) != sizeof(marker)-1)
        stop("M6_BOOTSTRAP_STOP_VERIFY_MARKER");
    if (close(fd)) stop("M6_BOOTSTRAP_STOP_VERIFY_MARKER");
#if defined(M6_INSTALLED) || defined(M6_DISK_PROBE)
    /* p43 stays nodev; give early init a usable /dev/null before it mounts /dev. */
    if (mount("/dev", "/newroot/dev", NULL, MS_BIND, NULL))
        stop("M6_BOOTSTRAP_STOP_DEV_BIND");
    mark("M6_DISKROOT_DEV_BIND");
#endif
    const char *mounts[] = {"/sys", "/proc", "/dev"};
    for (unsigned i = 0; i < sizeof(mounts)/sizeof(mounts[0]); ++i)
        if (umount2(mounts[i], MNT_DETACH) && errno != EINVAL && errno != ENOENT)
            stop("M6_BOOTSTRAP_STOP_DETACH");
    mark("M6_BOOTSTRAP_HANDOFF_COMPAS");
    /* shortcut: retain old RAM root for bounded probes; reclaim before installation. */
    if (chdir("/newroot") || mount(".", "/", NULL, MS_MOVE, NULL) ||
        chroot(".") || chdir("/")) stop("M6_BOOTSTRAP_STOP_ROOT_MOVE");
#ifdef M6_DISK_PROBE
    diskroot_stage = 2;
    mark("M6_DISKROOT_AFTER_CHROOT");
    mark("M6_DISKROOT_EXEC_INIT");
#endif
    execl("/sbin/init", "init", (char *)NULL);
    stop("M6_BOOTSTRAP_STOP_EXEC");
}

int main(void) {
    if (getpid() != 1) {
        mark("M6_BOOTSTRAP_NOT_PID1");
        return 2;
    }
    int fd = open("/dev/kmsg", O_WRONLY | O_NOCTTY);
    if (fd >= 0) {
        if (dup2(fd, 3) < 0 || fcntl(3, F_SETFD, FD_CLOEXEC)) stop("M6_BOOTSTRAP_STOP_LOGFD");
        if (fd != 3) close(fd);
        logfd = 3;
    }
    mark("M6_BOOTSTRAP_START");
#ifdef M6_DISK_PROBE
    mark("M6_PROBE_ENTER id=diskroot-01-20261203");
#endif
#ifdef M6_INSTALLED
    int panicfd = open("/proc/sys/kernel/panic", O_WRONLY | O_CLOEXEC);
    if (panicfd >= 0) {
        if (write(panicfd, "10", 2) != 2) mark("M6_BOOTSTRAP_PANIC_UNSET");
        close(panicfd);
    }
#endif
    int accepted = open("/m6-boot-state", O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    int state_error = accepted < 0 ? errno : 0;
    if (accepted >= 0 && write(accepted, "0", 1) != 1) state_error = EIO;
    /* A separate process covers all mount/error paths and survives PID-1 exec. */
    pid_t guard = fork();
    if (guard < 0) stop("M6_BOOTSTRAP_STOP_GUARD_FORK");
    if (!guard) {
        for (;;) {
            sleep(BOOT_GUARD_SECONDS);
            char state;struct stat st;
            if (accepted >= 0 && !fstat(accepted, &st) && S_ISREG(st.st_mode) &&
                st.st_uid == 0 && !(st.st_mode & 077) && st.st_size == 1 &&
                pread(accepted, &state, 1, 0) == 1 && state == '1') {
                mark("M6_BOOTSTRAP_GUARD_ACCEPTED");
                close(accepted);
                _exit(0);
            }
#ifdef M6_INSTALLED
            mark("M6_BOOTSTRAP_GUARD_REBOOT_ANDROID");
            clear_boot_selector();
            reboot_now(LINUX_REBOOT_CMD_RESTART);
#else
            mark("M6_BOOTSTRAP_GUARD_REBOOT_FASTBOOT");
            syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
                    LINUX_REBOOT_CMD_RESTART2, "fastboot");
#endif
            mark("M6_BOOTSTRAP_GUARD_REBOOT_FAILED");
        }
    }
    mark("M6_BOOTSTRAP_GUARD_ARMED");
    if (state_error) { errno = state_error; stop("M6_BOOTSTRAP_STOP_ACCEPT_STATE"); }
    if (mount("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL))
        stop("M6_BOOTSTRAP_STOP_PROC");
    if (mount("sysfs", "/sys", "sysfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL))
        stop("M6_BOOTSTRAP_STOP_SYS");
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID, NULL))
        stop("M6_BOOTSTRAP_STOP_DEV");
    char cmdline[4096], digest[65], separator;
    FILE *f = fopen("/proc/cmdline", "r");
    if (!f || !fgets(cmdline, sizeof(cmdline), f)) stop("M6_BOOTSTRAP_STOP_CMDLINE");
    if (!strchr(cmdline, '\n') && !feof(f)) stop("M6_BOOTSTRAP_STOP_CMDLINE_LENGTH");
    fclose(f);
#ifdef M6_PRE_CARRIER_PROBE
    mark("M6_PROBE50_PID1_EXECUTED");
    mark(strstr(cmdline, "m6.bootstrap=50 ") ?
         "M6_PROBE50_CMDLINE_OK" : "M6_PROBE50_CMDLINE_UNEXPECTED");
    stop("M6_PROBE50_FORCED_ANDROID_FALLBACK");
#endif
    f = fopen("/etc/rootfs.sha256", "r");
    if (!f || fscanf(f, "%64[0-9a-f]%c", digest, &separator) != 2 || separator != ' ')
        stop("M6_BOOTSTRAP_STOP_DIGEST_MANIFEST");
    fclose(f);
    if (!digest_matches_cmdline(cmdline, digest)) stop("M6_BOOTSTRAP_STOP_NO_DIGEST");
    mark("M6_BOOTSTRAP_PIN_POLICY_OK");
    if (wait_for_carrier("/dev/mmcblk0p43")) stop("M6_BOOTSTRAP_STOP_CARRIER_WAIT");
#if defined(M6_INSTALLED) || defined(M6_DISK_PROBE)
    /* Read-write and executable: this mount becomes '/'. */
    if (mount("/dev/mmcblk0p43", "/mnt", "ext4", MS_NOSUID | MS_NODEV, NULL))
        stop("M6_BOOTSTRAP_STOP_CARRIER_MOUNT");
#else
    if (mount("/dev/mmcblk0p43", "/mnt", "ext4",
              MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, "noload"))
        stop("M6_BOOTSTRAP_STOP_CARRIER_MOUNT");
#endif
    mark("M6_BOOTSTRAP_CARRIER_MOUNTED");
#if !defined(M6_INSTALLED) && !defined(M6_DISK_PROBE)
    if (mount("tmpfs", "/newroot", "tmpfs", MS_NOSUID, "size=192m,mode=0755"))
        stop("M6_BOOTSTRAP_STOP_TMPFS");
#endif
    pid_t child = fork();
    if (child < 0) stop("M6_BOOTSTRAP_STOP_FORK");
    if (!child) {
        execl("/bin/sh", "sh", "-c", UNPACK_CMD, (char *)NULL);
        _exit(127);
    }
    int status;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status)) stop("M6_BOOTSTRAP_STOP_UNPACK_WAIT");
    if (WEXITSTATUS(status) == 10) stop("M6_BOOTSTRAP_STOP_DIGEST_MISMATCH");
    if (WEXITSTATUS(status)) stop("M6_BOOTSTRAP_STOP_UNPACK");
    mark("M6_BOOTSTRAP_UNPACK_OK");
#if defined(M6_INSTALLED) || defined(M6_DISK_PROBE)
    if (mount(ROOT_DIR, "/newroot", NULL, MS_BIND, NULL))
        stop("M6_BOOTSTRAP_STOP_ROOT_BIND");
#ifdef M6_DISK_PROBE
    diskroot_stage = 1;
#endif
    if (umount("/mnt")) stop("M6_BOOTSTRAP_STOP_CARRIER_UMOUNT");
    mark("M6_DISKROOT_BEFORE_MOVE");
    mark("M6_BOOTSTRAP_ROOT_ON_DISK");
#else
    if (umount("/mnt")) stop("M6_BOOTSTRAP_STOP_CARRIER_UMOUNT");
    mark("M6_BOOTSTRAP_CARRIER_RELEASED");
#endif
    if (access("/newroot/sbin/init", X_OK)) stop("M6_BOOTSTRAP_STOP_NO_SBIN_INIT");
    enter_compasos();
    return 1;
}
