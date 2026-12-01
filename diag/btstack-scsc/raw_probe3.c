
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>

static void send(int fd, const unsigned char *c, size_t n, const char *tag){
    printf("%-10s TX ", tag); for (size_t i=0;i<n;i++) printf("%02x", c[i]); printf("\n"); fflush(stdout);
    write(fd, c, n);
}
static void drain(int fd, const char *tag, int ms){
    for (int i = 0; i < ms; i++) {
        struct pollfd p = { fd, POLLIN, 0 };
        if (poll(&p, 1, 1) <= 0) continue;
        unsigned char b[128];
        ssize_t n = read(fd, b, sizeof b);
        if (n <= 0) continue;
        printf("%-10s RX %2zd: ", tag, n);
        for (ssize_t k = 0; k < n; k++) printf("%02x", b[k]);
        printf("\n"); fflush(stdout);
    }
}

static void cmd(int fd, int opcode, const unsigned char *params, int plen, int ms){
    unsigned char b[260];
    b[0]=0x01; b[1]=opcode & 0xff; b[2]=opcode >> 8; b[3]=(unsigned char)plen;
    for (int i=0;i<plen;i++) b[4+i]=params[i];
    char tag[24]; snprintf(tag, sizeof tag, "op%04x", opcode);
    send(fd, b, (size_t)(4+plen), tag);
    drain(fd, tag, ms);
}

int main(void){
    int fd = open("/dev/scsc_h4_0", O_RDWR|O_NOCTTY|O_NONBLOCK);
    if (fd < 0) { perror("open"); return 1; }
    cmd(fd, 0x0c03, 0, 0, 400);   /* Reset */
    cmd(fd, 0x1001, 0, 0, 600);   /* Read Local Version */
    cmd(fd, 0x1002, 0, 0, 600);   /* Read Local Supported Commands */
    cmd(fd, 0x1003, 0, 0, 600);   /* Read Local Supported Features */
    cmd(fd, 0x1005, 0, 0, 600);   /* Read Buffer Size */
    cmd(fd, 0x1009, 0, 0, 600);   /* Read BD_ADDR */
    unsigned char name[248]; for (int i=0;i<248;i++) name[i]=0;
    cmd(fd, 0x0c52, name, 248, 600);  /* Write Local Name */
    cmd(fd, 0x0c14, 0, 0, 600);   /* Read Local Name */
    unsigned char scan[1] = {0x03};
    cmd(fd, 0x0c1a, scan, 1, 600);    /* Write Scan Enable */
    close(fd);
    return 0;
}
