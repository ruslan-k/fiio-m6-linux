/* Read-only I2C register dump of the M6 ES9018Q2C codec (addr 0x48).
 * Uses plain I2C_RDWR transfers; does not write any register. */
#include <errno.h>
#include <fcntl.h>
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

int main(int argc, char **argv) {
    const char *dev = argc > 1 ? argv[1] : "/dev/i2c-4";
    int start = argc > 2 ? atoi(argv[2]) : 0;
    int count = argc > 3 ? atoi(argv[3]) : 64;
    int fd = open(dev, O_RDWR | O_CLOEXEC);
    if (fd < 0) { perror(dev); return 1; }
    if (ioctl(fd, I2C_SLAVE_FORCE, 0x48) < 0) { perror("I2C_SLAVE_FORCE 0x48"); close(fd); return 2; }
    for (int base = start; base < start + count; base += 16) {
        printf("%02x:", base);
        for (int reg = base; reg < base + 16 && reg < start + count; reg++) {
            uint8_t addr = (uint8_t)reg, value = 0xff;
            struct i2c_msg msgs[2] = {
                {.addr = 0x48, .flags = 0, .len = 1, .buf = &addr},
                {.addr = 0x48, .flags = I2C_M_RD, .len = 1, .buf = &value},
            };
            struct i2c_rdwr_ioctl_data data = {.msgs = msgs, .nmsgs = 2};
            if (ioctl(fd, I2C_RDWR, &data) < 0) {
                printf(" --(%s) --", strerror(errno));
            } else {
                printf(" %02x", value);
            }
        }
        printf("\n");
    }
    close(fd);
    return 0;
}
