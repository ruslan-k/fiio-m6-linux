#include "src/network/wifi/wifi_status.h"
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>

int main(void) {
    int fd = wifi_wpa_ctrl_open();
    if (fd < 0) { perror("WPA open"); return 2; }
    char buf[4096];
    int ok = wifi_wpa_ctrl_request(fd, "ATTACH", buf, sizeof buf, 3000);
    if (!ok || strcmp(buf, "OK\n")) { wifi_wpa_ctrl_close(fd); return 3; }
    puts("ATTACH_OK");
    ok = wifi_wpa_ctrl_request(fd, "REASSOCIATE", buf, sizeof buf, 3000);
    if (!ok || strcmp(buf, "OK\n")) { wifi_wpa_ctrl_close(fd); return 4; }
    puts("REASSOCIATE_OK");
    for (int i = 0; i < 30; ++i) {
        struct pollfd p = {.fd=fd, .events=POLLIN};
        int r = poll(&p, 1, 1000);
        if (r < 0) { perror("WPA poll"); wifi_wpa_ctrl_close(fd); return 5; }
        if (r == 0) continue;
        int n = recv(fd, buf, sizeof buf - 1, MSG_TRUNC);
        if (n <= 0 || n >= (int)sizeof buf) { wifi_wpa_ctrl_close(fd); return 6; }
        buf[n] = 0;
        puts(buf);
    }
    wifi_wpa_ctrl_close(fd);
    return 0;
}
