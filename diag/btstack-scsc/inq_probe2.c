
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static int fd;
static void drain(int ms, const char *tag){
    int idle = 0;
    while (idle < ms) {
        struct pollfd pf = { fd, POLLIN, 0 };
        if (poll(&pf, 1, 50) <= 0) { idle += 50; continue; }
        unsigned char r[600]; ssize_t n = read(fd, r, sizeof r);
        if (n <= 0) { idle += 50; continue; }
        idle = 0;
        printf("%s RX %zd: ", tag, n);
        for (ssize_t k = 0; k < n && k < 48; k++) printf("%02x", r[k]);
        printf("\n"); fflush(stdout);
    }
}
static void snd(const unsigned char *b, int n){ printf("TX ", 0); for(int i=0;i<n;i++) printf("%02x", b[i]); printf("\n"); fflush(stdout); write(fd, b, n); }

int main(void){
    fd = open("/dev/scsc_h4_0", O_RDWR|O_NOCTTY|O_NONBLOCK);
    if (fd < 0) { perror("open"); return 1; }
    unsigned char rst[4]  = {0x01,0x03,0x0c,0x00};
    unsigned char scn[5]  = {0x01,0x1a,0x0c,0x01,0x03};
    unsigned char inq5[9] = {0x01,0x01,0x04,0x05,0x33,0x8b,0x9e,0x0a,0x00};
    unsigned char inq4[8] = {0x01,0x01,0x04,0x04,0x33,0x8b,0x9e,0x0a};
    snd(rst, 4);  drain(400, "rst");
    snd(scn, 5);  drain(400, "scan");
    snd(inq5, 9); drain(2500, "inq5");
    snd(inq4, 8); drain(2000, "inq4");
    close(fd);
    return 0;
}
