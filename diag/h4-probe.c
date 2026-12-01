/* Default: bounded Read Local Version and BD_ADDR, no controller writes.
 * Explicit 'inquiry' mode adds one 5.12-second GIAC Inquiry after those reads.
 * Never sends Reset/vendor/address/calibration commands or performs pairing.
 * Opening the SCSC char device starts its volatile service; close stops it.
 */
#define _POSIX_C_SOURCE 200809L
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

/* Read exactly one framed event, leaving any next event in the kernel queue. */
static int read_event(int fd, unsigned char *buf, int64_t deadline) {
    size_t used = 0, needed = 3;
    while (used < needed) {
        int remaining = (int)(deadline - now_ms());
        if (remaining <= 0) return 6;
        struct pollfd p = { .fd = fd, .events = POLLIN };
        int ready = poll(&p, 1, remaining);
        if (ready < 0) { if (errno == EINTR) continue; perror("poll"); return 3; }
        if (ready == 0) return 6;
        if (!(p.revents & POLLIN)) {
            fprintf(stderr, "H4 poll error/hangup: %x\n", p.revents); return 3;
        }
        ssize_t n = read(fd, buf + used, needed - used);
        if (n < 0) {
            if (errno == EAGAIN || errno == EINTR) continue;
            perror("H4 read"); return 3;
        }
        if (n == 0) { fprintf(stderr, "H4 EOF\n"); return 3; }
        used += (size_t)n;
        if (used >= 3) {
            if (buf[0] != 4) {
                fprintf(stderr, "unexpected H4 packet type %02x\n", buf[0]); return 4;
            }
            needed = 3u + buf[2];
        }
    }
    return 0;
}

static int query(int fd, uint16_t opcode, int timeout_ms) {
    unsigned char command[4] = {1, opcode & 255, opcode >> 8, 0};
    if (write(fd, command, sizeof(command)) != (ssize_t)sizeof(command)) {
        perror("H4 query write"); return 3;
    }
    unsigned char buf[258];
    int64_t deadline = now_ms() + timeout_ms;
    while (1) {
        int result = read_event(fd, buf, deadline);
        if (result) {
            if (result == 6) fprintf(stderr, "HCI opcode 0x%04x timeout\n", opcode);
            return result;
        }
        /* Command Complete: num_hci_cmd_packets, opcode, status, returns. */
        if (buf[1] == 0x0e && buf[2] >= 4 &&
                (uint16_t)(buf[4] | ((uint16_t)buf[5] << 8)) == opcode) {
            printf("{\"opcode\":%u,\"status\":%u,\"return_hex\":\"", opcode, buf[6]);
            for (size_t i = 7; i < 3u + buf[2]; ++i) printf("%02x", buf[i]);
            puts("\"}"); fflush(stdout);
            if (buf[6]) return 5;
            size_t expected = opcode == 0x1001 ? 8 : 6;
            if ((size_t)buf[2] - 4 != expected) {
                fprintf(stderr, "unexpected HCI return length\n"); return 4;
            }
            return 0;
        }
        /* Unrelated events are not success for this opcode. */
    }
}

static int inquiry(int fd, int timeout_ms) {
    /* HCI Inquiry 0x0401: GIAC 0x9e8b33, length 4 * 1.28 s, unlimited responses. */
    const unsigned char command[] = {1, 1, 4, 5, 0x33, 0x8b, 0x9e, 4, 0};
    if (write(fd, command, sizeof(command)) != (ssize_t)sizeof(command)) {
        perror("H4 inquiry write"); return 3;
    }
    unsigned char buf[258];
    int accepted = 0;
    int64_t deadline = now_ms() + timeout_ms;
    while (1) {
        int result = read_event(fd, buf, deadline);
        if (result) {
            if (result == 6) fprintf(stderr, "HCI Inquiry completion timeout\n");
            return result;
        }
        printf("{\"event_code\":%u,\"payload_hex\":\"", buf[1]);
        for (size_t i = 3; i < 3u + buf[2]; ++i) printf("%02x", buf[i]);
        puts("\"}"); fflush(stdout);
        /* Command Status: status, num_hci_cmd_packets, little-endian opcode. */
        if (buf[1] == 0x0f && buf[2] == 4 && buf[5] == 1 && buf[6] == 4) {
            if (buf[3]) return 5;
            accepted = 1;
        } else if (buf[1] == 1) {
            if (buf[2] != 1 || !accepted) {
                fprintf(stderr, "Inquiry Complete without matching successful status\n");
                return 4;
            }
            return buf[3] ? 5 : 0;
        }
    }
}

int main(int argc, char **argv) {
    if (argc < 2 || argc > 4 || (argc == 4 && strcmp(argv[3], "inquiry"))) {
        fprintf(stderr, "usage: %s H4_DEVICE [TIMEOUT_MS [inquiry]]\n", argv[0]); return 2;
    }
    int timeout_ms = 3000;
    if (argc >= 3) {
        char *end = NULL;
        long n = strtol(argv[2], &end, 10);
        if (*end || n < 100 || n > 10000) return 2;
        timeout_ms = (int)n;
    }
    alarm(25); /* Also bound kernel open/service-start or close stalls. */
    int fd = open(argv[1], O_RDWR | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) { perror("H4 open"); return 3; }
    int result = query(fd, 0x1001, timeout_ms);
    if (!result) result = query(fd, 0x1009, timeout_ms);
    if (!result && argc == 4) result = inquiry(fd, timeout_ms);
    if (close(fd) && !result) { perror("H4 close"); result = 3; }
    return result;
}
