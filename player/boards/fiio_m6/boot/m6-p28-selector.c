/* m6-p28-selector: minimal PID1 shim for the Android boot ramdisk.
 *
 * Normal boot: atomically move the preserved Magisk init back to /init and
 * exec it with the inherited vectors, so Android's start-up is unchanged.
 * Only an explicit m6_linux=1 in the inherited environment tries Linux from
 * the persistent root; any failure before the root switch restores Magisk.
 */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <unistd.h>

#define MAGISK_INIT "/init.magisk"
#define ROOT_DEVICE "/dev/block/mmcblk0p43"
#define ROOT_INIT "/compasos/root/sbin/init"
#define NEW_ROOT "/.newroot"
#define OPT_IN "m6_linux=1"

#ifndef SELECTOR_RULES_ONLY
static void kmsg(const char *message) {
    int fd = open("/dev/kmsg", O_WRONLY | O_CLOEXEC);
    if (fd < 0)
        return;
    dprintf(fd, "m6-selector: %s\n", message);
    close(fd);
}
#endif

/* Compiled for the unit test as well; non-static so a native harness links it. */
int opted_in(char **envp) {
    int hits = 0;
    for (char **e = envp; e && *e; e++)
        if (strcmp(*e, OPT_IN) == 0)
            hits++;
    return hits == 1;
}

/* Copies envp without the opt-in, so a restored Android does not retry Linux. */
/* Returns the number of entries kept. */
int strip_opt_in(char **envp, char **out, int size) {
    int n = 0;
    for (char **e = envp; e && *e && n < size - 1; e++)
        if (strcmp(*e, OPT_IN) != 0)
            out[n++] = *e;
    out[n] = NULL;
    return n;
}

#ifndef SELECTOR_RULES_ONLY
static void unmount_new_root(void) {
    umount2(NEW_ROOT "/dev", MNT_DETACH);
    umount2(NEW_ROOT, MNT_DETACH);
}

static void start_android(char **argv, char **envp) {
    if (rename(MAGISK_INIT, "/init") != 0) {
        kmsg("cannot restore Magisk init");
        return;
    }
    unmount_new_root();
    execve("/init", argv, envp);
    kmsg("exec of restored Magisk init failed");
}

/* Never returns on success. */
static void start_linux(char **envp) {
    mkdir(NEW_ROOT, 0755);
    if (mount(ROOT_DEVICE, NEW_ROOT, "ext4", MS_NOATIME | MS_NOSUID | MS_NODEV, "") != 0) {
        kmsg("root mount failed");
        return;
    }
    char init[256];
    snprintf(init, sizeof(init), "%s%s", NEW_ROOT, ROOT_INIT);
    if (access(init, X_OK) != 0) {
        kmsg("root init missing");
        unmount_new_root();
        return;
    }
    /* devtmpfs must be inside the new root before the old root is detached. */
    if (mount("/dev", NEW_ROOT "/dev", NULL, MS_BIND, "") != 0) {
        kmsg("dev bind failed");
        unmount_new_root();
        return;
    }
    if (mount(NEW_ROOT, "/", NULL, MS_MOVE, "") != 0 || chroot(".") != 0 || chdir("/") != 0) {
        kmsg("root switch failed");
        unmount_new_root();
        return;
    }
    char *clean[64];
    strip_opt_in(envp, clean, 64);
    execve(ROOT_INIT, (char *[]) {"/sbin/init", NULL}, clean);
    kmsg("linux init exec failed");
}
#endif

/* Compiled twice: as PID 1, and with SELECTOR_RULES_ONLY for the native test. */
#if !defined(SELECTOR_RULES_ONLY)
int main(int argc, char **argv, char **envp) {
    (void) argc;
    if (getpid() != 1) {
        kmsg("not PID 1");
        return 1;
    }
    if (opted_in(envp)) {
        kmsg("linux opt-in present");
        start_linux(envp);
        char *restored[64];
        strip_opt_in(envp, restored, 64);
        start_android(argv, restored);
    } else {
        start_android(argv, envp);
    }
    kmsg("Android handoff failed");
    for (;;)
        pause();
}
#endif
