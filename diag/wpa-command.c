#include "src/network/wifi/wifi_status.h"
#include <stdio.h>
#include <string.h>

/* Exercise the application's existing WPA control path on the RAM boot. */
int main(int argc, char **argv) {
    if (argc != 2) return 2;
    int fd = wifi_wpa_ctrl_open();
    if (fd < 0) { perror("wifi_wpa_ctrl_open"); return 3; }
    char reply[4096];
    int ok = wifi_wpa_ctrl_request(fd, argv[1], reply, sizeof(reply), 5000);
    wifi_wpa_ctrl_close(fd);
    if (!ok) { fputs("WPA timeout or invalid reply\n", stderr); return 4; }
    fputs(reply, stdout);
    return strncmp(reply, "FAIL", 4) == 0;
}
