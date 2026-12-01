#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 3 || (strcmp(argv[1], "read") && strcmp(argv[1], "blank"))) {
        fprintf(stderr, "usage: fb-blank read|blank <value>\n");
        return 2;
    }
    int fd = open("/dev/graphics/fb0", O_RDWR | O_CLOEXEC);
    if (fd < 0) { perror("open fb"); return 1; }
    if (!strcmp(argv[1], "read")) {
        errno = 0;
        int rc = ioctl(fd, FBIOBLANK, FB_BLANK_UNBLANK);
        printf("FBIOBLANK_UNBLANK rc=%d errno=%d(%s)\n", rc, errno, strerror(errno));
        close(fd);
        return 0;
    }
    char * end = NULL;
    long value = strtol(argv[2], &end, 0);
    if (!end || *end || value < 0 || value > FB_BLANK_POWERDOWN) { close(fd); return 2; }
    errno = 0;
    int rc = ioctl(fd, FBIOBLANK, (int)value);
    printf("FBIOBLANK value=%ld rc=%d errno=%d(%s)\n", value, rc, errno, strerror(errno));
    close(fd);
    return rc == 0 ? 0 : 1;
}
