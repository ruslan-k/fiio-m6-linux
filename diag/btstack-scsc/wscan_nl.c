
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <sys/socket.h>
#include <unistd.h>
#include <linux/netlink.h>
#include <linux/genetlink.h>

#define NL80211_CMD_GET_WIPHY      1
#define NL80211_CMD_TRIGGER_SCAN   33
#define NL80211_CMD_GET_SCAN       32
#define NL80211_ATTR_IFINDEX       3
#define NL80211_ATTR_WIPHY_FREQ    38
#define NL80211_ATTR_BSS           47
#define NL80211_ATTR_SCAN_SSIDS    7
#define NL80211_ATTR_SCAN_FREQUENCIES 118

static int fd, famid, seq = 100;

static void attr(struct nlmsghdr *nh, int type, const void *data, int len){
    struct nlattr *a = (struct nlattr*)((char*)nh + NLMSG_ALIGN(nh->nlmsg_len));
    a->nla_type = (unsigned short)type;
    a->nla_len = (unsigned short)(NLA_HDRLEN + len);
    if (len) memcpy((char*)a + NLA_HDRLEN, data, (size_t)len);
    nh->nlmsg_len = NLMSG_ALIGN(nh->nlmsg_len) + NLA_ALIGN(a->nla_len);
}

static int send_cmd(int cmd, int ifindex, int flags, int with_ssid){
    char buf[1024]; memset(buf,0,sizeof buf);
    struct nlmsghdr *nh = (struct nlmsghdr*)buf;
    nh->nlmsg_len = NLMSG_LENGTH(GENL_HDRLEN);
    nh->nlmsg_type = (unsigned short)famid;
    nh->nlmsg_flags = (unsigned short)(NLM_F_REQUEST | flags);
    nh->nlmsg_seq = (unsigned)seq++;
    struct genlmsghdr *gh = (struct genlmsghdr*)NLMSG_DATA(nh);
    gh->cmd = (unsigned char)cmd; gh->version = 1;
    if (ifindex) attr(nh, NL80211_ATTR_IFINDEX, &ifindex, 4);
    if (with_ssid) {
        /* nested attr: SCAN_SSIDS containing one zero-length ssid = wildcard */
        struct nlattr *nest = (struct nlattr*)((char*)nh + NLMSG_ALIGN(nh->nlmsg_len));
        int start = (int)nh->nlmsg_len;
        nh->nlmsg_len = NLMSG_ALIGN(nh->nlmsg_len) + NLA_HDRLEN;
        struct nlattr *inner = (struct nlattr*)((char*)nh + NLMSG_ALIGN(nh->nlmsg_len));
        inner->nla_type = 1; inner->nla_len = NLA_HDRLEN;
        nh->nlmsg_len = NLMSG_ALIGN(nh->nlmsg_len) + NLA_ALIGN(inner->nla_len);
        nest->nla_type = NL80211_ATTR_SCAN_SSIDS | (1<<15);
        nest->nla_len = (unsigned short)(nh->nlmsg_len - start);
    }
    return (int)send(fd, nh, nh->nlmsg_len, 0);
}

static int wait_ack(const char *tag){
    char rbuf[8192];
    for (;;) {
        int n = recv(fd, rbuf, sizeof rbuf, 0);
        if (n <= 0) { printf("%s recv err %d\n", tag, errno); return -1; }
        struct nlmsghdr *r = (struct nlmsghdr*)rbuf;
        if (r->nlmsg_type == NLMSG_ERROR) {
            struct nlmsgerr *e = (struct nlmsgerr*)NLMSG_DATA(r);
            if (e->error == 0) { printf("%s ACK\n", tag); return 0; }
            printf("%s err=%d (%s)\n", tag, e->error, strerror(-e->error));
            return e->error;
        }
        if (r->nlmsg_type == NLMSG_DONE) { printf("%s DONE\n", tag); return 0; }
        /* dump result: count BSS */
        struct genlmsghdr *g = (struct genlmsghdr*)NLMSG_DATA(r);
        int rem = (int)r->nlmsg_len - NLMSG_LENGTH(GENL_HDRLEN);
        struct nlattr *a = (struct nlattr*)((char*)g + GENL_HDRLEN);
        while (rem > 0 && a->nla_len >= NLA_HDRLEN) {
            if (a->nla_type == NL80211_ATTR_BSS) { printf("%s BSS\n", tag); break; }
            int al = NLA_ALIGN(a->nla_len); rem -= al; a = (struct nlattr*)((char*)a + al);
        }
    }
}

int main(void){
    fd = socket(AF_NETLINK, SOCK_RAW, NETLINK_GENERIC);
    if (fd < 0) { perror("socket"); return 1; }
    struct sockaddr_nl sa; memset(&sa,0,sizeof sa); sa.nl_family = AF_NETLINK;
    if (bind(fd,(struct sockaddr*)&sa,sizeof sa) < 0) { perror("bind"); return 1; }
    famid = 19;                      /* measured: nl80211 family id */
    int ifindex = 3;                 /* wlan0: ifindex 2? -> read from getlink below */
    /* resolve ifindex properly */
    {
        FILE *f = fopen("/sys/class/net/wlan0/ifindex","r");
        if (f) { if (fscanf(f, "%d", &ifindex) != 1) ifindex = 3; fclose(f); }
    }
    printf("wlan0 ifindex=%d family=%d\n", ifindex, famid);
    if (send_cmd(NL80211_CMD_TRIGGER_SCAN, ifindex, 0, 1) < 0) { perror("send"); return 1; }
    wait_ack("TRIGGER_SCAN");
    sleep(5);
    if (send_cmd(NL80211_CMD_GET_SCAN, ifindex, NLM_F_DUMP, 0) < 0) { perror("send"); return 1; }
    wait_ack("GET_SCAN");
    close(fd);
    return 0;
}
