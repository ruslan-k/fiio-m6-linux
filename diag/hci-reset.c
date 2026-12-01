/* Send HCI Reset and print everything the SCSC H4 device returns. */
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

int main(void)
{
    int fd = open("/dev/scsc_h4_0", O_RDWR | O_NOCTTY | O_NONBLOCK);
    if (fd < 0) { perror("open"); return 1; }

    const unsigned char reset[] = {0x01, 0x03, 0x0C, 0x00};
    if (write(fd, reset, sizeof reset) != (ssize_t)sizeof reset) { perror("write"); return 2; }

    unsigned char buf[256];
    ssize_t total = 0;
    struct timespec start, now;
    clock_gettime(CLOCK_MONOTONIC, &start);
    for (;;) {
        struct pollfd p = { .fd = fd, .events = POLLIN };
        if (poll(&p, 1, 200) > 0) {
            ssize_t n = read(fd, buf + total, sizeof buf - total);
            if (n > 0) total += n;
        }
        clock_gettime(CLOCK_MONOTONIC, &now);
        double el = (now.tv_sec - start.tv_sec) + (now.tv_nsec - start.tv_nsec) / 1e9;
        if (el > 3.0) break;
    }
    printf("REPLY_LEN %zd\nREPLY ", total);
    for (ssize_t i = 0; i < total; i++) printf("%02x", buf[i]);
    printf("\n");
    close(fd);
    return 0;
}
