#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <linux/genetlink.h>
#include <linux/nl80211.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static int attribute(const void *data, size_t length, unsigned wanted, void *out, size_t size) {
    const unsigned char *p = data;
    while (length) {
        if (length < NLA_HDRLEN) return -1;
        const struct nlattr *a = (const struct nlattr *)p;
        if (a->nla_len < NLA_HDRLEN || a->nla_len > length) return -1;
        if ((a->nla_type & NLA_TYPE_MASK) == wanted) {
            size_t payload = a->nla_len - NLA_HDRLEN;
            if (payload > size) return -1;
            memcpy(out, p + NLA_HDRLEN, payload);
            return (int)payload;
        }
        size_t step = NLA_ALIGN(a->nla_len);
        if (step > length) return -1;
        p += step; length -= step;
    }
    return 0;
}

static int request(int fd, uint16_t family, uint8_t command, uint32_t seq,
                   uint16_t attr_type, const void *value, size_t length,
                   unsigned reply_attr, void *out, size_t size) {
    errno = EPROTO;
    struct { struct nlmsghdr n; struct genlmsghdr g; unsigned char a[128]; } q = {0};
    if (length > sizeof q.a - NLA_HDRLEN) return -1;
    q.n.nlmsg_len = NLMSG_HDRLEN + GENL_HDRLEN;
    q.n.nlmsg_type = family; q.n.nlmsg_flags = NLM_F_REQUEST; q.n.nlmsg_seq = seq;
    q.g.cmd = command; q.g.version = 1;
    if (length) {
        struct nlattr *a = (struct nlattr *)q.a;
        a->nla_type = attr_type; a->nla_len = NLA_HDRLEN + length;
        memcpy(q.a + NLA_HDRLEN, value, length);
        q.n.nlmsg_len += NLA_ALIGN(a->nla_len);
    }
    struct sockaddr_nl kernel = {.nl_family=AF_NETLINK};
    if (sendto(fd, &q, q.n.nlmsg_len, 0, (struct sockaddr *)&kernel, sizeof kernel) != (ssize_t)q.n.nlmsg_len) return -1;
    struct pollfd pollfd = {.fd=fd, .events=POLLIN};
    if (poll(&pollfd, 1, 3000) <= 0 || !(pollfd.revents & POLLIN)) return -1;
    unsigned char reply[16384] __attribute__((aligned(8)));
    struct sockaddr_nl sender; socklen_t addrlen = sizeof sender;
    ssize_t n = recvfrom(fd, reply, sizeof reply, MSG_TRUNC, (struct sockaddr *)&sender, &addrlen);
    if (n <= 0 || n > (ssize_t)sizeof reply || addrlen != sizeof sender || sender.nl_pid != 0) return -1;
    for (struct nlmsghdr *h = (struct nlmsghdr *)reply; NLMSG_OK(h,n); h=NLMSG_NEXT(h,n)) {
        if (h->nlmsg_seq != seq) return -1;
        if (h->nlmsg_type == NLMSG_ERROR) {
            if (h->nlmsg_len < NLMSG_LENGTH(sizeof(struct nlmsgerr))) return -1;
            const struct nlmsgerr *e = NLMSG_DATA(h);
            errno = e->error < 0 ? -e->error : EPROTO;
            return -1;
        }
        if (h->nlmsg_type != family || h->nlmsg_len < NLMSG_HDRLEN + GENL_HDRLEN) return -1;
        int r = attribute((unsigned char *)NLMSG_DATA(h) + GENL_HDRLEN,
                          h->nlmsg_len - NLMSG_HDRLEN - GENL_HDRLEN, reply_attr, out, size);
        if (r) return r;
    }
    return -1;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--self-test")) {
        struct { struct nlattr a; char value[4]; } fixture = {{.nla_len=NLA_HDRLEN+2, .nla_type=7}, {'G','E',0,0}};
        char out[2];
        assert(attribute(&fixture, sizeof fixture, 7, out, 2) == 2 && !memcmp(out,"GE",2));
        fixture.a.nla_len = 3;
        assert(attribute(&fixture, sizeof fixture, 7, out, 2) == -1);
        assert(attribute(&fixture, 2, 7, out, 2) == -1);
        puts("NETLINK_ATTR_SELF_TEST_OK"); return 0;
    }
    if (argc != 1) return 2;
    int fd = socket(AF_NETLINK, SOCK_RAW | SOCK_CLOEXEC, NETLINK_GENERIC);
    if (fd < 0) { perror("netlink socket"); return 3; }
    struct sockaddr_nl local = {.nl_family=AF_NETLINK};
    if (bind(fd, (struct sockaddr *)&local, sizeof local) < 0) { perror("netlink bind"); close(fd); return 4; }
    uint16_t family; const char name[]="nl80211";
    if (request(fd, GENL_ID_CTRL, CTRL_CMD_GETFAMILY, 1, CTRL_ATTR_FAMILY_NAME, name, sizeof name,
                CTRL_ATTR_FAMILY_ID, &family, sizeof family) != sizeof family) { perror("nl80211 family"); close(fd); return 5; }
    char country[3] = {0};
    int length = request(fd, family, NL80211_CMD_GET_REG, 2, 0, NULL, 0, NL80211_ATTR_REG_ALPHA2,
                         country, sizeof country);
    if ((length != 2 && length != 3) || country[2]) { perror("GET_REG"); close(fd); return 6; }
    close(fd);
    printf("NL80211_GLOBAL_COUNTRY=%c%c\n", country[0], country[1]);
    return 0;
}
