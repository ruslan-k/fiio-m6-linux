/* Minimal sysfs GPIO helper for the M6 diagnostic image.
 * usage: m6-gpio <chipbase> <offset> get|set <value>|dir <in|out> [initial]
 * Reads /sys/class/gpio paths directly; no libgpiod dependency. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int write_file(const char *path, const char *value) {
    int fd = open(path, O_WRONLY | O_CLOEXEC);
    if (fd < 0) return -errno;
    ssize_t n = write(fd, value, strlen(value));
    int err = n == (ssize_t)strlen(value) ? 0 : -errno;
    close(fd);
    return err;
}

static int read_file(const char *path, char *buf, size_t size) {
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return -errno;
    ssize_t n = read(fd, buf, size - 1);
    close(fd);
    if (n < 0) return -errno;
    buf[n] = '\0';
    if (n && buf[n-1] == '\n') buf[n-1] = '\0';
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: %s <chipbase> <offset> get|set|dir [value]\n", argv[0]);
        return 2;
    }
    unsigned long base = strtoul(argv[1], NULL, 0);
    unsigned long offset = strtoul(argv[2], NULL, 0);
    unsigned long number = base + offset;
    char gpio[64], path[96], buf[32];
    snprintf(gpio, sizeof gpio, "/sys/class/gpio/gpio%lu", number);
    if (access(gpio, F_OK) != 0) {
        snprintf(path, sizeof path, "/sys/class/gpio/export");
        snprintf(buf, sizeof buf, "%lu", number);
        int err = write_file(path, buf);
        if (err && err != -EBUSY) { fprintf(stderr, "export %lu: %s\n", number, strerror(-err)); return 1; }
        usleep(120000);
    }
    const char *op = argv[3];
    if (!strcmp(op, "get")) {
        snprintf(path, sizeof path, "%s/value", gpio);
        if (read_file(path, buf, sizeof buf)) { perror(path); return 1; }
        printf("gpio%lu value=%s\n", number, buf);
        return 0;
    }
    if (!strcmp(op, "dir")) {
        if (argc < 5) return 2;
        snprintf(path, sizeof path, "%s/direction", gpio);
        int err = write_file(path, argv[4]);
        if (err) { fprintf(stderr, "dir %lu: %s\n", number, strerror(-err)); return 1; }
        printf("gpio%lu direction=%s\n", number, argv[4]);
        return 0;
    }
    if (!strcmp(op, "set")) {
        if (argc < 5) return 2;
        snprintf(path, sizeof path, "%s/value", gpio);
        int err = write_file(path, argv[4]);
        if (err) { fprintf(stderr, "set %lu: %s\n", number, strerror(-err)); return 1; }
        printf("gpio%lu value=%s\n", number, argv[4]);
        return 0;
    }
    fprintf(stderr, "unknown op %s\n", op);
    return 2;
}
