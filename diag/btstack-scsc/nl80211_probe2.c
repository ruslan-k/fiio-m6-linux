
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <sys/socket.h>
#include <unistd.h>
#include <linux/netlink.h>
#include <linux/genetlink.h>

static int seq = 1;
static int ask(int fd, const char *fam){
    char buf[512]; memset(buf,0,sizeof buf);
    struct nlmsghdr *nh = (struct nlmsghdr*)buf;
    nh->nlmsg_len = NLMSG_LENGTH(GENL_HDRLEN);
    nh->nlmsg_type = GENL_ID_CTRL;
    nh->nlmsg_flags = NLM_F_REQUEST;
    nh->nlmsg_seq = seq++;
    struct genlmsghdr *gh = (struct genlmsghdr*)NLMSG_DATA(nh);
    gh->cmd = CTRL_CMD_GETFAMILY; gh->version = 1;
    if (fam) {
        struct nlattr *a = (struct nlattr*)((char*)gh + GENL_HDRLEN);
        int len = (int)strlen(fam)+1;
        a->nla_type = CTRL_ATTR_FAMILY_NAME;
        a->nla_len = (unsigned short)(NLA_HDRLEN + len);
        memcpy((char*)a + NLA_HDRLEN, fam, (size_t)len);
        int alen = NLA_ALIGN(a->nla_len);
        memset((char*)a + a->nla_len, 0, (size_t)(alen - a->nla_len));
        nh->nlmsg_len = (unsigned)(NLMSG_LENGTH(GENL_HDRLEN) + alen);
    }
    if (send(fd, nh, nh->nlmsg_len, 0) < 0) { perror("send"); return -1; }
    char rbuf[16384]; int n = recv(fd, rbuf, sizeof rbuf, 0);
    if (n <= 0) { printf("recv err %d\n", errno); return -1; }
    struct nlmsghdr *r = (struct nlmsghdr*)rbuf;
    if (r->nlmsg_type == NLMSG_ERROR) {
        struct nlmsgerr *e = (struct nlmsgerr*)NLMSG_DATA(r);
        printf("%-12s NLMSG_ERROR err=%d (%s)\n", fam?fam:"*", e->error, strerror(-e->error));
        return -1;
    }
    struct genlmsghdr *g = (struct genlmsghdr*)NLMSG_DATA(r);
    struct nlattr *a = (struct nlattr*)((char*)g + GENL_HDRLEN);
    int rem = (int)r->nlmsg_len - NLMSG_LENGTH(GENL_HDRLEN);
    while (rem > 0 && a->nla_len >= NLA_HDRLEN) {
        if (a->nla_type == CTRL_ATTR_FAMILY_ID) { printf("%-12s family id=%u\n", fam?fam:"*", *(unsigned short*)((char*)a+NLA_HDRLEN)); return 0; }
        int al = NLA_ALIGN(a->nla_len); rem -= al; a = (struct nlattr*)((char*)a + al);
    }
    printf("%-12s found but no id attr\n", fam?fam:"*");
    return 0;
}

int main(void){
    int fd = socket(AF_NETLINK, SOCK_RAW, NETLINK_GENERIC);
    if (fd < 0) { perror("socket"); return 1; }
    struct sockaddr_nl sa; memset(&sa,0,sizeof sa); sa.nl_family = AF_NETLINK;
    if (bind(fd,(struct sockaddr*)&sa,sizeof sa) < 0) { perror("bind"); return 1; }
    ask(fd, "nl80211");
    ask(fd, "cfg80211");
    ask(fd, NULL);   /* dump all families, count them */
    close(fd);
    return 0;
}
