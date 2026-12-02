/* RAM-only root handoff probe; never opens an internal block device. */
#include <fcntl.h>
#include <errno.h>
#include <linux/magic.h>
#include <linux/reboot.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/vfs.h>
#include <sys/wait.h>
#include <unistd.h>
#ifdef DIAG_ENTRY_AUDIT
#include <arpa/inet.h>
#include <stdint.h>
#endif

static int logfd = STDOUT_FILENO;
#ifndef DIAG_REBOOT_SECONDS
#define DIAG_REBOOT_SECONDS 30
#endif

static void mark(const char *message) {
    dprintf(logfd, logfd == 3 ? "<0>%s\n" : "%s\n", message);
}

static void stop(const char *reason) {
    int saved_errno = errno;
    mark(reason);
    dprintf(logfd, "errno=%d\n", saved_errno);
    for (;;) pause();
}

int main(int argc, char **argv) {
    struct statfs fs;
    if (getpid() != 1) {
        mark("M6_BOOTSTRAP_NOT_PID1");
        return 2;
    }
    if (argc == 1) {
        int fd = open("/dev/kmsg", O_WRONLY | O_NOCTTY);
        if (fd >= 0) {
            if (dup2(fd, 3) < 0) stop("M6_BOOTSTRAP_STOP_LOGFD");
            if (fd != 3) close(fd);
            logfd = 3;
        }
    } else if (fcntl(3, F_GETFD) >= 0) {
        logfd = 3;
    }
    if (argc == 2 && !strcmp(argv[1], "newroot")) {
        if (statfs("/", &fs) || fs.f_type != TMPFS_MAGIC)
            stop("M6_BOOTSTRAP_STOP_ROOT_NOT_TMPFS");
        mark("M6_BOOTSTRAP_DIAG_ROOT_OK pid=1 root=tmpfs");
        for (;;) pause();
    }
    if (argc != 1) stop("M6_BOOTSTRAP_STOP_ARGUMENTS");
    /* A separate process survives both PID-1 exec and a failed root handoff. */
    pid_t watchdog = fork();
    if (watchdog < 0) stop("M6_BOOTSTRAP_STOP_WATCHDOG");
    if (!watchdog) {
        for (;;) {
            sleep(DIAG_REBOOT_SECONDS);
            mark("M6_BOOTSTRAP_REBOOT_FASTBOOT");
            syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
                    LINUX_REBOOT_CMD_RESTART2, "fastboot");
            mark("M6_BOOTSTRAP_REBOOT_FAILED");
        }
    }
    mark("M6_BOOTSTRAP_START");
    mark("M6_BOOTSTRAP_PID1_OK");
    if ((statfs("/proc", &fs) || fs.f_type != PROC_SUPER_MAGIC) &&
        mount("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL))
        stop("M6_BOOTSTRAP_STOP_PROC");
    char cmdline[4096];
    FILE *f = fopen("/proc/cmdline", "r");
    if (!f || !fgets(cmdline, sizeof(cmdline), f))
        stop("M6_BOOTSTRAP_STOP_CMDLINE");
    if (!strchr(cmdline, '\n') && !feof(f)) stop("M6_BOOTSTRAP_STOP_CMDLINE_LENGTH");
    fclose(f);
#ifndef DIAG_ANDROID_HANDOFF
    if (strstr(cmdline, "m6.comp[rootfs_sha256]="))
        stop("M6_BOOTSTRAP_STOP_DIGEST_PRESENT");
    mark("M6_BOOTSTRAP_DIGEST_ABSENT");
#endif
#ifdef DIAG_ENTRY_AUDIT
    if (mount("sysfs", "/sys", "sysfs", MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL))
        stop("M6_BOOTSTRAP_STOP_AUDIT_SYSFS");
    uint32_t state[5];
    f = fopen("/sys/firmware/devicetree/base/chosen/m6,entry-state", "rb");
    if (!f || fread(state, sizeof(state), 1, f) != 1 || fgetc(f) != EOF ||
        ntohl(state[0]) != 0x4d364553)
        stop("M6_BOOTSTRAP_STOP_AUDIT_STATE");
    fclose(f);
    dprintf(logfd, "<0>M6_BOOTSTRAP_ENTRY_STATE el=%x daif=%x sctlr_el1=%08x sctlr_el2=%08x\n",
            ntohl(state[1]), ntohl(state[2]), ntohl(state[3]), ntohl(state[4]));
    if (umount2("/sys", MNT_DETACH)) stop("M6_BOOTSTRAP_STOP_AUDIT_UMOUNT");
#endif
#ifdef DIAG_ANDROID_HANDOFF
    /* Restore in the native RAM root; Android/Magisk may depend on its identity. */
    if (statfs("/", &fs) || (fs.f_type != RAMFS_MAGIC && fs.f_type != TMPFS_MAGIC))
        stop("M6_BOOTSTRAP_STOP_ROOT_NOT_RAM");
    if (rename("/init", "/m6-diagnostic-init")) stop("M6_BOOTSTRAP_STOP_SAVE_INIT");
    mark("M6_BOOTSTRAP_ANDROID_RESTORE_IN_PLACE");
#else
    if ((mkdir("/newroot", 0755) && access("/newroot", F_OK)) ||
        mount("tmpfs", "/newroot", "tmpfs", MS_NOSUID, "size=192m,mode=0755"))
        stop("M6_BOOTSTRAP_STOP_TMPFS");
#endif
    pid_t child = fork();
    if (child < 0) stop("M6_BOOTSTRAP_STOP_FORK");
    if (!child) {
        execl("/bin/sh", "sh", "-c",
#ifdef DIAG_ANDROID_HANDOFF
              "set -o pipefail; export PATH=/bin; cd / && "
              "gzip -dc /stock.cpio.gz | cpio -idm --quiet",
#else
              "set -o pipefail; export PATH=/bin; cd /newroot && "
              "gzip -dc /stock.cpio.gz | cpio -idm --quiet && "
              "cp /init /newroot/m6-diagnostic-init",
#endif
              (char *)NULL);
        _exit(127);
    }
    int status;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) || WEXITSTATUS(status))
        stop("M6_BOOTSTRAP_STOP_UNPACK");
#ifdef DIAG_ANDROID_HANDOFF
    if (access("/init", X_OK) || access("/init.rc", R_OK))
        stop("M6_BOOTSTRAP_STOP_ROOT_CONTENTS");
    mark("M6_BOOTSTRAP_STOCK_UNPACK_OK");
    if (umount2("/proc", MNT_DETACH)) stop("M6_BOOTSTRAP_STOP_UMOUNT_PROC");
    mark("M6_BOOTSTRAP_HANDOFF_ANDROID");
    execl("/init", "init", (char *)NULL);
#else
    if (access("/newroot/init", X_OK) || access("/newroot/init.rc", R_OK) ||
        access("/newroot/m6-diagnostic-init", X_OK))
        stop("M6_BOOTSTRAP_STOP_ROOT_CONTENTS");
    mark("M6_BOOTSTRAP_STOCK_UNPACK_OK");
    if (umount2("/proc", MNT_DETACH)) stop("M6_BOOTSTRAP_STOP_UMOUNT_PROC");
    mark("M6_BOOTSTRAP_SWITCH_ROOT_BEGIN");
    /* shortcut: retain old RAM root; add reclamation before any production handoff. */
    if (chdir("/newroot")) stop("M6_BOOTSTRAP_STOP_CHDIR_NEWROOT");
    if (mount(".", "/", NULL, MS_MOVE, NULL)) stop("M6_BOOTSTRAP_STOP_ROOT_MOVE");
    if (chroot(".") || chdir("/")) stop("M6_BOOTSTRAP_STOP_CHROOT");
    execl("/m6-diagnostic-init", "m6-diagnostic-init", "newroot", (char *)NULL);
#endif
    stop("M6_BOOTSTRAP_STOP_EXEC");
}
