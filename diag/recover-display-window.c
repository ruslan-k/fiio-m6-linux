#include "src/hardware/display/m6_decon_abi.h"
#include <fcntl.h>
#include <linux/fb.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("/dev/graphics/fb0", O_RDWR | O_CLOEXEC);
    if (fd < 0) { perror("open fb"); return 1; }
    if (ioctl(fd, FBIOBLANK, FB_BLANK_UNBLANK) < 0) { perror("unblank"); close(fd); return 2; }
    struct m6_win_config_data off = {.fence = -1, .fd_odma = -1};
    if (ioctl(fd, M6_IOCTL_WIN_CONFIG, &off) < 0) { perror("disable"); close(fd); return 3; }
    int ok = 1;
    if (off.fence >= 0) {
        struct pollfd p = {.fd = off.fence, .events = POLLIN};
        ok = poll(&p, 1, 2000) > 0 && (p.revents & POLLIN) && !(p.revents & (POLLERR | POLLNVAL));
        close(off.fence);
    }
    close(fd);
    printf("DECON_WINDOW_DISABLED fence_retired=%d\n", ok);
    return ok ? 0 : 4;
}
