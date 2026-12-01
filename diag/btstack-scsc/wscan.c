
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>
#include <linux/wireless.h>
#include <errno.h>

int main(void){
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s < 0) { perror("socket"); return 1; }
    struct iwreq wr;
    memset(&wr, 0, sizeof wr);
    strncpy(wr.ifr_name, "wlan0", IFNAMSIZ-1);

    /* range: does the driver expose scan capability at all? */
    struct iw_range range; memset(&range, 0, sizeof range);
    wr.u.data.pointer = &range; wr.u.data.length = sizeof range;
    int r = ioctl(s, SIOCGIWRANGE, &wr);
    printf("SIOCGIWRANGE rc=%d errno=%d (%s) len=%u\n", r, errno, strerror(errno), wr.u.data.length);
    if (r == 0) {
        printf("  min_qual=%d max_qual=%d max_encrypt=%d num_freq=%d\n",
               0, range.max_qual.qual, 0, range.num_frequency);
        if (range.num_frequency > 0) printf("  f0=%d f1=%d\n", range.freq[0].m, range.freq[1].m);
    }

    /* trigger an active scan */
    char buf[4096]; memset(buf, 0, sizeof buf);
    wr.u.data.pointer = buf; wr.u.data.length = 0; wr.u.data.flags = 0;
    r = ioctl(s, SIOCSIWSCAN, &wr);
    printf("SIOCSIWSCAN rc=%d errno=%d (%s)\n", r, errno, strerror(errno));
    sleep(4);

    /* read results */
    memset(&wr, 0, sizeof wr); strncpy(wr.ifr_name, "wlan0", IFNAMSIZ-1);
    wr.u.data.pointer = buf; wr.u.data.length = sizeof buf; wr.u.data.flags = 0;
    r = ioctl(s, SIOCGIWSCAN, &wr);
    printf("SIOCGIWSCAN rc=%d errno=%d (%s) len=%u\n", r, errno, strerror(errno), wr.u.data.length);
    if (r == 0) {
        struct iw_event *ev = (struct iw_event *)buf;
        int off = 0, nbssid = 0;
        while (off + sizeof(struct iw_event) <= (int)wr.u.data.length) {
            ev = (struct iw_event *)(buf + off);
            int elen = ev->len;
            if (elen < (int)sizeof(struct iw_event)) break;
            if (ev->cmd == SIOCGIWESSID) {
                char ssid[64]; int l = ev->u.essid.length;
                if (l > 63) l = 63;
                memcpy(ssid, ev->u.essid.pointer, (size_t)l); ssid[l] = 0;
                printf("  BSSID#%d ssid='%s'\n", nbssid++, ssid);
            }
            off += (elen + 3) & ~3;
        }
        printf("  total BSS entries: %d\n", nbssid);
    }
    close(s);
    return 0;
}
