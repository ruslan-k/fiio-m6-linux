/* RAM-only CompasOS bootstrap as real PID 1: verifies the pinned carrier
 * rootfs, unpacks it into tmpfs, arms a return-to-Android watchdog, switch_roots.
 * Never mounts the carrier read-write and never touches a boot partition. */
#include <errno.h>
#include <fcntl.h>
#include <linux/magic.h>
#include <linux/reboot.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

/* Watchdog fires here unless CompasOS disarms /m6-armed; default 900 s. */
#define BOOT_GUARD_SECONDS 900
#define WATCHDOG "m6-boot-guard"

static int logfd = STDOUT_FILENO;

static void mark(const char *message) {
    dprintf(logfd, logfd == 3 ? "<0>%s\n" : "%s\n", message);
}

/* Keep the machine alive: exit from PID 1 is a panic, and partial mounts would
 * make any later stage lie about state. */
static void stop(const char *reason) {
    int saved_errno = errno;
    mark(reason);
    dprintf(logfd, "errno=%d\n", saved_errno);
    for (;;) pause();
}

static int mount_or_present(const char *source, const char *target, const char *type,
                            unsigned long flags, const char *data) {
    struct statfs fs;
    if (!statfs(target, &fs)) return 0;
    return mount(source, target, type, flags, data);
}

static void mask(const char *value) {
    dprintf(logfd, "<0>M6_BOOTSTRAP_%s\n", value);
}

int main(void) {
    if (getpid() != 1) {
        mark("M6_BOOTSTRAP_NOT_PID1");
        return 2;
    }
    int fd = open("/dev/kmsg", O_WRONLY | O_NOCTTY);
    if (fd >= 0) {
        if (fd != 3) dup2(fd, 3);
        if (fd != 3) close(fd);
        logfd = 3;
    }
    mark("M6_BOOTSTRAP_START");
    /* Visible even if the RAM root never reaches the userspace init. */
    int test_fd = open("/m6-bootstrap-test", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (test_fd >= 0) {
        dprintf(test_fd, "carrier-init\n");
        close(test_fd);
    }
    if (mount_or_present("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL))
        stop("M6_BOOTSTRAP_STOP_PROC");
    if (mount_or_present("sysfs", "/sys", "sysfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL))
        stop("M6_BOOTSTRAP_STOP_SYS");
    if (mount_or_present("devtmpfs", "/dev", "devtmpfs", MS_NOSUID, NULL))
        stop("M6_BOOTSTRAP_STOP_DEV");

    char cmdline[4096];
    FILE *f = fopen("/proc/cmdline", "r");
    if (!f || !fgets(cmdline, sizeof(cmdline), f))
        stop("M6_BOOTSTRAP_STOP_CMDLINE");
    if (!strchr(cmdline, '\n') && !feof(f)) stop("M6_BOOTSTRAP_STOP_CMDLINE_LENGTH");
    fclose(f);
    if (!strstr(cmdline, " m6.comp[rootfs_sha256]="))
        stop("M6_BOOTSTRAP_STOP_NO_DIGEST");
    if (!strstr(cmdline, "rootfs_sha256="))
        stop("M6_BOOTSTRAP_STOP_DIGEST_FORMAT");
    mask("DIGEST_ARG_PRESENT");

    if (mkdir("/mnt", 0755) && errno != EEXIST) stop("M6_BOOTSTRAP_STOP_MKDIR");
    if (mount("/dev/mmcblk0p43", "/mnt", "ext4",
              MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, "noload"))
        stop("M6_BOOTSTRAP_STOP_CARRIER_MOUNT");
    mark("M6_BOOTSTRAP_CARRIER_MOUNTED");

    if (access("/mnt/compasos/rootfs.cpio.gz", R_OK)) stop("M6_BOOTSTRAP_STOP_CARRIER_FILE");
    if (mkdir("/newroot", 0755) && errno != EEXIST) stop("M6_BOOTSTRAP_STOP_MKDIR");
    if (mount("tmpfs", "/newroot", "tmpfs", MS_NOSUID, "size=192m,mode=0755"))
        stop("M6_BOOTSTRAP_STOP_TMPFS");
    mark("M6_BOOTSTRAP_ROOTFS_TMPFS");

    pid_t child = fork();
    if (child < 0) stop("M6_BOOTSTRAP_STOP_FORK");
    if (!child) {
        execl("/bin/sh", "sh", "-c",
              "set -o pipefail; export PATH=/bin; "
              "sha256sum -c /etc/rootfs.sha256 >/dev/null 2>&1 || exit 10; "
              "cd /newroot && gzip -dc /mnt/compasos/rootfs.cpio.gz | cpio -idm --quiet",
              (char *)NULL);
        _exit(127);
    }
    int status;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status))
        stop("M6_BOOTSTRAP_STOP_UNPACK_WAIT");
    if (WEXITSTATUS(status) == 10) stop("M6_BOOTSTRAP_STOP_DIGEST_MISMATCH");
    if (WEXITSTATUS(status)) stop("M6_BOOTSTRAP_STOP_UNPACK");
    mark("M6_BOOTSTRAP_DIGEST_OK");
    mark("M6_BOOTSTRAP_UNPACK_OK");
    if (umount("/mnt")) stop("M6_BOOTSTRAP_STOP_CARRIER_UMOUNT");
    mark("M6_BOOTSTRAP_CARRIER_RELEASED");
    if (access("/newroot/sbin/init", X_OK)) stop("M6_BOOTSTRAP_STOP_NO_SBIN_INIT");

    if (mkdir("/newroot/usr", 0755) && errno != EEXIST) stop("M6_BOOTSTRAP_STOP_MKDIR");
    if (mkdir("/newroot/usr/data", 0755) && errno != EEXIST) stop("M6_BOOTSTRAP_STOP_MKDIR");
    if (mount("tmpfs", "/newroot/usr/data", "tmpfs", MS_NOSUID, "size=32m,mode=0755"))
        stop("M6_BOOTSTRAP_STOP_DATA_TMPFS");

    /* CompasOS has no acceptance path yet: any kernel panic reboots, so a dead
     * session never parks on a blank screen. */
    int panic_fd = open("/proc/sys/kernel/panic", O_WRONLY);
    if (panic_fd >= 0) {
        if (write(panic_fd, "10\n", 3) != 3) stop("M6_BOOTSTRAP_STOP_PANIC_SYSCTL");
        close(panic_fd);
    }
    mark("M6_BOOTSTRAP_PANIC_TIMEOUT_SET");

    /* Arm the guard before reboot can resolve our path, then detach it. */
    mark("M6_BOOTSTRAP_ARMING_GUARD");
    pid_t guard = fork();
    if (guard < 0) stop("M6_BOOTSTRAP_STOP_GUARD_FORK");
    if (!guard) {
        setsid();
        for (;;) {
            sleep(BOOT_GUARD_SECONDS);
            if (!access("/m6-armed", F_OK)) continue;
            mark("M6_BOOTSTRAP_GUARD_REBOOT");
            syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
                    LINUX_REBOOT_CMD_RESTART, NULL);
            mark("M6_BOOTSTRAP_GUARD_REBOOT_FAILED");
        }
    }
    mark("M6_BOOTSTRAP_GUARD_ARMED");
    int st;
    if (waitpid(guard, &st, 0) != guard) stop("M6_BOOTSTRAP_STOP_GUARD_LOST");
    stop("M6_BOOTSTRAP_STOP_GUARD_EXITED");
    return 1;
}
