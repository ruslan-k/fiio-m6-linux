/* SCSC kernel uses a native 64-bit inner ioctl struct, even for ARM32 callers.
 * Default is read-only. --awake is the vendor's SETSUSPENDMODE 0, not RF tuning. */
#include <assert.h>
#include <errno.h>
#include <inttypes.h>
#include <net/if.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>

struct kernel_priv_cmd { uint64_t buf; int32_t used_len, total_len; };
_Static_assert(sizeof(struct kernel_priv_cmd) == 16, "kernel ioctl size");
_Static_assert(offsetof(struct kernel_priv_cmd, used_len) == 8, "kernel ioctl offset");
int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--self-test") == 0) {
        assert(offsetof(struct kernel_priv_cmd, total_len) == 12);
        puts("native64-inner ABI self-test PASS");
        return 0;
    }
    if (argc > 2 || (argc == 2 && strcmp(argv[1], "--awake") != 0)) {
        fprintf(stderr, "usage: %s [--awake|--self-test]\n", argv[0]);
        return 2;
    }
    char buffer[4096] = {0};
    const char *command = argc == 2 ? "SETSUSPENDMODE 0" : "GETCOUNTRYREV";
    snprintf(buffer, sizeof buffer, "%s", command);
    struct kernel_priv_cmd priv = { (uint64_t)(uintptr_t)buffer, 0, sizeof buffer };
    struct ifreq ifr = {0};
    snprintf(ifr.ifr_name, IFNAMSIZ, "wlan0");
    ifr.ifr_data = (void *)&priv;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0) { perror("socket"); return 1; }
    int ret = ioctl(fd, SIOCDEVPRIVATE + 2, &ifr);
    int saved = errno;
    close(fd);
    printf("command=%s ret=%d errno=%d reply=%.100s\n", command, ret, ret < 0 ? saved : 0, buffer);
    return ret < 0 ? 1 : 0;
}
