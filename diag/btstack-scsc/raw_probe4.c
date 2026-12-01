
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>
#include <string.h>

static int send_ok(int fd, int opcode, const unsigned char *params, int plen, int quiet){
    unsigned char b[300];
    b[0]=0x01; b[1]=opcode&0xff; b[2]=opcode>>8; b[3]=(unsigned char)plen;
    if (plen) memcpy(b+4, params, (size_t)plen);
    write(fd, b, (size_t)(4+plen));
    int got = 0;
    for (int i = 0; i < 500; i++) {
        struct pollfd p = { fd, POLLIN, 0 };
        if (poll(&p, 1, 1) <= 0) continue;
        unsigned char r[300];
        ssize_t n = read(fd, r, sizeof r);
        if (n <= 0) continue;
        got += (int)n;
        if (!quiet) {
            printf("  %04x RX:", opcode);
            for (ssize_t k = 0; k < n && k < 20; k++) printf(" %02x", r[k]);
            printf("\n"); fflush(stdout);
        }
        /* command complete = 04 0e len 01 opcode_lo opcode_hi status */
        for (ssize_t k = 0; k + 6 < n; k++) {
            if (r[k]==0x04 && r[k+1]==0x0e && r[k+3]==0x01 &&
                r[k+4]==(opcode&0xff) && r[k+5]==(opcode>>8)) return r[k+6];
        }
        /* command status */
        for (ssize_t k = 0; k + 5 < n; k++) {
            if (r[k]==0x04 && r[k+1]==0x0f && r[k+3]==0x01 &&
                r[k+4]==(opcode&0xff) && r[k+5]==(opcode>>8)) return r[k+2] ? r[k+2] : -2;
        }
    }
    return -1;
}

int main(void){
    int fd = open("/dev/scsc_h4_0", O_RDWR|O_NOCTTY|O_NONBLOCK);
    if (fd < 0) { perror("open"); return 1; }
    struct { int op; const char *name; } steps[] = {
        {0x0c03,"reset"},{0x1001,"local_version"},{0x1002,"supported_cmds"},
        {0x1003,"features"},{0x1005,"buffer_size"},{0x1009,"bd_addr"},
        {0x0c14,"local_name"}
    };
    for (unsigned i = 0; i < sizeof steps/sizeof steps[0]; i++) {
        int st = send_ok(fd, steps[i].op, NULL, 0, 0);
        printf("%-15s op=%04x status=%d\n", steps[i].name, steps[i].op, st);
        fflush(stdout);
    }
    /* finish init the way the stack does */
    unsigned char name[248]; memset(name, 0, sizeof name);
    int st = send_ok(fd, 0x0c52, name, 248, 1); printf("write_local_name status=%d\n", st);
    unsigned char scan = 0x03;
    st = send_ok(fd, 0x0c1a, &scan, 1, 1); printf("write_scan_enable status=%d\n", st);
    close(fd);
    return 0;
}
