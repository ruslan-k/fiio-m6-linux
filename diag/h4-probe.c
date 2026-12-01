/* Bounded raw H4 transport probe: read version and BD_ADDR only.
 * No reset, vendor command, inquiry, pairing, address or calibration writes.
 * Opening the SCSC char device starts its volatile service; close stops it.
 */
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static int64_t now_ms(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) { perror("clock_gettime"); exit(2); }
    return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static int query(int fd, uint16_t opcode, int timeout_ms) {
    unsigned char command[4] = {1, opcode & 255, opcode >> 8, 0};
    if (write(fd, command, sizeof(command)) != (ssize_t)sizeof(command)) {
        perror("H4 query write"); return 3;
    }
    unsigned char buf[2048];
    size_t used = 0;
    int64_t deadline = now_ms() + timeout_ms;
    while (now_ms() < deadline) {
        int remaining = (int)(deadline - now_ms());
        if (remaining <= 0) break;
        struct pollfd p = { .fd = fd, .events = POLLIN };
        int ready = poll(&p, 1, remaining);
        if (ready < 0) { if (errno == EINTR) continue; perror("poll"); return 3; }
        if (ready == 0) break;
        if (!(p.revents & POLLIN)) {
            fprintf(stderr, "H4 poll error/hangup: %x\n", p.revents); return 3;
        }
        ssize_t n = read(fd, buf + used, sizeof(buf) - used);
        if (n < 0) {
            if (errno == EAGAIN || errno == EINTR) continue;
            perror("H4 read"); return 3;
        }
        if (n == 0) { fprintf(stderr, "H4 EOF\n"); return 3; }
        used += (size_t)n;
        while (used >= 3) {
            if (buf[0] != 4) {
                fprintf(stderr, "unexpected H4 packet type %02x\n", buf[0]); return 4;
            }
            size_t total = 3u + buf[2];
            if (used < total) break;
            /* Command Complete: num_hci_cmd_packets, opcode, status, returns. */
            if (buf[1] == 0x0e && buf[2] >= 4 &&
                    (uint16_t)(buf[4] | ((uint16_t)buf[5] << 8)) == opcode) {
                printf("{\"opcode\":%u,\"status\":%u,\"return_hex\":\"", opcode, buf[6]);
                for (size_t i = 7; i < total; ++i) printf("%02x", buf[i]);
                puts("\"}"); fflush(stdout);
                if (buf[6]) return 5;
                size_t expected = opcode == 0x1001 ? 8 : 6;
                if (total - 7 != expected) {
                    fprintf(stderr, "unexpected HCI return length\n"); return 4;
                }
                return 0;
            }
            /* An unrelated event is evidence, not success for this opcode. */
            memmove(buf, buf + total, used - total);
            used -= total;
        }
        if (used == sizeof(buf)) { fprintf(stderr, "H4 buffer full\n"); return 4; }
    }
    fprintf(stderr, "HCI opcode 0x%04x timeout\n", opcode);
    return 6;
}

int main(int argc, char **argv) {
    if (argc < 2 || argc > 3) {
        fprintf(stderr, "usage: %s H4_DEVICE [TIMEOUT_MS]\n", argv[0]); return 2;
    }
    int timeout_ms = 3000;
    if (argc == 3) {
        char *end = NULL;
        long n = strtol(argv[2], &end, 10);
        if (*end || n < 100 || n > 10000) return 2;
        timeout_ms = (int)n;
    }
    alarm(25); /* Also bound kernel open/service-start or close stalls. */
    int fd = open(argv[1], O_RDWR | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) { perror("H4 open"); return 3; }
    int result = query(fd, 0x1001, timeout_ms); /* Read Local Version Information */
    if (!result) result = query(fd, 0x1009, timeout_ms); /* Read BD_ADDR */
    if (close(fd) && !result) { perror("H4 close"); result = 3; }
    return result;
}
